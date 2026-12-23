import {
  type Revision,
  type Claim,
  type MemoryRecord,
  MemoryRef,
  identity,
  isSource,
  refKey,
  nonempty,
} from "./models.mjs";
import type { Model, ProcessorContext, SpaceProcessor } from "./ports.mjs";

/** Always use a stable logical ID across source edits and withdrawals. */
export class EpisodeProcessor implements SpaceProcessor {
  readonly sourceOnly = true;
  process({ event, current, evidence }: ProcessorContext): Revision[] {
    const { ref } = event;
    if (!isSource(ref)) return [];
    const id = identity("episode", ref.connectionId, ref.sourceId);
    const previous = current(id);
    if (!evidence && (!previous || previous.withdrawn)) return [];
    if (evidence && previous?.sources?.some((s) => refKey(s) === refKey(ref)))
      return [];
    const expectedVersion = previous?.ref.version ?? 0;
    const record: MemoryRecord = {
      ref: new MemoryRef(ref.space, id, expectedVersion + 1),
      title: "Observed exchange",
      layer: "episode",
      subject: evidence?.speaker ?? "",
      speaker: evidence?.speaker ?? "",
      occurredAt: evidence?.occurredAt,
      withdrawn: !evidence,
      content: evidence?.text,
      sources: evidence ? [ref] : [],
    };
    return [
      {
        record,
        operationId: identity("review", event.operationId, id),
        expectedVersion,
      },
    ];
  }
}
/** The host model proposes values. Only verbatim spans in the given source can support a fact. */
export class FactProcessor implements SpaceProcessor {
  readonly sourceOnly = true;
  constructor(readonly model: Model) {}
  async process({ event, evidence }: ProcessorContext) {
    if (!isSource(event.ref) || !evidence) return [];
    const output = await this.model.generate("facts", {
      text: evidence.text,
      speaker: evidence.speaker,
    });
    if (!Array.isArray(output))
      throw Error("Expected an array of fact proposals");
    const revisions: Revision[] = [];
    for (const proposal of output) {
      if (!proposal || typeof proposal !== "object" || Array.isArray(proposal))
        throw Error("Invalid fact proposal");
      const { subject, predicate, value, quote } = proposal;
      nonempty(subject);
      nonempty(predicate);
      nonempty(quote);
      const offset = evidence.text.indexOf(quote);
      if (offset === -1) throw Error("Unsupported fact quotation");
      const startChar = Array.from(evidence.text.slice(0, offset)).length;
      const key = identity(
        "fact",
        event.operationId,
        subject,
        predicate,
        JSON.stringify(value),
        quote,
      );
      const claim: Claim = { predicate, value };
      revisions.push({
        operationId: key,
        expectedVersion: 0,
        record: {
          ref: new MemoryRef(event.ref.space, key, 1),
          layer: "fact",
          subject,
          speaker: evidence.speaker,
          title: predicate,
          content: quote,
          claims: [claim],
          sources: [event.ref],
          occurredAt: evidence.occurredAt,
          sourceSelectors: [
            {
              source: event.ref,
              locator: {
                startChar,
                endChar: startChar + Array.from(quote).length,
              },
            },
          ],
        },
      });
    }
    return revisions;
  }
}
