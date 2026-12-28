import { createHash } from "node:crypto";

export class PermissionDenied extends Error {}
export class VersionConflict extends Error {}
export class ProviderUnavailable extends Error {}
export type Json =
  string | boolean | number | null | Json[] | { [k: string]: Json };
/** JSON without lossy coercion (undefined, non-finite numbers, cycles or exotic objects). */
export function isJson(value: unknown, parents = new Set<object>()): value is Json {
  if (value === null || typeof value === "string" || typeof value === "boolean") return true;
  if (typeof value === "number") return Number.isFinite(value);
  if (typeof value !== "object" || parents.has(value)) return false;
  const proto = Object.getPrototypeOf(value);
  if (!Array.isArray(value) && proto !== Object.prototype && proto !== null) return false;
  parents.add(value);
  const ok = Array.isArray(value)
    ? Array.from(value).every(v => isJson(v, parents))
    : Object.values(value).every(v => isJson(v, parents));
  parents.delete(value);
  return ok;
}
export type TextSpan = { startChar: number; endChar: number };
export type Timestamp = string;
export type MaybePromise<T> = T | Promise<T>;
export const RECALL_CONTEXT = "recall.context";
export type RuntimeState = "new" | "starting" | "ready" | "draining" | "closed";
export type WaitFor = "accepted" | "published" | "indexed";
export const WaitFor = {
  ACCEPTED: "accepted",
  PUBLISHED: "published",
  INDEXED: "indexed",
} as const;
export function nonempty(value: unknown): asserts value is string {
  if (typeof value !== "string" || !value)
    throw new TypeError("Expected nonempty identifier");
}
export function positive(n: number) {
  if (!Number.isSafeInteger(n) || n < 1)
    throw new RangeError("Expected positive integer");
  return n;
}
export function time(value: Timestamp) {
  if (
    typeof value !== "string" ||
    !/(Z|[+-]\d\d:\d\d)$/i.test(value) ||
    !Number.isFinite(Date.parse(value))
  )
    throw new TypeError("Expected timestamp with timezone");
  return Date.parse(value);
}
export function identity(...parts: string[]) {
  // Match Python json.dumps(parts, ensure_ascii=False), including separators.
  return createHash("sha256")
    .update("[" + parts.map((p) => JSON.stringify(p)).join(", ") + "]")
    .digest("hex");
}
export class SpaceRef {
  constructor(
    readonly tenantId: string,
    readonly spaceId: string,
  ) {
    nonempty(tenantId);
    nonempty(spaceId);
    Object.freeze(this);
  }
}
export function spaceKey(s: SpaceRef) {
  nonempty(s.tenantId);
  nonempty(s.spaceId);
  return JSON.stringify([s.tenantId, s.spaceId]);
}
export class SourceRef {
  constructor(
    readonly space: SpaceRef,
    readonly connectionId: string,
    readonly sourceId: string,
    readonly sourceVersion: string,
  ) {
    refKey(this);
    Object.freeze(this);
  }
}
export class MemoryRef {
  constructor(
    readonly space: SpaceRef,
    readonly memoryId: string,
    readonly version: number,
  ) {
    refKey(this);
    Object.freeze(this);
  }
}
export type Ref = SourceRef | MemoryRef;
export const isSource = (r: Ref): r is SourceRef => "sourceId" in r;
export function objectKey(r: Ref) {
  spaceKey(r.space);
  if (isSource(r)) {
    nonempty(r.connectionId);
    nonempty(r.sourceId);
    nonempty(r.sourceVersion);
    if ("memoryId" in r) throw new TypeError("Ambiguous reference");
    return JSON.stringify(["source", r.connectionId, r.sourceId]);
  }
  nonempty(r.memoryId);
  positive(r.version);
  return JSON.stringify(["memory", r.memoryId]);
}
export function refKey(r: Ref) {
  return JSON.stringify([
    spaceKey(r.space),
    objectKey(r),
    isSource(r) ? r.sourceVersion : r.version,
  ]);
}
export function unique<T extends Ref>(refs: Iterable<T>): T[] {
  return [...new Map(Array.from(refs, (r) => [refKey(r), r])).values()];
}
function spaces(tenantId: string, values: Iterable<SpaceRef>) {
  const entries = new Map<string, SpaceRef>();
  for (const s of values) {
    if (s.tenantId !== tenantId)
      throw new PermissionDenied("Cross-tenant scope");
    entries.set(spaceKey(s), new SpaceRef(tenantId, s.spaceId));
  }
  return Object.freeze([...entries.values()]);
}
export class ReadScope {
  readonly readSpaces: readonly SpaceRef[];
  constructor(
    readonly tenantId: string,
    readonly principalId: string,
    readSpaces: Iterable<SpaceRef>,
  ) {
    nonempty(tenantId);
    nonempty(principalId);
    this.readSpaces = spaces(tenantId, readSpaces);
    if (new.target === ReadScope) Object.freeze(this);
  }
  canRead(space: SpaceRef) {
    return this.readSpaces.some((s) => spaceKey(s) === spaceKey(space));
  }
  narrow(selected: Iterable<SpaceRef>) {
    return new ReadScope(
      this.tenantId,
      this.principalId,
      Array.from(selected).filter((s) => this.canRead(s)),
    );
  }
  permits(ref: Ref, allowedRefs?: Iterable<Ref>) {
    return (
      this.canRead(ref.space) &&
      (allowedRefs === undefined ||
        Array.from(allowedRefs).some((r) => refKey(r) === refKey(ref)))
    );
  }
}
export class AccessContext extends ReadScope {
  readonly writeSpaces: readonly SpaceRef[];
  constructor(
    tenantId: string,
    principalId: string,
    readSpaces: Iterable<SpaceRef>,
    writeSpaces: Iterable<SpaceRef> = [],
  ) {
    super(tenantId, principalId, readSpaces);
    this.writeSpaces = spaces(tenantId, writeSpaces);
    Object.freeze(this);
  }
  requireWrite(space: SpaceRef) {
    if (!this.writeSpaces.some((s) => spaceKey(s) === spaceKey(space)))
      throw new PermissionDenied("Missing write grant");
  }
}
export interface Source {
  ref: SourceRef;
  locator?: Record<string, Json>;
  speaker: string;
  occurredAt?: Timestamp | null;
  text?: string | null;
  withdrawn?: boolean;
  recordedAt?: Timestamp;
}
export interface SourceQuery {
  connectionId: string;
  query: string;
  space: SpaceRef;
  parameters?: Record<string, Json>;
}
export interface SourcePolicy {
  persistReference: boolean;
  persistContent: boolean;
  indexContent: boolean;
  persistDerivations: boolean;
  recheckAccessOnUse: boolean;
}
export interface SourceConnection {
  connectionId: string;
  providerId: string;
  policy?: Partial<SourcePolicy>;
  config?: Record<string, Json>;
}
export type ReadStatus =
  "ok" | "denied" | "deleted" | "changed" | "no_content" | "unavailable";
