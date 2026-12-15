import { zipSync } from "fflate";
import {
  check,
  limit,
  MissingFile,
  Mount,
  Volume,
  type Capability,
} from "./volumes.mjs";
import { type Policy, SandboxPermissions } from "./policy.mjs";
import type { Tree } from "./contracts.mjs";
import { unpack } from "./snapshot.mjs";

export type Snapshot = {
  tree: Tree;
  versions: Map<string, string | undefined>;
};
export function parts(path: string) {
  if (!path.startsWith("/")) throw Error("Expected absolute path");
  const [name, ...rest] = check(path.slice(1)).split("/");
  return ["/" + name, rest.join("/")];
}

/** Route logical paths to host volumes without allocating compute. Session views have fixed mounts. */
export class VirtualFileSystem {
  private guard?: () => void;
  private permissions: SandboxPermissions;
  private volumes = new Map<string, Volume>();
  constructor(
    mounts: readonly Mount[] = [],
    permissions: Pick<Policy, "denyRead" | "denyWrite"> = {},
  ) {
    this.permissions = new SandboxPermissions(permissions);
    for (const m of mounts) this.mount(m.target, m.source);
  }
  private ensure() {
    this.guard?.();
  }
  /** Add a top-level mount to a standalone view. Existing sessions retain their bindings. */
  mount(target: string, source: Volume) {
    if (this.guard) throw Error("Session mounts are fixed");
    const m = new Mount(target, source);
    if (this.volumes.has(m.target)) throw Error("Duplicate mount");
    this.volumes.set(m.target, m.source);
  }
  /** @internal */
  bindings() {
    this.ensure();
    return Array.from(this.volumes, ([k, v]) => new Mount(k, v));
  }
  /** @internal */
  restrict(policy: SandboxPermissions) {
    this.ensure();
    const { denyRead, denyWrite } = this.permissions;
    return policy.intersect({ denyRead, denyWrite, network: "allow" });
  }
  /** @internal */
  bind(guard: () => void): ReadonlyMap<string, Volume> {
    for (const p of [
      ...this.permissions.denyRead,
      ...this.permissions.denyWrite,
    ])
      if (!this.volumes.has(parts(p)[0]))
        throw Error("Permission refers to unmounted volume");
    this.guard = guard;
    return this.volumes;
  }
  /** Check both permissions and provider capabilities before returning a volume-relative path. */
  /** @internal */
  resolve(path: string, op: Capability): [Volume, string] {
    this.ensure();
    const [root, rel] = parts(path),
      v = this.volumes.get(root);
    if (
      !v ||
      !v.capabilities[op] ||
      this.permissions.denies(path, !["read", "listDir"].includes(op))
    )
      throw Error("Permission denied");
    if (!rel && op !== "listDir") throw Error("File path required");
    return [v, rel];
  }
  /** List the visible children of a logical directory, excluding denied paths. */
  async listDir(path: string) {
    this.ensure();
    if (path === "/")
      return [...this.volumes.keys()]
        .filter((k) => !this.permissions.denies(k))
        .map((k) => k.slice(1) + "/");
    const [v, p] = this.resolve(path, "listDir");
    return (await v.listDir(p)).filter((s) => {
      const name = check(s.replace(/\/$/, ""));
      if (name.includes("/")) throw Error("Invalid directory entry");
      return !this.permissions.denies(path + "/" + name);
    });
  }
  /** Read a logical file as bytes, rejecting content above the supplied byte limit. */
  async download(path: string, maxBytes = limit) {
    const [v, p] = this.resolve(path, "read"),
      data = await v.read(p, { maxBytes });
    if (data.length > maxBytes) throw Error("File exceeds limit");
    return data;
  }
  /** Decode a logical file as UTF-8. */
  async readFile(path: string) {
    return new TextDecoder("utf-8", { fatal: true }).decode(
      await this.download(path),
    );
  }
  /** Conditionally replace a file or create it. Exclusive mode always requests a new file. */
  async upload(path: string, data: Uint8Array, { exclusive = false } = {}) {
    this.ensure();
    const [root, rel] = parts(path),
      v = this.volumes.get(root);
    if (
      !v ||
      !rel ||
      data.byteLength > limit ||
      this.permissions.denies(path, true)
    )
      throw Error("Write denied");
    let version: string | null = null;
    if (v.capabilities.write && !exclusive) {
      try {
        const stat = await v.stat(rel);
        if (!stat.version) throw Error("Missing version");
        version = stat.version;
      } catch (e) {
        if (!(e instanceof MissingFile)) throw e;
      }
    }
    this.resolve(path, version === null ? "create" : "write");
    return v.commit(rel, data, { version });
  }
  /** Encode text as UTF-8 and apply the same version checks as a binary upload. */
  async writeFile(
    path: string,
    text: string,
    opts: { exclusive?: boolean } = {},
  ) {
    return this.upload(path, new TextEncoder().encode(text), opts);
  }
  async mkdir(path: string) {
    const [v, p] = this.resolve(path, "mkdir");
    await v.mkdir(p);
  }
  async remove(path: string, directory = false) {
    const [v, p] = this.resolve(path, directory ? "rmdir" : "delete");
    if (directory) await v.rmdir(p);
    else await v.unlink(p);
  }
  /** Move an entry within a single volume after checking both paths. */
  async rename(path: string, to: string) {
    const [v, p] = this.resolve(path, "rename"),
      [w, q] = this.resolve(to, "rename");
    if (v !== w || parts(path)[0] !== parts(to)[0])
      throw Error("Cross-volume rename");
    await v.rename(p, q);
  }
  /** Stage the permitted view and remember the versions needed for write-back. */
  /** @internal */
  async stage(root: string): Promise<Snapshot> {
    const tree: Tree = Object.create(null),
      versions = new Map<string, string | undefined>();
    this.ensure();
    const v = this.volumes.get(root);
    if (!v) throw Error("Missing workspace mount");
    let size = 0,
      count = 0;
    const visit = async (path: string) => {
      for (const item of await this.listDir(path)) {
        if (++count > 4096) throw Error("Too many files");
        const full = path + "/" + item.replace(/\/$/, ""),
          rel = full.slice(root.length + 1);
        if (item.endsWith("/")) {
          tree[rel] = null;
          await visit(full);
        } else {
          if (v.capabilities.write)
            versions.set(rel, (await v.stat(rel)).version);
          const bytes = await this.download(full, limit - size);
          size += bytes.length;
          tree[rel] = Buffer.from(bytes).toString("base64");
        }
      }
    };
    if (!this.permissions.denies(root)) await visit(root);
    return { tree, versions };
  }
  /** Build an in-memory ZIP of the visible workspace. */
  async snapshot() {
    const { tree } = await this.stage("/workspace");
    const files: Record<string, Uint8Array> = Object.create(null);
    for (const [k, data] of Object.entries(tree))
      files[data === null ? k + "/" : k] = Buffer.from(data ?? "", "base64");
    return zipSync(files);
  }
  /** Validate the staged diff before writing. Each commit is independent and failures can leave partial changes. */
  /** @internal */
  async publish(
    changes: Record<string, Tree>,
    snapshots: Map<string, Snapshot>,
    signal: AbortSignal,
  ) {
    const jobs: { rank: number; action: () => Promise<unknown> }[] = [];
    for (const [name, after] of Object.entries(changes)) {
      const { tree: before, versions } = snapshots.get(name)!;
      for (const rel of new Set([
        ...Object.keys(before),
        ...Object.keys(after),
      ])) {
        check(rel);
        const prev = before[rel],
          now = Object.hasOwn(after, rel) ? after[rel] : undefined;
        if (prev === now) continue;
        if (
          prev !== undefined &&
          now !== undefined &&
          (prev === null || now === null)
        )
          throw Error("Type change");
        const op =
          now === undefined
            ? prev === null
              ? "rmdir"
              : "delete"
            : now === null
              ? "mkdir"
              : prev === undefined
                ? "create"
                : "write";
        const [v, p] = this.resolve("/" + name + "/" + rel, op);
        const version = versions.get(rel) ?? null;
        if (
          ["delete", "write"].includes(op) &&
          (!version || (await v.stat(p)).version !== version)
        )
          throw Error("Version conflict");
        const data = Buffer.from(now ?? "", "base64");
        if (data.length > limit) throw Error("File exceeds limit");
        jobs.push({
          rank:
            op === "mkdir" ? -p.length : op === "rmdir" ? 1e8 - p.length : 0,
          action: () => {
            switch (op) {
              case "mkdir":
                return v.mkdir(p);
              case "rmdir":
                return v.rmdir(p);
              case "delete":
                return v.unlink(p);
              default:
                return v.commit(p, data, { version });
            }
          },
        });
      }
    }
    for (const job of jobs.sort((a, b) => a.rank - b.rank)) {
      signal.throwIfAborted();
      await job.action();
    }
  }

  /** Restore a validated workspace ZIP. Existing contents require explicit replacement. */
  async restore(data: Uint8Array, { replace = false } = {}) {
    this.ensure();
    if (this.permissions.denies("/workspace", true))
      throw Error("Permission denied");
    const tree = await unpack(data);
    const original = await this.stage("/workspace");
    if (Object.keys(original.tree).length && replace !== true)
      throw Error("Workspace is not empty");
    await this.publish(
      { workspace: tree },
      new Map([["workspace", original]]),
      new AbortController().signal,
    );
  }
}
