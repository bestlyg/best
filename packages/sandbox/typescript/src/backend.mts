import { accessSync, constants, statSync } from "node:fs";
import { createRequire } from "node:module";
import { delimiter, join } from "node:path";
import { SandboxBackend } from "./contracts.mjs";
import {
  AgentEnvBackend,
  DockerSandboxBackend,
  E2BSandboxBackend,
  LinuxSandboxBackend,
  MacOSSandboxBackend,
  MicroVMBackend,
  ProjFSBackend,
  WinFspBackend,
  WSLBackend,
} from "./backends.mjs";
import { ManagedBackend } from "./managed.mjs";
import { SyncBackend } from "./sync.mjs";

/** Optional protocol and synchronized-file helpers for backend implementers. */
export {
  ExecutionPipe,
  executeProcess,
  stageFiles,
  collectFiles,
} from "./backends.mjs";
export { prepareGuest, type GuestExchange } from "./guest.mjs";

function accessible(path: string, mode = constants.F_OK, device = false) {
  try {
    accessSync(path, mode);
    return device || statSync(path).isFile();
  } catch {
    return false;
  }
}

function executable(name: string) {
  const paths = /[\\/]/.test(name)
    ? [name]
    : (process.env.PATH ?? "")
        .split(delimiter)
        .filter(Boolean)
        .map((dir) => join(dir, name));
  return paths.some(
    (path) =>
      accessible(path, constants.X_OK) ||
      (process.platform === "win32" &&
        accessible(path + ".exe", constants.X_OK)),
  );
}

/** Inspect host prerequisites without starting a process, mounting or contacting a service. */
export function diagnoseBackend(backend: SandboxBackend): {
  passed: string[];
  missing: string[];
  manual: string[];
} {
  if (!(backend instanceof SandboxBackend))
    throw TypeError("Expected a SandboxBackend");
  const passed: string[] = [],
    missing: string[] = [],
    manual: string[] = [];
  const check = (label: string, ok: boolean) =>
    (ok ? passed : missing).push(label);
  const command = (label: string, ...aliases: string[]) =>
    check(label, (aliases.length ? aliases : [label]).some(executable));
  const dependency = (name: string) => {
    try {
      createRequire(import.meta.url).resolve(name);
      check(name, true);
    } catch {
      check(name, false);
    }
  };
  if (backend instanceof MacOSSandboxBackend) {
    check("macOS", process.platform === "darwin");
    command("sandbox-exec", "/usr/bin/sandbox-exec");
    command("bash", "/bin/bash");
    if (backend.volumeMode !== "sync") command("umount", "/sbin/umount");
    if (backend.volumeMode === "webdav") {
      command("mount_webdav", "/sbin/mount_webdav");
      manual.push("WebDAV loopback mount");
    } else if (backend.volumeMode === "fuse") {
      check("macFUSE", accessible("/usr/local/lib/libfuse.2.dylib"));
      dependency("koffi");
      manual.push("macFUSE approval");
    }
  } else if (backend instanceof LinuxSandboxBackend) {
    check("Linux", process.platform === "linux");
    command("bwrap");
    command("bash", "/bin/bash");
    manual.push("Bubblewrap user namespaces");
    if (backend.volumeMode === "fuse") {
      check(
        "/dev/fuse",
        accessible("/dev/fuse", constants.R_OK | constants.W_OK, true),
      );
      command("fusermount", "fusermount", "fusermount3");
      dependency("koffi");
      manual.push(
        "libfuse.so.2, libfuse3.so.4 or libfuse3.so.3 and mount permissions",
      );
    }
  } else if (
    backend instanceof WSLBackend ||
    backend instanceof ProjFSBackend ||
    backend instanceof WinFspBackend
  ) {
    check("Windows", process.platform === "win32");
    const root = process.env.SystemRoot;
    const systemFile = (name: string) =>
      check(name, !!root && accessible(join(root, "System32", name)));
    if (backend instanceof WSLBackend) {
      systemFile("wsl.exe");
      manual.push("WSL2 distribution and Linux guest dependencies");
    } else {
      dependency("koffi");
      manual.push("AppContainer policy and runtimes");
      if (backend.volumeMode === "projfs") {
        systemFile("ProjectedFSLib.dll");
        manual.push("ProjFS feature and NTFS");
      } else if (backend.volumeMode === "fuse")
        manual.push("WinFsp driver and registered library");
    }
  } else if (backend instanceof DockerSandboxBackend) {
    command("docker");
    manual.push("Docker daemon and local image");
  } else if (backend instanceof MicroVMBackend) {
    command("SSH client", backend.sshCommand);
    manual.push("SSH access and Linux guest dependencies");
  } else if (backend instanceof AgentEnvBackend) {
    command("AgentEnv CLI", backend.agentCommand);
    manual.push("AgentEnv credentials and template");
  } else if (backend instanceof E2BSandboxBackend) {
    if (backend.usesDefaultProvider) dependency("e2b");
    manual.push("Cloud provider, credentials and Linux guest dependencies");
  } else if (backend instanceof ManagedBackend)
    manual.push("InstanceManager socket and policy");
  else if (backend instanceof SyncBackend)
    manual.push("Job executor and resource limits");
  else manual.push("Custom backend requirements");
  return { passed, missing, manual };
}