export interface SourceReadResult {
  ref: SourceRef;
  status: ReadStatus;
  text?: string;
  actualVersion?: string;
}
export interface Claim {
  predicate: string;
  value: Json;
  qualifiers?: Record<string, Json>;
}
export interface SourceSelector {
  source: SourceRef;
  locator: TextSpan;
}
export interface SourceTimeWindow {
  connectionId: string;
  start?: Timestamp;
  stop?: Timestamp;
}
export type UseRestriction = string | SourceTimeWindow;
export interface SourcePositionRange {
  space: SpaceRef;
  connectionId: string;
  session: string | number;
  start: number;
  stop: number;
}
export interface ClaimQuery {
  predicate: string;
  subject?: string;
  qualifiers?: Record<string, Json>;
  textValue?: string;
}
export interface Expansion {
  refs: readonly Ref[];
  via?: readonly MemoryRef[];
  deliveryGroup?: readonly Ref[];
  anchor?: Ref;
}
export interface MemoryRecord {
  ref: MemoryRef;
  layer: string;
  title: string;
  subject: string;
  speaker: string;
  occurredAt?: Timestamp | null;
  content?: string | null;
  sources?: SourceRef[];
  parents?: MemoryRef[];
  claims?: Claim[];
  data?: Record<string, Json>;
  effectiveFrom?: Timestamp;
  effectiveUntil?: Timestamp;
  recordedAt?: Timestamp;
  withdrawn?: boolean;
  fileKey?: string;
  contentHash?: string;
  useRestrictions?: UseRestriction[];
  sourceSelectors?: SourceSelector[];
}
export interface Revision {
  record: MemoryRecord;
  expectedVersion: number;
  operationId: string;
}
export interface CommitReceipt {
  operationId: string;
  ref: Ref;
  seq: number;
}
export interface ChangeEvent extends CommitReceipt {
  previousRef?: Ref;
  causationId?: string;
  eventType: string;
  occurredAt: Timestamp;
}
export interface Evidence {
  layerStatus?: "invalid" | "unregistered";
  data?: Record<string, Json>;
  ref: Ref;
  text: string;
  title: string;
  subject: string;
  speaker: string;
  occurredAt?: Timestamp | null;
  score: number;
  sources: SourceRef[];
  layer?: string;
  spans?: TextSpan[];
  requestOnly?: boolean;
  sourceSelectors?: SourceSelector[];
  deliveryGroup?: Ref[];
  validFrom?: Timestamp;
  validUntil?: Timestamp;
  claims?: Claim[];
  locator?: Record<string, Json>;
  metadata?: Record<string, Json>;
}
export type CompositionReason =
  | "selected"
  | "source_deferred"
  | "item_limit"
  | "layer_limit"
  | "character_budget"
  | "source_speaker_budget"
  | "fact_version"
  | "fact_condition"
  | "example_replaced_source"
  | "example_source_unavailable"
  | "example_replaced_trace"
  | "example_parent_unavailable"
  | "observation_replaced_source"
  | "observation_supplemented";
