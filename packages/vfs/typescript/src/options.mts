/** Reject misspelled options from JavaScript callers before allocating resources. */
export function checkOptions<T extends object>(
  options: T,
  allowed: readonly (keyof T)[],
) {
  for (const key of Object.keys(options))
    if (!allowed.includes(key as keyof T))
      throw new TypeError("Unknown option: " + key);
}
