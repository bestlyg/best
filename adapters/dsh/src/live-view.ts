import type { ClientHttp2Stream } from "node:http2";
import { VirtualFileSystem } from "best-sandbox";
import { Volume, VolumeCapabilities, VolumeFileNotFoundError, VOLUME_MAX_BYTES, type VolumeReadOptions, type VolumeEntry, type VolumeCommitOptions } from "best-vfs";
import type { World } from "./host.js";
import type { ShellExecSpec } from "@deepseek-ai/dsh-shell";

type Request = (
  path: string,
  headers?: Record<string, string>,
) => ClientHttp2Stream;
async function collect(
  stream: ClientHttp2Stream,
  max: number,
  body?: Uint8Array | string,
  signal?: AbortSignal,
) {
  const abort = () => stream.close();
  signal?.addEventListener("abort", abort, { once: true });
  try {
    signal?.throwIfAborted();
    let status = 0;
    stream.on("response", (h) => {
      status = Number(h[":status"]);
    });
    stream.end(body);
    const chunks: Buffer[] = [];
    for await (const chunk of stream) {
      max -= chunk.length;
      if (max < 0) throw Error("来宾响应超过限额");
      chunks.push(chunk);
    }
    signal?.throwIfAborted();
    if (status === 404) throw new VolumeFileNotFoundError("文件不存在");
    if (status !== 200) throw Error("来宾操作失败");
    return Buffer.concat(chunks);
  } finally {
    signal?.removeEventListener("abort", abort);
    stream.close();
  }
}

// Reuse the SDK's permission checks and volume semantics during a retained
// worker's lifetime, before the outer execution has committed its staged files.
class GuestVolume extends Volume {
  constructor(
    private request: Request,
    private mount: string,
    private entries: number,
    capabilities: VolumeCapabilities,
  ) {
    super();
    this.capabilities = capabilities;
  }
  private file(op: string, path: string, args: Record<string, string> = {}) {
    return this.request("/files", {
      op,
      mount: this.mount,
      file: Buffer.from(path).toString("base64url"),
      ...args,
    });
  }
  async listDir(path: string): Promise<VolumeEntry[]> {
    return JSON.parse(
      (
        await collect(
          this.file("list", path, { entries: String(this.entries) }),
          4 << 20,
        )
      ).toString(),
    );
  }
  override async stat(path: string) {
    return JSON.parse((await collect(this.file("stat", path), 512)).toString());
  }
  async read(path: string, { maxBytes }: VolumeReadOptions) {
    const max = Math.min(maxBytes, VOLUME_MAX_BYTES);
    return collect(this.file("read", path, { max: String(max) }), max);
  }
  override readRange(path: string, offset: number, length: number) {
    return collect(
      this.file("range", path, {
        offset: String(offset),
        length: String(length),
      }),
      length,
    );
  }
  override async commit(
    path: string,
    data: Uint8Array,
    { version }: VolumeCommitOptions,
  ) {
    return (
      await collect(
        this.file("commit", path, { version: version ?? "new" }),
        128,
        data,
      )
    ).toString();
  }
  override async unlink(path: string) {
    await collect(this.file("remove", path), 0);
  }
}
export function liveView(w: World, request: Request) {
  const { limits, permissions } = w.session.scope;
  const vfs = new VirtualFileSystem({}, permissions);
  const volume = (mount: string) =>
    new GuestVolume(
      request,
      mount,
      Math.min(limits.volumeEntries ?? 4096, 100000),
      "/" + mount === w.writeMount
        ? w.capabilities
        : VolumeCapabilities.readOnly(),
    );
  const workspace = w.writeMount ? volume(w.writeMount.slice(1)) : undefined;
  const privateVolume = w.privateMount
    ? w.privateMount === w.writeMount && workspace
      ? workspace
      : volume(w.privateMount.slice(1))
    : undefined;
  for (const path of w.stats.mounts) {
    if (path !== "/dsh-runtime")
      vfs.mount(
        path,
        path === w.writeMount && workspace
          ? workspace
          : path === w.privateMount && privateVolume
            ? privateVolume
            : volume(path.slice(1)),
      );
  }
  return {
    vfs,
    workspace,
    privateVolume,
    async bash(spec: ShellExecSpec, cwd: string, signal: AbortSignal) {
      if (Object.keys(spec.env ?? {}).length)
        throw Error("PTC 嵌套 Bash 不接受额外环境变量");
      const max = Math.min(
        spec.stdoutMaxBytes,
        limits.outputBytes ?? 4 << 20,
        limits.stderrBytes ?? 4 << 20,
      );
      const input = JSON.stringify({
        command: spec.command,
        cwd,
        stdin: spec.stdin,
        max,
        timeout: Math.min(spec.timeoutMs, (limits.timeout ?? 3600) * 1000),
      });
      if (Buffer.byteLength(input) > 16 << 20) throw Error("PTC Bash 输入过大");
      return JSON.parse(
        (
          await collect(
            request("/bash"),
            Math.min(max * 12 + 1024, 32 << 20),
            input,
            signal,
          )
        ).toString(),
      );
    },
  };
}
export function files(w: World) {
  return w.guest?.view.vfs ?? w.session.vfs;
}