export interface CompositionDecision {
  rank: number;
  layer: string | null;
  selectionPass: number;
  reason: CompositionReason;
  remaining: number;
  cost?: number | null;
  delivered?: boolean | null;
  inputRank?: number | null;
  attempt?: number | null;
}
export interface RecallRequest {
  access: ReadScope;
  query: string;
  budget: number;
  limit: number;
  allowedRefs?: readonly Ref[];
  at: Timestamp;
  historical: boolean;
  sourceQueries: readonly SourceQuery[];
  overhead?: (item: Evidence, index: number) => number;
  composition?: (decision: CompositionDecision, ref: Ref) => void;
  nextCompositionAttempt?: () => number;
  attributes?: Readonly<Record<string, string>>;
  uncoveredCitations?: ReadonlySet<string>;
  cost(item: Evidence, index: number): number;
}
export function createRecallRequest(
  params: Omit<RecallRequest, "cost">,
): RecallRequest {
  return {
    ...params,
    cost(item: Evidence, index: number) {
      const extra = params.overhead ? params.overhead(item, index) : 0;
      if (!Number.isSafeInteger(extra) || extra < 0)
        throw new RangeError("Invalid evidence formatting overhead");
      return Array.from(item.text).length + extra;
    },
  };
}
export interface ReadOptions {
  historical?: boolean;
  at?: Timestamp;
  allowedRefs?: readonly Ref[];
  query?: string;
}
export interface RecallOptions extends ReadOptions {
  limit?: number;
  sourceQueries?: SourceQuery[];
  overhead?: (e: Evidence, index: number) => number;
  trace?: RecallTrace;
  attributes?: Record<string, string>;
  layers?: readonly string[];
  expand?: boolean;
}
export interface ObserveOptions {
  waitFor?: WaitFor;
  processors?: string[];
  expectedPreviousVersions?: ReadonlyMap<SourceRef, string | null>;
}
export interface RecallTrace {
  channels?: Record<string, number>;
  delivered?: number;
  used?: number;
  stages?: [string, number][];
  composition?: CompositionDecision[];
  timingsMs?: Record<string, number[]>;
  hasRequestOnlyCandidates?: boolean;
}
export class OperationProgress {
  constructor(
    readonly receipt: CommitReceipt,
    readonly consumerOffsets: Record<string, number>,
  ) {}
  reached(consumer: string) {
    return (this.consumerOffsets[consumer] ?? 0) >= this.receipt.seq;
  }
}
export function validateRecord(row: MemoryRecord) {
  const {
    ref,
    sources = [],
    parents = [],
    effectiveFrom: start,
    effectiveUntil: end,
  } = row;
  refKey(ref);
  if (isSource(ref) || !/^[a-z][a-z0-9_-]*$/.test(row.layer))
    throw Error("Invalid memory type");
  for (const t of [row.occurredAt, start, end, row.recordedAt])
    if (t != null) time(t);
  if (start && end && time(start) >= time(end))
    throw Error("Invalid effective interval");
  if (row.fileKey != null || row.contentHash != null)
    throw Error("Body keys are assigned by the engine");
  if (row.withdrawn) {
    if (
      row.content ||
      sources.length ||
      parents.length ||
      row.claims?.length ||
      row.data !== undefined ||
      row.useRestrictions?.length ||
      row.sourceSelectors?.length
    )
      throw Error("Withdrawal cannot retain content");
    return;
  }
  if (row.data !== undefined && (!row.data || typeof row.data !== "object" || Array.isArray(row.data) || !isJson(row.data)))
    throw Error("Invalid layer data");
  nonempty(row.title);
  nonempty(row.content);
  if (!sources.length && !parents.length)
    throw Error("Memory requires evidence");
  if (sources.some((r) => !isSource(r)) || parents.some(isSource))
    throw Error("Invalid evidence type");
  for (const dep of [...sources, ...parents]) {
    refKey(dep);
    if (spaceKey(dep.space) !== spaceKey(ref.space))
      throw new PermissionDenied("Cross-space dependency");
  }
  for (const { source, locator } of row.sourceSelectors ?? []) {
    if (
      !sources.some((r) => refKey(r) === refKey(source)) ||
      !Number.isSafeInteger(locator.startChar) ||
      locator.startChar < 0 ||
      locator.startChar >= positive(locator.endChar)
    )
      throw Error("Invalid source selector");
  }
}
