// A fixed file-copy service. No shell or model-provided command runs on the host.
import { copyFile, mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
  BackendExecution,
  Sandbox,
  SandboxBackend,
  collectFiles,
  stageFiles,
  type BackendDispatch,
  type BackendFrame,
  type SessionScope,
} from "best-sandbox";

const copy = "cp workspace/input.txt workspace/report.txt";

class CopyExecution extends BackendExecution {
  readonly directory: string;
  readonly scope: SessionScope;

  constructor(scope: SessionScope, directory: string) {
    super(scope.sandboxId);
    this.scope = scope;
    this.directory = directory;
  }

  async run(
    frame: BackendFrame,
    _dispatch: BackendDispatch,
    signal: AbortSignal,
  ) {
    signal.throwIfAborted();
    const mount = frame.mounts.workspace;
    if (
      frame.kind !== "bash" ||
      frame.code !== copy ||
      mount.mode !== "sync" ||
      !mount.writable
    )
      throw Error("Unsupported job");
    const root = await mkdtemp(join(this.directory, "call-"));
    try {
      await stageFiles(root, mount.files, this.scope.limits);
      signal.throwIfAborted();
      await copyFile(join(root, "input.txt"), join(root, "report.txt"));
      const workspace = await collectFiles(root, this.scope.limits);
      signal.throwIfAborted();
      return { exitCode: 0, stdout: "", stderr: "", trees: { workspace } };
    } finally {
      await rm(root, { recursive: true, force: true });
    }
  }

  override async close() {
    await rm(this.directory, { recursive: true, force: true });
  }
}

class CopyBackend extends SandboxBackend {
  readonly name = "copy";
  override readonly supportsCommands = false;
  override readonly supportsIncremental = false;

  async open(scope: SessionScope, signal: AbortSignal) {
    signal.throwIfAborted();
    const directory = await mkdtemp(join(tmpdir(), "copy-"));
    try {
      signal.throwIfAborted();
      return new CopyExecution(scope, directory);
    } catch (error) {
      await rm(directory, { recursive: true, force: true });
      throw error;
    }
  }
}

const box = Sandbox.create({ backend: new CopyBackend(), runtimes: ["bash"] });
try {
  const session = await box.spawn();
  await session.vfs.writeFile("/workspace/input.txt", "report,42");
  await session.bash(copy);
  console.log(await session.vfs.readFile("/workspace/report.txt"));
} finally {
  await box.close();
}
