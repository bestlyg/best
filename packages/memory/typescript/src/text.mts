import {
  type Evidence,
  type Json,
  type RecallOptions,
  type SourceSelector,
  type TextSpan,
  positive,
  refKey,
} from "./models.mjs";

const NL = String.fromCharCode(10);
const CR = String.fromCharCode(13);
const TAB = String.fromCharCode(9);
const BS = String.fromCharCode(92);

const TERM_RE = /[a-z0-9]+|[\u3400-\u9fff]/gu;
const SOURCE_BREAK_RE = new RegExp(NL + "|[。！？!?]|" + BS + ".(?=" + BS + "s)", "gu");
const SOURCE_INITIALLED_NAME_RE = new RegExp(
  BS + "b(?:(?:[A-Z]" + BS + ".[ " + TAB + "]*)+[A-Z]" + BS + ".[ " + TAB + "]+[A-Z][a-z]+|[A-Z]" + BS + ".[ " + TAB + "]+[A-Z][a-z]+[ " + TAB + "]+[A-Z][a-z]+)" + BS + "b",
  "g",
);
const SOURCE_LIST_MARKER_RE = new RegExp("^[ " + TAB + "]*[0-9]+" + BS + ".$");
const SOURCE_INLINE_CONTENT_RE = new RegExp("^[ " + TAB + "]+[^ " + TAB + CR + NL + "]");

export const SPAN_SEPARATOR = NL + "…" + NL;

export function codePointLength(text: string): number {
  return text.length - (text.match(/[\u{10000}-\u{10FFFF}]/gu)?.length ?? 0);
}

/** @internal Look up UTF-16 offsets for a source indexed in Unicode code points. */
export function codePointBoundaries(text: string): number[] {
  const offsets = [0];
  let offset = 0;
  for (const character of text) {
    offset += character.length;
    offsets.push(offset);
  }
  return offsets;
}

/** @internal Convert a chunk's source coordinates to the native JavaScript string range. */
export function utf16Span(span: TextSpan, boundaries: readonly number[]): TextSpan {
  const startChar = boundaries[span.startChar];
  const endChar = boundaries[span.endChar];
  if (startChar === undefined || endChar === undefined || startChar >= endChar)
    throw new RangeError("Invalid source range in Unicode code points");
  return { startChar, endChar };
}

export function sliceCodePoints(
  text: string,
  startChar: number,
  endChar?: number,
): string {
  return Array.from(text).slice(startChar, endChar).join("");
}

/** @internal Convert a matched quotation to a locator in source code points. */
export function sourceQuoteSpan(text: string, quote: string, offset: number): TextSpan | undefined {
  if (!quote || offset < 0) return undefined;
  const startChar = codePointLength(text.slice(0, offset));
  const endChar = startChar + codePointLength(quote);
  if (sliceCodePoints(text, startChar, endChar) !== quote) return undefined;
  return { startChar, endChar };
}

export function terms(text: string, span?: TextSpan): string[] {
  if (!span) {
    return text.toLowerCase().match(TERM_RE) ?? [];
  }
  const { startChar, endChar } = span;
  const left = text.slice(Math.max(0, startChar - 1), startChar).toLowerCase();
  const body = text.slice(startChar, endChar).toLowerCase();
  const right = text.slice(endChar, endChar + 1).toLowerCase();
  const combined = left + body + right;
  const out: string[] = [];
  for (const m of combined.matchAll(TERM_RE)) {
    const start = m.index ?? 0;
    const end = start + m[0].length;
    if (start >= left.length && end <= left.length + body.length) {
      out.push(m[0]);
    }
  }
  return out;
}

export function* termPositions(
  text: string,
  vocabulary?: ReadonlySet<string>,
): Generator<[string, number, number]> {
  const folded = text.toLowerCase();
  if (folded.length === text.length) {
    for (const m of folded.matchAll(TERM_RE)) {
      const token = m[0];
      if (!vocabulary || vocabulary.has(token)) {
        const start = m.index ?? 0;
        yield [token, start, start + token.length];
      }
    }
    return;
  }
  const offsets: number[] = [];
  for (let i = 0; i < text.length; i++) {
    const lowered = text[i].toLowerCase();
    for (let j = 0; j < lowered.length; j++) offsets.push(i);
  }
  for (const m of folded.matchAll(TERM_RE)) {
    const token = m[0];
    if (!vocabulary || vocabulary.has(token)) {
      const start = m.index ?? 0;
      yield [token, offsets[start], offsets[start + token.length - 1] + 1];
    }
  }
}

