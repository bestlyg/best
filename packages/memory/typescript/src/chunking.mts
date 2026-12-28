import { type Evidence, type TextSpan, positive } from "./models.mjs";
import { chunks } from "./text.mjs";

export interface TextChunk extends TextSpan {
  text: string;
  embeddingContext?: string;
}
export interface Chunker {
  chunks(evidence: Evidence, limit?: number): readonly TextChunk[];
}
export function embeddingText(part: TextChunk) {
  return part.embeddingContext
    ? part.embeddingContext + "\n" + part.text
    : part.text;
}
export class WholeTextChunker implements Chunker {
  chunks(evidence: Evidence) {
    return evidence.text
      ? [
          {
            startChar: 0,
            endChar: Array.from(evidence.text).length,
            text: evidence.text,
          },
        ]
      : [];
  }
}
export class SlidingTextChunker implements Chunker {
  constructor(
    readonly maxChars = 1000,
    readonly overlap = 200,
  ) {
    chunks("", maxChars, overlap);
  }
  chunks(evidence: Evidence, limit?: number) {
    return chunks(evidence.text, this.maxChars, this.overlap, limit);
  }
}
export class ContextualChunker implements Chunker {
  constructor(readonly delegate: Chunker) {}
  chunks(e: Evidence, limit?: number) {
    const prefix = [
      e.layer ? "Title: " + e.title : "",
      "Speaker: " + e.speaker,
      e.subject !== e.speaker ? "Subject: " + e.subject : "",
      e.occurredAt ? "Time: " + e.occurredAt : "",
    ];
    return this.delegate
      .chunks(e, limit)
      .map((p) => ({
        ...p,
        embeddingContext: [...prefix, p.embeddingContext]
          .filter(Boolean)
          .join("\n"),
      }));
  }
}
export class MeasuredChunker implements Chunker {
  constructor(
    readonly delegate: Chunker,
    readonly fits: (text: string) => boolean,
    readonly maxParts = 4096,
  ) {
    positive(maxParts);
  }
  chunks(e: Evidence) {
    const accepted: TextChunk[] = [],
      pending = [...this.delegate.chunks(e)].reverse();
    while (pending.length) {
      if (accepted.length + pending.length > this.maxParts)
        throw Error("Chunk limit exceeded");
      const part = pending.pop()!;
      const fits = this.fits(embeddingText(part));
      if (typeof fits !== "boolean")
        throw TypeError("Expected a boolean meter");
      if (fits) {
        accepted.push(part);
        continue;
      }
      const chars = Array.from(part.text),
        mid = Math.floor(chars.length / 2);
      if (!mid)
        throw Error("Cannot encode even a single character with context");
      const cut = part.startChar + mid;
      pending.push(
        { ...part, startChar: cut, text: chars.slice(mid).join("") },
        { ...part, endChar: cut, text: chars.slice(0, mid).join("") },
      );
    }
    return accepted;
  }
}
