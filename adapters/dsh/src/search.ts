import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, posix } from "node:path";
import { resolveRgPath } from "@deepseek-ai/dsh-util-ripgrep";
import {
  buildGrepCommand,
  parseGrepArgs,
  parseGrepMatches,
} from "@deepseek-ai/dsh-tool-fs-search";
import { serial, type World } from "./host.js";

const BS = String.fromCharCode(92);
const INVALID_NAME_CHARS = new RegExp(
  "[" + BS + BS + String.fromCharCode(13) + String.fromCharCode(10) + "]",
);

// Grep one verified in-memory spill buffer inside an isolated temp directory.
export function grepSpill(
  w: World,
  input: unknown,
  spill: { path: string; data: Buffer },
  signal?: AbortSignal,
) {
  return serial(w, async () => {
    const args = parseGrepArgs(input as never);
    const root = spill.path;
    const limits = w.session.scope.limits;
    const prefix = posix.dirname(root);
    const tmp = await mkdtemp(join(tmpdir(), "best-search-"));
    try {
      const left = Math.min(16 << 20, limits.syncInputBytes ?? Infinity);
      signal?.throwIfAborted();
      const relative = posix.relative(prefix, root);
      if (
        !relative ||
        relative.split("/").some((x) => !x || x === "." || x === "..") ||
        INVALID_NAME_CHARS.test(relative)
      )
        throw Error("Invalid filename");
      if (spill.data.length > left) throw Error("搜索文件超出输入预算");
      const dest = join(tmp, relative);
      await mkdir(dirname(dest), { recursive: true, mode: 0o700 });
      await writeFile(dest, spill.data, { flag: "wx", mode: 0o600 });
      const argv = buildGrepCommand({ ...args, path: undefined });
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
        const path = posix.join(prefix, s.replaceAll(BS, "/"));
        return w.cwd === "/" || path.startsWith(w.cwd + "/")
          ? posix.relative(w.cwd, path)
          : path;
      };
      return {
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
