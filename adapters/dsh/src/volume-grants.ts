import { createHash, randomUUID } from "node:crypto";
import {
  access,
  constants,
  lstat,
  mkdir,
  readFile,
  realpath,
  rename,
  rm,
  writeFile,
} from "node:fs/promises";
import { homedir } from "node:os";
import { dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
import {
  directorySource,
  volumeTypes,
  volumeNameIssue,
  type VolumeSource,
  type Config,
  type MountGrant,
  type Request,
} from "@best-sandbox/ui/model";

import {
  DatabaseVolume,
  DirectoryVolume,
  VolumeCapabilities,
  type Volume,
} from "best-sandbox";
import {
  parseDefinition,
  instantiate,
  dependencies,
  type Definition,
} from "./volume-sources.js";

type Stored = MountGrant & {
  source: VolumeSource;
  identity: string;
  definition?: Definition;
};
const directory = (source: VolumeSource) =>
  directorySource(source) || source === "git";

// Owner grants live outside every scope's TOML. Importing a draft cannot grant
// access, and removing an attachment never deletes a directory or a grant.
function overlap(a: string, b: string) {
  const contains = (root: string, path: string) => {
    const rel = relative(root, path);
    return rel !== ".." && !rel.startsWith(".." + sep) && !isAbsolute(rel);
  };
  return contains(a, b) || contains(b, a);
}
async function identify(path: string, writable: boolean, isDir: boolean) {
  const info = await lstat(path, { bigint: true }).catch(() => {
    throw Error("找不到指定路径或无法访问，请检查宿主路径和权限");
  });
  if (
    (isDir ? !info.isDirectory() : !info.isFile() || info.nlink !== 1n) ||
    dirname(path) === path
  )
    throw Error("请选择有效的文件或非根目录，不支持链接");
  await access(
    path,
    constants.R_OK |
      (isDir ? constants.X_OK : 0) |
      (writable ? constants.W_OK : 0),
  );
  return info.dev + ":" + info.ino;
}

function deploymentPaths(base: Config) {
  const paths = (Object.values(base.mounts ?? {}) as Config[]).map(
    (g) => g.path,
  );
  for (const backend of Object.values(base.backend ?? {}) as Config[]) {
    if (backend.api_key_file) paths.push(backend.api_key_file);
    if (backend.identity_file) paths.push(backend.identity_file);
  }
  return paths;
}

export class VolumeGrants {
  constructor(
    private directory: string,
    private stateRoot: string,
    private protectedPaths: string[],
  ) {}

  private get file() {
    return join(this.directory, "volume-grants.json");
  }

  async read() {
    const text = await readFile(this.file, "utf8").catch((e) => {
      if (e.code === "ENOENT") return "[]";
      throw e;
    });
    const records: Stored[] = JSON.parse(text);
    return {
      revision: createHash("sha256").update(text).digest("hex"),
      records,
      grants: records.map(
        ({ name, source, path, writable, bind, definition }): MountGrant => ({
          name,
          source,
          path: source === "database" ? "" : path,
          writable,
          bind,
          dependsOn: dependencies(definition),
        }),
      ),
    };
  }

  // Construct a fresh graph for each spawn. Read-only views never receive bind
  // handles. Do not open a referenced source as a second root in the session.
  resolver(records: Stored[], base: Config, roots: Config = {}) {
    const opened = new Map<string, Volume>();
    let bytes = 0,
      visits = 0;
    const get = async (
      name: string,
      writable: boolean,
      depth = 0,
    ): Promise<Volume> => {
      const key = name + ":" + writable;
      if (depth > 8 || ++visits > 1024)
        throw Error("数据卷依赖过多或超过 8 层");
      const cached = opened.get(key);
      if (cached) return cached;
      const g = records.find((r) => r.name === name);
      if (
        !g ||
        (writable && !g.writable) ||
        Object.hasOwn(base.mounts ?? {}, name)
      )
        throw Error("未授权的数据卷来源 · /" + name);
      if (g.path) {
        if (
          (await realpath(g.path).catch(() => undefined)) !== g.path ||
          (await identify(g.path, writable, directory(g.source))) !== g.identity
        )
          throw Error("授权文件或目录已变化，请重新授权 · /" + name);
        if (g.source !== "database" && g.source !== "volume")
          await this.protect(g.path, base);
        if (g.source === "archive") {
          bytes += (await lstat(g.path)).size;
          if (bytes > 64 << 20) throw Error("单次挂载 ZIP 总量不能超过 64 MiB");
        }
      }
      const inputs = new Map<string, Volume>();
      for (const id of dependencies(g.definition))
        // Share a writable in-memory root with its read-only views within this
        // session. The view itself always enforces its own capabilities.
        inputs.set(id, await get(id, !!roots[id]?.writable, depth + 1));
      const v = g.definition
        ? await instantiate(name, g.path, g.definition, writable, inputs)
        : new DirectoryVolume(g.path);
      opened.set(key, v);
      return v;
    };
    return async (name: string, spec: Config) => {
      const g = records.find((r) => r.name === name);
      if (
        !g ||
        spec.type !== (directorySource(g.source) ? "directory" : g.source) ||
        (directorySource(g.source) && spec.path !== g.path) ||
        (spec.writable && !g.writable) ||
        (spec.mode === "bind" && !g.bind)
      )
        throw Error("目录或访问方式未授权 · /" + name);
      const v = await get(name, !!spec.writable);
      return { source: g.source, volume: g.definition ? v : undefined };
    };
  }

  private async protect(canonical: string, base: Config) {
    const home = homedir();
    const paths = [
      this.stateRoot,
      join(home, ".dsh"),
      ...(process.env.DSH_HOME ? [process.env.DSH_HOME] : []),
      ...[".best-sandbox", ".ssh", ".gnupg", ".aws", ".codex"].map((p) =>
        join(home, p),
      ),
      ...this.protectedPaths,
      ...deploymentPaths(base),
    ];
    for (const p of paths) {
      const actual = await realpath(p).catch(() => resolve(p));
      if (overlap(canonical, actual))
        throw Error("路径与宿主私有文件或管理员授权范围重叠");
    }
  }

  private async managed(name: string, database: boolean) {
    const root = join(this.directory, database ? "databases" : "volumes");
    await mkdir(root, { recursive: true, mode: 0o700 });
    if (
      (await realpath(root)) !==
      join(await realpath(this.directory), database ? "databases" : "volumes")
    )
      throw Error("数据卷存储目录不能是符号链接");
    const path = join(root, database ? name + ".sqlite" : name);
    if (database) {
      try {
        await writeFile(path, "", { flag: "wx", mode: 0o600 });
      } catch (e) {
        if ((e as NodeJS.ErrnoException).code !== "EEXIST") throw e;
      }
      await identify(path, true, false);
      // Bootstrap the private store even if its first attachment is read-only.
      await new DatabaseVolume(path, name, {
        capabilities: VolumeCapabilities.readWrite(),
      }).listTree("", 1, 1024);
    } else await mkdir(path, { recursive: true, mode: 0o700 });
    if (
      (await realpath(path)) !==
      join(await realpath(root), database ? name + ".sqlite" : name)
    )
      throw Error("数据卷路径与名称不符");
    return path;
  }

  async change(req: Request, base: Config) {
    const { records, revision } = await this.read();
    if (req.revision !== revision) throw Error("数据卷授权已变化，请重新加载");
    const name = req.id;
    if (!name) throw Error("请填写卷名");
    const issue = volumeNameIssue(name);
    if (issue) throw Error(issue);
    const fixed = base.mounts ?? {};
    if (Object.hasOwn(fixed, name)) throw Error("不能修改管理员授权的目录");
    const index = records.findIndex((g) => g.name === name);
    if (req.op === "revoke") {
      if (index < 0) throw Error("未找到数据卷授权");
      const dependent = records.find((g) =>
        dependencies(g.definition).includes(name),
      );
      if (dependent) throw Error("请先撤销引用此卷的 /" + dependent.name);
      records.splice(index, 1);
    } else {
      if (index >= 0) throw Error("卷名已被使用");
      if (records.length >= 128) throw Error("最多授权 128 个数据卷");
      if (Buffer.byteLength(req.text ?? "") > 128 * 1024)
        throw Error("单卷配置不能超过 128 KiB");
      const { writable, bind, ...input } = JSON.parse(req.text ?? "{}");
      if (input.source === "session")
        throw Error("会话私有卷为内置类型，直接在文件挂载中添加即可");
      if (
        !["folder", "volume"].includes(input.source) &&
        !Object.hasOwn(volumeTypes, input.source)
      )
        throw Error("未知的数据卷类型");
      const source: VolumeSource = input.source;
      if (
        typeof writable !== "boolean" ||
        typeof bind !== "boolean" ||
        typeof source !== "string" ||
        (bind && !directorySource(source))
      )
        throw Error("无效的卷授权");
      const definition = directorySource(source)
        ? undefined
        : parseDefinition(input, writable);
      if (
        !definition &&
        (Object.keys(input).some((k) => k !== "source" && k !== "path") ||
          (source === "folder"
            ? typeof input.path !== "string" ||
              !isAbsolute(input.path) ||
              input.path.length > 4096 ||
              /[\x00-\x1f]/.test(input.path)
            : input.path !== undefined))
      )
        throw Error("请选择有效的宿主绝对目录或持久数据卷");
      await mkdir(this.directory, { recursive: true, mode: 0o700 });
      const managed = source === "volume" || source === "database";
      const candidate = managed
        ? await this.managed(name, source === "database")
        : input.path && resolve(input.path);
      const identity = candidate
        ? await identify(candidate, writable, directory(source))
        : "";
      const path = candidate ? await realpath(candidate) : "";
      if (path) {
        if (!managed) await this.protect(path, base);
        if (records.some((g) => g.path && overlap(path, g.path)))
          throw Error("路径已授权或与现有数据卷重叠");
      }
      if (
        definition &&
        dependencies(definition).some((n) => !records.some((g) => g.name === n))
      )
        throw Error("只能引用已授权的数据卷");
      records.push({
        source,
        name,
        path,
        writable,
        bind,
        identity,
        definition,
      });
      if (definition) {
        const { volume } = await this.resolver(records, base)(name, {
          type: source,
          writable,
        });
        if (source === "git" || source === "archive")
          await volume!.iterDir("")[Symbol.asyncIterator]().next();
      }
    }
    const tmp = this.file + "." + randomUUID();
    try {
      await writeFile(tmp, JSON.stringify(records), {
        flag: "wx",
        mode: 0o600,
      });
      await rename(tmp, this.file);
    } finally {
      await rm(tmp, { force: true });
    }
  }
}
