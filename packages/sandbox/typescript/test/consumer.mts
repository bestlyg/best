import { z } from "zod";
import { Command } from "best-sandbox";
import {
  Sandbox,
  MemoryVolume,
  VirtualFileSystem,
  MacOSSandboxBackend,
  LinuxSandboxBackend,
  localBackend,
  WinFspBackend,
  ProjFSBackend,
  WSLBackend,
  VolumeCapabilities,
  type VolumeCapability,
  type VolumeOptions,
  type VolumeReadOptions,
  type VolumeCommitOptions,
  type VolumeFileStat,
  type VolumeMounts,
  type SandboxPolicy,
  type SandboxLifecycle,
  type SandboxServices,
  type SandboxSpawnOptions,
  type LocalBackendOptions,
  type CloudBackendOptions,
  BackendExecution,
  SandboxBackend,
  type BackendFrame,
  type BackendReply,
  type BackendFileTree,
  type BackendDispatch,
  type SessionScope,
  type RuntimeKind,
  type RuntimeExecutor,
  type SandboxResult,
  type SandboxEvent,
  type SandboxPlugin,
  type ExecutionEndEvent,
  loggerPlugin,
} from "best-sandbox";
// @ts-expect-error The abstract base cannot be instantiated.
new SandboxBackend();
// @ts-expect-error Execution handles must provide run.
new BackendExecution();
// @ts-expect-error Supply one execution strategy.
SandboxBackend.create({ name: "empty" });
// @ts-expect-error Two execution strategies would be ambiguous.
SandboxBackend.create({
  name: "both",
  async run() {
    throw Error();
  },
  async open() {
    throw Error();
  },
});
// @ts-expect-error File utilities belong to the backend entry point.
import { stageFiles } from "best-sandbox";
import { stageFiles as stage, type GuestExchange } from "best-sandbox/backend";
const stateless: SandboxBackend = SandboxBackend.create({
  name: "probe",
  async run(scope, frame, dispatch, signal) {
    signal.throwIfAborted();
    return { stdout: scope.sandboxId + frame.kind, stderr: "", exitCode: 0 };
  },
});
SandboxBackend.create({
  name: "stateful",
  async open(scope, signal) {
    return stateless.open(scope, signal);
  },
});
class NamedBackend extends SandboxBackend {
  readonly name = "independent";
  override async run(scope: SessionScope, frame: BackendFrame) {
    return { stdout: scope.sandboxId + frame.kind, stderr: "", exitCode: 0 };
  }
}
const lifecycle: SandboxLifecycle = {
  sessionIdleSeconds: 900,
  sessionMaxSeconds: 3600,
  cleanupIntervalSeconds: 60,
};
Sandbox.create({ lifecycle });
const local: LocalBackendOptions = { volumeMode: "webdav" };
Sandbox.create({ backend: new MacOSSandboxBackend(local) });
const cloud: CloudBackendOptions = { template: "test", apiKey: "key" };
function runBackend(
  handle: BackendExecution,
  frame: BackendFrame,
  dispatch: BackendDispatch,
): Promise<BackendReply> {
  for (const mount of Object.values(frame.mounts)) {
    if (mount.mode === "sync") {
      const files: BackendFileTree = mount.files;
      void files;
    }
  }
  return handle.run(frame, dispatch, AbortSignal.timeout(1000));
}
if (process.platform === "darwin") localBackend({ volumeMode: "webdav" });
// @ts-expect-error WebDAV is only supported on the macOS backend.
new LinuxSandboxBackend({ volumeMode: "webdav" });

