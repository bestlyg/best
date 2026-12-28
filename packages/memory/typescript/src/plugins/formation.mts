import {
  type MemoryRecord,
  type Revision,
  MemoryRef,
  identity,
  isSource,
  nonempty,
  positive,
  refKey,
} from "../models.mjs";
import {
  type MemoryCurator,
  type Model,
  type ProcessorContext,
  type RecallRouting,
  type RevisionSelector,
  type SourceReviewer,
  type SpaceProcessor,
  type SupportSelector,
  callModelJson,
} from "../ports.mjs";
import type { SQLiteSemanticStore } from "../storage.mjs";
import { EpisodeProcessor } from "../formation.mjs";
import { BudgetedSupportSelector } from "./common.mjs";

export class EpisodeReviewer implements SourceReviewer {
  readonly consumesLayers = ["source"] as const;
  readonly producesLayers = ["episode"] as const;
  readonly #delegate = new EpisodeProcessor();
  constructor(readonly store: SQLiteSemanticStore) {}

  review(context: ProcessorContext): Revision[] {
    return this.#delegate.process(context);
  }
}

export class ModelReviewer implements SourceReviewer {
  readonly consumesLayers = ["source"] as const;
  readonly producesLayers = ["episode"] as const;
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly model: Model,
  ) {}

  async review(context: ProcessorContext): Promise<Revision[]> {
    const { event, evidence, current } = context;
    if (!isSource(event.ref) || !evidence) return [];
    if (evidence.text.trim().length < 16) return [];
    const out = await callModelJson(
      this.model,
      'Distill independently useful episode memories from the observed message. Summarize what was decided, configured, built, changed, or requested in concise prose (do NOT copy raw messages verbatim). Ground each item with a verbatim quote from the message. Skip trivial acknowledgements ("继续", "需要", "好的") or bare status questions without durable conclusions by returning {"items":[]}.',
      JSON.stringify({
        speaker: evidence.speaker,
        occurred_at: evidence.occurredAt ?? null,
        text: evidence.text.slice(0, 6000),
      }),
      {
        type: "object",
        additionalProperties: false,
        properties: {
          items: {
            type: "array",
            items: {
              type: "object",
              additionalProperties: false,
              properties: {
                title: { type: "string" },
                subject: { type: "string" },
                content: { type: "string" },
                quote: { type: "string" },
              },
              required: ["title", "subject", "content", "quote"],
            },
          },
        },
        required: ["items"],
      },
    );
    const items =
      out && typeof out === "object" && !Array.isArray(out) && Array.isArray(out.items)
        ? out.items
        : [];
    const revisions: Revision[] = [];
    for (const [idx, raw] of items.entries()) {
      if (!raw || typeof raw !== "object" || Array.isArray(raw)) continue;
      const title = typeof raw.title === "string" && raw.title.trim() ? raw.title.trim() : "Episode";
      const content = typeof raw.content === "string" ? raw.content.trim() : "";
      if (!content) continue;
      const quote = typeof raw.quote === "string" ? raw.quote : "";
      if (quote && !evidence.text.includes(quote)) continue;
      const id = identity("model-episode", event.ref.connectionId, event.ref.sourceId, String(idx));
      const prev = current(id);
      const expectedVersion = prev?.ref.version ?? 0;
      const start = quote ? evidence.text.indexOf(quote) : -1;
      revisions.push({
        operationId: identity("model-review", event.operationId, id),
        expectedVersion,
        record: {
          ref: new MemoryRef(event.ref.space, id, expectedVersion + 1),
          layer: "episode",
          title,
          subject:
            typeof raw.subject === "string" && raw.subject.trim()
              ? raw.subject.trim()
              : evidence.speaker,
          speaker: evidence.speaker,
          occurredAt: evidence.occurredAt,
          content,
          sources: [event.ref],
          ...(start >= 0
            ? {
                sourceSelectors: [
                  {
                    source: event.ref,
                    locator: { startChar: start, endChar: start + quote.length },
                  },
                ],
              }
            : {}),
        },
      });
    }
    return revisions;
  }
}

export class BatchModelReviewer extends ModelReviewer {
  readonly batchChars: number;
  readonly preserveSourceSpans: boolean;
  readonly citationMode: "quote" | "segment";
  readonly truncationSplitDepth: number;

