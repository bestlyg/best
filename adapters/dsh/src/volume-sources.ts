import { basename, dirname, isAbsolute } from "node:path";
import { constants, open } from "node:fs/promises";
import { z } from "zod";
import {
  ArchiveVolume,
  CompositeVolume,
  DatabaseVolume,
  DirectoryVolume,
  GeneratedVolume,
  GitVolume,
  HttpVolume,
  ManifestVolume,
  MemoryVolume,
  OpenDALVolume,
  OverlayVolume,
  SubVolume,
  VolumeCapabilities,
  validateVolumePath,
  type Volume,
} from "best-sandbox";
import { volumeNameIssue, volumeTypes } from "@best-sandbox/ui/model";

const text = z.string().min(1);
const local = text
  .max(4096)
  .refine((p) => isAbsolute(p) && !/[\x00-\x1f]/.test(p));
const relative = text.max(4096).refine((p) => {
  try {
    validateVolumePath(p);
    return true;
  } catch {
    return false;
  }
});
const url = text.max(8192).refine((value) => {
  try {
    const u = new URL(value);
    return (
      ["http:", "https:"].includes(u.protocol) &&
      !u.username &&
      !u.password &&
      !u.hash
    );
  } catch {
    return false;
  }
});
const endpoint = url.pipe(z.string().refine((s) => !new URL(s).search));
const credentials = { user: z.string(), secret: z.string() };
const ref = text.refine((n) => !volumeNameIssue(n));
const files = <T extends z.ZodType>(value: T) =>
  z.array(z.strictObject({ path: relative, value })).max(128);
const def = z.discriminatedUnion("source", [
  z.strictObject({ source: z.literal("file"), path: local }),
  z.strictObject({
    source: z.literal("git"),
    path: local,
    commit: text.regex(/^[a-f0-9]{40}(?:[a-f0-9]{24})?$/),
  }),
  z.strictObject({ source: z.literal("archive"), path: local }),
  z.strictObject({ source: z.literal("database") }),
  z.strictObject({ source: z.literal("memory"), files: files(z.string()) }),
  z.strictObject({
    source: z.literal("generated"),
    files: files(z.string()).min(1),
  }),
  z.strictObject({
    source: z.literal("http"),
    files: files(url).min(1),
    token: z.string().regex(/^[\x21-\x7e]*$/),
  }),
  z.strictObject({
    source: z.literal("s3"),
    bucket: text.regex(/^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$/),
    region: text.regex(/^[a-zA-Z0-9-]+$/),
    endpoint: z.union([z.literal(""), endpoint]),
    prefix: z.union([z.literal(""), relative]),
    ...credentials,
  }),
  z.strictObject({ source: z.literal("webdav"), endpoint, ...credentials }),
  z.strictObject({ source: z.literal("sub"), parent: ref, prefix: relative }),
  z.strictObject({ source: z.literal("overlay"), parent: ref }),
  z.strictObject({
    source: z.literal("manifest"),
    files: files(z.strictObject({ parent: ref, key: relative })).min(1),
  }),
  z.strictObject({ source: z.literal("composite"), files: files(ref).min(1) }),
]);
export type Definition = z.infer<typeof def>;
export function parseDefinition(input: unknown, writable: boolean) {
  const result = def.safeParse(input);
  // Never forward a validator's input (URLs, tokens, initial content) to clients.
  if (!result.success)
    throw Error(
      "请核对卷类型、路径和必填参数 · " + result.error.issues[0].path.join("."),
    );
  const d = result.data;
  if (writable && !volumeTypes[d.source][2]) throw Error("此类型只支持读取");
  if (
    "files" in d &&
    new Set(d.files.map((f) => f.path)).size !== d.files.length
  )
    throw Error("卷内文件或目录重名");
  if (d.source === "http" && d.token) {
    const origins = new Set(d.files.map((f) => new URL(f.value).origin));
    if (origins.size !== 1 || ![...origins][0].startsWith("https://"))
      throw Error("使用令牌时所有文件必须来自同一 HTTPS 站点");
  }
  if ("user" in d) {
    if (!!d.user !== !!d.secret) throw Error("账号和密钥须成对提供");
    if (d.user && d.endpoint) {
      const u = new URL(d.endpoint);
      if (
        u.protocol !== "https:" &&
        !["127.0.0.1", "[::1]", "localhost"].includes(u.hostname)
      )
        throw Error("传递凭据需要 HTTPS 或宿主回环地址");
    }
    if (!d.user && writable) throw Error("匿名连接只允许读取");
  }
  return d;
}
export function dependencies(d?: Definition) {
  if (!d) return [];
  if ("parent" in d) return [d.parent];
  if (d.source === "composite")
    return [...new Set(d.files.map((f) => f.value))];
  if (d.source === "manifest")
    return [...new Set(d.files.map((f) => f.value.parent))];
  return [];
}

