import { posix } from "node:path";
import {
  createBashToolDefinition,
  createEditToolDefinition,
  createFindToolDefinition,
  createGrepToolDefinition,
  createLsToolDefinition,
  createPowerShellToolDefinition,
  createReadToolDefinition,
  createWriteToolDefinition,
  truncateTail,
  type BashOperations,
  type ExtensionAPI,
  type ExtensionContext,
  type ToolDefinition,
} from "@earendil-works/pi-coding-agent";
import type { TSchema } from "typebox";
import type { SandboxSession } from "best-sandbox";
import { VolumeFileNotFoundError } from "best-vfs";
import { root } from "./workspace.js";

type Run = <T>(
  ctx: ExtensionContext,
  fn: (session: SandboxSession) => Promise<T>,
) => Promise<T>;

function pathOf(input: string) {
  if (
    /[\\\0-\x1f]/.test(input) ||
    /^(~|[A-Za-z]+:)/.test(input) ||
    input.split("/").includes("..")
  )
    throw Error("Only paths within /workspace are allowed");
  const path = posix.resolve(root, input);
  if (path !== root && !path.startsWith(root + "/"))
    throw Error("Only paths within /workspace are allowed");
  return path;
}

function operations({ vfs }: SandboxSession, signal?: AbortSignal) {
  const exists = async (path: string) => {
    try {
      await vfs.stat(pathOf(path));
      return true;
    } catch (err) {
      if (err instanceof VolumeFileNotFoundError) return false;
      throw err;
    }
  };
  return {
    exists,
    async access(path: string) {
      if (!(await exists(path)))
        throw Object.assign(Error("File not found"), { code: "ENOENT" });
    },
    async stat(path: string) {
      const info = await vfs.stat(pathOf(path));
      return { isDirectory: () => !!info.isDir };
    },
    async readdir(path: string) {
      return (await vfs.listDir(pathOf(path))).map((e) => e.name);
    },
    async mkdir(path: string) {
      let dir = root;
      for (const name of pathOf(path)
        .slice(root.length)
        .split("/")
        .filter(Boolean)) {
        dir += "/" + name;
        signal?.throwIfAborted();
        if (!(await exists(dir))) await vfs.mkdir(dir);
      }
    },
    async readFile(path: string) {
      return Buffer.from(await vfs.download(pathOf(path)));
    },
    async writeFile(path: string, content: string) {
      signal?.throwIfAborted();
      await vfs.writeFile(pathOf(path), content);
    },
    async glob(pattern: string, path: string, { limit }: { limit: number }) {
      const files = await vfs.find(
        pathOf(path),
        globPattern(pattern),
        undefined,
        4096,
        signal,
      );
      return files.slice(0, limit);
    },
  };
}

const globPattern = (pattern: string) =>
  pattern.includes("/") ? pattern : "**/" + pattern;

function bash(
  run: Run,
  ctx: ExtensionContext,
  callId?: string,
): BashOperations {
  return {
    exec: (command, _cwd, { onData, signal, timeout }) =>
      run(ctx, async (session) => {
        signal?.throwIfAborted();
        const result = await session.bash(command, {
          cwd: root,
          signal,
          timeout,
          callId,
          maxOutputBytes: 48 * 1024,
        });
        // Bound both lines and bytes before Pi can spill truncated data to a host temp file.
        const output = truncateTail(result.stdout + result.stderr, {
          maxLines: 1900,
          maxBytes: 48 * 1024,
        });
        onData(
          Buffer.from(
            (output.truncated ? "[Earlier output omitted]\n" : "") +
              output.content,
          ),
        );
        if (result.timedOut) throw Error("timeout:" + (timeout ?? 30));
        if (result.outputLimited) throw Error("Sandbox output limit exceeded");
        return { exitCode: result.exitCode };
      }),
  };
}

