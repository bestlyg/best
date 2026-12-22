import { checkOptions } from "./options.mjs";
import { validateVolumePath } from "./volumes.mjs";

export type VfsPolicy = {
  denyRead?: readonly string[];
  denyWrite?: readonly string[];
};
function paths(values: readonly string[] = []) {
  if (!Array.isArray(values)) throw TypeError("Expected a list of paths");
  for (const path of values) {
    if (typeof path !== "string" || !path.startsWith("/"))
      throw Error("Expected an absolute path");
    validateVolumePath(path.slice(1));
  }
  return Object.freeze([...values]);
}
/** Deny an absolute path and its descendants. Hidden paths cannot be written. */
export class VfsPermissions {
  readonly denyRead: readonly string[];
  readonly denyWrite: readonly string[];
  constructor(options: VfsPolicy = {}) {
    checkOptions(options, ["denyRead", "denyWrite"]);
    this.denyRead = paths(options.denyRead);
    this.denyWrite = paths(options.denyWrite);
    Object.freeze(this);
  }
  denies(path: string, write = false) {
    const match = (p: string) => path === p || path.startsWith(p + "/");
    return this.denyRead.some(match) || (write && this.denyWrite.some(match));
  }
}
