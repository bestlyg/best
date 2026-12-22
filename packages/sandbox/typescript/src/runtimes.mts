/** Built-in runtime identifiers accepted by session.run and trusted configuration. */
export type RuntimeKind = "bash" | "python" | "js" | "ts";

export function runtimeNames(
  items: unknown = ["bash", "ts"],
): readonly RuntimeKind[] {
  if (!Array.isArray(items) || !items.length)
    throw Error("Expected a nonempty list of runtimes");
  const names: RuntimeKind[] = [];
  for (const kind of items) {
    if (kind !== "bash" && kind !== "python" && kind !== "js" && kind !== "ts")
      throw Error("Unknown runtime");
    if (names.includes(kind)) throw Error("Duplicate runtime");
    names.push(kind);
  }
  return Object.freeze(names);
}
