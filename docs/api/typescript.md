---
outline: 2
pageClass: api-reference
---

# TypeScript API 参考

`best-sandbox 0.3.0` · Node.js 22.19 及以上 · ESM · [Python API](./python) · [符号索引](#符号索引) · [运行完整示例](../guide#生成一份报告)

用 `pnpm add /path/to/dist/best-sandbox-0.3.0.tgz` [安装本地压缩包](../release#使用本地发行包)。类、常量和函数使用普通导入，接口与类型别名使用 `import type`。下例只调用宿主文件 API，无需启动计算实例。

```ts
import { Sandbox, type SandboxOptions } from "best-sandbox"

const options: SandboxOptions = { identity: "reader" }
const box = Sandbox.create(options)
try {
  const session = await box.spawn()
  try {
    await session.writeFile("/workspace/message", "hello")
    console.log(await session.readFile("/workspace/message"))
  } finally { await session.close() }
} finally { await box.close() }
```

本页按 npm 包的 `exports` 整理根入口与三个框架子路径。定义取自编译产物 `.d.mts`，保留泛型、公开成员和原始 JSDoc。代码中的 `declare` 描述类型契约。部分签名使用包内的[辅助声明](#签名依赖)，这些名称无法从公开入口导入。

## 符号索引

- **入口与会话**　[Sandbox](#sandbox) · [SandboxOptions](#sandboxoptions) · [SpawnOptions](#spawnoptions) · [SandboxSession](#sandboxsession) · [SandboxResult](#sandboxresult)
- **脚本运行时**　[BashRuntime](#bashruntime) · [PythonRuntime](#pythonruntime) · [NodeRuntime](#noderuntime) · [RuntimeKind](#runtimekind)
- **身份与上下文**　[SandboxIdentity](#sandboxidentity) · [SandboxStorage](#sandboxstorage) · [SessionScope](#sessionscope) · [id](#id) · [valid](#valid)
- **配置与权限**　[SandboxConfig](#sandboxconfig) · [Policy](#policy) · [SandboxPermissions](#sandboxpermissions)
- **宿主接口**　[Command](#command) · [CommandResult](#commandresult) · [Services](#services) · [Observer](#observer) · [Logger](#logger)
- **卷与文件**　[Mount](#mount) · [Volume](#volume) · [VolumeCapabilities](#volumecapabilities) · [Capability](#capability) · [Options](#options) · [FileStat](#filestat) · [ReadOptions](#readoptions) · [CommitOptions](#commitoptions) · [MemoryVolume](#memoryvolume) · [DirectoryVolume](#directoryvolume) · [HttpVolume](#httpvolume) · [MissingFile](#missingfile) · [limit](#limit) · [check](#check) · [digest](#digest)
- **运行协议**　[Tree](#tree) · [Frame](#frame) · [Reply](#reply) · [Dispatch](#dispatch) · [Execution](#execution)
- **执行后端**　[SandboxBackend](#sandboxbackend) · [localBackend](#localbackend) · [LocalOptions](#localoptions) · [MacOSSandboxBackend](#macossandboxbackend) · [LinuxSandboxBackend](#linuxsandboxbackend) · [DockerSandboxBackend](#dockersandboxbackend) · [MicroVMBackend](#microvmbackend) · [AgentEnvBackend](#agentenvbackend) · [CloudOptions](#cloudoptions) · [CloudVM](#cloudvm) · [E2BSandboxBackend](#e2bsandboxbackend) · [CubeSandboxBackend](#cubesandboxbackend) · [CustomBackend](#custombackend)
- **LangChain**　[sandboxMiddleware](#langchain-sandboxmiddleware) · [sandboxTools](#langchain-sandboxtools)
- **DeepSeek Harness**　[sandboxPlugin](#dsh-sandboxplugin) · [registerSandboxTools](#dsh-registersandboxtools) · [sandboxTools](#dsh-sandboxtools)
- **Pi Agent**　[attachSandboxTools](#piagent-attachsandboxtools) · [sandboxTools](#piagent-sandboxtools)
- **签名依赖**　[Shared](#shared) · [RunOptions](#runoptions) · [Table](#table) · [Local](#local) · [CubeOptions](#cubeoptions) · [Runner](#runner) · [ToolOptions](#tooloptions) · [parameters](#parameters)

## 入口与会话

### Sandbox {#sandbox}

`create` 和 `spawn` 都接受 [`env`](../concepts/environment) 字符串映射。配置文件中的默认值可被 Sandbox、会话和单次执行按名称依次覆盖。`box.env` 保存当前 Sandbox 的只读默认值。

一组共享配置和一个隔离键对应一个 [Sandbox](../concepts/sandbox)。先调用 `Sandbox.create` 注册能力，再用 `spawn` 打开会话。`list` 和 `get` 返回元数据快照，使用会话对象操作文件。先关闭所有会话，最后关闭 Sandbox，释放后端保留的实例。 `get` 找不到会话时返回 `undefined`。构造器为私有，支持 `await using` 自动释放。

<!-- api:Sandbox -->

类 · `import { Sandbox } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L88)

```ts
/** Own the backend and shared capabilities for one identity. Close after all sessions have ended. */
export declare class Sandbox<T extends Services = Services> {
  readonly identity: Required<SandboxIdentity>;
  readonly env: Readonly<Record<string, string>>;
  readonly backend: SandboxBackend;
  readonly runtimes: readonly RuntimeKind[];
  private constructor();
  /** Configure shared defaults without starting a worker or allocating a virtual machine. */
  static create<T extends Services = {}>(
    options?: SandboxOptions<T>,
  ): Sandbox<T>;
  /** Open a private session with additional mounts and restrictions. Compute starts on the first command by default. */
  spawn<U extends Services = {}>(
    opts?: SpawnOptions<U>,
  ): Promise<SandboxSession<T & U>>;
  /** Return metadata for the currently open sessions. */
  list(): {
    sandboxId: string;
    instanceId: string | undefined;
    mounts: string[];
    executions: {
      [k: string]: string;
    };
  }[];
  /** Inspect one active session by its sandbox ID. */
  get(sandboxId: string):
    | {
        sandboxId: string;
        instanceId: string | undefined;
        mounts: string[];
        executions: {
          [k: string]: string;
        };
      }
    | undefined;
  /** Release retained backend resources after all session handles have been closed. */
  close(): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}
```

<!-- /api -->

### SandboxOptions {#sandboxoptions}

`Sandbox.create` 的参数。`T` 表示[宿主服务](../plugins/service)注册表。共享的挂载、命令、服务和权限来自 [Shared](#shared)。`observer`、`plugins` 与 `logger` 只负责观测。

<!-- api:SandboxOptions -->

类型 · `import type { SandboxOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L50)

```ts
/** Trusted identity, shared mounts and instrumentation for one isolation key. */
export type SandboxOptions<T extends Services = Services> = Shared<T> & {
  /** Ordered SDK entry points. Defaults to Bash and Python. */
  runtimes?: readonly (
    RuntimeKind | BashRuntime | PythonRuntime | NodeRuntime
  )[];
  backend?: SandboxBackend;
  identity?: SandboxIdentity | string;
  observer?: Observer;
  logger?: Logger;
  plugins?: Observer[];
};
```

<!-- /api -->

### SpawnOptions {#spawnoptions}

`spawn` 的会话级选项。默认随机生成逻辑会话编号和执行编号。`deferCompute` 默认开启，设为 `false` 会在打开会话时分配计算资源。本次会话可追加挂载、命令和服务，并收紧权限。

<!-- api:SpawnOptions -->

类型 · `import type { SpawnOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L62)

```ts
/** Additional capabilities and restrictions scoped to a single execution session. */
export type SpawnOptions<T extends Services = Services> = Shared<T> & {
  /** Group storage across runs. Each spawn still opens a fresh handle and default workspace. */
  sessionId?: string;
  executionId?: string;
  deferCompute?: boolean;
};
```

<!-- /api -->

### SandboxSession {#sandboxsession}

通过 `await box.spawn()` 获得[会话](../concepts/session)。同一会话中的脚本排队运行，文件和服务直接由宿主处理。

| 成员 | 传参与行为 |
|---|---|
| `scope`、`sandboxId`、`instanceId` | 读取任务上下文。首次计算前实例 ID 通常为 `undefined` |
| `start`、`inspect` | 显式打开句柄，或同步读取挂载和执行状态快照 |
| `bash`、`python`、`js`、`run` | `run` 的首个参数为运行时标识。其余参数均为代码和 [RunOptions](#runoptions)，返回 `Promise<SandboxResult>`。检查退出码后再读取产物 |
| `listDir`、`readFile`、`download` | 列举直接子项、读取 UTF-8 文本或字节。路径使用 `/workspace/file.txt` |
| `upload`、`writeFile` | 写入字节或文本并返回新版本。`writeFile` 的 `opts` 虽声明为 `{}`，会透传 `{ exclusive: true }` 给 `upload`，仅允许新建 |
| `mkdir`、`rename`、`remove` | 创建目录、同卷移动、删除文件。移除空目录传 `remove(path, true)` |
| `call`、`archive` | 调用已注册服务，或返回工作区 ZIP 字节 |
| `cancel`、`close` | 按 ID 请求[取消](../concepts/cancellation)并同步返回布尔值，仍需等待原任务结束。`close` 异步释放整个会话 |

<!-- api:SandboxSession -->

类 · `import { SandboxSession } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L184)

```ts
/** A private workspace and a serial queue of executions. Host file and service calls can run independently. */
export declare class SandboxSession<T extends Services = Services> {
  readonly scope: SessionScope;
  readonly runtimes: readonly RuntimeKind[];
  constructor(
    scope: SessionScope,
    backend: SandboxBackend,
    mounts: Mount[],
    handlers: Map<string, Command["handler"]>,
    services: T,
    emit: (op: string, fields?: Record<string, unknown>) => void,
    runtimes?: readonly RuntimeKind[],
  );
  get sandboxId(): string;
  get instanceId(): string | undefined;
  /** Return execution states and mount names without exposing script text or file data. */
  inspect(): {
    sandboxId: string;
    instanceId: string | undefined;
    mounts: string[];
    executions: {
      [k: string]: string;
    };
  };
  start(signal?: AbortSignal): Promise<Execution>;
  /** List the visible children of a logical directory, excluding denied paths. */
  listDir(path: string): Promise<string[]>;
  /** Read a logical file as bytes, rejecting content above the supplied byte limit. */
  download(
    path: string,
    maxBytes?: number,
  ): Promise<Uint8Array<ArrayBufferLike>>;
  /** Decode a logical file as UTF-8. */
  readFile(path: string): Promise<string>;
  /** Conditionally replace a file or create it. Exclusive mode always requests a new file. */
  upload(
    path: string,
    data: Uint8Array,
    {
      exclusive,
    }?: {
      exclusive?: boolean | undefined;
    },
  ): Promise<string>;
  /** Encode text as UTF-8 and apply the same version checks as a binary upload. */
  writeFile(path: string, text: string, opts?: {}): Promise<string>;
  mkdir(path: string): Promise<void>;
  remove(path: string, directory?: boolean): Promise<void>;
  /** Move an entry within a single volume after checking both paths. */
  rename(path: string, to: string): Promise<void>;
  /** Invoke a trusted host service without booting compute or registering a shell command. */
  call<K extends keyof T>(
    name: K,
    input: Parameters<T[K]>[1],
  ): Promise<Awaited<ReturnType<T[K]>>>;
  /** Build an in-memory ZIP of the visible workspace. */
  archive(): Promise<Uint8Array<ArrayBuffer>>;
  /** Serialize commands per session. The execution timeout excludes time spent waiting in the queue. */
  run(
    kind: RuntimeKind,
    code: string,
    opts?: RunOptions,
  ): Promise<SandboxResult>;
  /** Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves. */
  bash(code: string, opts?: RunOptions): Promise<SandboxResult>;
  /** Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not. */
  python(code: string, opts?: RunOptions): Promise<SandboxResult>;
  /** Run a fresh Node.js ES module. Enable js in Sandbox.create before use. */
  js(code: string, opts?: RunOptions): Promise<SandboxResult>;
  /** Request cancellation by call ID. Return false when that call is no longer pending. */
  cancel(id: string): boolean;
  /** Cancel queued and running work, then release the execution handle. */
  close(): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}
```

<!-- /api -->

### SandboxResult {#sandboxresult}

在 [CommandResult](#commandresult) 的三个必填字段上增加超时标志和调用 ID。脚本退出非零时仍可能正常返回，通信或回写错误会拒绝 Promise。

<!-- api:SandboxResult -->

类型 · `import type { SandboxResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L46)

```ts
/** Execution output with the session-local call ID and a separate timeout flag. */
export type SandboxResult = Required<CommandResult> & {
  timedOut: boolean;
  callId: string;
};
```

<!-- /api -->

## 脚本运行时

`Sandbox.create` 的 `runtimes` 选项接受内置对象或字符串标识。列表至少包含一项，每种语言只能出现一次。`box.runtimes` 和 `session.runtimes` 以只读形式给出选定的名称。`run` 会在入队前拒绝未启用的运行时，框架工具按同一份列表注册。实际的解释器由执行端提供。

### BashRuntime {#bashruntime}

启用 `bash`，以非交互方式执行脚本。等价于在 `runtimes` 列表中写 `"bash"`。

<!-- api:BashRuntime -->

类 · `import { BashRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L2)

```ts
/** Select non-interactive Bash without profile or rc files. */
export declare class BashRuntime {
  readonly kind = "bash";
}
```

<!-- /api -->

### PythonRuntime {#pythonruntime}

启用 `python`。每次调用启动独立的 Python 3 解释器。默认与 Bash 一同启用。

<!-- api:PythonRuntime -->

类 · `import { PythonRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L6)

```ts
/** Select a fresh, isolated Python 3 interpreter. */
export declare class PythonRuntime {
  readonly kind = "python";
}
```

<!-- /api -->

### NodeRuntime {#noderuntime}

启用 `js`。通过 `s.js(code)` 或 `s.run("js", code)` 执行 [Node.js ES 模块](../concepts/javascript)，支持顶层 `await`。执行环境需要提供 Node.js。

<!-- api:NodeRuntime -->

类 · `import { NodeRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L10)

```ts
/** Select JavaScript as a Node.js ES module with top-level await. */
export declare class NodeRuntime {
  readonly kind = "js";
}
```

<!-- /api -->

### RuntimeKind {#runtimekind}

统一执行入口 `session.run(kind, code, options)` 接受的语言标识，也是 `session.runtimes` 中的元素类型。

<!-- api:RuntimeKind -->

类型 · `import type { RuntimeKind } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L14)

```ts
/** Built-in runtime identifiers accepted by session.run and trusted configuration. */
export type RuntimeKind = (
  BashRuntime | PythonRuntime | NodeRuntime
)["kind"];
```

<!-- /api -->

## 身份与上下文

### SandboxIdentity {#sandboxidentity}

宿主用[隔离键](../concepts/identity)和版本划分存储与空闲实例的复用范围。创建 Sandbox 时可以传入非空白字符串或 `SandboxIdentity`，也可以省略以生成随机键。`version` 默认为 1，必须是正的安全整数。

<!-- api:SandboxIdentity -->

类型 · `import type { SandboxIdentity } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/identity.mts#L2)

```ts
/** Host-defined isolation key. Increment version to start a new storage and idle VM namespace. */
export type SandboxIdentity = Readonly<{
  key: string;
  version?: number;
}>;
```

<!-- /api -->

### SandboxStorage {#sandboxstorage}

生成跨语言一致的 [SHA-256 存储键](../concepts/storage)。`root` 与 `shared` 取决于隔离键和版本，`session` 与 `workspace` 再按逻辑会话分组，`snapshots` 进一步区分每次执行。保存与恢复由应用实现。

<!-- api:SandboxStorage -->

类 · `import { SandboxStorage } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L8)

```ts
/** Derive portable storage keys. A session ID groups workspaces across runs without persisting files. */
export declare class SandboxStorage {
  readonly root: string;
  readonly session: string;
  readonly shared: string;
  readonly workspace: string;
  readonly snapshots: string;
  constructor(
    identity: SandboxIdentity | string,
    sessionId: string,
    executionId: string,
  );
}
```

<!-- /api -->

### SessionScope {#sessionscope}

[环境变量](../concepts/environment)通过只读的 `scope.env` 提供。命令回调读取当前调用的有效值，宿主服务读取会话默认值。脚本内的 `export` 不会回写宿主。

传给宿主回调和后端的[上下文](../concepts/scope)。`identity` 提供隔离键与版本，`storage` 提供存储键，`permissions` 提供本次有效策略。逻辑会话编号可跨运行复用，每次打开都会生成新的 `sandboxId`。

<!-- api:SessionScope -->

类型 · `import type { SessionScope } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L29)

```ts
/** Per-session identity, storage keys and effective policy passed to trusted callbacks. */
export type SessionScope = Readonly<{
  identity: Required<SandboxIdentity>;
  /** Trusted call variables in commands and session defaults in services. */
  env: Readonly<Record<string, string>>;
  sessionId: string;
  executionId: string;
  storage: SandboxStorage;
  permissions: SandboxPermissions;
  sandboxId: string;
}>;
```

<!-- /api -->

### id {#id}

生成去掉短横线的随机 UUID 字符串。此常量的值是函数，调用 `id()` 可以生成新的标识。

<!-- api:id -->

常量 · `import { id } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L5)

```ts
export declare const id: () => string;
```

<!-- /api -->

### valid {#valid}

校验非空白 Unicode 字符串，拒绝孤立的代理码点。返回原始值，不移除两侧空白。只能做格式检查，身份认证应由应用负责。

<!-- api:valid -->

函数 · `import { valid } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/identity.mts#L8)

```ts
/** Validate a nonblank Unicode identifier, preserving its exact spelling. */
export declare function valid(s: string): string;
```

<!-- /api -->

## 配置与权限

### SandboxConfig {#sandboxconfig}

用 `await SandboxConfig.fromFiles(...)` 读取分层 [TOML](../configuration)。`permissions` 同步返回最终策略。`backend` 异步构造后端，`create` 异步构造带策略上限的 Sandbox。构造器的字典类型见 [Table](#table)。

<!-- api:SandboxConfig -->

类 · `import { SandboxConfig } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/config.mts#L48)

```ts
/** Load trusted TOML layers and intersect the selected permission profile with administrator limits. */
export declare class SandboxConfig {
  constructor(data: Table, requirements?: Table);
  permissions(profile?: string | undefined): SandboxPermissions;
  static fromFiles(
    paths: string[],
    options?: {
      requirements?: string;
    },
  ): Promise<SandboxConfig>;
  static fromFile(
    path: string,
    options?: {
      requirements?: string;
    },
  ): Promise<SandboxConfig>;
  backend(): Promise<SandboxBackend>;
  create<T extends Services = {}>(
    options?: Omit<SandboxOptions<T>, "backend" | "permissions"> & {
      profile?: string;
    },
  ): Promise<Sandbox<T>>;
}
```

<!-- /api -->

### Policy {#policy}

`denyRead` 与 `denyWrite` 使用逻辑绝对路径。`allowedDomains` 仅与 `network: "allowlist"` 配合，要求域名列表非空。

<!-- api:Policy -->

类型 · `import type { Policy } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/policy.mts#L2)

```ts
export type Policy = {
  denyRead?: string[];
  denyWrite?: string[];
  network?: "deny" | "allow" | "allowlist";
  allowedDomains?: string[];
};
```

<!-- /api -->

### SandboxPermissions {#sandboxpermissions}

[权限策略](../concepts/permissions)按路径段匹配。`denies` 可检查读或写，拒绝读取也禁止写入。`intersect` 返回收紧后的策略。内置后端只接受最终网络策略为 `deny` 的任务。

<!-- api:SandboxPermissions -->

类 · `import { SandboxPermissions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/policy.mts#L9)

```ts
/** Deny paths by path segment. A denied read also prevents changes at that path. */
export declare class SandboxPermissions {
  readonly denyRead: string[];
  readonly denyWrite: string[];
  readonly network: NonNullable<Policy["network"]>;
  readonly allowedDomains: string[];
  constructor(options?: Policy);
  intersect(policy?: Policy): SandboxPermissions;
  denies(path: string, write?: boolean): boolean;
}
```

<!-- /api -->

## 宿主接口

### Command {#command}

在脚本中按名称调用[宿主命令](../plugins/command)。处理器接收当前 Scope 与字符串参数列表，可返回文本或 `CommandResult`，也可以异步完成。命令使用宿主权限，处理器应检查参数与访问权。

<!-- api:Command -->

类 · `import { Command } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L51)

```ts
/** Expose a named host callback to scripts. Treat every argument as untrusted input. */
export declare class Command {
  readonly name: string;
  readonly handler: (
    scope: SessionScope,
    args: readonly string[],
  ) => string | CommandResult | Promise<string | CommandResult>;
  constructor(
    name: string,
    handler: (
      scope: SessionScope,
      args: readonly string[],
    ) => string | CommandResult | Promise<string | CommandResult>,
  );
}
```

<!-- /api -->

### CommandResult {#commandresult}

字符串输出是必填项。处理器返回对象时至少提供 `stdout`，没有输出时传空字符串。`stderr` 和 `exitCode` 可以省略。

<!-- api:CommandResult -->

类型 · `import type { CommandResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L40)

```ts
/** Output of a host command. A nonzero exit status indicates a command failure. */
export type CommandResult = {
  stdout: string;
  stderr?: string;
  exitCode?: number;
};
```

<!-- /api -->

### Services {#services}

按名称组织服务回调。`session.call` 从泛型注册表推断输入和返回类型，调用者传入的数据仍需运行时校验。服务只在宿主执行。

<!-- api:Services -->

类型 · `import type { Services } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L70)

```ts
/** Host-only functions callable through the session API. Script access requires an explicit Command. */
export type Services = Record<
  string,
  (scope: SessionScope, input: any) => any
>;
```

<!-- /api -->

### Observer {#observer}

用 `record` 同步接收[生命周期事件](../plugins/observer)。`execution.start` 在入队时产生，`execution.end` 带有 `status` 和包括排队时间的 `elapsedMs`。多个观察者可放入 `plugins`。

<!-- api:Observer -->

接口 · `import type { Observer } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L109)

```ts
/** Receive lifecycle metadata synchronously. Enqueue slow telemetry outside the execution path. */
export interface Observer {
  record(event: Readonly<Record<string, unknown>>): void;
}
```

<!-- /api -->

### Logger {#logger}

`info` 接收包含事件元数据的 JSON 文本。与 [Observer](../plugins/observer) 不同，日志器接收序列化后的字符串。建议交给有容量限制的队列处理慢速写入。

<!-- api:Logger -->

接口 · `import type { Logger } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L113)

```ts
/** Accept a JSON event string. Do not put secrets in application-supplied IDs. */
export interface Logger {
  info(message: string): void;
}
```

<!-- /api -->

## 卷与文件

`Volume` 的路径相对于挂载根目录。`SandboxSession` 的路径是含挂载名的逻辑绝对路径。

### Mount {#mount}

把 [Volume](../volumes/volume) 绑定到唯一的逻辑顶层路径。`target` 例如 `/input`，`source` 是宿主卷。`writable` 只说明卷具备某种修改能力，会话策略仍会进一步限制访问。`/workspace` 只能在 `spawn` 时指定。

<!-- api:Mount -->

类 · `import { Mount } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L110)

```ts
/** Attach a volume at a single absolute top-level path. Bind the private workspace at spawn time. */
export declare class Mount {
  readonly target: string;
  readonly source: Volume;
  constructor(target: string, source: Volume);
  get writable(): boolean;
}
```

<!-- /api -->

### Volume {#volume}

[自定义卷](../volumes/custom)实现相对路径的列举与字节读取。根目录用空字符串表示，子目录名称带尾斜线。默认元数据和范围读取会先读完整文件。写操作默认拒绝，开放写入时同时实现版本校验与对应的能力标记。

| 操作 | 卷实现应遵守的约定 |
|---|---|
| `listDir`、`read` | 只列直接子项，文件内容按字节返回，超出读取上限时报错 |
| `stat`、`readRange` | 返回 [FileStat](#filestat)，或从字节偏移量 `offset` 开始读取最多 `length` 字节 |
| `commit` | `version` 为 `null` 时仅允许新建，更新时先核对旧版本。提交成功返回新版本字符串 |
| `unlink`、`rename` | 移除文件，或在同一卷内更改路径 |
| `mkdir`、`rmdir` | 创建目录或移除空目录 |

<!-- api:Volume -->

类 · `import { Volume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L74)

```ts
/** Host-side file provider. Paths are relative, the root is empty and directory entries end in a slash. */
export declare abstract class Volume {
  capabilities: VolumeCapabilities;
  abstract listDir(path: string): Promise<string[]>;
  abstract read(path: string, options: ReadOptions): Promise<Uint8Array>;
  stat(path: string): Promise<FileStat>;
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
  /** Compare the supplied version before replacing data. A missing version requests creation only. */
  commit(
    path: string,
    content: Uint8Array,
    opts: CommitOptions,
  ): Promise<string>;
  unlink(path: string): Promise<void>;
  rename(source: string, target: string): Promise<void>;
  mkdir(path: string): Promise<void>;
  rmdir(path: string): Promise<void>;
}
```

<!-- /api -->

### VolumeCapabilities {#volumecapabilities}

声明卷允许的[八种操作](../volumes/capabilities)。默认只允许读和列目录。创建、覆盖、删除、改名及目录操作分别授权，允许覆盖已有文件不会自动允许创建。 `readOnly()` 与 `readWrite()` 是常用预设。

<!-- api:VolumeCapabilities -->

类 · `import { VolumeCapabilities } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L31)

```ts
/** Operations the volume permits before session restrictions. The default permits only reading and listing. */
export declare class VolumeCapabilities {
  readonly read: boolean;
  readonly listDir: boolean;
  readonly write: boolean;
  readonly create: boolean;
  readonly delete: boolean;
  readonly mkdir: boolean;
  readonly rmdir: boolean;
  readonly rename: boolean;
  constructor(options?: Partial<Record<Capability, boolean>>);
  static readOnly(): VolumeCapabilities;
  static readWrite(): VolumeCapabilities;
  get writable(): boolean;
}
```

<!-- /api -->

### Capability {#capability}

单项文件操作的字符串联合类型，构造 `VolumeCapabilities` 时用作选项键名。

<!-- api:Capability -->

类型 · `import type { Capability } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L21)

```ts
export type Capability =
  | "read"
  | "listDir"
  | "create"
  | "write"
  | "delete"
  | "rename"
  | "mkdir"
  | "rmdir";
```

<!-- /api -->

### Options {#options}

[内存卷](#memoryvolume)和[目录卷](#directoryvolume)共用的构造选项。要允许写入，在 `capabilities` 中显式指定。

<!-- api:Options -->

类型 · `import type { Options } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L128)

```ts
export type Options = {
  capabilities?: VolumeCapabilities;
};
```

<!-- /api -->

### FileStat {#filestat}

卷的元数据。目录标志区分目录和文件，`size` 以字节计，`version` 用于提交时检查内容是否已变化。未提供的值表示未知。

<!-- api:FileStat -->

类型 · `import type { FileStat } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L20)

```ts
/** Optional byte size and version token used for range reads and conditional updates. */
export type FileStat = {
  isDir?: boolean;
  size?: number;
  version?: string;
};
```

<!-- /api -->

### ReadOptions {#readoptions}

`maxBytes` 是单次读取允许的最大字节数。超出时读取失败，避免把截断内容作为完整文件返回。

<!-- api:ReadOptions -->

类型 · `import type { ReadOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L17)

```ts
export type ReadOptions = {
  maxBytes: number;
};
```

<!-- /api -->

### CommitOptions {#commitoptions}

`version` 为字符串时只更新该版本，传 `null` 时只允许新建。自定义卷应在数据源上原子检查版本。

<!-- api:CommitOptions -->

类型 · `import type { CommitOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L18)

```ts
export type CommitOptions = {
  version: string | null;
};
```

<!-- /api -->

### MemoryVolume {#memoryvolume}

以相对路径到内容的映射初始化[内存卷](../volumes/memory)，文本按 UTF-8 编码。默认只读。复用同一可写对象会共享后续修改。需要任务隔离时为每个会话创建新卷。

<!-- api:MemoryVolume -->

类 · `import { MemoryVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L130)

```ts
/** An in-memory file tree with content-based versions. Share an instance only within one trust domain. */
export declare class MemoryVolume extends Volume {
  constructor(files?: Record<string, string | Uint8Array>, opts?: Options);
  listDir(path: string): Promise<string[]>;
  read(
    path: string,
    { maxBytes }?: ReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
  commit(
    path: string,
    content: Uint8Array,
    { version }: CommitOptions,
  ): Promise<string>;
  unlink(path: string): Promise<void>;
  mkdir(path: string): Promise<void>;
  rmdir(path: string): Promise<void>;
  rename(source: string, target: string): Promise<void>;
}
```

<!-- /api -->

### DirectoryVolume {#directoryvolume}

把已存在的私有宿主目录映射成[目录卷](../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本通过同步视图访问，宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `import { DirectoryVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/directory.mts#L16)

```ts
/** Project a private host directory. Other processes must not replace its entries during execution. */
export declare class DirectoryVolume extends Volume {
  readonly root: string;
  constructor(root: string, opts?: Options);
  listDir(path: string): Promise<string[]>;
  read(
    path: string,
    { maxBytes }?: ReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
  commit(
    path: string,
    content: Uint8Array,
    { version }: CommitOptions,
  ): Promise<string>;
  mkdir(path: string): Promise<void>;
  rmdir(path: string): Promise<void>;
  unlink(path: string): Promise<void>;
  rename(source: string, target: string): Promise<void>;
}
```

<!-- /api -->

### HttpVolume {#httpvolume}

将固定 URL 映射为[只读远程文件](../volumes/http)。列目录从映射读取，下载由宿主发起，拒绝自动跳转。请求头会应用到该卷的所有地址，请只配置受信来源。

<!-- api:HttpVolume -->

类 · `import { HttpVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L217)

```ts
/** Read explicitly mapped URLs on the host without following redirects. Only use trusted endpoints. */
export declare class HttpVolume extends Volume {
  constructor(
    files: Record<string, string>,
    options?: {
      headers?: Record<string, string>;
    },
  );
  listDir(path: string): Promise<string[]>;
  read(
    path: string,
    { maxBytes }: ReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
}
```

<!-- /api -->

### MissingFile {#missingfile}

卷提供方用此错误标记文件或目录不存在。会话可据此切换到新建流程。权限不足、网络失败和版本冲突应保留各自的错误。

<!-- api:MissingFile -->

类 · `import { MissingFile } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L72)

```ts
export declare class MissingFile extends Error {}
```

<!-- /api -->

### limit {#limit}

数值为 `32 * 1024 * 1024`，即 33,554,432 字节。对应默认文件读取上限、上传上限和单卷同步容量。脚本输出默认限制为 1 MiB。

<!-- api:limit -->

常量 · `import { limit } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L1)

```ts
export declare const limit: number;
```

<!-- /api -->

### check {#check}

检查相对 POSIX 路径并原样返回。拒绝空段、`.`、`..`、反斜线和控制字符。

<!-- api:check -->

函数 · `import { check } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L2)

```ts
export declare function check(p: string): string;
```

<!-- /api -->

### digest {#digest}

对字节数组异步计算 SHA-256，返回 64 位小写十六进制字符串。

<!-- api:digest -->

函数 · `import { digest } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L11)

```ts
export declare function digest(data: Uint8Array): Promise<string>;
```

<!-- /api -->

## 运行协议

[Runner 协议](../concepts/protocol) 定义后端与宿主之间的请求、响应和回调。

### Tree {#tree}

卷内相对路径到内容的映射。文件用 Base64 表示，目录为 `null`。

<!-- api:Tree -->

类型 · `import type { Tree } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L71)

```ts
export type Tree = Record<string, string | null>;
```

<!-- /api -->

### Frame {#frame}

单次执行请求。`timeout` 以秒计，`maxOutput` 以字节计。`trees` 使用不带斜线的挂载名，`live` 指定实时访问的卷。

<!-- api:Frame -->

类型 · `import type { Frame } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L73)

```ts
/** JavaScript uses v2 so a v1 worker cannot interpret it as Bash. Trees contain Base64 files and null directories. */
export type Frame = (
  | {
      protocol: 1;
      kind: "bash" | "python";
    }
  | {
      protocol: 2;
      kind: "js";
    }
) & {
  /** Explicit guest overrides. Missing means no additional variables. */
  env?: Readonly<Record<string, string>>;
  code: string;
  timeout: number;
  maxOutput: number;
  commands: string[];
  trees: Record<string, Tree>;
  live: string[];
  writable: string[];
  denyWrite: string[];
};
```

<!-- /api -->

### Reply {#reply}

执行句柄直接返回的结果。同步模式下，只在成功时处理回写。若返回某个卷，必须包含它的完整最终视图。省略整个卷表示保持原样。

<!-- api:Reply -->

类型 · `import type { Reply } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L88)

```ts
/** A successful staged update returns a complete tree for each changed mount. */
export type Reply = Required<CommandResult> & {
  timedOut?: boolean;
  trees?: Record<string, Tree>;
};
```

<!-- /api -->

### Dispatch {#dispatch}

运行期间向宿主分派 `command` 或 `volume` 请求。返回值的实际结构取决于操作，调用者需检查响应或处理拒绝。

<!-- api:Dispatch -->

类型 · `import type { Dispatch } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L92)

```ts
export type Dispatch = (frame: Record<string, any>) => Promise<unknown>;
```

<!-- /api -->

### Execution {#execution}

一次成功打开的句柄。`run` 接收帧、回调和取消信号。`close` 应在资源释放后完成。

<!-- api:Execution -->

接口 · `import type { Execution } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L94)

```ts
/** One open handle. Observe cancellation and finish all owned work before resolving a run. */
export interface Execution {
  readonly instanceId?: string;
  run(
    frame: Frame,
    dispatch: Dispatch,
    signal: AbortSignal,
  ): Promise<Reply>;
  close(): Promise<void>;
}
```

<!-- /api -->

## 执行后端

将构造出的对象传给 `Sandbox.create({ backend })`。涉及云端实例时请核对服务配额和计费。

### SandboxBackend {#sandboxbackend}

[执行后端](../backends)根据会话作用域打开句柄。`open` 返回可执行 `run` 与 `close` 的对象，后端本身的 `close` 释放空闲资源。命令回调、网络和卷模式必须与实际隔离能力一致。

<!-- api:SandboxBackend -->

接口 · `import type { SandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L100)

```ts
/** Open a session-scoped execution handle and release any retained resources on close. */
export interface SandboxBackend {
  readonly name: string;
  readonly volumeMode?: "sync" | "fuse";
  readonly supportsCommands?: boolean;
  readonly supportsNetwork?: boolean;
  open(scope: SessionScope, signal: AbortSignal): Promise<Execution>;
  close?(): Promise<void>;
}
```

<!-- /api -->

### localBackend {#localbackend}

macOS 选择 Seatbelt，Linux 选择 Bubblewrap。Windows 需要提供 `image` 才能选择 Docker。

<!-- api:localBackend -->

函数 · `import { localBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L140)

```ts
/** Select the platform backend. Windows requires a preloaded container image. */
export declare function localBackend(
  options?: LocalOptions & {
    image?: string;
  },
): SandboxBackend;
```

<!-- /api -->

### LocalOptions {#localoptions}

可指定服务卷模式与执行共享运行时的 Python 解释器。构造器与继承成员见 [Local](#local)。

<!-- api:LocalOptions -->

类型 · `import type { LocalOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L80)

```ts
export type LocalOptions = {
  volumeMode?: "sync" | "fuse";
  python?: string;
};
```

<!-- /api -->

### MacOSSandboxBackend {#macossandboxbackend}

使用 [macOS Seatbelt](../backend/macos)，默认 `sync`。切换 `fuse` 后实时服务卷只支持读取。构造和打开方法继承自本地后端基类。

<!-- api:MacOSSandboxBackend -->

类 · `import { MacOSSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L113)

```ts
/** Use the macOS Seatbelt profile with staged files or read-only FUSE service volumes. */
export declare class MacOSSandboxBackend extends Local {
  readonly name = "macos";
}
```

<!-- /api -->

### LinuxSandboxBackend {#linuxsandboxbackend}

使用 [Bubblewrap](../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。工作区和物理目录始终同步。

<!-- api:LinuxSandboxBackend -->

类 · `import { LinuxSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L117)

```ts
/** Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged. */
export declare class LinuxSandboxBackend extends Local {
  readonly name = "linux";
  constructor(opts?: LocalOptions);
}
```

<!-- /api -->

### DockerSandboxBackend {#dockersandboxbackend}

使用已预拉取的[本地镜像](../backend/docker)。每次执行创建临时容器，只支持同步卷。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `import { DockerSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L124)

```ts
/** Use a preloaded local container image with no network or host command callbacks. */
export declare class DockerSandboxBackend extends Local {
  readonly image: string;
  readonly name = "docker";
  readonly supportsCommands = false;
  constructor(image: string, opts?: Pick<LocalOptions, "python">);
}
```

<!-- /api -->

### MicroVMBackend {#microvmbackend}

通过 [OpenSSH](../backend/microvm) 连接已配置的 Linux 来宾机。默认同步，支持选择密钥文件、端口和 SSH 可执行文件。实例本身的创建与销毁归基础设施管理。

<!-- api:MicroVMBackend -->

类 · `import { MicroVMBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L150)

```ts
/** Connect to an already provisioned Linux guest over SSH. The caller owns the VM lifecycle. */
export declare class MicroVMBackend implements SandboxBackend {
  readonly name = "microvm";
  readonly volumeMode: "sync" | "fuse";
  constructor(
    host: string,
    opts?: {
      identityFile?: string;
      port?: number;
      ssh?: string;
      volumeMode?: "sync" | "fuse";
    },
  );
  open(scope: SessionScope): Promise<Execution>;
}
```

<!-- /api -->

### AgentEnvBackend {#agentenvbackend}

通过 [AgentENV CLI](../backend/agentenv) 按模板创建临时环境。宿主需先完成认证，只支持同步卷，不提供脚本命令回调。

<!-- api:AgentEnvBackend -->

类 · `import { AgentEnvBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L204)

```ts
/** Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported. */
export declare class AgentEnvBackend implements SandboxBackend {
  readonly name = "agentenv";
  readonly supportsCommands = false;
  constructor(template: string, cli?: string);
  open(scope: SessionScope, signal: AbortSignal): Promise<Execution>;
}
```

<!-- /api -->

### CloudOptions {#cloudoptions}

E2B 与 Cube 共享的模板、凭据、卷模式和池配置。`maxInstances` 为 1 到 128，`idleSeconds` 为 0 到 600 秒。`provider` 可注入实例工厂。

<!-- api:CloudOptions -->

类型 · `import type { CloudOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L307)

```ts
export type CloudOptions = {
  template: string;
  apiKey: string;
  volumeMode?: "sync" | "fuse";
  idleSeconds?: number;
  maxInstances?: number;
  provider?: (opts: Record<string, unknown>) => Promise<CloudVM>;
};
```

<!-- /api -->

### CloudVM {#cloudvm}

云端适配器依赖的最小实例接口。`setTimeout` 接收毫秒，`commands.run` 启动支持输入流和输出回调的后台任务，并返回等待与终止方法。

<!-- api:CloudVM -->

类型 · `import type { CloudVM } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L285)

```ts
export type CloudVM = {
  sandboxId: string;
  setTimeout(ms: number): Promise<unknown>;
  kill(): Promise<unknown>;
  commands: {
    run: (
      cmd: string,
      opts: {
        background: true;
        stdin: true;
        retainOutput: false;
        user: string;
        timeoutMs: number;
        onStdout: (s: string) => Promise<void>;
      },
    ) => Promise<{
      sendStdin(data: string): Promise<void>;
      wait(): Promise<unknown>;
      kill(): Promise<boolean>;
    }>;
  };
};
```

<!-- /api -->

### E2BSandboxBackend {#e2bsandboxbackend}

通过 [E2B](../backend/e2b) 申请受限实例。服务卷默认同步。默认容量为 4，空闲保留为 0 秒。打开[实例复用](../backend/pool)前请核对身份边界与资源费用。

<!-- api:E2BSandboxBackend -->

类 · `import { E2BSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L368)

```ts
/** Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace. */
export declare class E2BSandboxBackend implements SandboxBackend {
  readonly name: string;
  readonly volumeMode: "sync" | "fuse";
  constructor(options: CloudOptions);
  open(scope: SessionScope, signal: AbortSignal): Promise<Execution>;
  close(): Promise<void>;
}
```

<!-- /api -->

### CubeSandboxBackend {#cubesandboxbackend}

使用 [Cube](../backend/cube) 的控制面和私有来宾入口。`endpoint` 与 `sandboxUrl` 都需要提供，默认服务卷模式为 `fuse`。参数结构见 [CubeOptions](#cubeoptions)。

<!-- api:CubeSandboxBackend -->

类 · `import { CubeSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L550)

```ts
/** Use an E2B-compatible control plane and a separately authenticated guest endpoint. */
export declare class CubeSandboxBackend extends E2BSandboxBackend {
  readonly name = "cube";
  constructor(options: CubeOptions);
}
```

<!-- /api -->

### CustomBackend {#custombackend}

将受信任的异步工厂包装为[自定义后端](../backend/custom)。工厂负责分配资源，句柄负责执行、取消和释放。默认允许命令回调并拒绝脚本联网。

<!-- api:CustomBackend -->

类 · `import { CustomBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L117)

```ts
/** Wrap a trusted execution factory. The provider must enforce the capabilities it advertises. */
export declare class CustomBackend implements SandboxBackend {
  readonly open: SandboxBackend["open"];
  readonly supportsCommands: boolean;
  readonly supportsNetwork: boolean;
  readonly name = "custom";
  constructor(
    open: SandboxBackend["open"],
    supportsCommands?: boolean,
    supportsNetwork?: boolean,
  );
}
```

<!-- /api -->

## LangChain

依赖安装和 Agent 示例见 [LangChain 指南](../agents/langchain)。三个框架均使用 [Runner](#runner) 与 [ToolOptions](#tooloptions)。

### langchain.sandboxMiddleware {#langchain-sandboxmiddleware}

按 `session.runtimes` 向 Agent 添加工具，并在需要时为本次请求补充工作区使用提示。中间件绑定已打开的会话，结束后由宿主关闭。

<!-- api:langchain.sandboxMiddleware -->

函数 · `import { sandboxMiddleware } from "best-sandbox/langchain"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/langchain.mts#L22)

```ts
/**
 * Supply tools to a LangChain agent and extend its system message per request.
 * Scope the middleware to one agent and keep its caller-owned session open.
 */
export declare function sandboxMiddleware(
  session: Runner,
  options?: ToolOptions,
): import("langchain").AgentMiddleware<
  undefined,
  undefined,
  unknown,
  import("langchain").DynamicStructuredTool<
    z.ZodObject<
      {
        code: z.ZodString;
      },
      z.core.$strict
    >,
    {
      code: string;
    },
    {
      code: string;
    },
    string,
    unknown,
    string
  >[],
  readonly []
>;
```

<!-- /api -->

### langchain.sandboxTools {#langchain-sandboxtools}

为每个启用的运行时生成 LangChain 工具。输入为含一个非空 `code` 字段的对象，返回结果为 JSON 文本。

<!-- api:langchain.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/langchain"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/langchain.mts#L7)

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): import("langchain").DynamicStructuredTool<
  z.ZodObject<
    {
      code: z.ZodString;
    },
    z.core.$strict
  >,
  {
    code: string;
  },
  {
    code: string;
  },
  string,
  unknown,
  string
>[];
```

<!-- /api -->

## DeepSeek Harness

依赖版本和上下文初始化见 [DSH 指南](../agents/dsh)。

### dsh.sandboxPlugin {#dsh-sandboxplugin}

生成可传给 `ctx.plugin` 的插件。加载后通过 DSH 工具服务注册，卸载插件时一并释放。

<!-- api:dsh.sandboxPlugin -->

函数 · `import { sandboxPlugin } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L53)

```ts
/**
 * Mount with ctx.plugin(sandboxPlugin(session)). DSH binds the registrations
 * to the plugin fiber and disposes them when the plugin is unloaded.
 */
export declare function sandboxPlugin(
  session: Runner,
  options?: ToolOptions,
): {
  name: string;
  inject: string[];
  apply(ctx: { tools: Pick<ToolsService, "register"> }): void;
};
```

<!-- /api -->

### dsh.registerSandboxTools {#dsh-registersandboxtools}

在现有上下文中注册会话工具，返回手动卸载函数。中途注册失败时撤销本次已经完成的注册。

<!-- api:dsh.registerSandboxTools -->

函数 · `import { registerSandboxTools } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L30)

```ts
/** Register in the caller's DSH scope and release all registered tools together. */
export declare function registerSandboxTools(
  ctx: {
    tools: Pick<ToolsService, "register">;
  },
  session: Runner,
  options?: ToolOptions,
): () => void;
```

<!-- /api -->

### dsh.sandboxTools {#dsh-sandboxtools}

返回 DSH 工具定义数组，适合只选择其中一个工具或自行管理注册。传递框架调用 ID 和取消信号。

<!-- api:dsh.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L9)

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): ToolDefinition[];
```

<!-- /api -->

## Pi Agent

安装与卸载示例见 [Pi Agent 指南](../agents/piagent)。

### piagent.attachSandboxTools {#piagent-attachsandboxtools}

向已有 Agent 注册会话工具，重名时抛错。返回的函数只撤销这次注册，调用者还需关闭会话。

<!-- api:piagent.attachSandboxTools -->

函数 · `import { attachSandboxTools } from "best-sandbox/piagent"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L31)

```ts
/** Attach tools to an existing Pi agent. The disposer only removes this registration. */
export declare function attachSandboxTools(
  agent: Pick<Agent, "state">,
  session: Runner,
  options?: ToolOptions,
): () => void;
```

<!-- /api -->

### piagent.sandboxTools {#piagent-sandboxtools}

返回顺序执行的 Pi 工具。读取 `details` 获取结果，非零退出检查 `isError`。输入定义见 [parameters](#parameters)。

<!-- api:piagent.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/piagent"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L8)

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): AgentTool<typeof parameters, SandboxResult>[];
```

<!-- /api -->

## 签名依赖

以下声明用于读懂上面的参数、继承关系和返回值。它们没有独立的 npm 导出路径，业务代码可以通过公开类型或 `Parameters`、`ConstructorParameters` 推导。

### Shared {#shared}

SandboxOptions 和 SpawnOptions 的公共字段。`env` 按名称合并并在 SDK 内保存只读副本。

<!-- api:Shared -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L40)

```ts
type Shared<T extends Services> = {
  /** Explicit, script-readable variables. Never pass host credentials. */
  env?: Readonly<Record<string, string>>;
  mounts?: Mount[];
  commands?: Command[];
  services?: T & Services;
  permissions?: Policy;
};
```

<!-- /api -->

### RunOptions {#runoptions}

`bash`、`python`、`js` 和 `run` 的选项。默认超时 30 秒，最大 3600 秒。默认输出上限 1 MiB，最大 32 MiB。取消信号来自调用方。`env` 只覆盖本次执行和本次命令回调。

<!-- api:RunOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L68)

```ts
type RunOptions = {
  /** Override session variables only for this call and its command callbacks. */
  env?: Readonly<Record<string, string>>;
  timeout?: number;
  maxOutputBytes?: number;
  callId?: string;
  signal?: AbortSignal;
};
```

<!-- /api -->

### Table {#table}

SandboxConfig 使用的配置字典。具体可用键由 TOML Schema 和运行时共同约束。

<!-- api:Table -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/config.mts#L19)

```ts
type Table = Record<string, any>;
```

<!-- /api -->

### Local {#local}

macOS、Linux、Docker 共享的基类。默认解释器在 Windows 为 `python`，其他系统为 `python3`。

<!-- api:Local -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L81)

```ts
declare abstract class Local implements SandboxBackend {
  abstract readonly name: string;
  readonly volumeMode: "sync" | "fuse";
  readonly python: string;
  readonly image?: string;
  constructor(opts?: LocalOptions);
  open(scope: SessionScope): Promise<Execution>;
}
```

<!-- /api -->

### CubeOptions {#cubeoptions}

在 CloudOptions 上扩展控制面与来宾地址。

<!-- api:CubeOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L315)

```ts
type CubeOptions = CloudOptions & {
  endpoint: string;
  sandboxUrl: string;
};
```

<!-- /api -->

### Runner {#runner}

框架适配器从 `runtimes` 读取工具列表。兼容仅实现 `bash` 和 `python` 的对象，声明 `js` 时还需提供对应方法。

<!-- api:Runner -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/harness.mts#L3)

```ts
export type Runner = Pick<SandboxSession, "bash" | "python"> &
  Partial<Pick<SandboxSession, "runtimes" | "js">>;
```

<!-- /api -->

### ToolOptions {#tooloptions}

框架调用默认超时 30 秒、输出上限 65,536 字节。宿主在注册时指定，模型只提供代码。

<!-- api:ToolOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/harness.mts#L6)

```ts
/** Host-defined timeout in seconds and byte limit. Model arguments cannot change these bounds. */
export type ToolOptions = {
  timeout?: number;
  maxOutputBytes?: number;
};
```

<!-- /api -->

### parameters {#parameters}

Pi 工具使用的参数 Schema，要求 `code` 是非空字符串。

<!-- api:parameters -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L6)

```ts
declare const parameters: import("@earendil-works/pi-schema").Schema<{
  code: string;
}>;
```

<!-- /api -->
