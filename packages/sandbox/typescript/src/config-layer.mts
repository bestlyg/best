// Shared with the browser configurator. Keep this module free of Node imports.
type SandboxLayer = Record<string, any>;
export const keyedTables = ["limits", "lifecycle", "env"] as const;

export function overlaySandbox(parent: SandboxLayer, layer: SandboxLayer) {
  const next = { ...parent, ...layer };
  for (const key of keyedTables) {
    if (!Object.hasOwn(layer, key)) continue;
    const value = layer[key];
    if (
      !value ||
      typeof value !== "object" ||
      Array.isArray(value) ||
      value instanceof Date
    )
      throw Error("Expected sandbox." + key + " table");
    next[key] = { ...parent[key], ...value };
  }
  // Replacing the set of profiles must not select a stale parent profile.
  if (
    layer.permissions !== undefined &&
    layer.default_permissions === undefined
  )
    delete next.default_permissions;
  // A different execution target must never implicitly receive files.
  if (
    layer.backend !== undefined &&
    Object.keys(parent.mounts ?? {}).length &&
    layer.mounts === undefined
  )
    throw Error("Explicit sandbox.mounts required with sandbox.backend");
  return next;
}