export function isTermBoundary(text: string, offset: number): boolean {
  if (offset <= 0 || offset >= text.length) return true;
  const left = text[offset - 1].toLowerCase();
  const right = text[offset].toLowerCase();
  const pair = left[left.length - 1] + right[0];
  const m = pair.match(TERM_RE);
  return !(m && m.length === 1 && m[0] === pair);
}

export function uniqueQuoteSpan(
  text: string,
  quote: string,
  window?: TextSpan,
): TextSpan | undefined {
  if (!quote) return undefined;
  let lower = window ? window.startChar : 0;
  const upper = window ? window.endChar : text.length;
  let found: TextSpan | undefined;
  while (lower < upper) {
    const idx = text.indexOf(quote, lower);
    if (idx < 0 || idx + quote.length > upper) break;
    const end = idx + quote.length;
    if (isTermBoundary(text, idx) && isTermBoundary(text, end)) {
      if (found) return undefined;
      found = { startChar: idx, endChar: end };
    }
    lower = idx + 1;
  }
  return found;
}

export function containsTerm(
  text: string,
  literal: string,
  options: { ignoreCase?: boolean; window?: TextSpan } = {},
): boolean {
  if (!literal) return false;
  const start = options.window ? options.window.startChar : 0;
  const stop = options.window ? options.window.endChar : text.length;
  const haystack = options.ignoreCase ? text.toLowerCase() : text;
  const needle = options.ignoreCase ? literal.toLowerCase() : literal;
  let pos = start;
  while (pos < stop) {
    const idx = haystack.indexOf(needle, pos);
    if (idx < 0 || idx + needle.length > stop) return false;
    if (isTermBoundary(text, idx) && isTermBoundary(text, idx + needle.length))
      return true;
    pos = idx + 1;
  }
  return false;
}

export function inverseFrequencyQueryScores(
  query: string,
  candidates: readonly string[],
): number[] {
  const queryTerms = new Set(terms(query));
  const matches = candidates.map((text) => {
    const present = new Set<string>();
    for (const t of terms(text)) if (queryTerms.has(t)) present.add(t);
    return present;
  });
  const frequency = new Map<string, number>();
  for (const hit of matches) {
    for (const word of hit) {
      frequency.set(word, (frequency.get(word) ?? 0) + 1);
    }
  }
  const weights = new Map<string, number>();
  for (const [word, count] of frequency) {
    weights.set(word, Math.log((matches.length + 1) / (count + 1)));
  }
  return matches.map((hit) => {
    let sum = 0;
    for (const word of hit) sum += weights.get(word) ?? 0;
    return sum;
  });
}

export function scoringText(item: Evidence): string {
  return [item.speaker, item.subject, item.occurredAt ?? "", item.text].join(NL);
}

export function textSelectorSpan(
  locator: Record<string, unknown>,
): TextSpan | undefined {
  const keys = Object.keys(locator);
  if (keys.length === 2 && "startChar" in locator && "endChar" in locator) {
    const s = locator.startChar,
      e = locator.endChar;
    if (Number.isSafeInteger(s) && Number.isSafeInteger(e))
      return { startChar: s as number, endChar: e as number };
  }
  if (keys.length === 2 && "start_char" in locator && "end_char" in locator) {
    const s = locator.start_char,
      e = locator.end_char;
    if (Number.isSafeInteger(s) && Number.isSafeInteger(e))
      return { startChar: s as number, endChar: e as number };
  }
  return undefined;
}

export function uncoveredTextCitations(
  windows: ReadonlyMap<string, readonly TextSpan[]>,
  selectors?: readonly SourceSelector[],
): Set<string> {
  const cited = new Set<string>();
  const covered = new Set<string>();
  for (const selector of selectors ?? []) {
    const key = refKey(selector.source);
    const spans = windows.get(key);
    const span = textSelectorSpan(
      selector.locator as unknown as Record<string, unknown>,
    );
    if (spans && span) {
      cited.add(key);
      if (
        spans.some(
          (w) => w.startChar <= span.startChar && span.endChar <= w.endChar,
        )
      ) {
        covered.add(key);
      }
    }
  }
  const result = new Set<string>();
  for (const k of cited) if (!covered.has(k)) result.add(k);
  return result;
}

