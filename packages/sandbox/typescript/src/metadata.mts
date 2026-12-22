import type { VirtualFileSystem } from "./vfs.mjs";
import {
  VolumeFileNotFoundError,
  Volume,
  type VolumeEntry,
} from "best-vfs";
import { reader } from "best-vfs/extension";
import type { Budget } from "./budget.mjs";
type Directory = {
  entries: VolumeEntry[];
  index: Map<string, VolumeEntry>;
  cost: number;
  cursor: AsyncIterator<VolumeEntry>;
  done: boolean;
};

/** Per-execution authorized metadata, paging and whole-file fallback. */
export class DirectoryCache {
  private generation = 0;
  private readers = new Map<Volume, Volume>();
  reader(volume: Volume, path: string): readonly [Volume, string] {
    const [source, p] = reader(volume, path);
    let view = this.readers.get(source);
    if (!view) {
      const custom = source.executionView();
      if (!(custom instanceof Volume) || !custom.capabilities.read)
        throw TypeError("Expected a readable execution view");
      view = custom.view(this.budget, String(this.readers.size));
      if (
        !["range", "whole", "adaptive"].includes(view.rangeMode) ||
        (view.rangeMode !== "whole" &&
          view.readRange === Volume.prototype.readRange)
      )
        throw Error("Invalid volume range mode");
      this.readers.set(source, view);
    }
    return [view, p];
  }
  constructor(
    readonly vfs: VirtualFileSystem,
    readonly budget: Budget,
  ) {}
  clear() {
    this.generation++;
  }
  private key(kind: string, path: string) {
    return (
      kind + ":" + this.generation + ":" + this.vfs.generation + ":" + path
    );
  }
  private pending = new Map<string, Promise<void>>();
  get(path: string, name?: string, limit = Infinity) {
    return this.serial(path, () => this.advance(path, name, 0, limit));
  }
  private serial<T>(path: string, task: () => Promise<T>) {
    const request = (this.pending.get(path) ?? Promise.resolve()).then(task);
    const release = () => {
      if (this.pending.get(path) === pending) this.pending.delete(path);
    };
    const pending = request.then(release, release);
    this.pending.set(path, pending);
    return request;
  }
  private start(path: string, batch?: readonly VolumeEntry[]): Directory {
    const charge = (child: VolumeEntry) => {
      if (--this.budget.entries < 0)
        this.budget.fail("Volume entry limit exceeded");
      state.cost +=
        192 +
        Buffer.byteLength(child.name) +
        Buffer.byteLength(child.version ?? "");
      if (state.cost > this.budget.directoryBytes)
        this.budget.fail("Volume directory exceeds in-flight byte limit");
    };
    const state: Directory = {
      entries: [],
      index: new Map(),
      cost: 256 + Buffer.byteLength(path),
      cursor: this.vfs.entries(path, charge, batch)[Symbol.asyncIterator](),
      done: false,
    };
    return state;
  }
  private async batch(path: string, volume: Volume, relative: string) {
    const b = this.budget,
      generation = this.key("directory", path);
    let ceiling = Math.min(
      b.capacity,
      Math.floor(b.directoryBytes / 2),
      b.process,
    );
    let limit = Math.min(b.prefetch, b.entries, Math.floor(ceiling / 256));
    if (
      limit < 2 ||
      volume.capabilities.writable ||
      !volume.capabilities.read ||
      volume.listTree === Volume.prototype.listTree ||
      !this.vfs.canBatch(path)
    )
      return;
    const batch = await volume.listTree(relative, limit, ceiling);
    if (batch === undefined) return;
    if (!batch.has("") || batch.size > limit + 1)
      throw Error("Invalid directory batch");
    const states = new Map<string, Directory>();
    for (const name of [
      "",
      ...Array.from(batch.keys()).filter((n) => n !== ""),
    ]) {
      if (
        name !== "" &&
        states.get(path)!.index.get(name)?.type !== "directory"
      )
        throw Error("Invalid directory batch parent");
      const full = name ? path + "/" + name : path,
        entries = batch.get(name)!;
      if (!Array.isArray(entries) || entries.length > limit)
        throw Error("Directory batch exceeds limit");
      limit -= entries.length;
      const state = this.start(full, entries);
      for (;;) {
        const item = await state.cursor.next();
        if (item.done) break;
        state.entries.push(item.value);
        state.index.set(item.value.name, item.value);
      }
      state.done = true;
      ceiling -= state.cost;
      if (ceiling < 0) b.fail("Directory batch exceeds byte limit");
      states.set(full, state);
    }
    if (generation !== this.key("directory", path))
      b.fail("Directory changed during batch");
    for (const [full, state] of states) {
      const key = this.key("directory", full);
      if (full !== path && !b.get(key) && !this.pending.has(full))
        b.put(key, state, state.cost);
    }
    return states.get(path);
  }
  private async advance(
    path: string,
    name: string | undefined,
    offset: number,
    limit: number,
  ) {
    const [volume, relative] = this.vfs.resolve(path, "listDir");
    const key = this.key("directory", path);
    let state = this.budget.get<Directory>(key);
    if (state) {
      if (offset > state.entries.length)
        throw Error("Invalid directory offset");
      if (
        state.done ||
        (name !== undefined && state.index.has(name)) ||
        state.entries.length >= limit
      )
        return state;
      this.budget.drop(key, state);
    }
    if (!state) {
      if (offset) this.budget.fail("Directory pagination expired");
      state = (await this.batch(path, volume, relative)) ?? this.start(path);
    }
    if (offset > state.entries.length) throw Error("Invalid directory offset");
    try {
      while (!state.done && state.entries.length < limit) {
        if (name !== undefined && state.index.has(name)) break;
        const item = await state.cursor.next();
        if (item.done) {
          state.done = true;
          break;
        }
        state.entries.push(item.value);
        state.index.set(item.value.name, item.value);
      }
      if (key !== this.key("directory", path))
        this.budget.fail("Directory changed during pagination");
      const cursor = state.cursor;
      if (
        !this.budget.put(
          key,
          state,
          state.cost,
          volume.capabilities.writable ? 250 : undefined,
          false,
          state.done
            ? undefined
            : () => {
                void cursor.return?.().catch(() => {});
              },
        ) &&
        !state.done
      ) {
        await cursor.return?.();
      }
      return state;
    } catch (error) {
      this.clear();
      await state.cursor.return?.();
      throw error;
    }
  }
  async size(path: string, v: Volume, p: string, listing = false) {
    const key = this.key("size", path);
    const cached = this.budget.get<number>(key);
    if (cached !== undefined) return cached;
    let size: number | undefined;
    if (listing || v.stat === Volume.prototype.stat) {
      size = await v.metadataSize(p);
      if (size === undefined && !listing)
        return (await this.whole(path, v, p)).length;
    } else size = (await v.stat(p)).size;
    if (size === undefined && listing) return;
    if (size === undefined || !Number.isSafeInteger(size) || size < 0)
      throw Error("Missing or invalid file size");
    if (!v.pinsMetadata)
      this.budget.put(
        key,
        size,
        128 + Buffer.byteLength(path),
        v.capabilities.writable ? 250 : undefined,
      );
    return size;
  }
  page(path: string, offset: number, details: boolean) {
    // Keep the cursor available until the page finishes enriching metadata.
    return this.serial(path, () => this.buildPage(path, offset, details));
  }
  private async details(path: string, children: VolumeEntry[]) {
    const sizes = new Map<string, number | undefined>();
    const groups = new Map<
      Volume,
      { name: string; full: string; p: string }[]
    >();
    for (const { name, type, size } of children) {
      if (type !== "file" || size !== undefined) continue;
      const full = path + "/" + name;
      const [source, p] = this.reader(...this.vfs.resolve(full, "read"));
      const cached = this.budget.get<number>(this.key("size", full));
      if (cached !== undefined) {
        sizes.set(name, cached);
        continue;
      }
      if (!groups.has(source)) groups.set(source, []);
      groups.get(source)!.push({ name, full, p });
    }
    for (const [source, group] of groups) {
      const values = await source.metadataSizes(group.map((item) => item.p));
      if (values === undefined) {
        await this.budget.metadata(group, async ({ name, full, p }) => {
          sizes.set(
            name,
            await this.size(full, source, p, true).catch(() => undefined),
          );
        });
        continue;
      }
      if (!Array.isArray(values) || values.length !== group.length)
        throw Error("Invalid batch metadata");
      for (const [i, { name, full }] of group.entries()) {
        const value = values[i];
        if (value === undefined) continue;
        if (!Number.isSafeInteger(value) || value < 0)
          throw Error("Invalid batch metadata");
        sizes.set(name, value);
        this.budget.put(
          this.key("size", full),
          value,
          128 + Buffer.byteLength(full),
          source.capabilities.writable ? 250 : undefined,
        );
      }
    }
    return sizes;
  }
  private async buildPage(path: string, offset: number, details: boolean) {
    if (!Number.isSafeInteger(offset) || offset < 0)
      throw Error("Invalid directory offset");
    const { entries, done } = await this.advance(
      path,
      undefined,
      offset,
      offset + this.budget.page,
    );
    const page: VolumeEntry[] = [];
    let remaining = Math.min(1 << 20, this.budget.inflight);
    const children = entries.slice(offset, offset + this.budget.page);
    const key = this.key("directory", path);
    const sizes = details
      ? await this.budget.hold(
          key,
          this.vfs.resolve(path, "listDir")[0].capabilities.writable
            ? 250
            : this.budget.ttl,
          () => this.details(path, children),
        )
      : undefined;
    if (key !== this.key("directory", path))
      this.budget.fail("Directory changed during pagination");
    for (const child of children) {
      const { name, type } = child;
      const size = child.size ?? sizes?.get(name);
      const item = size === undefined ? { name, type } : { name, type, size };
      remaining -= Buffer.byteLength(JSON.stringify(item)) + 1;
      if (remaining < 0) {
        if (!page.length)
          this.budget.fail("Volume entry exceeds page byte limit");
        break;
      }
      page.push(item);
    }
    const end = offset + page.length;
    const more = !done || end < entries.length;
    if (more && !this.budget.get(this.key("directory", path)))
      this.budget.fail("Insufficient cache or TTL for directory pagination");
    return { entries: page, next: more ? end : null };
  }
  async whole(path: string, v: Volume, p: string) {
    const key = this.key("whole", path);
    const cached = this.budget.get<Uint8Array>(key);
    if (cached) return cached;
    const maxBytes = this.budget.fallback;
    const i = path.lastIndexOf("/");
    const dir = this.budget.get<Directory>(
      this.key("directory", path.slice(0, i)),
    );
    if ((dir?.index.get(path.slice(i + 1))?.size ?? 0) > maxBytes)
      this.budget.fail("Volume whole-file fallback exceeds byte limit");
    const data = await v.read(p, { maxBytes }).catch((e) => {
      if (e instanceof VolumeFileNotFoundError) throw e;
      return this.budget.fail(
        "Volume whole-file fallback failed or exceeded byte limit",
      );
    });
    if (data.byteLength > maxBytes)
      this.budget.fail("Volume whole-file fallback exceeds byte limit");
    if (!v.capabilities.writable)
      this.budget.put(
        key,
        data,
        data.byteLength + Buffer.byteLength(path) + 128,
      );
    return data;
  }
}
