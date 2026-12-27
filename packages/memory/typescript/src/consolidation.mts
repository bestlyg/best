import type { MemoryEngine } from "./engine.mjs";
import { type Model, callModelComplete } from "./ports.mjs";
import {
  type Ref,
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
/** Persist a summary tree. Every node depends on the precise versions consumed by its model call. */
export async function compact(
  engine: MemoryEngine,
  access: AccessContext,
  refs: readonly Ref[],
  model: Model,
  config: SummaryConfig,
) {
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
    const summarize = async (group: Ref[]) => {
      const evidence = await engine.readEvidenceBatch(access, group);
      if (
        evidence.length !== group.length ||
        evidence.some(
          (e) => e.requestOnly || !engine.sources.allowsModel(e.sources),
        )
      )
        throw new PermissionDenied("Ineligible summary input");
      const id = identity(
        "summary",
        config.generation,
        config.subject ?? "",
        config.guidance ?? "",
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
      if (texts.reduce((n, s) => n + Array.from(s).length, 0) > max)
        throw new SummaryInputBudgetError("Summary input exceeds budget");
      const content = model.generate
        ? await model.generate("summarize", {
            texts,
            guidance: config.guidance ?? "",
            target: config.nodeTargetChars ?? null,
          })
        : await callModelComplete(
            model,
            `Summarize the following evidence accurately. ${config.guidance ?? ""}`,
            JSON.stringify({ texts, target: config.nodeTargetChars ?? null }),
            "summarize",
          );
      nonempty(content);
      if (
        config.nodeTargetChars &&
        Array.from(content).length > config.nodeTargetChars
      )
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
    return summarize(level);
  });
}
