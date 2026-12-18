import { checkOptions } from "./options.mjs";
/** Host-enforced ceilings. Unsupported operating system limits fail closed. */
// Generated from sandbox.schema.json by pnpm run docs:toml.
export type ResourceLimits = Readonly<{
  cpuSeconds?: number;
  memoryBytes?: number;
  processes?: number;
  fileBytes?: number;
  scratchBytes?: number;
  syncInputBytes?: number;
  workspaceBytes?: number;
  files?: number;
  timeout?: number;
  outputBytes?: number;
  stderrBytes?: number;
  transferSeconds?: number;
  processCacheBytes?: number;
  executionCacheBytes?: number;
  mountCacheBytes?: number;
  cacheTtlMs?: number;
  ioConcurrency?: number;
  ioInflightBytes?: number;
  ioChunkBytes?: number;
  volumeFallbackBytes?: number;
  directoryPrefetchEntries?: number;
  directoryPageEntries?: number;
  volumeOperations?: number;
  volumeEntries?: number;
}>;
const maximum = {
  cpuSeconds: 3600,
  memoryBytes: 1099511627776,
  processes: 65535,
  fileBytes: 1099511627776,
  scratchBytes: 1099511627776,
  syncInputBytes: 33554432,
  workspaceBytes: 268435456,
  files: 4096,
  timeout: 3600,
  outputBytes: 33554432,
  stderrBytes: 33554432,
  transferSeconds: 3600,
  processCacheBytes: 1073741824,
  executionCacheBytes: 1073741824,
  mountCacheBytes: 268435456,
  cacheTtlMs: 60000,
  ioConcurrency: 128,
  ioInflightBytes: 1073741824,
  ioChunkBytes: 1048576,
  volumeFallbackBytes: 67108864,
  directoryPrefetchEntries: 100000,
  directoryPageEntries: 4096,
  volumeOperations: 10000000,
  volumeEntries: 1000000,
};
export const limitDefaults = {
  syncInputBytes: 33554432,
  transferSeconds: 120,
  processCacheBytes: 134217728,
  executionCacheBytes: 16777216,
  mountCacheBytes: 8388608,
  cacheTtlMs: 2000,
  ioConcurrency: 8,
  ioInflightBytes: 33554432,
  ioChunkBytes: 262144,
  volumeFallbackBytes: 8388608,
  directoryPrefetchEntries: 16384,
  directoryPageEntries: 256,
  volumeOperations: 100000,
  volumeEntries: 100000,
};
export function resourceLimits(values: ResourceLimits = {}): ResourceLimits {
  if (!values || typeof values !== "object" || Array.isArray(values))
    throw TypeError("Expected resource limits");
  checkOptions(values, Object.keys(maximum) as (keyof ResourceLimits)[]);
  for (const [key, n] of Object.entries(values)) {
    if (
      !Number.isSafeInteger(n) ||
      n < 1 ||
      n > maximum[key as keyof ResourceLimits]
    )
      throw Error("Invalid resource limit: " + key);
  }
  return Object.freeze({ ...values });
}
export function executionLimits(
  limits: ResourceLimits,
  timeout = 30,
  maxOutputBytes = 1048576,
) {
  if (
    typeof timeout !== "number" ||
    !(timeout > 0 && timeout <= maximum.timeout) ||
    !Number.isSafeInteger(maxOutputBytes) ||
    maxOutputBytes < 1 ||
    maxOutputBytes > maximum.outputBytes
  )
    throw Error("Invalid execution limits");
  return {
    timeout: Math.min(timeout, limits.timeout ?? timeout),
    maxOutputBytes: Math.min(
      maxOutputBytes,
      limits.outputBytes ?? maxOutputBytes,
    ),
  };
}

export function tomlLimits(table: Record<string, number>) {
  const keys = Object.keys(maximum).map((k) =>
    k.replace(/[A-Z]/g, (c) => "_" + c.toLowerCase()),
  );
  checkOptions(table, keys);
  return resourceLimits(
    Object.fromEntries(
      Object.entries(table).map(([k, v]) => [
        k.replace(/_([a-z])/g, (_, c) => c.toUpperCase()),
        v,
      ]),
    ),
  );
}
