import { createConnection } from "node:net";
import { once } from "node:events";
import {
  SandboxBackend,
  BackendExecution,
  type SessionScope,
} from "./contracts.mjs";

const MAX = 64 << 20,
  BLOCK = 256 << 10;
async function connect(path: string, signal?: AbortSignal) {
  signal?.throwIfAborted();
  const socket = createConnection({ path });
  socket.on("error", () => {});
  try {
    await once(socket, "connect", { signal });
  } catch (e) {
    socket.destroy();
    throw e;
  }
  const stream = socket[Symbol.asyncIterator]();
  let remaining: Buffer = Buffer.alloc(0);
  async function read(n: number) {
    const data = Buffer.allocUnsafe(n);
    let used = 0;
    while (used < n) {
      if (!remaining.length) {
        const part = await stream.next();
        if (part.done) throw Error("Manager disconnected");
        remaining = part.value;
      }
      const len = Math.min(n - used, remaining.length);
      remaining.copy(data, used, 0, len);
      remaining = remaining.subarray(len);
      used += len;
    }
    return data;
  }
  async function receive() {
    const n = (await read(4)).readUInt32BE();
    if (!n || n > MAX) throw Error("Invalid manager frame");
    const msg = JSON.parse((await read(n)).toString());
    if (msg.error) throw Error(msg.error);
    return msg;
  }
  let writing = false;
  async function send(message: object) {
    const body = Buffer.from(JSON.stringify(message));
    if (body.length > MAX || writing || socket.destroyed)
      throw Error("Cannot send manager frame");
    writing = true;
    try {
      const size = Buffer.alloc(4);
      size.writeUInt32BE(body.length);
      socket.write(size);
      for (let i = 0; i < body.length; i += BLOCK) {
        await new Promise<void>((resolve, reject) =>
          socket.write(body.subarray(i, i + BLOCK), (e) =>
            e ? reject(e) : resolve(),
          ),
        );
      }
    } finally {
      writing = false;
    }
  }
  function ping() {
    if (!writing && !socket.destroyed) socket.write(Buffer.alloc(4));
  }
  return { socket, send, receive, ping };
}

/** Use a private Unix socket to obtain one non-replayable lease per session. */
export class ManagedBackend extends SandboxBackend {
  readonly name: string = "managed";
  override readonly supportsCommands = true;
  override readonly supportsIncremental = true;
  constructor(
    private socketPath: string,
    override readonly volumeMode: "sync" | "fuse" | "webdav" = "sync",
  ) {
    super();
    if (!["sync", "fuse", "webdav"].includes(volumeMode))
      throw Error("Invalid volume mode");
  }
  /** Read provider IDs, active lease counts and retirement state without opening a lease. */
  async status(): Promise<
    { instanceId: string | null; leases: number; retired: boolean }[]
  > {
    const { socket, send, receive } = await connect(this.socketPath);
    try {
      await send({ status: true });
      return (await receive()).instances;
    } finally {
      socket.destroy();
    }
  }
  override async open(
    scope: SessionScope,
    signal: AbortSignal,
  ): Promise<BackendExecution> {
    const { socket, send, receive, ping } = await connect(
      this.socketPath,
      signal,
    );
    const abort = () => {
      socket.destroy();
    };
    signal.addEventListener("abort", abort, { once: true });
    try {
      signal.throwIfAborted();
      await send({
        identity: scope.identity.key,
        version: scope.identity.version,
        mode: this.volumeMode,
        sandboxId: scope.sandboxId,
        sessionId: scope.sessionId,
        executionId: scope.executionId,
      });
      const hello = await receive();
      const timer = setInterval(ping, (hello.leaseSeconds * 1000) / 3).unref();
      socket.once("close", () => clearInterval(timer));
      return BackendExecution.create({
        instanceId: hello.instanceId ?? undefined,
        async run(frame, dispatch, signal) {
          if (socket.destroyed && frame.purgeCache)
            return { exitCode: 0, stdout: "", stderr: "" };
          signal.addEventListener("abort", abort, { once: true });
          try {
            signal.throwIfAborted();
            await send({ run: frame });
            while (true) {
              const msg = await receive();
              if (msg.result) return msg.result;
              let answer;
              try {
                answer = { value: (await dispatch(msg.callback)) ?? null };
              } catch {
                answer = { failed: true };
              }
              await send(answer);
            }
          } catch (e) {
            socket.destroy();
            signal.throwIfAborted();
            throw e;
          } finally {
            signal.removeEventListener("abort", abort);
          }
        },
        async close() {
          clearInterval(timer);
          if (socket.destroyed) return;
          try {
            await send({ close: true });
            await receive();
          } finally {
            socket.destroy();
          }
        },
      });
    } catch (e) {
      socket.destroy();
      signal.throwIfAborted();
      throw e;
    } finally {
      signal.removeEventListener("abort", abort);
    }
  }
}
