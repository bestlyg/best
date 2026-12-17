---
title: Sandbox · TypeScript API
pageClass: api-reference api-detail
---

# Sandbox {#sandbox}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话) · [Python 的 `Sandbox`](../python/sandbox)

`create` 和 `spawn` 都接受 [`env`](../../concepts/environment) 字符串映射。配置文件中的默认值可被 Sandbox、会话和单次执行按名称依次覆盖。`box.env` 保存当前 Sandbox 的只读默认值。

一组共享配置和一个隔离键对应一个 [Sandbox](../../concepts/sandbox)。先调用 `Sandbox.create` 注册能力，再用 `spawn` 打开会话。`list` 和 `get` 返回元数据快照，使用会话对象操作文件。调用 `box.close()` 会关闭所有会话并释放后端保留的实例。可配置[会话自动回收](./sandboxlifecycle)。 `get` 找不到会话时返回 `undefined`。构造器为私有，支持 `await using` 自动释放。

<!-- api:Sandbox -->

类 · `import { Sandbox } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L132)

**方法索引**　[`create`](#sandbox-create) · [`spawn`](#sandbox-spawn) · [`list`](#sandbox-list) · [`get`](#sandbox-get) · [`close`](#sandbox-close)

## 成员与类型

| [`Sandbox`](#sandbox) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-t" data-path="T" href="#sandbox-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices">SandboxServices</a></code><br><small>泛型约束 · 默认 `SandboxServices`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandbox-identity" data-path="identity" href="#sandbox-identity"><code>identity</code></a><br><code class="api-type">Required&lt;<a href="./sandboxidentity">SandboxIdentity</a>&gt;</code><br><small>只读 · 属性</small> | 此对象持有的规范化身份。所有子会话共用同一个隔离键和版本。 |
| <a class="api-member" id="sandbox-env" data-path="env" href="#sandbox-env"><code>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>只读 · 属性</small> | 只读的默认环境。子会话可按键覆盖，宿主进程环境不会自动复制。 |
| <a class="api-member" id="sandbox-backend" data-path="backend" href="#sandbox-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>只读 · 属性</small> | 当前选择的计算后端。关闭 Sandbox 时会释放它保留的资源。 |
| <a class="api-member" id="sandbox-runtimes" data-path="runtimes" href="#sandbox-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>只读 · 属性</small> | 已启用入口的只读名称列表。只限制会话可运行的语言，不会向 Agent 添加工具。 |
| <a class="api-member" id="sandbox-workspacepath" data-path="workspacePath" href="#sandbox-workspacepath"><code>workspacePath</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandbox-temppath" data-path="tempPath" href="#sandbox-temppath"><code>tempPath</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandbox-symbol-asyncdispose" data-path="&#91;Symbol.asyncDispose&#93;" href="#sandbox-symbol-asyncdispose"><code>&#91;Symbol.<wbr>asyncDispose&#93;()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在 await using 作用域结束时自动调用 close，先释放子会话。 |

## `create`

| [`Sandbox`](#sandbox) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-create" data-path="create" href="#sandbox-create"><code>create()</code></a><br><code class="api-type"><a href="./sandbox">Sandbox</a>&lt;T&gt;</code><br><small>静态 · 方法返回</small> | 从宿主配置创建 Sandbox。配置错误会在建立会话或申请实例之前被拒绝。 |
| <a class="api-member" id="sandbox-create-t" data-path="create.T" href="#sandbox-create-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices">SandboxServices</a></code><br><small>泛型约束 · 默认 `{}`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandbox-create-options" data-path="create.options" href="#sandbox-create-options"><code>options</code></a><br><code class="api-type"><a href="./sandboxoptions">SandboxOptions</a>&lt;T&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 共享配置。可设置身份、运行时、挂载、扩展与后端，省略时使用本地默认值。 |

## `spawn`

| [`Sandbox`](#sandbox) · `spawn` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-spawn" data-path="spawn" href="#sandbox-spawn"><code>spawn()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxsession">SandboxSession</a>&lt;T &amp; U&gt;&gt;</code><br><small>方法返回</small> | 异步打开独立的会话和执行队列。结束时调用会话的 close 或使用 await using。 |
| <a class="api-member" id="sandbox-spawn-u" data-path="spawn.U" href="#sandbox-spawn-u"><code>U</code></a><br><code class="api-type"><a href="./sandboxservices">SandboxServices</a></code><br><small>泛型约束 · 默认 `{}`</small> | 本次追加的服务表类型。返回值会同时保留共享服务与会话服务的类型。 |
| <a class="api-member" id="sandbox-spawn-opts" data-path="spawn.opts" href="#sandbox-spawn-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxspawnoptions">SandboxSpawnOptions</a>&lt;U&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 本轮的会话和执行编号、挂载、服务、权限与启动策略。省略时使用新的工作区。 |

## `list`

| [`Sandbox`](#sandbox) · `list` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-list" data-path="list" href="#sandbox-list"><code>list()</code></a><br><code class="api-type">{ sandboxId: string; instanceId: string &#124; undefined; mounts: string&#91;&#93;; executions: { &#91;k: string&#93;: string; }; }&#91;&#93;</code><br><small>方法返回</small> | 返回所有活动会话的元数据快照。每一项的字段与 inspect 一致。 |
| <a class="api-member" id="sandbox-list-return-sandboxid" data-path="list.return.sandboxId" href="#sandbox-list-return-sandboxid"><code>返回项.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-list-return-instanceid" data-path="list.return.instanceId" href="#sandbox-list-return-instanceid"><code>返回项.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 必填</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-list-return-mounts" data-path="list.return.mounts" href="#sandbox-list-return-mounts"><code>返回项.<wbr>mounts</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-list-return-executions" data-path="list.return.executions" href="#sandbox-list-return-executions"><code>返回项.<wbr>executions</code></a><br><code class="api-type">{ &#91;k: string&#93;: string; }</code><br><small>字段 · 必填</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |
| <a class="api-member" id="sandbox-list-return-executions-key" data-path="list.return.executions.&#91;key&#93;" href="#sandbox-list-return-executions-key"><code>返回项.<wbr>executions.<wbr>&#91;key&#93;</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 单个调用最近一次记录的状态。键使用脚本的调用 ID。 |

## `get`

| [`Sandbox`](#sandbox) · `get` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-get" data-path="get" href="#sandbox-get"><code>get()</code></a><br><code class="api-type">object &#124; undefined</code><br><small>方法返回</small> | 按本次打开的句柄 ID 查找快照。找不到或已关闭时返回空值。 |
| <a class="api-member" id="sandbox-get-sandboxid" data-path="get.sandboxId" href="#sandbox-get-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传入会话的 sandbox ID，逻辑会话编号不能替代它。 |
| <a class="api-member" id="sandbox-get-return-sandboxid" data-path="get.return.sandboxId" href="#sandbox-get-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-get-return-instanceid" data-path="get.return.instanceId" href="#sandbox-get-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 必填</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-get-return-mounts" data-path="get.return.mounts" href="#sandbox-get-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-get-return-executions" data-path="get.return.executions" href="#sandbox-get-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">{ &#91;k: string&#93;: string; }</code><br><small>字段 · 必填</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |
| <a class="api-member" id="sandbox-get-return-executions-key" data-path="get.return.executions.&#91;key&#93;" href="#sandbox-get-return-executions-key"><code>返回值.<wbr>executions.<wbr>&#91;key&#93;</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 单个调用最近一次记录的状态。键使用脚本的调用 ID。 |

## `close`

| [`Sandbox`](#sandbox) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-close" data-path="close" href="#sandbox-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 停止接受新会话，关闭所有活动会话，再释放后端保留的资源。重复调用等待同一次关闭。 |

## 定义与源码注释

```ts
/** Own the backend and shared capabilities for one identity. Closing also closes all active sessions. */
export declare class Sandbox<T extends SandboxServices = SandboxServices> {
  readonly identity: Required<SandboxIdentity>;
  readonly env: Readonly<Record<string, string>>;
  readonly backend: SandboxBackend;
  readonly runtimes: readonly RuntimeKind[];
  readonly workspacePath: string;
  readonly tempPath: string;
  private constructor();
  /** Configure shared defaults without starting a worker or allocating a virtual machine. */
  static create<T extends SandboxServices = {}>(
    options?: SandboxOptions<T>,
  ): Sandbox<T>;
  /** Open a private session with additional mounts and restrictions. Compute starts on the first command by default. */
  spawn<U extends SandboxServices = {}>(
    opts?: SandboxSpawnOptions<U>,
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
  /** Stop accepting sessions, close every session, then release backend resources. */
  close(): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}
```

<!-- /api -->
