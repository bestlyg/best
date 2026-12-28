import type { Candidate } from "./fusion.mjs";
import type { TextChunk } from "./chunking.mjs";
import type {
  AccessContext,
  ChangeEvent,
  ClaimQuery,
  CommitReceipt,
  Evidence,
  Expansion,
  Json,
  MaybePromise,
  MemoryRecord,
  ReadScope,
  RecallRequest,
  Ref,
  Revision,
  Source,
  SourceConnection,
  SourceQuery,
  SourceReadResult,
  SpaceRef,
  TextSpan,
  UseRestriction,
} from "./models.mjs";
import type { VectorChunk } from "./storage.mjs";

export class ModelOutputLimitError extends Error {}

export interface MemoryFileStore {
  putImmutable(
    content: string,
  ): Promise<readonly [key: string, digest: string]>;
  read(key: string, digest: string): Promise<string>;
}

export interface SourceProvider {
  providerId: string;
  validateLocator?(locator: Record<string, Json>): void;
  readMany(
    connection: SourceConnection,
    rows: readonly Source[],
    scope: ReadScope,
  ): Promise<readonly SourceReadResult[]>;
  query?(
    connection: SourceConnection,
    request: SourceQuery,
    scope: ReadScope,
  ): Promise<readonly Source[]>;
}

export interface EmbeddingModel {
  embed(texts: readonly string[]): Promise<readonly (readonly number[])[]>;
  embedQuery?(query: string): Promise<readonly number[]>;
}

export interface Model {
  generate?(task: string, input: Json): Promise<Json>;
  complete?(system: string, prompt: string): Promise<string>;
  completeJson?(
    system: string,
    prompt: string,
    schema: Record<string, unknown>,
  ): Promise<Json>;
  isTemporarilyUnavailable?(error: unknown): boolean;
}

export async function callModelComplete(
  model: Model,
  system: string,
  prompt: string,
  fallbackTask = "complete",
): Promise<string> {
  if (typeof model.complete === "function") {
    return model.complete(system, prompt);
  }
  if (typeof model.generate === "function") {
    const out = await model.generate(fallbackTask, { system, prompt });
    if (typeof out === "string") return out;
    return JSON.stringify(out);
  }
  throw Error("Model implements neither complete nor generate");
}

export async function callModelJson(
  model: Model,
  system: string,
  prompt: string,
  schema: Record<string, unknown>,
  fallbackTask = "json",
  fallbackInput?: Json,
): Promise<Json> {
  if (typeof model.completeJson === "function") {
    return model.completeJson(system, prompt, schema);
  }
  if (typeof model.generate === "function") {
    return model.generate(
      fallbackTask,
      fallbackInput ?? { system, prompt, schema: schema as Json },
    );
  }
  if (typeof model.complete === "function") {
    const raw = await model.complete(system, prompt);
    return JSON.parse(raw) as Json;
  }
  throw Error("Model implements neither completeJson nor generate");
}

export interface PairScorer {
  score(query: string, texts: readonly string[]): Promise<readonly number[]>;
}

export interface Ranker {
  rank(
    query: string,
    candidates: readonly Evidence[],
    budget?: number,
  ): Promise<readonly (Ref | Evidence)[]>;
  rankScoped?(
    access: ReadScope,
    query: string,
    candidates: readonly Evidence[],
    budget: number,
  ): Promise<readonly Evidence[]>;
}

export interface Retriever {
  retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<readonly Candidate[]>;
  search?(
    access: ReadScope,
    query: string,
    limit: number,
  ): Promise<readonly Candidate[]>;
  searchScoped?(
    access: ReadScope,
    query: string,
    limit: number,
    allowedRefs?: readonly Ref[],
  ): Promise<readonly Candidate[]>;
}

export interface VectorIndex {
  upsert(ref: Ref, chunks: readonly VectorChunk[]): MaybePromise<void>;
  remove(ref: Ref): MaybePromise<void>;
  search(
    scope: ReadScope,
    queryVector: readonly number[],
    limit: number,
    allowedRefs?: readonly Ref[],
  ): MaybePromise<readonly Candidate[]>;
  close?(): MaybePromise<void>;
}

export interface PassageMeter {
  fits(text: string): boolean;
}

export interface PassageFeatures {
  extract(text: string): Set<string>;
}

export interface PassageChunk extends TextChunk {
  coversSource?: boolean;
  sourceChars?: number;
  speaker?: string;
}

export interface PassageEntry {
  ref: Ref;
  chunks: readonly PassageChunk[];
}

