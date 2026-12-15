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

从索引选择对象后，可点击成员名直达该字段或参数，例如 [会话级环境变量](#spawnoptions-env)、[运行时标识](#runtimekind)、[结果的退出码](#sandboxresult-exitcode) 和 [云命令的超时](#cloudvm-commands-run-opts-timeoutms)。类型名链接到本页的对应定义。

表中展开继承字段、交叉类型、泛型约束和内联对象。参数默认值从实现源码中提取。签名中的 `?` 对应可选成员，`Promise<T>` 表示等待后得到 `T`。标有「调用约定」的条目说明通用记录或第三方接口在本包中的实际用法。展开「完整定义与源码注释」可查看未简写的声明和 JSDoc。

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

**方法索引**　[`create`](#sandbox-create) · [`spawn`](#sandbox-spawn) · [`list`](#sandbox-list) · [`get`](#sandbox-get) · [`close`](#sandbox-close)

| [`Sandbox`](#sandbox) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-t" href="#sandbox-t"><code>T</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束 · 默认 `Services`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandbox-identity" href="#sandbox-identity"><code>identity</code></a><br><code class="api-type">Required&lt;<a href="#sandboxidentity">SandboxIdentity</a>&gt;</code><br><small>只读 · 属性</small> | 此对象持有的规范化身份。所有子会话共用同一个隔离键和版本。 |
| <a class="api-member" id="sandbox-env" href="#sandbox-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>只读 · 属性</small> | 只读的默认环境。子会话可按键覆盖，宿主进程环境不会自动复制。 |
| <a class="api-member" id="sandbox-backend" href="#sandbox-backend"><code>backend</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a></code><br><small>只读 · 属性</small> | 当前选择的计算后端。关闭 Sandbox 时会释放它保留的资源。 |
| <a class="api-member" id="sandbox-runtimes" href="#sandbox-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="#runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>只读 · 属性</small> | 已启用入口的只读名称列表，决定会话可运行的语言和适配器注册的工具。 |
| <a class="api-member" id="sandbox-symbol-asyncdispose" href="#sandbox-symbol-asyncdispose"><code>&#91;Symbol.<wbr>asyncDispose&#93;()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在 await using 作用域结束时自动调用 close，先释放子会话。 |

| [`Sandbox`](#sandbox) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-create" href="#sandbox-create"><code>create()</code></a><br><code class="api-type"><a href="#sandbox">Sandbox</a>&lt;T&gt;</code><br><small>静态 · 方法返回</small> | 从宿主配置创建 Sandbox。配置错误会在建立会话或申请实例之前被拒绝。 |
| <a class="api-member" id="sandbox-create-t" href="#sandbox-create-t"><code>T</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束 · 默认 `{}`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandbox-create-options" href="#sandbox-create-options"><code>options</code></a><br><code class="api-type"><a href="#sandboxoptions">SandboxOptions</a>&lt;T&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 共享配置。可设置身份、运行时、挂载、扩展与后端，省略时使用本地默认值。 |

| [`Sandbox`](#sandbox) · `spawn` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-spawn" href="#sandbox-spawn"><code>spawn()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxsession">SandboxSession</a>&lt;T &amp; U&gt;&gt;</code><br><small>方法返回</small> | 异步打开独立的会话和执行队列。结束时调用会话的 close 或使用 await using。 |
| <a class="api-member" id="sandbox-spawn-u" href="#sandbox-spawn-u"><code>U</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束 · 默认 `{}`</small> | 本次追加的服务表类型。返回值会同时保留共享服务与会话服务的类型。 |
| <a class="api-member" id="sandbox-spawn-opts" href="#sandbox-spawn-opts"><code>opts</code></a><br><code class="api-type"><a href="#spawnoptions">SpawnOptions</a>&lt;U&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 本轮的存储编号、挂载、服务、权限与启动策略。省略时使用新的工作区。 |

| [`Sandbox`](#sandbox) · `list` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-list" href="#sandbox-list"><code>list()</code></a><br><code class="api-type">{ sandboxId: string; instanceId: string &#124; undefined; mounts: string&#91;&#93;; executions: { &#91;k: string&#93;: string; }; }&#91;&#93;</code><br><small>方法返回</small> | 返回所有活动会话的元数据快照。每一项的字段与 inspect 一致。 |
| <a class="api-member" id="sandbox-list-return-sandboxid" href="#sandbox-list-return-sandboxid"><code>返回项.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-list-return-instanceid" href="#sandbox-list-return-instanceid"><code>返回项.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 必填</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-list-return-mounts" href="#sandbox-list-return-mounts"><code>返回项.<wbr>mounts</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-list-return-executions" href="#sandbox-list-return-executions"><code>返回项.<wbr>executions</code></a><br><code class="api-type">{ &#91;k: string&#93;: string; }</code><br><small>字段 · 必填</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |
| <a class="api-member" id="sandbox-list-return-executions-key" href="#sandbox-list-return-executions-key"><code>返回项.<wbr>executions.<wbr>&#91;key&#93;</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 单个调用最近一次记录的状态。键使用脚本的调用 ID。 |

| [`Sandbox`](#sandbox) · `get` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-get" href="#sandbox-get"><code>get()</code></a><br><code class="api-type">object &#124; undefined</code><br><small>方法返回</small> | 按本次打开的句柄 ID 查找快照。找不到或已关闭时返回空值。 |
| <a class="api-member" id="sandbox-get-sandboxid" href="#sandbox-get-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传入会话的 sandbox ID，逻辑会话编号不能替代它。 |
| <a class="api-member" id="sandbox-get-return-sandboxid" href="#sandbox-get-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-get-return-instanceid" href="#sandbox-get-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 必填</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-get-return-mounts" href="#sandbox-get-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-get-return-executions" href="#sandbox-get-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">{ &#91;k: string&#93;: string; }</code><br><small>字段 · 必填</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |
| <a class="api-member" id="sandbox-get-return-executions-key" href="#sandbox-get-return-executions-key"><code>返回值.<wbr>executions.<wbr>&#91;key&#93;</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 单个调用最近一次记录的状态。键使用脚本的调用 ID。 |

| [`Sandbox`](#sandbox) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-close" href="#sandbox-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放后端保留的空闲资源。若仍有活动会话，先关闭这些会话再重试。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### SandboxOptions {#sandboxoptions}

`Sandbox.create` 的参数。`T` 表示[宿主服务](../plugins/service)注册表。共享的挂载、命令、服务和权限来自 [Shared](#shared)。`observer`、`plugins` 与 `logger` 只负责观测。

<!-- api:SandboxOptions -->

类型 · `import type { SandboxOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L50)

| [`SandboxOptions`](#sandboxoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxoptions-env" href="#sandboxoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxoptions-mounts" href="#sandboxoptions-mounts"><code>mounts</code></a><br><code class="api-type"><a href="#mount">Mount</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 要挂载的卷。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandboxoptions-commands" href="#sandboxoptions-commands"><code>commands</code></a><br><code class="api-type"><a href="#command">Command</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandboxoptions-services" href="#sandboxoptions-services"><code>services</code></a><br><code class="api-type">T &amp; <a href="#services">Services</a></code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandboxoptions-permissions" href="#sandboxoptions-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#policy">Policy</a></code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandboxoptions-t" href="#sandboxoptions-t"><code>T</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束 · 默认 `Services`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxoptions-runtimes" href="#sandboxoptions-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly (<a href="#runtimekind">RuntimeKind</a> &#124; <a href="#bashruntime">BashRuntime</a> &#124; <a href="#pythonruntime">PythonRuntime</a> &#124; <a href="#noderuntime">NodeRuntime</a>)&#91;&#93;</code><br><small>字段 · 可选</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandboxoptions-backend" href="#sandboxoptions-backend"><code>backend</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a></code><br><small>字段 · 可选</small> | 计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。 |
| <a class="api-member" id="sandboxoptions-identity" href="#sandboxoptions-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a> &#124; string</code><br><small>字段 · 可选</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandboxoptions-observer" href="#sandboxoptions-observer"><code>observer</code></a><br><code class="api-type"><a href="#observer">Observer</a></code><br><small>字段 · 可选</small> | 同步接收生命周期事件，默认不注册。处理器异常不会中断任务。 |
| <a class="api-member" id="sandboxoptions-logger" href="#sandboxoptions-logger"><code>logger</code></a><br><code class="api-type"><a href="#logger">Logger</a></code><br><small>字段 · 可选</small> | 接收序列化的事件文本，默认关闭。避免将敏感数据放入调用编号。 |
| <a class="api-member" id="sandboxoptions-plugins" href="#sandboxoptions-plugins"><code>plugins</code></a><br><code class="api-type"><a href="#observer">Observer</a>&#91;&#93;</code><br><small>字段 · 可选</small> | 附加观测器列表，默认空。按传入顺序在主观测器之后执行。 |

::: details 完整定义与源码注释

```ts
/** Trusted identity, shared mounts and instrumentation for one isolation key. */
export type SandboxOptions<T extends Services = Services> = Shared<T> & {
  /** Ordered SDK entry points. Defaults to Bash and TypeScript. */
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

:::

<!-- /api -->

### SpawnOptions {#spawnoptions}

`spawn` 的会话级选项。默认随机生成逻辑会话编号和执行编号。`deferCompute` 默认开启，设为 `false` 会在打开会话时分配计算资源。本次会话可追加挂载、命令和服务，并收紧权限。

<!-- api:SpawnOptions -->

类型 · `import type { SpawnOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L62)

| [`SpawnOptions`](#spawnoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="spawnoptions-env" href="#spawnoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="spawnoptions-mounts" href="#spawnoptions-mounts"><code>mounts</code></a><br><code class="api-type"><a href="#mount">Mount</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 追加本轮挂载。可在此指定 /workspace，省略时自动创建独立可写内存卷。 |
| <a class="api-member" id="spawnoptions-commands" href="#spawnoptions-commands"><code>commands</code></a><br><code class="api-type"><a href="#command">Command</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 追加本轮命令，不能与已有命令重名。关闭会话时失效。 |
| <a class="api-member" id="spawnoptions-services" href="#spawnoptions-services"><code>services</code></a><br><code class="api-type">T &amp; <a href="#services">Services</a></code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 本轮可调用的宿主服务。同名项覆盖 Sandbox 上的默认服务。 |
| <a class="api-member" id="spawnoptions-permissions" href="#spawnoptions-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#policy">Policy</a></code><br><small>字段 · 可选 · 来自 [Shared](#shared)</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="spawnoptions-t" href="#spawnoptions-t"><code>T</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束 · 默认 `Services`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="spawnoptions-sessionid" href="#spawnoptions-sessionid"><code>sessionId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 逻辑会话编号，省略时自动生成。复用编号只会复用存储路径，不会共享默认内存卷。 |
| <a class="api-member" id="spawnoptions-executionid" href="#spawnoptions-executionid"><code>executionId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 本轮执行编号，省略时自动生成。它参与快照路径计算，与单次脚本调用 ID 分开。 |
| <a class="api-member" id="spawnoptions-defercompute" href="#spawnoptions-defercompute"><code>deferCompute</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 默认延迟到首次脚本调用才分配计算资源。关闭延迟时，打开会话就会连接后端。 |

::: details 完整定义与源码注释

```ts
/** Additional capabilities and restrictions scoped to a single execution session. */
export type SpawnOptions<T extends Services = Services> = Shared<T> & {
  /** Group storage across runs. Each spawn still opens a fresh handle and default workspace. */
  sessionId?: string;
  executionId?: string;
  deferCompute?: boolean;
};
```

:::

<!-- /api -->

### SandboxSession {#sandboxsession}

通过 `await box.spawn()` 获得[会话](../concepts/session)。同一会话中的脚本排队运行，文件和服务直接由宿主处理。

<!-- api:SandboxSession -->

类 · `import { SandboxSession } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L184)

**方法索引**　[`constructor`](#sandboxsession-constructor) · [`inspect`](#sandboxsession-inspect) · [`start`](#sandboxsession-start) · [`listDir`](#sandboxsession-listdir) · [`download`](#sandboxsession-download) · [`readFile`](#sandboxsession-readfile) · [`upload`](#sandboxsession-upload) · [`writeFile`](#sandboxsession-writefile) · [`mkdir`](#sandboxsession-mkdir) · [`remove`](#sandboxsession-remove) · [`rename`](#sandboxsession-rename) · [`call`](#sandboxsession-call) · [`archive`](#sandboxsession-archive) · [`run`](#sandboxsession-run) · [`bash`](#sandboxsession-bash) · [`python`](#sandboxsession-python) · [`ts`](#sandboxsession-ts) · [`js`](#sandboxsession-js) · [`cancel`](#sandboxsession-cancel) · [`close`](#sandboxsession-close)

| [`SandboxSession`](#sandboxsession) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-t" href="#sandboxsession-t"><code>T</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束 · 默认 `Services`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxsession-scope" href="#sandboxsession-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>只读 · 属性</small> | 当前身份与权限快照。会话默认环境可从 scope.env 读取。 |
| <a class="api-member" id="sandboxsession-runtimes" href="#sandboxsession-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="#runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>只读 · 属性</small> | 可执行的语言标识，顺序与工具注册顺序一致。 |
| <a class="api-member" id="sandboxsession-sandboxid" href="#sandboxsession-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-instanceid" href="#sandboxsession-instanceid"><code>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>只读 · 属性</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-symbol-asyncdispose" href="#sandboxsession-symbol-asyncdispose"><code>&#91;Symbol.<wbr>asyncDispose&#93;()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 离开 await using 作用域时关闭会话并等待资源释放。 |

| [`SandboxSession`](#sandboxsession) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-constructor" href="#sandboxsession-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#sandboxsession">SandboxSession</a></code><br><small>构造</small> | 会话的底层构造器。应用应使用 Sandbox.spawn 以正确登记和清理会话。 |
| <a class="api-member" id="sandboxsession-constructor-scope" href="#sandboxsession-constructor-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 当前调用的身份、编号、权限和环境。应由 spawn 建立。 |
| <a class="api-member" id="sandboxsession-constructor-backend" href="#sandboxsession-constructor-backend"><code>backend</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a></code><br><small>参数 · 必填</small> | 当前会话委托计算的后端。直接构造时需自行管理它的生命周期。 |
| <a class="api-member" id="sandboxsession-constructor-mounts" href="#sandboxsession-constructor-mounts"><code>mounts</code></a><br><code class="api-type"><a href="#mount">Mount</a>&#91;&#93;</code><br><small>参数 · 必填</small> | 合并后的挂载定义，必须保证目标唯一。 |
| <a class="api-member" id="sandboxsession-constructor-handlers" href="#sandboxsession-constructor-handlers"><code>handlers</code></a><br><code class="api-type">Map&lt;string, <a href="#command">Command</a>&#91;"handler"&#93;&gt;</code><br><small>参数 · 必填</small> | 按命令名查找处理函数的映射，处理来宾发起的已授权回调。 |
| <a class="api-member" id="sandboxsession-constructor-services" href="#sandboxsession-constructor-services"><code>services</code></a><br><code class="api-type">T</code><br><small>参数 · 必填</small> | 合并后的宿主服务，提供给 call 方法。 |
| <a class="api-member" id="sandboxsession-constructor-emit" href="#sandboxsession-constructor-emit"><code>emit</code></a><br><code class="api-type">(op: string, fields?: Record&lt;string, unknown&gt;) =&gt; void</code><br><small>参数 · 必填</small> | 向持有者报告生命周期事件的回调。 |
| <a class="api-member" id="sandboxsession-constructor-emit-op" href="#sandboxsession-constructor-emit-op"><code>emit.<wbr>op</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 事件名称，例如 execution.start。 |
| <a class="api-member" id="sandboxsession-constructor-emit-fields" href="#sandboxsession-constructor-emit-fields"><code>emit.<wbr>fields</code></a><br><code class="api-type">Record&lt;string, unknown&gt;</code><br><small>参数 · 可选</small> | 可选事件元数据，例如调用 ID 和耗时。 |
| <a class="api-member" id="sandboxsession-constructor-emit-return" href="#sandboxsession-constructor-emit-return"><code>emit.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 同步发送，不读取回调返回值。 |
| <a class="api-member" id="sandboxsession-constructor-runtimes" href="#sandboxsession-constructor-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="#runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>参数 · 可选</small> | 宿主允许的语言标识。省略时仅启用 Bash、TypeScript。 |

| [`SandboxSession`](#sandboxsession) · `inspect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-inspect" href="#sandboxsession-inspect"><code>inspect()</code></a><br><code class="api-type">{ sandboxId: string; instanceId: string &#124; undefined; mounts: string&#91;&#93;; executions: { &#91;k: string&#93;: string; }; }</code><br><small>方法返回</small> | 返回此刻的挂载名、实例 ID 和执行状态快照，不包含源码、环境变量或文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-sandboxid" href="#sandboxsession-inspect-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-inspect-return-instanceid" href="#sandboxsession-inspect-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 必填</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-inspect-return-mounts" href="#sandboxsession-inspect-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions" href="#sandboxsession-inspect-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">{ &#91;k: string&#93;: string; }</code><br><small>字段 · 必填</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions-key" href="#sandboxsession-inspect-return-executions-key"><code>返回值.<wbr>executions.<wbr>&#91;key&#93;</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 单个调用最近一次记录的状态。键使用脚本的调用 ID。 |

| [`SandboxSession`](#sandboxsession) · `start` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-start" href="#sandboxsession-start"><code>start()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回</small> | 显式打开或复用当前执行句柄。通常由首次脚本调用自动完成。 |
| <a class="api-member" id="sandboxsession-start-signal" href="#sandboxsession-start-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 可选 · 默认 `new AbortController().signal`</small> | 可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。 |

| [`SandboxSession`](#sandboxsession) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-listdir" href="#sandboxsession-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 列举可见的直接子项。目录条目以斜线结尾，拒绝读取的路径不会列出。 |
| <a class="api-member" id="sandboxsession-listdir-path" href="#sandboxsession-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 逻辑目录路径。传 / 列出顶层挂载，传 /workspace 列出工作区内容。 |

| [`SandboxSession`](#sandboxsession) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-download" href="#sandboxsession-download"><code>download()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBufferLike&gt;&gt;</code><br><small>方法返回</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="sandboxsession-download-path" href="#sandboxsession-download-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-download-maxbytes" href="#sandboxsession-download-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `limit`</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

| [`SandboxSession`](#sandboxsession) · `readFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-readfile" href="#sandboxsession-readfile"><code>readFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="sandboxsession-readfile-path" href="#sandboxsession-readfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

| [`SandboxSession`](#sandboxsession) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-upload" href="#sandboxsession-upload"><code>upload()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="sandboxsession-upload-path" href="#sandboxsession-upload-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-upload-data" href="#sandboxsession-upload-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 要保存的二进制内容，最大 32 MiB。 |
| <a class="api-member" id="sandboxsession-upload-exclusive" href="#sandboxsession-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">boolean &#124; undefined</code><br><small>参数 · 选项对象内 · 可选 · 默认 `false`</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

| [`SandboxSession`](#sandboxsession) · `writeFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-writefile" href="#sandboxsession-writefile"><code>writeFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="sandboxsession-writefile-path" href="#sandboxsession-writefile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-writefile-text" href="#sandboxsession-writefile-text"><code>text</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="sandboxsession-writefile-opts" href="#sandboxsession-writefile-opts"><code>opts</code></a><br><code class="api-type">{}</code><br><small>参数 · 可选 · 默认 `{}`</small> | 透传给 upload 的写入选项。当前声明为 {}，运行时可传 { exclusive: true } 仅允许新建。 |
| <a class="api-member" id="sandboxsession-writefile-opts-exclusive" href="#sandboxsession-writefile-opts-exclusive"><code>opts.<wbr>exclusive</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选 · 调用约定</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

| [`SandboxSession`](#sandboxsession) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-mkdir" href="#sandboxsession-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在已挂载的卷内创建目录。父目录须已存在，且卷必须允许 mkdir。 |
| <a class="api-member" id="sandboxsession-mkdir-path" href="#sandboxsession-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

| [`SandboxSession`](#sandboxsession) · `remove` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-remove" href="#sandboxsession-remove"><code>remove()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件或空目录，不做递归删除。 |
| <a class="api-member" id="sandboxsession-remove-path" href="#sandboxsession-remove-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-remove-directory" href="#sandboxsession-remove-directory"><code>directory</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `false`</small> | 默认按文件删除。删除空目录时必须设为真。 |

| [`SandboxSession`](#sandboxsession) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-rename" href="#sandboxsession-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在同一个卷内移动或重命名，跨卷操作会被拒绝。 |
| <a class="api-member" id="sandboxsession-rename-path" href="#sandboxsession-rename-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-rename-to" href="#sandboxsession-rename-to"><code>to</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的逻辑绝对路径，必须与源路径属于同一挂载。 |

| [`SandboxSession`](#sandboxsession) · `call` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-call" href="#sandboxsession-call"><code>call()</code></a><br><code class="api-type">Promise&lt;Awaited&lt;ReturnType&lt;T&#91;K&#93;&gt;&gt;&gt;</code><br><small>方法返回</small> | 直接调用宿主注册的服务，可等待异步结果。不会为此启动计算实例。 |
| <a class="api-member" id="sandboxsession-call-k" href="#sandboxsession-call-k"><code>K</code></a><br><code class="api-type">keyof T</code><br><small>泛型约束</small> | 从当前服务表中选出的键。它决定后续参数与返回值的类型。 |
| <a class="api-member" id="sandboxsession-call-name" href="#sandboxsession-call-name"><code>name</code></a><br><code class="api-type">K</code><br><small>参数 · 必填</small> | 服务注册名，必须在会话服务表中存在。 |
| <a class="api-member" id="sandboxsession-call-input" href="#sandboxsession-call-input"><code>input</code></a><br><code class="api-type">Parameters&lt;T&#91;K&#93;&gt;&#91;1&#93;</code><br><small>参数 · 必填</small> | 传给服务的业务参数。处理器的第一个参数由 SDK 注入会话作用域。 |

| [`SandboxSession`](#sandboxsession) · `archive` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-archive" href="#sandboxsession-archive"><code>archive()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 将可见的工作区内容打包为内存 ZIP，不包括其他挂载。 |

| [`SandboxSession`](#sandboxsession) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-run" href="#sandboxsession-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按已启用的语言名称执行代码，返回输出、退出码和调用编号。超时通常返回 124，取消会中断等待。 |
| <a class="api-member" id="sandboxsession-run-kind" href="#sandboxsession-run-kind"><code>kind</code></a><br><code class="api-type"><a href="#runtimekind">RuntimeKind</a></code><br><small>参数 · 必填</small> | 内置入口 bash、python、ts 或 js。未启用的名称在入队前报错。 |
| <a class="api-member" id="sandboxsession-run-code" href="#sandboxsession-run-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-run-opts" href="#sandboxsession-run-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`SandboxSession`](#sandboxsession) · `bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bash" href="#sandboxsession-bash"><code>bash()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。 |
| <a class="api-member" id="sandboxsession-bash-code" href="#sandboxsession-bash-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-bash-opts" href="#sandboxsession-bash-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`SandboxSession`](#sandboxsession) · `python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-python" href="#sandboxsession-python"><code>python()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。 |
| <a class="api-member" id="sandboxsession-python-code" href="#sandboxsession-python-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-python-opts" href="#sandboxsession-python-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`SandboxSession`](#sandboxsession) · `ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-ts" href="#sandboxsession-ts"><code>ts()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。 |
| <a class="api-member" id="sandboxsession-ts-code" href="#sandboxsession-ts-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-ts-opts" href="#sandboxsession-ts-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`SandboxSession`](#sandboxsession) · `js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-js" href="#sandboxsession-js"><code>js()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。 |
| <a class="api-member" id="sandboxsession-js-code" href="#sandboxsession-js-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-js-opts" href="#sandboxsession-js-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`SandboxSession`](#sandboxsession) · `cancel` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-cancel" href="#sandboxsession-cancel"><code>cancel()</code></a><br><code class="api-type">boolean</code><br><small>方法返回</small> | 请求取消指定任务。返回真表示找到待处理调用，仍应等待原任务完成清理。 |
| <a class="api-member" id="sandboxsession-cancel-id" href="#sandboxsession-cancel-id"><code>id</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 待取消的调用编号，与运行选项的 callId 相同。 |

| [`SandboxSession`](#sandboxsession) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-close" href="#sandboxsession-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 取消未完成任务并释放后端句柄。关闭后不能再提交脚本或访问工作区。 |

::: details 完整定义与源码注释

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
  /** Execute an ES module using Node's TypeScript type stripping. This does not type-check. */
  ts(code: string, opts?: RunOptions): Promise<SandboxResult>;
  /** Run a fresh Node.js ES module. Enable js in Sandbox.create before use. */
  js(code: string, opts?: RunOptions): Promise<SandboxResult>;
  /** Request cancellation by call ID. Return false when that call is no longer pending. */
  cancel(id: string): boolean;
  /** Cancel queued and running work, then release the execution handle. */
  close(): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}
```

:::

<!-- /api -->

### SandboxResult {#sandboxresult}

在 [CommandResult](#commandresult) 的三个必填字段上增加超时标志和调用 ID。脚本退出非零时仍可能正常返回，通信或回写错误会拒绝 Promise。

<!-- api:SandboxResult -->

类型 · `import type { SandboxResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L46)

| [`SandboxResult`](#sandboxresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxresult-stdout" href="#sandboxresult-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](#commandresult)</small> | 标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。 |
| <a class="api-member" id="sandboxresult-stderr" href="#sandboxresult-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](#commandresult)</small> | 本次执行的标准错误文本。无错误输出时为空字符串。 |
| <a class="api-member" id="sandboxresult-exitcode" href="#sandboxresult-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填 · 来自 [CommandResult](#commandresult)</small> | 执行退出状态。0 表示成功，非零值应结合 stderr 和 timedOut 处理。 |
| <a class="api-member" id="sandboxresult-timedout" href="#sandboxresult-timedout"><code>timedOut</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填</small> | 是否因超时结束，默认假。内置运行时以 124 表示超时，脚本应避免自行使用该退出码。 |
| <a class="api-member" id="sandboxresult-callid" href="#sandboxresult-callid"><code>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。 |

::: details 完整定义与源码注释

```ts
/** Execution output with the session-local call ID and a separate timeout flag. */
export type SandboxResult = Required<CommandResult> & {
  timedOut: boolean;
  callId: string;
};
```

:::

<!-- /api -->

## 脚本运行时

`Sandbox.create` 的 `runtimes` 选项接受内置对象或字符串标识。列表至少包含一项，每种语言只能出现一次。`box.runtimes` 和 `session.runtimes` 以只读形式给出选定的名称。`run` 会在入队前拒绝未启用的运行时，框架工具按同一份列表注册。实际的解释器由执行端提供。

### BashRuntime {#bashruntime}

启用 `bash`，以非交互方式执行脚本。等价于在 `runtimes` 列表中写 `"bash"`。

<!-- api:BashRuntime -->

类 · `import { BashRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L2)

| [`BashRuntime`](#bashruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="bashruntime-kind" href="#bashruntime-kind"><code>kind</code></a><br><code class="api-type">"bash"</code><br><small>只读 · 属性</small> | 固定为 bash，选择不加载 profile 和 rc 文件的 Bash 进程。 |

::: details 完整定义与源码注释

```ts
/** Select non-interactive Bash without profile or rc files. */
export declare class BashRuntime {
  readonly kind = "bash";
}
```

:::

<!-- /api -->

### PythonRuntime {#pythonruntime}

启用 `python`。每次调用启动独立的 Python 3 解释器。Node SDK 默认只启用 Bash 和 TypeScript，调用 `s.python` 前需显式加入 `"python"`。

<!-- api:PythonRuntime -->

类 · `import { PythonRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L6)

| [`PythonRuntime`](#pythonruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="pythonruntime-kind" href="#pythonruntime-kind"><code>kind</code></a><br><code class="api-type">"python"</code><br><small>只读 · 属性</small> | 固定为 python，使用隔离模式启动 Python 3 解释器。 |

::: details 完整定义与源码注释

```ts
/** Select a fresh, isolated Python 3 interpreter. */
export declare class PythonRuntime {
  readonly kind = "python";
}
```

:::

<!-- /api -->

### NodeRuntime {#noderuntime}

使用 `NodeRuntime("ts")` 选择 TypeScript，`NodeRuntime()` 保留 JavaScript 模式。两者都使用 [Node.js ES 模块](../concepts/javascript)，支持顶层 `await`。可直接在 `runtimes` 列表中写 `"ts"` 或 `"js"`。

<!-- api:NodeRuntime -->

类 · `import { NodeRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L10)

| [`NodeRuntime`](#noderuntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="noderuntime-kind" href="#noderuntime-kind"><code>kind</code></a><br><code class="api-type">"js" &#124; "ts"</code><br><small>只读 · 属性</small> | 用 ts 启用原生类型擦除，用 js 执行普通 JavaScript。为兼容已有的显式配置，单独构造 NodeRuntime() 默认取 js。 |

| [`NodeRuntime`](#noderuntime) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="noderuntime-constructor" href="#noderuntime-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#noderuntime">NodeRuntime</a></code><br><small>构造</small> | 选择 Node.js 的 ES 模块解析模式。 |
| <a class="api-member" id="noderuntime-constructor-kind" href="#noderuntime-constructor-kind"><code>kind</code></a><br><code class="api-type">"js" &#124; "ts"</code><br><small>参数 · 可选 · 默认 `"js"`</small> | 可选 ts 或 js。ts 支持可擦除的 TypeScript 类型，js 使用纯 JavaScript 解析。 |

::: details 完整定义与源码注释

```ts
/** Run an ES module using Node's type stripping ("ts") or plain JavaScript ("js"). */
export declare class NodeRuntime {
  readonly kind: "js" | "ts";
  constructor(kind?: "js" | "ts");
}
```

:::

<!-- /api -->

### RuntimeKind {#runtimekind}

统一执行入口 `session.run(kind, code, options)` 接受的语言标识，也是 `session.runtimes` 中的元素类型。Node 默认启用 `bash` 和 [`ts`](../concepts/typescript)，`python` 和 [`js`](../concepts/javascript) 按需开启。

<!-- api:RuntimeKind -->

类型 · `import type { RuntimeKind } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L16)

| [`RuntimeKind`](#runtimekind) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runtimekind-value" href="#runtimekind-value"><code>RuntimeKind</code></a><br><code class="api-type">(<a href="#bashruntime">BashRuntime</a> &#124; <a href="#pythonruntime">PythonRuntime</a> &#124; <a href="#noderuntime">NodeRuntime</a>)&#91;"kind"&#93;</code><br><small>类型</small> | 可用于 run 的入口标识。它们来自内置运行时对象的 kind 字段。 |
| <a class="api-member" id="runtimekind-bash" href="#runtimekind-bash"><code>bash</code></a><br><code class="api-type">"bash"</code><br><small>取值 · 来自 [BashRuntime](#bashruntime)</small> | 非交互式 Bash 脚本，使用协议 1。 |
| <a class="api-member" id="runtimekind-python" href="#runtimekind-python"><code>python</code></a><br><code class="api-type">"python"</code><br><small>取值 · 来自 [PythonRuntime](#pythonruntime)</small> | 隔离模式下的 Python 3 脚本，使用协议 1。 |
| <a class="api-member" id="runtimekind-js" href="#runtimekind-js"><code>js</code></a><br><code class="api-type">"js"</code><br><small>取值 · 来自 [NodeRuntime](#noderuntime)</small> | Node.js ES 模块，使用协议 2，需要显式启用。 |
| <a class="api-member" id="runtimekind-ts" href="#runtimekind-ts"><code>ts</code></a><br><code class="api-type">"ts"</code><br><small>取值 · 来自 [NodeRuntime](#noderuntime)</small> | Node.js 原生 TypeScript 模块，使用协议 3。Node SDK 默认启用。 |

::: details 完整定义与源码注释

```ts
/** Built-in runtime identifiers accepted by session.run and trusted configuration. */
export type RuntimeKind = (
  BashRuntime | PythonRuntime | NodeRuntime
)["kind"];
```

:::

<!-- /api -->

## 身份与上下文

### SandboxIdentity {#sandboxidentity}

宿主用[隔离键](../concepts/identity)和版本划分存储与空闲实例的复用范围。创建 Sandbox 时可以传入非空白字符串或 `SandboxIdentity`，也可以省略以生成随机键。`version` 默认为 1，必须是正的安全整数。

<!-- api:SandboxIdentity -->

类型 · `import type { SandboxIdentity } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/identity.mts#L2)

| [`SandboxIdentity`](#sandboxidentity) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxidentity-key" href="#sandboxidentity-key"><code>key</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 必填的非空白 Unicode 字符串。拼写会原样参与散列，稳定键可复用存储命名空间。 |
| <a class="api-member" id="sandboxidentity-version" href="#sandboxidentity-version"><code>version</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 正整数，默认 1，最大 2⁵³ − 1。递增会换用新的存储前缀与空闲实例池，不会迁移旧数据。 |

::: details 完整定义与源码注释

```ts
/** Host-defined isolation key. Increment version to start a new storage and idle VM namespace. */
export type SandboxIdentity = Readonly<{
  key: string;
  version?: number;
}>;
```

:::

<!-- /api -->

### SandboxStorage {#sandboxstorage}

生成跨语言一致的 [SHA-256 存储键](../concepts/storage)。`root` 与 `shared` 取决于隔离键和版本，`session` 与 `workspace` 再按逻辑会话分组，`snapshots` 进一步区分每次执行。保存与恢复由应用实现。

<!-- api:SandboxStorage -->

类 · `import { SandboxStorage } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L8)

| [`SandboxStorage`](#sandboxstorage) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-root" href="#sandboxstorage-root"><code>root</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 隔离根键。sandboxes/ 后接身份键与版本组成的 JSON 数组的 SHA-256 摘要。 |
| <a class="api-member" id="sandboxstorage-session" href="#sandboxstorage-session"><code>session</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 根键下的 sessions/ 与逻辑会话编号摘要。相同身份与逻辑编号会得到相同的前缀。 |
| <a class="api-member" id="sandboxstorage-shared" href="#sandboxstorage-shared"><code>shared</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 根键下的 shared 前缀，适合显式共享给同一身份的多个会话。 |
| <a class="api-member" id="sandboxstorage-workspace" href="#sandboxstorage-workspace"><code>workspace</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 会话键下的 workspace 前缀。需由应用将它映射到持久卷。 |
| <a class="api-member" id="sandboxstorage-snapshots" href="#sandboxstorage-snapshots"><code>snapshots</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 会话键下的 snapshots/ 与执行编号摘要，可按轮次保存独立快照。 |

| [`SandboxStorage`](#sandboxstorage) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-constructor" href="#sandboxstorage-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#sandboxstorage">SandboxStorage</a></code><br><small>构造</small> | 根据身份与两级编号派生可移植的存储路径。不会创建实际目录。 |
| <a class="api-member" id="sandboxstorage-constructor-identity" href="#sandboxstorage-constructor-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a> &#124; string</code><br><small>参数 · 必填</small> | 宿主身份对象或稳定字符串。字符串按版本 1 处理。 |
| <a class="api-member" id="sandboxstorage-constructor-sessionid" href="#sandboxstorage-constructor-sessionid"><code>sessionId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 用于派生会话存储键的非空编号。 |
| <a class="api-member" id="sandboxstorage-constructor-executionid" href="#sandboxstorage-constructor-executionid"><code>executionId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 用于区分快照的非空执行编号。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### SessionScope {#sessionscope}

[环境变量](../concepts/environment)通过只读的 `scope.env` 提供。命令回调读取当前调用的有效值，宿主服务读取会话默认值。脚本内的 `export` 不会回写宿主。

传给宿主回调和后端的[上下文](../concepts/scope)。`identity` 提供隔离键与版本，`storage` 提供存储键，`permissions` 提供本次有效策略。逻辑会话编号可跨运行复用，每次打开都会生成新的 `sandboxId`。

<!-- api:SessionScope -->

类型 · `import type { SessionScope } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L29)

| [`SessionScope`](#sessionscope) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessionscope-identity" href="#sessionscope-identity"><code>identity</code></a><br><code class="api-type">Required&lt;<a href="#sandboxidentity">SandboxIdentity</a>&gt;</code><br><small>只读 · 字段 · 必填</small> | 包含版本的已解析身份，决定存储与云实例的隔离范围。 |
| <a class="api-member" id="sessionscope-env" href="#sessionscope-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>只读 · 字段 · 必填</small> | 只读变量表。宿主服务读取会话默认值，命令回调会看到本次脚本的覆盖值。 |
| <a class="api-member" id="sessionscope-sessionid" href="#sessionscope-sessionid"><code>sessionId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 逻辑会话分组编号。两个独立句柄可以共享此值。 |
| <a class="api-member" id="sessionscope-executionid" href="#sessionscope-executionid"><code>executionId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 当前轮次编号，命令回调可据此关联任务与快照。 |
| <a class="api-member" id="sessionscope-storage" href="#sessionscope-storage"><code>storage</code></a><br><code class="api-type"><a href="#sandboxstorage">SandboxStorage</a></code><br><small>只读 · 字段 · 必填</small> | 按当前身份和编号派生的根键、共享键、会话、工作区和快照路径。 |
| <a class="api-member" id="sessionscope-permissions" href="#sessionscope-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>只读 · 字段 · 必填</small> | 管理员、Sandbox 和会话限制合并后的实际策略。授权还受卷能力限制。 |
| <a class="api-member" id="sessionscope-sandboxid" href="#sessionscope-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 当前活动句柄的唯一编号，用于关联观测事件和查询状态。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### id {#id}

生成去掉短横线的随机 UUID 字符串。此常量的值是函数，调用 `id()` 可以生成新的标识。

<!-- api:id -->

常量 · `import { id } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L5)

| [`id`](#id) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="id-return" href="#id-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 去掉连字符的随机 UUID，包含 32 个十六进制字符。 |
| <a class="api-member" id="id-value" href="#id-value"><code>id</code></a><br><code class="api-type">() =&gt; string</code><br><small>常量</small> | 无需参数的 ID 生成函数。每次调用独立生成随机值。 |

::: details 完整定义与源码注释

```ts
export declare const id: () => string;
```

:::

<!-- /api -->

### valid {#valid}

校验非空白 Unicode 字符串，拒绝孤立的代理码点。返回原始值，不移除两侧空白。只能做格式检查，身份认证应由应用负责。

<!-- api:valid -->

函数 · `import { valid } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/identity.mts#L8)

| [`valid`](#valid) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="valid-s" href="#valid-s"><code>s</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 待校验的标识字符串。空白值和未配对的 UTF-16 代理项会被拒绝。 |
| <a class="api-member" id="valid-return" href="#valid-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 返回原字符串，保留大小写、前后空格及原始 Unicode 表示。 |

::: details 完整定义与源码注释

```ts
/** Validate a nonblank Unicode identifier, preserving its exact spelling. */
export declare function valid(s: string): string;
```

:::

<!-- /api -->

## 配置与权限

### SandboxConfig {#sandboxconfig}

用 `await SandboxConfig.fromFiles(...)` 读取分层 [TOML](../configuration)。`permissions` 同步返回最终策略。`backend` 异步构造后端，`create` 异步构造带策略上限的 Sandbox。构造器的字典类型见 [Table](#table)。

<!-- api:SandboxConfig -->

类 · `import { SandboxConfig } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/config.mts#L48)

**方法索引**　[`constructor`](#sandboxconfig-constructor) · [`permissions`](#sandboxconfig-permissions) · [`fromFiles`](#sandboxconfig-fromfiles) · [`fromFile`](#sandboxconfig-fromfile) · [`backend`](#sandboxconfig-backend) · [`create`](#sandboxconfig-create)

| [`SandboxConfig`](#sandboxconfig) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-constructor" href="#sandboxconfig-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#sandboxconfig">SandboxConfig</a></code><br><small>构造</small> | 校验受信配置、解析模板继承并计算权限上限。 |
| <a class="api-member" id="sandboxconfig-constructor-data" href="#sandboxconfig-constructor-data"><code>data</code></a><br><code class="api-type"><a href="#table">Table</a></code><br><small>参数 · 必填</small> | 解析后的根配置，接受 backend、runtimes、env、permissions 和 default_permissions。 |
| <a class="api-member" id="sandboxconfig-constructor-requirements" href="#sandboxconfig-constructor-requirements"><code>requirements</code></a><br><code class="api-type"><a href="#table">Table</a></code><br><small>参数 · 可选</small> | 已经解析的管理员权限字典。与各模板求交，省略时不额外收紧。 |
| <a class="api-member" id="sandboxconfig-constructor-data-backend" href="#sandboxconfig-constructor-data-backend"><code>data.<wbr>backend</code></a><br><code class="api-type"><a href="#table">Table</a></code><br><small>字段 · 可选 · 调用约定</small> | 后端配置表。type 选择后端，具体参数放在同名子表中。默认 local，按宿主平台选择。 |
| <a class="api-member" id="sandboxconfig-constructor-data-env" href="#sandboxconfig-constructor-data-env"><code>data.<wbr>env</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>字段 · 可选 · 调用约定</small> | 宿主提供的基础变量。create、spawn 和单次执行可以按名称覆盖。 |
| <a class="api-member" id="sandboxconfig-constructor-data-runtimes" href="#sandboxconfig-constructor-data-runtimes"><code>data.<wbr>runtimes</code></a><br><code class="api-type"><a href="#runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 配置中只能写入口名。默认值在 Python 包是 bash、python，在 Node 包是 bash、ts。 |
| <a class="api-member" id="sandboxconfig-constructor-data-permissions" href="#sandboxconfig-constructor-data-permissions"><code>data.<wbr>permissions</code></a><br><code class="api-type">Record&lt;string, <a href="#table">Table</a>&gt;</code><br><small>字段 · 可选 · 调用约定</small> | 按名称定义权限模板。extends 可指向父模板，不允许循环继承，最终权限受管理员策略限制。 |
| <a class="api-member" id="sandboxconfig-constructor-data-default-permissions" href="#sandboxconfig-constructor-data-default-permissions"><code>data.<wbr>default_permissions</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 省略 profile 时选用的模板名。若未指定则采用默认策略并叠加管理员限制。 |

| [`SandboxConfig`](#sandboxconfig) · `permissions` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-permissions" href="#sandboxconfig-permissions"><code>permissions()</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>方法返回</small> | 返回应用管理员上限后的权限对象。 |
| <a class="api-member" id="sandboxconfig-permissions-profile" href="#sandboxconfig-permissions-profile"><code>profile</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 可选 · 默认 `this.name`</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |

| [`SandboxConfig`](#sandboxconfig) · `fromFiles` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-fromfiles" href="#sandboxconfig-fromfiles"><code>fromFiles()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxconfig">SandboxConfig</a>&gt;</code><br><small>静态 · 方法返回</small> | 按顺序合并受信 TOML 文件。只有首层可指定 backend 和 runtimes。 |
| <a class="api-member" id="sandboxconfig-fromfiles-paths" href="#sandboxconfig-fromfiles-paths"><code>paths</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>参数 · 必填</small> | 从基础层到覆盖层排列的文件路径，至少一项。后续表按键合并，数组整体替换。 |
| <a class="api-member" id="sandboxconfig-fromfiles-options" href="#sandboxconfig-fromfiles-options"><code>options</code></a><br><code class="api-type">{ requirements?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 可指定独立的管理员策略，省略时只采用配置文件本身的限制。 |
| <a class="api-member" id="sandboxconfig-fromfiles-options-requirements" href="#sandboxconfig-fromfiles-options-requirements"><code>options.<wbr>requirements</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

| [`SandboxConfig`](#sandboxconfig) · `fromFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-fromfile" href="#sandboxconfig-fromfile"><code>fromFile()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxconfig">SandboxConfig</a>&gt;</code><br><small>静态 · 方法返回</small> | 从单个 TOML 文件创建配置，可同时指定独立的管理员上限。 |
| <a class="api-member" id="sandboxconfig-fromfile-path" href="#sandboxconfig-fromfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 配置文件路径。相对路径以进程当前目录为起点。 |
| <a class="api-member" id="sandboxconfig-fromfile-options" href="#sandboxconfig-fromfile-options"><code>options</code></a><br><code class="api-type">{ requirements?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 可指定独立的管理员策略，省略时只采用配置文件本身的限制。 |
| <a class="api-member" id="sandboxconfig-fromfile-options-requirements" href="#sandboxconfig-fromfile-options-requirements"><code>options.<wbr>requirements</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

| [`SandboxConfig`](#sandboxconfig) · `backend` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-backend" href="#sandboxconfig-backend"><code>backend()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxbackend">SandboxBackend</a>&gt;</code><br><small>方法返回</small> | 按受信配置异步创建对应后端。云后端从 api_key_file 指定的文件读取凭证。 |

| [`SandboxConfig`](#sandboxconfig) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-create" href="#sandboxconfig-create"><code>create()</code></a><br><code class="api-type">Promise&lt;<a href="#sandbox">Sandbox</a>&lt;T&gt;&gt;</code><br><small>方法返回</small> | 用选定的后端和权限模板创建 Sandbox。未启动计算实例。 |
| <a class="api-member" id="sandboxconfig-create-t" href="#sandboxconfig-create-t"><code>T</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束 · 默认 `{}`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxconfig-create-options" href="#sandboxconfig-create-options"><code>options</code></a><br><code class="api-type">Omit&lt;<a href="#sandboxoptions">SandboxOptions</a>&lt;T&gt;, "backend" &#124; "permissions"&gt; &amp; { profile?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 宿主可传入共享选项和 profile。后端与权限由配置决定。 |
| <a class="api-member" id="sandboxconfig-create-options-profile" href="#sandboxconfig-create-options-profile"><code>options.<wbr>profile</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |
| <a class="api-member" id="sandboxconfig-create-options-env" href="#sandboxconfig-create-options-env"><code>options.<wbr>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxconfig-create-options-mounts" href="#sandboxconfig-create-options-mounts"><code>options.<wbr>mounts</code></a><br><code class="api-type"><a href="#mount">Mount</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 要挂载的卷。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandboxconfig-create-options-commands" href="#sandboxconfig-create-options-commands"><code>options.<wbr>commands</code></a><br><code class="api-type"><a href="#command">Command</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandboxconfig-create-options-services" href="#sandboxconfig-create-options-services"><code>options.<wbr>services</code></a><br><code class="api-type">T &amp; <a href="#services">Services</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandboxconfig-create-options-runtimes" href="#sandboxconfig-create-options-runtimes"><code>options.<wbr>runtimes</code></a><br><code class="api-type">readonly (<a href="#runtimekind">RuntimeKind</a> &#124; <a href="#bashruntime">BashRuntime</a> &#124; <a href="#pythonruntime">PythonRuntime</a> &#124; <a href="#noderuntime">NodeRuntime</a>)&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandboxconfig-create-options-identity" href="#sandboxconfig-create-options-identity"><code>options.<wbr>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a> &#124; string</code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandboxconfig-create-options-observer" href="#sandboxconfig-create-options-observer"><code>options.<wbr>observer</code></a><br><code class="api-type"><a href="#observer">Observer</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 同步接收生命周期事件，默认不注册。处理器异常不会中断任务。 |
| <a class="api-member" id="sandboxconfig-create-options-logger" href="#sandboxconfig-create-options-logger"><code>options.<wbr>logger</code></a><br><code class="api-type"><a href="#logger">Logger</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 接收序列化的事件文本，默认关闭。避免将敏感数据放入调用编号。 |
| <a class="api-member" id="sandboxconfig-create-options-plugins" href="#sandboxconfig-create-options-plugins"><code>options.<wbr>plugins</code></a><br><code class="api-type"><a href="#observer">Observer</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](#sandboxoptions)</small> | 附加观测器列表，默认空。按传入顺序在主观测器之后执行。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### Policy {#policy}

`denyRead` 与 `denyWrite` 使用逻辑绝对路径。`allowedDomains` 仅与 `network: "allowlist"` 配合，要求域名列表非空。

<!-- api:Policy -->

类型 · `import type { Policy } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/policy.mts#L2)

| [`Policy`](#policy) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="policy-denyread" href="#policy-denyread"><code>denyRead</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 可选</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="policy-denywrite" href="#policy-denywrite"><code>denyWrite</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 可选</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="policy-network" href="#policy-network"><code>network</code></a><br><code class="api-type">"deny" &#124; "allow" &#124; "allowlist"</code><br><small>字段 · 可选</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="policy-alloweddomains" href="#policy-alloweddomains"><code>allowedDomains</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 可选</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

::: details 完整定义与源码注释

```ts
export type Policy = {
  denyRead?: string[];
  denyWrite?: string[];
  network?: "deny" | "allow" | "allowlist";
  allowedDomains?: string[];
};
```

:::

<!-- /api -->

### SandboxPermissions {#sandboxpermissions}

[权限策略](../concepts/permissions)按路径段匹配。`denies` 可检查读或写，拒绝读取也禁止写入。`intersect` 返回收紧后的策略。内置后端只接受最终网络策略为 `deny` 的任务。

<!-- api:SandboxPermissions -->

类 · `import { SandboxPermissions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/policy.mts#L9)

| [`SandboxPermissions`](#sandboxpermissions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-denyread" href="#sandboxpermissions-denyread"><code>denyRead</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>只读 · 属性</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="sandboxpermissions-denywrite" href="#sandboxpermissions-denywrite"><code>denyWrite</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>只读 · 属性</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="sandboxpermissions-network" href="#sandboxpermissions-network"><code>network</code></a><br><code class="api-type">NonNullable&lt;<a href="#policy">Policy</a>&#91;"network"&#93;&gt;</code><br><small>只读 · 属性</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="sandboxpermissions-alloweddomains" href="#sandboxpermissions-alloweddomains"><code>allowedDomains</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>只读 · 属性</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

| [`SandboxPermissions`](#sandboxpermissions) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-constructor" href="#sandboxpermissions-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>构造</small> | 校验路径、网络模式和域名组合，生成只读策略。 |
| <a class="api-member" id="sandboxpermissions-constructor-options" href="#sandboxpermissions-constructor-options"><code>options</code></a><br><code class="api-type"><a href="#policy">Policy</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 部分策略配置。缺省为禁止网络且无额外文件拒绝规则。 |

| [`SandboxPermissions`](#sandboxpermissions) · `intersect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-intersect" href="#sandboxpermissions-intersect"><code>intersect()</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>方法返回</small> | 合并拒绝路径，网络取更严格的模式。两份白名单没有交集时禁止网络。 |
| <a class="api-member" id="sandboxpermissions-intersect-policy" href="#sandboxpermissions-intersect-policy"><code>policy</code></a><br><code class="api-type"><a href="#policy">Policy</a></code><br><small>参数 · 可选</small> | 追加限制。省略时返回当前策略，显式传空对象会采用默认的 deny 网络模式。 |

| [`SandboxPermissions`](#sandboxpermissions) · `denies` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-denies" href="#sandboxpermissions-denies"><code>denies()</code></a><br><code class="api-type">boolean</code><br><small>方法返回</small> | 判断指定路径是否被策略拒绝。返回假时仍需核对挂载和卷能力。 |
| <a class="api-member" id="sandboxpermissions-denies-path" href="#sandboxpermissions-denies-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要检查的逻辑绝对路径。拒绝父目录也会拒绝其后代。 |
| <a class="api-member" id="sandboxpermissions-denies-write" href="#sandboxpermissions-denies-write"><code>write</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `false`</small> | 默认按读操作检查。设为真时同时检查读拒绝和写拒绝规则。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

## 宿主接口

### Command {#command}

在脚本中按名称调用[宿主命令](../plugins/command)。处理器接收当前 Scope 与字符串参数列表，可返回文本或 `CommandResult`，也可以异步完成。命令使用宿主权限，处理器应检查参数与访问权。

<!-- api:Command -->

类 · `import { Command } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L51)

| [`Command`](#command) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-name" href="#command-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-handler" href="#command-handler"><code>handler</code></a><br><code class="api-type">(scope: <a href="#sessionscope">SessionScope</a>, args: readonly string&#91;&#93;) =&gt; string &#124; <a href="#commandresult">CommandResult</a> &#124; Promise&lt;string &#124; <a href="#commandresult">CommandResult</a>&gt;</code><br><small>只读 · 属性</small> | 宿主回调。接收作用域和参数列表，可同步或异步返回字符串或 CommandResult。仅返回字符串时作为成功的标准输出。 |
| <a class="api-member" id="command-handler-scope" href="#command-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 调用方的受信上下文，包含单次执行合并后的环境变量。 |
| <a class="api-member" id="command-handler-args" href="#command-handler-args"><code>handler.<wbr>args</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 脚本传入的参数，不含命令名。最多 256 项，单项长度上限 8192。宿主需要校验内容和访问权限。 |
| <a class="api-member" id="command-handler-return" href="#command-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">string &#124; <a href="#commandresult">CommandResult</a> &#124; Promise&lt;string &#124; <a href="#commandresult">CommandResult</a>&gt;</code><br><small>返回</small> | 字符串会被转换为成功结果。需要报告错误时返回带退出码的 CommandResult。 |

| [`Command`](#command) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-constructor" href="#command-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#command">Command</a></code><br><small>构造</small> | 将一个受信宿主回调注册为脚本可调用的命令。 |
| <a class="api-member" id="command-constructor-name" href="#command-constructor-name"><code>name</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-constructor-handler" href="#command-constructor-handler"><code>handler</code></a><br><code class="api-type">(scope: <a href="#sessionscope">SessionScope</a>, args: readonly string&#91;&#93;) =&gt; string &#124; <a href="#commandresult">CommandResult</a> &#124; Promise&lt;string &#124; <a href="#commandresult">CommandResult</a>&gt;</code><br><small>参数 · 必填</small> | 宿主回调。接收作用域和参数列表，可同步或异步返回字符串或 CommandResult。仅返回字符串时作为成功的标准输出。 |
| <a class="api-member" id="command-constructor-handler-scope" href="#command-constructor-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 调用方的受信上下文，包含单次执行合并后的环境变量。 |
| <a class="api-member" id="command-constructor-handler-args" href="#command-constructor-handler-args"><code>handler.<wbr>args</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 脚本传入的参数，不含命令名。最多 256 项，单项长度上限 8192。宿主需要校验内容和访问权限。 |
| <a class="api-member" id="command-constructor-handler-return" href="#command-constructor-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">string &#124; <a href="#commandresult">CommandResult</a> &#124; Promise&lt;string &#124; <a href="#commandresult">CommandResult</a>&gt;</code><br><small>返回</small> | 字符串会被转换为成功结果。需要报告错误时返回带退出码的 CommandResult。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### CommandResult {#commandresult}

字符串输出是必填项。处理器返回对象时至少提供 `stdout`，没有输出时传空字符串。`stderr` 和 `exitCode` 可以省略。

<!-- api:CommandResult -->

类型 · `import type { CommandResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L40)

| [`CommandResult`](#commandresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commandresult-stdout" href="#commandresult-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。 |
| <a class="api-member" id="commandresult-stderr" href="#commandresult-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 标准错误文本。命令回调未提供时使用空字符串。非空也可能正常退出。 |
| <a class="api-member" id="commandresult-exitcode" href="#commandresult-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 退出状态。0 表示成功，非零值要检查标准错误。命令回调省略时按 0 处理。 |

::: details 完整定义与源码注释

```ts
/** Output of a host command. A nonzero exit status indicates a command failure. */
export type CommandResult = {
  stdout: string;
  stderr?: string;
  exitCode?: number;
};
```

:::

<!-- /api -->

### Services {#services}

按名称组织服务回调。`session.call` 从泛型注册表推断输入和返回类型，调用者传入的数据仍需运行时校验。服务只在宿主执行。

<!-- api:Services -->

类型 · `import type { Services } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L70)

| [`Services`](#services) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="services-value" href="#services-value"><code>Services</code></a><br><code class="api-type">Record&lt;string, (scope: <a href="#sessionscope">SessionScope</a>, input: any) =&gt; any&gt;</code><br><small>类型</small> | 以服务名为键的映射。函数接收当前会话作用域与业务输入，返回值可同步或异步。 |
| <a class="api-member" id="services-handler-scope" href="#services-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | SDK 注入的会话作用域，含默认的会话环境。 |
| <a class="api-member" id="services-handler-input" href="#services-handler-input"><code>handler.<wbr>input</code></a><br><code class="api-type">any</code><br><small>参数 · 必填 · 调用约定</small> | 由调用者传给 call 的业务数据。宿主负责校验。 |
| <a class="api-member" id="services-handler-return" href="#services-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">any</code><br><small>返回 · 调用约定</small> | 可返回普通值或可等待的结果。call 会等待并保留具体服务的返回类型。 |

::: details 完整定义与源码注释

```ts
/** Host-only functions callable through the session API. Script access requires an explicit Command. */
export type Services = Record<
  string,
  (scope: SessionScope, input: any) => any
>;
```

:::

<!-- /api -->

### Observer {#observer}

用 `record` 同步接收[生命周期事件](../plugins/observer)。`execution.start` 在入队时产生，`execution.end` 带有 `status` 和包括排队时间的 `elapsedMs`。多个观察者可放入 `plugins`。

<!-- api:Observer -->

接口 · `import type { Observer } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L111)

| [`Observer`](#observer) · `record` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="observer-record" href="#observer-record"><code>record()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 同步消费一次生命周期通知。慢操作宜交给外部队列。 |
| <a class="api-member" id="observer-record-event" href="#observer-record-event"><code>event</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, unknown&gt;&gt;</code><br><small>参数 · 必填</small> | 只包含生命周期元数据的事件对象，字段随 op 变化。 |
| <a class="api-member" id="observer-record-event-op" href="#observer-record-event-op"><code>event.<wbr>op</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="observer-record-event-backend" href="#observer-record-event-backend"><code>event.<wbr>backend</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="observer-record-event-sandboxid" href="#observer-record-event-sandboxid"><code>event.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="observer-record-event-instanceid" href="#observer-record-event-instanceid"><code>event.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 可选 · 调用约定</small> | instance.open 记录的后端实例号。具体后端可能不提供。 |
| <a class="api-member" id="observer-record-event-callid" href="#observer-record-event-callid"><code>event.<wbr>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | execution.start 和 execution.end 中用于关联同一次执行的编号。 |
| <a class="api-member" id="observer-record-event-kind" href="#observer-record-event-kind"><code>event.<wbr>kind</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | execution.start 中要运行的语言名称。 |
| <a class="api-member" id="observer-record-event-elapsedms" href="#observer-record-event-elapsedms"><code>event.<wbr>elapsedMs</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | execution.end 中从提交到结束的耗时毫秒数，包含排队时间。 |
| <a class="api-member" id="observer-record-event-status" href="#observer-record-event-status"><code>event.<wbr>status</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | execution.end 中的最终状态，可取 succeeded、failed、cancelled 或 timed_out。 |

::: details 完整定义与源码注释

```ts
/** Receive lifecycle metadata synchronously. Enqueue slow telemetry outside the execution path. */
export interface Observer {
  record(event: Readonly<Record<string, unknown>>): void;
}
```

:::

<!-- /api -->

### Logger {#logger}

`info` 接收包含事件元数据的 JSON 文本。与 [Observer](../plugins/observer) 不同，日志器接收序列化后的字符串。建议交给有容量限制的队列处理慢速写入。

<!-- api:Logger -->

接口 · `import type { Logger } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L115)

| [`Logger`](#logger) · `info` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="logger-info" href="#logger-info"><code>info()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 记录一次事件。日志写入失败不会中断调用。 |
| <a class="api-member" id="logger-info-message" href="#logger-info-message"><code>message</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已序列化的 JSON 事件，内容与 Observer.record 接收的元数据一致。 |

::: details 完整定义与源码注释

```ts
/** Accept a JSON event string. Do not put secrets in application-supplied IDs. */
export interface Logger {
  info(message: string): void;
}
```

:::

<!-- /api -->

## 卷与文件

`Volume` 的路径相对于挂载根目录。`SandboxSession` 的路径是含挂载名的逻辑绝对路径。

### Mount {#mount}

把 [Volume](../volumes/volume) 绑定到唯一的逻辑顶层路径。`target` 例如 `/input`，`source` 是宿主卷。`writable` 只说明卷具备某种修改能力，会话策略仍会进一步限制访问。`/workspace` 只能在 `spawn` 时指定。

<!-- api:Mount -->

类 · `import { Mount } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L110)

| [`Mount`](#mount) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="mount-target" href="#mount-target"><code>target</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 唯一的顶层绝对路径，例如 /input。目录名以小写字母开头，不能覆盖保留的系统目录。 |
| <a class="api-member" id="mount-source" href="#mount-source"><code>source</code></a><br><code class="api-type"><a href="#volume">Volume</a></code><br><small>只读 · 属性</small> | 提供内容与操作能力的卷实例。复用同一个对象可能让多个会话看到同一批数据。 |
| <a class="api-member" id="mount-writable" href="#mount-writable"><code>writable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 当源卷至少开放一种修改操作时为真。仍需核对具体操作和路径权限。 |

| [`Mount`](#mount) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="mount-constructor" href="#mount-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#mount">Mount</a></code><br><small>构造</small> | 把卷暴露到一个逻辑根路径。 |
| <a class="api-member" id="mount-constructor-target" href="#mount-constructor-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 唯一的顶层绝对路径，例如 /input。目录名以小写字母开头，不能覆盖保留的系统目录。 |
| <a class="api-member" id="mount-constructor-source" href="#mount-constructor-source"><code>source</code></a><br><code class="api-type"><a href="#volume">Volume</a></code><br><small>参数 · 必填</small> | 提供内容与操作能力的卷实例。复用同一个对象可能让多个会话看到同一批数据。 |

::: details 完整定义与源码注释

```ts
/** Attach a volume at a single absolute top-level path. Bind the private workspace at spawn time. */
export declare class Mount {
  readonly target: string;
  readonly source: Volume;
  constructor(target: string, source: Volume);
  get writable(): boolean;
}
```

:::

<!-- /api -->

### Volume {#volume}

[自定义卷](../volumes/custom)实现相对路径的列举与字节读取。根目录用空字符串表示，子目录名称带尾斜线。默认元数据和范围读取会先读完整文件。写操作默认拒绝，开放写入时同时实现版本校验与对应的能力标记。

<!-- api:Volume -->

类 · `import { Volume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L74)

**方法索引**　[`listDir`](#volume-listdir) · [`read`](#volume-read) · [`stat`](#volume-stat) · [`readRange`](#volume-readrange) · [`commit`](#volume-commit) · [`unlink`](#volume-unlink) · [`rename`](#volume-rename) · [`mkdir`](#volume-mkdir) · [`rmdir`](#volume-rmdir)

| [`Volume`](#volume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-capabilities" href="#volume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`Volume`](#volume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-listdir" href="#volume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="volume-listdir-path" href="#volume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

| [`Volume`](#volume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-read" href="#volume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="volume-read-path" href="#volume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-read-options" href="#volume-read-options"><code>options</code></a><br><code class="api-type"><a href="#readoptions">ReadOptions</a></code><br><small>参数 · 必填</small> | 传入 maxBytes 控制可读的字节上限。 |

| [`Volume`](#volume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-stat" href="#volume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="#filestat">FileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="volume-stat-path" href="#volume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`Volume`](#volume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-readrange" href="#volume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="volume-readrange-path" href="#volume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-readrange-offset" href="#volume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="volume-readrange-length" href="#volume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`Volume`](#volume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-commit" href="#volume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="volume-commit-path" href="#volume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-commit-content" href="#volume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="volume-commit-opts" href="#volume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="#commitoptions">CommitOptions</a></code><br><small>参数 · 必填</small> | 必须显式给出 version，区分创建和覆盖。 |

| [`Volume`](#volume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-unlink" href="#volume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="volume-unlink-path" href="#volume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`Volume`](#volume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rename" href="#volume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="volume-rename-source" href="#volume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="volume-rename-target" href="#volume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

| [`Volume`](#volume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-mkdir" href="#volume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="volume-mkdir-path" href="#volume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`Volume`](#volume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rmdir" href="#volume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="volume-rmdir-path" href="#volume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### VolumeCapabilities {#volumecapabilities}

声明卷允许的[八种操作](../volumes/capabilities)。默认只允许读和列目录。创建、覆盖、删除、改名及目录操作分别授权，允许覆盖已有文件不会自动允许创建。 `readOnly()` 与 `readWrite()` 是常用预设。

<!-- api:VolumeCapabilities -->

类 · `import { VolumeCapabilities } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L31)

| [`VolumeCapabilities`](#volumecapabilities) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read" href="#volumecapabilities-read"><code>read</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 读取已有文件的内容。默认开启。 |
| <a class="api-member" id="volumecapabilities-listdir" href="#volumecapabilities-listdir"><code>listDir</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。 |
| <a class="api-member" id="volumecapabilities-write" href="#volumecapabilities-write"><code>write</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 覆盖已有文件，提交时需提供旧版本。默认关闭。 |
| <a class="api-member" id="volumecapabilities-create" href="#volumecapabilities-create"><code>create</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 新建文件。与覆盖已有文件的权限分开，默认关闭。 |
| <a class="api-member" id="volumecapabilities-delete" href="#volumecapabilities-delete"><code>delete</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。 |
| <a class="api-member" id="volumecapabilities-mkdir" href="#volumecapabilities-mkdir"><code>mkdir</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 在已有目录下创建子目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rmdir" href="#volumecapabilities-rmdir"><code>rmdir</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 移除空目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rename" href="#volumecapabilities-rename"><code>rename</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 在同一个卷内更改路径。不能跨挂载移动，默认关闭。 |
| <a class="api-member" id="volumecapabilities-writable" href="#volumecapabilities-writable"><code>writable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 六种修改权限中任意一种为真就返回真。不能据此推断某个具体操作已获准。 |

| [`VolumeCapabilities`](#volumecapabilities) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-constructor" href="#volumecapabilities-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>构造</small> | 在默认只读能力上逐项启用或关闭操作。 |
| <a class="api-member" id="volumecapabilities-constructor-options" href="#volumecapabilities-constructor-options"><code>options</code></a><br><code class="api-type">Partial&lt;Record&lt;<a href="#capability">Capability</a>, boolean&gt;&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 按操作名称传入布尔值，只覆盖提供的项。未知名称和非布尔值会被拒绝。 |

| [`VolumeCapabilities`](#volumecapabilities) · `readOnly` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-readonly" href="#volumecapabilities-readonly"><code>readOnly()</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>静态 · 方法返回</small> | 生成只允许读取与列目录的能力对象。 |

| [`VolumeCapabilities`](#volumecapabilities) · `readWrite` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-readwrite" href="#volumecapabilities-readwrite"><code>readWrite()</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>静态 · 方法返回</small> | 生成八项操作全部开启的能力对象。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### Capability {#capability}

单项文件操作的字符串联合类型，构造 `VolumeCapabilities` 时用作选项键名。

<!-- api:Capability -->

类型 · `import type { Capability } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L21)

| [`Capability`](#capability) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="capability-value" href="#capability-value"><code>Capability</code></a><br><code class="api-type">"read" &#124; "listDir" &#124; "create" &#124; "write" &#124; "delete" &#124; "rename" &#124; "mkdir" &#124; "rmdir"</code><br><small>类型</small> | 一个卷操作的字面量名称。可用在 VolumeCapabilities 的构造选项中。 |
| <a class="api-member" id="capability-read" href="#capability-read"><code>read</code></a><br><code class="api-type">"read"</code><br><small>取值</small> | 读取已有文件的内容。默认开启。 |
| <a class="api-member" id="capability-listdir" href="#capability-listdir"><code>listDir</code></a><br><code class="api-type">"listDir"</code><br><small>取值</small> | 列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。 |
| <a class="api-member" id="capability-create" href="#capability-create"><code>create</code></a><br><code class="api-type">"create"</code><br><small>取值</small> | 新建文件。与覆盖已有文件的权限分开，默认关闭。 |
| <a class="api-member" id="capability-write" href="#capability-write"><code>write</code></a><br><code class="api-type">"write"</code><br><small>取值</small> | 覆盖已有文件，提交时需提供旧版本。默认关闭。 |
| <a class="api-member" id="capability-delete" href="#capability-delete"><code>delete</code></a><br><code class="api-type">"delete"</code><br><small>取值</small> | 删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。 |
| <a class="api-member" id="capability-rename" href="#capability-rename"><code>rename</code></a><br><code class="api-type">"rename"</code><br><small>取值</small> | 在同一个卷内更改路径。不能跨挂载移动，默认关闭。 |
| <a class="api-member" id="capability-mkdir" href="#capability-mkdir"><code>mkdir</code></a><br><code class="api-type">"mkdir"</code><br><small>取值</small> | 在已有目录下创建子目录，默认关闭。 |
| <a class="api-member" id="capability-rmdir" href="#capability-rmdir"><code>rmdir</code></a><br><code class="api-type">"rmdir"</code><br><small>取值</small> | 移除空目录，默认关闭。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### Options {#options}

[内存卷](#memoryvolume)和[目录卷](#directoryvolume)共用的构造选项。要允许写入，在 `capabilities` 中显式指定。

<!-- api:Options -->

类型 · `import type { Options } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L128)

| [`Options`](#options) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="options-capabilities" href="#options-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>字段 · 可选</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

::: details 完整定义与源码注释

```ts
export type Options = {
  capabilities?: VolumeCapabilities;
};
```

:::

<!-- /api -->

### FileStat {#filestat}

卷的元数据。目录标志区分目录和文件，`size` 以字节计，`version` 用于提交时检查内容是否已变化。未提供的值表示未知。

<!-- api:FileStat -->

类型 · `import type { FileStat } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L20)

| [`FileStat`](#filestat) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="filestat-isdir" href="#filestat-isdir"><code>isDir</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 目录标志。普通文件为假，TypeScript 可省略。 |
| <a class="api-member" id="filestat-size" href="#filestat-size"><code>size</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 文件的字节数。未知时留空，0 表示空文件。 |
| <a class="api-member" id="filestat-version" href="#filestat-version"><code>version</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 当前内容版本。允许覆盖的文件需要稳定的非空版本，后续提交用它检测并发修改。 |

::: details 完整定义与源码注释

```ts
/** Optional byte size and version token used for range reads and conditional updates. */
export type FileStat = {
  isDir?: boolean;
  size?: number;
  version?: string;
};
```

:::

<!-- /api -->

### ReadOptions {#readoptions}

`maxBytes` 是单次读取允许的最大字节数。超出时读取失败，避免把截断内容作为完整文件返回。

<!-- api:ReadOptions -->

类型 · `import type { ReadOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L17)

| [`ReadOptions`](#readoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="readoptions-maxbytes" href="#readoptions-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 本次读取允许返回的最大字节数。超过该值时应使调用失败。 |

::: details 完整定义与源码注释

```ts
export type ReadOptions = {
  maxBytes: number;
};
```

:::

<!-- /api -->

### CommitOptions {#commitoptions}

`version` 为字符串时只更新该版本，传 `null` 时只允许新建。自定义卷应在数据源上原子检查版本。

<!-- api:CommitOptions -->

类型 · `import type { CommitOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L18)

| [`CommitOptions`](#commitoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commitoptions-version" href="#commitoptions-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>字段 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

::: details 完整定义与源码注释

```ts
export type CommitOptions = {
  version: string | null;
};
```

:::

<!-- /api -->

### MemoryVolume {#memoryvolume}

以相对路径到内容的映射初始化[内存卷](../volumes/memory)，文本按 UTF-8 编码。默认只读。复用同一可写对象会共享后续修改。需要任务隔离时为每个会话创建新卷。

<!-- api:MemoryVolume -->

类 · `import { MemoryVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L130)

**方法索引**　[`constructor`](#memoryvolume-constructor) · [`stat`](#memoryvolume-stat) · [`readRange`](#memoryvolume-readrange) · [`listDir`](#memoryvolume-listdir) · [`read`](#memoryvolume-read) · [`commit`](#memoryvolume-commit) · [`unlink`](#memoryvolume-unlink) · [`mkdir`](#memoryvolume-mkdir) · [`rmdir`](#memoryvolume-rmdir) · [`rename`](#memoryvolume-rename)

| [`MemoryVolume`](#memoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-capabilities" href="#memoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](#volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`MemoryVolume`](#memoryvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-constructor" href="#memoryvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#memoryvolume">MemoryVolume</a></code><br><small>构造</small> | 建立内存文件树。释放最后一个引用后数据不会持久保存。 |
| <a class="api-member" id="memoryvolume-constructor-files" href="#memoryvolume-constructor-files"><code>files</code></a><br><code class="api-type">Record&lt;string, string &#124; Uint8Array&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 卷内相对路径到文本或字节内容的映射。默认空，文本按 UTF-8 编码并自动建立父目录。 |
| <a class="api-member" id="memoryvolume-constructor-opts" href="#memoryvolume-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="#options">Options</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可通过 capabilities 指定允许的卷操作。省略时只允许读与列目录。 |

| [`MemoryVolume`](#memoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-stat" href="#memoryvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="#filestat">FileStat</a>&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="memoryvolume-stat-path" href="#memoryvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`MemoryVolume`](#memoryvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-readrange" href="#memoryvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="memoryvolume-readrange-path" href="#memoryvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-readrange-offset" href="#memoryvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="memoryvolume-readrange-length" href="#memoryvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`MemoryVolume`](#memoryvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-listdir" href="#memoryvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="memoryvolume-listdir-path" href="#memoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

| [`MemoryVolume`](#memoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-read" href="#memoryvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="memoryvolume-read-path" href="#memoryvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-read-maxbytes" href="#memoryvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `ReadOptions` 内 · 可选 · 默认 `limit`</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

| [`MemoryVolume`](#memoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-commit" href="#memoryvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="memoryvolume-commit-path" href="#memoryvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-commit-content" href="#memoryvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="memoryvolume-commit-version" href="#memoryvolume-commit-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>参数 · `CommitOptions` 内 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

| [`MemoryVolume`](#memoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-unlink" href="#memoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="memoryvolume-unlink-path" href="#memoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`MemoryVolume`](#memoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-mkdir" href="#memoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="memoryvolume-mkdir-path" href="#memoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`MemoryVolume`](#memoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rmdir" href="#memoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="memoryvolume-rmdir-path" href="#memoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`MemoryVolume`](#memoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rename" href="#memoryvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="memoryvolume-rename-source" href="#memoryvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="memoryvolume-rename-target" href="#memoryvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### DirectoryVolume {#directoryvolume}

把已存在的私有宿主目录映射成[目录卷](../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本通过同步视图访问，宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `import { DirectoryVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/directory.mts#L16)

**方法索引**　[`constructor`](#directoryvolume-constructor) · [`stat`](#directoryvolume-stat) · [`readRange`](#directoryvolume-readrange) · [`listDir`](#directoryvolume-listdir) · [`read`](#directoryvolume-read) · [`commit`](#directoryvolume-commit) · [`mkdir`](#directoryvolume-mkdir) · [`rmdir`](#directoryvolume-rmdir) · [`unlink`](#directoryvolume-unlink) · [`rename`](#directoryvolume-rename)

| [`DirectoryVolume`](#directoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-capabilities" href="#directoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](#volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="directoryvolume-root" href="#directoryvolume-root"><code>root</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 解析后的宿主根目录。调用方需保证执行期间该目录内的条目不会被外部进程替换。 |

| [`DirectoryVolume`](#directoryvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-constructor" href="#directoryvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#directoryvolume">DirectoryVolume</a></code><br><small>构造</small> | 将一个宿主目录映射成卷。默认只读。 |
| <a class="api-member" id="directoryvolume-constructor-root" href="#directoryvolume-constructor-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。 |
| <a class="api-member" id="directoryvolume-constructor-opts" href="#directoryvolume-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="#options">Options</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可通过 capabilities 指定允许的卷操作。省略时只允许读与列目录。 |

| [`DirectoryVolume`](#directoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-stat" href="#directoryvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="#filestat">FileStat</a>&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="directoryvolume-stat-path" href="#directoryvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-readrange" href="#directoryvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="directoryvolume-readrange-path" href="#directoryvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-readrange-offset" href="#directoryvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="directoryvolume-readrange-length" href="#directoryvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`DirectoryVolume`](#directoryvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-listdir" href="#directoryvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="directoryvolume-listdir-path" href="#directoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

| [`DirectoryVolume`](#directoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-read" href="#directoryvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="directoryvolume-read-path" href="#directoryvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-read-maxbytes" href="#directoryvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `ReadOptions` 内 · 可选 · 默认 `limit`</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

| [`DirectoryVolume`](#directoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-commit" href="#directoryvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="directoryvolume-commit-path" href="#directoryvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-commit-content" href="#directoryvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="directoryvolume-commit-version" href="#directoryvolume-commit-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>参数 · `CommitOptions` 内 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

| [`DirectoryVolume`](#directoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-mkdir" href="#directoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="directoryvolume-mkdir-path" href="#directoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rmdir" href="#directoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="directoryvolume-rmdir-path" href="#directoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-unlink" href="#directoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="directoryvolume-unlink-path" href="#directoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rename" href="#directoryvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="directoryvolume-rename-source" href="#directoryvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="directoryvolume-rename-target" href="#directoryvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### HttpVolume {#httpvolume}

将固定 URL 映射为[只读远程文件](../volumes/http)。列目录从映射读取，下载由宿主发起，拒绝自动跳转。请求头会应用到该卷的所有地址，请只配置受信来源。

<!-- api:HttpVolume -->

类 · `import { HttpVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L217)

**方法索引**　[`constructor`](#httpvolume-constructor) · [`stat`](#httpvolume-stat) · [`readRange`](#httpvolume-readrange) · [`commit`](#httpvolume-commit) · [`unlink`](#httpvolume-unlink) · [`rename`](#httpvolume-rename) · [`mkdir`](#httpvolume-mkdir) · [`rmdir`](#httpvolume-rmdir) · [`listDir`](#httpvolume-listdir) · [`read`](#httpvolume-read)

| [`HttpVolume`](#httpvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-capabilities" href="#httpvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](#volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`HttpVolume`](#httpvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-constructor" href="#httpvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#httpvolume">HttpVolume</a></code><br><small>构造</small> | 建立只读 URL 映射。内置下载器不跟随重定向。 |
| <a class="api-member" id="httpvolume-constructor-files" href="#httpvolume-constructor-files"><code>files</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>参数 · 必填</small> | 卷内文件名到受信 HTTP(S) URL 的固定映射。目录从文件名推导，读取时由宿主下载。 |
| <a class="api-member" id="httpvolume-constructor-options" href="#httpvolume-constructor-options"><code>options</code></a><br><code class="api-type">{ headers?: Record&lt;string, string&gt;; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 外部下载选项，默认不额外添加请求头。 |
| <a class="api-member" id="httpvolume-constructor-options-headers" href="#httpvolume-constructor-options-headers"><code>options.<wbr>headers</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>字段 · 可选</small> | 由宿主发送的 HTTP 头。不要对多个不同信任域共用敏感头。 |

| [`HttpVolume`](#httpvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-stat" href="#httpvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="#filestat">FileStat</a>&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="httpvolume-stat-path" href="#httpvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-readrange" href="#httpvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="httpvolume-readrange-path" href="#httpvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-readrange-offset" href="#httpvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="httpvolume-readrange-length" href="#httpvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`HttpVolume`](#httpvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-commit" href="#httpvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="httpvolume-commit-path" href="#httpvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-commit-content" href="#httpvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="httpvolume-commit-opts" href="#httpvolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="#commitoptions">CommitOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 必须显式给出 version，区分创建和覆盖。 |

| [`HttpVolume`](#httpvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-unlink" href="#httpvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="httpvolume-unlink-path" href="#httpvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rename" href="#httpvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="httpvolume-rename-source" href="#httpvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="httpvolume-rename-target" href="#httpvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

| [`HttpVolume`](#httpvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-mkdir" href="#httpvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="httpvolume-mkdir-path" href="#httpvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rmdir" href="#httpvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](#volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="httpvolume-rmdir-path" href="#httpvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-listdir" href="#httpvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="httpvolume-listdir-path" href="#httpvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

| [`HttpVolume`](#httpvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-read" href="#httpvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="httpvolume-read-path" href="#httpvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-read-maxbytes" href="#httpvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `ReadOptions` 内 · 必填</small> | 读取此 URL 时允许返回的最大字节数。必须传入，超限时读取失败。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### MissingFile {#missingfile}

卷提供方用此错误标记文件或目录不存在。会话可据此切换到新建流程。权限不足、网络失败和版本冲突应保留各自的错误。

<!-- api:MissingFile -->

类 · `import { MissingFile } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L72)

| [`MissingFile`](#missingfile) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="missingfile-name" href="#missingfile-name"><code>name</code></a><br><code class="api-type">string</code><br><small>属性 · 调用约定</small> | 继承自 Error 的异常名称，不应仅靠该字符串判断异常类别。 |
| <a class="api-member" id="missingfile-message" href="#missingfile-message"><code>message</code></a><br><code class="api-type">string</code><br><small>属性 · 调用约定</small> | 异常携带的文件名或路径提示。用 instanceof MissingFile 区分缺失文件与权限等其他错误。 |
| <a class="api-member" id="missingfile-stack" href="#missingfile-stack"><code>stack</code></a><br><code class="api-type">string</code><br><small>属性 · 可选 · 调用约定</small> | 运行环境提供的调用栈，可用于宿主诊断。 |
| <a class="api-member" id="missingfile-cause" href="#missingfile-cause"><code>cause</code></a><br><code class="api-type">unknown</code><br><small>属性 · 可选 · 调用约定</small> | 可选的原始错误，由构造时传入的错误选项决定。 |

::: details 完整定义与源码注释

```ts
export declare class MissingFile extends Error {}
```

:::

<!-- /api -->

### limit {#limit}

数值为 `32 * 1024 * 1024`，即 33,554,432 字节。对应默认文件读取上限、上传上限和单卷同步容量。脚本输出默认限制为 1 MiB。

<!-- api:limit -->

常量 · `import { limit } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L1)

| [`limit`](#limit) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="limit-value" href="#limit-value"><code>limit</code></a><br><code class="api-type">number</code><br><small>常量</small> | 32 MiB（33,554,432 字节）。用于内置文件读取、上传和同步快照等容量检查。 |

::: details 完整定义与源码注释

```ts
export declare const limit: number;
```

:::

<!-- /api -->

### check {#check}

检查相对 POSIX 路径并原样返回。拒绝空段、`.`、`..`、反斜线和控制字符。

<!-- api:check -->

函数 · `import { check } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L2)

| [`check`](#check) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="check-p" href="#check-p"><code>p</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要检查的相对 POSIX 路径。拒绝绝对路径、空路径段、点段、反斜线和控制字符。 |
| <a class="api-member" id="check-return" href="#check-return"><code>返回值</code></a><br><code class="api-type">string</code><br><small>返回</small> | 合法路径按原样返回。校验失败时抛出异常。 |

::: details 完整定义与源码注释

```ts
export declare function check(p: string): string;
```

:::

<!-- /api -->

### digest {#digest}

对字节数组异步计算 SHA-256，返回 64 位小写十六进制字符串。

<!-- api:digest -->

函数 · `import { digest } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L11)

| [`digest`](#digest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="digest-data" href="#digest-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 参与散列的原始字节。处理文本时先选择一致的字符编码。 |
| <a class="api-member" id="digest-return" href="#digest-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>返回</small> | SHA-256 小写十六进制摘要，共 64 个字符。相同内容得到相同版本。 |

::: details 完整定义与源码注释

```ts
export declare function digest(data: Uint8Array): Promise<string>;
```

:::

<!-- /api -->

## 运行协议

[Runner 协议](../concepts/protocol) 定义后端与宿主之间的请求、响应和回调。

### Tree {#tree}

卷内相对路径到内容的映射。文件用 Base64 表示，目录为 `null`。

<!-- api:Tree -->

类型 · `import type { Tree } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L71)

| [`Tree`](#tree) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="tree-value" href="#tree-value"><code>Tree</code></a><br><code class="api-type">Record&lt;string, string &#124; null&gt;</code><br><small>类型</small> | 键是卷内相对 POSIX 路径。值为 Base64 字符串时表示文件，null 表示目录，空字符串表示零字节文件。 |

::: details 完整定义与源码注释

```ts
export type Tree = Record<string, string | null>;
```

:::

<!-- /api -->

### Frame {#frame}

单次执行请求。`timeout` 以秒计，`maxOutput` 以字节计。`trees` 使用不带斜线的挂载名，`live` 指定实时访问的卷。

<!-- api:Frame -->

类型 · `import type { Frame } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L73)

| [`Frame`](#frame) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="frame-protocol" href="#frame-protocol"><code>protocol</code></a><br><code class="api-type">1 &#124; 2 &#124; 3</code><br><small>字段 · 必填</small> | 协议版本与 kind 必须配对。1 用于 Bash 和 Python，2 用于 JavaScript，3 用于 TypeScript。 |
| <a class="api-member" id="frame-kind" href="#frame-kind"><code>kind</code></a><br><code class="api-type">"bash" &#124; "python" &#124; "js" &#124; "ts"</code><br><small>字段 · 必填</small> | 本次使用的入口。bash 和 python 只使用协议 1，js 使用协议 2，ts 使用协议 3。 |
| <a class="api-member" id="frame-env" href="#frame-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 合并后的显式环境映射。省略时不额外注入变量。 |
| <a class="api-member" id="frame-code" href="#frame-code"><code>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 交给目标语言解释器的一段源码。文件通过工作区传递。 |
| <a class="api-member" id="frame-timeout" href="#frame-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 本次执行的超时秒数。运行器应在超时后结束本次任务。 |
| <a class="api-member" id="frame-maxoutput" href="#frame-maxoutput"><code>maxOutput</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 标准输出和标准错误合计允许返回的字节上限。 |
| <a class="api-member" id="frame-commands" href="#frame-commands"><code>commands</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 脚本可使用的宿主命令名列表。具体处理函数留在宿主。 |
| <a class="api-member" id="frame-trees" href="#frame-trees"><code>trees</code></a><br><code class="api-type">Record&lt;string, <a href="#tree">Tree</a>&gt;</code><br><small>字段 · 必填</small> | 以不带开头斜线的挂载名为键，值为该卷过滤后的完整暂存树。 |
| <a class="api-member" id="frame-live" href="#frame-live"><code>live</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 按需访问的服务卷名列表，不带开头斜线。通过 Dispatch 请求宿主读取。 |
| <a class="api-member" id="frame-writable" href="#frame-writable"><code>writable</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 本次允许回写的暂存卷名列表。每项修改仍须通过权限与版本校验。 |
| <a class="api-member" id="frame-denywrite" href="#frame-denywrite"><code>denyWrite</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 禁止修改的逻辑路径及其子树。包括读拒绝和显式写拒绝两部分。 |

::: details 完整定义与源码注释

```ts
/** Use v1 for Bash/Python, v2 for JavaScript and v3 for TypeScript. Trees contain Base64 files and null directories. */
export type Frame = (
  | {
      protocol: 1;
      kind: "bash" | "python";
    }
  | {
      protocol: 2;
      kind: "js";
    }
  | {
      protocol: 3;
      kind: "ts";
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

:::

<!-- /api -->

### Reply {#reply}

执行句柄直接返回的结果。同步模式下，只在成功时处理回写。若返回某个卷，必须包含它的完整最终视图。省略整个卷表示保持原样。

<!-- api:Reply -->

类型 · `import type { Reply } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L90)

| [`Reply`](#reply) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="reply-stdout" href="#reply-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](#commandresult)</small> | 标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。 |
| <a class="api-member" id="reply-stderr" href="#reply-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](#commandresult)</small> | 返回的标准错误文本，没有内容时也应传入空字符串。 |
| <a class="api-member" id="reply-exitcode" href="#reply-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填 · 来自 [CommandResult](#commandresult)</small> | 运行器报告的退出状态，0 代表成功。不能省略该字段。 |
| <a class="api-member" id="reply-timedout" href="#reply-timedout"><code>timedOut</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 是否因超时结束，默认假。内置运行时以 124 表示超时，脚本应避免自行使用该退出码。 |
| <a class="api-member" id="reply-trees" href="#reply-trees"><code>trees</code></a><br><code class="api-type">Record&lt;string, <a href="#tree">Tree</a>&gt;</code><br><small>字段 · 可选</small> | 成功执行后按挂载名返回发生变化的完整文件树。缺项表示不更新该卷，空树可能删除其中的原有文件。 |

::: details 完整定义与源码注释

```ts
/** A successful staged update returns a complete tree for each changed mount. */
export type Reply = Required<CommandResult> & {
  timedOut?: boolean;
  trees?: Record<string, Tree>;
};
```

:::

<!-- /api -->

### Dispatch {#dispatch}

运行期间向宿主分派 `command` 或 `volume` 请求。返回值的实际结构取决于操作，调用者需检查响应或处理拒绝。

<!-- api:Dispatch -->

类型 · `import type { Dispatch } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L94)

| [`Dispatch`](#dispatch) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dispatch-frame" href="#dispatch-frame"><code>frame</code></a><br><code class="api-type">Record&lt;string, any&gt;</code><br><small>参数 · 必填</small> | 来自运行器的回调请求。op 为 command 时传 name、args，为 volume 时传 method、path 及读写参数。 |
| <a class="api-member" id="dispatch-return" href="#dispatch-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>返回</small> | 异步返回命令结果或卷操作结果。未知操作、未授权命令或不可用的卷会使调用失败。 |
| <a class="api-member" id="dispatch-frame-op" href="#dispatch-frame-op"><code>frame.<wbr>op</code></a><br><code class="api-type">"command" &#124; "volume"</code><br><small>字段 · 必填 · 调用约定</small> | 选择宿主命令回调或在线卷操作，其他值会被拒绝。 |
| <a class="api-member" id="dispatch-frame-name" href="#dispatch-frame-name"><code>frame.<wbr>name</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | command 请求必须指定已注册的命令名称。 |
| <a class="api-member" id="dispatch-frame-args" href="#dispatch-frame-args"><code>frame.<wbr>args</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 可选 · 调用约定</small> | command 请求的字符串参数数组，最多 256 项，每项最多 8192 个字符。 |
| <a class="api-member" id="dispatch-frame-path" href="#dispatch-frame-path"><code>frame.<wbr>path</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | volume 请求要访问的逻辑绝对路径，挂载必须支持实时访问。 |
| <a class="api-member" id="dispatch-frame-method" href="#dispatch-frame-method"><code>frame.<wbr>method</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | volume 请求的具体操作，例如 list、stat 或 read。每个操作单独校验权限。 |
| <a class="api-member" id="dispatch-frame-offset" href="#dispatch-frame-offset"><code>frame.<wbr>offset</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 分段读取或写入的起始字节偏移，从 0 开始。 |
| <a class="api-member" id="dispatch-frame-length" href="#dispatch-frame-length"><code>frame.<wbr>length</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 分段读取希望获得的最大字节数。 |
| <a class="api-member" id="dispatch-frame-size" href="#dispatch-frame-size"><code>frame.<wbr>size</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | truncate 操作指定的目标文件字节数。 |
| <a class="api-member" id="dispatch-frame-to" href="#dispatch-frame-to"><code>frame.<wbr>to</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | rename 操作的目标逻辑路径。必须在同一挂载内。 |
| <a class="api-member" id="dispatch-frame-data" href="#dispatch-frame-data"><code>frame.<wbr>data</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | write 操作要写入的 Base64 字节内容。 |

::: details 完整定义与源码注释

```ts
export type Dispatch = (frame: Record<string, any>) => Promise<unknown>;
```

:::

<!-- /api -->

### Execution {#execution}

一次成功打开的句柄。`run` 接收帧、回调和取消信号。`close` 应在资源释放后完成。

<!-- api:Execution -->

接口 · `import type { Execution } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L96)

| [`Execution`](#execution) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="execution-instanceid" href="#execution-instanceid"><code>instanceId</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 可选</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

| [`Execution`](#execution) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="execution-run" href="#execution-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="#reply">Reply</a>&gt;</code><br><small>方法返回</small> | 执行一次脚本。必须在相关进程和回调完成清理后才结束，成功时返回 Reply。 |
| <a class="api-member" id="execution-run-frame" href="#execution-run-frame"><code>frame</code></a><br><code class="api-type"><a href="#frame">Frame</a></code><br><small>参数 · 必填</small> | 本次语言、代码、资源预算和文件快照。 |
| <a class="api-member" id="execution-run-dispatch" href="#execution-run-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="#dispatch">Dispatch</a></code><br><small>参数 · 必填</small> | 把需要宿主处理的命令和在线卷请求送回当前会话。 |
| <a class="api-member" id="execution-run-signal" href="#execution-run-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 超时或用户取消时触发。实现方应停止本次工作并回收子进程。 |

| [`Execution`](#execution) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="execution-close" href="#execution-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放此会话独占的句柄。云后端可能按配置把健康实例转为空闲状态。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

## 执行后端

将构造出的对象传给 `Sandbox.create({ backend })`。涉及云端实例时请核对服务配额和计费。

### SandboxBackend {#sandboxbackend}

[执行后端](../backends)根据会话作用域打开句柄。`open` 返回可执行 `run` 与 `close` 的对象，后端本身的 `close` 释放空闲资源。命令回调、网络和卷模式必须与实际隔离能力一致。

<!-- api:SandboxBackend -->

接口 · `import type { SandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L102)

| [`SandboxBackend`](#sandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-name" href="#sandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 字段 · 必填</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="sandboxbackend-volumemode" href="#sandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="sandboxbackend-supportscommands" href="#sandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 字段 · 可选</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="sandboxbackend-supportsnetwork" href="#sandboxbackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 字段 · 可选</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |

| [`SandboxBackend`](#sandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-open" href="#sandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回</small> | 打开当前会话的执行句柄。实际运行、取消和回收遵循 Execution 接口。 |
| <a class="api-member" id="sandboxbackend-open-scope" href="#sandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |
| <a class="api-member" id="sandboxbackend-open-signal" href="#sandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

| [`SandboxBackend`](#sandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-close" href="#sandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 可选</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### localBackend {#localbackend}

macOS 选择 Seatbelt，Linux 选择 Bubblewrap。Windows 需要提供 `image` 才能选择 Docker。

<!-- api:localBackend -->

函数 · `import { localBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L154)

| [`localBackend`](#localbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localbackend-options" href="#localbackend-options"><code>options</code></a><br><code class="api-type"><a href="#localoptions">LocalOptions</a> &amp; { image?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 本机运行器设置。Windows 必须提供 image，macOS 和 Linux 分别默认使用 sync、fuse。 |
| <a class="api-member" id="localbackend-options-image" href="#localbackend-options-image"><code>options.<wbr>image</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="localbackend-return" href="#localbackend-return"><code>返回值</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a></code><br><small>返回</small> | 按当前平台选择 macOS、Linux 或 Windows 上的 Docker 后端。未支持的平台会报错。 |
| <a class="api-member" id="localbackend-options-volumemode" href="#localbackend-options-volumemode"><code>options.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选 · 来自 [LocalOptions](#localoptions)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="localbackend-options-python" href="#localbackend-options-python"><code>options.<wbr>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [LocalOptions](#localoptions)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

::: details 完整定义与源码注释

```ts
/** Select the platform backend. Windows requires a preloaded container image. */
export declare function localBackend(
  options?: LocalOptions & {
    image?: string;
  },
): SandboxBackend;
```

:::

<!-- /api -->

### LocalOptions {#localoptions}

可指定服务卷模式和 macOS 来宾 Python 解释器。构造器与继承成员见 [Local](#local)。

<!-- api:LocalOptions -->

类型 · `import type { LocalOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L89)

| [`LocalOptions`](#localoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="localoptions-volumemode" href="#localoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="localoptions-python" href="#localoptions-python"><code>python</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

::: details 完整定义与源码注释

```ts
export type LocalOptions = {
  volumeMode?: "sync" | "fuse";
  python?: string;
};
```

:::

<!-- /api -->

### MacOSSandboxBackend {#macossandboxbackend}

使用 [macOS Seatbelt](../backend/macos)，默认 `sync`。切换 `fuse` 后实时服务卷只支持读取。构造和打开方法继承自本地后端基类。

<!-- api:MacOSSandboxBackend -->

类 · `import { MacOSSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L127)

| [`MacOSSandboxBackend`](#macossandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-volumemode" href="#macossandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性 · 来自 [Local](#local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="macossandboxbackend-python" href="#macossandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 来自 [Local](#local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="macossandboxbackend-image" href="#macossandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选 · 来自 [Local](#local)</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="macossandboxbackend-name" href="#macossandboxbackend-name"><code>name</code></a><br><code class="api-type">"macos"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

| [`MacOSSandboxBackend`](#macossandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-constructor" href="#macossandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#macossandboxbackend">MacOSSandboxBackend</a></code><br><small>构造 · 来自 [Local](#local)</small> | 使用 macOS 的本地隔离环境。 |
| <a class="api-member" id="macossandboxbackend-constructor-opts" href="#macossandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="#localoptions">LocalOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [Local](#local)</small> | 默认以 sync 暂存文件。只读服务卷可以配置 fuse。 |

| [`MacOSSandboxBackend`](#macossandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-open" href="#macossandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回 · 来自 [Local](#local)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="macossandboxbackend-open-scope" href="#macossandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [Local](#local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```ts
/** Use the macOS Seatbelt profile with staged files or read-only FUSE service volumes. */
export declare class MacOSSandboxBackend extends Local {
  readonly name = "macos";
}
```

:::

<!-- /api -->

### LinuxSandboxBackend {#linuxsandboxbackend}

使用 [Bubblewrap](../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。工作区和物理目录始终同步。

<!-- api:LinuxSandboxBackend -->

类 · `import { LinuxSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L131)

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-volumemode" href="#linuxsandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性 · 来自 [Local](#local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="linuxsandboxbackend-python" href="#linuxsandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 来自 [Local](#local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="linuxsandboxbackend-image" href="#linuxsandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选 · 来自 [Local](#local)</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="linuxsandboxbackend-name" href="#linuxsandboxbackend-name"><code>name</code></a><br><code class="api-type">"linux"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-constructor" href="#linuxsandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#linuxsandboxbackend">LinuxSandboxBackend</a></code><br><small>构造</small> | 用 Bubblewrap 建立本地 Linux 隔离环境。 |
| <a class="api-member" id="linuxsandboxbackend-constructor-opts" href="#linuxsandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="#localoptions">LocalOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 默认以 fuse 访问符合条件的服务卷。可改为 sync 或指定运行器解释器。 |

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-open" href="#linuxsandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回 · 来自 [Local](#local)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="linuxsandboxbackend-open-scope" href="#linuxsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [Local](#local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```ts
/** Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged. */
export declare class LinuxSandboxBackend extends Local {
  readonly name = "linux";
  constructor(opts?: LocalOptions);
}
```

:::

<!-- /api -->

### DockerSandboxBackend {#dockersandboxbackend}

使用已预拉取的[本地镜像](../backend/docker)。每次执行创建临时容器，只支持同步卷。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `import { DockerSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L138)

| [`DockerSandboxBackend`](#dockersandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-volumemode" href="#dockersandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性 · 来自 [Local](#local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="dockersandboxbackend-python" href="#dockersandboxbackend-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 来自 [Local](#local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="dockersandboxbackend-image" href="#dockersandboxbackend-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-name" href="#dockersandboxbackend-name"><code>name</code></a><br><code class="api-type">"docker"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="dockersandboxbackend-supportscommands" href="#dockersandboxbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">false</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |

| [`DockerSandboxBackend`](#dockersandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-constructor" href="#dockersandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#dockersandboxbackend">DockerSandboxBackend</a></code><br><small>构造</small> | 用本机已有镜像离线运行。 |
| <a class="api-member" id="dockersandboxbackend-constructor-image" href="#dockersandboxbackend-constructor-image"><code>image</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-constructor-opts" href="#dockersandboxbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">Pick&lt;<a href="#localoptions">LocalOptions</a>, "python"&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 保留 python 选项以兼容已有配置。解释器由容器镜像提供。卷使用 sync，宿主命令回调不可用。 |

| [`DockerSandboxBackend`](#dockersandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-open" href="#dockersandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回 · 来自 [Local](#local)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="dockersandboxbackend-open-scope" href="#dockersandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [Local](#local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```ts
/** Use a preloaded local container image with no network or host command callbacks. */
export declare class DockerSandboxBackend extends Local {
  readonly image: string;
  readonly name = "docker";
  readonly supportsCommands = false;
  constructor(image: string, opts?: Pick<LocalOptions, "python">);
}
```

:::

<!-- /api -->

### MicroVMBackend {#microvmbackend}

通过 [OpenSSH](../backend/microvm) 连接已配置的 Linux 来宾机。默认同步，支持选择密钥文件、端口和 SSH 可执行文件。实例本身的创建与销毁归基础设施管理。

<!-- api:MicroVMBackend -->

类 · `import { MicroVMBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L164)

| [`MicroVMBackend`](#microvmbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-name" href="#microvmbackend-name"><code>name</code></a><br><code class="api-type">"microvm"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="microvmbackend-volumemode" href="#microvmbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

| [`MicroVMBackend`](#microvmbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-constructor" href="#microvmbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#microvmbackend">MicroVMBackend</a></code><br><small>构造</small> | 通过 SSH 连接已经运行的 Linux 虚拟机。 |
| <a class="api-member" id="microvmbackend-constructor-host" href="#microvmbackend-constructor-host"><code>host</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 预先配置的 SSH 目标，例如 user@host。应用负责虚拟机的创建与回收。 |
| <a class="api-member" id="microvmbackend-constructor-opts" href="#microvmbackend-constructor-opts"><code>opts</code></a><br><code class="api-type">{ identityFile?: string; port?: number; ssh?: string; volumeMode?: "sync" &#124; "fuse"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | SSH 身份、端口、可执行文件和卷模式。省略时使用 SSH 默认配置与 sync。 |
| <a class="api-member" id="microvmbackend-constructor-opts-identityfile" href="#microvmbackend-constructor-opts-identityfile"><code>opts.<wbr>identityFile</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | SSH 私钥文件路径。省略时使用客户端默认的身份配置。 |
| <a class="api-member" id="microvmbackend-constructor-opts-port" href="#microvmbackend-constructor-opts-port"><code>opts.<wbr>port</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | SSH 端口，1 到 65535 之间的整数。省略时由 SSH 客户端决定。 |
| <a class="api-member" id="microvmbackend-constructor-opts-ssh" href="#microvmbackend-constructor-opts-ssh"><code>opts.<wbr>ssh</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | SSH 客户端可执行文件名或路径，默认 ssh。 |
| <a class="api-member" id="microvmbackend-constructor-opts-volumemode" href="#microvmbackend-constructor-opts-volumemode"><code>opts.<wbr>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

| [`MicroVMBackend`](#microvmbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-open" href="#microvmbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="microvmbackend-open-scope" href="#microvmbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### AgentEnvBackend {#agentenvbackend}

通过 [AgentENV CLI](../backend/agentenv) 按模板创建临时环境。宿主需先完成认证，只支持同步卷，不提供脚本命令回调。

<!-- api:AgentEnvBackend -->

类 · `import { AgentEnvBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L218)

| [`AgentEnvBackend`](#agentenvbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-name" href="#agentenvbackend-name"><code>name</code></a><br><code class="api-type">"agentenv"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="agentenvbackend-supportscommands" href="#agentenvbackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">false</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |

| [`AgentEnvBackend`](#agentenvbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-constructor" href="#agentenvbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#agentenvbackend">AgentEnvBackend</a></code><br><small>构造</small> | 通过 CLI 创建临时环境，使用同步卷传输，会话释放时删除环境。 |
| <a class="api-member" id="agentenvbackend-constructor-template" href="#agentenvbackend-constructor-template"><code>template</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="agentenvbackend-constructor-cli" href="#agentenvbackend-constructor-cli"><code>cli</code></a><br><code class="api-type">string</code><br><small>参数 · 可选 · 默认 `"aenv"`</small> | AgentENV 可执行文件名或路径。默认从 PATH 查找 aenv。 |

| [`AgentEnvBackend`](#agentenvbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-open" href="#agentenvbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="agentenvbackend-open-scope" href="#agentenvbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |
| <a class="api-member" id="agentenvbackend-open-signal" href="#agentenvbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

::: details 完整定义与源码注释

```ts
/** Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported. */
export declare class AgentEnvBackend implements SandboxBackend {
  readonly name = "agentenv";
  readonly supportsCommands = false;
  constructor(template: string, cli?: string);
  open(scope: SessionScope, signal: AbortSignal): Promise<Execution>;
}
```

:::

<!-- /api -->

### CloudOptions {#cloudoptions}

E2B 与 Cube 共享的模板、凭据、卷模式和池配置。`maxInstances` 为 1 到 128，`idleSeconds` 为 0 到 600 秒。`provider` 可注入实例工厂。

<!-- api:CloudOptions -->

类型 · `import type { CloudOptions } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L321)

| [`CloudOptions`](#cloudoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudoptions-template" href="#cloudoptions-template"><code>template</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="cloudoptions-apikey" href="#cloudoptions-apikey"><code>apiKey</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="cloudoptions-volumemode" href="#cloudoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="cloudoptions-idleseconds" href="#cloudoptions-idleseconds"><code>idleSeconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="cloudoptions-maxinstances" href="#cloudoptions-maxinstances"><code>maxInstances</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="cloudoptions-provider" href="#cloudoptions-provider"><code>provider</code></a><br><code class="api-type">(opts: Record&lt;string, unknown&gt;) =&gt; Promise&lt;<a href="#cloudvm">CloudVM</a>&gt;</code><br><small>字段 · 可选</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |
| <a class="api-member" id="cloudoptions-provider-opts" href="#cloudoptions-provider-opts"><code>provider.<wbr>opts</code></a><br><code class="api-type">Record&lt;string, unknown&gt;</code><br><small>参数 · 必填</small> | 创建时的云配置，包括模板、鉴权、超时和网络限制。 |
| <a class="api-member" id="cloudoptions-provider-return" href="#cloudoptions-provider-return"><code>provider.<wbr>return</code></a><br><code class="api-type">Promise&lt;<a href="#cloudvm">CloudVM</a>&gt;</code><br><small>返回</small> | 已就绪并实现 CloudVM 操作的实例，后续由后端管理生命周期。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### CloudVM {#cloudvm}

云端适配器依赖的最小实例接口。`setTimeout` 接收毫秒，`commands.run` 启动支持输入流和输出回调的后台任务，并返回等待与终止方法。

<!-- api:CloudVM -->

类型 · `import type { CloudVM } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L299)

| [`CloudVM`](#cloudvm) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudvm-sandboxid" href="#cloudvm-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 云平台返回的实例编号，通常用作 Execution 的 instanceId。 |
| <a class="api-member" id="cloudvm-commands" href="#cloudvm-commands"><code>commands</code></a><br><code class="api-type">object</code><br><small>字段 · 必填</small> | 云平台的远程命令接口。一次 run 对应一个运行器进程。 |
| <a class="api-member" id="cloudvm-commands-run" href="#cloudvm-commands-run"><code>commands.<wbr>run</code></a><br><code class="api-type">(cmd, opts) =&gt; Promise&lt;object&gt;</code><br><small>字段 · 必填</small> | 异步在来宾中启动运行器，返回可写入、等待与终止的进程句柄。 |
| <a class="api-member" id="cloudvm-commands-run-cmd" href="#cloudvm-commands-run-cmd"><code>commands.<wbr>run.<wbr>cmd</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 启动运行器的命令行。脚本代码随后通过标准输入传递。 |
| <a class="api-member" id="cloudvm-commands-run-opts" href="#cloudvm-commands-run-opts"><code>commands.<wbr>run.<wbr>opts</code></a><br><code class="api-type">object</code><br><small>参数 · 必填</small> | 交互式运行命令需要的后台执行、流处理、用户和超时选项。 |
| <a class="api-member" id="cloudvm-commands-run-opts-background" href="#cloudvm-commands-run-opts-background"><code>commands.<wbr>run.<wbr>opts.<wbr>background</code></a><br><code class="api-type">true</code><br><small>字段 · 必填</small> | 固定为 true，启动后立即获得进程句柄。 |
| <a class="api-member" id="cloudvm-commands-run-opts-stdin" href="#cloudvm-commands-run-opts-stdin"><code>commands.<wbr>run.<wbr>opts.<wbr>stdin</code></a><br><code class="api-type">true</code><br><small>字段 · 必填</small> | 固定为 true，允许后续发送执行帧和回调结果。 |
| <a class="api-member" id="cloudvm-commands-run-opts-retainoutput" href="#cloudvm-commands-run-opts-retainoutput"><code>commands.<wbr>run.<wbr>opts.<wbr>retainOutput</code></a><br><code class="api-type">false</code><br><small>字段 · 必填</small> | 固定为 false，输出由回调消费。 |
| <a class="api-member" id="cloudvm-commands-run-opts-user" href="#cloudvm-commands-run-opts-user"><code>commands.<wbr>run.<wbr>opts.<wbr>user</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 运行该命令的来宾用户，内置实现传 root。 |
| <a class="api-member" id="cloudvm-commands-run-opts-timeoutms" href="#cloudvm-commands-run-opts-timeoutms"><code>commands.<wbr>run.<wbr>opts.<wbr>timeoutMs</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 命令超时毫秒数。内置实现给脚本预算再留 10 秒用于通信与清理。 |
| <a class="api-member" id="cloudvm-commands-run-opts-onstdout" href="#cloudvm-commands-run-opts-onstdout"><code>commands.<wbr>run.<wbr>opts.<wbr>onStdout</code></a><br><code class="api-type">(s: string) =&gt; Promise&lt;void&gt;</code><br><small>字段 · 必填</small> | 接收输出片段并按换行符组装 JSON 消息。回调可能需要异步响应宿主请求。 |
| <a class="api-member" id="cloudvm-commands-run-opts-onstdout-s" href="#cloudvm-commands-run-opts-onstdout-s"><code>commands.<wbr>run.<wbr>opts.<wbr>onStdout.<wbr>s</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 本次标准输出片段。一个片段可能有多条消息，也可能只有半条。 |
| <a class="api-member" id="cloudvm-commands-run-opts-onstdout-return" href="#cloudvm-commands-run-opts-onstdout-return"><code>commands.<wbr>run.<wbr>opts.<wbr>onStdout.<wbr>return</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>返回</small> | 处理完片段后完成，返回值不参与协议。 |
| <a class="api-member" id="cloudvm-commands-run-return" href="#cloudvm-commands-run-return"><code>commands.<wbr>run.<wbr>return</code></a><br><code class="api-type">Promise&lt;{ sendStdin(data: string): Promise&lt;void&gt;; wait(): Promise&lt;unknown&gt;; kill(): Promise&lt;boolean&gt;; }&gt;</code><br><small>返回</small> | 本次远程命令的句柄。其生命周期短于云实例本身。 |
| <a class="api-member" id="cloudvm-commands-run-return-sendstdin" href="#cloudvm-commands-run-return-sendstdin"><code>commands.<wbr>run.<wbr>return.<wbr>sendStdin()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 把一段协议数据写入运行器的标准输入并等待写入完成。 |
| <a class="api-member" id="cloudvm-commands-run-return-sendstdin-data" href="#cloudvm-commands-run-return-sendstdin-data"><code>commands.<wbr>run.<wbr>return.<wbr>sendStdin.<wbr>data</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 按行编码的 JSON 数据，包含结尾的换行符。 |
| <a class="api-member" id="cloudvm-commands-run-return-wait" href="#cloudvm-commands-run-return-wait"><code>commands.<wbr>run.<wbr>return.<wbr>wait()</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>方法返回</small> | 等待远程命令结束。最终执行结果来自标准输出的协议帧。 |
| <a class="api-member" id="cloudvm-commands-run-return-kill" href="#cloudvm-commands-run-return-kill"><code>commands.<wbr>run.<wbr>return.<wbr>kill()</code></a><br><code class="api-type">Promise&lt;boolean&gt;</code><br><small>方法返回</small> | 请求停止这条命令，布尔值由云平台返回。回收整台实例需调用外层 kill。 |

| [`CloudVM`](#cloudvm) · `setTimeout` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudvm-settimeout" href="#cloudvm-settimeout"><code>setTimeout()</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>方法返回</small> | 续设云实例的存活时间。完成后无需使用返回值。 |
| <a class="api-member" id="cloudvm-settimeout-ms" href="#cloudvm-settimeout-ms"><code>ms</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 新的存活时间，单位为毫秒。与脚本超时的秒数区分。 |

| [`CloudVM`](#cloudvm) · `kill` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cloudvm-kill" href="#cloudvm-kill"><code>kill()</code></a><br><code class="api-type">Promise&lt;unknown&gt;</code><br><small>方法返回</small> | 销毁整台云实例，完成表示已向云平台执行回收。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### E2BSandboxBackend {#e2bsandboxbackend}

通过 [E2B](../backend/e2b) 申请受限实例。服务卷默认同步。默认容量为 4，空闲保留为 0 秒。打开[实例复用](../backend/pool)前请核对身份边界与资源费用。

<!-- api:E2BSandboxBackend -->

类 · `import { E2BSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L382)

| [`E2BSandboxBackend`](#e2bsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-name" href="#e2bsandboxbackend-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="e2bsandboxbackend-volumemode" href="#e2bsandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-constructor" href="#e2bsandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#e2bsandboxbackend">E2BSandboxBackend</a></code><br><small>构造</small> | 为每个活动会话独占租用一台云实例。 |
| <a class="api-member" id="e2bsandboxbackend-constructor-options" href="#e2bsandboxbackend-constructor-options"><code>options</code></a><br><code class="api-type"><a href="#cloudoptions">CloudOptions</a></code><br><small>参数 · 必填</small> | 实例模板、凭证与池设置。卷模式默认为 sync。 |

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-open" href="#e2bsandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="e2bsandboxbackend-open-scope" href="#e2bsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |
| <a class="api-member" id="e2bsandboxbackend-open-signal" href="#e2bsandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-close" href="#e2bsandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### CubeSandboxBackend {#cubesandboxbackend}

使用 [Cube](../backend/cube) 的控制面和私有来宾入口。`endpoint` 与 `sandboxUrl` 都需要提供，默认服务卷模式为 `fuse`。参数结构见 [CubeOptions](#cubeoptions)。

<!-- api:CubeSandboxBackend -->

类 · `import { CubeSandboxBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L564)

| [`CubeSandboxBackend`](#cubesandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-volumemode" href="#cubesandboxbackend-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="cubesandboxbackend-name" href="#cubesandboxbackend-name"><code>name</code></a><br><code class="api-type">"cube"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

| [`CubeSandboxBackend`](#cubesandboxbackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-constructor" href="#cubesandboxbackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#cubesandboxbackend">CubeSandboxBackend</a></code><br><small>构造</small> | 通过兼容 E2B 的控制面申请实例。 |
| <a class="api-member" id="cubesandboxbackend-constructor-options" href="#cubesandboxbackend-constructor-options"><code>options</code></a><br><code class="api-type"><a href="#cubeoptions">CubeOptions</a></code><br><small>参数 · 必填</small> | 在 CloudOptions 上补充控制面和来宾地址，卷模式默认为 fuse。 |

| [`CubeSandboxBackend`](#cubesandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-open" href="#cubesandboxbackend-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="cubesandboxbackend-open-scope" href="#cubesandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |
| <a class="api-member" id="cubesandboxbackend-open-signal" href="#cubesandboxbackend-open-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 打开期间的取消信号。实现方应清理尚未交付的资源。 |

| [`CubeSandboxBackend`](#cubesandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-close" href="#cubesandboxbackend-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

::: details 完整定义与源码注释

```ts
/** Use an E2B-compatible control plane and a separately authenticated guest endpoint. */
export declare class CubeSandboxBackend extends E2BSandboxBackend {
  readonly name = "cube";
  constructor(options: CubeOptions);
}
```

:::

<!-- /api -->

### CustomBackend {#custombackend}

将受信任的异步工厂包装为[自定义后端](../backend/custom)。工厂负责分配资源，句柄负责执行、取消和释放。默认允许命令回调并拒绝脚本联网。

<!-- api:CustomBackend -->

类 · `import { CustomBackend } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L119)

| [`CustomBackend`](#custombackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-open" href="#custombackend-open"><code>open</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a>&#91;"open"&#93;</code><br><small>只读 · 属性</small> | 异步工厂。收到上下文和取消信号后返回实现 Execution 的句柄。 |
| <a class="api-member" id="custombackend-supportscommands" href="#custombackend-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="custombackend-supportsnetwork" href="#custombackend-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="custombackend-name" href="#custombackend-name"><code>name</code></a><br><code class="api-type">"custom"</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

| [`CustomBackend`](#custombackend) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-constructor" href="#custombackend-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#custombackend">CustomBackend</a></code><br><small>构造</small> | 将已有执行工厂适配成后端。默认允许命令回调并拒绝联网。 |
| <a class="api-member" id="custombackend-constructor-open" href="#custombackend-constructor-open"><code>open</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a>&#91;"open"&#93;</code><br><small>参数 · 必填</small> | 异步工厂。收到上下文和取消信号后返回实现 Execution 的句柄。 |
| <a class="api-member" id="custombackend-constructor-supportscommands" href="#custombackend-constructor-supportscommands"><code>supportsCommands</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `true`</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="custombackend-constructor-supportsnetwork" href="#custombackend-constructor-supportsnetwork"><code>supportsNetwork</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `false`</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

## LangChain

依赖安装和 Agent 示例见 [LangChain 指南](../agents/langchain)。三个框架均使用 [Runner](#runner) 与 [ToolOptions](#tooloptions)。

### langchain.sandboxMiddleware {#langchain-sandboxmiddleware}

按 `session.runtimes` 向 Agent 添加工具，并在需要时为本次请求补充工作区使用提示。中间件绑定已打开的会话，结束后由宿主关闭。

<!-- api:langchain.sandboxMiddleware -->

函数 · `import { sandboxMiddleware } from "best-sandbox/langchain"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/langchain.mts#L22)

| [`langchain.sandboxMiddleware`](#langchain-sandboxmiddleware) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-session" href="#langchain-sandboxmiddleware-session"><code>session</code></a><br><code class="api-type"><a href="#runner">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandboxmiddleware-options" href="#langchain-sandboxmiddleware-options"><code>options</code></a><br><code class="api-type"><a href="#tooloptions">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="langchain-sandboxmiddleware-return" href="#langchain-sandboxmiddleware-return"><code>返回值</code></a><br><code class="api-type">AgentMiddleware&lt;…&gt;</code><br><small>返回</small> | 绑定工具的 LangChain 中间件。按请求追加工作区指引，原系统消息仍保留，会话由调用方关闭。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### langchain.sandboxTools {#langchain-sandboxtools}

为每个启用的运行时生成 LangChain 工具。输入为含一个非空 `code` 字段的对象，返回结果为 JSON 文本。

<!-- api:langchain.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/langchain"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/langchain.mts#L7)

| [`langchain.sandboxTools`](#langchain-sandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxtools-session" href="#langchain-sandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="#runner">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandboxtools-options" href="#langchain-sandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="#tooloptions">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="langchain-sandboxtools-return" href="#langchain-sandboxtools-return"><code>返回值</code></a><br><code class="api-type">DynamicStructuredTool&lt;…&gt;&#91;&#93;</code><br><small>返回</small> | 按语言返回绑定到会话的 LangChain 工具。模型提交 code，调用结果为含执行状态的 JSON 文本。 |
| <a class="api-member" id="langchain-sandboxtools-return-parameters-code" href="#langchain-sandboxtools-return-parameters-code"><code>返回项.<wbr>parameters.<wbr>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

## DeepSeek Harness

依赖版本和上下文初始化见 [DSH 指南](../agents/dsh)。

### dsh.sandboxPlugin {#dsh-sandboxplugin}

生成可传给 `ctx.plugin` 的插件。加载后通过 DSH 工具服务注册，卸载插件时一并释放。

<!-- api:dsh.sandboxPlugin -->

函数 · `import { sandboxPlugin } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L53)

| [`dsh.sandboxPlugin`](#dsh-sandboxplugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-sandboxplugin-session" href="#dsh-sandboxplugin-session"><code>session</code></a><br><code class="api-type"><a href="#runner">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="dsh-sandboxplugin-options" href="#dsh-sandboxplugin-options"><code>options</code></a><br><code class="api-type"><a href="#tooloptions">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="dsh-sandboxplugin-return" href="#dsh-sandboxplugin-return"><code>返回值</code></a><br><code class="api-type">{ name: string; inject: string&#91;&#93;; apply(ctx: { tools: Pick&lt;ToolsService, "register"&gt;; }): void; }</code><br><small>返回</small> | 可传给 ctx.plugin 的插件对象。工具随 DSH 插件作用域卸载。 |
| <a class="api-member" id="dsh-sandboxplugin-return-name" href="#dsh-sandboxplugin-return-name"><code>返回值.<wbr>name</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 固定插件名 best-sandbox。 |
| <a class="api-member" id="dsh-sandboxplugin-return-inject" href="#dsh-sandboxplugin-return-inject"><code>返回值.<wbr>inject</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 声明对 tools 服务的依赖。 |
| <a class="api-member" id="dsh-sandboxplugin-return-apply" href="#dsh-sandboxplugin-return-apply"><code>返回值.<wbr>apply()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 插件挂载时注册当前会话的工具，清理由 DSH 管理。 |
| <a class="api-member" id="dsh-sandboxplugin-return-apply-ctx" href="#dsh-sandboxplugin-return-apply-ctx"><code>返回值.<wbr>apply.<wbr>ctx</code></a><br><code class="api-type">{ tools: Pick&lt;ToolsService, "register"&gt;; }</code><br><small>参数 · 必填</small> | 当前 DSH 注册作用域，要能访问工具服务。 |
| <a class="api-member" id="dsh-sandboxplugin-return-apply-ctx-tools" href="#dsh-sandboxplugin-return-apply-ctx-tools"><code>返回值.<wbr>apply.<wbr>ctx.<wbr>tools</code></a><br><code class="api-type">Pick&lt;ToolsService, "register"&gt;</code><br><small>字段 · 必填</small> | 只需要 ToolsService 的 register 方法，每次注册会返回对应的卸载函数。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### dsh.registerSandboxTools {#dsh-registersandboxtools}

在现有上下文中注册会话工具，返回手动卸载函数。中途注册失败时撤销本次已经完成的注册。

<!-- api:dsh.registerSandboxTools -->

函数 · `import { registerSandboxTools } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L30)

| [`dsh.registerSandboxTools`](#dsh-registersandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-registersandboxtools-ctx" href="#dsh-registersandboxtools-ctx"><code>ctx</code></a><br><code class="api-type">{ tools: Pick&lt;ToolsService, "register"&gt;; }</code><br><small>参数 · 必填</small> | 当前 DSH 注册作用域，要能访问工具服务。 |
| <a class="api-member" id="dsh-registersandboxtools-ctx-tools" href="#dsh-registersandboxtools-ctx-tools"><code>ctx.<wbr>tools</code></a><br><code class="api-type">Pick&lt;ToolsService, "register"&gt;</code><br><small>字段 · 必填</small> | 只需要 ToolsService 的 register 方法，每次注册会返回对应的卸载函数。 |
| <a class="api-member" id="dsh-registersandboxtools-session" href="#dsh-registersandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="#runner">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="dsh-registersandboxtools-options" href="#dsh-registersandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="#tooloptions">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="dsh-registersandboxtools-return" href="#dsh-registersandboxtools-return"><code>返回值</code></a><br><code class="api-type">() =&gt; void</code><br><small>返回</small> | 返回统一卸载函数。若其中一次注册失败，会撤销本次已经完成的注册。 |
| <a class="api-member" id="dsh-registersandboxtools-return-return" href="#dsh-registersandboxtools-return-return"><code>返回值.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 按注册的逆序卸载本批工具，不关闭调用方的会话。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### dsh.sandboxTools {#dsh-sandboxtools}

返回 DSH 工具定义数组，适合只选择其中一个工具或自行管理注册。传递框架调用 ID 和取消信号。

<!-- api:dsh.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L9)

| [`dsh.sandboxTools`](#dsh-sandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-sandboxtools-session" href="#dsh-sandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="#runner">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="dsh-sandboxtools-options" href="#dsh-sandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="#tooloptions">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="dsh-sandboxtools-return" href="#dsh-sandboxtools-return"><code>返回值</code></a><br><code class="api-type">ToolDefinition&#91;&#93;</code><br><small>返回</small> | DSH 工具定义数组。每项只接收 code，执行时沿用框架的信号和调用 ID，返回 JSON 文本。 |
| <a class="api-member" id="dsh-sandboxtools-return-parameters-code" href="#dsh-sandboxtools-return-parameters-code"><code>返回项.<wbr>parameters.<wbr>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

::: details 完整定义与源码注释

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): ToolDefinition[];
```

:::

<!-- /api -->

## Pi Agent

安装与卸载示例见 [Pi Agent 指南](../agents/piagent)。

### piagent.attachSandboxTools {#piagent-attachsandboxtools}

向已有 Agent 注册会话工具，重名时抛错。返回的函数只撤销这次注册，调用者还需关闭会话。

<!-- api:piagent.attachSandboxTools -->

函数 · `import { attachSandboxTools } from "best-sandbox/piagent"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L31)

| [`piagent.attachSandboxTools`](#piagent-attachsandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-attachsandboxtools-agent" href="#piagent-attachsandboxtools-agent"><code>agent</code></a><br><code class="api-type">Pick&lt;Agent, "state"&gt;</code><br><small>参数 · 必填</small> | 要扩展的 Pi Agent。保留已有工具，注册前会检查同名冲突。 |
| <a class="api-member" id="piagent-attachsandboxtools-session" href="#piagent-attachsandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="#runner">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-attachsandboxtools-options" href="#piagent-attachsandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="#tooloptions">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="piagent-attachsandboxtools-return" href="#piagent-attachsandboxtools-return"><code>返回值</code></a><br><code class="api-type">() =&gt; void</code><br><small>返回</small> | 返回本次注册对应的卸载函数。Agent 后续新增的其他工具会保留。 |
| <a class="api-member" id="piagent-attachsandboxtools-return-return" href="#piagent-attachsandboxtools-return-return"><code>返回值.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 移除本次注册的对象，保持会话打开。 |

::: details 完整定义与源码注释

```ts
/** Attach tools to an existing Pi agent. The disposer only removes this registration. */
export declare function attachSandboxTools(
  agent: Pick<Agent, "state">,
  session: Runner,
  options?: ToolOptions,
): () => void;
```

:::

<!-- /api -->

### piagent.sandboxTools {#piagent-sandboxtools}

返回顺序执行的 Pi 工具。读取 `details` 获取结果，非零退出检查 `isError`。输入定义见 [parameters](#parameters)。

<!-- api:piagent.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/piagent"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L8)

| [`piagent.sandboxTools`](#piagent-sandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-sandboxtools-session" href="#piagent-sandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="#runner">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-sandboxtools-options" href="#piagent-sandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="#tooloptions">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="piagent-sandboxtools-return" href="#piagent-sandboxtools-return"><code>返回值</code></a><br><code class="api-type">AgentTool&lt;typeof parameters, <a href="#sandboxresult">SandboxResult</a>&gt;&#91;&#93;</code><br><small>返回</small> | 按语言返回 Pi 工具。输入只有 code，成功时 content 包含 JSON 文本，details 保存结构化执行结果。 |
| <a class="api-member" id="piagent-sandboxtools-return-parameters-code" href="#piagent-sandboxtools-return-parameters-code"><code>返回项.<wbr>parameters.<wbr>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

::: details 完整定义与源码注释

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): AgentTool<typeof parameters, SandboxResult>[];
```

:::

<!-- /api -->

## 签名依赖

以下声明用于读懂上面的参数、继承关系和返回值。它们没有独立的 npm 导出路径，业务代码可以通过公开类型或 `Parameters`、`ConstructorParameters` 推导。

### Shared {#shared}

SandboxOptions 和 SpawnOptions 的公共字段。`env` 按名称合并并在 SDK 内保存只读副本。

<!-- api:Shared -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L40)

| [`Shared`](#shared) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="shared-t" href="#shared-t"><code>T</code></a><br><code class="api-type"><a href="#services">Services</a></code><br><small>泛型约束</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="shared-env" href="#shared-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="shared-mounts" href="#shared-mounts"><code>mounts</code></a><br><code class="api-type"><a href="#mount">Mount</a>&#91;&#93;</code><br><small>字段 · 可选</small> | 要挂载的卷。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="shared-commands" href="#shared-commands"><code>commands</code></a><br><code class="api-type"><a href="#command">Command</a>&#91;&#93;</code><br><small>字段 · 可选</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="shared-services" href="#shared-services"><code>services</code></a><br><code class="api-type">T &amp; <a href="#services">Services</a></code><br><small>字段 · 可选</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="shared-permissions" href="#shared-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#policy">Policy</a></code><br><small>字段 · 可选</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### RunOptions {#runoptions}

`bash`、`python`、`ts`、`js` 和 `run` 的选项。默认超时 30 秒，最大 3600 秒。默认输出上限 1 MiB，最大 32 MiB。取消信号来自调用方。`env` 只覆盖本次执行和本次命令回调。

<!-- api:RunOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L68)

| [`RunOptions`](#runoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runoptions-env" href="#runoptions-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="runoptions-timeout" href="#runoptions-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="runoptions-maxoutputbytes" href="#runoptions-maxoutputbytes"><code>maxOutputBytes</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="runoptions-callid" href="#runoptions-callid"><code>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |
| <a class="api-member" id="runoptions-signal" href="#runoptions-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>字段 · 可选</small> | 可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### Table {#table}

SandboxConfig 使用的配置字典。具体可用键由 TOML Schema 和运行时共同约束。

<!-- api:Table -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/config.mts#L19)

| [`Table`](#table) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="table-value" href="#table-value"><code>Table</code></a><br><code class="api-type">Record&lt;string, any&gt;</code><br><small>类型</small> | 受信的 TOML 表或其子表。解析阶段会拒绝未知字段，后端配置还需通过对应构造器校验。 |

::: details 完整定义与源码注释

```ts
type Table = Record<string, any>;
```

:::

<!-- /api -->

### Local {#local}

macOS、Linux、Docker 共享的基类。默认解释器在 Windows 为 `python`，其他系统为 `python3`。

<!-- api:Local -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L90)

| [`Local`](#local) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-name" href="#local-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="local-volumemode" href="#local-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>只读 · 属性</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="local-python" href="#local-python"><code>python</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="local-image" href="#local-image"><code>image</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |

| [`Local`](#local) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-constructor" href="#local-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="#local">Local</a></code><br><small>构造</small> | 初始化平台后端共用的解释器和卷模式。 |
| <a class="api-member" id="local-constructor-opts" href="#local-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="#localoptions">LocalOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本地后端的卷模式和 macOS 来宾的 Python 路径。基类默认使用 sync。 |

| [`Local`](#local) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-open" href="#local-open"><code>open()</code></a><br><code class="api-type">Promise&lt;<a href="#execution">Execution</a>&gt;</code><br><small>方法返回</small> | 创建并返回此后端的会话执行句柄。释放会话时由 SDK 关闭。 |
| <a class="api-member" id="local-open-scope" href="#local-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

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

:::

<!-- /api -->

### CubeOptions {#cubeoptions}

在 CloudOptions 上扩展控制面与来宾地址。

<!-- api:CubeOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/backends.mts#L329)

| [`CubeOptions`](#cubeoptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubeoptions-template" href="#cubeoptions-template"><code>template</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CloudOptions](#cloudoptions)</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="cubeoptions-apikey" href="#cubeoptions-apikey"><code>apiKey</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CloudOptions](#cloudoptions)</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="cubeoptions-volumemode" href="#cubeoptions-volumemode"><code>volumeMode</code></a><br><code class="api-type">"sync" &#124; "fuse"</code><br><small>字段 · 可选 · 来自 [CloudOptions](#cloudoptions)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="cubeoptions-idleseconds" href="#cubeoptions-idleseconds"><code>idleSeconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 来自 [CloudOptions](#cloudoptions)</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="cubeoptions-maxinstances" href="#cubeoptions-maxinstances"><code>maxInstances</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 来自 [CloudOptions](#cloudoptions)</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="cubeoptions-provider" href="#cubeoptions-provider"><code>provider</code></a><br><code class="api-type">(opts: Record&lt;string, unknown&gt;) =&gt; Promise&lt;<a href="#cloudvm">CloudVM</a>&gt;</code><br><small>字段 · 可选 · 来自 [CloudOptions](#cloudoptions)</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |
| <a class="api-member" id="cubeoptions-provider-opts" href="#cubeoptions-provider-opts"><code>provider.<wbr>opts</code></a><br><code class="api-type">Record&lt;string, unknown&gt;</code><br><small>参数 · 必填 · 来自 [CloudOptions](#cloudoptions)</small> | 创建时的云配置，包括模板、鉴权、超时和网络限制。 |
| <a class="api-member" id="cubeoptions-provider-return" href="#cubeoptions-provider-return"><code>provider.<wbr>return</code></a><br><code class="api-type">Promise&lt;<a href="#cloudvm">CloudVM</a>&gt;</code><br><small>返回 · 来自 [CloudOptions](#cloudoptions)</small> | 已就绪并实现 CloudVM 操作的实例，后续由后端管理生命周期。 |
| <a class="api-member" id="cubeoptions-endpoint" href="#cubeoptions-endpoint"><code>endpoint</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 必填的控制面 HTTP(S) 地址，用于申请和管理实例。不能包含用户名、密码、查询串或片段。 |
| <a class="api-member" id="cubeoptions-sandboxurl" href="#cubeoptions-sandboxurl"><code>sandboxUrl</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 来宾服务地址，必填。使用独立的来宾入口和访问令牌，不能带查询串或片段。 |

::: details 完整定义与源码注释

```ts
type CubeOptions = CloudOptions & {
  endpoint: string;
  sandboxUrl: string;
};
```

:::

<!-- /api -->

### Runner {#runner}

框架适配器从 `runtimes` 读取工具列表。默认使用 `bash` 和 `ts`，声明 `python` 或 `js` 时还需提供对应方法。

<!-- api:Runner -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/harness.mts#L3)

**方法索引**　[`bash`](#runner-bash) · [`python`](#runner-python) · [`ts`](#runner-ts) · [`js`](#runner-js)

| [`Runner`](#runner) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-runtimes" href="#runner-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="#runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>只读 · 属性 · 可选 · 来自 [SandboxSession](#sandboxsession)</small> | 可执行的语言标识，顺序与工具注册顺序一致。 |
| <a class="api-member" id="runner-value" href="#runner-value"><code>Runner</code></a><br><code class="api-type">Pick&lt;<a href="#sandboxsession">SandboxSession</a>, "bash" &#124; "ts"&gt; &amp; Partial&lt;Pick&lt;<a href="#sandboxsession">SandboxSession</a>, "runtimes" &#124; "js" &#124; "python"&gt;&gt;</code><br><small>类型</small> | 框架适配器需要的会话子集。未提供 runtimes 时默认注册 Bash 与 TypeScript。启用 python 或 js 时还须实现相应方法。 |

| [`Runner`](#runner) · `bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-bash" href="#runner-bash"><code>bash()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回 · 来自 [SandboxSession](#sandboxsession)</small> | 在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。 |
| <a class="api-member" id="runner-bash-code" href="#runner-bash-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](#sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-bash-opts" href="#runner-bash-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](#sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`Runner`](#runner) · `python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-python" href="#runner-python"><code>python()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回 · 可选 · 来自 [SandboxSession](#sandboxsession)</small> | 在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。 |
| <a class="api-member" id="runner-python-code" href="#runner-python-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](#sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-python-opts" href="#runner-python-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](#sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`Runner`](#runner) · `ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-ts" href="#runner-ts"><code>ts()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回 · 来自 [SandboxSession](#sandboxsession)</small> | 以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。 |
| <a class="api-member" id="runner-ts-code" href="#runner-ts-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](#sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-ts-opts" href="#runner-ts-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](#sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

| [`Runner`](#runner) · `js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-js" href="#runner-js"><code>js()</code></a><br><code class="api-type">Promise&lt;<a href="#sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回 · 可选 · 来自 [SandboxSession](#sandboxsession)</small> | 按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。 |
| <a class="api-member" id="runner-js-code" href="#runner-js-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](#sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-js-opts" href="#runner-js-opts"><code>opts</code></a><br><code class="api-type"><a href="#runoptions">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](#sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

::: details 完整定义与源码注释

```ts
export type Runner = Pick<SandboxSession, "bash" | "ts"> &
  Partial<Pick<SandboxSession, "runtimes" | "js" | "python">>;
```

:::

<!-- /api -->

### ToolOptions {#tooloptions}

框架调用默认超时 30 秒、输出上限 65,536 字节。宿主在注册时指定，模型只提供代码。

<!-- api:ToolOptions -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/harness.mts#L6)

| [`ToolOptions`](#tooloptions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="tooloptions-timeout" href="#tooloptions-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="tooloptions-maxoutputbytes" href="#tooloptions-maxoutputbytes"><code>maxOutputBytes</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |

::: details 完整定义与源码注释

```ts
/** Host-defined timeout in seconds and byte limit. Model arguments cannot change these bounds. */
export type ToolOptions = {
  timeout?: number;
  maxOutputBytes?: number;
};
```

:::

<!-- /api -->

### parameters {#parameters}

Pi 工具使用的参数 Schema，要求 `code` 是非空字符串。

<!-- api:parameters -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L6)

| [`parameters`](#parameters) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="parameters-value" href="#parameters-value"><code>parameters</code></a><br><code class="api-type">import("@earendil-works/pi-schema").Schema&lt;{ code: string; }&gt;</code><br><small>常量</small> | Pi 工具共用的输入校验模式。只接收 code，不允许模型指定预算或环境。 |
| <a class="api-member" id="parameters-code" href="#parameters-code"><code>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

::: details 完整定义与源码注释

```ts
declare const parameters: import("@earendil-works/pi-schema").Schema<{
  code: string;
}>;
```

:::

<!-- /api -->
