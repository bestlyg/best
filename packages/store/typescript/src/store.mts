import { Catalog, type StoreOptions } from "./catalog.mjs";
import { encode, split, links } from "./objects.mjs";

type Entry = ["f" | "d", string, number | null];
type Tree = Map<string, Entry>;
type Commit = [string, string[], string];
type FileData = [number, [string, number][]];
type Action =
  | { op: "write"; data: Uint8Array | string }
  | { op: "move"; data: Entry }
  | { op: "mkdir" | "rmdir" | "unlink" | "detach" };
type Edit = [string[], Action];
type Changes = Record<string, Uint8Array | string | null>;
type Decisions = Record<string, "ours" | "theirs">;
const order = (a: string, b: string) =>
  Buffer.compare(Buffer.from(a), Buffer.from(b));
function ref(name: string) {
  if (
    !/^[A-Za-z0-9][A-Za-z0-9._/-]{0,199}$/.test(name) ||
    name.split("/").some((n) => !n || n === "." || n === "..")
  )
    throw Error("Invalid reference");
  return name;
}
function parts(path: string) {
  const names = path.split("/");
  if (
    names.length > 128 ||
    names.some(
      (p) =>
        !p ||
        p === "." ||
        p === ".." ||
        /[\\\x00-\x1f]/.test(p) ||
        Buffer.byteLength(p) > 255 ||
        !p.isWellFormed(),
    )
  )
    throw Error("Invalid relative path");
  return names;
}
function entry(name: string, [kind, version, size]: Entry) {
  return {
    name,
    type: kind === "f" ? ("file" as const) : ("directory" as const),
    version,
    size,
  };
}
const dir = (item?: Entry) => (item?.[0] === "d" ? item[1] : undefined);
const same = (a?: Entry, b?: Entry) => a?.[1] === b?.[1];
export class MissingPath extends Error {}
/** 引用已移动或合并存在冲突。paths 仅列出需要解决的冲突路径。 */
export class StoreConflict extends Error {
  constructor(
    message: string,
    readonly paths: string[] = [],
  ) {
    super(message);
  }
}
/** 目录历史库。每次写入都校验预期的分支版本。 */
export class BestStore {
  private constructor(private db: Catalog) {}
  /** @internal */
  get storagePaths() {
    return [...this.db.storagePaths];
  }
  /** 打开本地 SQLite 或宿主提供的 PostgreSQL 专用连接。 */
  static async open(options: StoreOptions = {}) {
    const db = new Catalog(options);
    try {
      await db.init();
    } catch (err) {
      await db.close();
      throw err;
    }
    return new BestStore(db);
  }
  /** 关闭本地库。宿主负责关闭传入的客户端。 */
  close() {
    return this.db.close();
  }
  private async tip(branch: string): Promise<string> {
    const row = (
      await this.db.sql(
        "SELECT id FROM best_refs WHERE name=?",
        "b/" + ref(branch),
      )
    )[0];
    if (!row) throw Error("Unknown branch");
    return row.id;
  }
  /** 返回分支当前提交。 */
  head(branch = "main") {
    return this.db.transaction(() => this.tip(branch));
  }
  private async check(branch: string, expected: string) {
    if ((await this.tip(branch)) !== expected)
      throw new StoreConflict("Branch moved");
  }
  private reference(
    prefix: string,
    name: string,
    version: string,
    remove = false,
  ) {
    return this.db.transaction(async () => {
      const label = prefix + ref(name);
      const row = (
        await this.db.sql("SELECT id FROM best_refs WHERE name=?", label)
      )[0];
      if (remove) {
        if (!row || row.id !== version)
          throw new StoreConflict("Reference moved");
        await this.db.sql("DELETE FROM best_refs WHERE name=?", label);
      } else {
        if (row) throw new StoreConflict("Reference exists");
        await this.fields(version);
        await this.db.sql("INSERT INTO best_refs VALUES(?,?)", label, version);
      }
    });
  }
  /** 从指定提交创建新分支。 */
  fork(name: string, version: string) {
    return this.reference("b/", name, version);
  }
  /** 删除非主分支。 */
  async deleteBranch(name: string, expected: string) {
    if (name === "main") throw Error("Cannot delete main");
    await this.reference("b/", name, expected, true);
  }
  /** 添加保留点。 */
  pin(name: string, version: string) {
    return this.reference("p/", name, version);
  }
  /** 按预期版本解除保留。 */
  unpin(name: string, expected: string) {
    return this.reference("p/", name, expected, true);
  }
  private fields(key: string) {
    return this.db.fields<Commit>(key, "C");
  }
  /** 读取根树、父版本和提交说明。 */
  describe(version: string) {
    return this.db.transaction(async () => {
      const [root, parents, message] = await this.fields(version);
      return { root, parents, message };
    });
  }
  private async root(version: string) {
    return (await this.fields(version))[0];
  }
  private async tree(key?: string): Promise<Tree> {
    const tree: Tree = new Map();
    if (key)
      for (const [name, ...value] of await this.db.fields<[string, ...Entry][]>(
        key,
        "T",
      ))
        tree.set(name, value);
    return tree;
  }
  private save(tree: Tree) {
    return this.db.put(
      encode(
        "T",
        [...tree.keys()].sort(order).map((name) => [name, ...tree.get(name)!]),
      ),
    );
  }
  private async lookup(root: string, path: string): Promise<Entry> {
    let value: Entry = ["d", root, null];
    for (const name of path === "" ? [] : parts(path)) {
      if (value[0] !== "d") throw Error("Not a directory");
      const item: Entry | undefined = (await this.tree(value[1])).get(name);
      if (!item) throw new MissingPath(path);
      value = item;
    }
    return value;
  }
  /** 查询指定提交中的文件或目录。 */
  stat(version: string, path: string) {
    return this.db.transaction(async () =>
      entry(
        path.slice(path.lastIndexOf("/") + 1),
        await this.lookup(await this.root(version), path),
      ),
    );
  }
  /** 按 UTF-8 顺序返回直接子项。 */
  list(version: string, path = "") {
    return this.db.transaction(async () => {
      const [kind, key] = await this.lookup(await this.root(version), path);
      if (kind !== "d") throw Error("Not a directory");
      return [...(await this.tree(key))].map(([name, item]) =>
        entry(name, item),
      );
    });
  }
  /** 只读取范围内的块。 */
  read(version: string, path: string, offset = 0, length?: number) {
    return this.db.transaction(async () => {
      if (
        !Number.isSafeInteger(offset) ||
        offset < 0 ||
        (length !== undefined && (!Number.isSafeInteger(length) || length < 0))
      )
        throw Error("Invalid range");
      const [kind, key] = await this.lookup(await this.root(version), path);
      if (kind !== "f") throw Error("Is a directory");
      const [size, chunks] = await this.db.fields<FileData>(key, "F");
      const end = length === undefined ? size : Math.min(size, offset + length);
      const out: Buffer[] = [];
      let pos = 0;
      for (const [chunk, n] of chunks) {
        if (pos >= end || end <= offset) break;
        if (pos + n > offset) {
          const raw = await this.db.get(chunk);
          if (raw[0] !== 66 || raw.length !== n + 1)
            throw Error("Invalid block");
          out.push(
            raw.subarray(
              1 + Math.max(0, offset - pos),
              1 + Math.min(n, end - pos),
            ),
          );
        }
        pos += n;
      }
      return Buffer.concat(out);
    });
  }
  private async file(data: string | Uint8Array, prior?: Entry): Promise<Entry> {
    if (typeof data === "string") {
      if (!data.isWellFormed()) throw Error("Invalid text");
      data = Buffer.from(data);
    }
    if (!(data instanceof Uint8Array))
      throw TypeError("Expected bytes or text");
    const old = prior ? (await this.db.fields<FileData>(prior[1], "F"))[1] : [];
    const chunks: [string, number][] = [];
    for (const chunk of split(data)) {
      const key = await this.db.put(
        Buffer.concat([Buffer.from("B"), chunk]),
        old[chunks.length]?.[0],
      );
      chunks.push([key, chunk.length]);
    }
    return [
      "f",
      await this.db.put(encode("F", [data.length, chunks])),
      data.length,
    ];
  }
  private async edit(root: string | undefined, edits: Edit[]): Promise<string> {
    // A multi-file commit rewrites each directory at most once.
    const tree = await this.tree(root),
      nested = new Map<string, Edit[]>();
    for (const [names, action] of edits) {
      const name = names[0];
      if (names.length > 1) {
        if (!nested.has(name)) nested.set(name, []);
        nested.get(name)!.push([names.slice(1), action]);
        continue;
      }
      const old = tree.get(name);
      if (action.op === "mkdir" || action.op === "move") {
        if (old) throw Error("Already exists");
        tree.set(
          name,
          action.op === "move"
            ? action.data
            : ["d", await this.save(new Map()), null],
        );
      } else if (action.op === "write") {
        if (old?.[0] === "d") throw Error("Is a directory");
        tree.set(name, await this.file(action.data, old));
      } else {
        if (!old) throw new MissingPath(name);
        if (action.op === "unlink" && old[0] === "d")
          throw Error("Is a directory");
        if (
          action.op === "rmdir" &&
          (old[0] !== "d" || (await this.tree(old[1])).size)
        )
          throw Error("Expected empty directory");
        tree.delete(name);
      }
    }
    for (const [name, children] of nested) {
      const old = tree.get(name);
      if (old && old[0] !== "d") throw Error("Not a directory");
      if (!old && children.some(([, action]) => action.op !== "write"))
        throw new MissingPath(name);
      tree.set(name, ["d", await this.edit(old?.[1], children), null]);
    }
    return this.save(tree);
  }
  private async advance(branch: string, key: string) {
    await this.db.sql(
      "UPDATE best_refs SET id=? WHERE name=?",
      key,
      "b/" + branch,
    );
  }
  private async publish(
    branch: string,
    root: string,
    parents: string[],
    message: string,
  ) {
    if (typeof message !== "string" || !message.isWellFormed())
      throw Error("Invalid message");
    const key = await this.db.put(encode("C", [root, parents, message]));
    await this.advance(branch, key);
    return key;
  }
  /** 一次发布多文件变更，null 删除文件。 */
  commit(branch: string, expected: string, changes: Changes, message = "") {
    const batch = Object.entries(changes).map(
      ([path, data]) =>
        [path, data instanceof Uint8Array ? Buffer.from(data) : data] as const,
    );
    return this.db.transaction(async () => {
      await this.check(branch, expected);
      const edits: Edit[] = batch
        .sort(([a], [b]) => order(a, b))
        .map(([path, data]) => [
          parts(path),
          data === null ? { op: "unlink" } : { op: "write", data },
        ]);
      const root = await this.edit(await this.root(expected), edits);
      return this.publish(branch, root, [expected], message);
    });
  }
  private directory(
    branch: string,
    expected: string,
    path: string,
    op: "mkdir" | "rmdir",
  ) {
    return this.db.transaction(async () => {
      await this.check(branch, expected);
      const root = await this.edit(await this.root(expected), [
        [parts(path), { op }],
      ]);
      return this.publish(branch, root, [expected], op);
    });
  }
  /** 创建空目录。 */
  mkdir(branch: string, expected: string, path: string) {
    return this.directory(branch, expected, path, "mkdir");
  }
  /** 移除空目录。 */
  rmdir(branch: string, expected: string, path: string) {
    return this.directory(branch, expected, path, "rmdir");
  }
  /** 原子移动文件或目录，拒绝覆盖。 */
  rename(branch: string, expected: string, source: string, target: string) {
    return this.db.transaction(async () => {
      await this.check(branch, expected);
      let root = await this.root(expected);
      const data = await this.lookup(root, source);
      if (source === target || target.startsWith(source + "/"))
        throw Error("Invalid move");
      root = await this.edit(root, [
        [parts(source), { op: "detach" }],
        [parts(target), { op: "move", data }],
      ]);
      return this.publish(branch, root, [expected], "rename");
    });
  }
  /** 跳过相同子树，返回新增、移除和修改路径。 */
  diff(before: string, after: string) {
    return this.db.transaction(async () => {
      const result = {
        added: [] as string[],
        removed: [] as string[],
        changed: [] as string[],
      };
      const walk = async (
        prefix: string,
        left?: string,
        right?: string,
      ): Promise<void> => {
        if (left === right) return;
        const a = await this.tree(left),
          b = await this.tree(right);
        for (const name of [...new Set([...a.keys(), ...b.keys()])].sort(
          order,
        )) {
          const x = a.get(name),
            y = b.get(name);
          if (same(x, y)) continue;
          const path = prefix + name;
          if (!(dir(x) && dir(y)))
            result[!x ? "added" : !y ? "removed" : "changed"].push(path);
          await walk(path + "/", dir(x), dir(y));
        }
      };
      await walk("", await this.root(before), await this.root(after));
      return result;
    });
  }
  private async ancestors(version: string) {
    const graph = new Map<string, string[]>(),
      todo = [version];
    while (todo.length) {
      const key = todo.pop()!;
      if (graph.has(key)) continue;
      const parents = (await this.fields(key))[1];
      graph.set(key, parents);
      todo.push(...parents);
    }
    return graph;
  }
  /** 按路径三方合并。冲突未全部解决时整个事务回滚。 */
  merge(
    branch: string,
    expected: string,
    source: string,
    resolutions: Decisions = {},
    message = "merge",
  ) {
    return this.db.transaction(async () => {
      await this.check(branch, expected);
      const left = await this.ancestors(expected),
        right = await this.ancestors(source);
      const common = [...left.keys()].filter((id) => right.has(id)),
        bases = new Set(common);
      for (const key of common) for (const p of left.get(key)!) bases.delete(p);
      if (bases.size !== 1) throw new StoreConflict("No unique merge base");
      const [base] = bases,
        choices = new Map(Object.entries(resolutions)),
        conflicts: string[] = [];
      if (base === expected || base === source) {
        if (choices.size) throw Error("Unused resolution");
        const tip = base === source ? expected : source;
        await this.advance(branch, tip);
        return tip;
      }
      const combine = async (
        prefix: string,
        original: string | undefined,
        ours: string,
        theirs: string,
      ): Promise<string> => {
        const a = await this.tree(original),
          b = await this.tree(ours),
          c = await this.tree(theirs),
          out: Tree = new Map();
        for (const name of [
          ...new Set([...a.keys(), ...b.keys(), ...c.keys()]),
        ].sort(order)) {
          const path = prefix + name,
            old = a.get(name),
            x = b.get(name),
            y = c.get(name);
          let value: Entry | undefined;
          if (same(x, y) || same(y, old)) value = x;
          else if (same(x, old)) value = y;
          else if (dir(x) && dir(y) && (!old || dir(old)))
            value = [
              "d",
              await combine(path + "/", dir(old), dir(x)!, dir(y)!),
              null,
            ];
          else {
            const choice = choices.get(path);
            choices.delete(path);
            if (choice !== "ours" && choice !== "theirs") conflicts.push(path);
            value = choice === "ours" ? x : y;
          }
          if (value) out.set(name, value);
        }
        return this.save(out);
      };
      const root = await combine(
        "",
        await this.root(base),
        await this.root(expected),
        await this.root(source),
      );
      if (conflicts.length)
        throw new StoreConflict("Merge conflict", conflicts);
      if (choices.size) throw Error("Unused resolution");
      return this.publish(branch, root, [expected, source], message);
    });
  }
  /** 仅传输缺失的逻辑对象，检查并快进目标分支。 */
  async syncTo(
    destination: BestStore,
    version: string,
    branch: string,
    expected: string,
  ) {
    const target = destination.db;
    const known = await target.transaction(async () => {
      await destination.check(branch, expected);
      return new Set(
        (await target.sql("SELECT id FROM best_objects")).map((row) => row.id),
      );
    });
    // Do not hold two database locks at once. Revalidate the frontier before publication.
    const payload = new Map<string, Buffer>(),
      frontier = new Set<string>();
    await this.db.transaction(async () => {
      if (!(await this.ancestors(version)).has(expected))
        throw new StoreConflict("Non fast-forward");
      const todo = [version];
      while (todo.length) {
        const key = todo.pop()!;
        if (known.has(key)) frontier.add(key);
        else if (!payload.has(key)) {
          const raw = await this.db.get(key);
          payload.set(key, raw);
          for (const child of links(raw)) todo.push(child);
        }
      }
    });
    await target.transaction(async () => {
      await destination.check(branch, expected);
      for (const key of frontier)
        if (!(await target.row(key)))
          throw new StoreConflict("Destination collected objects, retry");
      for (const raw of payload.values()) await target.put(raw);
      await destination.advance(branch, version);
    });
    return payload.size;
  }
  /** 回收全部分支与保留点不可达的对象。 */
  gc() {
    return this.db.collect();
  }
  /** 返回对象、差量和引用数量。 */
  stats() {
    return this.db.transaction(async () => {
      const [obj] = await this.db.sql(
        "SELECT count(*) AS total,count(base) AS deltas FROM best_objects",
      );
      const [refs] = await this.db.sql(
        "SELECT count(*) AS total FROM best_refs",
      );
      return {
        objects: Number(obj.total),
        deltas: Number(obj.deltas),
        refs: Number(refs.total),
      };
    });
  }
}
