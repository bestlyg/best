// 64-bit Windows AppContainer + Job Object. The job, handles and restricted SID
// are supplied atomically at process creation. No ordinary CreateProcess fallback.
import * as fs from "node:fs";
import { join, dirname, basename, isAbsolute } from "node:path";
import { randomUUID, randomBytes } from "node:crypto";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { setTimeout as delay } from "node:timers/promises";
import {
  Worker,
  workerData,
  parentPort,
  receiveMessageOnPort,
  MessageChannel,
} from "node:worker_threads";
import type { BackendFrame, BackendReply } from "./contracts.mjs";

const ffi: typeof import("koffi") = createRequire(import.meta.url)("koffi");
const system = process.env.SystemRoot!;
const lib = (file: string) => ffi.load(join(system, "System32", file + ".dll"));
const kernel = lib("kernel32"),
  adv = lib("advapi32"),
  user = lib("userenv");
const P = "void *",
  I = "int",
  W = "str16",
  Q = "uint64_t",
  U = "uint32_t";
const api = (dll: typeof kernel, name: string, types: string[], ret = I) =>
  dll.func(name, ret, types);
const k = (name: string, types: string[], ret = I) =>
  api(kernel, name, types, ret);
const B = Buffer.alloc;
function check(v: unknown, message = "Windows isolation failed"): asserts v {
  if (!v) throw Error(message);
}
const addr = (p: any) => (typeof p === "bigint" ? p : ffi.address(p));
const view = (p: any, size: number) => Buffer.from(ffi.view(p, size));
export function component(name: string) {
  check(
    name.length &&
      name.length <= 255 &&
      !/[<>:"/\\|?*\x00-\x1f]|[. ]$/.test(name) &&
      !/^(CON|AUX|PRN|NUL|(?:COM|LPT)[0-9¹²³])$/i.test(
        name.split(".")[0].trimEnd(),
      ),
    "Invalid Windows name",
  );
  return name;
}
const close = k("CloseHandle", [P]);
function sidText(sid: bigint) {
  const out = B(8);
  check(api(adv, "ConvertSidToStringSidW", [P, P])(sid, out));
  const str = out.readBigUInt64LE();
  try {
    return ffi.decode(str, "char16_t", -1) as string;
  } finally {
    k("LocalFree", [P], P)(str);
  }
}
export function safe(path: string) {
  const flags = k("GetFileAttributesW", [W], U)(path);
  check(flags !== 0xffffffff && !(flags & 0x400), "Windows reparse point");
}
type Config = BackendFrame & { python?: string };
export function validate(cfg: Config, native = true) {
  check(["arm64", "x64"].includes(process.arch) && !cfg.commands.length);
  const seen = new Set<string>();
  for (const name of Object.keys(cfg.env ?? {})) {
    const key = name.toUpperCase();
    check(
      !seen.has(key) &&
        !"SYSTEMROOT WINDIR COMSPEC TEMP TMP USERPROFILE APPDATA LOCALAPPDATA PATHEXT HOME PATH LANG TMPDIR"
          .split(" ")
          .includes(key) &&
        !/^(BEST_SANDBOX_|NODE_|PYTHON|LD_|DYLD_)/.test(key),
      "Reserved environment key",
    );
    seen.add(key);
  }
  check(
    !native || (!cfg.limits?.scratchBytes && !cfg.limits?.fileBytes),
    "Windows cannot enforce requested limits",
  );
  for (const [name, m] of Object.entries(cfg.mounts)) {
    component(name);
    const names = new Map<string, string>();
    if (m.mode === "sync")
      for (const path of Object.keys(m.files)) {
        let prefix = "";
        for (const part of path.split("/")) {
          prefix += "/" + component(part);
          const upper = prefix.toUpperCase();
          check(
            !names.has(upper) || names.get(upper) === prefix,
            "Ambiguous Windows name",
          );
          names.set(upper, prefix);
        }
      }
  }
}
function security(
  account: string,
  sid: string,
  write: boolean,
  inherit: boolean,
) {
  const flags = inherit ? "OICI" : "",
    mask = write ? "0x1301bf" : "FRFX";
  return (
    "D:P(A;" +
    flags +
    ";FA;;;SY)(A;" +
    flags +
    ";FA;;;" +
    account +
    ")(A;" +
    flags +
    ";" +
    mask +
    ";;;" +
    sid +
    ")"
  );
}
export function profile(root: string, cfg: Config) {
  validate(cfg);
  const name = "BestSandbox." + randomUUID(),
    out = B(8);
  check(
    api(user, "CreateAppContainerProfile", [W, W, W, P, U, P])(
      name,
      name,
      name,
      null,
      0,
      out,
    ) === 0,
    "CreateAppContainerProfile failed",
  );
  const sid = out.readBigUInt64LE();
  async function dispose() {
    api(adv, "FreeSid", [P], P)(sid);
    check(
      api(user, "DeleteAppContainerProfile", [W])(name) === 0,
      "AppContainer cleanup failed",
    );
  }
  try {
    const token = B(8),
      info = B(512);
    check(
      api(adv, "OpenProcessToken", [P, U, P])(
        k("GetCurrentProcess", [], P)(),
        8,
        token,
      ),
    );
    try {
      check(
        api(adv, "GetTokenInformation", [P, U, P, U, P])(
          token.readBigUInt64LE(),
          1,
          info,
          info.length,
          B(4),
        ),
      );
    } finally {
      close(token.readBigUInt64LE());
    }
    const account = sidText(info.readBigUInt64LE()),
      pkg = sidText(sid);
    function grant(p: string, write = false, inherit = false) {
      const descriptor = B(8);
      check(
        api(adv, "ConvertStringSecurityDescriptorToSecurityDescriptorW", [
          W,
          U,
          P,
          P,
        ])(security(account, pkg, write, inherit), 1, descriptor, null),
      );
      const ptr = descriptor.readBigUInt64LE();
      try {
        check(api(adv, "SetFileSecurityW", [W, U, P])(p, 0x80000004, ptr));
      } finally {
        k("LocalFree", [P], P)(ptr);
      }
    }
    grant(root);
    // Private links inherit traversal rights, never writes.
    grant(join(root, "view"), false, true);
    grant(join(root, "tmp"), true, true);
    return {
      sid,
      dispose,
      grant,
      security: (write: boolean) => security(account, pkg, write, false),
    };
  } catch (e) {
    void dispose();
    throw e;
  }
}
function quote(arg: string) {
  return (
    '"' + arg.replace(/(\\*)"/g, '$1$1\\"').replace(/\\+$/, (v) => v + v) + '"'
  );
}
export async function launch(
  root: string,
  cfg: Config,
  sid: bigint,
  args: string[],
  signal: AbortSignal,
): Promise<BackendReply> {
  const program =
    cfg.kind === "bash"
      ? join(process.env.ProgramFiles!, "Git/usr/bin/bash.exe")
      : cfg.kind === "python"
        ? (cfg.python ?? "python.exe")
        : "node.exe";
  const exe = isAbsolute(program)
    ? program
    : (process.env.PATH ?? "")
        .split(";")
        .filter(isAbsolute)
        .map((d) => join(d, program))
        .find((p) => fs.existsSync(p));
  check(exe && /\.exe$/i.test(exe), "Missing Windows interpreter");
  args[0] = exe;
  if (cfg.kind === "ts" || cfg.kind === "js")
    // AppContainer rewrites TEMP and TMP during CreateProcess. Restore the
    // ACL-protected scratch directory before any Node entry point runs.
    args.splice(
      1,
      0,
      "--preserve-symlinks",
      "--preserve-symlinks-main",
      "--import=data:text/javascript,process.env.TEMP=process.env.TMP=process.env.TMPDIR",
    );
  const tmp = join(root, "tmp");
  const env: Record<string, string> = {
    ...cfg.env,
    SystemRoot: system,
    WINDIR: system,
    LANG: "C.UTF-8",
    PATH: [dirname(exe), join(system, "System32"), system].join(";"),
    BEST_SANDBOX_WORKSPACE: join(root, "view", "workspace"),
  };
  for (const name of "HOME TEMP TMP TMPDIR USERPROFILE APPDATA LOCALAPPDATA".split(
    " ",
  ))
    env[name] = tmp;
  const block = Buffer.from(
    Object.keys(env)
      .sort((a, b) => (a.toUpperCase() < b.toUpperCase() ? -1 : 1))
      .map((k) => k + "=" + env[k])
      .join("\0") + "\0\0",
    "utf16le",
  );
  const limits = cfg.limits ?? {},
    cleanup: (() => void)[] = [];
  try {
    const job = k("CreateJobObjectW", [P, W], P)(null, null);
    check(job);
    cleanup.push(() => close(job));
    const policy = B(144);
    policy.writeBigUInt64LE(BigInt(limits.cpuSeconds ?? 0) * 10000000n);
    policy.writeUInt32LE(0x2208 | (limits.cpuSeconds ? 2 : 0), 16);
    policy.writeUInt32LE(limits.processes ?? 96, 40);
    policy.writeBigUInt64LE(BigInt(limits.memoryBytes ?? 1 << 30), 120);
    check(
      k("SetInformationJobObject", [P, U, P, U])(job, 9, policy, policy.length),
    );
    const source = join(root, "stdin");
    fs.writeFileSync(source, cfg.stdin ?? (cfg.entry ? "" : cfg.code));
    const input = k("CreateFileW", [W, U, U, P, U, U, P], P)(
      source,
      0x80000000,
      1,
      null,
      3,
      0,
      null,
    );
    check(input && addr(input) !== 0xffffffffffffffffn);
    cleanup.push(() => close(input));
    const handles = B(24),
      readers: bigint[] = [];
    handles.writeBigUInt64LE(addr(input));
    for (const offset of [8, 16]) {
      const r = B(8),
        w = B(8);
      check(k("CreatePipe", [P, P, P, U])(r, w, null, 0));
      readers.push(r.readBigUInt64LE());
      handles.writeBigUInt64LE(w.readBigUInt64LE(), offset);
      cleanup.push(() => {
        close(r.readBigUInt64LE());
        close(w.readBigUInt64LE());
      });
    }
    for (const offset of [0, 8, 16])
      check(
        k("SetHandleInformation", [P, U, U])(
          handles.readBigUInt64LE(offset),
          1,
          1,
        ),
      );
    const size = B(8),
      init = k("InitializeProcThreadAttributeList", [P, U, U, P]);
    init(null, 3, 0, size);
    const attrs = B(Number(size.readBigUInt64LE()));
    check(init(attrs, 3, 0, size));
    cleanup.push(() => k("DeleteProcThreadAttributeList", [P], "void")(attrs));
    const caps = B(24),
      jobs = B(8);
    caps.writeBigUInt64LE(sid);
    jobs.writeBigUInt64LE(addr(job));
    for (const [key, p] of [
      [0x20009, caps],
      [0x20002, handles],
      [0x2000d, jobs],
    ] as const)
      check(
        k("UpdateProcThreadAttribute", [P, U, Q, P, Q, P, P])(
          attrs,
          0,
          key,
          p,
          p.length,
          null,
          null,
        ),
      );
    const si = B(112),
      pi = B(24);
    si.writeUInt32LE(112);
    si.writeUInt32LE(0x100, 60);
    handles.copy(si, 80);
    si.writeBigUInt64LE(addr(attrs), 104);
    signal.throwIfAborted();
    check(
      k("CreateProcessW", [W, P, P, P, I, U, P, W, P, P])(
        exe,
        Buffer.from(args.map(quote).join(" ") + "\0", "utf16le"),
        null,
        null,
        1,
        0x08080400,
        block,
        join(root, "view", cfg.cwd ?? ""),
        si,
        pi,
      ),
      "Cannot start interpreter in AppContainer",
    );
    close(pi.readBigUInt64LE(8));
    const processHandle = pi.readBigUInt64LE();
    cleanup.push(() => close(processHandle));
    const output: Buffer[][] = [[], []],
      budget = [cfg.maxOutput, limits.stderrBytes];
    const until = Date.now() + cfg.timeout * 1000;
    let exitCode = 1,
      timedOut = false,
      outputLimited = false;
    const peek = k("PeekNamedPipe", [P, P, U, P, P, P]),
      read = k("ReadFile", [P, P, U, P, P]),
      wait = k("WaitForSingleObject", [P, U], U);
    for (;;) {
      signal.throwIfAborted();
      if (Date.now() >= until) {
        timedOut = true;
        exitCode = 124;
        break;
      }
      const done = wait(processHandle, 0) === 0;
      let received = false;
      for (const [i, r] of readers.entries()) {
        const count = B(4);
        check(peek(r, null, 0, null, count, null));
        if (!count.readUInt32LE()) continue;
        const buf = B(Math.min(count.readUInt32LE(), 65536));
        check(read(r, buf, buf.length, count, null));
        received = true;
        const channel = budget[i] === undefined ? 0 : i;
        if ((budget[channel]! -= count.readUInt32LE()) < 0) {
          outputLimited = true;
          break;
        }
        output[i].push(buf.subarray(0, count.readUInt32LE()));
      }
      if (outputLimited) break;
      if (done && !received) {
        const code = B(4);
        check(k("GetExitCodeProcess", [P, P])(processHandle, code));
        exitCode = code.readUInt32LE();
        break;
      }
      await delay(received ? 0 : 5);
    }
    check(k("TerminateJobObject", [P, U])(job, 1));
    const info = B(48),
      deadline = Date.now() + 3000;
    do {
      check(
        k("QueryInformationJobObject", [P, U, P, U, P])(
          job,
          1,
          info,
          info.length,
          null,
        ),
      );
      if (!info.readUInt32LE(40)) break;
      check(Date.now() < deadline, "Job cleanup failed");
      await delay(10);
    } while (true);
    return {
      exitCode,
      timedOut,
      outputLimited,
      stdout: Buffer.concat(output[0]).toString(),
      stderr: timedOut
        ? "Timeout"
        : outputLimited
          ? "Output limit exceeded"
          : Buffer.concat(output[1]).toString(),
    };
  } finally {
    for (const fn of cleanup.reverse()) fn();
  }
}

type Rpc = (frame: Record<string, unknown>) => any;
// Blocking filesystem callbacks run on a separate thread. Keep the pipe and
// cancellation loop on the owner thread, including during kernel callbacks.
export async function mount(
  path: string,
  mode: string,
  acl: string,
  limits: object,
  callback: Rpc,
) {
  const { port1, port2 } = new MessageChannel();
  const worker = new Worker(new URL("./windows.mjs", import.meta.url), {
    workerData: {
      bestSandboxMount: true,
      path,
      mode,
      acl,
      limits,
      port: port2,
    },
    transferList: [port2],
  });
  port1.on("message", async (msg) => {
    try {
      port1.postMessage({ value: await callback(msg) });
    } catch {
      port1.postMessage({ error: true });
    }
  });
  const ready = new Promise<void>((resolve, reject) => {
    worker.once("error", reject);
    worker.once("message", () => resolve());
    worker.once("exit", () => reject(Error("Mount stopped")));
  });
  try {
    await ready;
  } catch (e) {
    port1.close();
    await worker.terminate();
    throw e;
  }
  return async () => {
    try {
      await new Promise<void>((resolve, reject) => {
        worker.once("error", reject);
        worker.once("exit", (n) =>
          n ? reject(Error("Mount cleanup failed")) : resolve(),
        );
        worker.postMessage("stop");
      });
    } finally {
      port1.close();
    }
  };
}

function projfs(path: string, rpc: Rpc, chunk: number) {
  const dll = lib("ProjectedFSLib"),
    prj = (name: string, args: string[], ret = I) =>
      api(dll, "Prj" + name, args, ret);
  const compare = prj("FileNameCompare", [W, W]),
    match = prj("FileNameMatch", [W, W], "bool");
  const table = B(64),
    scans = new Map<string, any[] | null>();
  function hook(
    index: number,
    types: string[],
    fn: (data: Buffer, ...rest: any[]) => number,
  ) {
    const ptr = ffi.register(
      (p: any, ...rest: any[]) => {
        try {
          return fn(view(p, 64), ...rest);
        } catch {
          return -2147024894;
        }
      },
      ffi.pointer(ffi.proto(I, [P, ...types])),
    );
    table.writeBigUInt64LE(ptr, index * 8);
  }
  function call(method: string, rel: string, args: object = {}) {
    return rpc({ method, path: "/" + basename(path) + "/" + rel, ...args });
  }
  function listing(rel: string, details = false) {
    const items: any[] = [];
    for (;;) {
      const page = call("list", rel, { offset: items.length, details });
      items.push(...page.entries);
      check(items.length <= 4096);
      if (page.next === null) break;
      check(page.entries.length && page.next === items.length);
    }
    for (const item of items) component(item.name);
    items.sort((a, b) => compare(a.name, b.name));
    for (let i = 1; i < items.length; i++)
      check(compare(items[i - 1].name, items[i].name) !== 0);
    return items;
  }
  function resolve(data: Buffer) {
    const name = ffi.decode(data.readBigUInt64LE(56), "char16_t", -1) as string;
    let rel = "",
      directory = true;
    check(name.length <= 4096 && name.split("\\").length <= 128);
    for (const part of name ? name.split("\\") : []) {
      check(directory);
      component(part);
      const item = listing(rel).find((e) => !compare(e.name, part));
      check(item);
      rel += (rel ? "/" : "") + item.name;
      directory = item.type === "directory";
    }
    return { rel, directory };
  }
  function basic(dir: boolean, size: number) {
    const buf = B(344);
    buf[0] = Number(dir);
    buf.writeBigInt64LE(BigInt(size), 8);
    buf.writeUInt32LE(dir ? 16 : 128, 48);
    return buf;
  }
  const guid = (id: any) => view(id, 16).toString("hex");
  hook(0, [P], (_, id) => {
    check(scans.size < 64);
    scans.set(guid(id), null);
    return 0;
  });
  hook(1, [P], (_, id) => {
    scans.delete(guid(id));
    return 0;
  });
  const fill = prj("FillDirEntryBuffer", [W, P, P]);
  hook(2, [P, W, P], (data, id, pattern, buf) => {
    const flags = data.readUInt32LE(4),
      key = guid(id);
    let items = scans.get(key);
    if (!items || flags & 1) {
      const { rel, directory } = resolve(data);
      check(directory);
      items = listing(rel, true).filter(
        (e) => pattern === null || match(e.name, pattern),
      );
      scans.set(key, items);
    }
    let count = 0;
    while (items.length) {
      const e = items[0];
      const hr = fill(e.name, basic(e.type === "directory", e.size ?? 0), buf);
      if (hr === -2147024774 && count) break;
      if (hr < 0) return hr;
      items.shift();
      count++;
      if (flags & 2) break;
    }
    return 0;
  });
  hook(3, [], (data) => {
    const { rel, directory } = resolve(data);
    const info = basic(directory, directory ? 0 : call("stat", rel).size);
    return prj("WritePlaceholderInfo", [P, W, P, U])(
      data.readBigUInt64LE(8),
      rel.replaceAll("/", "\\"),
      info,
      info.length,
    );
  });
  hook(4, [Q, U], (data, pos, remaining) => {
    const { rel, directory } = resolve(data);
    check(!directory);
    let offset = Number(pos);
    const handle = data.readBigUInt64LE(8),
      info = B(20);
    check(prj("GetVirtualizationInstanceInfo", [P, P])(handle, info) >= 0);
    const align = info.readUInt32LE(16),
      cap = 262144;
    check(align && align <= cap && !(align & (align - 1)));
    const buf = prj(
      "AllocateAlignedBuffer",
      [P, Q],
      P,
    )(handle, Math.min(remaining, cap));
    check(buf);
    try {
      while (remaining) {
        const n = remaining > cap ? cap - (offset % align) : remaining;
        const target = view(buf, n);
        for (let i = 0; i < n; i += chunk) {
          const length = Math.min(n - i, chunk);
          const block = Buffer.from(
            call("read", rel, { offset: offset + i, length }),
            "base64",
          );
          check(block.length === length);
          block.copy(target, i);
        }
        check(
          prj("WriteFileData", [P, P, P, Q, U])(
            handle,
            data.subarray(36, 52),
            buf,
            offset,
            n,
          ) >= 0,
        );
        offset += n;
        remaining -= n;
      }
      return 0;
    } finally {
      prj("FreeAlignedBuffer", [P], "void")(buf);
    }
  });
  const ctx = B(8);
  check(
    prj("MarkDirectoryAsPlaceholder", [W, P, P, P])(
      path,
      null,
      null,
      randomBytes(16),
    ) >= 0,
    "Enable Client-ProjFS on NTFS",
  );
  check(
    prj("StartVirtualizing", [W, P, P, P, P])(path, table, null, null, ctx) >=
      0,
    "ProjFS startup failed",
  );
  return () =>
    new Promise<void>((resolve, reject) =>
      prj("StopVirtualizing", [P], "void").async(
        ctx.readBigUInt64LE(),
        (e: any) => (e ? reject(e) : resolve()),
      ),
    );
}

// A synchronous stat on the mount would block this worker's own FUSE callbacks.
// Only accept the DOS device with this mount's randomly generated prefix.
async function winfspDrive(prefix: string, loop: Promise<void>) {
  const query = k("QueryDosDeviceW", [W, P, U], U);
  const suffix = prefix.replaceAll("/", "\\");
  const buf = B(2048);
  const end = Date.now() + 8000;
  let stopped = false;
  loop.then(
    () => {
      stopped = true;
    },
    () => {
      stopped = true;
    },
  );
  while (!stopped && Date.now() < end) {
    for (const letter of "ZYXWVUTSRQPONMLKJIHGFEDCBA") {
      const drive = letter + ":";
      if (!query(drive, buf, buf.length / 2)) continue;
      const device = buf.toString("utf16le").split("\0")[0];
      if (device.startsWith("\\Device\\Volume{") && device.endsWith(suffix))
        return drive;
    }
    await delay(25);
  }
  throw Error(
    "WinFsp drive unavailable. Check the driver and free drive letters.",
  );
}

async function winfsp(
  path: string,
  mode: string,
  acl: string,
  limits: object,
  rpc: Rpc,
) {
  const registry = execFileSync(
    join(system, "System32", "reg.exe"),
    ["query", "HKLM\\SOFTWARE\\WinFsp", "/v", "InstallDir", "/reg:32"],
    { encoding: "utf8" },
  );
  const dir = /REG_SZ\s+([^\r\n]+)/.exec(registry)?.[1].trim();
  check(dir && isAbsolute(dir), "Install WinFsp");
  const dll = ffi.load(
    join(
      dir,
      "bin",
      process.arch === "arm64" ? "winfsp-a64.dll" : "winfsp-x64.dll",
    ),
  );
  const crt = lib("ucrtbase");
  const env = B(72);
  env.writeUInt32LE(87);
  env.writeBigUInt64LE(addr(crt.symbol("malloc")), 8);
  env.writeBigUInt64LE(addr(crt.symbol("free")), 16);
  for (const offset of [24, 32])
    env.writeBigUInt64LE(
      ffi.register(() => 0, ffi.pointer(ffi.proto(I, [P]))),
      offset,
    );
  const { fuseService } = await import("./execution.mjs");
  const ops = fuseService(path, mode, limits, rpc)!;
  // WinFsp disk devices reject AppContainer traversal (winfsp#705).
  // Use the local redirector with a unique prefix and the same volume ACL.
  const prefix = "/best-sandbox/" + randomUUID().replaceAll("-", "");
  const argv = [
    "best-sandbox",
    "-o",
    `VolumePrefix=${prefix},uid=-1,gid=-1,FileInfoTimeout=0,FileSecurity=${acl}`,
  ].map((v) => Buffer.from(v + "\0"));
  const entries = B(32);
  argv.forEach((b, i) => entries.writeBigUInt64LE(addr(b), i * 8));
  const args = B(24);
  args.writeUInt32LE(3);
  args.writeBigUInt64LE(addr(entries), 8);
  const f = (name: string, types: string[], ret = "void") =>
    api(dll, "fsp_fuse_" + name, [P, ...types], ret);
  const ch = f("mount", ["str", P], P)(env, "*", args);
  check(ch);
  const h = f("new", [P, P, P, Q, P], P)(env, ch, args, ops, ops.length, null);
  f("opt_free_args", [P])(env, args);
  if (!h) {
    f("unmount", ["str", P])(env, "*", ch);
    throw Error("WinFsp creation failed");
  }
  const loop = new Promise<void>((resolve, reject) =>
    f("loop", [P], I).async(env, h, (e: any) => (e ? reject(e) : resolve())),
  );
  async function stop() {
    f("exit", [P])(env, h);
    try {
      await loop;
    } finally {
      f("destroy", [P])(env, h);
      f("unmount", ["str", P])(env, "*", ch);
    }
  }
  try {
    const drive = await winfspDrive(prefix, loop);
    fs.symlinkSync(drive + "\\files", path, "dir");
  } catch (e) {
    await stop();
    if ((e as NodeJS.ErrnoException).code === "EPERM")
      throw Error("WinFsp requires permission to create directory symlinks", {
        cause: e,
      });
    throw e;
  }
  return async () => {
    try {
      fs.unlinkSync(path);
    } finally {
      await stop();
    }
  };
}
if (workerData?.bestSandboxMount && workerData.port) {
  const { port, path, mode, acl, limits } = workerData;
  const wait = new Int32Array(new SharedArrayBuffer(4));
  const rpc: Rpc = (frame) => {
    port.postMessage(frame);
    let reply;
    while (!(reply = receiveMessageOnPort(port))) Atomics.wait(wait, 0, 0, 1);
    check(!reply.message.error);
    return reply.message.value;
  };
  const dispose =
    mode === "projfs"
      ? projfs(path, rpc, limits.ioChunkBytes ?? 262144)
      : await winfsp(path, mode, acl, limits, rpc);
  parentPort!.once("message", async () => {
    await dispose();
    port.close();
    parentPort!.close();
  });
  parentPort!.postMessage("ready");
}
