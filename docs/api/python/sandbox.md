---
title: Sandbox · Python API
pageClass: api-reference api-detail
---

# Sandbox {#sandbox}

[Python API](../python) · [入口与会话](../python#入口与会话) · [TypeScript 的 `Sandbox`](../typescript/sandbox)

`create` 和 `spawn` 都接受 [`env`](../../concepts/environment) 字符串映射。配置文件中的默认值可被 Sandbox、会话和单次执行按名称依次覆盖。`box.env` 保存当前 Sandbox 的只读默认值。

一组共享配置和一个隔离键对应一个 [Sandbox](../../concepts/sandbox)。先调用 `Sandbox.create` 注册能力，再用 `spawn` 打开会话。`list` 和 `get` 返回元数据快照，使用会话对象操作文件。调用 `box.close()` 会关闭所有会话并释放后端保留的实例。可配置[会话自动回收](./sandboxlifecycle)。

`create` 的参数表同时列出由 `**kwargs` 传给构造器的关键字。`spawn` 返回异步上下文管理器，使用 `async with`。`defer_compute=False` 会在进入上下文时打开后端。`get` 找不到活动会话时返回 `None`。

<!-- api:Sandbox -->

类 · `from best_sandbox import Sandbox` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L314)

**方法索引**　[`__init__`](#sandbox-init) · [`create`](#sandbox-create) · [`list`](#sandbox-list) · [`get`](#sandbox-get) · [`spawn`](#sandbox-spawn) · [`close`](#sandbox-close)

## 成员与类型

| [`Sandbox`](#sandbox) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-identity" data-path="identity" href="#sandbox-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a></code><br><small>属性 · 调用约定</small> | 此对象持有的规范化身份。所有子会话共用同一个隔离键和版本。 |
| <a class="api-member" id="sandbox-env" data-path="env" href="#sandbox-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>属性 · 调用约定</small> | 只读的默认环境。子会话可按键覆盖，宿主进程环境不会自动复制。 |
| <a class="api-member" id="sandbox-backend" data-path="backend" href="#sandbox-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>属性 · 调用约定</small> | 当前选择的计算后端。关闭 Sandbox 时会释放它保留的资源。 |
| <a class="api-member" id="sandbox-permissions" data-path="permissions" href="#sandbox-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a></code><br><small>属性 · 调用约定</small> | 后续会话权限的上限。与每次 spawn 传入的限制取交集。 |
| <a class="api-member" id="sandbox-mounts" data-path="mounts" href="#sandbox-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a></code><br><small>属性 · 调用约定</small> | 每次打开会话时加入的共享卷。私有工作区需要在 spawn 时配置。 |
| <a class="api-member" id="sandbox-commands" data-path="commands" href="#sandbox-commands"><code>commands</code></a><br><code class="api-type">tuple&#91;<a href="./command">Command</a>, ...&#93;</code><br><small>属性 · 调用约定</small> | 所有会话共用的命令定义。脚本只能调用已注册的回调。 |
| <a class="api-member" id="sandbox-services" data-path="services" href="#sandbox-services"><code>services</code></a><br><code class="api-type">dict&#91;str, Callable&#93;</code><br><small>属性 · 调用约定</small> | 共享的宿主服务表，在会话创建时与本次指定的服务合并。 |
| <a class="api-member" id="sandbox-workspace-path" data-path="workspace_path" href="#sandbox-workspace-path"><code>workspace_path</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandbox-temp-path" data-path="temp_path" href="#sandbox-temp-path"><code>temp_path</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandbox-runtimes" data-path="runtimes" href="#sandbox-runtimes"><code>runtimes</code></a><br><code class="api-type">tuple&#91;<a href="./runtimekind">RuntimeKind</a>, ...&#93;</code><br><small>只读 · 属性</small> | 已启用入口的只读名称列表。只限制会话可运行的语言，不会向 Agent 添加工具。 |

## `__init__`

| [`Sandbox`](#sandbox) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-init" data-path="__init__" href="#sandbox-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./sandbox">Sandbox</a></code><br><small>构造</small> | 创建共享配置对象，不启动计算。通常使用 create。 |
| <a class="api-member" id="sandbox-init-identity" data-path="__init__.identity" href="#sandbox-init-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a> &#124; str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandbox-init-runtimes" data-path="__init__.runtimes" href="#sandbox-init-runtimes"><code>runtimes</code></a><br><code class="api-type">Sequence&#91;<a href="./runtimekind">RuntimeKind</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `('bash', 'python')`</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandbox-init-env" data-path="__init__.env" href="#sandbox-init-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandbox-init-backend" data-path="__init__.backend" href="#sandbox-init-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。 |
| <a class="api-member" id="sandbox-init-limits" data-path="__init__.limits" href="#sandbox-init-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主指定的资源上限，调用参数只能收紧。 |
| <a class="api-member" id="sandbox-init-lifecycle" data-path="__init__.lifecycle" href="#sandbox-init-lifecycle"><code>lifecycle</code></a><br><code class="api-type"><a href="./sandboxlifecycle">SandboxLifecycle</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 会话空闲期限、最长寿命和清理间隔。默认分别为 900、3600 和 60 秒。与已加载的 lifecycle 配置互斥。 |
| <a class="api-member" id="sandbox-init-workspace-path" data-path="__init__.workspace_path" href="#sandbox-init-workspace-path"><code>workspace_path</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `"/workspace"`</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandbox-init-temp-path" data-path="__init__.temp_path" href="#sandbox-init-temp-path"><code>temp_path</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `"/tmp"`</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandbox-init-workspace-mode" data-path="__init__.workspace_mode" href="#sandbox-init-workspace-mode"><code>workspace_mode</code></a><br><code class="api-type">Literal&#91;'sync', 'incremental'&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'`</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandbox-init-workspace-commit" data-path="__init__.workspace_commit" href="#sandbox-init-workspace-commit"><code>workspace_commit</code></a><br><code class="api-type">Literal&#91;'success', 'completed', 'manual'&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'success'`</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandbox-init-mounts" data-path="__init__.mounts" href="#sandbox-init-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandbox-init-vfs" data-path="__init__.vfs" href="#sandbox-init-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含工作区卷的视图只能传给 spawn。 |
| <a class="api-member" id="sandbox-init-commands" data-path="__init__.commands" href="#sandbox-init-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="./command">Command</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandbox-init-services" data-path="__init__.services" href="#sandbox-init-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandbox-init-permissions" data-path="__init__.permissions" href="#sandbox-init-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandbox-init-plugins" data-path="__init__.plugins" href="#sandbox-init-plugins"><code>plugins</code></a><br><code class="api-type">Sequence&#91;<a href="./sandboxplugin">SandboxPlugin</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()`</small> | 按声明顺序接收所有会话的事件，默认空。每个插件先调用通用钩子，再调用相应的专用钩子。 |

## `create`

| [`Sandbox`](#sandbox) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-create" data-path="create" href="#sandbox-create"><code>create()</code></a><br><code class="api-type"><a href="./sandbox">Sandbox</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 从宿主配置创建 Sandbox。配置错误会在建立会话或申请实例之前被拒绝。 |
| <a class="api-member" id="sandbox-create-identity" data-path="create.identity" href="#sandbox-create-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a> &#124; str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandbox-create-runtimes" data-path="create.runtimes" href="#sandbox-create-runtimes"><code>runtimes</code></a><br><code class="api-type">Sequence&#91;<a href="./runtimekind">RuntimeKind</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `('bash', 'python')`</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandbox-create-env" data-path="create.env" href="#sandbox-create-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandbox-create-mounts" data-path="create.mounts" href="#sandbox-create-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandbox-create-vfs" data-path="create.vfs" href="#sandbox-create-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含工作区卷的视图只能传给 spawn。 |
| <a class="api-member" id="sandbox-create-plugins" data-path="create.plugins" href="#sandbox-create-plugins"><code>plugins</code></a><br><code class="api-type">Sequence&#91;<a href="./sandboxplugin">SandboxPlugin</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()`</small> | 按声明顺序接收所有会话的事件，默认空。每个插件先调用通用钩子，再调用相应的专用钩子。 |
| <a class="api-member" id="sandbox-create-kwargs" data-path="create.&#42;&#42;kwargs" href="#sandbox-create-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">Any</code><br><small>透传 · 调用约定</small> | 转交给构造器的选项包括 backend、commands、services 和 permissions。 |
| <a class="api-member" id="sandbox-create-backend" data-path="create.backend" href="#sandbox-create-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。 |
| <a class="api-member" id="sandbox-create-limits" data-path="create.limits" href="#sandbox-create-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 宿主指定的资源上限，调用参数只能收紧。 |
| <a class="api-member" id="sandbox-create-lifecycle" data-path="create.lifecycle" href="#sandbox-create-lifecycle"><code>lifecycle</code></a><br><code class="api-type"><a href="./sandboxlifecycle">SandboxLifecycle</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 会话空闲期限、最长寿命和清理间隔。默认分别为 900、3600 和 60 秒。与已加载的 lifecycle 配置互斥。 |
| <a class="api-member" id="sandbox-create-workspace-path" data-path="create.workspace_path" href="#sandbox-create-workspace-path"><code>workspace_path</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 可选 · 默认 `"/workspace"` · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandbox-create-temp-path" data-path="create.temp_path" href="#sandbox-create-temp-path"><code>temp_path</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 可选 · 默认 `"/tmp"` · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandbox-create-workspace-mode" data-path="create.workspace_mode" href="#sandbox-create-workspace-mode"><code>workspace_mode</code></a><br><code class="api-type">Literal&#91;'sync', 'incremental'&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `'sync'` · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandbox-create-workspace-commit" data-path="create.workspace_commit" href="#sandbox-create-workspace-commit"><code>workspace_commit</code></a><br><code class="api-type">Literal&#91;'success', 'completed', 'manual'&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `'success'` · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandbox-create-commands" data-path="create.commands" href="#sandbox-create-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="./command">Command</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandbox-create-services" data-path="create.services" href="#sandbox-create-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandbox-create-permissions" data-path="create.permissions" href="#sandbox-create-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](./sandbox#sandbox-init)</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |

## `list`

| [`Sandbox`](#sandbox) · `list` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-list" data-path="list" href="#sandbox-list"><code>list()</code></a><br><code class="api-type">list&#91;dict&#93;</code><br><small>方法返回 · 调用约定</small> | 返回所有活动会话的元数据快照。每一项的字段与 inspect 一致。 |
| <a class="api-member" id="sandbox-list-return-sandboxid" data-path="list.return.sandboxId" href="#sandbox-list-return-sandboxid"><code>返回项.<wbr>sandboxId</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-list-return-instanceid" data-path="list.return.instanceId" href="#sandbox-list-return-instanceid"><code>返回项.<wbr>instanceId</code></a><br><code class="api-type">str &#124; None</code><br><small>字段 · 必填 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-list-return-mounts" data-path="list.return.mounts" href="#sandbox-list-return-mounts"><code>返回项.<wbr>mounts</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-list-return-executions" data-path="list.return.executions" href="#sandbox-list-return-executions"><code>返回项.<wbr>executions</code></a><br><code class="api-type">dict&#91;str, str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |

## `get`

| [`Sandbox`](#sandbox) · `get` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-get" data-path="get" href="#sandbox-get"><code>get()</code></a><br><code class="api-type">dict &#124; None</code><br><small>方法返回 · 调用约定</small> | 按本次打开的句柄 ID 查找快照。找不到或已关闭时返回空值。 |
| <a class="api-member" id="sandbox-get-sandbox-id" data-path="get.sandbox_id" href="#sandbox-get-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 传入会话的 sandbox ID，逻辑会话编号不能替代它。 |
| <a class="api-member" id="sandbox-get-return-sandboxid" data-path="get.return.sandboxId" href="#sandbox-get-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-get-return-instanceid" data-path="get.return.instanceId" href="#sandbox-get-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">str &#124; None</code><br><small>字段 · 必填 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-get-return-mounts" data-path="get.return.mounts" href="#sandbox-get-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-get-return-executions" data-path="get.return.executions" href="#sandbox-get-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">dict&#91;str, str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |

## `spawn`

| [`Sandbox`](#sandbox) · `spawn` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-spawn" data-path="spawn" href="#sandbox-spawn"><code>spawn()</code></a><br><code class="api-type">AsyncContextManager&#91;<a href="./sandboxsession">SandboxSession</a>&#93;</code><br><small>方法返回 · 调用约定</small> | 打开独立的会话和执行队列。使用结束后应关闭，Python 退出 async with 时自动关闭。 |
| <a class="api-member" id="sandbox-spawn-session-id" data-path="spawn.session_id" href="#sandbox-spawn-session-id"><code>session_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 逻辑会话编号，省略时自动生成。相同编号可关联多次运行，每次打开仍有独立的默认工作区。 |
| <a class="api-member" id="sandbox-spawn-execution-id" data-path="spawn.execution_id" href="#sandbox-spawn-execution-id"><code>execution_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 本轮执行编号，省略时自动生成。宿主可据此关联本轮的多次脚本调用。 |
| <a class="api-member" id="sandbox-spawn-env" data-path="spawn.env" href="#sandbox-spawn-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandbox-spawn-mounts" data-path="spawn.mounts" href="#sandbox-spawn-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 本轮追加的路径到卷的映射。可在此绑定工作区卷（默认 /workspace），省略时自动创建独立可写内存卷。 |
| <a class="api-member" id="sandbox-spawn-vfs" data-path="spawn.vfs" href="#sandbox-spawn-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含工作区卷的视图只能传给 spawn。 |
| <a class="api-member" id="sandbox-spawn-commands" data-path="spawn.commands" href="#sandbox-spawn-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="./command">Command</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 追加本轮命令，不能与已有命令重名。关闭会话时失效。 |
| <a class="api-member" id="sandbox-spawn-services" data-path="spawn.services" href="#sandbox-spawn-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 本轮可调用的宿主服务。同名项覆盖 Sandbox 上的默认服务。 |
| <a class="api-member" id="sandbox-spawn-permissions" data-path="spawn.permissions" href="#sandbox-spawn-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandbox-spawn-defer-compute" data-path="spawn.defer_compute" href="#sandbox-spawn-defer-compute"><code>defer_compute</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `True` · 调用约定</small> | 默认延迟到首次脚本调用才分配计算资源。关闭延迟时，打开会话就会连接后端。 |

## `close`

| [`Sandbox`](#sandbox) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-close" data-path="close" href="#sandbox-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 停止接受新会话，关闭所有活动会话，再释放后端保留的资源。重复调用等待同一次关闭。 |

## 定义与源码注释

```python
class Sandbox:
    """Own the backend and shared capabilities for one identity. Closing also closes all active sessions."""
    @classmethod
    def create(
        cls,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[RuntimeKind] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        plugins: Sequence[SandboxPlugin] = (),
        **kwargs,
    ):
        """Configure shared defaults without starting a worker or allocating a virtual machine."""
        ...

    def __init__(
        self,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[RuntimeKind] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        backend=None,
        limits: ResourceLimits | None = None,
        lifecycle: SandboxLifecycle | None = None,
        workspace_path: str = _DEFAULT_WORKSPACE_PATH,
        temp_path: str = _DEFAULT_TEMP_PATH,
        workspace_mode: Literal["sync", "incremental"] = "sync",
        workspace_commit: Literal["success", "completed", "manual"] = "success",
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        commands=(),
        services=None,
        permissions=None,
        plugins: Sequence[SandboxPlugin] = (),
    ): ...

    @property
    def workspace_path(self) -> str:
        """Logical path of each session's private workspace."""
        ...

    @property
    def temp_path(self) -> str:
        """Logical scratch path. Scripts use TMPDIR for the actual location."""
        ...

    @property
    def runtimes(self) -> tuple[RuntimeKind, ...]:
        """Enabled SDK entry points in host configuration order."""
        ...

    def list(self):
        """Return metadata for the currently open sessions."""
        ...

    def get(self, sandbox_id):
        """Inspect one active session by its sandbox ID."""
        ...

    @asynccontextmanager
    async def spawn(
        self,
        session_id: str | None = None,
        *,
        execution_id: str | None = None,
        env: Mapping[str, str] | None = None,
        mounts: VolumeMounts | None = None,
        vfs: VirtualFileSystem | None = None,
        commands=(),
        services=None,
        permissions=None,
        defer_compute=True,
    ):
        """Open a fresh handle. Reusing session_id groups runs but each default workspace is private.

        Compute starts on the first command by default.
        """
        ...

    async def close(self):
        """Stop accepting sessions, close every session, then release backend resources."""
        ...
```

<!-- /api -->
