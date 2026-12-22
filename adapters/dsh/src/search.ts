import { files as liveFiles } from "./live-view.js";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, posix } from "node:path";
import { resolveRgPath } from "@deepseek-ai/dsh-util-ripgrep";
import {
  buildGlobCommand,
  buildGrepCommand,
  parseGlobArgs,
  parseGrepArgs,
  parseGrepMatches,
} from "@deepseek-ai/dsh-tool-fs-search";
import { logical, serial, type World } from "./host.js";

// No user path goes into rg's argv. The private directory contains only authorized
// candidates. Glob needs names only. Grep needs file content but never a host checkout.
export function search(
  w: World,
  tool: string,
  input: unknown,
  signal?: AbortSignal,
  spill?: { path: string; data: Buffer },
) {
  return serial(w, async () => {
    const glob = tool === "glob";
    const args = glob
      ? parseGlobArgs(input as never)
      : parseGrepArgs(input as never);
    const pattern = glob
      ? args.pattern
      : (("include" in args ? (args.include as string) : undefined) ?? "**/*");
    const root = spill?.path ?? logical(w, args.path ?? ".");
    if (!spill && (root === "/dsh-runtime" || root.startsWith("/dsh-runtime/")))
      throw Error("内部挂载");
    const vfs = liveFiles(w);
    const limits = w.session.scope.limits;
    const single = !!spill || !(await vfs.stat(root)).isDir;
    if (single && glob) throw Error("Glob requires a directory");
    const prefix = single ? posix.dirname(root) : root;
    const paths = single ? [root] : [];
    if (!single) {
      const limit = Math.min(4096, limits.volumeEntries ?? 4096);
      const roots =
        root === "/"
          ? (await vfs.listDir("/", limit))
              .filter((e) => e.name !== "dsh-runtime")
              .map((e) => "/" + e.name)
          : [root];
      for (const dir of roots) {
        if (paths.length >= limit) throw Error("搜索文件超出上限");
        paths.push(
          ...(await vfs.find(
            dir,
            root === "/" ? "**/*" : pattern,
            glob ? undefined : args.pattern,
            limit - paths.length,
            signal,
          )),
        );
      }
    }
    const tmp = await mkdtemp(join(tmpdir(), "best-search-"));
    try {
      let left = Math.min(16 << 20, limits.syncInputBytes ?? Infinity);
      for (const path of paths) {
        signal?.throwIfAborted();
        const relative = posix.relative(prefix, path);
        if (
          !relative ||
          relative.split("/").some((x) => !x || x === "." || x === "..") ||
          /[\\\r\n]/.test(relative)
        )
          throw Error("Invalid filename");
        if (
          process.platform === "win32" &&
          relative
            .split("/")
            .some(
              (x) =>
                /[<>:"|?*]|[. ]$/.test(x) ||
                /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)/i.test(x),
            )
        )
          throw Error("Invalid filename");
        const dest = join(tmp, relative);
        const data = glob
          ? new Uint8Array()
          : (spill?.data ?? (await vfs.download(path, left)));
        if (data.length > left) throw Error("搜索文件超出输入预算");
        left -= data.length;
        await mkdir(dirname(dest), { recursive: true, mode: 0o700 });
        await writeFile(dest, data, { flag: "wx", mode: 0o600 });
      }
      const argv = glob
        ? buildGlobCommand({ pattern: args.pattern })
        : buildGrepCommand({ ...args, path: undefined });
      const result = await promisify(execFile)(
        await resolveRgPath(),
        ["--no-config", "--no-ignore", "--hidden", ...argv, "--", "."],
        {
          cwd: tmp,
          env: {},
          signal,
          timeout: Math.min(30000, (limits.timeout ?? 30) * 1000),
          maxBuffer: Math.min(4 << 20, limits.outputBytes ?? Infinity),
          encoding: "utf8",
        },
      ).catch((e) => {
        if (e.code === 1) return { stdout: "" };
        throw Error("沙盒搜索失败或超出预算");
      });
      const display = (s: string) => {
        const path = posix.join(prefix, s.replaceAll("\\", "/"));
        return w.cwd === "/" || path.startsWith(w.cwd + "/")
          ? posix.relative(w.cwd, path)
          : path;
      };
      return glob
        ? {
            root: args.path ?? ".",
            paths: result.stdout.split(/\r?\n/).filter(Boolean).map(display),
          }
        : {
            matches: Array.from(parseGrepMatches(result.stdout), (m) => ({
              ...m,
              path: display(m.path),
            })),
          };
    } finally {
      await rm(tmp, { recursive: true, force: true });
    }
  });
}
