import { validateVolumePath } from "./volumes.mjs";
export type SandboxPolicy = {
  denyRead?: string[];
  denyWrite?: string[];
  network?: "deny" | "allow" | "allowlist";
  allowedDomains?: string[];
};
/** Deny paths by path segment. A denied read also prevents changes at that path. */
export class SandboxPermissions {
  readonly denyRead: string[];
  readonly denyWrite: string[];
  readonly network: NonNullable<SandboxPolicy["network"]>;
  readonly allowedDomains: string[];
  constructor(options: SandboxPolicy = {}) {
    this.denyRead = options.denyRead ?? [];
    this.denyWrite = options.denyWrite ?? [];
    this.network = options.network ?? "deny";
    this.allowedDomains = options.allowedDomains ?? [];
    for (const arr of [this.denyRead, this.denyWrite, this.allowedDomains]) {
      if (!Array.isArray(arr) || arr.some((v) => typeof v !== "string"))
        throw TypeError("Invalid permission list");
      Object.freeze(arr);
    }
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
    if (!policy) return this;
    const other = new SandboxPermissions(policy);
    const modes = [this.network, other.network];
    let allowedDomains: string[] = [];
    let network: SandboxPolicy["network"] = "deny";
    if (!modes.includes("deny")) {
      if (!modes.includes("allowlist")) network = "allow";
      else {
        allowedDomains =
          this.network === "allow"
            ? other.allowedDomains
            : other.network === "allow"
              ? this.allowedDomains
              : this.allowedDomains.filter((v) =>
                  other.allowedDomains.includes(v),
                );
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
