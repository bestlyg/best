/** Reject misspelled options from JavaScript callers before allocating resources. */
export function checkOptions<T extends object>(
  options: T,
  allowed: readonly (keyof T)[],
) {
  for (const key of Object.keys(options))
    if (!allowed.includes(key as keyof T))
      throw new TypeError("Unknown option: " + key);
}

/** Resolve the local backend identically for direct calls and TOML settings. */
export function localPlatform() {
  switch (process.platform) {
    case "darwin":
      return "macos";
    case "linux":
      return "linux";
    case "win32":
      return "wsl";
    default:
      throw Error("Unsupported host platform");
  }
}
