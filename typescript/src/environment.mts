// Mirror validate_env in the standalone Rust runner. Never copy process.env.
const reserved = new Set([
  "PATH",
  "HOME",
  "TMPDIR",
  "TMP",
  "TEMP",
  "LANG",
  "ENV",
  "BASH_ENV",
  "NODE_OPTIONS",
  "NODE_PATH",
  "NODE_EXTRA_CA_CERTS",
  "NODE_V8_COVERAGE",
  "NODE_COMPILE_CACHE",
  "NODE_REDIRECT_WARNINGS",
  "BASHOPTS",
  "SHELLOPTS",
  "IFS",
  "CDPATH",
  "GLOBIGNORE",
  "PWD",
  "OLDPWD",
  "SHLVL",
  "_",
]);

export function environment(
  ...layers: (Readonly<Record<string, string>> | undefined)[]
): Readonly<Record<string, string>> {
  const result: Record<string, string> = Object.create(null);
  for (const layer of layers) {
    if (layer === undefined) continue;
    if (
      !layer ||
      typeof layer !== "object" ||
      (Object.getPrototypeOf(layer) !== null &&
        Object.getPrototypeOf(layer) !== Object.prototype)
    )
      throw Error("Expected an environment mapping");
    for (const [key, value] of Object.entries(layer)) {
      if (
        !/^[A-Za-z_][A-Za-z0-9_]*$/.test(key) ||
        reserved.has(key) ||
        /^(BEST_SANDBOX_|LD_|DYLD_|PYTHON)/.test(key)
      )
        throw Error("Invalid or reserved environment variable name");
      if (typeof value !== "string" || value.includes("\0"))
        throw Error("Expected an environment string without NUL");
      if (/[\ud800-\udfff]/u.test(value))
        throw Error("Invalid Unicode in environment variable");
      result[key] = value;
    }
  }
  let size = 0;
  for (const [key, value] of Object.entries(result))
    size += key.length + Buffer.byteLength(value) + 2;
  if (size > 65536) throw Error("Guest environment exceeds 64 KiB");
  return Object.freeze(result);
}
