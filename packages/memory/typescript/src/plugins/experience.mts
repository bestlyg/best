import {
  type AccessContext,
  type Evidence,
  type Expansion,
  type MemoryRecord,
  type MemoryRef,
  type ReadScope,
  type RecallRequest,
  type Ref,
  type Revision,
  type SourceRef,
  MemoryRef as MemoryRefClass,
  identity,
  isSource,
  positive,
  refKey,
  unique,
} from "../models.mjs";
import {
  type EvidenceComposer,
  type EvidenceExpander,
  type MemoryCurator,
  type Model,
  type ProcessorContext,
  type SpaceProcessor,
  callModelJson,
} from "../ports.mjs";
import type { SQLiteSemanticStore } from "../storage.mjs";
import type { MemoryEngine } from "../engine.mjs";
import {
  type ExecutionFeedback,
  type MemoryUsage,
  type TraceOptions,
  recordActionTrace,
  recordFeedback,
} from "../experience.mjs";

export const EXECUTION_OUTCOME = "execution.succeeded";
export const FEEDBACK_LAYER = "feedback";

export class ActionTraceRecorder {
  async record(
    engine: MemoryEngine,
    access: AccessContext,
    messages: SourceRef[],
    options: TraceOptions = {},
  ) {
    return recordActionTrace(engine, access, messages, options);
  }
}

export class ActionCompletion {
  constructor(
    readonly recorder: ActionTraceRecorder,
    readonly processors: readonly string[] = [],
  ) {}

  async complete(
    engine: MemoryEngine,
    access: AccessContext,
    messages: SourceRef[],
    options: TraceOptions = {},
  ) {
    const receipt = await this.recorder.record(engine, access, messages, options);
    if (receipt && messages.length) {
      const space = messages[0].space;
      for (const processor of this.processors) {
        if (engine.config.processors && Object.hasOwn(engine.config.processors, processor)) {
          await engine.runProcessor(access, space, processor);
        }
      }
    }
    return receipt;
  }
}

export class EvidenceFeedback {
  async record(
    engine: MemoryEngine,
    access: AccessContext,
    usage: MemoryUsage,
    feedback: ExecutionFeedback,
  ) {
    return recordFeedback(engine, access, usage, feedback);
  }
}

export class ActionLessonCurator implements MemoryCurator {
  constructor(readonly model: Model) {}

  async curate(context: ProcessorContext): Promise<Revision[]> {
    const { event, evidence, current } = context;
    if (isSource(event.ref) || !evidence || evidence.layer !== "action_trace") {
      return [];
    }
    const out = await callModelJson(
      this.model,
      "Distill a reusable execution lesson from the completed action trace. Return JSON {title, lesson}.",
      JSON.stringify({ title: evidence.title, trace: evidence.text }),
      {
        type: "object",
        properties: {
          title: { type: "string" },
          lesson: { type: "string" },
        },
        required: ["title", "lesson"],
      },
      "action_lesson",
    );
    if (!out || typeof out !== "object" || Array.isArray(out)) return [];
    const title = typeof out.title === "string" ? out.title.trim() : "";
    const lesson = typeof out.lesson === "string" ? out.lesson.trim() : "";
    if (!title || !lesson) return [];
    const id = identity("action-lesson", refKey(event.ref));
    const prev = current(id);
    const expectedVersion = prev?.ref.version ?? 0;
    return [
      {
        operationId: identity("action-lesson-op", event.operationId, id),
        expectedVersion,
        record: {
          ref: new MemoryRefClass(event.ref.space, id, expectedVersion + 1),
          layer: "lesson",
          title,
          subject: evidence.subject,
          speaker: evidence.speaker,
          occurredAt: evidence.occurredAt,
          content: lesson,
          parents: [event.ref as MemoryRef],
          sources: evidence.sources,
        },
      },
    ];
  }
}

export class ObservedActionLessonProcessor implements SpaceProcessor {
  readonly #curator: ActionLessonCurator;
  constructor(
    readonly model: Model,
    readonly options: { requireReceipts?: boolean } = {},
  ) {
    this.#curator = new ActionLessonCurator(model);
  }

  async process(context: ProcessorContext): Promise<Revision[]> {
    return this.#curator.curate(context);
  }
}

export class FeedbackLessonProcessor implements SpaceProcessor {
  constructor(
    readonly model: Model,
    readonly options: { minFailures?: number } = {},
  ) {}

  async process(context: ProcessorContext): Promise<Revision[]> {
    const { event, evidence, current } = context;
    if (isSource(event.ref) || !evidence || evidence.layer !== FEEDBACK_LAYER) {
      return [];
    }
    const out = await callModelJson(
      this.model,
      "Distill a reusable lesson from this execution feedback. Return JSON {title, lesson} or null.",
      JSON.stringify({ title: evidence.title, feedback: evidence.text }),
      {
        type: "object",
        properties: {
          title: { type: "string" },
          lesson: { type: "string" },
        },
        required: ["title", "lesson"],
      },
      "feedback_lesson",
    );
    if (!out || typeof out !== "object" || Array.isArray(out)) return [];
    const title = typeof out.title === "string" ? out.title.trim() : "";
    const lesson = typeof out.lesson === "string" ? out.lesson.trim() : "";
    if (!title || !lesson) return [];
    const id = identity("feedback-lesson", refKey(event.ref));
    const prev = current(id);
    const expectedVersion = prev?.ref.version ?? 0;
    return [
      {
        operationId: identity("feedback-lesson-op", event.operationId, id),
        expectedVersion,
        record: {
          ref: new MemoryRefClass(event.ref.space, id, expectedVersion + 1),
          layer: "lesson",
          title,
          subject: evidence.subject,
          speaker: evidence.speaker,
          occurredAt: evidence.occurredAt,
          content: lesson,
          parents: [event.ref as MemoryRef],
          sources: evidence.sources,
        },
      },
    ];
  }
}

