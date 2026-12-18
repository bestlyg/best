import { Readable, Writable } from "node:stream";
import type { SandboxResult } from "./contracts.mjs";

/** A binary pipe for one isolated process. End stdin to request graceful shutdown. */
export type SandboxProcess = {
  stdin: Writable;
  stdout: Readable;
  result: Promise<SandboxResult>;
  kill: () => void;
};

// Input is pulled in bounded blocks. Do not block the shared callback channel on
// a slow consumer: it also carries mount and command requests.
export function processPipe(
  run: (
    exchange: (frame: any) => unknown,
    signal: AbortSignal,
  ) => Promise<SandboxResult>,
): SandboxProcess {
  const stop = new AbortController();
  let bytes = Buffer.alloc(0) as Buffer,
    eof = false,
    ack: undefined | ((error?: Error) => void),
    paused = false;
  const stdin = new Writable({
    write(chunk: Buffer, _encoding, done) {
      if (!chunk.length) return done();
      bytes = chunk;
      ack = done;
    },
    final(done) {
      eof = true;
      done();
    },
  });
  const stdout = new Readable({
    read() {
      paused = false;
    },
  });
  stdin.on("error", () => stop.abort());
  stdout.on("error", () => stop.abort());
  let seen = false;
  const result = run((frame) => {
    seen = true;
    if (frame.data) {
      if (
        typeof frame.data !== "string" ||
        frame.data.length > 131072 ||
        paused
      )
        throw Error("Invalid process frame");
      paused = !stdout.push(Buffer.from(frame.data, "base64"));
    }
    const input = bytes.subarray(0, frame.blocked ? 0 : 65536);
    bytes = bytes.subarray(input.length);
    const data = input.toString("base64");
    if (!bytes.length && ack) {
      const done = ack;
      ack = undefined;
      done();
    }
    return { data, eof: eof && !data, paused };
  }, stop.signal)
    .then((r) => {
      if (!seen && !r.exitCode)
        throw Error("Backend did not open a process channel");
      return r;
    })
    .finally(() => {
      stdout.push(null);
      ack?.(Error("Sandbox process closed"));
      stdin.destroy();
    });
  void result.catch(() => {});
  return { stdin, stdout, result, kill: () => stop.abort() };
}