export async function instantiate(
  name: string,
  path: string,
  d: Definition,
  writable: boolean,
  sources: Map<string, Volume>,
): Promise<Volume> {
  const capabilities = writable
    ? VolumeCapabilities.readWrite()
    : VolumeCapabilities.readOnly();
  const remote = {
    capabilities: new VolumeCapabilities({ write: writable, create: writable }),
  };
  switch (d.source) {
    case "file":
      return new ManifestVolume({
        [basename(path)]: [new DirectoryVolume(dirname(path)), basename(path)],
      });
    case "git":
      return new GitVolume(path, d.commit);
    case "archive": {
      const fd = await open(
        path,
        constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0),
      );
      try {
        const stat = await fd.stat();
        if (!stat.isFile() || stat.size > 64 << 20)
          throw Error("ZIP 文件不能超过 64 MiB");
        const buf = Buffer.alloc(stat.size);
        let pos = 0;
        while (pos < buf.length) {
          const { bytesRead } = await fd.read(buf, pos, buf.length - pos, pos);
          if (!bytesRead) throw Error("ZIP 文件读取不完整");
          pos += bytesRead;
        }
        return new ArchiveVolume(buf);
      } finally {
        await fd.close();
      }
    }
    case "memory":
      return new MemoryVolume(
        Object.fromEntries(d.files.map((f) => [f.path, f.value])),
        { capabilities },
      );
    case "database":
      return new DatabaseVolume(path, name, { capabilities });
    case "generated":
      return new GeneratedVolume(
        Object.fromEntries(
          d.files.map((f) => [
            f.path,
            () =>
              f.value.replace(/\{\{(name|path|now)\}\}/g, (_, k) =>
                k === "name"
                  ? name
                  : k === "path"
                    ? f.path
                    : new Date().toISOString(),
              ),
          ]),
        ),
      );
    case "http":
      return new HttpVolume(
        Object.fromEntries(d.files.map((f) => [f.path, f.value])),
        { headers: d.token ? { Authorization: "Bearer " + d.token } : {} },
      );
    case "s3":
      return new OpenDALVolume(
        "s3",
        {
          region: d.region,
          bucket: d.bucket,
          root: d.prefix ? "/" + d.prefix + "/" : "/",
          disable_config_load: "true",
          disable_ec2_metadata: "true",
          ...(d.endpoint ? { endpoint: d.endpoint } : {}),
          ...(d.user
            ? { access_key_id: d.user, secret_access_key: d.secret }
            : { allow_anonymous: "true" }),
        },
        remote,
      );
    case "webdav":
      return new OpenDALVolume(
        "webdav",
        {
          endpoint: d.endpoint,
          ...(d.user ? { username: d.user, password: d.secret } : {}),
        },
        remote,
      );
    case "sub":
      return new SubVolume(sources.get(d.parent)!, d.prefix);
    case "manifest":
      return new ManifestVolume(
        Object.fromEntries(
          d.files.map((f) => [
            f.path,
            [sources.get(f.value.parent)!, f.value.key] as const,
          ]),
        ),
      );
    case "composite":
      return new CompositeVolume(
        Object.fromEntries(d.files.map((f) => [f.path, sources.get(f.value)!])),
      );
    case "overlay": {
      const view = new OverlayVolume(sources.get(d.parent)!);
      if (!writable) view.capabilities = VolumeCapabilities.readOnly();
      return view;
    }
  }
}