const operation: VolumeCapability = "write";
// @ts-expect-error A volume capability is one of the supported operations.
const unknownOperation: VolumeCapability = "execute";
const options: VolumeOptions = {
  capabilities: new VolumeCapabilities({ [operation]: true }),
};
const input = new MemoryVolume({ rate: "6" }, options);
const read: VolumeReadOptions = { maxBytes: 64 };
const stat: VolumeFileStat = await input.stat("rate");
const update: VolumeCommitOptions = { version: stat.version! };
await input.commit("rate", await input.read("rate", read), update);
// @ts-expect-error Commit must include an explicit version or null.
const unconditional: VolumeCommitOptions = {};
const mounts: VolumeMounts = { "/catalog": input };
const fs = new VirtualFileSystem(mounts);
fs.mount("/data", input);
const metrics: SandboxPlugin = {
  onEvent(event: SandboxEvent) {
    if (event.op === "execution.start") {
      const kind: RuntimeKind = event.kind;
      // @ts-expect-error Only terminal events have a status.
      event.status;
    }
    // @ts-expect-error Event metadata is read-only.
    event.backend = "other";
  },
  onExecutionEnd(event) {
    const status: ExecutionEndEvent["status"] = event.status;
    const elapsed: number = event.elapsedMs;
    // @ts-expect-error Code is not in the telemetry payload.
    event.code;
  },
};
const permissions: SandboxPolicy = { network: "deny" };
const services = { double: (_, x: number) => 2 * x } satisfies SandboxServices;
const box = Sandbox.create({
  plugins: [metrics, loggerPlugin(console)] as const,
  mounts,
  services,
  permissions,
});
const spawnOptions = {
  sessionId: "job",
  executionId: "first",
  mounts: { "/input": input },
} satisfies SandboxSpawnOptions;
const s = await box.spawn(spawnOptions);
// @ts-expect-error A mount table is read-only.
mounts["/other"] = input;
// @ts-expect-error An array cannot serve as the mount table.
Sandbox.create({ mounts: [] });
// @ts-expect-error Mount keys must be absolute paths.
await box.spawn({ mounts: { input } });
// @ts-expect-error Mount values must implement Volume.
new VirtualFileSystem({ "/input": "data" });
const jsBox = Sandbox.create({
  runtimes: ["bash", "python", "js"],
});
const js = await jsBox.spawn();
const kind: RuntimeKind = js.runtimes[2];
const output: SandboxResult = await js.run(kind, "console.log(42)");
await js.js("console.log(process.env.LABEL)", { env: { LABEL: "js" } });
// @ts-expect-error Runtime names are a closed set.
await js.run("ruby", "invalid");
// @ts-expect-error Session runtime selections are immutable.
js.runtimes.push("js");
await js.close();
await jsBox.close();
const key: string = s.scope.identity.key;
const task: string | undefined = s.scope.env.TASK;
await s.bash('echo "$TASK"', { env: { TASK: "compile" } });
// @ts-expect-error Host callbacks have read-only access.
s.scope.env.TASK = "override";
// @ts-expect-error Process environments contain string values.
await s.ts("console.log(1)", { env: { NUMBER: 1 } });
const version: number = s.scope.identity.version;
const sessionId: string = s.scope.sessionId;
const executionId: string = s.scope.executionId;
Sandbox.create({ identity: "build" });
Sandbox.create({ identity: { key: "build", version: 2 } });
// @ts-expect-error Identity keys must be strings.
Sandbox.create({ identity: { key: 42 } });
// @ts-expect-error Session IDs must be strings.
await box.spawn({ sessionId: 42 });
const answer: number = await s.call("double", 21);
const cmd: SandboxResult = await s.ts("console.log(42)");
const runCommand: RuntimeExecutor = s.bindRuntime("bash", { timeout: 10 });
const response: SandboxResult = await runCommand("echo hi", {
  callId: "tool-1",
  signal: AbortSignal.timeout(12000),
});
// @ts-expect-error The runtime is selected by the host.
s.bindRuntime("ruby");
// @ts-expect-error Callers cannot replace the host's execution budget.
await runCommand("echo hi", { timeout: 600 });
await s.close();
await box.close();
// @ts-expect-error Unregistered service.
await s.call("missing", 1);
// @ts-expect-error Wrong parameter type.
await s.call("double", "x");
// @ts-expect-error Plugins need a callable hook.
Sandbox.create({ plugins: [{ onEvent: 42 }] });
// @ts-expect-error Local selection only accepts platform settings.
localBackend({ image: "local" });

Sandbox.create({
  backend: new WSLBackend({ distribution: "Ubuntu", volumeMode: "fuse" }),
});
Sandbox.create({
  backend: new WinFspBackend({ python: "python.exe", volumeMode: "sync" }),
});
Sandbox.create({ backend: new ProjFSBackend({ volumeMode: "projfs" }) });
new ProjFSBackend({ volumeMode: "sync", python: "python.exe" });
// @ts-expect-error Writable live mounts require the WinFsp backend.
new ProjFSBackend({ volumeMode: "fuse" });
// @ts-expect-error The native Windows backend does not take WSL settings.
new WinFspBackend({ distribution: "Ubuntu" });
// @ts-expect-error The WSL transport cannot silently switch to Docker.
new WSLBackend({ image: "local" });

const price = new Command("price", {
  input: z.object({ cents: z.string().transform(Number) }),
  output: z.number().transform(String),
  handler(scope, order) {
    const amount: number = order.cents;
    // @ts-expect-error The handler receives the parsed value.
    order.cents.toUpperCase();
    // @ts-expect-error No unregistered fields.
    order.secret;
    return amount;
  },
});
Sandbox.create({ commands: [price] });
const transformed: string = price.output.parse(42);
await price.invoke(s.scope, { cents: "42" });
// @ts-expect-error Structured calls use the input type before transforms.
await price.invoke(s.scope, { cents: 42 });
new Command("invalid", {
  input: z.strictObject({}),
  output: z.object({ total: z.number() }),
  // @ts-expect-error The output schema requires a number.
  handler: () => ({ total: "not a number" }),
});
