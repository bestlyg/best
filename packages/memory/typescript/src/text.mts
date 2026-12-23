import {
  type Evidence,
  type RecallOptions,
  type Ref,
  refKey,
  positive,
} from "./models.mjs";
export function terms(text: string) {
  return text.toLowerCase().match(/[a-z0-9]+|[\u3400-\u9fff]/gu) ?? [];
}
export function chunks(text: string, maxChars = 512, overlap = 64) {
  positive(maxChars);
  if (!Number.isSafeInteger(overlap) || overlap < 0 || overlap >= maxChars)
    throw Error("Invalid overlap");
  const chars = Array.from(text),
    result = [];
  for (let i = 0; i < chars.length; i += maxChars - overlap) {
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
export function fuse(channels: readonly (readonly Ref[])[]) {
  const candidates = new Map<string, { ref: Ref; score: number }>();
  for (const refs of channels) {
    const seen = new Set<string>();
    refs.forEach((ref, i) => {
      const key = refKey(ref);
      if (seen.has(key)) return;
      seen.add(key);
      const hit = candidates.get(key) ?? { ref, score: 0 };
      hit.score += 1 / (61 + i);
      candidates.set(key, hit);
    });
  }
  return [...candidates.values()].sort((a, b) => b.score - a.score);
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
