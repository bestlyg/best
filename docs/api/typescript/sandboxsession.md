---
title: SandboxSession · TypeScript API
pageClass: api-reference api-detail
---

# SandboxSession {#sandboxsession}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话) · [Python 的 `SandboxSession`](../python/sandboxsession)

通过 `await box.spawn()` 获得[会话](../../concepts/session)。同一会话中的脚本排队运行，文件和服务直接由宿主处理。

`snapshot` 需要 `pnpm add fflate@^0.8.4`，`restore` 需要 `pnpm add yauzl@^3.4.0`。

<!-- api:SandboxSession -->

类 · `import { SandboxSession } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/session.mts#L73)

**方法索引**　[`constructor`](#sandboxsession-constructor) · [`inspect`](#sandboxsession-inspect) · [`start`](#sandboxsession-start) · [`snapshot`](#sandboxsession-snapshot) · [`restore`](#sandboxsession-restore) · [`call`](#sandboxsession-call) · [`setResource`](#sandboxsession-setresource) · [`commit`](#sandboxsession-commit) · [`discard`](#sandboxsession-discard) · [`bindRuntime`](#sandboxsession-bindruntime) · [`run`](#sandboxsession-run) · [`runFile`](#sandboxsession-runfile) · [`startProcess`](#sandboxsession-startprocess) · [`bash`](#sandboxsession-bash) · [`python`](#sandboxsession-python) · [`ts`](#sandboxsession-ts) · [`js`](#sandboxsession-js) · [`cancel`](#sandboxsession-cancel) · [`close`](#sandboxsession-close) · [`invalidate`](#sandboxsession-invalidate)

## 成员与类型

| [`SandboxSession`](#sandboxsession) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-t" data-path="T" href="#sandboxsession-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices">SandboxServices</a></code><br><small>泛型约束 · 默认 `SandboxServices`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxsession-scope" data-path="scope" href="#sandboxsession-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>只读 · 属性</small> | 当前身份与权限快照。会话默认环境可从 scope.env 读取。 |
| <a class="api-member" id="sandboxsession-runtimes" data-path="runtimes" href="#sandboxsession-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>只读 · 属性</small> | 可执行的语言标识，顺序由宿主配置决定。 |
| <a class="api-member" id="sandboxsession-lastsync" data-path="lastSync" href="#sandboxsession-lastsync"><code>lastSync</code></a><br><code class="api-type"><a href="./workspacesyncresult">WorkspaceSyncResult</a> &#124; undefined</code><br><small>只读 · 属性</small> | 最近一次暂存变更的写回状态。尚未收到终态时为空，查询时请避免并行开始下一次执行。 |
| <a class="api-member" id="sandboxsession-vfs" data-path="vfs" href="#sandboxsession-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a></code><br><small>只读 · 属性</small> | 与会话共享文件和权限的固定视图，不能再挂载新卷。会话关闭后停止服务。 |
| <a class="api-member" id="sandboxsession-sandboxid" data-path="sandboxId" href="#sandboxsession-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-instanceid" data-path="instanceId" href="#sandboxsession-instanceid"><code>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>只读 · 属性</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-symbol-asyncdispose" data-path="&#91;Symbol.asyncDispose&#93;" href="#sandboxsession-symbol-asyncdispose"><code>&#91;Symbol.<wbr>asyncDispose&#93;()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 离开 await using 作用域时关闭会话并等待资源释放。 |

## `constructor`

| [`SandboxSession`](#sandboxsession) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-constructor" data-path="constructor" href="#sandboxsession-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./sandboxsession">SandboxSession</a></code><br><small>构造</small> | 会话的底层构造器。应用应使用 Sandbox.spawn 以正确登记和清理会话。 |
| <a class="api-member" id="sandboxsession-constructor-scope" data-path="constructor.scope" href="#sandboxsession-constructor-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 当前调用的身份、编号、权限和环境。应由 spawn 建立。 |
| <a class="api-member" id="sandboxsession-constructor-backend" data-path="constructor.backend" href="#sandboxsession-constructor-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>参数 · 必填</small> | 当前会话委托计算的后端。直接构造时需自行管理它的生命周期。 |
| <a class="api-member" id="sandboxsession-constructor-mounts" data-path="constructor.mounts" href="#sandboxsession-constructor-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a></code><br><small>参数 · 必填</small> | 合并后的路径到卷的映射，目标必须唯一。 |
| <a class="api-member" id="sandboxsession-constructor-handlers" data-path="constructor.handlers" href="#sandboxsession-constructor-handlers"><code>handlers</code></a><br><code class="api-type">Map&lt;string, <a href="./command">Command</a>&gt;</code><br><small>参数 · 必填</small> | 按名称查找命令定义的映射，处理来宾发起的已授权回调。 |
| <a class="api-member" id="sandboxsession-constructor-services" data-path="constructor.services" href="#sandboxsession-constructor-services"><code>services</code></a><br><code class="api-type">T</code><br><small>参数 · 必填</small> | 合并后的宿主服务，提供给 call 方法。 |
| <a class="api-member" id="sandboxsession-constructor-emit" data-path="constructor.emit" href="#sandboxsession-constructor-emit"><code>emit</code></a><br><code class="api-type">(event: <a href="./sandboxevent">SandboxEvent</a>) =&gt; void</code><br><small>参数 · 必填</small> | 向持有者报告生命周期事件的回调。 |
| <a class="api-member" id="sandboxsession-constructor-emit-event" data-path="constructor.emit.event" href="#sandboxsession-constructor-emit-event"><code>emit.<wbr>event</code></a><br><code class="api-type"><a href="./sandboxevent">SandboxEvent</a></code><br><small>参数 · 必填</small> | 本次生命周期事件，根据 op 区分各类元数据。 |
| <a class="api-member" id="sandboxsession-constructor-emit-return" data-path="constructor.emit.return" href="#sandboxsession-constructor-emit-return"><code>emit.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 同步发送，不读取回调返回值。 |
| <a class="api-member" id="sandboxsession-constructor-runtimes" data-path="constructor.runtimes" href="#sandboxsession-constructor-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>参数 · 可选</small> | 宿主允许的语言标识。省略时仅启用 Bash、TypeScript。 |
| <a class="api-member" id="sandboxsession-constructor-workspacemode" data-path="constructor.workspaceMode" href="#sandboxsession-constructor-workspacemode"><code>workspaceMode</code></a><br><code class="api-type">"sync" &#124; "incremental"</code><br><small>参数 · 可选 · 默认 `"sync"`</small> | 所有同步卷的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandboxsession-constructor-workspacecommit" data-path="constructor.workspaceCommit" href="#sandboxsession-constructor-workspacecommit"><code>workspaceCommit</code></a><br><code class="api-type">"success" &#124; "completed" &#124; "manual"</code><br><small>参数 · 可选 · 默认 `"success"`</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandboxsession-constructor-plugins" data-path="constructor.plugins" href="#sandboxsession-constructor-plugins"><code>plugins</code></a><br><code class="api-type">readonly <a href="./sandboxplugin">SandboxPlugin</a>&#91;&#93;</code><br><small>参数 · 可选 · 默认 `[]`</small> | 由 Sandbox 传入的受信插件集合，按注册顺序准备本轮资源。 |

## `inspect`

| [`SandboxSession`](#sandboxsession) · `inspect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-inspect" data-path="inspect" href="#sandboxsession-inspect"><code>inspect()</code></a><br><code class="api-type">{ sandboxId: string; instanceId: string &#124; undefined; mounts: string&#91;&#93;; executions: { &#91;k: string&#93;: string; }; }</code><br><small>方法返回</small> | 返回此刻的挂载名、实例 ID 和执行状态快照，不包含源码、环境变量或文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-sandboxid" data-path="inspect.return.sandboxId" href="#sandboxsession-inspect-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-inspect-return-instanceid" data-path="inspect.return.instanceId" href="#sandboxsession-inspect-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 必填</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-inspect-return-mounts" data-path="inspect.return.mounts" href="#sandboxsession-inspect-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions" data-path="inspect.return.executions" href="#sandboxsession-inspect-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">{ &#91;k: string&#93;: string; }</code><br><small>字段 · 必填</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions-key" data-path="inspect.return.executions.&#91;key&#93;" href="#sandboxsession-inspect-return-executions-key"><code>返回值.<wbr>executions.<wbr>&#91;key&#93;</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 单个调用最近一次记录的状态。键使用脚本的调用 ID。 |

