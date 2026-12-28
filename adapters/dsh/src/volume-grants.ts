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
  type GrantDetail,
  type MountGrant,
  type Request,
} from "@best-sandbox/ui/model";

import { DirectoryVolume } from "best-sandbox";
import { DatabaseVolume, VolumeCapabilities, type Volume } from "best-vfs";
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

function hasCycle(records: Stored[]) {
  const byName = new Map(records.map((r) => [r.name, r]));
  const state = new Map<string, number>();
  const visit = (name: string): boolean => {
    const s = state.get(name);
    if (s === 1) return true;
    if (s === 2) return false;
    state.set(name, 1);
    const record = byName.get(name);
    for (const dep of dependencies(record?.definition)) {
      if (visit(dep)) return true;
    }
    state.set(name, 2);
    return false;
  };
  for (const r of records) {
    if (visit(r.name)) return true;
  }
  return false;
}

function httpOrigin(files: unknown): string | undefined {
  if (!Array.isArray(files) || !files.length) return undefined;
  const origins = new Set<string>();
  for (const item of files) {
    if (!item || typeof item !== "object" || typeof (item as Config).value !== "string")
      return undefined;
    try {
      const u = new URL((item as Config).value);
      if (u.protocol !== "https:") return undefined;
      origins.add(u.origin);
    } catch {
      return undefined;
    }
  }
  return origins.size === 1 ? [...origins][0] : undefined;
}