function* sourceSentenceEnds(
  text: string,
  start: number,
  stop: number,
  names: readonly [number, number][],
): Generator<number> {
  const namePeriods = new Set<number>();
  for (const [left, right] of names) {
    for (let offset = left; offset < right; offset++) {
      if (text[offset] === ".") namePeriods.add(offset + 1);
    }
  }
  const slice = text.slice(start, stop);
  let cur = start;
  for (const m of slice.matchAll(SOURCE_BREAK_RE)) {
    const end = start + (m.index ?? 0) + m[0].length;
    if (end <= cur) continue;
    if (namePeriods.has(end)) continue;
    if (
      SOURCE_LIST_MARKER_RE.test(text.slice(cur, end)) &&
      SOURCE_INLINE_CONTENT_RE.test(text.slice(end, Math.min(stop, end + 64)))
    ) {
      continue;
    }
    yield end;
    cur = end;
  }
}

export function sourceWindowCutter(
  text: string,
): (lower: number, upper: number) => number {
  const names: [number, number][] = [];
  for (const m of text.matchAll(SOURCE_INITIALLED_NAME_RE)) {
    const s = m.index ?? 0;
    names.push([s, s + m[0].length]);
  }
  const sentenceEnds = [...sourceSentenceEnds(text, 0, text.length, names)];
  const allowed = (position: number) => {
    for (let i = names.length - 1; i >= 0; i--) {
      if (names[i][0] < position) return position >= names[i][1];
    }
    return true;
  };
  return (lower: number, upper: number) => {
    let bestSentence = -1;
    for (const end of sentenceEnds) {
      if (end <= upper) bestSentence = end;
      else break;
    }
    if (bestSentence > lower) return bestSentence;
    let space = text.lastIndexOf(" ", upper - 1);
    while (space >= lower) {
      if (allowed(space + 1)) return space + 1;
      space = text.lastIndexOf(" ", space - 1);
    }
    for (let end = upper; end > lower; end--) {
      if (allowed(end)) return end;
    }
    return upper;
  };
}

export function* sourcePassageSpans(
  text: string,
  window?: TextSpan,
): Generator<TextSpan> {
  const startInit = window ? window.startChar : 0;
  const stop = window ? window.endChar : text.length;
  const names: [number, number][] = [];
  for (const m of text
    .slice(startInit, stop)
    .matchAll(SOURCE_INITIALLED_NAME_RE)) {
    const s = startInit + (m.index ?? 0);
    names.push([s, s + m[0].length]);
  }
  let start = startInit;
  for (const end of sourceSentenceEnds(text, startInit, stop, names)) {
    if (text.slice(start, end).trim()) yield { startChar: start, endChar: end };
    start = end;
  }
  if (text.slice(start, stop).trim()) yield { startChar: start, endChar: stop };
}

const WS_CHARS = " " + TAB + CR + NL;
const JSON_DELIMS = WS_CHARS + ",}]";

function skipWs(text: string, offset: number): number {
  let i = offset;
  while (i < text.length && WS_CHARS.includes(text[i])) i++;
  return i;
}

function scanJsonValue(text: string, offset: number): [Json, number] {
  const start = skipWs(text, offset);
  if (start >= text.length) throw Error("Unexpected end of JSON");
  const ch = text[start];
  if (ch === '"') {
    let i = start + 1;
    while (i < text.length) {
      if (text[i] === BS) i += 2;
      else if (text[i] === '"') {
        i++;
        return [JSON.parse(text.slice(start, i)) as Json, i];
      } else i++;
    }
    throw Error("Unterminated JSON string");
  }
  if (ch === "{" || ch === "[") {
    const close = ch === "{" ? "}" : "]";
    let i = start + 1;
    let depth = 1;
    let inStr = false;
    while (i < text.length && depth > 0) {
      const c = text[i];
      if (inStr) {
        if (c === BS) i += 2;
        else {
          if (c === '"') inStr = false;
          i++;
        }
      } else {
        if (c === '"') inStr = true;
        else if (c === ch) depth++;
        else if (c === close) depth--;
        i++;
      }
    }
    if (depth !== 0) throw Error("Unterminated JSON container");
    return [JSON.parse(text.slice(start, i)) as Json, i];
  }
  let i = start;
  while (i < text.length && !JSON_DELIMS.includes(text[i])) i++;
  return [JSON.parse(text.slice(start, i)) as Json, i];
}

