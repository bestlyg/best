import {
  resolveContext,
  type InjectionRule,
  type ContextRequest,
} from "./injection.mjs";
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
  rules?: readonly InjectionRule[];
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
  readonly #rules: readonly InjectionRule[];
  readonly #mounts: Mount[];
  readonly #allowed?: readonly Ref[];
  readonly #access: ReadScope;
  readonly #engine: MemoryEngine;
  readonly #taskPath: string;
  readonly #deliveryPolicy: DeliveryPolicy;
  readonly #includeHidden: boolean;
  readonly #readableFileNames: boolean;
  constructor(
    engine: MemoryEngine,
    access: ReadScope,
    plan: ViewPlan,
    options: {
      task?: string;
      allowedRefs?: readonly Ref[];
      deliveryPolicy?: DeliveryPolicy;
      includeHidden?: boolean;
      readableFileNames?: boolean;
    } = {},
  ) {
    this.#engine = engine;
    this.#rules = structuredClone(plan.rules ?? []);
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
  #headers(path: string) {
    pathOf(path);
    const files = new Map<string, MemoryRecord>(),
      dirs = new Set<string>(),
      layerCandidates = new Map<string, MemoryRecord[]>();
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
    const isHidden = (row: MemoryRecord): boolean => {
      if (this.#includeHidden) return false;
      const states =
        statesById.get(`${spaceKey(row.ref.space)}|${row.ref.memoryId}`) ?? [];
      return (
        resolveEffectiveDelivery({
          targetKind: "memory",
          layer: row.layer,
          states,
          policy: this.#deliveryPolicy,
        }).mode === "hidden"
      );
    };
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
            if (this.#access.permits(row.ref, this.#allowed) && !isHidden(row)) {
              const bucket = layerCandidates.get(row.layer) ?? [];
              bucket.push(row);
              layerCandidates.set(row.layer, bucket);
            }
          exists = true;
        } else {
          if (!child) exists = true;
          for (const row of rows)
            if (this.#access.permits(row.ref, this.#allowed) && !isHidden(row)) {
              files.set(refKey(row.ref), row);
              exists = true;
            }
        }
      }
    }
    if (!exists) throw new VolumeFileNotFoundError("View directory not found");
    return { files, dirs, layerCandidates };
  }
  async list(path = "/"): Promise<ViewEntry[]> {
    return this.#engine.request(async () => {
      const { files, dirs, layerCandidates } = this.#headers(path);
      if (layerCandidates.size) {
        const probeRefs = [...layerCandidates.values()].flatMap((list) =>
          list.map((r) => r.ref),
        );
        const visible = new Set(
          (
            await this.#engine.visibleRefs(this.#access, probeRefs, {
              allowedRefs: this.#allowed,
            })
          ).map(refKey),
        );
        for (const [layerName, list] of layerCandidates) {
          if (list.some((r) => visible.has(refKey(r.ref)))) {
            dirs.add(layerName);
          }
        }
      }
      const list: ViewEntry[] = [...dirs]
        .sort()
        .map((name) => ({ name, type: "directory" }));
      const rows = await this.#engine.visibleRefs(
        this.#access,
        [...files.values()].map((r) => r.ref),
        { allowedRefs: this.#allowed },
      );
      const names = new Map<string, MemoryRecord[]>();
      for (const ref of rows) {
        const row = files.get(refKey(ref))!,
          name = this.#readableFileNames
            ? readableMemoryFileName(row.title, row.ref.memoryId).slice(0, -3)
            : digest(row.ref.memoryId).slice(0, 16);
        const group = names.get(name) ?? [];
        group.push(row);
        names.set(name, group);
      }
      for (const [stem, group] of names)
        for (const r of group) {
          const name =
            stem +
            (group.length > 1 || dirs.has(stem + ".md")
              ? "@" + digest(spaceKey(r.ref.space)).slice(0, 16)
              : "") +
            ".md";
          validateVolumePath(name);
          if (list.some((e) => e.name === name))
            throw Error("View name conflict");
          list.push({ name, type: "file", ref: r.ref, description: r.title });
        }
      if (!dirs.has("index.md"))
        list.push({ name: "index.md", type: "file", synthetic: true });
      return list;
    });
  }
  async read(path: string) {
    pathOf(path);
    const i = path.lastIndexOf("/"),
      parent = path.slice(0, i) || "/",
      name = path.slice(i + 1);
    const entries = await this.list(parent),
      entry = entries.find((e) => e.name === name);
    if (!entry) throw new VolumeFileNotFoundError("Virtual file not found");
    if (entry.synthetic) {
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
    if (!entry.ref) throw Error("Virtual path is a directory");
    const item = await this.#engine.readEvidence(this.#access, entry.ref, {
      allowedRefs: this.#allowed,
    });
    if (!item) throw new PermissionDenied("Memory no longer available");
    return "# " + item.title + "\n\n" + item.text + "\n";
  }
  async references(path = "/") {
    pathOf(path);
    const refs: MemoryRef[] = [];
    for (const m of this.#mounts)
      for (const d of m.sources) {
        for (const row of this.#engine.store.records(
          this.#access.narrow([d.space]),
          d.locator,
        )) {
          if (nested(d.locator ? m.path : join(m.path, row.layer), path))
            refs.push(row.ref);
        }
      }
    return this.#engine.visibleRefs(this.#access, unique(refs), {
      allowedRefs: this.#allowed,
    });
  }
  async resolveContext(request: ContextRequest, budget: number) {
    const visible = await this.references(this.#taskPath);
    return resolveContext(
      this.#engine,
      this.#access,
      request,
      this.#rules,
      budget,
      this.#allowed,
      visible,
    );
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