function rewriteDependency(d: Definition | undefined, from: string, to: string) {
  if (!d) return d;
  if (d.source === "sub" || d.source === "overlay")
    return d.parent === from ? { ...d, parent: to } : d;
  if (d.source === "composite")
    return {
      ...d,
      files: d.files.map((f) => (f.value === from ? { ...f, value: to } : f)),
    };
  if (d.source === "manifest")
    return {
      ...d,
      files: d.files.map((f) =>
        f.value.parent === from
          ? { ...f, value: { ...f.value, parent: to } }
          : f,
      ),
    };
  return d;
}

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

  async inspect(name: string, base: Config): Promise<GrantDetail> {
    if (!name) throw Error("请填写卷名");
    const issue = volumeNameIssue(name);
    if (issue) throw Error(issue);
    const fixed = base.mounts ?? {};
    if (Object.hasOwn(fixed, name)) throw Error("不能修改管理员授权的目录");
    const { records, revision } = await this.read();
    const g = records.find((r) => r.name === name);
    if (!g) throw Error("未找到数据卷授权");
    const d = g.definition;
    let options: Config = {};
    let hasToken: boolean | undefined;
    let hasSecret: boolean | undefined;
    if (d) {
      switch (d.source) {
        case "file":
        case "archive":
          options = { path: g.path };
          break;
        case "git":
          options = { path: g.path, commit: d.commit };
          break;
        case "database":
          options = {};
          break;
        case "memory":
        case "generated":
        case "manifest":
        case "composite":
          options = { files: structuredClone(d.files) };
          break;
        case "http":
          options = { files: structuredClone(d.files) };
          hasToken = Boolean(d.token);
          break;
        case "s3":
          options = {
            bucket: d.bucket,
            region: d.region,
            endpoint: d.endpoint,
            prefix: d.prefix,
            user: d.user,
          };
          hasSecret = Boolean(d.secret);
          break;
        case "webdav":
          options = { endpoint: d.endpoint, user: d.user };
          hasSecret = Boolean(d.secret);
          break;
        case "sub":
          options = { parent: d.parent, prefix: d.prefix };
          break;
        case "overlay":
          options = { parent: d.parent };
          break;
      }
    }
    return {
      name: g.name,
      source: g.source,
      path: g.source === "database" ? "" : g.path,
      writable: g.writable,
      bind: g.bind,
      dependsOn: dependencies(g.definition),
      options,
      ...(hasToken ? { hasToken } : {}),
      ...(hasSecret ? { hasSecret } : {}),
      revision,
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
      const updating = req.op === "update-grant";
      let targetName = name;
      if (updating) {
        if (index < 0) throw Error("未找到数据卷授权");
      } else {
        if (index >= 0) throw Error("卷名已被使用");
        if (records.length >= 128) throw Error("最多授权 128 个数据卷");
      }
      if (Buffer.byteLength(req.text ?? "") > 128 * 1024)
        throw Error("单卷配置不能超过 128 KiB");
      const parsed = JSON.parse(req.text ?? "{}");
      const { writable, bind } = parsed;
      const input: Config = { ...parsed };
      delete input.writable;
      delete input.bind;
      let keepSecret = false;
      let keepToken = false;
      if (updating) {
        if (input.nextName !== undefined) {
          if (typeof input.nextName !== "string" || !input.nextName)
            throw Error("请填写有效的卷名");
          const nextIssue = volumeNameIssue(input.nextName);
          if (nextIssue) throw Error(nextIssue);
          targetName = input.nextName;
          delete input.nextName;
          if (targetName !== name) {
            if (
              Object.hasOwn(fixed, targetName) ||
              records.some((g) => g.name === targetName)
            )
              throw Error("卷名已被使用");
          }
        }
        if (input.keepSecret !== undefined) {
          if (typeof input.keepSecret !== "boolean")
            throw Error("无效的卷授权");
          keepSecret = input.keepSecret;
          delete input.keepSecret;
        }
        if (input.keepToken !== undefined) {
          if (typeof input.keepToken !== "boolean") throw Error("无效的卷授权");
          keepToken = input.keepToken;
          delete input.keepToken;
        }
      }
      if (input.source === "session")
        throw Error("会话私有卷为内置类型，直接在文件挂载中添加即可");
      if (
        !["folder", "volume"].includes(input.source) &&
        !Object.hasOwn(volumeTypes, input.source)
      )
        throw Error("未知的数据卷类型");
      const source: VolumeSource = input.source;
      if (
        updating &&
        targetName !== name &&
        (source === "database" || records[index].source === "database")
      )
        throw Error("SQLite 数据库卷按卷名保存数据命名空间，暂不支持改名");
      if (updating) {
        const existing = records[index];
        const oldDef = existing.definition;
        if (
          source === "http" &&
          keepToken &&
          (!input.token || input.token === "")
        ) {
          if (oldDef?.source !== "http" || !oldDef.token)
            throw Error("未保存过 Bearer 令牌，请重新填写");
          const oldOrigin = httpOrigin(oldDef.files);
          const nextOrigin = httpOrigin(input.files);
          if (!oldOrigin || !nextOrigin || oldOrigin !== nextOrigin)
            throw Error("站点地址已变化，请重新填写 Bearer 令牌");
          input.token = oldDef.token;
        }
        if (
          (source === "s3" || source === "webdav") &&
          keepSecret &&
          (!input.secret || input.secret === "") &&
          input.user
        ) {
          if (
            oldDef?.source !== source ||
            !oldDef.secret ||
            oldDef.endpoint !== (input.endpoint ?? "") ||
            oldDef.user !== input.user
          )
            throw Error("服务地址或账号已变化，请重新填写密钥");
          input.secret = oldDef.secret;
        }
      }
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
      if (
        updating &&
        targetName !== name &&
        source === "volume" &&
        records[index].source === "volume"
      ) {
        const root = join(this.directory, "volumes");
        await mkdir(root, { recursive: true, mode: 0o700 });
        const fromPath = join(root, name);
        const toPath = join(root, targetName);
        const existsTarget = await lstat(toPath).then(
          () => true,
          () => false,
        );
        if (existsTarget) throw Error("目标持久数据卷目录已存在");
        const existsSource = await lstat(fromPath).then(
          () => true,
          () => false,
        );
        if (existsSource) await rename(fromPath, toPath);
      }
      const candidate = managed
        ? await this.managed(targetName, source === "database")
        : input.path && resolve(input.path);
      const identity = candidate
        ? await identify(candidate, writable, directory(source))
        : "";
      const path = candidate ? await realpath(candidate) : "";
      if (path) {
        if (!managed) await this.protect(path, base);
        if (
          records.some(
            (g, i) => (!updating || i !== index) && g.path && overlap(path, g.path),
          )
        )
          throw Error("路径已授权或与现有数据卷重叠");
      }
      if (
        definition &&
        dependencies(definition).some(
          (n) =>
            n === name ||
            n === targetName ||
            !records.some((g) => g.name === n),
        )
      )
        throw Error("只能引用已授权的数据卷");
      const entry: Stored = {
        source,
        name: targetName,
        path,
        writable,
        bind,
        identity,
        definition,
      };
      if (updating) {
        records[index] = entry;
        if (targetName !== name) {
          for (let i = 0; i < records.length; i++) {
            if (i === index) continue;
            const rewritten = rewriteDependency(
              records[i].definition,
              name,
              targetName,
            );
            if (rewritten !== records[i].definition) {
              records[i] = { ...records[i], definition: rewritten };
            }
          }
        }
      } else records.push(entry);
      if (updating && hasCycle(records))
        throw Error("数据卷存在循环依赖");
      if (definition) {
        const { volume } = await this.resolver(records, base)(targetName, {
          type: source,
          writable,
        });
        if (source === "git" || source === "archive")
          await volume!.iterDir("")[Symbol.asyncIterator]().next();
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
      return targetName;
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
    return name;
  }
}