export function registerTools(pi: ExtensionAPI, run: Run) {
  // Pi resolves against ctx.cwd before calling custom operations. Only pass it
  // canonical virtual paths, and disable previews that consult the host file.
  function file<T extends TSchema, D, S>(
    definition: ToolDefinition<T, D, S>,
    create: (ops: ReturnType<typeof operations>) => ToolDefinition<T, D, S>,
  ) {
    pi.registerTool<T, D, S>({
      ...definition,
      renderCall: undefined,
      renderResult: undefined,
      renderShell: "default",
      executionMode: "sequential",
      defaultActive: false,
      execute(id, params, signal, update, ctx) {
        return run(ctx, async (session) => {
          signal?.throwIfAborted();
          const path = pathOf(params.path ?? ".");
          return create(operations(session, signal)).execute(
            id,
            { ...params, path },
            signal,
            update,
            { ...ctx, cwd: root },
          );
        });
      },
    });
  }
  file(
    {
      ...createReadToolDefinition(root),
      description:
        "Read text in /workspace. Use offset and limit for large files.",
    },
    (operations) => createReadToolDefinition(root, { operations }),
  );
  file(createWriteToolDefinition(root), (operations) =>
    createWriteToolDefinition(root, { operations }),
  );
  file(createEditToolDefinition(root), (operations) =>
    createEditToolDefinition(root, { operations }),
  );
  file(createLsToolDefinition(root), (operations) =>
    createLsToolDefinition(root, { operations }),
  );
  file(
    {
      ...createFindToolDefinition(root),
      description: "Find workspace files by glob (*, ?, **).",
      promptSnippet: "Find workspace files by glob",
    },
    (operations) => createFindToolDefinition(root, { operations }),
  );

  // Pi's grep operations would still spawn a host ripgrep. Pass patterns via
  // argv and VFS-selected names via stdin. Store paths cannot contain newlines.
  pi.registerTool({
    ...createGrepToolDefinition(root),
    description:
      "Search workspace text with grep (extended regex or literal), optionally filtered by a VFS glob.",
    promptSnippet: "Search workspace text",
    defaultActive: false,
    execute(callId, input, signal, _update, ctx) {
      return run(ctx, async (session) => {
        signal?.throwIfAborted();
        const path = pathOf(input.path ?? ".");
        const files = (await session.vfs.stat(path)).isDir
          ? await session.vfs.find(
              path,
              globPattern(input.glob ?? "*"),
              undefined,
              4096,
              signal,
            )
          : [path];
        const limit = Math.min(
          1000,
          Math.max(1, Math.floor(input.limit ?? 100)),
        );
        const context = Math.min(
          100,
          Math.max(0, Math.floor(input.context ?? 0)),
        );
        let text = "No matches found";
        if (files.length) {
          const result = await session.bash(
            'while IFS= read -r f; do set -- "$@" "$f"; done\ngrep "$@"',
            {
              cwd: root,
              signal,
              callId,
              timeout: 10,
              maxOutputBytes: 48 * 1024,
              argv: [
                "-nHI",
                input.literal ? "-F" : "-E",
                ...(input.ignoreCase ? ["-i"] : []),
                "-C",
                String(context),
                "-e",
                input.pattern,
                "--",
              ],
              stdin: files
                .map((f) => "." + f.slice(root.length) + "\n")
                .join(""),
            },
          );
          if (
            result.timedOut ||
            result.outputLimited ||
            ![0, 1].includes(result.exitCode)
          )
            throw Error(
              result.stderr || "Sandbox search failed or exceeded its limit",
            );
          if (result.exitCode === 0) {
            const lines = result.stdout.trimEnd().split("\n");
            text =
              lines.slice(0, limit).join("\n") +
              (lines.length > limit ? "\n[Line limit reached]" : "");
          }
        }
        return {
          content: [{ type: "text" as const, text }],
          details: undefined,
        };
      });
    },
  });
  pi.registerTool({
    ...createBashToolDefinition(root),
    defaultActive: false,
    description: "Run Bash in the isolated /workspace (48 KiB output limit).",
    execute(id, args, signal, update, ctx) {
      return createBashToolDefinition(root, {
        operations: bash(run, ctx, id),
        exposeSessionEnvironment: false,
      }).execute(id, args, signal, update, { ...ctx, cwd: root });
    },
  });
  pi.registerTool({
    ...createPowerShellToolDefinition(root),
    defaultActive: false,
    async execute() {
      throw Error("PowerShell is unavailable in BestSandbox");
    },
  });
  pi.on("user_bash", (_event, ctx) => ({ operations: bash(run, ctx) }));
}
