import {
  DEFAULT_DELIVERY_POLICY,
  readableMemoryFileName,
  resolveEffectiveDelivery,
  type DeliveryPolicy,
} from "./delivery.mjs";
import { createHash } from "node:crypto";
import { VolumeFileNotFoundError, validateVolumePath } from "best-vfs";
import type { MemoryEngine } from "./engine.mjs";
import {
  type MemoryRecord,
  type MemoryRef,
  type ObserveOptions,
  type RecallOptions,
  type Ref,
  type Source,
  type SpaceRef,
  AccessContext,
  ReadScope,
  PermissionDenied,
  refKey,
  spaceKey,
  unique,
} from "./models.mjs";
export interface DirectoryRef {
  space: SpaceRef;
  locator?: string;
  providerId?: "sql-memory";
}
export interface Mount {
  path: string;
  sources: readonly DirectoryRef[];
  tasks?: string[];
  writeSpace?: SpaceRef;
}
export interface ViewPlan {
  mounts: readonly Mount[];
}
export type ViewStrategy = (
  request: unknown,
  scope: ReadScope,
) => ViewPlan | Promise<ViewPlan>;
export interface ViewEntry {
  name: string;
  type: "directory" | "file";
  description?: string;
  ref?: MemoryRef;
  synthetic?: boolean;
}
function pathOf(path: string) {
  if (path === "/") return path;
  if (!path.startsWith("/")) throw Error("Expected absolute view path");
  return "/" + validateVolumePath(path.slice(1));
}
const digest = (value: string) =>
  createHash("sha256").update(value).digest("hex");
const nested = (p: string, root: string) =>
  root === "/" || p === root || p.startsWith(root + "/");
const join = (parent: string, child: string) =>
  parent === "/" ? "/" + child : parent + "/" + child;