export function jsonObjectFields(
  text: string,
  names: ReadonlySet<string> | readonly string[],
): Map<string, [Json, TextSpan]> {
  const wanted = names instanceof Set ? names : new Set(names);
  const start = skipWs(text, 0);
  if (text[start] !== "{") throw Error("Expected a JSON object");
  const seen = new Set<string>();
  const fields = new Map<string, [Json, TextSpan]>();
  let cursor = skipWs(text, start + 1);
  if (text[cursor] === "}" && skipWs(text, cursor + 1) === text.length) {
    return fields;
  }
  while (true) {
    const [key, keyEnd] = scanJsonValue(text, cursor);
    const colon = skipWs(text, keyEnd);
    if (typeof key !== "string" || seen.has(key) || text[colon] !== ":") {
      throw Error("Expected a distinct JSON object key");
    }
    seen.add(key);
    const [value, valueEnd] = scanJsonValue(text, skipWs(text, colon + 1));
    if (wanted.has(key)) {
      fields.set(key, [value, { startChar: cursor, endChar: valueEnd }]);
    }
    const end = skipWs(text, valueEnd);
    const sep = text[end];
    if (sep === "}" && skipWs(text, end + 1) === text.length) return fields;
    if (sep !== ",") throw Error("Unexpected text after a JSON object field");
    cursor = skipWs(text, end + 1);
  }
}

export function* jsonArrayItemSpans(
  text: string,
  field: TextSpan,
  count: number,
): Generator<TextSpan> {
  const [, keyEnd] = scanJsonValue(text, field.startChar);
  let cursor = text.indexOf("[", keyEnd);
  if (cursor < 0 || cursor >= field.endChar) throw Error("Expected JSON array");
  cursor++;
  for (let index = 0; index < count; index++) {
    cursor = skipWs(text, cursor);
    const [, end] = scanJsonValue(text, cursor);
    yield { startChar: cursor, endChar: end };
    if (index + 1 < count) {
      const comma = text.indexOf(",", end);
      if (comma < 0 || comma >= field.endChar)
        throw Error("Expected array comma");
      cursor = comma + 1;
    }
  }
}

export function mergeTextSpans(spans: readonly TextSpan[]): TextSpan[] {
  const merged: TextSpan[] = [];
  for (const span of [...spans].sort((a, b) => a.startChar - b.startChar)) {
    if (merged.length && span.startChar <= merged[merged.length - 1].endChar) {
      const prior = merged[merged.length - 1];
      merged[merged.length - 1] = {
        startChar: prior.startChar,
        endChar: Math.max(prior.endChar, span.endChar),
      };
    } else {
      merged.push(span);
    }
  }
  return merged;
}

/** @internal Extend a UTF-16 source range without splitting adjacent Unicode characters. */
export function padTextSpan(text: string, span: TextSpan, padding: number): TextSpan {
  if (!Number.isSafeInteger(span.startChar) || !Number.isSafeInteger(span.endChar) ||
      span.startChar < 0 || span.endChar > text.length || span.startChar >= span.endChar) {
    throw new RangeError("Invalid source match range");
  }
  const start = Math.max(0, span.startChar - padding);
  const end = Math.min(text.length, span.endChar + padding);
  const splitsCharacter = (offset: number) =>
    /^[\uD800-\uDBFF]$/u.test(text.charAt(offset - 1)) &&
    /^[\uDC00-\uDFFF]$/u.test(text.charAt(offset));
  return {
    startChar: start - Number(splitsCharacter(start)),
    endChar: end + Number(splitsCharacter(end)),
  };
}