export interface PassageFilter {
  readonly usesModel?: boolean;
  select(
    query: string,
    passages: ReadonlyMap<string, PassageEntry>,
  ): Promise<ReadonlyMap<string, readonly TextSpan[]> | null>;
}

export interface LexicalLocator {
  locate(
    text: string,
    weights: ReadonlyMap<string, number>,
    options: { width: number; overlap: number; limit: number },
  ): readonly TextSpan[];
}

export interface ExcerptLocator {
  start(
    text: string,
    query: string,
    budget: number,
    spans?: readonly TextSpan[],
  ): number;
}

export interface OverflowStrategy {
  excerpt(
    query: string,
    item: Evidence,
    available: number,
  ): Evidence | undefined;
}

export interface SpanSelector {
  select(
    query: string,
    item: Evidence,
    spans: readonly TextSpan[],
    budget: number,
  ): Promise<readonly TextSpan[]>;
}

export interface SpanContext {
  expand(text: string, span: TextSpan, window?: TextSpan): TextSpan;
}

export interface EvidenceComposer {
  compose(
    request: RecallRequest,
    ranked: readonly Evidence[],
  ): Promise<readonly Evidence[]>;
}

export interface CompositionPolicy {
  choose(
    request: RecallRequest,
    candidates: readonly Evidence[],
  ): Promise<{
    composer: EvidenceComposer;
    filters?: readonly PassageFilter[];
  }>;
}

export interface EvidenceExpander {
  expand(
    access: ReadScope,
    query: string,
    evidence: readonly Evidence[],
    allowedRefs?: readonly Ref[],
  ): Promise<Expansion>;
}

export interface RecallPlanner {
  nextQuery(
    query: string,
    history: readonly string[],
    evidence: readonly Evidence[],
  ): Promise<string | null>;
}

export interface ClaimQueryPlanner {
  plan(query: string): Promise<readonly ClaimQuery[]>;
}

export interface RecallRouting {
  shouldUseVector?(request: RecallRequest): boolean;
  shouldUseOverflow?(
    request: RecallRequest,
    candidates: readonly Evidence[],
  ): boolean;
  observe?(event: ChangeEvent): void;
}

export interface EligibilityPolicy {
  filter(
    query: string,
    restrictions: readonly UseRestriction[],
    candidates: readonly Evidence[],
  ): Promise<readonly Evidence[]>;
}

export interface DependencyPolicy {
  validate(record: MemoryRecord, parents: readonly MemoryRecord[]): void;
}

export interface ObservationApplicability {
  allows(
    request: RecallRequest,
    locator: Readonly<Record<string, Json>>,
  ): boolean;
}

export interface ProcessorContext {
  event: ChangeEvent;
  current: (memoryId: string) => MemoryRecord | undefined;
  evidence?: Evidence;
}

export interface SpaceProcessor {
  readonly sourceOnly?: boolean;
  process(context: ProcessorContext): MaybePromise<readonly Revision[]>;
  run?(
    engine: unknown,
    access: AccessContext,
    space: SpaceRef,
    name: string,
  ): Promise<CommitReceipt[]>;
}

export interface SourceReviewer {
  review(context: ProcessorContext): MaybePromise<readonly Revision[]>;
  reviewBatch?(
    contexts: readonly ProcessorContext[],
  ): MaybePromise<readonly Revision[]>;
}

export interface MemoryCurator {
  curate(context: ProcessorContext): MaybePromise<readonly Revision[]>;
  curateBatch?(
    contexts: readonly ProcessorContext[],
  ): MaybePromise<readonly Revision[]>;
}

export interface SupportSelector {
  select(
    anchor: MemoryRecord,
    candidates: readonly MemoryRecord[],
    budget: number,
  ): readonly MemoryRecord[];
}

export interface SummaryGrouping {
  width(remaining: number, groupsLeft: number, fanout: number): number;
}

export interface RevisionSelector {
  select(
    revisions: readonly Revision[],
    context: ProcessorContext,
  ): Promise<readonly Revision[]>;
}

export interface FactSubjectResolver {
  resolve(source: Source, statement: string): string;
}

export interface FactPredicateMap {
  normalize(predicate: string): string;
  aliases(predicate: string): readonly string[];
}

export interface FactResolver {
  select(
    rows: readonly MemoryRecord[],
    context?: Record<string, string>,
  ): MemoryRecord[];
}

export interface ProcessingSchedule {
  space: SpaceRef;
  processor: string;
  intervalMs: number;
  mode?: "on_change" | "always";
}

export interface Notification {
  name: string;
  space?: SpaceRef;
  refs?: Ref[];
  seq?: number;
}

export type Authorize = (space: SpaceRef) => Promise<AccessContext>;
