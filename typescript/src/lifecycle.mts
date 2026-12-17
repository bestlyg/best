/** Monotonic session deadlines in seconds. Zero disables the corresponding deadline. */
export type SandboxLifecycle = Readonly<{
  sessionIdleSeconds?: number;
  sessionMaxSeconds?: number;
  cleanupIntervalSeconds?: number;
}>;

const defaults = {
  sessionIdleSeconds: 900,
  sessionMaxSeconds: 3600,
  cleanupIntervalSeconds: 60,
};

export function lifecycleOptions(
  options: SandboxLifecycle = {},
  toml = false,
): Required<SandboxLifecycle> {
  if (
    !options ||
    typeof options !== "object" ||
    Array.isArray(options) ||
    ![null, Object.prototype].includes(Object.getPrototypeOf(options))
  )
    throw Error("Invalid lifecycle table");
  const result = { ...defaults };
  for (const [name, value] of Object.entries(options)) {
    const key = (
      toml ? name.replace(/_([a-z])/g, (_, c) => c.toUpperCase()) : name
    ) as keyof SandboxLifecycle;
    const interval = key === "cleanupIntervalSeconds";
    if (
      !Object.hasOwn(defaults, key) ||
      (toml && key.replace(/[A-Z]/g, (c) => "_" + c.toLowerCase()) !== name) ||
      !Number.isInteger(value) ||
      value < (interval ? 1 : 0) ||
      value > (interval ? 3600 : 86400)
    )
      throw Error("Invalid lifecycle option: " + name);
    result[key] = value;
  }
  return Object.freeze(result);
}
