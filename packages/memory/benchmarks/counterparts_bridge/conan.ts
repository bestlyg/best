import { appendFileSync } from "node:fs";
import { createHash } from "node:crypto";

export function openConan() {
  const endpoint = process.env["COUNTERPARTS_CONAN_ENDPOINT"];
  const audit = process.env["COUNTERPARTS_CONAN_AUDIT"];
  if (!endpoint || !audit) throw new Error("Conan endpoint and receipt path are required");
  const model = "Conan-embedding-v1";
  const responseModel = "Conan-embedding-v1-0";
  const dim = 1792;
  const cache = new Map<string, number[]>();
  let hits = 0, misses = 0, fetched = 0, failed = 0;
  let lastFailures: { chunk: number; from: number; count: number; code: string }[] = [];
  const embed = Object.assign((text: string) => {
    const vector = cache.get(text);
    if (vector) hits++; else misses++;
    return vector ?? null;
  }, { identity: { model: responseModel, dim, rebuild: "external" as const } });
  const warm = async (texts: readonly string[]) => {
    const needed = [...new Set(texts)].filter((text) => !cache.has(text));
    lastFailures = [];
    if (needed.length === 0) return texts.length;
    let status: number | null = null;
    try {
      const response = await fetch(endpoint, {
        method: "POST",
        redirect: "error",
        signal: AbortSignal.timeout(25000),
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({model, input: needed, encoding_format: "float"}),
      });
      status = response.status;
      if (!response.ok) throw new Error("Embedding request failed");
      const output = await response.json() as {
        model: string;
        data: {index: number; embedding: number[]}[];
      };
      if (output.model !== responseModel || output.data.length !== needed.length) {
        throw new Error("Embedding identity or batch cardinality changed");
      }
      const seen = new Set<number>();
      for (const {index, embedding} of output.data) {
        if (!Number.isInteger(index) || index < 0 || index >= needed.length || seen.has(index)
            || embedding.length !== dim || !embedding.every(Number.isFinite)) {
          throw new Error("Invalid embedding response");
        }
        seen.add(index);
      }
      for (const {index, embedding} of output.data) cache.set(needed[index]!, embedding);
      fetched += seen.size;
      appendFileSync(audit, JSON.stringify({
        model, response_model: output.model, dimension: dim, count: seen.size,
        input_sha256: createHash("sha256").update(JSON.stringify(needed)).digest("hex"),
      }) + "\n");
    } catch {
      failed += needed.length;
      lastFailures = [{chunk: 0, from: 0, count: needed.length, code: "conan-transport-or-receipt"}];
      appendFileSync(audit, JSON.stringify({model, status, failed: needed.length}) + "\n");
    }
    return texts.filter((text) => cache.has(text)).length;
  };
  return {
    model: responseModel, embed, warm,
    vector: async (text: string) => {
      await warm([text]);
      return embed(text);
    },
    stats: () => ({hits, misses, cached: cache.size, fetched, failed, lastFailures}),
  };
}
