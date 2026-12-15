---
outline: 2
pageClass: api-reference
---

# Python API 参考

`best-sandbox 0.3.0` · Python 3.11 及以上 · [TypeScript API](./typescript) · [符号索引](#符号索引) · [运行完整示例](../guide#生成一份报告)

用 `uv add /path/to/dist/best_sandbox-0.3.0-py3-none-*.whl` [安装本地 wheel](../release#使用本地发行包)，导入名为 `best_sandbox`。下面的程序在独立工作区读回一段文字，无需启动计算实例。

```python
import asyncio
from best_sandbox import Sandbox

async def main():
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            await session.write_file("/workspace/message", "hello")
            print(await session.read_file("/workspace/message"))
    finally:
        await box.close()

asyncio.run(main())
```

本页覆盖根包 `__all__`、公开子模块中自行定义的 API 和三个可选框架入口。先从索引选对象，再点击成员名定位到对应条目。例如 [run 的输出上限](#sandboxsession-run-max-output-bytes)、[结果的退出码](#sandboxresult-exit-code) 和 [命令回调的参数](#command-handler-args)。

表中列出字段、构造参数、继承成员和返回值。`async` 方法的类型表示 `await` 后的结果。标有「调用约定」的类型依据实现补充，包含未注解的参数和字典中的键。展开「完整定义与源码注释」可核对原始签名、装饰器、默认值与文档字符串，`...` 省略函数体。

## 符号索引

- **入口与会话**　[Sandbox](#sandbox) · [SandboxSession](#sandboxsession) · [SandboxResult](#sandboxresult)
- **脚本运行时**　[BashRuntime](#bashruntime) · [PythonRuntime](#pythonruntime) · [NodeRuntime](#noderuntime)
- **身份与上下文**　[SandboxIdentity](#sandboxidentity) · [SandboxStorage](#sandboxstorage) · [SessionScope](#sessionscope)
- **配置与权限**　[SandboxConfig](#sandboxconfig) · [SandboxPermissions](#sandboxpermissions)
- **宿主接口**　[Command](#command) · [CommandResult](#commandresult) · [Observer](#observer) · [Logger](#logger)
- **卷与文件**　[Mount](#mount) · [Volume](#volume) · [VolumeCapabilities](#volumecapabilities) · [FileStat](#filestat) · [MemoryVolume](#memoryvolume) · [DirectoryVolume](#directoryvolume) · [HttpVolume](#httpvolume) · [LIMIT](#volumes-limit) · [check](#volumes-check) · [digest](#volumes-digest)
- **执行后端**　[SandboxBackend](#sandboxbackend) · [local_backend](#local-backend) · [MacOSSandboxBackend](#macossandboxbackend) · [LinuxSandboxBackend](#linuxsandboxbackend) · [DockerSandboxBackend](#dockersandboxbackend) · [MicroVMBackend](#microvmbackend) · [AgentEnvBackend](#agentenvbackend) · [E2BSandboxBackend](#e2bsandboxbackend) · [CubeSandboxBackend](#cubesandboxbackend) · [CustomBackend](#custombackend) · [backend_from_config](#backends-backend-from-config)
- **受信代码工作区**　[Workspace](#workspace) · [temporary_workspace](#temporary-workspace)
- **LangChain**　[langchain](#module-langchain) · [SandboxMiddleware](#langchain-sandboxmiddleware) · [sandbox_tools](#langchain-sandbox-tools)
- **DeepSeek Harness**　[dsh](#module-dsh) · [create_server](#dsh-create-server) · [plugin_config](#dsh-plugin-config)
- **Pi Agent**　[piagent](#module-piagent) · [sandbox_tools](#piagent-sandbox-tools) · [attach_sandbox_tools](#piagent-attach-sandbox-tools)
- **根包模块**　[runtimes](#module-runtimes) · [core](#core) · [config](#config) · [volumes](#volumes) · [backends](#backends) · [workspace](#module-workspace)
- **签名依赖**　[_Local](#backends-local)

## 入口与会话

### Sandbox {#sandbox}

`create` 和 `spawn` 都接受 [`env`](../concepts/environment) 字符串映射。配置文件中的默认值可被 Sandbox、会话和单次执行按名称依次覆盖。`box.env` 保存当前 Sandbox 的只读默认值。

一组共享配置和一个隔离键对应一个 [Sandbox](../concepts/sandbox)。先调用 `Sandbox.create` 注册能力，再用 `spawn` 打开会话。`list` 和 `get` 返回元数据快照，使用会话对象操作文件。先关闭所有会话，最后关闭 Sandbox，释放后端保留的实例。

`create` 的参数表同时列出由 `**kwargs` 传给构造器的关键字。`spawn` 返回异步上下文管理器，使用 `async with`。`defer_compute=False` 会在进入上下文时打开后端。`get` 找不到活动会话时返回 `None`。

<!-- api:Sandbox -->

类 · `from best_sandbox import Sandbox` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L216)

**方法索引**　[`__init__`](#sandbox-init) · [`create`](#sandbox-create) · [`list`](#sandbox-list) · [`get`](#sandbox-get) · [`spawn`](#sandbox-spawn) · [`close`](#sandbox-close)

| [`Sandbox`](#sandbox) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-identity" href="#sandbox-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a></code><br><small>属性 · 调用约定</small> | 此对象持有的规范化身份。所有子会话共用同一个隔离键和版本。 |
| <a class="api-member" id="sandbox-env" href="#sandbox-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>属性 · 调用约定</small> | 只读的默认环境。子会话可按键覆盖，宿主进程环境不会自动复制。 |
| <a class="api-member" id="sandbox-backend" href="#sandbox-backend"><code>backend</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a></code><br><small>属性 · 调用约定</small> | 当前选择的计算后端。关闭 Sandbox 时会释放它保留的资源。 |
| <a class="api-member" id="sandbox-permissions" href="#sandbox-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>属性 · 调用约定</small> | 后续会话权限的上限。与每次 spawn 传入的限制取交集。 |
| <a class="api-member" id="sandbox-mounts" href="#sandbox-mounts"><code>mounts</code></a><br><code class="api-type">tuple&#91;<a href="#mount">Mount</a>, ...&#93;</code><br><small>属性 · 调用约定</small> | 每次打开会话时加入的共享卷。私有工作区需要在 spawn 时配置。 |
| <a class="api-member" id="sandbox-commands" href="#sandbox-commands"><code>commands</code></a><br><code class="api-type">tuple&#91;<a href="#command">Command</a>, ...&#93;</code><br><small>属性 · 调用约定</small> | 所有会话共用的命令定义。脚本只能调用已注册的回调。 |
| <a class="api-member" id="sandbox-services" href="#sandbox-services"><code>services</code></a><br><code class="api-type">dict&#91;str, Callable&#93;</code><br><small>属性 · 调用约定</small> | 共享的宿主服务表，在会话创建时与本次指定的服务合并。 |
| <a class="api-member" id="sandbox-logger" href="#sandbox-logger"><code>logger</code></a><br><code class="api-type"><a href="#logger">Logger</a> &#124; None</code><br><small>属性 · 调用约定</small> | 当前事件日志接收器。未设置时不写日志。 |
| <a class="api-member" id="sandbox-runtimes" href="#sandbox-runtimes"><code>runtimes</code></a><br><code class="api-type">tuple&#91;Literal&#91;'bash', 'python', 'js', 'ts'&#93;, ...&#93;</code><br><small>只读 · 属性</small> | 已启用入口的只读名称列表，决定会话可运行的语言和适配器注册的工具。 |

| [`Sandbox`](#sandbox) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-init" href="#sandbox-init"><code>__init__()</code></a><br><code class="api-type"><a href="#sandbox">Sandbox</a></code><br><small>构造</small> | 创建共享配置对象，不启动计算。通常使用 create。 |
| <a class="api-member" id="sandbox-init-identity" href="#sandbox-init-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a> &#124; str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandbox-init-runtimes" href="#sandbox-init-runtimes"><code>runtimes</code></a><br><code class="api-type">Sequence&#91;str &#124; <a href="#bashruntime">BashRuntime</a> &#124; <a href="#pythonruntime">PythonRuntime</a> &#124; <a href="#noderuntime">NodeRuntime</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `('bash', 'python')`</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandbox-init-env" href="#sandbox-init-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandbox-init-backend" href="#sandbox-init-backend"><code>backend</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。 |
| <a class="api-member" id="sandbox-init-mounts" href="#sandbox-init-mounts"><code>mounts</code></a><br><code class="api-type">Sequence&#91;<a href="#mount">Mount</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 要挂载的卷。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandbox-init-commands" href="#sandbox-init-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="#command">Command</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandbox-init-services" href="#sandbox-init-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandbox-init-permissions" href="#sandbox-init-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandbox-init-observer" href="#sandbox-init-observer"><code>observer</code></a><br><code class="api-type"><a href="#observer">Observer</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 同步接收生命周期事件，默认不注册。处理器异常不会中断任务。 |
| <a class="api-member" id="sandbox-init-logger" href="#sandbox-init-logger"><code>logger</code></a><br><code class="api-type"><a href="#logger">Logger</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 接收序列化的事件文本，默认关闭。避免将敏感数据放入调用编号。 |
| <a class="api-member" id="sandbox-init-plugins" href="#sandbox-init-plugins"><code>plugins</code></a><br><code class="api-type">Sequence&#91;<a href="#observer">Observer</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 附加观测器列表，默认空。按传入顺序在主观测器之后执行。 |

| [`Sandbox`](#sandbox) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-create" href="#sandbox-create"><code>create()</code></a><br><code class="api-type"><a href="#sandbox">Sandbox</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 从宿主配置创建 Sandbox。配置错误会在建立会话或申请实例之前被拒绝。 |
| <a class="api-member" id="sandbox-create-identity" href="#sandbox-create-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a> &#124; str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandbox-create-runtimes" href="#sandbox-create-runtimes"><code>runtimes</code></a><br><code class="api-type">Sequence&#91;str &#124; <a href="#bashruntime">BashRuntime</a> &#124; <a href="#pythonruntime">PythonRuntime</a> &#124; <a href="#noderuntime">NodeRuntime</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `('bash', 'python')`</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandbox-create-env" href="#sandbox-create-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandbox-create-kwargs" href="#sandbox-create-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">Any</code><br><small>透传 · 调用约定</small> | 转交给构造器的选项包括 backend、mounts、commands、services、permissions、observer、logger 和 plugins。 |
| <a class="api-member" id="sandbox-create-backend" href="#sandbox-create-backend"><code>backend</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 计算提供方。默认按平台选择，首次需要执行脚本时才打开句柄。 |
| <a class="api-member" id="sandbox-create-mounts" href="#sandbox-create-mounts"><code>mounts</code></a><br><code class="api-type">Sequence&#91;<a href="#mount">Mount</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 要挂载的卷。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandbox-create-commands" href="#sandbox-create-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="#command">Command</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandbox-create-services" href="#sandbox-create-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandbox-create-permissions" href="#sandbox-create-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandbox-create-observer" href="#sandbox-create-observer"><code>observer</code></a><br><code class="api-type"><a href="#observer">Observer</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 同步接收生命周期事件，默认不注册。处理器异常不会中断任务。 |
| <a class="api-member" id="sandbox-create-logger" href="#sandbox-create-logger"><code>logger</code></a><br><code class="api-type"><a href="#logger">Logger</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 接收序列化的事件文本，默认关闭。避免将敏感数据放入调用编号。 |
| <a class="api-member" id="sandbox-create-plugins" href="#sandbox-create-plugins"><code>plugins</code></a><br><code class="api-type">Sequence&#91;<a href="#observer">Observer</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`__init__`](#sandbox-init)</small> | 附加观测器列表，默认空。按传入顺序在主观测器之后执行。 |

| [`Sandbox`](#sandbox) · `list` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-list" href="#sandbox-list"><code>list()</code></a><br><code class="api-type">list&#91;dict&#93;</code><br><small>方法返回 · 调用约定</small> | 返回所有活动会话的元数据快照。每一项的字段与 inspect 一致。 |
| <a class="api-member" id="sandbox-list-return-sandboxid" href="#sandbox-list-return-sandboxid"><code>返回项.<wbr>sandboxId</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-list-return-instanceid" href="#sandbox-list-return-instanceid"><code>返回项.<wbr>instanceId</code></a><br><code class="api-type">str &#124; None</code><br><small>字段 · 必填 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-list-return-mounts" href="#sandbox-list-return-mounts"><code>返回项.<wbr>mounts</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-list-return-executions" href="#sandbox-list-return-executions"><code>返回项.<wbr>executions</code></a><br><code class="api-type">dict&#91;str, str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |

| [`Sandbox`](#sandbox) · `get` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-get" href="#sandbox-get"><code>get()</code></a><br><code class="api-type">dict &#124; None</code><br><small>方法返回 · 调用约定</small> | 按本次打开的句柄 ID 查找快照。找不到或已关闭时返回空值。 |
| <a class="api-member" id="sandbox-get-sandbox-id" href="#sandbox-get-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 传入会话的 sandbox ID，逻辑会话编号不能替代它。 |
| <a class="api-member" id="sandbox-get-return-sandboxid" href="#sandbox-get-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandbox-get-return-instanceid" href="#sandbox-get-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">str &#124; None</code><br><small>字段 · 必填 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandbox-get-return-mounts" href="#sandbox-get-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandbox-get-return-executions" href="#sandbox-get-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">dict&#91;str, str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |

| [`Sandbox`](#sandbox) · `spawn` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-spawn" href="#sandbox-spawn"><code>spawn()</code></a><br><code class="api-type">AsyncContextManager&#91;<a href="#sandboxsession">SandboxSession</a>&#93;</code><br><small>方法返回 · 调用约定</small> | 打开独立的会话和执行队列。使用结束后应关闭，Python 退出 async with 时自动关闭。 |
| <a class="api-member" id="sandbox-spawn-session-id" href="#sandbox-spawn-session-id"><code>session_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 逻辑会话编号，省略时自动生成。复用编号只会复用存储路径，不会共享默认内存卷。 |
| <a class="api-member" id="sandbox-spawn-execution-id" href="#sandbox-spawn-execution-id"><code>execution_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 本轮执行编号，省略时自动生成。它参与快照路径计算，与单次脚本调用 ID 分开。 |
| <a class="api-member" id="sandbox-spawn-env" href="#sandbox-spawn-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandbox-spawn-mounts" href="#sandbox-spawn-mounts"><code>mounts</code></a><br><code class="api-type">Sequence&#91;<a href="#mount">Mount</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 追加本轮挂载。可在此指定 /workspace，省略时自动创建独立可写内存卷。 |
| <a class="api-member" id="sandbox-spawn-commands" href="#sandbox-spawn-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="#command">Command</a>&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 追加本轮命令，不能与已有命令重名。关闭会话时失效。 |
| <a class="api-member" id="sandbox-spawn-services" href="#sandbox-spawn-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 本轮可调用的宿主服务。同名项覆盖 Sandbox 上的默认服务。 |
| <a class="api-member" id="sandbox-spawn-permissions" href="#sandbox-spawn-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 文件与网络限制，默认禁止联网。会话层的限制只能进一步收紧权限。 |
| <a class="api-member" id="sandbox-spawn-defer-compute" href="#sandbox-spawn-defer-compute"><code>defer_compute</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `True` · 调用约定</small> | 默认延迟到首次脚本调用才分配计算资源。关闭延迟时，打开会话就会连接后端。 |

| [`Sandbox`](#sandbox) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandbox-close" href="#sandbox-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 释放后端保留的空闲资源。若仍有活动会话，先关闭这些会话再重试。 |

::: details 完整定义与源码注释

```python
class Sandbox:
    """Own the backend and shared capabilities for one identity. Close after all sessions have ended."""
    @classmethod
    def create(
        cls,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[str | BashRuntime | PythonRuntime | NodeRuntime] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        **kwargs,
    ):
        """Configure shared defaults without starting a worker or allocating a virtual machine."""
        ...

    def __init__(
        self,
        *,
        identity: SandboxIdentity | str | None = None,
        runtimes: Sequence[str | BashRuntime | PythonRuntime | NodeRuntime] = (
            "bash",
            "python",
        ),
        env: Mapping[str, str] | None = None,
        backend=None,
        mounts=(),
        commands=(),
        services=None,
        permissions=None,
        observer=None,
        logger=None,
        plugins=(),
    ): ...

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js", "ts"], ...]:
        """Enabled SDK entry points in tool registration order."""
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
        mounts=(),
        commands=(),
        services=None,
        permissions=None,
        defer_compute=True,
    ):
        """Open a fresh handle. Reusing session_id keeps the workspace key and opens a new default volume.

        Compute starts on the first command by default.
        """
        ...

    async def close(self):
        """Release retained backend resources after all session handles have been closed."""
        ...
```

:::

<!-- /api -->

### SandboxSession {#sandboxsession}

[会话](../concepts/session)由 `box.spawn()` 创建。文件路径使用 `/workspace/file.txt` 形式的逻辑绝对路径。脚本里的等价写法为 `workspace/file.txt`。

<!-- api:SandboxSession -->

类 · `from best_sandbox import SandboxSession` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L346)

**方法索引**　[`__init__`](#sandboxsession-init) · [`inspect`](#sandboxsession-inspect) · [`listdir`](#sandboxsession-listdir) · [`download`](#sandboxsession-download) · [`read_file`](#sandboxsession-read-file) · [`upload`](#sandboxsession-upload) · [`write_file`](#sandboxsession-write-file) · [`mkdir`](#sandboxsession-mkdir) · [`remove`](#sandboxsession-remove) · [`rename`](#sandboxsession-rename) · [`call`](#sandboxsession-call) · [`archive`](#sandboxsession-archive) · [`run`](#sandboxsession-run) · [`bash`](#sandboxsession-bash) · [`python`](#sandboxsession-python) · [`ts`](#sandboxsession-ts) · [`js`](#sandboxsession-js) · [`cancel`](#sandboxsession-cancel) · [`close`](#sandboxsession-close)

| [`SandboxSession`](#sandboxsession) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-mounts" href="#sandboxsession-mounts"><code>mounts</code></a><br><code class="api-type">dict&#91;str, <a href="#volume">Volume</a>&#93;</code><br><small>属性 · 调用约定</small> | 逻辑根路径到卷实例的映射，包括默认的 /workspace。 |
| <a class="api-member" id="sandboxsession-owner" href="#sandboxsession-owner"><code>owner</code></a><br><code class="api-type"><a href="#sandbox">Sandbox</a></code><br><small>属性 · 调用约定</small> | 拥有此会话的 Sandbox，负责后端及会话生命周期。 |
| <a class="api-member" id="sandboxsession-scope" href="#sandboxsession-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>属性 · 调用约定</small> | 当前身份与权限快照。会话默认环境可从 scope.env 读取。 |
| <a class="api-member" id="sandboxsession-commands" href="#sandboxsession-commands"><code>commands</code></a><br><code class="api-type">dict&#91;str, Callable&#93;</code><br><small>属性 · 调用约定</small> | 当前可由脚本调用的命令处理器，按命令名称索引。 |
| <a class="api-member" id="sandboxsession-services" href="#sandboxsession-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93;</code><br><small>属性 · 调用约定</small> | 当前宿主服务及其处理函数。模型看不到此对象。 |
| <a class="api-member" id="sandboxsession-runtimes" href="#sandboxsession-runtimes"><code>runtimes</code></a><br><code class="api-type">tuple&#91;Literal&#91;'bash', 'python', 'js', 'ts'&#93;, ...&#93;</code><br><small>只读 · 属性</small> | 可执行的语言标识，顺序与工具注册顺序一致。 |
| <a class="api-member" id="sandboxsession-sandbox-id" href="#sandboxsession-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-instance-id" href="#sandboxsession-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 属性 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

| [`SandboxSession`](#sandboxsession) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-init" href="#sandboxsession-init"><code>__init__()</code></a><br><code class="api-type"><a href="#sandboxsession">SandboxSession</a></code><br><small>构造</small> | 会话的底层构造器。应用应使用 Sandbox.spawn 以正确登记和清理会话。 |
| <a class="api-member" id="sandboxsession-init-owner" href="#sandboxsession-init-owner"><code>owner</code></a><br><code class="api-type"><a href="#sandbox">Sandbox</a></code><br><small>参数 · 必填 · 调用约定</small> | 创建此句柄的 Sandbox，提供共享配置和后端。 |
| <a class="api-member" id="sandboxsession-init-scope" href="#sandboxsession-init-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 当前调用的身份、编号、权限和环境。应由 spawn 建立。 |
| <a class="api-member" id="sandboxsession-init-mounts" href="#sandboxsession-init-mounts"><code>mounts</code></a><br><code class="api-type">Sequence&#91;<a href="#mount">Mount</a>&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 合并后的挂载定义，必须保证目标唯一。 |
| <a class="api-member" id="sandboxsession-init-commands" href="#sandboxsession-init-commands"><code>commands</code></a><br><code class="api-type">dict&#91;str, Callable&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 已校验且按名称索引的命令处理器。 |
| <a class="api-member" id="sandboxsession-init-services" href="#sandboxsession-init-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 合并后的宿主服务，提供给 call 方法。 |

| [`SandboxSession`](#sandboxsession) · `inspect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-inspect" href="#sandboxsession-inspect"><code>inspect()</code></a><br><code class="api-type">dict</code><br><small>方法返回 · 调用约定</small> | 返回此刻的挂载名、实例 ID 和执行状态快照，不包含源码、环境变量或文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-sandboxid" href="#sandboxsession-inspect-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-inspect-return-instanceid" href="#sandboxsession-inspect-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">str &#124; None</code><br><small>字段 · 必填 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-inspect-return-mounts" href="#sandboxsession-inspect-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions" href="#sandboxsession-inspect-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">dict&#91;str, str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |

| [`SandboxSession`](#sandboxsession) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-listdir" href="#sandboxsession-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回 · 调用约定</small> | 列举可见的直接子项。目录条目以斜线结尾，拒绝读取的路径不会列出。 |
| <a class="api-member" id="sandboxsession-listdir-path" href="#sandboxsession-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 逻辑目录路径。传 / 列出顶层挂载，传 /workspace 列出工作区内容。 |

| [`SandboxSession`](#sandboxsession) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-download" href="#sandboxsession-download"><code>download()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="sandboxsession-download-path" href="#sandboxsession-download-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-download-max-bytes" href="#sandboxsession-download-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `LIMIT` · 调用约定</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

| [`SandboxSession`](#sandboxsession) · `read_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-read-file" href="#sandboxsession-read-file"><code>read_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="sandboxsession-read-file-path" href="#sandboxsession-read-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

| [`SandboxSession`](#sandboxsession) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-upload" href="#sandboxsession-upload"><code>upload()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="sandboxsession-upload-path" href="#sandboxsession-upload-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-upload-data" href="#sandboxsession-upload-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 要保存的二进制内容，最大 32 MiB。 |
| <a class="api-member" id="sandboxsession-upload-exclusive" href="#sandboxsession-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

| [`SandboxSession`](#sandboxsession) · `write_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-write-file" href="#sandboxsession-write-file"><code>write_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="sandboxsession-write-file-path" href="#sandboxsession-write-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-write-file-text" href="#sandboxsession-write-file-text"><code>text</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="sandboxsession-write-file-kwargs" href="#sandboxsession-write-file-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">bool</code><br><small>透传 · 调用约定</small> | 传给 upload 的关键字选项。exclusive 默认为 False，设为 True 可防止意外覆盖。 |
| <a class="api-member" id="sandboxsession-write-file-exclusive" href="#sandboxsession-write-file-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 关键字 · 可选 · 默认 `False` · 调用约定 · 转交 [`upload`](#sandboxsession-upload)</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

| [`SandboxSession`](#sandboxsession) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-mkdir" href="#sandboxsession-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在已挂载的卷内创建目录。父目录须已存在，且卷必须允许 mkdir。 |
| <a class="api-member" id="sandboxsession-mkdir-path" href="#sandboxsession-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

| [`SandboxSession`](#sandboxsession) · `remove` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-remove" href="#sandboxsession-remove"><code>remove()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件或空目录，不做递归删除。 |
| <a class="api-member" id="sandboxsession-remove-path" href="#sandboxsession-remove-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-remove-directory" href="#sandboxsession-remove-directory"><code>directory</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 默认按文件删除。删除空目录时必须设为真。 |

| [`SandboxSession`](#sandboxsession) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-rename" href="#sandboxsession-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在同一个卷内移动或重命名，跨卷操作会被拒绝。 |
| <a class="api-member" id="sandboxsession-rename-path" href="#sandboxsession-rename-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-rename-target" href="#sandboxsession-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 目标的逻辑绝对路径，必须与源路径属于同一挂载。 |

| [`SandboxSession`](#sandboxsession) · `call` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-call" href="#sandboxsession-call"><code>call()</code></a><br><code class="api-type">Any</code><br><small>async · 方法返回 · 调用约定</small> | 直接调用宿主注册的服务，可等待异步结果。不会为此启动计算实例。 |
| <a class="api-member" id="sandboxsession-call-name" href="#sandboxsession-call-name"><code>name</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 服务注册名，必须在会话服务表中存在。 |
| <a class="api-member" id="sandboxsession-call-input" href="#sandboxsession-call-input"><code>input</code></a><br><code class="api-type">Any</code><br><small>参数 · 必填 · 调用约定</small> | 传给服务的业务参数。处理器的第一个参数由 SDK 注入会话作用域。 |

| [`SandboxSession`](#sandboxsession) · `archive` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-archive" href="#sandboxsession-archive"><code>archive()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 将可见的工作区内容打包为内存 ZIP，不包括其他挂载。 |

| [`SandboxSession`](#sandboxsession) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-run" href="#sandboxsession-run"><code>run()</code></a><br><code class="api-type"><a href="#sandboxresult">SandboxResult</a></code><br><small>async · 方法返回</small> | 按已启用的语言名称执行代码，返回输出、退出码和调用编号。超时通常返回 124，取消会中断等待。 |
| <a class="api-member" id="sandboxsession-run-kind" href="#sandboxsession-run-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'bash', 'python', 'js', 'ts'&#93;</code><br><small>参数 · 必填</small> | 内置入口 bash、python、ts 或 js。未启用的名称在入队前报错。 |
| <a class="api-member" id="sandboxsession-run-code" href="#sandboxsession-run-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-run-timeout" href="#sandboxsession-run-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30` · 调用约定</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-run-max-output-bytes" href="#sandboxsession-run-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `1048576` · 调用约定</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-run-call-id" href="#sandboxsession-run-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |
| <a class="api-member" id="sandboxsession-run-env" href="#sandboxsession-run-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |

| [`SandboxSession`](#sandboxsession) · `bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bash" href="#sandboxsession-bash"><code>bash()</code></a><br><code class="api-type"><a href="#sandboxresult">SandboxResult</a></code><br><small>async · 方法返回 · 调用约定</small> | 在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。 |
| <a class="api-member" id="sandboxsession-bash-code" href="#sandboxsession-bash-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-bash-env" href="#sandboxsession-bash-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-bash-kwargs" href="#sandboxsession-bash-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-bash-timeout" href="#sandboxsession-bash-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-bash-max-output-bytes" href="#sandboxsession-bash-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-bash-call-id" href="#sandboxsession-bash-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

| [`SandboxSession`](#sandboxsession) · `python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-python" href="#sandboxsession-python"><code>python()</code></a><br><code class="api-type"><a href="#sandboxresult">SandboxResult</a></code><br><small>async · 方法返回 · 调用约定</small> | 在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。 |
| <a class="api-member" id="sandboxsession-python-code" href="#sandboxsession-python-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-python-env" href="#sandboxsession-python-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-python-kwargs" href="#sandboxsession-python-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-python-timeout" href="#sandboxsession-python-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-python-max-output-bytes" href="#sandboxsession-python-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-python-call-id" href="#sandboxsession-python-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

| [`SandboxSession`](#sandboxsession) · `ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-ts" href="#sandboxsession-ts"><code>ts()</code></a><br><code class="api-type"><a href="#sandboxresult">SandboxResult</a></code><br><small>async · 方法返回</small> | 以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。 |
| <a class="api-member" id="sandboxsession-ts-code" href="#sandboxsession-ts-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-ts-env" href="#sandboxsession-ts-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-ts-kwargs" href="#sandboxsession-ts-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-ts-timeout" href="#sandboxsession-ts-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-ts-max-output-bytes" href="#sandboxsession-ts-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-ts-call-id" href="#sandboxsession-ts-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

| [`SandboxSession`](#sandboxsession) · `js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-js" href="#sandboxsession-js"><code>js()</code></a><br><code class="api-type"><a href="#sandboxresult">SandboxResult</a></code><br><small>async · 方法返回 · 调用约定</small> | 按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。 |
| <a class="api-member" id="sandboxsession-js-code" href="#sandboxsession-js-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-js-env" href="#sandboxsession-js-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-js-kwargs" href="#sandboxsession-js-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-js-timeout" href="#sandboxsession-js-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-js-max-output-bytes" href="#sandboxsession-js-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-js-call-id" href="#sandboxsession-js-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

| [`SandboxSession`](#sandboxsession) · `cancel` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-cancel" href="#sandboxsession-cancel"><code>cancel()</code></a><br><code class="api-type">bool</code><br><small>async · 方法返回 · 调用约定</small> | 请求取消指定任务。返回真表示找到待处理调用，仍应等待原任务完成清理。 |
| <a class="api-member" id="sandboxsession-cancel-call-id" href="#sandboxsession-cancel-call-id"><code>call_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 提交脚本时指定或由 SDK 生成的调用编号。 |

| [`SandboxSession`](#sandboxsession) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-close" href="#sandboxsession-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 取消未完成任务并释放后端句柄。关闭后不能再提交脚本或访问工作区。 |

::: details 完整定义与源码注释

```python
class SandboxSession:
    """A private workspace and a serial queue of executions. Host file and service calls can run independently."""
    def __init__(self, owner, scope, mounts, commands, services): ...

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js", "ts"], ...]:
        """The immutable runtime list selected by the sandbox owner."""
        ...

    @property
    def sandbox_id(self): ...

    @property
    def instance_id(self): ...

    def inspect(self):
        """Return execution states and mount names without exposing script text or file data."""
        ...

    async def listdir(self, path):
        """List the visible children of a logical directory, excluding denied paths."""
        ...

    async def download(self, path, *, max_bytes=LIMIT):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        ...

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        ...

    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        ...

    async def write_file(self, path, text, **kwargs):
        """Encode text as UTF-8 and apply the same version checks as a binary upload."""
        ...

    async def mkdir(self, path): ...

    async def remove(self, path, *, directory=False): ...

    async def rename(self, path, target):
        """Move an entry within a single volume after checking both paths."""
        ...

    async def call(self, name, input):
        """Invoke a trusted host service without booting compute or registering a shell command."""
        ...

    async def archive(self):
        """Build an in-memory ZIP of the visible workspace."""
        ...

    async def run(
        self,
        kind: Literal["bash", "python", "js", "ts"],
        code: str,
        *,
        timeout=30,
        max_output_bytes=1048576,
        call_id=None,
        env: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        """Serialize commands per session. The execution timeout excludes time spent waiting in the queue."""
        ...

    async def bash(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves."""
        ...

    async def python(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not."""
        ...

    async def ts(
        self, code: str, *, env: Mapping[str, str] | None = None, **kwargs
    ) -> SandboxResult:
        """Run TypeScript as a Node.js ES module with erasable types and no type checking."""
        ...

    async def js(self, code: str, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Node.js ES module. Enable js in Sandbox.create before use."""
        ...

    async def cancel(self, call_id):
        """Request cancellation by call ID. Return false when that call is no longer pending."""
        ...

    async def close(self):
        """Cancel queued and running work, then release the execution handle."""
        ...
```

:::

<!-- /api -->

### SandboxResult {#sandboxresult}

继承 [CommandResult](#commandresult) 的 `stdout`、`stderr` 和 `exit_code`，再增加超时标志与调用编号。非零退出可以正常返回结果。超时检查 `timed_out` 与退出码 124。传输或提交失败可能抛出异常。

<!-- api:SandboxResult -->

类 · `from best_sandbox import SandboxResult` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L178)

| [`SandboxResult`](#sandboxresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxresult-stdout" href="#sandboxresult-stdout"><code>stdout</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''` · 来自 [CommandResult](#commandresult)</small> | 标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。 |
| <a class="api-member" id="sandboxresult-stderr" href="#sandboxresult-stderr"><code>stderr</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''` · 来自 [CommandResult](#commandresult)</small> | 标准错误文本。命令回调未提供时使用空字符串。非空也可能正常退出。 |
| <a class="api-member" id="sandboxresult-exit-code" href="#sandboxresult-exit-code"><code>exit_code</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0` · 来自 [CommandResult](#commandresult)</small> | 退出状态。0 表示成功，非零值要检查标准错误。命令回调省略时按 0 处理。 |
| <a class="api-member" id="sandboxresult-timed-out" href="#sandboxresult-timed-out"><code>timed_out</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 是否因超时结束，默认假。内置运行时以 124 表示超时，脚本应避免自行使用该退出码。 |
| <a class="api-member" id="sandboxresult-call-id" href="#sandboxresult-call-id"><code>call_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class SandboxResult(CommandResult):
    """Execution output with the session-local call ID and a separate timeout flag."""
    timed_out: bool = False
    call_id: str = ''
```

:::

<!-- /api -->

## 脚本运行时

`Sandbox.create` 的 `runtimes` 选项接受内置对象或字符串标识。列表至少包含一项，每种语言只能出现一次。`box.runtimes` 和 `session.runtimes` 以只读形式给出选定的名称。`run` 会在入队前拒绝未启用的运行时，框架工具按同一份列表注册。实际的解释器由执行端提供。

### BashRuntime {#bashruntime}

启用 `bash`，以非交互方式执行脚本。等价于在 `runtimes` 列表中写 `"bash"`。

<!-- api:BashRuntime -->

类 · `from best_sandbox import BashRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L9)

| [`BashRuntime`](#bashruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="bashruntime-kind" href="#bashruntime-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'bash'&#93;</code><br><small>只读 · 固定 · 值 `'bash'`</small> | 固定为 bash，选择不加载 profile 和 rc 文件的 Bash 进程。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class BashRuntime:
    """Select non-interactive Bash without profile or rc files."""
    kind: Literal['bash'] = field(default='bash', init=False)
```

:::

<!-- /api -->

### PythonRuntime {#pythonruntime}

启用 `python`。每次调用启动独立的 Python 3 解释器。默认与 Bash 一同启用。

<!-- api:PythonRuntime -->

类 · `from best_sandbox import PythonRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L16)

| [`PythonRuntime`](#pythonruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="pythonruntime-kind" href="#pythonruntime-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'python'&#93;</code><br><small>只读 · 固定 · 值 `'python'`</small> | 固定为 python，使用隔离模式启动 Python 3 解释器。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class PythonRuntime:
    """Select a fresh, isolated Python 3 interpreter."""
    kind: Literal['python'] = field(default='python', init=False)
```

:::

<!-- /api -->

### NodeRuntime {#noderuntime}

使用 `NodeRuntime("ts")` 选择 TypeScript，`NodeRuntime()` 保留 JavaScript 模式。两者都使用 [Node.js ES 模块](../concepts/javascript)，支持顶层 `await`。可直接在 `runtimes` 列表中写 `"ts"` 或 `"js"`。

<!-- api:NodeRuntime -->

类 · `from best_sandbox import NodeRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L23)

| [`NodeRuntime`](#noderuntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="noderuntime-kind" href="#noderuntime-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'js', 'ts'&#93;</code><br><small>只读 · 字段 · 默认 `'js'`</small> | 用 ts 启用原生类型擦除，用 js 执行普通 JavaScript。为兼容已有的显式配置，单独构造 NodeRuntime() 默认取 js。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class NodeRuntime:
    """Select Node.js ES modules. Use 'ts' for type stripping or 'js' for plain JavaScript."""
    kind: Literal['js', 'ts'] = 'js'
```

:::

<!-- /api -->

## 身份与上下文

### SandboxIdentity {#sandboxidentity}

宿主用[隔离键](../concepts/identity)和版本划分存储与空闲实例的复用范围。创建 Sandbox 时可以传入非空白字符串或 `SandboxIdentity`，也可以省略以生成随机键。`version` 默认为 1，必须是正的安全整数。

<!-- api:SandboxIdentity -->

类 · `from best_sandbox import SandboxIdentity` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L44)

| [`SandboxIdentity`](#sandboxidentity) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxidentity-key" href="#sandboxidentity-key"><code>key</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `_id()`</small> | 非空白 Unicode 字符串，按原样参与散列。使用稳定值可复用存储命名空间，Python 省略时生成随机键。 |
| <a class="api-member" id="sandboxidentity-version" href="#sandboxidentity-version"><code>version</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `1`</small> | 正整数，默认 1，最大 2⁵³ − 1。递增会换用新的存储前缀与空闲实例池，不会迁移旧数据。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class SandboxIdentity:
    """Host-defined isolation key. Increment version to start a new storage and idle VM namespace."""
    key: str = field(default_factory=_id)
    version: int = 1
```

:::

<!-- /api -->

### SandboxStorage {#sandboxstorage}

生成跨语言一致的 [SHA-256 存储键](../concepts/storage)。`root` 与 `shared` 取决于隔离键和版本，`session` 与 `workspace` 再按逻辑会话分组，`snapshots` 进一步区分每次执行。保存与恢复由应用实现。

<!-- api:SandboxStorage -->

类 · `from best_sandbox import SandboxStorage` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L63)

| [`SandboxStorage`](#sandboxstorage) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-identity" href="#sandboxstorage-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a></code><br><small>只读 · 属性</small> | 规范化后的隔离键和版本。 |
| <a class="api-member" id="sandboxstorage-session-id" href="#sandboxstorage-session-id"><code>session_id</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 用于派生会话路径的原始逻辑编号。 |
| <a class="api-member" id="sandboxstorage-execution-id" href="#sandboxstorage-execution-id"><code>execution_id</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 用于派生快照路径的原始执行编号。 |
| <a class="api-member" id="sandboxstorage-root" href="#sandboxstorage-root"><code>root</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 隔离根键。sandboxes/ 后接身份键与版本组成的 JSON 数组的 SHA-256 摘要。 |
| <a class="api-member" id="sandboxstorage-shared" href="#sandboxstorage-shared"><code>shared</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 根键下的 shared 前缀，适合显式共享给同一身份的多个会话。 |
| <a class="api-member" id="sandboxstorage-session" href="#sandboxstorage-session"><code>session</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 根键下的 sessions/ 与逻辑会话编号摘要。相同身份与逻辑编号会得到相同的前缀。 |
| <a class="api-member" id="sandboxstorage-workspace" href="#sandboxstorage-workspace"><code>workspace</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 会话键下的 workspace 前缀。需由应用将它映射到持久卷。 |
| <a class="api-member" id="sandboxstorage-snapshots" href="#sandboxstorage-snapshots"><code>snapshots</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 会话键下的 snapshots/ 与执行编号摘要，可按轮次保存独立快照。 |

| [`SandboxStorage`](#sandboxstorage) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxstorage-init" href="#sandboxstorage-init"><code>__init__()</code></a><br><code class="api-type"><a href="#sandboxstorage">SandboxStorage</a></code><br><small>构造</small> | 根据身份与两级编号派生可移植的存储路径。不会创建实际目录。 |
| <a class="api-member" id="sandboxstorage-init-identity" href="#sandboxstorage-init-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a> &#124; str</code><br><small>参数 · 必填</small> | 宿主身份对象或稳定字符串。字符串按版本 1 处理。 |
| <a class="api-member" id="sandboxstorage-init-session-id" href="#sandboxstorage-init-session-id"><code>session_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 用于派生会话存储键的非空编号。 |
| <a class="api-member" id="sandboxstorage-init-execution-id" href="#sandboxstorage-init-execution-id"><code>execution_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 用于区分快照的非空执行编号。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True, init=False)
class SandboxStorage:
    """Derive portable storage keys. A session ID groups workspaces across runs without persisting files."""
    identity: SandboxIdentity
    session_id: str
    execution_id: str

    def __init__(
        self, identity: SandboxIdentity | str, session_id: str, execution_id: str
    ): ...

    @property
    def root(self): ...

    @property
    def shared(self): ...

    @property
    def session(self): ...

    @property
    def workspace(self): ...

    @property
    def snapshots(self): ...
```

:::

<!-- /api -->

### SessionScope {#sessionscope}

[环境变量](../concepts/environment)通过只读的 `scope.env` 提供。命令回调读取当前调用的有效值，宿主服务读取会话默认值。脚本内的 `export` 不会回写宿主。

传给宿主回调和后端的[上下文](../concepts/scope)。`identity` 提供隔离键与版本，`storage` 提供存储键，`permissions` 提供本次有效策略。逻辑会话编号可跨运行复用，每次打开都会生成新的 `sandbox_id`。快照和事件字典中的对应键是 `sandboxId`。

<!-- api:SessionScope -->

类 · `from best_sandbox import SessionScope` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L103)

| [`SessionScope`](#sessionscope) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessionscope-identity" href="#sessionscope-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a></code><br><small>只读 · 字段 · 必填</small> | 包含版本的已解析身份，决定存储与云实例的隔离范围。 |
| <a class="api-member" id="sessionscope-session-id" href="#sessionscope-session-id"><code>session_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 逻辑会话分组编号。两个独立句柄可以共享此值。 |
| <a class="api-member" id="sessionscope-execution-id" href="#sessionscope-execution-id"><code>execution_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 当前轮次编号，命令回调可据此关联任务与快照。 |
| <a class="api-member" id="sessionscope-permissions" href="#sessionscope-permissions"><code>permissions</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>只读 · 字段 · 必填</small> | 管理员、Sandbox 和会话限制合并后的实际策略。授权还受卷能力限制。 |
| <a class="api-member" id="sessionscope-sandbox-id" href="#sessionscope-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `_id()`</small> | 当前活动句柄的唯一编号，用于关联观测事件和查询状态。 |
| <a class="api-member" id="sessionscope-env" href="#sessionscope-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>只读 · 字段 · 默认 `dict()`</small> | 只读变量表。宿主服务读取会话默认值，命令回调会看到本次脚本的覆盖值。 |
| <a class="api-member" id="sessionscope-storage" href="#sessionscope-storage"><code>storage</code></a><br><code class="api-type"><a href="#sandboxstorage">SandboxStorage</a></code><br><small>只读 · 属性 · 调用约定</small> | 按当前身份和编号派生的根键、共享键、会话、工作区和快照路径。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class SessionScope:
    """Trusted context. Commands see the effective call environment, services see session defaults."""
    identity: SandboxIdentity
    session_id: str
    execution_id: str
    permissions: SandboxPermissions
    sandbox_id: str = field(default_factory=_id)
    env: Mapping[str, str] = field(default_factory=dict, repr=False, hash=False)

    @property
    def storage(self):
        """Derive stable keys for an external storage implementation."""
        ...
```

:::

<!-- /api -->

## 配置与权限

### SandboxConfig {#sandboxconfig}

从字典或受信的 [TOML 文件](../configuration)创建配置。`from_files` 依次合并配置，只有第一层能指定后端。`permissions(profile)` 返回与管理员上限求交后的策略，`create` 使用它同步构造 Sandbox。

<!-- api:SandboxConfig -->

类 · `from best_sandbox import SandboxConfig` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py#L105)

**方法索引**　[`__init__`](#sandboxconfig-init) · [`from_files`](#sandboxconfig-from-files) · [`from_file`](#sandboxconfig-from-file) · [`permissions`](#sandboxconfig-permissions) · [`create`](#sandboxconfig-create)

| [`SandboxConfig`](#sandboxconfig) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-backend" href="#sandboxconfig-backend"><code>backend</code></a><br><code class="api-type">dict</code><br><small>属性 · 调用约定</small> | 保存后端原始配置表。创建 Sandbox 时据此选择后端。 |

| [`SandboxConfig`](#sandboxconfig) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-init" href="#sandboxconfig-init"><code>__init__()</code></a><br><code class="api-type"><a href="#sandboxconfig">SandboxConfig</a></code><br><small>构造</small> | 校验受信配置、解析模板继承并计算权限上限。 |
| <a class="api-member" id="sandboxconfig-init-data" href="#sandboxconfig-init-data"><code>data</code></a><br><code class="api-type">dict</code><br><small>参数 · 必填 · 调用约定</small> | 解析后的根配置，接受 backend、runtimes、env、permissions 和 default_permissions。 |
| <a class="api-member" id="sandboxconfig-init-requirements" href="#sandboxconfig-init-requirements"><code>requirements</code></a><br><code class="api-type">dict &#124; None</code><br><small>参数 · 可选 · 默认 `None` · 调用约定</small> | 已经解析的管理员权限字典。与各模板求交，省略时不额外收紧。 |
| <a class="api-member" id="sandboxconfig-init-data-backend" href="#sandboxconfig-init-data-backend"><code>data.<wbr>backend</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 后端配置表。type 选择后端，具体参数放在同名子表中。默认 local，按宿主平台选择。 |
| <a class="api-member" id="sandboxconfig-init-data-env" href="#sandboxconfig-init-data-env"><code>data.<wbr>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 宿主提供的基础变量。create、spawn 和单次执行可以按名称覆盖。 |
| <a class="api-member" id="sandboxconfig-init-data-runtimes" href="#sandboxconfig-init-data-runtimes"><code>data.<wbr>runtimes</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 配置中只能写入口名。默认值在 Python 包是 bash、python，在 Node 包是 bash、ts。 |
| <a class="api-member" id="sandboxconfig-init-data-permissions" href="#sandboxconfig-init-data-permissions"><code>data.<wbr>permissions</code></a><br><code class="api-type">dict&#91;str, dict&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 按名称定义权限模板。extends 可指向父模板，不允许循环继承，最终权限受管理员策略限制。 |
| <a class="api-member" id="sandboxconfig-init-data-default-permissions" href="#sandboxconfig-init-data-default-permissions"><code>data.<wbr>default_permissions</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 省略 profile 时选用的模板名。若未指定则采用默认策略并叠加管理员限制。 |

| [`SandboxConfig`](#sandboxconfig) · `from_files` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-from-files" href="#sandboxconfig-from-files"><code>from_files()</code></a><br><code class="api-type"><a href="#sandboxconfig">SandboxConfig</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 按顺序合并受信 TOML 文件。只有首层可指定 backend 和 runtimes。 |
| <a class="api-member" id="sandboxconfig-from-files-paths" href="#sandboxconfig-from-files-paths"><code>paths</code></a><br><code class="api-type">Iterable&#91;str &#124; Path&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 从基础层到覆盖层排列的文件路径，至少一项。后续表按键合并，数组整体替换。 |
| <a class="api-member" id="sandboxconfig-from-files-requirements" href="#sandboxconfig-from-files-requirements"><code>requirements</code></a><br><code class="api-type">str &#124; Path &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

| [`SandboxConfig`](#sandboxconfig) · `from_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-from-file" href="#sandboxconfig-from-file"><code>from_file()</code></a><br><code class="api-type"><a href="#sandboxconfig">SandboxConfig</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 从单个 TOML 文件创建配置，可同时指定独立的管理员上限。 |
| <a class="api-member" id="sandboxconfig-from-file-path" href="#sandboxconfig-from-file-path"><code>path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填 · 调用约定</small> | 配置文件路径。相对路径以进程当前目录为起点。 |
| <a class="api-member" id="sandboxconfig-from-file-requirements" href="#sandboxconfig-from-file-requirements"><code>requirements</code></a><br><code class="api-type">str &#124; Path &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

| [`SandboxConfig`](#sandboxconfig) · `permissions` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-permissions" href="#sandboxconfig-permissions"><code>permissions()</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>方法返回 · 调用约定</small> | 返回应用管理员上限后的权限对象。 |
| <a class="api-member" id="sandboxconfig-permissions-profile" href="#sandboxconfig-permissions-profile"><code>profile</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 可选 · 默认 `None` · 调用约定</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |

| [`SandboxConfig`](#sandboxconfig) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-create" href="#sandboxconfig-create"><code>create()</code></a><br><code class="api-type"><a href="#sandbox">Sandbox</a></code><br><small>方法返回 · 调用约定</small> | 用选定的后端和权限模板创建 Sandbox。未启动计算实例。 |
| <a class="api-member" id="sandboxconfig-create-profile" href="#sandboxconfig-create-profile"><code>profile</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |
| <a class="api-member" id="sandboxconfig-create-env" href="#sandboxconfig-create-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxconfig-create-kwargs" href="#sandboxconfig-create-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">Any</code><br><small>透传 · 调用约定</small> | 转发其他宿主配置，包括 identity、runtimes、mounts、commands、services、observer、logger 和 plugins。 |
| <a class="api-member" id="sandboxconfig-create-identity" href="#sandboxconfig-create-identity"><code>identity</code></a><br><code class="api-type"><a href="#sandboxidentity">SandboxIdentity</a> &#124; str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`create`](#sandbox-create)</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandboxconfig-create-runtimes" href="#sandboxconfig-create-runtimes"><code>runtimes</code></a><br><code class="api-type">Sequence&#91;str &#124; <a href="#bashruntime">BashRuntime</a> &#124; <a href="#pythonruntime">PythonRuntime</a> &#124; <a href="#noderuntime">NodeRuntime</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `配置中的 runtimes` · 转交 [`create`](#sandbox-create)</small> | 显式传入时替换配置的入口列表。配置也未指定时，默认启用 bash 和 python。 |
| <a class="api-member" id="sandboxconfig-create-mounts" href="#sandboxconfig-create-mounts"><code>mounts</code></a><br><code class="api-type">Sequence&#91;<a href="#mount">Mount</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`create`](#sandbox-create)</small> | 要挂载的卷。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandboxconfig-create-commands" href="#sandboxconfig-create-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="#command">Command</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`create`](#sandbox-create)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandboxconfig-create-services" href="#sandboxconfig-create-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`create`](#sandbox-create)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandboxconfig-create-observer" href="#sandboxconfig-create-observer"><code>observer</code></a><br><code class="api-type"><a href="#observer">Observer</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`create`](#sandbox-create)</small> | 同步接收生命周期事件，默认不注册。处理器异常不会中断任务。 |
| <a class="api-member" id="sandboxconfig-create-logger" href="#sandboxconfig-create-logger"><code>logger</code></a><br><code class="api-type"><a href="#logger">Logger</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`create`](#sandbox-create)</small> | 接收序列化的事件文本，默认关闭。避免将敏感数据放入调用编号。 |
| <a class="api-member" id="sandboxconfig-create-plugins" href="#sandboxconfig-create-plugins"><code>plugins</code></a><br><code class="api-type">Sequence&#91;<a href="#observer">Observer</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`create`](#sandbox-create)</small> | 附加观测器列表，默认空。按传入顺序在主观测器之后执行。 |

::: details 完整定义与源码注释

```python
class SandboxConfig:
    """Load trusted TOML layers and intersect the selected permission profile with administrator limits."""
    def __init__(self, data, requirements=None): ...

    @classmethod
    def from_files(cls, paths, *, requirements=None): ...

    @classmethod
    def from_file(cls, path, *, requirements=None): ...

    def permissions(self, profile=None): ...

    def create(self, *, profile=None, env: Mapping[str, str] | None = None, **kwargs): ...
```

:::

<!-- /api -->

### SandboxPermissions {#sandboxpermissions}

[权限策略](../concepts/permissions)按路径段匹配。`denies` 可检查读或写，拒绝读取也禁止写入。`intersect` 返回收紧后的策略。内置后端只接受最终网络策略为 `deny` 的任务。 `parse` 从包含 `filesystem` 和 `network` 的字典解析规则。

<!-- api:SandboxPermissions -->

类 · `from best_sandbox import SandboxPermissions` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py#L37)

| [`SandboxPermissions`](#sandboxpermissions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-deny-read" href="#sandboxpermissions-deny-read"><code>deny_read</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="sandboxpermissions-deny-write" href="#sandboxpermissions-deny-write"><code>deny_write</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="sandboxpermissions-network" href="#sandboxpermissions-network"><code>network</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `'deny'`</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="sandboxpermissions-allowed-domains" href="#sandboxpermissions-allowed-domains"><code>allowed_domains</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

| [`SandboxPermissions`](#sandboxpermissions) · `intersect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-intersect" href="#sandboxpermissions-intersect"><code>intersect()</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>方法返回 · 调用约定</small> | 合并拒绝路径，网络取更严格的模式。两份白名单没有交集时禁止网络。 |
| <a class="api-member" id="sandboxpermissions-intersect-other" href="#sandboxpermissions-intersect-other"><code>other</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 必填 · 调用约定</small> | 需要叠加的限制。传 None 保留当前策略。 |

| [`SandboxPermissions`](#sandboxpermissions) · `denies` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-denies" href="#sandboxpermissions-denies"><code>denies()</code></a><br><code class="api-type">bool</code><br><small>方法返回 · 调用约定</small> | 判断指定路径是否被策略拒绝。返回假时仍需核对挂载和卷能力。 |
| <a class="api-member" id="sandboxpermissions-denies-path" href="#sandboxpermissions-denies-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 要检查的逻辑绝对路径。拒绝父目录也会拒绝其后代。 |
| <a class="api-member" id="sandboxpermissions-denies-write" href="#sandboxpermissions-denies-write"><code>write</code></a><br><code class="api-type">bool</code><br><small>参数 · 可选 · 默认 `False` · 调用约定</small> | 默认按读操作检查。设为真时同时检查读拒绝和写拒绝规则。 |

| [`SandboxPermissions`](#sandboxpermissions) · `parse` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-parse" href="#sandboxpermissions-parse"><code>parse()</code></a><br><code class="api-type"><a href="#sandboxpermissions">SandboxPermissions</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 从单个权限表解析策略。出现未知键时拒绝加载。 |
| <a class="api-member" id="sandboxpermissions-parse-data" href="#sandboxpermissions-parse-data"><code>data</code></a><br><code class="api-type">dict</code><br><small>参数 · 必填 · 调用约定</small> | 只含 filesystem 与 network 子表的权限配置，可以省略任一子表。 |
| <a class="api-member" id="sandboxpermissions-parse-data-filesystem" href="#sandboxpermissions-parse-data-filesystem"><code>data.<wbr>filesystem</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 文件系统限制表，省略时不添加拒绝路径。 |
| <a class="api-member" id="sandboxpermissions-parse-data-filesystem-deny-read" href="#sandboxpermissions-parse-data-filesystem-deny-read"><code>data.<wbr>filesystem.<wbr>deny_read</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="sandboxpermissions-parse-data-filesystem-deny-write" href="#sandboxpermissions-parse-data-filesystem-deny-write"><code>data.<wbr>filesystem.<wbr>deny_write</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="sandboxpermissions-parse-data-network" href="#sandboxpermissions-parse-data-network"><code>data.<wbr>network</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 网络策略表，缺失时使用 deny。 |
| <a class="api-member" id="sandboxpermissions-parse-data-network-mode" href="#sandboxpermissions-parse-data-network-mode"><code>data.<wbr>network.<wbr>mode</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="sandboxpermissions-parse-data-network-allowed-domains" href="#sandboxpermissions-parse-data-network-allowed-domains"><code>data.<wbr>network.<wbr>allowed_domains</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class SandboxPermissions:
    """Deny paths by path segment. A denied read also prevents changes at that path."""
    deny_read: tuple[str, ...] = ()
    deny_write: tuple[str, ...] = ()
    network: str = 'deny'
    allowed_domains: tuple[str, ...] = ()

    def intersect(self, other): ...

    def denies(self, path, write=False): ...

    @classmethod
    def parse(cls, data): ...
```

:::

<!-- /api -->

## 宿主接口

### Command {#command}

在脚本中按名称调用[宿主命令](../plugins/command)。处理器接收当前 Scope 与字符串参数列表，可返回文本或 `CommandResult`，也可以异步完成。命令使用宿主权限，处理器应检查参数与访问权。

<!-- api:Command -->

类 · `from best_sandbox import Command` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L153)

| [`Command`](#command) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-name" href="#command-name"><code>name</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-handler" href="#command-handler"><code>handler</code></a><br><code class="api-type">Callable</code><br><small>只读 · 字段 · 必填</small> | 宿主回调。接收作用域和参数列表，可同步或异步返回字符串或 CommandResult。仅返回字符串时作为成功的标准输出。 |
| <a class="api-member" id="command-handler-scope" href="#command-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 调用方的受信上下文，包含单次执行合并后的环境变量。 |
| <a class="api-member" id="command-handler-args" href="#command-handler-args"><code>handler.<wbr>args</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 脚本传入的参数，不含命令名。最多 256 项，单项长度上限 8192。宿主需要校验内容和访问权限。 |
| <a class="api-member" id="command-handler-return" href="#command-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">str &#124; <a href="#commandresult">CommandResult</a> &#124; Awaitable&#91;str &#124; <a href="#commandresult">CommandResult</a>&#93;</code><br><small>返回 · 调用约定</small> | 字符串会被转换为成功结果。需要报告错误时返回带退出码的 CommandResult。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class Command:
    """Expose a named host callback to scripts. Treat every argument as untrusted input."""
    name: str
    handler: Callable
```

:::

<!-- /api -->

### CommandResult {#commandresult}

回调成功时可以只返回字符串。需指定退出状态时构造该数据类，`stdout` 和 `stderr` 默认为空字符串，`exit_code` 默认为 0。

<!-- api:CommandResult -->

类 · `from best_sandbox import CommandResult` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L169)

| [`CommandResult`](#commandresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commandresult-stdout" href="#commandresult-stdout"><code>stdout</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。 |
| <a class="api-member" id="commandresult-stderr" href="#commandresult-stderr"><code>stderr</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `''`</small> | 标准错误文本。命令回调未提供时使用空字符串。非空也可能正常退出。 |
| <a class="api-member" id="commandresult-exit-code" href="#commandresult-exit-code"><code>exit_code</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0`</small> | 退出状态。0 表示成功，非零值要检查标准错误。命令回调省略时按 0 处理。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class CommandResult:
    """Output of a host command. A nonzero exit status indicates a command failure."""
    stdout: str = ''
    stderr: str = ''
    exit_code: int = 0
```

:::

<!-- /api -->

### Observer {#observer}

用 `record` 同步接收[生命周期事件](../plugins/observer)。`execution.start` 在入队时产生，`execution.end` 带有 `status` 和包括排队时间的 `elapsedMs`。多个观察者可放入 `plugins`。

<!-- api:Observer -->

类 · `from best_sandbox import Observer` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L185)

| [`Observer`](#observer) · `record` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="observer-record" href="#observer-record"><code>record()</code></a><br><code class="api-type">None</code><br><small>方法返回</small> | 同步消费一次生命周期通知。慢操作宜交给外部队列。 |
| <a class="api-member" id="observer-record-event" href="#observer-record-event"><code>event</code></a><br><code class="api-type">dict</code><br><small>参数 · 必填</small> | 只包含生命周期元数据的事件对象，字段随 op 变化。 |
| <a class="api-member" id="observer-record-event-op" href="#observer-record-event-op"><code>event.<wbr>op</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |
| <a class="api-member" id="observer-record-event-backend" href="#observer-record-event-backend"><code>event.<wbr>backend</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="observer-record-event-sandboxid" href="#observer-record-event-sandboxid"><code>event.<wbr>sandboxId</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="observer-record-event-instanceid" href="#observer-record-event-instanceid"><code>event.<wbr>instanceId</code></a><br><code class="api-type">str &#124; None</code><br><small>字段 · 可选 · 调用约定</small> | instance.open 记录的后端实例号。具体后端可能不提供。 |
| <a class="api-member" id="observer-record-event-callid" href="#observer-record-event-callid"><code>event.<wbr>callId</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | execution.start 和 execution.end 中用于关联同一次执行的编号。 |
| <a class="api-member" id="observer-record-event-kind" href="#observer-record-event-kind"><code>event.<wbr>kind</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | execution.start 中要运行的语言名称。 |
| <a class="api-member" id="observer-record-event-elapsedms" href="#observer-record-event-elapsedms"><code>event.<wbr>elapsedMs</code></a><br><code class="api-type">int</code><br><small>字段 · 可选 · 调用约定</small> | execution.end 中从提交到结束的耗时毫秒数，包含排队时间。 |
| <a class="api-member" id="observer-record-event-status" href="#observer-record-event-status"><code>event.<wbr>status</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | execution.end 中的最终状态，可取 succeeded、failed、cancelled 或 timed_out。 |

::: details 完整定义与源码注释

```python
class Observer(Protocol):
    """Receive lifecycle metadata synchronously. Enqueue slow telemetry outside the execution path."""
    def record(self, event: dict) -> None: ...
```

:::

<!-- /api -->

### Logger {#logger}

`info` 接收包含事件元数据的 JSON 文本。与 [Observer](../plugins/observer) 不同，日志器接收序列化后的字符串。建议交给有容量限制的队列处理慢速写入。

<!-- api:Logger -->

类 · `from best_sandbox import Logger` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L191)

| [`Logger`](#logger) · `info` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="logger-info" href="#logger-info"><code>info()</code></a><br><code class="api-type">None</code><br><small>方法返回</small> | 记录一次事件。日志写入失败不会中断调用。 |
| <a class="api-member" id="logger-info-message" href="#logger-info-message"><code>message</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 已序列化的 JSON 事件，内容与 Observer.record 接收的元数据一致。 |

::: details 完整定义与源码注释

```python
class Logger(Protocol):
    """Accept a JSON event string. Do not put secrets in application-supplied IDs."""
    def info(self, message: str) -> None: ...
```

:::

<!-- /api -->

## 卷与文件

各卷的成员表已包含继承自 [Volume](#volume) 的方法。签名中的 `LIMIT` 来自 [best_sandbox.volumes](#volumes-limit)。

### Mount {#mount}

把 [Volume](../volumes/volume) 绑定到唯一的逻辑顶层路径。`target` 例如 `/input`，`source` 是宿主卷。`writable` 只说明卷具备某种修改能力，会话策略仍会进一步限制访问。`/workspace` 只能在 `spawn` 时指定。

<!-- api:Mount -->

类 · `from best_sandbox import Mount` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L311)

| [`Mount`](#mount) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="mount-target" href="#mount-target"><code>target</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 唯一的顶层绝对路径，例如 /input。目录名以小写字母开头，不能覆盖保留的系统目录。 |
| <a class="api-member" id="mount-source" href="#mount-source"><code>source</code></a><br><code class="api-type"><a href="#volume">Volume</a></code><br><small>只读 · 字段 · 必填</small> | 提供内容与操作能力的卷实例。复用同一个对象可能让多个会话看到同一批数据。 |
| <a class="api-member" id="mount-writable" href="#mount-writable"><code>writable</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 调用约定</small> | 当源卷至少开放一种修改操作时为真。仍需核对具体操作和路径权限。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class Mount:
    """Attach a volume at a single absolute top-level path. Bind the private workspace at spawn time."""
    target: str
    source: Volume

    @property
    def writable(self): ...
```

:::

<!-- /api -->

### Volume {#volume}

[自定义卷](../volumes/custom)实现相对路径的列举与字节读取。根目录用空字符串表示，子目录名称带尾斜线。默认元数据和范围读取会先读完整文件。写操作默认拒绝，开放写入时同时实现版本校验与对应的能力标记。

<!-- api:Volume -->

类 · `from best_sandbox import Volume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L76)

**方法索引**　[`listdir`](#volume-listdir) · [`read`](#volume-read) · [`stat`](#volume-stat) · [`read_range`](#volume-read-range) · [`commit`](#volume-commit) · [`unlink`](#volume-unlink) · [`rename`](#volume-rename) · [`mkdir`](#volume-mkdir) · [`rmdir`](#volume-rmdir)

| [`Volume`](#volume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-capabilities" href="#volume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`Volume`](#volume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-listdir" href="#volume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="volume-listdir-path" href="#volume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

| [`Volume`](#volume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-read" href="#volume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="volume-read-path" href="#volume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-read-max-bytes" href="#volume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `LIMIT`</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

| [`Volume`](#volume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-stat" href="#volume-stat"><code>stat()</code></a><br><code class="api-type"><a href="#filestat">FileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="volume-stat-path" href="#volume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`Volume`](#volume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-read-range" href="#volume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="volume-read-range-path" href="#volume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-read-range-offset" href="#volume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="volume-read-range-length" href="#volume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`Volume`](#volume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-commit" href="#volume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="volume-commit-path" href="#volume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-commit-content" href="#volume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="volume-commit-version" href="#volume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

| [`Volume`](#volume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-unlink" href="#volume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="volume-unlink-path" href="#volume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`Volume`](#volume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rename" href="#volume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="volume-rename-source" href="#volume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="volume-rename-target" href="#volume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

| [`Volume`](#volume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-mkdir" href="#volume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="volume-mkdir-path" href="#volume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`Volume`](#volume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rmdir" href="#volume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="volume-rmdir-path" href="#volume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

::: details 完整定义与源码注释

```python
class Volume(ABC):
    """Host-side file provider. Paths are relative, the root is empty and directory entries end in a slash."""
    capabilities = VolumeCapabilities()

    @abstractmethod
    async def listdir(self, path: str) -> list[str]: ...

    @abstractmethod
    async def read(self, path: str, *, max_bytes: int = LIMIT) -> bytes: ...

    async def stat(self, path: str) -> FileStat: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str:
        """Compare the supplied version before replacing data. A missing version requests creation only."""
        ...

    async def unlink(self, path: str): ...

    async def rename(self, source: str, target: str): ...

    async def mkdir(self, path: str): ...

    async def rmdir(self, path: str): ...
```

:::

<!-- /api -->

### VolumeCapabilities {#volumecapabilities}

声明卷允许的[八种操作](../volumes/capabilities)。默认只允许读和列目录。创建、覆盖、删除、改名及目录操作分别授权，允许覆盖已有文件不会自动允许创建。 `read_write()` 返回全部开放的能力对象，`read_only()` 返回只读对象。

<!-- api:VolumeCapabilities -->

类 · `from best_sandbox import VolumeCapabilities` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L36)

| [`VolumeCapabilities`](#volumecapabilities) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read" href="#volumecapabilities-read"><code>read</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `True`</small> | 读取已有文件的内容。默认开启。 |
| <a class="api-member" id="volumecapabilities-listdir" href="#volumecapabilities-listdir"><code>listdir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `True`</small> | 列举目录的直接子项。默认开启，关闭后也会影响同步快照的生成。 |
| <a class="api-member" id="volumecapabilities-write" href="#volumecapabilities-write"><code>write</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 覆盖已有文件，提交时需提供旧版本。默认关闭。 |
| <a class="api-member" id="volumecapabilities-create" href="#volumecapabilities-create"><code>create</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 新建文件。与覆盖已有文件的权限分开，默认关闭。 |
| <a class="api-member" id="volumecapabilities-delete" href="#volumecapabilities-delete"><code>delete</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 删除已有文件。移除目录需要单独的 rmdir 权限，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rename" href="#volumecapabilities-rename"><code>rename</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 在同一个卷内更改路径。不能跨挂载移动，默认关闭。 |
| <a class="api-member" id="volumecapabilities-mkdir" href="#volumecapabilities-mkdir"><code>mkdir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 在已有目录下创建子目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-rmdir" href="#volumecapabilities-rmdir"><code>rmdir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 移除空目录，默认关闭。 |
| <a class="api-member" id="volumecapabilities-writable" href="#volumecapabilities-writable"><code>writable</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 调用约定</small> | 六种修改权限中任意一种为真就返回真。不能据此推断某个具体操作已获准。 |

| [`VolumeCapabilities`](#volumecapabilities) · `read_write` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read-write" href="#volumecapabilities-read-write"><code>read_write()</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 生成八项操作全部开启的能力对象。 |

| [`VolumeCapabilities`](#volumecapabilities) · `read_only` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumecapabilities-read-only" href="#volumecapabilities-read-only"><code>read_only()</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 生成只允许读取与列目录的能力对象。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class VolumeCapabilities:
    """Operations the volume permits before session restrictions. The default permits only reading and listing."""
    read: bool = True
    listdir: bool = True
    write: bool = False
    create: bool = False
    delete: bool = False
    rename: bool = False
    mkdir: bool = False
    rmdir: bool = False

    @classmethod
    def read_write(cls): ...

    @classmethod
    def read_only(cls): ...

    @property
    def writable(self): ...
```

:::

<!-- /api -->

### FileStat {#filestat}

卷的元数据。目录标志区分目录和文件，`size` 以字节计，`version` 用于提交时检查内容是否已变化。未提供的值表示未知。

<!-- api:FileStat -->

类 · `from best_sandbox import FileStat` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L68)

| [`FileStat`](#filestat) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="filestat-is-dir" href="#filestat-is-dir"><code>is_dir</code></a><br><code class="api-type">bool</code><br><small>只读 · 字段 · 默认 `False`</small> | 目录标志。普通文件为假，TypeScript 可省略。 |
| <a class="api-member" id="filestat-size" href="#filestat-size"><code>size</code></a><br><code class="api-type">int &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 文件的字节数。未知时留空，0 表示空文件。 |
| <a class="api-member" id="filestat-version" href="#filestat-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 默认 `None`</small> | 当前内容版本。允许覆盖的文件需要稳定的非空版本，后续提交用它检测并发修改。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True)
class FileStat:
    """Optional byte size and version token used for range reads and conditional updates."""
    is_dir: bool = False
    size: int | None = None
    version: str | None = None
```

:::

<!-- /api -->

### MemoryVolume {#memoryvolume}

以相对路径到内容的映射初始化[内存卷](../volumes/memory)，文本按 UTF-8 编码。默认只读。复用同一可写对象会共享后续修改。需要任务隔离时为每个会话创建新卷。

<!-- api:MemoryVolume -->

类 · `from best_sandbox import MemoryVolume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L110)

**方法索引**　[`__init__`](#memoryvolume-init) · [`stat`](#memoryvolume-stat) · [`read_range`](#memoryvolume-read-range) · [`listdir`](#memoryvolume-listdir) · [`read`](#memoryvolume-read) · [`commit`](#memoryvolume-commit) · [`unlink`](#memoryvolume-unlink) · [`rename`](#memoryvolume-rename) · [`mkdir`](#memoryvolume-mkdir) · [`rmdir`](#memoryvolume-rmdir)

| [`MemoryVolume`](#memoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-capabilities" href="#memoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`MemoryVolume`](#memoryvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-init" href="#memoryvolume-init"><code>__init__()</code></a><br><code class="api-type"><a href="#memoryvolume">MemoryVolume</a></code><br><small>构造</small> | 建立内存文件树。释放最后一个引用后数据不会持久保存。 |
| <a class="api-member" id="memoryvolume-init-files" href="#memoryvolume-init-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, str &#124; bytes&#93; &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 卷内相对路径到文本或字节内容的映射。默认空，文本按 UTF-8 编码并自动建立父目录。 |
| <a class="api-member" id="memoryvolume-init-capabilities" href="#memoryvolume-init-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VolumeCapabilities()`</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`MemoryVolume`](#memoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-stat" href="#memoryvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="#filestat">FileStat</a></code><br><small>async · 方法返回 · 来自 [Volume](#volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="memoryvolume-stat-path" href="#memoryvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`MemoryVolume`](#memoryvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-read-range" href="#memoryvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](#volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="memoryvolume-read-range-path" href="#memoryvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-read-range-offset" href="#memoryvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="memoryvolume-read-range-length" href="#memoryvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`MemoryVolume`](#memoryvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-listdir" href="#memoryvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回 · 调用约定</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="memoryvolume-listdir-path" href="#memoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内目录，空字符串表示卷根目录。 |

| [`MemoryVolume`](#memoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-read" href="#memoryvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="memoryvolume-read-path" href="#memoryvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-read-max-bytes" href="#memoryvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `LIMIT` · 调用约定</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

| [`MemoryVolume`](#memoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-commit" href="#memoryvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="memoryvolume-commit-path" href="#memoryvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-commit-content" href="#memoryvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="memoryvolume-commit-version" href="#memoryvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

| [`MemoryVolume`](#memoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-unlink" href="#memoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="memoryvolume-unlink-path" href="#memoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`MemoryVolume`](#memoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rename" href="#memoryvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="memoryvolume-rename-source" href="#memoryvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="memoryvolume-rename-target" href="#memoryvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

| [`MemoryVolume`](#memoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-mkdir" href="#memoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="memoryvolume-mkdir-path" href="#memoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`MemoryVolume`](#memoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rmdir" href="#memoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="memoryvolume-rmdir-path" href="#memoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

::: details 完整定义与源码注释

```python
class MemoryVolume(Volume):
    """An in-memory file tree with content-based versions. Share an instance only within one trust domain."""
    def __init__(
        self,
        files: Mapping[str, str | bytes] | None = None,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ): ...

    async def listdir(self, path): ...

    async def read(self, path, *, max_bytes=LIMIT): ...

    async def commit(self, path, content, *, version): ...

    async def unlink(self, path): ...

    async def rename(self, source, target): ...

    async def mkdir(self, path): ...

    async def rmdir(self, path): ...
```

:::

<!-- /api -->

### DirectoryVolume {#directoryvolume}

把已存在的私有宿主目录映射成[目录卷](../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本通过同步视图访问，宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `from best_sandbox import DirectoryVolume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L184)

**方法索引**　[`__init__`](#directoryvolume-init) · [`stat`](#directoryvolume-stat) · [`read_range`](#directoryvolume-read-range) · [`listdir`](#directoryvolume-listdir) · [`read`](#directoryvolume-read) · [`commit`](#directoryvolume-commit) · [`unlink`](#directoryvolume-unlink) · [`mkdir`](#directoryvolume-mkdir) · [`rmdir`](#directoryvolume-rmdir) · [`rename`](#directoryvolume-rename)

| [`DirectoryVolume`](#directoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-root" href="#directoryvolume-root"><code>root</code></a><br><code class="api-type">Path</code><br><small>属性 · 调用约定</small> | 解析后的宿主根目录。调用方需保证执行期间该目录内的条目不会被外部进程替换。 |
| <a class="api-member" id="directoryvolume-capabilities" href="#directoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`DirectoryVolume`](#directoryvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-init" href="#directoryvolume-init"><code>__init__()</code></a><br><code class="api-type"><a href="#directoryvolume">DirectoryVolume</a></code><br><small>构造</small> | 将一个宿主目录映射成卷。默认只读。 |
| <a class="api-member" id="directoryvolume-init-root" href="#directoryvolume-init-root"><code>root</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。 |
| <a class="api-member" id="directoryvolume-init-capabilities" href="#directoryvolume-init-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VolumeCapabilities()`</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`DirectoryVolume`](#directoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-stat" href="#directoryvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="#filestat">FileStat</a></code><br><small>async · 方法返回 · 来自 [Volume](#volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="directoryvolume-stat-path" href="#directoryvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-read-range" href="#directoryvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](#volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="directoryvolume-read-range-path" href="#directoryvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-read-range-offset" href="#directoryvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="directoryvolume-read-range-length" href="#directoryvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`DirectoryVolume`](#directoryvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-listdir" href="#directoryvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回 · 调用约定</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="directoryvolume-listdir-path" href="#directoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内目录，空字符串表示卷根目录。 |

| [`DirectoryVolume`](#directoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-read" href="#directoryvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="directoryvolume-read-path" href="#directoryvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-read-max-bytes" href="#directoryvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `LIMIT` · 调用约定</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

| [`DirectoryVolume`](#directoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-commit" href="#directoryvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="directoryvolume-commit-path" href="#directoryvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-commit-content" href="#directoryvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="directoryvolume-commit-version" href="#directoryvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

| [`DirectoryVolume`](#directoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-unlink" href="#directoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="directoryvolume-unlink-path" href="#directoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-mkdir" href="#directoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="directoryvolume-mkdir-path" href="#directoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rmdir" href="#directoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="directoryvolume-rmdir-path" href="#directoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`DirectoryVolume`](#directoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rename" href="#directoryvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="directoryvolume-rename-source" href="#directoryvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="directoryvolume-rename-target" href="#directoryvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

::: details 完整定义与源码注释

```python
class DirectoryVolume(Volume):
    """Project a private host directory. Other processes must not replace its entries during execution."""
    def __init__(
        self,
        root: str | Path,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
    ): ...

    async def listdir(self, path): ...

    async def read(self, path, *, max_bytes=LIMIT): ...

    async def commit(self, path, content, *, version): ...

    async def unlink(self, path): ...

    async def mkdir(self, path): ...

    async def rmdir(self, path): ...

    async def rename(self, source, target): ...
```

:::

<!-- /api -->

### HttpVolume {#httpvolume}

将固定 URL 映射为[只读远程文件](../volumes/http)。列目录从映射读取，下载由宿主发起，拒绝自动跳转。请求头会应用到该卷的所有地址，请只配置受信来源。

<!-- api:HttpVolume -->

类 · `from best_sandbox import HttpVolume` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L276)

**方法索引**　[`__init__`](#httpvolume-init) · [`stat`](#httpvolume-stat) · [`read_range`](#httpvolume-read-range) · [`commit`](#httpvolume-commit) · [`unlink`](#httpvolume-unlink) · [`rename`](#httpvolume-rename) · [`mkdir`](#httpvolume-mkdir) · [`rmdir`](#httpvolume-rmdir) · [`listdir`](#httpvolume-listdir) · [`read`](#httpvolume-read)

| [`HttpVolume`](#httpvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-capabilities" href="#httpvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="#volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](#volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

| [`HttpVolume`](#httpvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-init" href="#httpvolume-init"><code>__init__()</code></a><br><code class="api-type"><a href="#httpvolume">HttpVolume</a></code><br><small>构造</small> | 建立只读 URL 映射。内置下载器不跟随重定向。 |
| <a class="api-member" id="httpvolume-init-files" href="#httpvolume-init-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>参数 · 必填</small> | 卷内文件名到受信 HTTP(S) URL 的固定映射。目录从文件名推导，读取时由宿主下载。 |
| <a class="api-member" id="httpvolume-init-headers" href="#httpvolume-init-headers"><code>headers</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主下载请求附带的头字段。只应发送给受信端点。 |

| [`HttpVolume`](#httpvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-stat" href="#httpvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="#filestat">FileStat</a></code><br><small>async · 方法返回 · 来自 [Volume](#volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="httpvolume-stat-path" href="#httpvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-read-range" href="#httpvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](#volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="httpvolume-read-range-path" href="#httpvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-read-range-offset" href="#httpvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="httpvolume-read-range-length" href="#httpvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

| [`HttpVolume`](#httpvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-commit" href="#httpvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](#volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="httpvolume-commit-path" href="#httpvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-commit-content" href="#httpvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="httpvolume-commit-version" href="#httpvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](#volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

| [`HttpVolume`](#httpvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-unlink" href="#httpvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](#volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="httpvolume-unlink-path" href="#httpvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rename" href="#httpvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](#volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="httpvolume-rename-source" href="#httpvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="httpvolume-rename-target" href="#httpvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

| [`HttpVolume`](#httpvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-mkdir" href="#httpvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](#volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="httpvolume-mkdir-path" href="#httpvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rmdir" href="#httpvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](#volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="httpvolume-rmdir-path" href="#httpvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](#volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

| [`HttpVolume`](#httpvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-listdir" href="#httpvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回 · 调用约定</small> | 返回直接子项名称。目录名以 / 结尾，子项名称不携带父目录路径。 |
| <a class="api-member" id="httpvolume-listdir-path" href="#httpvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内目录，空字符串表示卷根目录。 |

| [`HttpVolume`](#httpvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-read" href="#httpvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="httpvolume-read-path" href="#httpvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-read-max-bytes" href="#httpvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `LIMIT` · 调用约定</small> | 允许读取的最大字节数，默认 32 MiB。内容过大时读取失败，不返回截断数据。 |

::: details 完整定义与源码注释

```python
class HttpVolume(Volume):
    """Read explicitly mapped URLs on the host without following redirects. Only use trusted endpoints."""
    def __init__(
        self, files: Mapping[str, str], *, headers: Mapping[str, str] | None = None
    ): ...

    async def listdir(self, path): ...

    async def read(self, path, *, max_bytes=LIMIT): ...
```

:::

<!-- /api -->

### volumes.LIMIT {#volumes-limit}

32 MiB，即 33,554,432 字节。默认读取、上传和单卷同步快照使用这一上限。单次脚本的默认输出上限另为 1 MiB。

<!-- api:volumes.LIMIT -->

常量 · `from best_sandbox.volumes import LIMIT` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L18)

| [`volumes.LIMIT`](#volumes-limit) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumes-limit-value" href="#volumes-limit-value"><code>LIMIT</code></a><br><code class="api-type">int</code><br><small>常量 · 值 `32 * 1024 * 1024` · 调用约定</small> | 32 MiB（33,554,432 字节）。用于内置文件读取、上传和同步快照等容量检查。 |

::: details 完整定义与源码注释

```python
LIMIT = 32 * 1024 * 1024
```

:::

<!-- /api -->

### volumes.check {#volumes-check}

检查非空的相对 POSIX 路径。拒绝空路径段、`.`、`..`、反斜线和控制字符。合法时原样返回，失败抛出 `ValueError`。

<!-- api:volumes.check -->

函数 · `from best_sandbox.volumes import check` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L21)

| [`volumes.check`](#volumes-check) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumes-check-path" href="#volumes-check-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 要检查的相对 POSIX 路径。拒绝绝对路径、空路径段、点段、反斜线和控制字符。 |
| <a class="api-member" id="volumes-check-return" href="#volumes-check-return"><code>返回值</code></a><br><code class="api-type">str</code><br><small>返回</small> | 合法路径按原样返回。校验失败时抛出异常。 |

::: details 完整定义与源码注释

```python
def check(path: str) -> str: ...
```

:::

<!-- /api -->

### volumes.digest {#volumes-digest}

计算字节串的 SHA-256，返回 64 位小写十六进制字符串。内存卷用它标识内容版本。

<!-- api:volumes.digest -->

函数 · `from best_sandbox.volumes import digest` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L31)

| [`volumes.digest`](#volumes-digest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumes-digest-data" href="#volumes-digest-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 参与散列的原始字节。处理文本时先选择一致的字符编码。 |
| <a class="api-member" id="volumes-digest-return" href="#volumes-digest-return"><code>返回值</code></a><br><code class="api-type">str</code><br><small>返回</small> | SHA-256 小写十六进制摘要，共 64 个字符。相同内容得到相同版本。 |

::: details 完整定义与源码注释

```python
def digest(data: bytes) -> str: ...
```

:::

<!-- /api -->

## 执行后端

[选择后端](../backends)后，将实例传给 `Sandbox.create(backend=backend)`。macOS、Linux 和 Docker 共享的初始化与打开方法见 [_Local](#backends-local)。

### SandboxBackend {#sandboxbackend}

[执行后端](../backends)根据会话作用域打开句柄。`open` 返回可执行 `run` 与 `close` 的对象，后端本身的 `close` 释放空闲资源。命令回调、网络和卷模式必须与实际隔离能力一致。

<!-- api:SandboxBackend -->

类 · `from best_sandbox import SandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L82)

| [`SandboxBackend`](#sandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-name" href="#sandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'custom'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="sandboxbackend-volume-mode" href="#sandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="sandboxbackend-supports-network" href="#sandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="sandboxbackend-supports-commands" href="#sandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |

| [`SandboxBackend`](#sandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-open" href="#sandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="sandboxbackend-open-scope" href="#sandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

| [`SandboxBackend`](#sandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-close" href="#sandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

::: details 完整定义与源码注释

```python
class SandboxBackend:
    """Open a session-scoped execution handle and release any retained resources on close."""
    name = 'custom'
    volume_mode = 'sync'
    supports_network = False
    supports_commands = True

    async def open(self, scope): ...

    async def close(self): ...
```

:::

<!-- /api -->

### local_backend {#local-backend}

按当前平台返回 macOS、Linux 或 Docker 后端。关键字参数透传给选中的构造器，Windows 需要提供 `image`。不支持的平台抛出 `RuntimeError`。

<!-- api:local_backend -->

函数 · `from best_sandbox import local_backend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L179)

| [`local_backend`](#local-backend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-backend-kwargs" href="#local-backend-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">str</code><br><small>透传 · 调用约定</small> | 转交给当前平台的构造器。macOS 和 Linux 可传 volume_mode、python，Windows 需提供 image，可传 python。 |
| <a class="api-member" id="local-backend-return" href="#local-backend-return"><code>返回值</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a></code><br><small>返回 · 调用约定</small> | 按当前平台选择 macOS、Linux 或 Windows 上的 Docker 后端。未支持的平台会报错。 |

::: details 完整定义与源码注释

```python
def local_backend(**kwargs):
    """Select the platform backend. Windows requires a preloaded container image."""
    ...
```

:::

<!-- /api -->

### MacOSSandboxBackend {#macossandboxbackend}

使用 [macOS Seatbelt](../backend/macos)，默认 `sync`。切换 `fuse` 后实时服务卷只支持读取。构造和打开方法继承自本地后端基类。

<!-- api:MacOSSandboxBackend -->

类 · `from best_sandbox import MacOSSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L151)

| [`MacOSSandboxBackend`](#macossandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-supports-network" href="#macossandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="macossandboxbackend-supports-commands" href="#macossandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="macossandboxbackend-volume-mode" href="#macossandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="macossandboxbackend-python" href="#macossandboxbackend-python"><code>python</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="macossandboxbackend-name" href="#macossandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'macos'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

| [`MacOSSandboxBackend`](#macossandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-init" href="#macossandboxbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#macossandboxbackend">MacOSSandboxBackend</a></code><br><small>构造 · 来自 [backends._Local](#backends-local)</small> | 使用 macOS 的本地隔离环境。 |
| <a class="api-member" id="macossandboxbackend-init-volume-mode" href="#macossandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'` · 调用约定 · 来自 [backends._Local](#backends-local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="macossandboxbackend-init-python" href="#macossandboxbackend-init-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `sys.executable` · 调用约定 · 来自 [backends._Local](#backends-local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

| [`MacOSSandboxBackend`](#macossandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-close" href="#macossandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

| [`MacOSSandboxBackend`](#macossandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-open" href="#macossandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="macossandboxbackend-open-scope" href="#macossandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```python
class MacOSSandboxBackend(_Local):
    """Use the macOS Seatbelt profile with staged files or read-only FUSE service volumes."""
    name = 'macos'
```

:::

<!-- /api -->

### LinuxSandboxBackend {#linuxsandboxbackend}

使用 [Bubblewrap](../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。工作区和物理目录始终同步。

<!-- api:LinuxSandboxBackend -->

类 · `from best_sandbox import LinuxSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L157)

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-supports-network" href="#linuxsandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="linuxsandboxbackend-supports-commands" href="#linuxsandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="linuxsandboxbackend-volume-mode" href="#linuxsandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="linuxsandboxbackend-python" href="#linuxsandboxbackend-python"><code>python</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="linuxsandboxbackend-name" href="#linuxsandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'linux'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-init" href="#linuxsandboxbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#linuxsandboxbackend">LinuxSandboxBackend</a></code><br><small>构造</small> | 用 Bubblewrap 建立本地 Linux 隔离环境。 |
| <a class="api-member" id="linuxsandboxbackend-init-volume-mode" href="#linuxsandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'fuse'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="linuxsandboxbackend-init-kwargs" href="#linuxsandboxbackend-init-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">str</code><br><small>透传 · 调用约定</small> | 转发基类的 python 参数。Linux 沙箱执行时由隔离环境解析 python3。 |
| <a class="api-member" id="linuxsandboxbackend-init-python" href="#linuxsandboxbackend-init-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 可选 · 默认 `sys.executable` · 调用约定 · 转交 [`__init__`](#backends-local-init)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-close" href="#linuxsandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-open" href="#linuxsandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="linuxsandboxbackend-open-scope" href="#linuxsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```python
class LinuxSandboxBackend(_Local):
    """Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged."""
    name = 'linux'

    def __init__(self, *, volume_mode="fuse", **kwargs): ...
```

:::

<!-- /api -->

### DockerSandboxBackend {#dockersandboxbackend}

使用已预拉取的[本地镜像](../backend/docker)。每次执行创建临时容器，只支持同步卷。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `from best_sandbox import DockerSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L166)

| [`DockerSandboxBackend`](#dockersandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-supports-network" href="#dockersandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="dockersandboxbackend-volume-mode" href="#dockersandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="dockersandboxbackend-python" href="#dockersandboxbackend-python"><code>python</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="dockersandboxbackend-name" href="#dockersandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'docker'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="dockersandboxbackend-supports-commands" href="#dockersandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="dockersandboxbackend-image" href="#dockersandboxbackend-image"><code>image</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |

| [`DockerSandboxBackend`](#dockersandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-init" href="#dockersandboxbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#dockersandboxbackend">DockerSandboxBackend</a></code><br><small>构造</small> | 用本机已有镜像离线运行。 |
| <a class="api-member" id="dockersandboxbackend-init-image" href="#dockersandboxbackend-init-image"><code>image</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-init-python" href="#dockersandboxbackend-init-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `sys.executable` · 调用约定</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

| [`DockerSandboxBackend`](#dockersandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-close" href="#dockersandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

| [`DockerSandboxBackend`](#dockersandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-open" href="#dockersandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="dockersandboxbackend-open-scope" href="#dockersandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定 · 来自 [backends._Local](#backends-local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```python
class DockerSandboxBackend(_Local):
    """Use a preloaded local container image with no network or host command callbacks."""
    name = 'docker'
    supports_commands = False

    def __init__(self, image, *, python=sys.executable): ...
```

:::

<!-- /api -->

### MicroVMBackend {#microvmbackend}

通过 [OpenSSH](../backend/microvm) 连接已配置的 Linux 来宾机。默认同步，支持选择密钥文件、端口和 SSH 可执行文件。实例本身的创建与销毁归基础设施管理。

<!-- api:MicroVMBackend -->

类 · `from best_sandbox import MicroVMBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L190)

| [`MicroVMBackend`](#microvmbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-supports-network" href="#microvmbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="microvmbackend-supports-commands" href="#microvmbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="microvmbackend-name" href="#microvmbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'microvm'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="microvmbackend-host" href="#microvmbackend-host"><code>host</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 预先配置的 SSH 目标，例如 user@host。应用负责虚拟机的创建与回收。 |
| <a class="api-member" id="microvmbackend-volume-mode" href="#microvmbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

| [`MicroVMBackend`](#microvmbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-init" href="#microvmbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#microvmbackend">MicroVMBackend</a></code><br><small>构造</small> | 通过 SSH 连接已经运行的 Linux 虚拟机。 |
| <a class="api-member" id="microvmbackend-init-host" href="#microvmbackend-init-host"><code>host</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 预先配置的 SSH 目标，例如 user@host。应用负责虚拟机的创建与回收。 |
| <a class="api-member" id="microvmbackend-init-identity-file" href="#microvmbackend-init-identity-file"><code>identity_file</code></a><br><code class="api-type">str &#124; Path &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | SSH 私钥文件路径。省略时使用客户端默认的身份配置。 |
| <a class="api-member" id="microvmbackend-init-port" href="#microvmbackend-init-port"><code>port</code></a><br><code class="api-type">int &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | SSH 端口，1 到 65535 之间的整数。省略时由 SSH 客户端决定。 |
| <a class="api-member" id="microvmbackend-init-ssh" href="#microvmbackend-init-ssh"><code>ssh</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'ssh'` · 调用约定</small> | SSH 客户端可执行文件名或路径，默认 ssh。 |
| <a class="api-member" id="microvmbackend-init-volume-mode" href="#microvmbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

| [`MicroVMBackend`](#microvmbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-close" href="#microvmbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

| [`MicroVMBackend`](#microvmbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="microvmbackend-open" href="#microvmbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="microvmbackend-open-scope" href="#microvmbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```python
class MicroVMBackend(SandboxBackend):
    """Connect to an already provisioned Linux guest over SSH. The caller owns the VM lifecycle."""
    name = 'microvm'

    def __init__(
        self, host, *, identity_file=None, port=None, ssh="ssh", volume_mode="sync"
    ): ...

    async def open(self, scope): ...
```

:::

<!-- /api -->

### AgentEnvBackend {#agentenvbackend}

通过 [AgentENV CLI](../backend/agentenv) 按模板创建临时环境。宿主需先完成认证，只支持同步卷，不提供脚本命令回调。

<!-- api:AgentEnvBackend -->

类 · `from best_sandbox import AgentEnvBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L232)

| [`AgentEnvBackend`](#agentenvbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-volume-mode" href="#agentenvbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="agentenvbackend-supports-network" href="#agentenvbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="agentenvbackend-name" href="#agentenvbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'agentenv'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="agentenvbackend-supports-commands" href="#agentenvbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="agentenvbackend-cli" href="#agentenvbackend-cli"><code>cli</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | AgentENV 可执行文件名或路径。默认从 PATH 查找 aenv。 |
| <a class="api-member" id="agentenvbackend-template" href="#agentenvbackend-template"><code>template</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |

| [`AgentEnvBackend`](#agentenvbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-init" href="#agentenvbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#agentenvbackend">AgentEnvBackend</a></code><br><small>构造</small> | 通过 CLI 创建临时环境，使用同步卷传输，会话释放时删除环境。 |
| <a class="api-member" id="agentenvbackend-init-template" href="#agentenvbackend-init-template"><code>template</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="agentenvbackend-init-cli" href="#agentenvbackend-init-cli"><code>cli</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'aenv'` · 调用约定</small> | AgentENV 可执行文件名或路径。默认从 PATH 查找 aenv。 |

| [`AgentEnvBackend`](#agentenvbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-close" href="#agentenvbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

| [`AgentEnvBackend`](#agentenvbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="agentenvbackend-open" href="#agentenvbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="agentenvbackend-open-scope" href="#agentenvbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```python
class AgentEnvBackend(SandboxBackend):
    """Provision a temporary environment with the AgentENV CLI. Only staged volumes are supported."""
    name = 'agentenv'
    supports_commands = False

    def __init__(self, template, *, cli="aenv"): ...

    async def open(self, scope): ...
```

:::

<!-- /api -->

### E2BSandboxBackend {#e2bsandboxbackend}

通过 [E2B](../backend/e2b) 申请受限实例。服务卷默认同步。默认容量为 4，空闲保留为 0 秒。打开[实例复用](../backend/pool)前请核对身份边界与资源费用。

<!-- api:E2BSandboxBackend -->

类 · `from best_sandbox import E2BSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L310)

| [`E2BSandboxBackend`](#e2bsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-supports-network" href="#e2bsandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="e2bsandboxbackend-supports-commands" href="#e2bsandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="e2bsandboxbackend-name" href="#e2bsandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'e2b'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="e2bsandboxbackend-volume-mode" href="#e2bsandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-init" href="#e2bsandboxbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#e2bsandboxbackend">E2BSandboxBackend</a></code><br><small>构造</small> | 为每个活动会话独占租用一台云实例。 |
| <a class="api-member" id="e2bsandboxbackend-init-template" href="#e2bsandboxbackend-init-template"><code>template</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="e2bsandboxbackend-init-api-key" href="#e2bsandboxbackend-init-api-key"><code>api_key</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="e2bsandboxbackend-init-volume-mode" href="#e2bsandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="e2bsandboxbackend-init-max-instances" href="#e2bsandboxbackend-init-max-instances"><code>max_instances</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `4` · 调用约定</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="e2bsandboxbackend-init-idle-seconds" href="#e2bsandboxbackend-init-idle-seconds"><code>idle_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `0` · 调用约定</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="e2bsandboxbackend-init-provider" href="#e2bsandboxbackend-init-provider"><code>provider</code></a><br><code class="api-type">Callable&#91;..., Awaitable&#91;CloudVM&#93;&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-open" href="#e2bsandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="e2bsandboxbackend-open-scope" href="#e2bsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-close" href="#e2bsandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

::: details 完整定义与源码注释

```python
class E2BSandboxBackend(SandboxBackend):
    """Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace."""
    name = 'e2b'

    def __init__(
        self,
        template,
        *,
        api_key,
        volume_mode="sync",
        max_instances=4,
        idle_seconds=0,
        provider=None,
    ): ...

    async def open(self, scope): ...

    async def close(self): ...
```

:::

<!-- /api -->

### CubeSandboxBackend {#cubesandboxbackend}

使用 [Cube](../backend/cube) 的控制面和私有来宾入口。`api_key`、`max_instances` 和 `idle_seconds` 等参数通过 `**kwargs` 传给 [E2BSandboxBackend](#e2bsandboxbackend)。服务卷默认 `fuse`。虽然 `sandbox_url` 的默认值写作 `None`，构造时会同时校验两个地址，因此必须显式提供有效的 `endpoint` 和 `sandbox_url`。

<!-- api:CubeSandboxBackend -->

类 · `from best_sandbox import CubeSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L487)

| [`CubeSandboxBackend`](#cubesandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-supports-network" href="#cubesandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="cubesandboxbackend-supports-commands" href="#cubesandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="cubesandboxbackend-volume-mode" href="#cubesandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="cubesandboxbackend-name" href="#cubesandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'cube'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

| [`CubeSandboxBackend`](#cubesandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-init" href="#cubesandboxbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#cubesandboxbackend">CubeSandboxBackend</a></code><br><small>构造</small> | 通过兼容 E2B 的控制面申请实例。 |
| <a class="api-member" id="cubesandboxbackend-init-template" href="#cubesandboxbackend-init-template"><code>template</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="cubesandboxbackend-init-endpoint" href="#cubesandboxbackend-init-endpoint"><code>endpoint</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 必填的控制面 HTTP(S) 地址，用于申请和管理实例。不能包含用户名、密码、查询串或片段。 |
| <a class="api-member" id="cubesandboxbackend-init-sandbox-url" href="#cubesandboxbackend-init-sandbox-url"><code>sandbox_url</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 必填的来宾服务地址，必须通过地址校验。Python 签名允许传 None，但初始化时会拒绝缺失值。 |
| <a class="api-member" id="cubesandboxbackend-init-volume-mode" href="#cubesandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'fuse'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="cubesandboxbackend-init-kwargs" href="#cubesandboxbackend-init-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">Any</code><br><small>透传 · 调用约定</small> | 转交给 E2BSandboxBackend。必须提供 api_key，实例上限、空闲复用和工厂沿用父类设置。 |
| <a class="api-member" id="cubesandboxbackend-init-api-key" href="#cubesandboxbackend-init-api-key"><code>api_key</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 必填 · 调用约定 · 转交 [`__init__`](#e2bsandboxbackend-init)</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="cubesandboxbackend-init-max-instances" href="#cubesandboxbackend-init-max-instances"><code>max_instances</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `4` · 调用约定 · 转交 [`__init__`](#e2bsandboxbackend-init)</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="cubesandboxbackend-init-idle-seconds" href="#cubesandboxbackend-init-idle-seconds"><code>idle_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `0` · 调用约定 · 转交 [`__init__`](#e2bsandboxbackend-init)</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="cubesandboxbackend-init-provider" href="#cubesandboxbackend-init-provider"><code>provider</code></a><br><code class="api-type">Callable&#91;..., Awaitable&#91;CloudVM&#93;&#93; &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](#e2bsandboxbackend-init)</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |

| [`CubeSandboxBackend`](#cubesandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-open" href="#cubesandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="cubesandboxbackend-open-scope" href="#cubesandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

| [`CubeSandboxBackend`](#cubesandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-close" href="#cubesandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [E2BSandboxBackend](#e2bsandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

::: details 完整定义与源码注释

```python
class CubeSandboxBackend(E2BSandboxBackend):
    """Use an E2B-compatible control plane and a separately authenticated guest endpoint."""
    name = 'cube'

    def __init__(
        self, template, *, endpoint, sandbox_url=None, volume_mode="fuse", **kwargs
    ): ...
```

:::

<!-- /api -->

### CustomBackend {#custombackend}

将受信任的异步工厂包装为[自定义后端](../backend/custom)。工厂负责分配资源，句柄负责执行、取消和释放。默认允许命令回调并拒绝脚本联网。

<!-- api:CustomBackend -->

类 · `from best_sandbox import CustomBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L97)

| [`CustomBackend`](#custombackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-volume-mode" href="#custombackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="custombackend-name" href="#custombackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="custombackend-supports-network" href="#custombackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="custombackend-supports-commands" href="#custombackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |

| [`CustomBackend`](#custombackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-init" href="#custombackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="#custombackend">CustomBackend</a></code><br><small>构造</small> | 将已有执行工厂适配成后端。默认允许命令回调并拒绝联网。 |
| <a class="api-member" id="custombackend-init-opener" href="#custombackend-init-opener"><code>opener</code></a><br><code class="api-type">Callable&#91;&#91;<a href="#sessionscope">SessionScope</a>&#93;, Awaitable&#91;执行句柄&#93;&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 异步接收作用域，返回带 instance_id、run 和 close 的会话句柄。 |
| <a class="api-member" id="custombackend-init-name" href="#custombackend-init-name"><code>name</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'custom'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="custombackend-init-supports-commands" href="#custombackend-init-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="custombackend-init-supports-network" href="#custombackend-init-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |

| [`CustomBackend`](#custombackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-close" href="#custombackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

| [`CustomBackend`](#custombackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-open" href="#custombackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="custombackend-open-scope" href="#custombackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```python
class CustomBackend(SandboxBackend):
    """Wrap a trusted execution factory. The provider must enforce the capabilities it advertises."""
    def __init__(
        self, opener, *, name="custom", supports_commands=True, supports_network=False
    ): ...

    async def open(self, scope): ...
```

:::

<!-- /api -->

### backends.backend_from_config {#backends-backend-from-config}

按 `cfg["type"]` 选择并返回后端，缺省为 `local`。读取云端凭据时要求 `api_key_file` 为绝对路径。通常通过 [SandboxConfig](#sandboxconfig) 调用。

<!-- api:backends.backend_from_config -->

函数 · `from best_sandbox.backends import backend_from_config` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L516)

| [`backends.backend_from_config`](#backends-backend-from-config) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-backend-from-config-cfg" href="#backends-backend-from-config-cfg"><code>cfg</code></a><br><code class="api-type">dict</code><br><small>参数 · 必填 · 调用约定</small> | 包含后端类型和该类型允许的构造参数的配置表。传入前应完成配置合并。 |
| <a class="api-member" id="backends-backend-from-config-return" href="#backends-backend-from-config-return"><code>返回值</code></a><br><code class="api-type"><a href="#sandboxbackend">SandboxBackend</a></code><br><small>返回 · 调用约定</small> | 校验后创建对应后端。未知类型和不匹配的参数会报错。 |

::: details 完整定义与源码注释

```python
def backend_from_config(cfg): ...
```

:::

<!-- /api -->

## 受信代码工作区

这两个入口用于宿主上的普通文件操作，不提供脚本进程隔离。运行模型生成的代码请使用 [SandboxSession](#sandboxsession)。

### Workspace {#workspace}

相对于 `root` 读写 UTF-8 文本。拒绝绝对路径和解析后离开根目录的路径。写入时补建父目录，并返回目标 `Path`。

<!-- api:Workspace -->

类 · `from best_sandbox import Workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py#L13)

| [`Workspace`](#workspace) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspace-root" href="#workspace-root"><code>root</code></a><br><code class="api-type">Path</code><br><small>只读 · 字段 · 必填</small> | 受信宿主的工作目录。调用读写方法时会将相对路径解析到该目录内。 |

| [`Workspace`](#workspace) · `read_text` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspace-read-text" href="#workspace-read-text"><code>read_text()</code></a><br><code class="api-type">str</code><br><small>方法返回</small> | 同步读取 UTF-8 文件并返回文本。 |
| <a class="api-member" id="workspace-read-text-relative-path" href="#workspace-read-text-relative-path"><code>relative_path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 工作目录下的相对路径。拒绝绝对路径和解析后越过工作目录的路径。 |

| [`Workspace`](#workspace) · `write_text` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspace-write-text" href="#workspace-write-text"><code>write_text()</code></a><br><code class="api-type">Path</code><br><small>方法返回</small> | 自动创建缺失的父目录，按 UTF-8 写入文本，返回解析后的文件路径。 |
| <a class="api-member" id="workspace-write-text-relative-path" href="#workspace-write-text-relative-path"><code>relative_path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 工作目录下的相对路径。拒绝绝对路径和解析后越过工作目录的路径。 |
| <a class="api-member" id="workspace-write-text-text" href="#workspace-write-text-text"><code>text</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 写入文件的完整文本。已有文件内容会被替换。 |

::: details 完整定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class Workspace:
    """Read and write UTF-8 text relative to a workspace directory."""
    root: Path

    def read_text(self, relative_path: str | Path) -> str:
        """Read a UTF-8 text file in the workspace."""
        ...

    def write_text(self, relative_path: str | Path, text: str) -> Path:
        """Write a UTF-8 text file, creating its parent directories."""
        ...
```

:::

<!-- /api -->

### temporary_workspace {#temporary-workspace}

在 `with temporary_workspace() as workspace:` 中使用。上下文退出后自动删除整个目录，需保留的文件请提前复制出去。

<!-- api:temporary_workspace -->

函数 · `from best_sandbox import temporary_workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py#L39)

| [`temporary_workspace`](#temporary-workspace) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="temporary-workspace-return" href="#temporary-workspace-return"><code>返回值</code></a><br><code class="api-type">Iterator&#91;<a href="#workspace">Workspace</a>&#93;</code><br><small>返回</small> | 使用 with 获取临时工作区。退出上下文时连同其中的文件一起清理。 |

::: details 完整定义与源码注释

```python
@contextmanager
def temporary_workspace() -> Iterator[Workspace]:
    """Yield a workspace whose directory is removed when the context exits."""
    ...
```

:::

<!-- /api -->

## LangChain

### langchain {#module-langchain}

提供会话绑定的 LangChain 工具与中间件，用已有会话设置代码执行能力。

<!-- api:langchain -->

模块 · `from best_sandbox import langchain` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py)

> LangChain tools scoped to one caller-owned session.

<!-- /api -->

安装 `uv add 'best-sandbox[langchain]'`。参见[中间件与工具示例](../agents/langchain)。

### langchain.SandboxMiddleware {#langchain-sandboxmiddleware}

把已打开的会话传给中间件，再加入 `create_agent` 的 `middleware`。用 `ainvoke` 运行。中间件为当前请求补充工作区说明，调用者负责关闭会话。

<!-- api:langchain.SandboxMiddleware -->

类 · `from best_sandbox.langchain import SandboxMiddleware` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py#L59)

| [`langchain.SandboxMiddleware`](#langchain-sandboxmiddleware) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-tools" href="#langchain-sandboxmiddleware-tools"><code>tools</code></a><br><code class="api-type">list&#91;BaseTool&#93;</code><br><small>属性 · 调用约定</small> | 暴露给 Agent 的工具实例，顺序和名称取决于会话启用的语言。 |

| [`langchain.SandboxMiddleware`](#langchain-sandboxmiddleware) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-init" href="#langchain-sandboxmiddleware-init"><code>__init__()</code></a><br><code class="api-type">SandboxMiddleware</code><br><small>构造</small> | 为当前会话创建一组工具，并在模型请求期间按需补充工作区指引。 |
| <a class="api-member" id="langchain-sandboxmiddleware-init-session" href="#langchain-sandboxmiddleware-init-session"><code>session</code></a><br><code class="api-type"><a href="#sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandboxmiddleware-init-timeout" href="#langchain-sandboxmiddleware-init-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="langchain-sandboxmiddleware-init-max-output-bytes" href="#langchain-sandboxmiddleware-init-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |

| [`langchain.SandboxMiddleware`](#langchain-sandboxmiddleware) · `awrap_model_call` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-awrap-model-call" href="#langchain-sandboxmiddleware-awrap-model-call"><code>awrap_model_call()</code></a><br><code class="api-type">ModelResponse</code><br><small>async · 方法返回 · 调用约定</small> | 本轮包含沙盒工具时保留原系统消息并追加工作区说明，返回下游模型调用结果。 |
| <a class="api-member" id="langchain-sandboxmiddleware-awrap-model-call-request" href="#langchain-sandboxmiddleware-awrap-model-call-request"><code>request</code></a><br><code class="api-type">ModelRequest</code><br><small>参数 · 必填</small> | 本次模型请求，包含实际开放的工具及可选系统消息。 |
| <a class="api-member" id="langchain-sandboxmiddleware-awrap-model-call-handler" href="#langchain-sandboxmiddleware-awrap-model-call-handler"><code>handler</code></a><br><code class="api-type">Callable&#91;&#91;ModelRequest&#93;, Awaitable&#91;ModelResponse&#93;&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 接收处理后的请求并异步调用后续中间件或模型。 |

::: details 完整定义与源码注释

```python
class SandboxMiddleware(AgentMiddleware):
    """Provide session-bound tools and workspace guidance to a LangChain agent.

    Create one middleware per agent session. The caller owns session lifetime,
    including cleanup when graph execution is interrupted or raises.
    """
    def __init__(
        self,
        session: SandboxSession,
        *,
        timeout: float = 30,
        max_output_bytes: int = 65536,
    ): ...

    async def awrap_model_call(self, request: ModelRequest, handler):
        """Keep existing instructions and append guidance only for this model request."""
        ...
```

:::

<!-- /api -->

### langchain.sandbox_tools {#langchain-sandbox-tools}

按会话启用的运行时返回异步工具，启用 TypeScript 或 JavaScript 时分别包含 `sandbox_ts` 或 `sandbox_js`。按 `{"code": "..."}` 传参，返回包含 `exit_code` 的 JSON 字符串。内部的工具函数由工厂返回，不能从模块直接导入。

<!-- api:langchain.sandbox_tools -->

函数 · `from best_sandbox.langchain import sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/langchain.py#L13)

**方法索引**　[`sandbox_bash`](#langchain-sandbox-tools-sandbox-bash) · [`sandbox_python`](#langchain-sandbox-tools-sandbox-python) · [`sandbox_js`](#langchain-sandbox-tools-sandbox-js) · [`sandbox_ts`](#langchain-sandbox-tools-sandbox-ts)

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-session" href="#langchain-sandbox-tools-session"><code>session</code></a><br><code class="api-type"><a href="#sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandbox-tools-timeout" href="#langchain-sandbox-tools-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="langchain-sandbox-tools-max-output-bytes" href="#langchain-sandbox-tools-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="langchain-sandbox-tools-return" href="#langchain-sandbox-tools-return"><code>返回值</code></a><br><code class="api-type">list&#91;BaseTool&#93;</code><br><small>返回</small> | 按语言返回绑定到会话的 LangChain 工具。模型提交 code，调用结果为含执行状态的 JSON 文本。 |

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-bash" href="#langchain-sandbox-tools-sandbox-bash"><code>sandbox_bash()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Bash 脚本，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-bash-code" href="#langchain-sandbox-tools-sandbox-bash-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-python" href="#langchain-sandbox-tools-sandbox-python"><code>sandbox_python()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Python 脚本，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-python-code" href="#langchain-sandbox-tools-sandbox-python-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-js" href="#langchain-sandbox-tools-sandbox-js"><code>sandbox_js()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Node.js ES 模块，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-js-code" href="#langchain-sandbox-tools-sandbox-js-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

| [`langchain.sandbox_tools`](#langchain-sandbox-tools) · `sandbox_ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-ts" href="#langchain-sandbox-tools-sandbox-ts"><code>sandbox_ts()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 TypeScript 模块，返回 SandboxResult 的 JSON 文本。 |
| <a class="api-member" id="langchain-sandbox-tools-sandbox-ts-code" href="#langchain-sandbox-tools-sandbox-ts-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

::: details 完整定义与源码注释

```python
def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[BaseTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""

    @tool
    async def sandbox_bash(code: str) -> str:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        ...

    @tool
    async def sandbox_python(code: str) -> str:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        ...

    @tool
    async def sandbox_js(code: str) -> str:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        ...

    @tool
    async def sandbox_ts(code: str) -> str:
        """Run TypeScript with erasable types on Node.js in the sandbox. Use workspace/ for files and check exit_code."""
        ...
    ...
```

:::

<!-- /api -->

## DeepSeek Harness

### dsh {#module-dsh}

提供 DeepSeek Harness 的 MCP 服务工厂和插件配置。每个 stdio 服务进程管理一个私有会话。

<!-- api:dsh -->

模块 · `from best_sandbox import dsh` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py)

> One DeepSeek Harness MCP stdio process owns one private session.

<!-- /api -->

安装 `uv add 'best-sandbox[dsh]'`。执行 `uv run python -m best_sandbox.dsh` 启动 stdio 服务。参见 [DSH 接入](../agents/dsh)。

### dsh.create_server {#dsh-create-server}

创建 FastMCP 对象。调用 `.run(transport="stdio")` 开始服务。`factory` 在创建服务器时构造 Sandbox 并确定工具列表，服务启动后再打开会话，一次服务进程中的工具共享一个会话。工具的 `ctx` 由 MCP 注入。

<!-- api:dsh.create_server -->

函数 · `from best_sandbox.dsh import create_server` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py#L14)

**方法索引**　[`sandbox_bash`](#dsh-create-server-sandbox-bash) · [`sandbox_python`](#dsh-create-server-sandbox-python) · [`sandbox_js`](#dsh-create-server-sandbox-js) · [`sandbox_ts`](#dsh-create-server-sandbox-ts)

| [`dsh.create_server`](#dsh-create-server) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-factory" href="#dsh-create-server-factory"><code>factory</code></a><br><code class="api-type">Callable&#91;&#91;&#93;, <a href="#sandbox">Sandbox</a>&#93;</code><br><small>参数 · 可选 · 默认 `Sandbox.create`</small> | 无参同步工厂。创建服务时调用一次以确定工具列表，进入 stdio 生命周期时才打开会话。 |
| <a class="api-member" id="dsh-create-server-timeout" href="#dsh-create-server-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="dsh-create-server-max-output-bytes" href="#dsh-create-server-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="dsh-create-server-return" href="#dsh-create-server-return"><code>返回值</code></a><br><code class="api-type">FastMCP</code><br><small>返回</small> | 带已注册工具的 FastMCP 服务。进程退出时关闭私有会话和对应的 Sandbox。 |

| [`dsh.create_server`](#dsh-create-server) · `sandbox_bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-bash" href="#dsh-create-server-sandbox-bash"><code>sandbox_bash()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Bash 脚本，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-bash-code" href="#dsh-create-server-sandbox-bash-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-bash-ctx" href="#dsh-create-server-sandbox-bash-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

| [`dsh.create_server`](#dsh-create-server) · `sandbox_python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-python" href="#dsh-create-server-sandbox-python"><code>sandbox_python()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Python 脚本，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-python-code" href="#dsh-create-server-sandbox-python-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-python-ctx" href="#dsh-create-server-sandbox-python-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

| [`dsh.create_server`](#dsh-create-server) · `sandbox_js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-js" href="#dsh-create-server-sandbox-js"><code>sandbox_js()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 Node.js ES 模块，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-js-code" href="#dsh-create-server-sandbox-js-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-js-ctx" href="#dsh-create-server-sandbox-js-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

| [`dsh.create_server`](#dsh-create-server) · `sandbox_ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-create-server-sandbox-ts" href="#dsh-create-server-sandbox-ts"><code>sandbox_ts()</code></a><br><code class="api-type">dict&#91;str, str &#124; int &#124; bool&#93;</code><br><small>async · 方法返回</small> | 仅启用对应语言时注册。执行 TypeScript 模块，返回 SandboxResult 的字段字典。 |
| <a class="api-member" id="dsh-create-server-sandbox-ts-code" href="#dsh-create-server-sandbox-ts-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |
| <a class="api-member" id="dsh-create-server-sandbox-ts-ctx" href="#dsh-create-server-sandbox-ts-ctx"><code>ctx</code></a><br><code class="api-type">Context</code><br><small>参数 · 必填</small> | FastMCP 注入的请求上下文，用它取得该进程的私有会话。 |

::: details 完整定义与源码注释

```python
def create_server(
    factory: Callable[[], Sandbox] = Sandbox.create,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
) -> FastMCP:
    """Build the sandbox once to register enabled tools. Open its session during the stdio lifespan."""

    async def sandbox_bash(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Bash in the sandbox. Write files under workspace/ and check exit_code."""
        ...

    async def sandbox_python(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run Python in the sandbox. Use relative paths under workspace/ and check exit_code."""
        ...

    async def sandbox_js(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run a Node.js ES module in the sandbox. Use workspace/ for files and check exit_code."""
        ...

    async def sandbox_ts(code: str, ctx: Context) -> dict[str, str | int | bool]:
        """Run TypeScript with erasable types on Node.js in the sandbox. Use workspace/ for files and check exit_code."""
        ...
    ...
```

:::

<!-- /api -->

### dsh.plugin_config {#dsh-plugin-config}

生成 DSH 插件配置字典。默认使用当前 Python 解释器，服务名限 1 至 32 个 ASCII 字母、数字、下划线或短横线。命令行可使用 `--plugin-config` 输出相同配置。

<!-- api:dsh.plugin_config -->

函数 · `from best_sandbox.dsh import plugin_config` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/dsh.py#L76)

| [`dsh.plugin_config`](#dsh-plugin-config) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-plugin-config-server-name" href="#dsh-plugin-config-server-name"><code>server_name</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'best'`</small> | 服务标识，限 1 到 32 个 ASCII 字母、数字、连字符或下划线。 |
| <a class="api-member" id="dsh-plugin-config-python" href="#dsh-plugin-config-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `sys.executable`</small> | 启动 stdio 子进程的 Python 可执行路径。解释器环境需已安装 DSH 适配所需依赖。 |
| <a class="api-member" id="dsh-plugin-config-return" href="#dsh-plugin-config-return"><code>返回值</code></a><br><code class="api-type">dict</code><br><small>返回</small> | 可写入 DSH 插件列表的一条配置，返回时尚未启动进程。 |
| <a class="api-member" id="dsh-plugin-config-return-id" href="#dsh-plugin-config-return-id"><code>返回值.<wbr>id</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 插件实例 ID，由 mcp- 加服务标识组成。 |
| <a class="api-member" id="dsh-plugin-config-return-name" href="#dsh-plugin-config-return-name"><code>返回值.<wbr>name</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 固定为 @deepseek-ai/dsh-mcp-client，指定 MCP 客户端插件。 |
| <a class="api-member" id="dsh-plugin-config-return-config" href="#dsh-plugin-config-return-config"><code>返回值.<wbr>config</code></a><br><code class="api-type">dict</code><br><small>字段 · 必填 · 调用约定</small> | 交给插件的服务启动配置。 |
| <a class="api-member" id="dsh-plugin-config-return-config-servername" href="#dsh-plugin-config-return-config-servername"><code>返回值.<wbr>config.<wbr>serverName</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | MCP 服务标识，取自 server_name。 |
| <a class="api-member" id="dsh-plugin-config-return-config-transport" href="#dsh-plugin-config-return-config-transport"><code>返回值.<wbr>config.<wbr>transport</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 固定使用 stdio，独立进程通过标准输入输出通信。 |
| <a class="api-member" id="dsh-plugin-config-return-config-command" href="#dsh-plugin-config-return-config-command"><code>返回值.<wbr>config.<wbr>command</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 启动服务的 Python 解释器路径。 |
| <a class="api-member" id="dsh-plugin-config-return-config-args" href="#dsh-plugin-config-return-config-args"><code>返回值.<wbr>config.<wbr>args</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 固定为 -m 和 best_sandbox.dsh 两个参数。 |
| <a class="api-member" id="dsh-plugin-config-return-config-failonstartuperror" href="#dsh-plugin-config-return-config-failonstartuperror"><code>返回值.<wbr>config.<wbr>failOnStartupError</code></a><br><code class="api-type">bool</code><br><small>字段 · 必填 · 调用约定</small> | 固定为 True，服务启动失败时报告插件初始化失败。 |

::: details 完整定义与源码注释

```python
def plugin_config(*, server_name: str = "best", python: str = sys.executable) -> dict:
    """Return a DSH plugin entry for an isolated Python stdio server."""
    ...
```

:::

<!-- /api -->

## Pi Agent

### piagent {#module-piagent}

为 Pi Agent 生成工具列表，或在上下文内暂时挂载到现有 Agent。调用方管理会话生命周期。

<!-- api:piagent -->

模块 · `from best_sandbox import piagent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py)

> Pi Agent Core tools scoped to one caller-owned session.

<!-- /api -->

安装 `uv add 'best-sandbox[piagent]'`。参见 [Pi 工具注册](../agents/piagent)。

### piagent.sandbox_tools {#piagent-sandbox-tools}

为每个启用的运行时返回一个 `AgentTool` 对象，传入 Pi 的调用 ID，支持取消事件。成功时从 `details` 读取结果，非零退出抛出包含执行结果的异常。

<!-- api:piagent.sandbox_tools -->

函数 · `from best_sandbox.piagent import sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py#L20)

| [`piagent.sandbox_tools`](#piagent-sandbox-tools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-sandbox-tools-session" href="#piagent-sandbox-tools-session"><code>session</code></a><br><code class="api-type"><a href="#sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-sandbox-tools-timeout" href="#piagent-sandbox-tools-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="piagent-sandbox-tools-max-output-bytes" href="#piagent-sandbox-tools-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="piagent-sandbox-tools-return" href="#piagent-sandbox-tools-return"><code>返回值</code></a><br><code class="api-type">list&#91;AgentTool&#93;</code><br><small>返回</small> | 按语言返回 Pi 工具。输入只有 code，成功时 content 包含 JSON 文本，details 保存结构化执行结果。 |

::: details 完整定义与源码注释

```python
def sandbox_tools(
    session: SandboxSession, *, timeout: float = 30, max_output_bytes: int = 65536
) -> list[AgentTool]:
    """Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run."""
    ...
```

:::

<!-- /api -->

### piagent.attach_sandbox_tools {#piagent-attach-sandbox-tools}

使用 `with` 临时把会话工具挂到已有 Agent，进入时检查重名，退出时只移除本次新增的对象。会话生命周期由宿主管理。

<!-- api:piagent.attach_sandbox_tools -->

函数 · `from best_sandbox.piagent import attach_sandbox_tools` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/piagent.py#L78)

| [`piagent.attach_sandbox_tools`](#piagent-attach-sandbox-tools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-attach-sandbox-tools-agent" href="#piagent-attach-sandbox-tools-agent"><code>agent</code></a><br><code class="api-type">Agent</code><br><small>参数 · 必填</small> | 要扩展的 Pi Agent。保留已有工具，注册前会检查同名冲突。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-session" href="#piagent-attach-sandbox-tools-session"><code>session</code></a><br><code class="api-type"><a href="#sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-timeout" href="#piagent-attach-sandbox-tools-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 单次工具调用的执行预算，默认 30 秒。由宿主设置，模型不能修改。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-max-output-bytes" href="#piagent-attach-sandbox-tools-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次工具调用的合计输出上限，默认 65,536 字节。这个默认值比直接调用会话方法小。 |
| <a class="api-member" id="piagent-attach-sandbox-tools-return" href="#piagent-attach-sandbox-tools-return"><code>返回值</code></a><br><code class="api-type">ContextManager&#91;list&#91;AgentTool&#93;&#93;</code><br><small>返回 · 调用约定</small> | 用 with 取得本次注册的工具。退出时仅移除这批工具，保留其他注册。 |

::: details 完整定义与源码注释

```python
@contextmanager
def attach_sandbox_tools(
    agent: Agent,
    session: SandboxSession,
    *,
    timeout: float = 30,
    max_output_bytes: int = 65536,
):
    """Temporarily extend a Pi agent, preserving unrelated tools on entry and exit."""
    ...
```

:::

<!-- /api -->

## 根包模块

以下六个模块对象也在 `best_sandbox.__all__` 中。模块内重复引用的对象在上方只列一次。

### runtimes {#module-runtimes}

定义 `BashRuntime`、`PythonRuntime` 和 `NodeRuntime` 三种内置入口。

<!-- api:runtimes -->

模块 · `from best_sandbox import runtimes` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py)

> Built-in execution entry points selected by the host, in tool registration order.

<!-- /api -->

### core {#core}

定义会话、身份、存储、命令、执行结果和观测接口。

<!-- api:core -->

模块 · `from best_sandbox import core` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py)

> Public lifecycle, policy enforcement and versioned volume transactions.

<!-- /api -->

### config {#config}

定义配置加载与权限策略。

<!-- api:config -->

模块 · `from best_sandbox import config` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py)

<!-- /api -->

### volumes {#volumes}

定义卷、挂载、容量常量及路径和摘要函数。

<!-- api:volumes -->

模块 · `from best_sandbox import volumes` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py)

> Only the trusted host receives these callbacks. All paths are relative.

<!-- /api -->

### backends {#backends}

定义后端、平台选择及配置工厂。

<!-- api:backends -->

模块 · `from best_sandbox import backends` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py)

> Native host transports. Guest programs receive no host credentials.

<!-- /api -->

### workspace {#module-workspace}

提供受信宿主的临时目录工具。

<!-- api:workspace -->

模块 · `from best_sandbox import workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py)

> Create auto-cleaned workspaces for trusted local Python code.

<!-- /api -->

## 签名依赖

### backends._Local {#backends-local}

仅为解释本地后端继承关系展示。使用公开的 [local_backend](#local-backend) 或具体后端类。`python` 默认为当前解释器。

<!-- api:backends._Local -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L122)

| [`backends._Local`](#backends-local) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-name" href="#backends-local-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'custom'` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="backends-local-supports-network" href="#backends-local-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="backends-local-supports-commands" href="#backends-local-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="backends-local-volume-mode" href="#backends-local-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="backends-local-python" href="#backends-local-python"><code>python</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

| [`backends._Local`](#backends-local) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-init" href="#backends-local-init"><code>__init__()</code></a><br><code class="api-type">_Local</code><br><small>构造</small> | 初始化平台后端共用的解释器和卷模式。 |
| <a class="api-member" id="backends-local-init-volume-mode" href="#backends-local-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="backends-local-init-python" href="#backends-local-init-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `sys.executable` · 调用约定</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

| [`backends._Local`](#backends-local) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-close" href="#backends-local-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [SandboxBackend](#sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

| [`backends._Local`](#backends-local) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-open" href="#backends-local-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="backends-local-open-scope" href="#backends-local-open-scope"><code>scope</code></a><br><code class="api-type"><a href="#sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

::: details 完整定义与源码注释

```python
class _Local(SandboxBackend):
    def __init__(self, *, volume_mode="sync", python=sys.executable): ...

    async def open(self, scope): ...
```

:::

<!-- /api -->