  constructor(
    store: SQLiteSemanticStore,
    model: Model,
    options: {
      batchChars?: number;
      preserveSourceSpans?: boolean;
      citationMode?: "quote" | "segment";
      truncationSplitDepth?: number;
    } = {},
  ) {
    super(store, model);
    this.batchChars = positive(options.batchChars ?? 16000);
    this.preserveSourceSpans = options.preserveSourceSpans ?? false;
    this.citationMode = options.citationMode ?? "quote";
    this.truncationSplitDepth = options.truncationSplitDepth ?? 0;
  }

  async reviewBatch(contexts: readonly ProcessorContext[]): Promise<Revision[]> {
    const out: Revision[] = [];
    for (const ctx of contexts) {
      out.push(...(await this.review(ctx)));
    }
    return out;
  }
}

export class SemanticEpisodeReviewer extends BatchModelReviewer {}

export class RequestCriteriaReviewer extends BatchModelReviewer {
  readonly speakers: ReadonlySet<string>;
  constructor(
    store: SQLiteSemanticStore,
    model: Model,
    options: {
      speakers?: readonly string[];
      batchChars?: number;
      truncationSplitDepth?: number;
    } = {},
  ) {
    super(store, model, options);
    this.speakers = new Set(options.speakers ?? ["user"]);
  }

  override async review(context: ProcessorContext): Promise<Revision[]> {
    if (!context.evidence || !this.speakers.has(context.evidence.speaker)) {
      return [];
    }
    return super.review(context);
  }
}

export interface EvidenceCuratorOptions {
  transitions?: Readonly<Record<string, string>>;
  outcomeClaim?: string;
  failureLayer?: string;
  allowRevisions?: boolean;
  includeRelatedSupport?: boolean;
  maxRevisionTargetChars?: number;
}

export class EvidenceCurator implements MemoryCurator {
  get consumesLayers() { return Object.keys(this.transitions); }
  get producesLayers() {
    const layers = Object.values(this.transitions);
    if (this.options.failureLayer) layers.push(this.options.failureLayer);
    return [...new Set(layers)];
  }
  readonly transitions: Readonly<Record<string, string>>;

  constructor(
    readonly store: SQLiteSemanticStore,
    readonly model: Model,
    readonly options: EvidenceCuratorOptions = {},
    readonly supportSelector: SupportSelector = new BudgetedSupportSelector(),
  ) {
    this.transitions = options.transitions ?? {
      episode: "knowledge",
      knowledge: "skill",
    };
  }

  async curate(context: ProcessorContext): Promise<Revision[]> {
    const { event, evidence, current } = context;
    if (isSource(event.ref) || !evidence || !evidence.layer) return [];
    const targetLayer = this.transitions[evidence.layer];
    if (!targetLayer) return [];
    const parentRow = this.store.get(event.ref) as MemoryRecord | undefined;
    if (!parentRow || parentRow.withdrawn) return [];
    let finalLayer = targetLayer;
    if (this.options.outcomeClaim && this.options.failureLayer) {
      const claim = parentRow.claims?.find(
        (c) => c.predicate === this.options.outcomeClaim,
      );
      if (claim && claim.value === false) {
        finalLayer = this.options.failureLayer;
      }
    }
    const out = await callModelJson(
      this.model,
      `Distill the parent memory into a reusable ${finalLayer} record. Return JSON {title, content} or null.`,
      JSON.stringify({
        layer: evidence.layer,
        target_layer: finalLayer,
        title: evidence.title,
        text: evidence.text,
      }),
      {
        type: "object",
        properties: {
          title: { type: "string" },
          content: { type: "string" },
        },
        required: ["title", "content"],
      },
    );
    if (!out || typeof out !== "object" || Array.isArray(out)) return [];
    const title = typeof out.title === "string" ? out.title.trim() : "";
    const content = typeof out.content === "string" ? out.content.trim() : "";
    if (!title || !content) return [];
    const id = identity("curated", finalLayer, refKey(event.ref));
    const prev = current(id);
    const expectedVersion = prev?.ref.version ?? 0;
    return [
      {
        operationId: identity("curate", event.operationId, id),
        expectedVersion,
        record: {
          ref: new MemoryRef(event.ref.space, id, expectedVersion + 1),
          layer: finalLayer,
          title,
          subject: evidence.subject,
          speaker: evidence.speaker,
          occurredAt: evidence.occurredAt,
          content,
          parents: [event.ref],
          sources: evidence.sources,
        },
      },
    ];
  }
}

export class BatchModelCurator extends EvidenceCurator {
  readonly batchChars: number;
  constructor(
    store: SQLiteSemanticStore,
    model: Model,
    options: EvidenceCuratorOptions & { batchChars?: number } = {},
    supportSelector?: SupportSelector,
  ) {
    super(store, model, options, supportSelector);
    this.batchChars = positive(options.batchChars ?? 16000);
  }
}

