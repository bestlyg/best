# BestSandbox

[Overview](https://bestlyg.github.io/best/sandbox) · [Guide](https://bestlyg.github.io/best/guide) · [Core concepts](https://bestlyg.github.io/best/concepts) · [AI guide (llms.txt)](https://bestlyg.github.io/best/sandbox/llms.txt) · [Playground](https://bestlyg.github.io/best/playground) · [PyPI](https://pypi.org/project/best-sandbox/) · [npm](https://www.npmjs.com/package/best-sandbox)

**One file view across execution backends.** BestSandbox bridges your application and the environments that run its code. A `Volume` connects a data source, the `VirtualFileSystem` assigns paths and checks permissions, and a backend delivers the authorized view to an execution environment. Agents can keep their existing tools and approval flows. See the [design principles](https://bestlyg.github.io/best/concepts/bridge).

- Use the [VFS](https://bestlyg.github.io/best/volumes/vfs) directly for file operations without provisioning compute.
- Connect an existing isolated job service with [SyncBackend](https://bestlyg.github.io/best/backend/sync). The callback receives paths and bytes and returns explicit changes. The service owns isolation, deadlines and cleanup.
- Use the standard local, container and remote execution backends implemented independently by each SDK. [Extend SandboxBackend or use SandboxBackend.create](https://bestlyg.github.io/best/backend/custom) to connect your own platform. Supply `run` for independent calls or `open` for a session-scoped `BackendExecution`. Opt into command callbacks, incremental transfers and network policies explicitly. Import optional process and file helpers from `best_sandbox.backends` or `best-sandbox/backend`.

The Python SDK needs Python 3.11+. The Node SDK needs Node.js 22.19+. The local 0.11.4 build supports macOS with Seatbelt and Linux with Bubblewrap. On macOS, readable, listable, read-only service volumes default to [WebDAV](https://bestlyg.github.io/best/volumes/webdav) via the built-in `mount_webdav` client. Writable volumes and directory mounts default to sync. Choose `sync` to avoid mounting or `fuse` to opt into macFUSE. Linux uses FUSE by default. Docker uses a preloaded image. Supported remote Linux backends can provision the corresponding Python or JavaScript module from the SDK. The guest still needs the enabled interpreters and [system dependencies](https://bestlyg.github.io/best/concepts/protocol#guest-setup). See [backend prerequisites](https://bestlyg.github.io/best/backends) before running untrusted input.

Windows support is experimental. The Windows SDK defaults to [WSL2](https://bestlyg.github.io/best/backend/wsl) with Bubblewrap and the corresponding SDK interpreter in the distribution. For live Node FUSE mounts, the distribution must be able to load the Linux build of `koffi`. To run containers, choose `DockerSandboxBackend` explicitly.

For native Windows execution, [ProjFSBackend](https://bestlyg.github.io/best/backend/projfs) projects read-only inputs on demand and stages writable volumes. [WinFspBackend](https://bestlyg.github.io/best/backend/winfsp) supports live writes with WinFsp 2.x. Each live volume needs a free drive letter and permission to create a directory symlink. Explicit `sync` skips the filesystem driver or feature. Both native backends still require AppContainer, Job Objects and, for Node, the Windows build of `koffi`. Neither supports host command callbacks. Both SDKs passed [Windows 11 VM checks](https://bestlyg.github.io/best/testing#windows-validation) for WSL2, ProjFS and WinFsp. Repeat them under your deployment account.

## Install in your project

Use [uv](https://docs.astral.sh/uv/) for Python and [pnpm](https://pnpm.io/) for TypeScript. In an empty directory, initialize the project once with `uv init --bare --python 3.12` or `pnpm init --bare`. Skip initialization if your project already has the corresponding manifest. The commands below install the registry releases. To run the 0.11.4 examples from this checkout, [build the packages](#development) and install them with `uv add /path/to/dist/best_vfs-0.1.1.tar.gz /path/to/dist/best_sandbox-0.11.4.tar.gz` or use the [local pnpm overrides](https://github.com/bestlyg/best/blob/main/docs/release.mdx) to install both tarballs.

## Python

Save the example as `hello.py` and run it with `uv run python hello.py`. See the [Python API](https://bestlyg.github.io/best/api/python) for all imports.

```sh
uv add best-sandbox
```

```python
import asyncio
from best_sandbox import Sandbox

async def main():
    async with Sandbox.create().spawn() as session:
        result = await session.python("print(sum(range(101)))")
        if result.exit_code:
            raise RuntimeError(result.stderr)
        print(result.stdout.strip())

asyncio.run(main())
```

## TypeScript

Save the example as `hello.mjs` and run it with `pnpm exec node hello.mjs`. See the [TypeScript API](https://bestlyg.github.io/best/api/typescript) for exported types and values.

```sh
pnpm add best-sandbox
```

```ts
import { MemoryVolume, Sandbox, VolumeCapabilities } from "best-sandbox"

const session = await Sandbox.create().spawn({
  mounts: { "/workspace": new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }) }
})
try {
  const result = await session.bash("echo hello > workspace/message")
  if (result.exitCode) throw Error(result.stderr)
  console.log(await session.vfs.readFile("/workspace/message"))
} finally {
  await session.close()
}
```

The default direct SDK dependencies are Pydantic for Python and Zod for TypeScript. See [optional features](https://bestlyg.github.io/best/dependencies#install) for installation by feature. Python HTTP volumes need `uv add 'best-sandbox[http]'`. Node uses `pnpm add smol-toml@^1.4.2` to read TOML files. Passing an options object needs no parser. For Node FUSE or native Windows execution, run `pnpm add koffi@^3.5.0` in the execution environment.

The SDK mounts only the volumes you provide. With no mounts, the VFS root is empty. Use any available top-level path such as `/project` or `/workspace`. Scripts start at the view root unless you set `cwd`. Use `BEST_SANDBOX_ROOT` to locate that root and `TMPDIR` for temporary files, including on macOS and Windows where native paths vary. See [volumes and temporary files](https://bestlyg.github.io/best/concepts/workspace#paths).

Temporary files are outside the workspace and its snapshots. A reused Docker container can retain them until the container is removed. Reuse a volume to share files across sessions, or allocate a new one per session for isolation. Close each session after retrieving its output. Calling `await box.close()` closes all remaining sessions, releases the backend and prevents new sessions.

Use `[sandbox]` and its subtables in SDK TOML files. Pass the inner object to `SandboxConfig` in code. Load only trusted files. Later files override individual limits, lifecycle settings and environment variables. When overriding the backend, explicitly declare inherited mounts or clear them with an empty `[sandbox.mounts]` table. DSH reserves `[host.manager]` and `[host.routing]` for its global settings.

Sessions expire after 15 minutes of inactivity or one hour from creation by default. Configure [session lifetimes and cleanup](https://bestlyg.github.io/best/concepts/session#expiry) in trusted TOML or pass `lifecycle` to `Sandbox.create`. Use `SandboxLifecycle` in Python and the corresponding camelCase options in TypeScript. Set either deadline to zero to disable it.

```toml
[sandbox.lifecycle]
session_idle_seconds = 900
session_max_seconds = 3600
cleanup_interval_seconds = 60
```

## Share input files

Pass a [path-to-volume mapping](https://bestlyg.github.io/best/volumes/vfs#bindings) to `Sandbox.create` for shared inputs or to `spawn` for task-specific data. In a `VolumeMounts` mapping, each key is a top-level logical path and each value is a volume instance.

```python
from best_sandbox import MemoryVolume, Sandbox

source = MemoryVolume({"plan.txt": "42"})
box = Sandbox.create(mounts={"/input": source})
```

```ts
import { MemoryVolume, Sandbox } from "best-sandbox"

const source = new MemoryVolume({ "plan.txt": "42" })
const box = Sandbox.create({ mounts: { "/input": source } })
```

A session can read `/input/plan.txt` through the SDK or `input/plan.txt` from a script. Both `create` and `spawn` accept `/workspace`. Paths must be unique across shared and session settings. The SDK copies the bindings and keeps the same volume instances.

Use `set_resource` or `setResource` to replace a session's dynamic read-only mount between scripts. For a large remote input, [HttpVolume](https://bestlyg.github.io/best/volumes/http) can fetch validated ranges on demand. Pass literal `argv`, a mounted `cwd` and text `stdin` to a script. Declare `positionals` and optional file input and output fields on a typed command when it needs data produced by the running script.

Choose a [volume](https://bestlyg.github.io/best/volumes/volume) for each task. Use `ManifestVolume` to expose selected files, `SubVolume` to narrow a tree, `CompositeVolume` to group roots and `GeneratedVolume` to compute small files. Read a fixed input with `ArchiveVolume` (ZIP), `GitVolume` (local commit) or `await history.open(version)`. Use `OverlayVolume` for private file edits and `DatabaseVolume` for persistent SQLite files shared by Python and Node.

Directory listings return `VolumeEntry` objects with `name`, `type` (`file` or `directory`), and optional `size` and `version`. Supply known file sizes to reduce metadata calls. For large sources, implement `iterdir` / `iterDir` and `read_range` / `readRange`. Use [live volume limits](https://bestlyg.github.io/best/volumes/budgets) in TOML or `Sandbox.create` to bound traversal, I/O, and cache usage across mounts.

## Run a project and save its workspace

For repeated runs, set `workspace_mode="incremental"` in Python or `workspaceMode: "incremental"` in Node. All synchronized mounts participate. The backend verifies content digests and transfers changed files in blocks. The [commit policy](https://bestlyg.github.io/best/concepts/workspace) defaults to `success`. Choose `completed` for diagnostic files after a nonzero exit or `manual` to inspect the result before calling `commit()` or `discard()`. Use `WorkspaceHistory` with a trusted volume for deduplicated versions.

Configure `ResourceLimits` on the host. To share instance capacity across trusted workers, start the Python [InstanceManager](https://bestlyg.github.io/best/backend/pool#manager) and connect either SDK with `ManagedBackend`. Keep the Unix socket private and check identity and authorization before creating a lease.

Use [VirtualFileSystem](https://bestlyg.github.io/best/volumes/vfs) to prepare mounts before starting compute. Pass shared inputs to `Sandbox.create` and private workspaces to `spawn`. The session exposes the effective view as `session.vfs`. The following snippets use an open session with a writable volume at `/workspace`. Python includes ZIP support. For Node, install `pnpm add fflate@^0.8.4` to export a snapshot and `pnpm add yauzl@^3.4.0` to restore or read a ZIP.

```python
await session.vfs.write_file("/workspace/main.py", "print(6 * 7)")
result = await session.run_file("/workspace/main.py")
if result.exit_code:
    raise RuntimeError(result.stderr)
data = await session.snapshot("/workspace")
```

```ts
await session.vfs.writeFile("/workspace/main.mts", "const n: number = 6; console.log(n * 7)")
const result = await session.runFile("/workspace/main.mts")
if (result.exitCode) throw Error(result.stderr)
const data = await session.snapshot("/workspace")
```

[File execution](https://bestlyg.github.io/best/concepts/execution) selects an enabled runtime by extension and passes the actual filename to the interpreter. Cube, E2B, SSH MicroVM and AgentENV [verify or upload their SDK execution module](https://bestlyg.github.io/best/concepts/protocol#guest-setup) when opening an instance. The guest still needs Bash, Bubblewrap and the selected interpreters. The host can save the ZIP and call `await nextSession.restore(data)` in a fresh session, including one using another backend or SDK. [Snapshot and restore](https://bestlyg.github.io/best/concepts/archive) share the script queue. Replacement requires explicit opt-in and may delete visible files. Inline script calls do not save source files.

For optional [OpenDAL storage](https://bestlyg.github.io/best/volumes/opendal), install `uv add 'best-sandbox[opendal]'` or `pnpm add best-sandbox opendal@^0.50.0` on the host. OpenDAL volumes default to read-only. Request only the conditional writes supported by your storage service.

## Isolation keys and session IDs

The host chooses an optional [isolation key](https://bestlyg.github.io/best/concepts/identity). Each Sandbox gets a random key by default. Use `Sandbox.create(identity="build")` in Python or `Sandbox.create({ identity: "build" })` in TypeScript for a stable key. When idle retention is enabled, E2B and Cube reuse a VM only within the same backend and matching identity key and version.

Pass `session_id` or `sessionId` to `spawn` to group related runs. The execution ID distinguishes runs within that group. To keep files across sessions, reuse the same authorized volume or [restore a snapshot](https://bestlyg.github.io/best/concepts/archive). To try the current source before publication, use the [workspace instructions](#development).

## TypeScript and JavaScript execution

In 0.11.4, select the execution entry points in trusted code. Python defaults to `["bash", "python"]`. Node defaults to `["bash", "ts"]` and can run both without Python. Pass an explicit list to replace these defaults. For example, `await session.ts("const n: number = 21; console.log(n * 2)")` uses Node's built-in type stripping without type checking. Use erasable TypeScript syntax and explicit extensions in local imports. To run Node.js ES modules, include `"js"` and provide Node on the execution machine or in the container image. Use the [local build](#development) to try this before publication.

```python
box = Sandbox.create(runtimes=["bash", "python", "js"])
try:
    async with box.spawn() as session:
        result = await session.js("console.log(await Promise.resolve(42))")
        if result.exit_code:
            raise RuntimeError(result.stderr)
        print(result.stdout.strip())
finally:
    await box.close()
```

```ts
const box = Sandbox.create({ runtimes: ["bash", "python", "js"] })
const session = await box.spawn()
try {
  const result = await session.run("js", "console.log(await Promise.resolve(42))")
  if (result.exitCode) throw Error(result.stderr)
  console.log(result.stdout.trim())
} finally {
  await session.close()
  await box.close()
}
```

Both SDKs support `session.js(code)` and `session.run("js", code)`. The [script execution guide](https://bestlyg.github.io/best/concepts/execution#javascript) covers all four languages, module imports, host commands and file exchange. The runtime list controls which SDK execution methods are available. It never changes the model’s tools. To restrict which other programs a script can start, enforce that policy in the execution environment.

## Environment variables

Set `[sandbox.env]` in trusted TOML or pass `env` to `Sandbox.create`, `spawn` or a single `bash`, `python`, `ts`, `js` or `run` call. Later layers override matching names. For example, use `await session.bash('echo "$LABEL"', env={"LABEL": "sample"})` in Python or `await session.bash('echo "$LABEL"', { env: { LABEL: "sample" } })` in TypeScript.

## Typed host commands

A script can run `quote --quantity 2` and read `{"total":42}` from stdout. Declare an input model, an output model and a handler for each [Command](https://bestlyg.github.io/best/plugins/command). Python uses `argparse` and Pydantic v2. Node uses `node:util.parseArgs` and Zod 4. The SDK derives named options from the input model and validates both sides of the call. The handler receives the session scope and parsed input. Invalid input exits with status 2 before the handler runs. Handler or output failures exit with status 1.

Use `result_mode="streams"` in Python or `resultMode: "streams"` in TypeScript to return separate stdout, stderr and exit status. Both streams share a 1 MiB budget by default. Set `stderr_bytes` or `stderrBytes` in the sandbox limits for separate budgets. With `file_output` or `fileOutput`, a successful command can also write up to 8 MiB of UTF-8 text to a guest file. The next command in the same shell can read it immediately. A failed command leaves the existing file intact.

The [Python example](https://github.com/bestlyg/best/tree/main/packages/sandbox/examples/typed-command-py) and [TypeScript example](https://github.com/bestlyg/best/tree/main/packages/sandbox/examples/typed-command-ts) include both accepted and rejected orders. In applications that import the validation library directly, declare it with `uv add 'pydantic>=2.11,<3'` or `pnpm add zod@^4`.

A registered Command reads the effective call values from `scope.env`. Host services see session defaults. Changes made by a script remain local to its process and children. Inject only non-secret strings. See the [environment guide](https://bestlyg.github.io/best/concepts/environment) for reserved names and examples.

## Run existing agent tools in the sandbox

Keep your application's tool names, argument schemas, approval checks and result format. BestSandbox leaves the model's tool list and system prompt untouched. To run an existing `bash(command)` tool in the sandbox, replace its local process call with a function bound to the current session. These examples assume an open session.

```python
execute = session.bind_runtime("bash", timeout=10, max_output_bytes=8192)

async def bash(command: str) -> str:
    result = await execute(command)
    if result.exit_code:
        raise RuntimeError(result.stderr or f"Exit {result.exit_code}")
    return result.stdout
```

```ts
const execute = session.bindRuntime("bash", { timeout: 10, maxOutputBytes: 8192 })

async function bash({ command }: { command: string }) {
  const result = await execute(command)
  if (result.exitCode) throw Error(result.stderr || "Exit " + result.exitCode)
  return result.stdout
}
```

The host chooses one enabled runtime and sets the budget (30 seconds and 65,536 output bytes by default). Pass a unique call ID and cancellation context from the framework when available. Bound functions expire with the session. Never fall back to a host shell after a failure. Other tools continue to use their own handlers.

Install framework dependencies in the application. See the runnable [LangChain](https://bestlyg.github.io/best/agents/langchain), [DeepSeek Harness](https://bestlyg.github.io/best/agents/dsh) and [Pi Agent](https://bestlyg.github.io/best/agents/piagent) examples.

## Extensions

Select a backend for local execution, Docker, E2B, Cube, an existing Linux VM over SSH, or AgentENV. Implement a custom execution handle to integrate another platform. Services stay on the host. Commands expose explicit callbacks to scripts. Volumes accept individual capabilities. See [extension examples](https://bestlyg.github.io/best/extensions).

Use `diagnose_backend(backend)` from `best_sandbox.backends` or `diagnoseBackend(backend)` from `best-sandbox/backend` to [check host prerequisites](https://bestlyg.github.io/best/backends#diagnostics) without starting a job. The report separates detected and missing dependencies from permissions, guest requirements and services that need a live check.

### Lifecycle plugins

Use `plugins` to combine JSON logging and per-execution metrics. The SDK calls each plugin in declaration order. Its general event hook runs before the matching lifecycle hook. Hooks are synchronous and receive read-only metadata without scripts, environment variables or output. An exception in one hook does not stop the others.

```python
import logging
from best_sandbox import Sandbox, SandboxPlugin, logger_plugin

logging.basicConfig(level=logging.INFO)
box = Sandbox.create(plugins=[
    logger_plugin(logging.getLogger("sandbox")),
    SandboxPlugin(on_execution_end=lambda e: print(e.status, e.elapsed_ms)),
])
```

```ts
import { Sandbox, loggerPlugin } from "best-sandbox"

const box = Sandbox.create({
  plugins: [
    loggerPlugin(console),
    { onExecutionEnd(event) { console.log(event.status, event.elapsedMs) } },
  ],
})
```

See the [plugin guide](https://bestlyg.github.io/best/plugins/plugin) and [optional RxPY and RxJS examples](https://bestlyg.github.io/best/plugins/reactive). Neither SDK depends on a reactive library.

## Pi Coding Agent

The [local Pi extension](https://bestlyg.github.io/best/agents/pi) connects file tools and Bash to a versioned private workspace. From the Best checkout, run `pnpm run build:pi` and `pnpm run pi` with Node.js 24. Verify `/best-workspace status` before using tools. The host project is not automatically mounted.

## DeepSeek Harness Web

The [DSH plugin](https://bestlyg.github.io/best/agents/dsh-native) supports DSH 0.3.0-alpha.1 and 0.3.0-rc.1 through 0.3.0-rc.4 with Node.js `^24.22.3 || >=26.13.1`. With DSH installed, run `pnpm run pack:dsh` and `pnpm run install:dsh` from this checkout after installing workspace dependencies. Start the new Web profile with `dsh --profile best-sandbox`. Manage plugins in the DSH sidebar. The agent's `plugin_manager` requires the local DSH host and DSH permissions.

## Development

Start with the [contributor guide](https://bestlyg.github.io/best/development) for a worked example of changing both SDKs. [AGENTS.md](https://github.com/bestlyg/best/blob/main/AGENTS.md) maps source files to tests and explains how to resume work in this repository. For applications using the SDK, see [llms.txt](https://bestlyg.github.io/best/sandbox/llms.txt).

The [Python](https://github.com/bestlyg/best/tree/main/packages/sandbox/examples/bridge-py) and [TypeScript](https://github.com/bestlyg/best/tree/main/packages/sandbox/examples/bridge-ts) bridge examples simulate a job service without running a shell. Run commands from the repository root. The uv workspace uses Python 3.12 by default. Its development group installs the local SDK with the cloud, HTTP, OpenDAL, fsspec and telemetry integrations. The pnpm workspace uses Node 24 in CI and pins pnpm in `package.json`. The [example projects](https://github.com/bestlyg/best/tree/main/packages/sandbox/examples) declare their own dependencies and use the local SDKs.

```sh
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
uv run --locked pytest -q
pnpm run test
pnpm run examples
```

Run a single example from its own directory. Each command block starts at the repository root. The TypeScript start script builds the local SDK automatically.

```sh
cd packages/sandbox/examples/quickstart-py
uv run --locked python main.py
```

```sh
cd packages/sandbox/examples/quickstart-ts
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

To use the local Python SDK from another uv project, run `uv add --editable /absolute/path/to/best-sandbox/python`. Python ships a platform-independent wheel. Node ships ESM and type declarations. The TypeScript SDK uses the optional `koffi` module for FUSE and native Windows bindings. Linux guests need Python 3.11+ for the Python SDK or Node 22.19+ for the TypeScript SDK, even for Bash. To enable live Node FUSE mounts in a remote VM, install `koffi` in a directory visible to the deployed module. See [backend execution](https://bestlyg.github.io/best/concepts/protocol).

```sh
uv build --package best-vfs --out-dir dist
uv build --package best-sandbox --out-dir dist
pnpm run pack:ts
uv run --no-project python scripts/check_packages.py dist/*.whl dist/*.tar.gz dist/*.tgz
```

All inline synchronized inputs together are capped at 32 MiB per execution. Lower the limit with `sync_input_bytes` or `syncInputBytes`. Providers can expose execution-scoped readers and batch metadata queries. Run the [extension contract checks](https://bestlyg.github.io/best/testing#extension-contracts) from `best_sandbox.testing` or `best-sandbox/testing` on disposable instances.

Run `pnpm run deps:check` to validate the direct dependencies of the SDKs, development tools and examples against the [reviewed inventory](https://github.com/bestlyg/best/blob/main/scripts/dependencies.toml).

Use `pnpm run docs:dev` for live preview, `pnpm run docs:api` to refresh API definitions after SDK changes, and `pnpm run docs:build` to verify declarations and generate the site. Open the offline ZIP with `python3 dist/best-docs.zip`. Run `pnpm run docs:test` with Chrome installed. The [testing guide](https://bestlyg.github.io/best/testing) covers host requirements, protocol fixtures and optional real backend tests.

This is an early release. Local implementations constrain filesystem and network access. They do not provide VM-level protection, hard quotas across every backend, or transactional multi-file updates. Review [SECURITY.md](https://github.com/bestlyg/best/blob/main/packages/sandbox/SECURITY.md).
