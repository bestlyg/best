import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import type { CloudVM } from "./backends.mjs";

/** Run a trusted setup command in the guest, writing payload to stdin. */
export type GuestExchange = (
  command: string,
  payload: string,
  signal: AbortSignal,
) => Promise<string>;
/** Provision this SDK’s Node module. Only trusted local inputs determine the returned command. */
export async function prepareGuest(
  exchange: GuestExchange,
  signal: AbortSignal,
) {
  const deadline = AbortSignal.any([signal, AbortSignal.timeout(120000)]);
  deadline.throwIfAborted();
  const [source, data] = await Promise.all([
    readFile(new URL("./_guest.txt", import.meta.url), "utf8"),
    readFile(new URL("./execution.mjs", import.meta.url)),
  ]);
  const digest = createHash("sha256").update(data).digest("hex");
  const script = source.replaceAll("\r\n", "\n").replaceAll("'", "'\"'\"'");
  async function request(action: string, args: string[] = [], payload = "") {
    deadline.throwIfAborted();
    const command = [
      `/bin/sh -c '${script}' best-sandbox-prepare`,
      action,
      "mjs",
      digest,
      ...args,
    ].join(" ");
    const reply = (await exchange(command, payload, deadline)).trim();
    deadline.throwIfAborted();
    if (/^error:[a-z0-9]{1,25}$/.test(reply))
      throw Error("Guest Node module preparation failed: " + reply.slice(6));
    return reply;
  }
  const status = await request("probe");
  if (status === "upload") {
    const payload = data.toString("base64");
    if (
      (await request("install", [String(payload.length)], payload)) !==
      "installed"
    )
      throw Error("Guest Node module installation failed");
  } else if (status !== "cached")
    throw Error("Invalid guest Node module cache response");
  return `node "$HOME/.best-sandbox-exec/${digest}.mjs"`;
}

export function prepareCloud(vm: CloudVM, signal: AbortSignal) {
  return prepareGuest(async (command, payload, deadline) => {
    let output = "";
    const process = await vm.commands.run(command, {
      background: true,
      stdin: true,
      user: "root",
      retainOutput: false,
      timeoutMs: 120000,
      onStdout: async (chunk) => {
        if (output.length + chunk.length > 1024)
          throw Error("Invalid guest Node module preparation response");
        output += chunk;
      },
    });
    let stopped: Promise<unknown> | undefined;
    const abort = () => {
      stopped ??= process.kill().catch(() => {});
    };
    deadline.addEventListener("abort", abort, { once: true });
    try {
      deadline.throwIfAborted();
      for (let i = 0; i < payload.length; i += 32768) {
        deadline.throwIfAborted();
        await process.sendStdin(payload.slice(i, i + 32768));
      }
      await process.wait();
      return output;
    } catch (error) {
      abort();
      deadline.throwIfAborted();
      throw error;
    } finally {
      deadline.removeEventListener("abort", abort);
    }
  }, signal);
}