export class SemanticSceneCurator implements MemoryCurator {
  constructor(
    readonly model: Model,
    readonly options: { maxEventsPerScene?: number } = {},
  ) {}

  async curate(context: ProcessorContext): Promise<Revision[]> {
    const { event, evidence, current } = context;
    if (isSource(event.ref) || !evidence || evidence.layer !== "episode") {
      return [];
    }
    const out = await callModelJson(
      this.model,
      "Organize the episode into a semantic scene. Return JSON {scene_id, title, summary}.",
      JSON.stringify({ title: evidence.title, text: evidence.text }),
      {
        type: "object",
        properties: {
          scene_id: { type: "string" },
          title: { type: "string" },
          summary: { type: "string" },
        },
        required: ["title", "summary"],
      },
    );
    if (!out || typeof out !== "object" || Array.isArray(out)) return [];
    const title = typeof out.title === "string" ? out.title.trim() : "";
    const summary = typeof out.summary === "string" ? out.summary.trim() : "";
    if (!title || !summary) return [];
    const id = identity(
      "scene",
      typeof out.scene_id === "string" && out.scene_id.trim()
        ? out.scene_id.trim()
        : title,
    );
    const prev = current(id);
    const expectedVersion = prev?.ref.version ?? 0;
    return [
      {
        operationId: identity("scene-curate", event.operationId, id),
        expectedVersion,
        record: {
          ref: new MemoryRef(event.ref.space, id, expectedVersion + 1),
          layer: "scene",
          title,
          subject: evidence.subject,
          speaker: evidence.speaker,
          occurredAt: evidence.occurredAt,
          content: summary,
          parents: [event.ref],
          sources: evidence.sources,
        },
      },
    ];
  }
}

export class SemanticSceneRepairProcessor implements SpaceProcessor {
  process(): Revision[] {
    return [];
  }
}

export class ReviewProcessor implements SpaceProcessor {
  readonly sourceOnly = true;
  readonly maxParallelGroups: number;
  readonly maxEventsPerCommit?: number;
  readonly consumesLayers: readonly string[];
  readonly producesLayers: readonly string[];

  constructor(
    readonly reviewer: SourceReviewer & {
      consumesLayers?: readonly string[];
      producesLayers?: readonly string[];
    },
    options: {
      maxParallelGroups?: number;
      maxEventsPerCommit?: number;
      routing?: RecallRouting;
    } = {},
  ) {
    this.maxParallelGroups = positive(options.maxParallelGroups ?? 1);
    this.maxEventsPerCommit = options.maxEventsPerCommit;
    this.consumesLayers = reviewer.consumesLayers ?? ["source"];
    this.producesLayers = reviewer.producesLayers ?? [];
  }

  async process(context: ProcessorContext): Promise<Revision[]> {
    return [...(await this.reviewer.review(context))];
  }
}

export class CurateProcessor implements SpaceProcessor {
  get consumesLayers() { return this.curator.consumesLayers; }
  get producesLayers() { return this.curator.producesLayers; }
  constructor(
    readonly curator: MemoryCurator,
    readonly revisionSelector?: RevisionSelector,
  ) {}

  async process(context: ProcessorContext): Promise<Revision[]> {
    const proposed = [...(await this.curator.curate(context))];
    if (!this.revisionSelector || !proposed.length) return proposed;
    return [...(await this.revisionSelector.select(proposed, context))];
  }
}

export class WindowProcessor implements SpaceProcessor {
  get consumesLayers() { return this.reviewer.consumesLayers ?? ["source"]; }
  get producesLayers() { return this.reviewer.producesLayers; }
  readonly sourceOnly = true;
  readonly size: number;

  constructor(
    readonly reviewer: SourceReviewer,
    size = 4,
  ) {
    this.size = positive(size);
  }

  async process(context: ProcessorContext): Promise<Revision[]> {
    return [...(await this.reviewer.review(context))];
  }
}

export class SemanticEpisodeWindowProcessor extends WindowProcessor {
  readonly boundaryDecisions: boolean;
  constructor(
    reviewer: SourceReviewer,
    options: { size?: number; boundaryDecisions?: boolean } = {},
  ) {
    super(reviewer, options.size ?? 4);
    this.boundaryDecisions = options.boundaryDecisions ?? false;
  }
}

export function normalizeSpeaker(speaker: string): string {
  nonempty(speaker);
  return speaker.trim().toLowerCase();
}