export class MemoryView {
  readonly #mounts: Mount[];
  readonly #allowed?: readonly Ref[];
  readonly #access: ReadScope;
  readonly #engine: MemoryEngine;
  readonly #taskPath: string;
  readonly #deliveryPolicy: DeliveryPolicy;
  readonly #includeHidden: boolean;
  readonly #readableFileNames: boolean;
  readonly #sessionId?: string;
  readonly #requestId?: string;
  #metadataRevision?: string;
  readonly #directories = new Map<
    string,
    ReturnType<MemoryView["buildHeaders"]>
  >();
  constructor(
    engine: MemoryEngine,
    access: ReadScope,
    plan: ViewPlan,
    options: {
      task?: string;
      allowedRefs?: readonly Ref[];
      deliveryPolicy?: DeliveryPolicy;
      includeHidden?: boolean;
      sessionId?: string;
      requestId?: string;
      readableFileNames?: boolean;
    } = {},
  ) {
    this.#engine = engine;
    this.#sessionId = options.sessionId;
    this.#requestId = options.requestId;
    this.#access = access;
    this.#allowed = structuredClone(options.allowedRefs);
    this.#deliveryPolicy = options.deliveryPolicy ?? DEFAULT_DELIVERY_POLICY;
    this.#includeHidden = options.includeHidden ?? false;
    this.#readableFileNames = options.readableFileNames ?? true;
    this.#mounts = structuredClone(plan.mounts)
      .map((m) => {
        pathOf(m.path);
        if (
          m.sources.some((s) => s.providerId && s.providerId !== "sql-memory")
        )
          throw Error("Unsupported directory provider");
        if (
          m.writeSpace &&
          !m.sources.some((d) => spaceKey(d.space) === spaceKey(m.writeSpace!))
        )
          throw Error("Write space must be mounted");
        return {
          ...m,
          sources: m.sources.filter((d) => access.canRead(d.space)),
        };
      })
      .filter((m) => m.sources.length);
    const routes = new Map<string, string>();
    for (const m of this.#mounts)
      for (const task of m.tasks ?? []) {
        if (routes.has(task) && routes.get(task) !== m.path)
          throw Error("Ambiguous task route");
        routes.set(task, m.path);
      }
    this.#taskPath = (options.task && routes.get(options.task)) || "/";
  }
  #hiddenPredicate() {
    const statesById = new Map<
      string,
      ReturnType<MemoryEngine["store"]["listDeliveryStates"]>
    >();
    if (!this.#includeHidden) {
      for (const st of this.#engine.store.listDeliveryStates(this.#access, {
        targetKind: "memory",
      })) {
        const k = `${spaceKey(st.space)}|${st.targetId}`;
        const list = statesById.get(k) ?? [];
        list.push(st);
        statesById.set(k, list);
      }
    }
    return (row: MemoryRecord): boolean => {
      if (this.#includeHidden) return false;
      const states =
        statesById.get(`${spaceKey(row.ref.space)}|${row.ref.memoryId}`) ?? [];
      return (
        resolveEffectiveDelivery({
          targetKind: "memory",
          layer: row.layer,
          states,
          policy: this.#deliveryPolicy,
          sessionId: this.#sessionId,
          requestId: this.#requestId,
        }).mode === "hidden"
      );
    };
  }
  #headers(path: string) {
    const revision = this.#engine.store.metadataRevision();
    if (revision !== this.#metadataRevision) {
      this.#metadataRevision = revision;
      this.#directories.clear();
    }
    let headers = this.#directories.get(path);
    if (!headers) {
      headers = this.buildHeaders(path);
      if (this.#directories.size >= 64) this.#directories.clear();
      this.#directories.set(path, headers);
    }
    return headers;
  }
  private buildHeaders(path: string) {
    pathOf(path);
    const files = new Map<string, MemoryRecord>(),
      dirs = new Set<string>(),
      layerCandidates = new Map<string, MemoryRecord[]>();
    const isHidden = this.#hiddenPredicate();
    let exists = path === "/";
    for (const m of this.#mounts) {
      if (m.path !== path && nested(m.path, path)) {
        dirs.add(
          m.path.slice(path === "/" ? 1 : path.length + 1).split("/")[0],
        );
        exists = true;
      }
      if (!nested(path, m.path)) continue;
      const child =
        path === m.path
          ? ""
          : path.slice(m.path === "/" ? 1 : m.path.length + 1);
      for (const d of m.sources) {
        if (child && (d.locator || child.includes("/"))) continue;
        const layer = d.locator || child;
        const rows = this.#engine.store.records(
          this.#access.narrow([d.space]),
          layer,
        );
        if (!layer) {
          for (const row of rows)
            if (
              this.#access.permits(row.ref, this.#allowed) &&
              !isHidden(row)
            ) {
              const bucket = layerCandidates.get(row.layer) ?? [];
              bucket.push(row);
              layerCandidates.set(row.layer, bucket);
            }
          exists = true;
        } else {
          if (!child) exists = true;
          for (const row of rows)
            if (
              this.#access.permits(row.ref, this.#allowed) &&
              !isHidden(row)
            ) {
              files.set(refKey(row.ref), row);
              exists = true;
            }
        }
      }
    }
    if (!exists) throw new VolumeFileNotFoundError("View directory not found");
    const groups = new Map<string, MemoryRecord[]>();
    for (const row of files.values()) {
      const stem = this.#readableFileNames
        ? readableMemoryFileName(row.title, row.ref.memoryId).slice(0, -3)
        : digest(row.ref.memoryId).slice(0, 16);
      const group = groups.get(stem) ?? [];
      group.push(row);
      groups.set(stem, group);
    }
    const byName = new Map<string, ViewEntry>();
    const byRef = new Map<string, string>();
    for (const [stem, group] of groups) {
      for (const row of group) {
        const suffix =
          group.length > 1 || dirs.has(stem + ".md")
            ? "@" + digest(spaceKey(row.ref.space)).slice(0, 16)
            : "";
        const name = stem + suffix + ".md";
        validateVolumePath(name);
        if (byName.has(name) || dirs.has(name))
          throw Error("View name conflict");
        byName.set(name, {
          name,
          type: "file",
          ref: row.ref,
          description: row.title,
        });
        byRef.set(refKey(row.ref), name);
      }
    }
    return { dirs, layerCandidates, byName, byRef };
  }
  async list(path = "/"): Promise<ViewEntry[]> {
    return this.#engine.request(async () => {
      const { layerCandidates, byName } = this.#headers(path);
      const candidates = [
        ...[...byName.values()].map((entry) => entry.ref!),
        ...[...layerCandidates.values()].flatMap((rows) =>
          rows.map((row) => row.ref),
        ),
      ];
      const visible = new Set(
        (
          await this.#engine.visibleRefs(this.#access, candidates, {
            allowedRefs: this.#allowed,
          })
        ).map(refKey),
      );
      const current = this.#headers(path);
      const directories = new Set(current.dirs);
      for (const [name, rows] of current.layerCandidates)
        if (rows.some((row) => visible.has(refKey(row.ref))))
          directories.add(name);
      const list: ViewEntry[] = [...directories]
        .sort()
        .map((name) => ({ name, type: "directory" }));
      for (const entry of current.byName.values())
        if (visible.has(refKey(entry.ref!))) list.push(entry);
      if (!directories.has("index.md"))
        list.push({ name: "index.md", type: "file", synthetic: true });
      return list;
    });
  }
  /** Locate a verified reference in the actual file projection. The file is checked again when read. */
  pathFor(ref: MemoryRef, layer: string) {
    if (!this.#access.permits(ref, this.#allowed)) return;
    for (const mount of [...this.#mounts].sort(
      (a, b) =>
        Number(nested(b.path, this.#taskPath)) -
          Number(nested(a.path, this.#taskPath)) ||
        a.path.localeCompare(b.path),
    )) {
      for (const source of mount.sources) {
        if (
          spaceKey(source.space) !== spaceKey(ref.space) ||
          (source.locator && source.locator !== layer)
        )
          continue;
        const parent = source.locator ? mount.path : join(mount.path, layer);
        try {
          const name = this.#headers(parent).byRef.get(refKey(ref));
          if (name) return join(parent, name);
        } catch (error) {
          if (!(error instanceof VolumeFileNotFoundError)) throw error;
        }
      }
    }
  }
  async read(path: string) {
    pathOf(path);
    const i = path.lastIndexOf("/"),
      parent = path.slice(0, i) || "/",
      name = path.slice(i + 1);
    if (name === "index.md") {
      const entries = await this.list(parent);
      if (!entries.some((entry) => entry.synthetic))
        throw new VolumeFileNotFoundError("Virtual file not found");
      const refs = entries.flatMap((e) => (e.ref ? [e.ref] : []));
      if (
        (
          await this.#engine.visibleRefs(this.#access, refs, {
            allowedRefs: this.#allowed,
          })
        ).length !== refs.length
      )
        throw new PermissionDenied("View changed during rendering");
      return [
        "# " + (parent.split("/").pop() || "Memory"),
        "",
        ...entries
          .filter((e) => !e.synthetic)
          .map(
            (e) =>
              "- [" +
              e.name +
              "](./" +
              encodeURIComponent(e.name) +
              ")" +
              (e.description ? " — " + e.description : ""),
          ),
      ].join("\n");
    }
    const entry = this.#headers(parent).byName.get(name);
    if (!entry?.ref)
      throw new VolumeFileNotFoundError("Virtual file not found");
    const item = await this.#engine.readEvidence(this.#access, entry.ref, {
      allowedRefs: this.#allowed,
    });
    const current = this.#headers(parent).byName.get(name)?.ref;
    if (!item || !current || refKey(current) !== refKey(item.ref))
      throw new VolumeFileNotFoundError("Virtual file not found");
    return "# " + item.title + "\n\n" + item.text + "\n";
  }
  async references(path = "/") {
    pathOf(path);
    const refs: MemoryRef[] = [];
    const isHidden = this.#hiddenPredicate();
    for (const m of this.#mounts)
      for (const d of m.sources) {
        for (const row of this.#engine.store.records(
          this.#access.narrow([d.space]),
          d.locator,
        )) {
          if (
            !isHidden(row) &&
            nested(d.locator ? m.path : join(m.path, row.layer), path)
          )
            refs.push(row.ref);
        }
      }
    return this.#engine.visibleRefs(this.#access, unique(refs), {
      allowedRefs: this.#allowed,
    });
  }
  async search(
    query: string,
    budget: number,
    path = this.#taskPath,
    options: RecallOptions = {},
  ) {
    const refs = await this.references(path);
    return this.#engine.recall(this.#access, query, budget, {
      ...options,
      allowedRefs: refs.filter((r) =>
        this.#access.permits(r, options.allowedRefs),
      ),
    });
  }
  writeTarget(path: string) {
    const targets = this.#mounts.filter(
      (m) => m.path === pathOf(path) && m.writeSpace,
    );
    if (
      !(this.#access instanceof AccessContext) ||
      this.#allowed !== undefined ||
      targets.length !== 1
    )
      throw new PermissionDenied("Missing unique writable mount");
    const target = targets[0].writeSpace!;
    this.#access.requireWrite(target);
    return structuredClone(target);
  }
  async observe(path: string, events: Source[], options?: ObserveOptions) {
    const target = this.writeTarget(path);
    if (events.some((e) => spaceKey(e.ref.space) !== spaceKey(target)))
      throw new PermissionDenied("Wrong view target");
    return this.#engine.observe(
      this.#access as AccessContext,
      target,
      events,
      options,
    );
  }
}
