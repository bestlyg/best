import { checkOptions } from "./options.mjs";
/** Host-enforced ceilings. Unsupported operating system limits fail closed. */
export type ResourceLimits = Readonly<{
  cpuSeconds?: number;
  memoryBytes?: number;
  processes?: number;
  fileBytes?: number;
  scratchBytes?: number;
  workspaceBytes?: number;
  files?: number;
  timeout?: number;
  outputBytes?: number;
  stderrBytes?: number;
  transferSeconds?: number;
}>;
const maximum = {
  cpuSeconds: 3600,
  memoryBytes: 1099511627776,
  processes: 65535,
  fileBytes: 1099511627776,
  scratchBytes: 1099511627776,
  workspaceBytes: 268435456,
  files: 4096,
  timeout: 3600,
  outputBytes: 33554432,
  stderrBytes: 33554432,
  transferSeconds: 3600,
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
