/** Select non-interactive Bash without profile or rc files. */
export class BashRuntime {
  readonly kind = "bash";
}
/** Select a fresh, isolated Python 3 interpreter. */
export class PythonRuntime {
  readonly kind = "python";
}
/** Select JavaScript as a Node.js ES module with top-level await. */
export class NodeRuntime {
  readonly kind = "js";
}
/** Built-in runtime identifiers accepted by session.run and trusted configuration. */
export type RuntimeKind = (BashRuntime | PythonRuntime | NodeRuntime)["kind"];

export function runtimeNames(
  items: unknown = ["bash", "python"],
  namesOnly = false,
): readonly RuntimeKind[] {
  if (!Array.isArray(items) || !items.length)
    throw Error("Expected a nonempty list of runtimes");
  const names: RuntimeKind[] = [];
  for (const item of items) {
    const kind =
      !namesOnly && item && typeof item === "object" ? item.kind : item;
    if (kind !== "bash" && kind !== "python" && kind !== "js")
      throw Error("Unknown runtime");
    if (names.includes(kind)) throw Error("Duplicate runtime");
    names.push(kind);
  }
  return Object.freeze(names);
}