export class ActionExampleCurator implements MemoryCurator {
  readonly outcomeClaim: string;
  readonly fromTrace: boolean;
  readonly compactRequest: boolean;

  constructor(
    readonly store: SQLiteSemanticStore,
    options: {
      outcomeClaim?: string;
      fromTrace?: boolean;
      compactRequest?: boolean;
    } = {},
  ) {
    this.outcomeClaim = options.outcomeClaim ?? EXECUTION_OUTCOME;
    this.fromTrace = options.fromTrace ?? true;
    this.compactRequest = options.compactRequest ?? false;
  }

  curate(context: ProcessorContext): Revision[] {
    const { event, evidence, current } = context;
    if (isSource(event.ref) || !evidence || evidence.layer !== "action_trace") {
      return [];
    }
    const row = this.store.get(event.ref) as MemoryRecord | undefined;
    if (!row || row.withdrawn) return [];
    const outcome = row.claims?.find((c) => c.predicate === this.outcomeClaim);
    if (!outcome || outcome.value !== true) return [];
    let title = evidence.title;
    if (this.compactRequest) {
      title = title.split(String.fromCharCode(10))[0].trim().slice(0, 200) || title;
    }
    const id = identity("action-example", refKey(event.ref));
    const prev = current(id);
    const expectedVersion = prev?.ref.version ?? 0;
    return [
      {
        operationId: identity("action-example-op", event.operationId, id),
        expectedVersion,
        record: {
          ref: new MemoryRefClass(event.ref.space, id, expectedVersion + 1),
          layer: "example",
          title,
          subject: evidence.subject,
          speaker: evidence.speaker,
          occurredAt: evidence.occurredAt,
          content: evidence.text,
          parents: [event.ref as MemoryRef],
          sources: evidence.sources,
          claims: row.claims,
        },
      },
    ];
  }
}

export class ActionExampleComposer implements EvidenceComposer {
  readonly replaceSources: boolean;
  readonly maxExamples: number;

  constructor(
    readonly delegate: EvidenceComposer,
    options: { replaceSources?: boolean; maxExamples?: number } = {},
  ) {
    this.replaceSources = options.replaceSources ?? true;
    this.maxExamples = positive(options.maxExamples ?? 2);
  }

  async compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<Evidence[]> {
    const selected = [...(await this.delegate.compose(request, ranked))];
    let deliveredExamples = selected.filter((item) => item.layer === "example").length;
    if (deliveredExamples >= this.maxExamples) return selected;
    if (!ranked.some((item) => item.layer === "example" && !isSource(item.ref))) {
      return selected;
    }
    let current = [...selected];
    let spent = current.reduce((sum, item, i) => sum + request.cost(item, i), 0);
    const budget = this.replaceSources ? Math.min(request.budget, spent) : request.budget;
    const deliveredRefs = new Set(current.map((item) => refKey(item.ref)));
    for (const example of ranked) {
      if (deliveredExamples >= this.maxExamples) break;
      if (
        example.layer !== "example" ||
        isSource(example.ref) ||
        example.spans?.length ||
        example.deliveryGroup?.length ||
        example.requestOnly ||
        deliveredRefs.has(refKey(example.ref))
      ) {
        continue;
      }
      const originals = new Map<string, number>();
      current.forEach((item, index) => {
        if (
          isSource(item.ref) &&
          !item.spans?.length &&
          !item.deliveryGroup?.length &&
          !item.requestOnly
        ) {
          originals.set(refKey(item.ref), index);
        }
      });
      const full = !this.replaceSources && current.length >= request.limit;
      const positions = new Set<number>();
      for (const s of example.sources) {
        const idx = originals.get(refKey(s));
        if (idx !== undefined) positions.add(idx);
      }
      if (!positions.size || full) continue;
      const first = Math.min(...positions);
      const removed = this.replaceSources ? positions : new Set<number>();
      const composed = [
        ...current.slice(0, first),
        example,
        ...current.slice(first).filter((_, offset) => !removed.has(first + offset)),
      ];
      const cost = composed.reduce((sum, item, i) => sum + request.cost(item, i), 0);
      if (cost > budget) continue;
      current = composed;
      spent = cost;
      deliveredExamples++;
      deliveredRefs.add(refKey(example.ref));
    }
    return current;
  }
}

export class ActionExampleTraceComposer implements EvidenceComposer {
  constructor(
    readonly delegate: EvidenceComposer,
    readonly store: SQLiteSemanticStore,
  ) {}

  async compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<Evidence[]> {
    const exampleParents = new Set<string>();
    for (const item of ranked) {
      if (item.layer === "example" && !isSource(item.ref)) {
        const rec = this.store.get(item.ref) as MemoryRecord | undefined;
        for (const p of rec?.parents ?? []) exampleParents.add(refKey(p));
      }
    }
    const filtered = ranked.filter((item) => !exampleParents.has(refKey(item.ref)));
    return [...(await this.delegate.compose(request, filtered))];
  }
}

export class ActionObservationExpander implements EvidenceExpander {
  constructor(
    readonly store: SQLiteSemanticStore,
    readonly maxObservations = 8,
  ) {
    positive(maxObservations);
  }

  async expand(
    _access: ReadScope,
    _query: string,
    evidence: readonly Evidence[],
  ): Promise<Expansion> {
    const extra: Ref[] = [];
    for (const item of evidence) {
      if (item.layer === "action_trace" || item.layer === "example") {
        extra.push(...item.sources);
        if (extra.length >= this.maxObservations) break;
      }
    }
    return { refs: unique(extra).slice(0, this.maxObservations) };
  }
}