## `start`

| [`SandboxSession`](#sandboxsession) · `start` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-start" data-path="start" href="#sandboxsession-start"><code>start()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 显式打开或复用当前执行句柄。通常由首次脚本调用自动完成。 |
| <a class="api-member" id="sandboxsession-start-signal" data-path="start.signal" href="#sandboxsession-start-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 可选 · 默认 `this.stop.signal`</small> | 可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。 |

## `snapshot`

| [`SandboxSession`](#sandboxsession) · `snapshot` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-snapshot" data-path="snapshot" href="#sandboxsession-snapshot"><code>snapshot()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 等待前面的脚本完成，再把所选卷的可见内容保存为 ZIP 字节。 |
| <a class="api-member" id="sandboxsession-snapshot-mount" data-path="snapshot.mount" href="#sandboxsession-snapshot-mount"><code>mount</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 必填，要保存的源挂载点，例如 /project。 |

## `restore`

| [`SandboxSession`](#sandboxsession) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-restore" data-path="restore" href="#sandboxsession-restore"><code>restore()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在脚本队列中验证并恢复 ZIP。默认要求目标卷的可见目录为空。 |
| <a class="api-member" id="sandboxsession-restore-data" data-path="restore.data" href="#sandboxsession-restore-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 内存 ZIP 字节，只包含所选卷内的相对路径。 |
| <a class="api-member" id="sandboxsession-restore-opts" data-path="restore.opts" href="#sandboxsession-restore-opts"><code>opts</code></a><br><code class="api-type">{ mount: string; replace?: boolean; }</code><br><small>参数 · 必填</small> | 指定目标挂载点和覆盖策略。 |
| <a class="api-member" id="sandboxsession-restore-opts-mount" data-path="restore.opts.mount" href="#sandboxsession-restore-opts-mount"><code>opts.<wbr>mount</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 必填，接收文件的目标挂载点，例如 /project。 |
| <a class="api-member" id="sandboxsession-restore-opts-replace" data-path="restore.opts.replace" href="#sandboxsession-restore-opts-replace"><code>opts.<wbr>replace</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 允许用快照替换当前可见文件。快照中缺失的可见文件会被删除。 |

## `call`

| [`SandboxSession`](#sandboxsession) · `call` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-call" data-path="call" href="#sandboxsession-call"><code>call()</code></a><br><code class="api-type">Promise&lt;Awaited&lt;ReturnType&lt;T&#91;K&#93;&gt;&gt;&gt;</code><br><small>方法返回</small> | 直接调用宿主注册的服务，可等待异步结果。不会为此启动计算实例。 |
| <a class="api-member" id="sandboxsession-call-k" data-path="call.K" href="#sandboxsession-call-k"><code>K</code></a><br><code class="api-type">keyof T</code><br><small>泛型约束</small> | 从当前服务表中选出的键。它决定后续参数与返回值的类型。 |
| <a class="api-member" id="sandboxsession-call-name" data-path="call.name" href="#sandboxsession-call-name"><code>name</code></a><br><code class="api-type">K</code><br><small>参数 · 必填</small> | 服务注册名，必须在会话服务表中存在。 |
| <a class="api-member" id="sandboxsession-call-input" data-path="call.input" href="#sandboxsession-call-input"><code>input</code></a><br><code class="api-type">Parameters&lt;T&#91;K&#93;&gt;&#91;1&#93;</code><br><small>参数 · 必填</small> | 传给服务的业务参数。处理器的第一个参数由 SDK 注入会话作用域。 |

## `setResource`

| [`SandboxSession`](#sandboxsession) · `setResource` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-setresource" data-path="setResource" href="#sandboxsession-setresource"><code>setResource()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在执行队列中增删或替换本会话的动态只读卷，不能修改固定挂载。 |
| <a class="api-member" id="sandboxsession-setresource-target" data-path="setResource.target" href="#sandboxsession-setresource-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 唯一的顶层逻辑路径，例如 /skills。 |
| <a class="api-member" id="sandboxsession-setresource-source" data-path="setResource.source" href="#sandboxsession-setresource-source"><code>source</code></a><br><code class="api-type"><a href="./volume">Volume</a> &#124; null</code><br><small>参数 · 必填</small> | 由宿主授权的只读卷。传入 None 或 null 撤销已添加的资源。 |

## `commit`

| [`SandboxSession`](#sandboxsession) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-commit" data-path="commit" href="#sandboxsession-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 提交手动模式下待处理的暂存卷差异。版本冲突时拒绝覆盖。 |

## `discard`

| [`SandboxSession`](#sandboxsession) · `discard` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-discard" data-path="discard" href="#sandboxsession-discard"><code>discard()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 放弃待处理的暂存卷差异，保留宿主当前的文件。 |

## `bindRuntime`

| [`SandboxSession`](#sandboxsession) · `bindRuntime` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bindruntime" data-path="bindRuntime" href="#sandboxsession-bindruntime"><code>bindRuntime()</code></a><br><code class="api-type"><a href="./runtimeexecutor">RuntimeExecutor</a></code><br><small>方法返回</small> | 为现有工具绑定执行函数，固定会话、语言和资源上限。绑定时不启动计算或注册工具。 |
| <a class="api-member" id="sandboxsession-bindruntime-kind" data-path="bindRuntime.kind" href="#sandboxsession-bindruntime-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind">RuntimeKind</a></code><br><small>参数 · 必填</small> | 宿主从 runtimes 选择一个已启用的入口。禁用的入口在绑定时就会报错。 |
| <a class="api-member" id="sandboxsession-bindruntime-timeout" data-path="bindRuntime.timeout" href="#sandboxsession-bindruntime-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>参数 · 选项对象内 · 可选 · 默认 `30`</small> | 每次执行的超时秒数，默认 30 秒，不计排队时间。 |
| <a class="api-member" id="sandboxsession-bindruntime-maxoutputbytes" data-path="bindRuntime.maxOutputBytes" href="#sandboxsession-bindruntime-maxoutputbytes"><code>maxOutputBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 选项对象内 · 可选 · 默认 `65536`</small> | 单次执行的合计输出上限，默认 65,536 字节。 |

## `run`

| [`SandboxSession`](#sandboxsession) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-run" data-path="run" href="#sandboxsession-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按已启用的语言名称执行代码，返回输出、退出码和调用编号。超时通常返回 124，取消会中断等待。 |
| <a class="api-member" id="sandboxsession-run-kind" data-path="run.kind" href="#sandboxsession-run-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind">RuntimeKind</a></code><br><small>参数 · 必填</small> | 内置入口 bash、python、ts 或 js。未启用的名称在入队前报错。 |
| <a class="api-member" id="sandboxsession-run-code" data-path="run.code" href="#sandboxsession-run-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-run-opts" data-path="run.opts" href="#sandboxsession-run-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `runFile`

| [`SandboxSession`](#sandboxsession) · `runFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-runfile" data-path="runFile" href="#sandboxsession-runfile"><code>runFile()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按逻辑路径执行已挂载的文件。后缀选择运行时，未启用的语言会被拒绝。 |
| <a class="api-member" id="sandboxsession-runfile-path" data-path="runFile.path" href="#sandboxsession-runfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-runfile-opts" data-path="runFile.opts" href="#sandboxsession-runfile-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `startProcess`

| [`SandboxSession`](#sandboxsession) · `startProcess` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-startprocess" data-path="startProcess" href="#sandboxsession-startprocess"><code>startProcess()</code></a><br><code class="api-type"><a href="./sandboxprocess">SandboxProcess</a></code><br><small>方法返回</small> | 在一个隔离视图内运行持续进程，退出后收集工作区。要求启用 Bash 和后端支持。 |
| <a class="api-member" id="sandboxsession-startprocess-argv" data-path="startProcess.argv" href="#sandboxsession-startprocess-argv"><code>argv</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 可执行文件与独立参数。不会把参数当成脚本解析。 |
| <a class="api-member" id="sandboxsession-startprocess-opts" data-path="startProcess.opts" href="#sandboxsession-startprocess-opts"><code>opts</code></a><br><code class="api-type">Omit&lt;<a href="./sandboxrunoptions">SandboxRunOptions</a>, "argv" &#124; "stdin"&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 环境、工作目录、取消信号与执行限额。 |

## `bash`

| [`SandboxSession`](#sandboxsession) · `bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bash" data-path="bash" href="#sandboxsession-bash"><code>bash()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。 |
| <a class="api-member" id="sandboxsession-bash-code" data-path="bash.code" href="#sandboxsession-bash-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-bash-opts" data-path="bash.opts" href="#sandboxsession-bash-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `python`

| [`SandboxSession`](#sandboxsession) · `python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-python" data-path="python" href="#sandboxsession-python"><code>python()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。 |
| <a class="api-member" id="sandboxsession-python-code" data-path="python.code" href="#sandboxsession-python-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-python-opts" data-path="python.opts" href="#sandboxsession-python-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `ts`

| [`SandboxSession`](#sandboxsession) · `ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-ts" data-path="ts" href="#sandboxsession-ts"><code>ts()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。 |
| <a class="api-member" id="sandboxsession-ts-code" data-path="ts.code" href="#sandboxsession-ts-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-ts-opts" data-path="ts.opts" href="#sandboxsession-ts-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `js`

| [`SandboxSession`](#sandboxsession) · `js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-js" data-path="js" href="#sandboxsession-js"><code>js()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。 |
| <a class="api-member" id="sandboxsession-js-code" data-path="js.code" href="#sandboxsession-js-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-js-opts" data-path="js.opts" href="#sandboxsession-js-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `cancel`

| [`SandboxSession`](#sandboxsession) · `cancel` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-cancel" data-path="cancel" href="#sandboxsession-cancel"><code>cancel()</code></a><br><code class="api-type">boolean</code><br><small>方法返回</small> | 请求取消指定任务。返回真表示找到待处理调用，仍应等待原任务完成清理。 |
| <a class="api-member" id="sandboxsession-cancel-id" data-path="cancel.id" href="#sandboxsession-cancel-id"><code>id</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 待取消的调用编号，与运行选项的 callId 相同。 |

## `close`

| [`SandboxSession`](#sandboxsession) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-close" data-path="close" href="#sandboxsession-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 取消排队及运行中的脚本，丢弃待提交结果，清理增量缓存、执行句柄和会话挂载引用。宿主提供的卷保留原有数据。 |

## `invalidate`

| [`SandboxSession`](#sandboxsession) · `invalidate` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-invalidate" data-path="invalidate" href="#sandboxsession-invalidate"><code>invalidate()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 发出一次失效通知，取消任务并关闭会话。直接云后端不再复用该实例。 |
| <a class="api-member" id="sandboxsession-invalidate-reason" data-path="invalidate.reason" href="#sandboxsession-invalidate-reason"><code>reason</code></a><br><code class="api-type"><a href="./sessioninvalidatedevent">SessionInvalidatedEvent</a>&#91;"reason"&#93;</code><br><small>参数 · 必填</small> | 身份、策略、实例生命周期或连接变化的原因代码。 |

## 定义与源码注释

```ts
/** A mounted file view and a serial queue of executions. Host file and service calls can run independently. */
export declare class SandboxSession<
  T extends SandboxServices = SandboxServices,
> {
  readonly scope: SessionScope;
  readonly runtimes: readonly RuntimeKind[];
  get lastSync(): WorkspaceSyncResult | undefined;
  readonly vfs: VirtualFileSystem;
  constructor(
    scope: SessionScope,
    backend: SandboxBackend,
    mounts: VolumeMounts,
    handlers: Map<string, Command>,
    services: T,
    emit: (event: SandboxEvent) => void,
    runtimes?: readonly RuntimeKind[],
    workspaceMode?: "sync" | "incremental",
    workspaceCommit?: "success" | "completed" | "manual",
    plugins?: readonly SandboxPlugin[],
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
  start(signal?: AbortSignal): Promise<BackendExecution>;
  /** Capture a mount ZIP after previously queued scripts finish. */
  snapshot(mount: string): Promise<Uint8Array<ArrayBuffer>>;
  /** Serialize a mount restore with scripts. Replacing visible files requires explicit opt-in. */
  restore(
    data: Uint8Array,
    opts: {
      mount: string;
      replace?: boolean;
    },
  ): Promise<void>;
  /** Invoke a trusted host service without booting compute or registering a shell command. */
  call<K extends keyof T>(
    name: K,
    input: Parameters<T[K]>[1],
  ): Promise<Awaited<ReturnType<T[K]>>>;
  /** Queue a read-only resource for later scripts. Pass null to revoke it. */
  setResource(target: string, source: Volume | null): Promise<void>;
  /** Apply pending staged changes after checking the original versions. */
  commit(): Promise<void>;
  /** Drop a pending staged result without writing any files. */
  discard(): Promise<void>;
  /** Bind one enabled runtime and host limits without creating tools or changing the agent. */
  bindRuntime(
    kind: RuntimeKind,
    {
      timeout,
      maxOutputBytes,
    }?: {
      timeout?: number;
      maxOutputBytes?: number;
    },
  ): RuntimeExecutor;
  /** Serialize commands per session. The execution timeout excludes time spent waiting in the queue. */
  run(
    kind: RuntimeKind,
    code: string,
    opts?: SandboxRunOptions,
  ): Promise<SandboxResult>;
  /** Run a mounted file with its real filename, selecting an enabled runtime by extension. */
  runFile(path: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Keep the execution view mounted until the process exits. No host shell is used. */
  startProcess(
    argv: readonly string[],
    opts?: Omit<SandboxRunOptions, "argv" | "stdin">,
  ): SandboxProcess;
  /** Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves. */
  bash(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not. */
  python(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Execute an ES module using Node's TypeScript type stripping. This does not type-check. */
  ts(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Run a fresh Node.js ES module. Enable js in Sandbox.create before use. */
  js(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Request cancellation by call ID. Return false when that call is no longer pending. */
  cancel(id: string): boolean;
  /** Cancel queued and running scripts, discard pending changes and release this session once. */
  close(): Promise<void>;
  /** Revoke this session once and stop outstanding calls. */
  invalidate(reason: SessionInvalidatedEvent["reason"]): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}
```

<!-- /api -->
