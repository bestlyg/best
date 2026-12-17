import { checkOptions } from "./options.mjs";
import { validateVolumePath } from "./volumes.mjs";
export type SandboxPolicy = {
  denyRead?: readonly string[];
  denyWrite?: readonly string[];
  network?: "deny" | "allow" | "allowlist";
  allowedDomains?: readonly string[];
};
function permissionList(values: readonly string[] = []) {
  if (!Array.isArray(values) || values.some((v) => typeof v !== "string"))
    throw TypeError("Invalid permission list");
  return Object.freeze([...values]);
}

/** Deny paths by path segment. A denied read also prevents changes at that path. */
export class SandboxPermissions {
  readonly denyRead: readonly string[];
  readonly denyWrite: readonly string[];
  readonly network: NonNullable<SandboxPolicy["network"]>;
  readonly allowedDomains: readonly string[];
  constructor(options: SandboxPolicy = {}) {
    checkOptions(options, [
      "denyRead",
      "denyWrite",
      "network",
      "allowedDomains",
    ]);
    this.denyRead = permissionList(options.denyRead);
    this.denyWrite = permissionList(options.denyWrite);
    this.allowedDomains = permissionList(options.allowedDomains);
    this.network = options.network === undefined ? "deny" : options.network;
    for (const path of [...this.denyRead, ...this.denyWrite]) {
      if (!path.startsWith("/")) throw Error("Expected absolute path");
      validateVolumePath(path.slice(1));
    }
    if (
      !["allow", "allowlist", "deny"].includes(this.network) ||
      (this.network === "allowlist") !== !!this.allowedDomains.length
    )
      throw Error("Invalid network policy");
    Object.freeze(this);
  }
  intersect(policy?: SandboxPolicy) {
    if (policy === undefined) return this;
    const other = new SandboxPermissions(policy);
    const modes = [this.network, other.network];
    let allowedDomains: readonly string[] = [];
    let network: SandboxPolicy["network"] = "deny";
    if (!modes.includes("deny")) {
      if (!modes.includes("allowlist")) network = "allow";
      else {
        allowedDomains =
          this.network === "allow"
            ? other.allowedDomains
            : other.network === "allow"
              ? this.allowedDomains
              : [
                  ...new Set(
                    this.allowedDomains.filter((v) =>
                      other.allowedDomains.includes(v),
                    ),
                  ),
                ].sort();
        if (allowedDomains.length) network = "allowlist";
      }
    }
    return new SandboxPermissions({
      denyRead: [...new Set([...this.denyRead, ...other.denyRead])],
      denyWrite: [...new Set([...this.denyWrite, ...other.denyWrite])],
      network,
      allowedDomains,
    });
  }
  denies(path: string, write = false) {
    return (write ? [...this.denyRead, ...this.denyWrite] : this.denyRead).some(
      (p) => p === path || path.startsWith(p + "/"),
    );
  }
}
