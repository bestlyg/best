import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import type { CloudVM } from "./backends.mjs";

type Exchange = (
  command: string,
  payload: string,
  signal: AbortSignal,
) => Promise<string>;
const guest = "best-sandbox-runner";

async function binary(target: "linux-x64" | "linux-arm64") {
  const url = new URL(`../runtime/${target}/${guest}`, import.meta.url);
  const data = await readFile(url).catch(() => {
    throw Error(
      `Missing ${target} Runner. Stage the guest binaries or preinstall ${guest} on the guest`,
    );
  });
  if (
    data.subarray(0, 6).toString("hex") !== "7f454c460201" ||
    data.length < 20 ||
    data.readUInt16LE(18) !== (target === "linux-x64" ? 62 : 183)
  )
    throw Error(`Invalid ${target} Runner`);
  return data;
}

// Arguments are generated locally. Never turn guest output into a command or path.
export async function prepareGuest(exchange: Exchange, signal: AbortSignal) {
  const deadline = AbortSignal.any([signal, AbortSignal.timeout(120000)]);
  deadline.throwIfAborted();
  const [source, manifest] = await Promise.all([
    readFile(new URL("./_guest.txt", import.meta.url), "utf8"),
    readFile(new URL("../package.json", import.meta.url), "utf8"),
  ]);
  const version = JSON.parse(manifest).version;
  if (!/^[0-9][a-zA-Z0-9.+-]*$/.test(version))
    throw Error("Invalid Runner version");
  const script = source.replaceAll("\r\n", "\n").replaceAll("'", "'\"'\"'");
  async function request(action: string, args: string[] = [], payload = "") {
    deadline.throwIfAborted();
    const command = [
      `/bin/sh -c '${script}' best-sandbox-prepare`,
      action,
      version,
      ...args,
    ].join(" ");
    const reply = (await exchange(command, payload, deadline)).trim();
    deadline.throwIfAborted();
    if (/^error:[a-z0-9]{1,25}$/.test(reply))
      throw Error("Guest Runner preparation failed: " + reply.slice(6));
    return reply;
  }
  const target = await request("probe");
  if (target === "preinstalled") return guest;
  if (target !== "linux-x64" && target !== "linux-arm64")
    throw Error("Invalid guest Runner probe");
  const data = await binary(target);
  const digest = createHash("sha256").update(data).digest("hex");
  const status = await request("check", [digest]);
  if (status === "upload") {
    const payload = data.toString("base64");
    if (
      (await request("install", [digest, String(payload.length)], payload)) !==
      "installed"
    )
      throw Error("Guest Runner installation failed");
  } else if (status !== "cached")
    throw Error("Invalid guest Runner cache response");
  return `"$HOME/.best-sandbox-runners/${digest}"`;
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
          throw Error("Invalid guest Runner preparation response");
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
      for (let i = 0; i < payload.length; i += 65536) {
        deadline.throwIfAborted();
        await process.sendStdin(payload.slice(i, i + 65536));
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
