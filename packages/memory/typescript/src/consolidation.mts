import type { MemoryEngine } from "./engine.mjs";
import { type Model, callModelComplete } from "./ports.mjs";
import {
  type Ref,
  type Evidence,
  type AccessContext,
  MemoryRef,
  identity,
  refKey,
  nonempty,
  positive,
  isSource,
  unique,
  spaceKey,
  PermissionDenied,
} from "./models.mjs";
export interface SummaryConfig {
  generation: string;
  fanout?: number;
  maxInputChars?: number;
  subject?: string;
  guidance?: string;
  nodeTargetChars?: number;
}
export class SummaryInputBudgetError extends RangeError {}
export interface SummaryDeliveryBudget {
  limit: number;
  maxChars: number;
  /** Also consider the remaining text length when selecting each pass's group size. */
  groupByCharacterBudget?: boolean;
}

/** Persist a summary tree. Every node depends on the precise versions consumed by its model call. */
export async function compact(
  engine: MemoryEngine,
  access: AccessContext,
  refs: readonly Ref[],
  model: Model,
  config: SummaryConfig,
) {
  return (
    await compactTree(engine, access, refs, model, config)
  )[0] as MemoryRef;
}

/** Retain an ordered set of evidence versions within the delivery budget. */
export async function compactFrontier(
  engine: MemoryEngine,
  access: AccessContext,
  refs: readonly Ref[],
  model: Model,
  config: SummaryConfig,
  budget: SummaryDeliveryBudget,
): Promise<Ref[]> {
  return compactTree(engine, access, refs, model, config, {
    limit: positive(budget.limit),
    maxChars: positive(budget.maxChars),
    groupByCharacterBudget: budget.groupByCharacterBudget,
  });
}

function charCount(text: string): number {
  let size = 0;
  for (const _character of text) size++;
  return size;
}

function summaryPayload(texts: readonly string[], target?: number) {
  return JSON.stringify({ texts, target: target ?? null });
}

async function compactTree(
  engine: MemoryEngine,
  access: AccessContext,
  refs: readonly Ref[],
  model: Model,
  config: SummaryConfig,
  budget?: SummaryDeliveryBudget,
): Promise<Ref[]> {
  return engine.request(async () => {
    const fanout = positive(config.fanout ?? 4),
      max = positive(config.maxInputChars ?? 16000);
    nonempty(config.generation);
    if (fanout < 2 || !refs.length || unique(refs).length !== refs.length)
      throw Error("Invalid summary fanout or inputs");
    const space = refs[0].space;
    access.requireWrite(space);
    if (refs.some((r) => spaceKey(r.space) !== spaceKey(space)))
      throw new PermissionDenied("Summary requires a single space");
    const readInputs = async (group: readonly Ref[]): Promise<Evidence[]> => {
      const evidence = await engine.readEvidenceBatch(access, group);
      if (
        evidence.length !== group.length ||
        evidence.some(
          (e, i) =>
            refKey(e.ref) !== refKey(group[i]) ||
            e.requestOnly ||
            !engine.sources.allowsModel(e.sources),
        )
      )
        throw new PermissionDenied("Ineligible summary input");
      return evidence;
    };
    const summarize = async (group: Ref[], target = config.nodeTargetChars) => {
      const evidence = await readInputs(group);
      const id = identity(
        budget ? "summary-frontier" : "summary",
        config.generation,
        config.subject ?? "",
        config.guidance ?? "",
        ...(budget ? [String(target ?? "")] : []),
        ...group.map(refKey),
      );
      const ref = new MemoryRef(space, id, 1);
      const old = engine.store.current(ref);
      if (old) {
        if (
          refKey(old.ref) !== refKey(ref) ||
          !(await engine.readEvidence(access, ref))
        )
          throw new PermissionDenied("Summary no longer available");
        return ref;
      }
      const texts = evidence.map((e) => e.text);
      const payload = summaryPayload(texts, target);
      const inputSize = budget
        ? charCount(payload)
        : texts.reduce((n, s) => n + charCount(s), 0);
      if (inputSize > max)
        throw new SummaryInputBudgetError("Summary input exceeds budget");
      const content = await callModelComplete(
        model,
        `Summarize the following evidence accurately. ${config.guidance ?? ""}`,
        payload,
      );
      nonempty(content);
      if (target && charCount(content) > target)
        throw new SummaryInputBudgetError("Summary output exceeds budget");
      await engine.publish(access, {
        expectedVersion: 0,
        operationId: id,
        record: {
          ref,
          layer: "summary",
          title: "Summary",
          subject: config.subject ?? "",
          speaker: access.principalId,
          content,
          sources: group.filter(isSource),
          parents: group.filter((r): r is MemoryRef => !isSource(r)),
        },
      });
      return ref;
    };
    let level = structuredClone([...refs]);
    if (budget) {
      while (true) {
        const evidence = await readInputs(level);
        const lengths = evidence.map((item) => charCount(item.text));
        let remainingChars = lengths.reduce((total, size) => total + size, 0);
        if (level.length <= budget.limit && remainingChars <= budget.maxChars)
          return level;
        if (level.length === 1) {
          const target = Math.min(
            budget.maxChars,
            config.nodeTargetChars ?? budget.maxChars,
          );
          return [await summarize(level, target)];
        }
        const width = Math.min(
          fanout,
          Math.max(
            2,
            Math.ceil(level.length / budget.limit),
            budget.groupByCharacterBudget
              ? Math.ceil(remainingChars / budget.maxChars)
              : 1,
          ),
        );
        const encoded = evidence.map((item) =>
          charCount(JSON.stringify(item.text)),
        );
        const overhead = charCount(summaryPayload([], config.nodeTargetChars));
        const next: Ref[] = [];
        for (let start = 0; start < level.length;) {
          let end = start + 1;
          let inputSize = overhead + encoded[start];
          while (end < level.length && end - start < width) {
            inputSize += encoded[end] + 1;
            if (inputSize > max) break;
            end++;
          }
          if (end - start === 1) {
            next.push(level[start]);
          } else {
            const merged = await summarize(level.slice(start, end));
            const [summary] = await readInputs([merged]);
            remainingChars +=
              charCount(summary.text) -
              lengths.slice(start, end).reduce((a, b) => a + b, 0);
            next.push(merged);
          }
          if (
            next.length + level.length - end <= budget.limit &&
            remainingChars <= budget.maxChars
          ) {
            next.push(...level.slice(end));
            break;
          }
          start = end;
        }
        if (next.length === level.length)
          throw new SummaryInputBudgetError(
            "No adjacent summary inputs fit the budget",
          );
        level = next;
      }
    }
    while (level.length > fanout) {
      const next: Ref[] = [];
      const groups = Math.ceil(level.length / fanout);
      let start = 0;
      for (let i = 0; i < groups; i++) {
        const width = Math.ceil((level.length - start) / (groups - i));
        const group = level.slice(start, start + width);
        next.push(width === 1 ? group[0] : await summarize(group));
        start += width;
      }
      level = next;
    }
    return [await summarize(level)];
  });
}
