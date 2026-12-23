import type { Candidate } from "./fusion.mjs";
import type {
  AccessContext,
  ChangeEvent,
  Evidence,
  MaybePromise,
  MemoryRecord,
  ReadScope,
  Ref,
  Revision,
  Source,
  SourceConnection,
  SourceQuery,
  SourceReadResult,
  SpaceRef,
  Json,
} from "./models.mjs";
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
}
export interface Model {
  generate(task: string, input: Json): Promise<Json>;
}
export interface Ranker {
  rank(query: string, candidates: readonly Evidence[]): Promise<readonly Ref[]>;
}
export interface Retriever {
  retrieve(
    query: string,
    scope: ReadScope,
    limit: number,
  ): Promise<readonly Candidate[]>;
}
export interface ProcessorContext {
  event: ChangeEvent;
  current: (memoryId: string) => MemoryRecord | undefined;
  evidence?: Evidence;
}
export interface SpaceProcessor {
  readonly sourceOnly?: boolean;
  process(context: ProcessorContext): MaybePromise<readonly Revision[]>;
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
