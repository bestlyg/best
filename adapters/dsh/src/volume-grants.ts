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
  volumeNameIssue,
  type Config,
  type MountGrant,
  type Request,
} from "@best-sandbox/ui/model";

type Stored = MountGrant & { source: "folder" | "volume"; identity: string };

// Owner grants live outside every scope's TOML. Importing a draft cannot grant
// access, and removing an attachment never deletes a directory or a grant.
function overlap(a: string, b: string) {
  const contains = (root: string, path: string) => {
    const rel = relative(root, path);
    return rel !== ".." && !rel.startsWith(".." + sep) && !isAbsolute(rel);
  };
  return contains(a, b) || contains(b, a);
}
async function identify(path: string, writable: boolean) {
  const info = await lstat(path, { bigint: true }).catch(() => {
    throw Error("找不到目录或无法访问，请检查宿主路径和权限");
  });
  if (!info.isDirectory() || dirname(path) === path)
    throw Error("请选择非根目录，不能使用文件或符号链接");
  await access(
    path,
    constants.R_OK | constants.X_OK | (writable ? constants.W_OK : 0),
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
      grants: records.map(({ identity, ...grant }) => grant),
    };
  }

  async authorize(name: string, spec: Config, records: Stored[]) {
    const grant = records.find((g) => g.name === name);
    if (
      !grant ||
      spec.path !== grant.path ||
      (spec.writable && !grant.writable) ||
      (spec.mode === "bind" && !grant.bind)
    )
      throw Error("目录或访问方式未授权 · /" + name);
    if (
      (await realpath(grant.path).catch(() => undefined)) !== grant.path ||
      (await identify(grant.path, !!spec.writable)) !== grant.identity
    )
      throw Error("授权目录已变化，请重新授权 · /" + name);
    return grant.source;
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
      records.splice(index, 1);
    } else {
      if (index >= 0) throw Error("卷名已被使用");
      if (records.length >= 128) throw Error("最多授权 128 个数据卷");
      const { source, path, writable, bind } = JSON.parse(req.text ?? "{}");
      if (
        (source !== "folder" && source !== "volume") ||
        typeof writable !== "boolean" ||
        typeof bind !== "boolean" ||
        (source === "folder"
          ? typeof path !== "string" ||
            !isAbsolute(path) ||
            path.length > 4096 ||
            /[\x00-\x1f]/.test(path)
          : path !== undefined)
      )
        throw Error("请选择有效的宿主绝对目录或持久数据卷");
      const root = join(this.directory, "volumes");
      const candidate = source === "folder" ? resolve(path) : join(root, name);
      await mkdir(this.directory, { recursive: true, mode: 0o700 });
      if (source === "volume") {
        await mkdir(root, { recursive: true, mode: 0o700 });
        if (
          (await realpath(root)) !==
          join(await realpath(this.directory), "volumes")
        )
          throw Error("数据卷存储目录不能是符号链接");
        await mkdir(candidate, { recursive: true, mode: 0o700 });
      }
      const identity = await identify(candidate, writable);
      const canonical = await realpath(candidate);
      if (source === "volume" && canonical !== join(await realpath(root), name))
        throw Error("数据卷路径与名称不符");
      if (source === "folder") {
        const home = homedir();
        const protectedPaths = [
          this.stateRoot,
          join(home, ".dsh"),
          ...(process.env.DSH_HOME ? [process.env.DSH_HOME] : []),
          join(home, ".best-sandbox"),
          join(home, ".ssh"),
          join(home, ".gnupg"),
          join(home, ".aws"),
          join(home, ".codex"),
          ...this.protectedPaths,
          ...deploymentPaths(base),
        ];
        for (const p of protectedPaths) {
          const actual = await realpath(p).catch(() => resolve(p));
          if (overlap(canonical, actual))
            throw Error("目录与宿主私有文件或管理员授权范围重叠");
        }
      }
      if (records.some((g) => overlap(canonical, g.path)))
        throw Error("目录已授权或与现有数据卷重叠");
      records.push({ source, name, path: canonical, writable, bind, identity });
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