export function projectSpans(
  item: Evidence,
  spans: readonly TextSpan[],
): Evidence {
  const merged = mergeTextSpans(spans);
  if (
    merged.length === 1 &&
    merged[0].startChar === 0 &&
    merged[0].endChar === item.text.length
  ) {
    return item;
  }
  if (item.spans?.length) {
    // The selection is local to the rendered excerpt. Separators have no source range.
    const parts: { text: string; span: TextSpan }[] = [];
    let textStart = 0;
    for (const original of item.spans) {
      const textEnd = textStart + original.endChar - original.startChar;
      for (const selection of merged) {
        const start = Math.max(textStart, selection.startChar);
        const end = Math.min(textEnd, selection.endChar);
        if (start >= end) continue;
        parts.push({
          text: item.text.slice(start, end),
          span: {
            startChar: original.startChar + start - textStart,
            endChar: original.startChar + end - textStart,
          },
        });
      }
      textStart = textEnd + SPAN_SEPARATOR.length;
    }
    return {
      ...item,
      text: parts.map((part) => part.text).join(SPAN_SEPARATOR),
      spans: parts.map((part) => part.span),
    };
  }
  return {
    ...item,
    text: merged
      .map((s) => item.text.slice(s.startChar, s.endChar))
      .join(SPAN_SEPARATOR),
    spans: merged,
  };
}

/** Spread bounded windows over the source, reducing overlap before leaving any gaps. */
export function chunks(text: string, maxChars = 512, overlap = 64, limit?: number) {
  positive(maxChars);
  if (!Number.isSafeInteger(overlap) || overlap < 0 || overlap >= maxChars)
    throw Error("Invalid overlap");
  if (limit !== undefined) positive(limit);
  const chars = Array.from(text),
    result = [],
    stride = maxChars - overlap;
  const lastStart = Math.max(0, chars.length - maxChars);
  if (limit !== undefined && lastStart > (limit - 1) * stride) {
    return Array.from({ length: limit }, (_, index) => {
      const startChar = limit === 1 ? 0 : Math.floor(index * lastStart / (limit - 1));
      const endChar = startChar + maxChars;
      return { startChar, endChar, text: chars.slice(startChar, endChar).join("") };
    });
  }
  for (let i = 0; i < chars.length; i += stride) {
    const endChar = Math.min(i + maxChars, chars.length);
    result.push({
      text: chars.slice(i, endChar).join(""),
      startChar: i,
      endChar,
    });
    if (endChar === chars.length) break;
  }
  return result;
}

export function cosine(a: readonly number[], b: readonly number[]) {
  if (!a.length || a.length !== b.length)
    throw Error("Embedding dimension mismatch");
  let aa = 0,
    bb = 0,
    ab = 0;
  for (let i = 0; i < a.length; i++) {
    if (!Number.isFinite(a[i]) || !Number.isFinite(b[i]))
      throw Error("Invalid vector");
    aa += a[i] ** 2;
    bb += b[i] ** 2;
    ab += a[i] * b[i];
  }
  return aa && bb ? ab / Math.sqrt(aa * bb) : 0;
}

export function compose(
  query: string,
  items: Evidence[],
  budget: number,
  options: RecallOptions,
  excerpt = false,
) {
  const selected: Evidence[] = [];
  let remaining = positive(budget);
  for (const item of items) {
    if (selected.length >= (options.limit ?? 40)) break;
    const cost =
      options.overhead?.(structuredClone(item), selected.length) ?? 0;
    if (!Number.isSafeInteger(cost) || cost < 0)
      throw Error("Invalid evidence overhead");
    const available = remaining - cost;
    if (available <= 0) continue;
    const chars = Array.from(item.text);
    if (chars.length <= available) {
      selected.push(item);
      remaining -= chars.length + cost;
      continue;
    }
    if (!excerpt) continue;
    const text = item.text.toLowerCase();
    const offsets = terms(query)
      .map((t) => text.indexOf(t))
      .filter((i) => i >= 0);
    const match = offsets.length
      ? Array.from(text.slice(0, Math.min(...offsets))).length
      : 0;
    const startChar = Math.min(
      chars.length - available,
      Math.max(0, match - Math.floor(available / 3)),
    );
    selected.push({
      ...item,
      text: chars.slice(startChar, startChar + available).join(""),
      spans: [{ startChar, endChar: startChar + available }],
    });
    remaining = 0;
    break;
  }
  if (options.trace)
    Object.assign(options.trace, {
      delivered: selected.length,
      used: budget - remaining,
    });
  return selected;
}
