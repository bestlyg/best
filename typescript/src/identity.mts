/** Host-defined isolation key. Increment version to start a new storage and idle VM namespace. */
export type SandboxIdentity = Readonly<{
  key: string;
  version?: number;
}>;

/** Validate a nonblank Unicode identifier, preserving its exact spelling. */
export function validateSandboxId(identifier: string) {
  // Match Python str.strip() and reject unpaired surrogates instead of hashing U+FFFD.
  if (
    typeof identifier !== "string" ||
    /^[\p{White_Space}\x1c-\x1f]*$/u.test(identifier) ||
    /[\ud800-\udfff]/u.test(identifier)
  )
    throw Error("Expected a nonblank Unicode identifier");
  return identifier;
}

export function resolveIdentity(
  value: SandboxIdentity | string,
): Required<SandboxIdentity> {
  if (typeof value === "string")
    return Object.freeze({ key: validateSandboxId(value), version: 1 });
  if (
    !value ||
    typeof value !== "object" ||
    !Object.hasOwn(value, "key") ||
    Object.keys(value).some((k) => k !== "key" && k !== "version")
  )
    throw Error("Expected an identity string or { key, version? }");
  const { key, version = 1 } = value;
  if (!Number.isSafeInteger(version) || version < 1)
    throw Error("Invalid version");
  return Object.freeze({ key: validateSandboxId(key), version });
}
