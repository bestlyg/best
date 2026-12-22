---
title: SandboxBackend · Python API
pageClass: api-reference api-detail
---

# SandboxBackend {#sandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `SandboxBackend`](../typescript/sandboxbackend)

[后端抽象类](../../backend/custom)。调用 `SandboxBackend.create` 时，在无状态的 `run` 和管理会话的 `open` 之间二选一。也可以继承基类，声明 `name`，实现 `run` 或覆盖 `open`。命令回调、增量工作区和网络策略均需显式开启。会话先关闭 [BackendExecution](./backendexecution)，最后由后端的 `close` 释放共享资源。

<!-- api:SandboxBackend -->

类 · `from best_sandbox import SandboxBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/_transport.py#L83)

**方法索引**　[`run`](#sandboxbackend-run) · [`open`](#sandboxbackend-open) · [`close`](#sandboxbackend-close) · [`create`](#sandboxbackend-create)

## 成员与类型

| [`SandboxBackend`](#sandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-name" data-path="name" href="#sandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="sandboxbackend-volume-mode" data-path="volume_mode" href="#sandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse", "webdav", "projfs"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定</small> | 卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。 |
| <a class="api-member" id="sandboxbackend-platform" data-path="platform" href="#sandboxbackend-platform"><code>platform</code></a><br><code class="api-type">str &#124; None</code><br><small>属性 · 默认 `None`</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |
| <a class="api-member" id="sandboxbackend-supports-network" data-path="supports_network" href="#sandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="sandboxbackend-supports-process" data-path="supports_process" href="#sandboxbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="sandboxbackend-supports-commands" data-path="supports_commands" href="#sandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="sandboxbackend-shared-sync-input" data-path="shared_sync_input" href="#sandboxbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="sandboxbackend-supports-incremental" data-path="supports_incremental" href="#sandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="sandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#sandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |

## `run`

| [`SandboxBackend`](#sandboxbackend) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-run" data-path="run" href="#sandboxbackend-run"><code>run()</code></a><br><code class="api-type">dict</code><br><small>async · 方法返回</small> | 无状态后端的单次执行入口，默认 open 将会话作用域传入。覆盖 open 的后端通过返回的句柄执行。 |
| <a class="api-member" id="sandboxbackend-run-scope" data-path="run.scope" href="#sandboxbackend-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="sandboxbackend-run-frame" data-path="run.frame" href="#sandboxbackend-run-frame"><code>frame</code></a><br><code class="api-type">dict&#91;str, Any&#93;</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="sandboxbackend-run-dispatch" data-path="run.dispatch" href="#sandboxbackend-run-dispatch"><code>dispatch</code></a><br><code class="api-type">Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;</code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |

## `open`

| [`SandboxBackend`](#sandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-open" data-path="open" href="#sandboxbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="sandboxbackend-open-scope" data-path="open.scope" href="#sandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `close`

| [`SandboxBackend`](#sandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-close" data-path="close" href="#sandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `create`

| [`SandboxBackend`](#sandboxbackend) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-create" data-path="create" href="#sandboxbackend-create"><code>create()</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>类方法 · 方法返回</small> | 创建后端。每次独立完成任务时传 run，按会话分配资源时传 open，二者只能选择一个。 |
| <a class="api-member" id="sandboxbackend-create-name" data-path="create.name" href="#sandboxbackend-create-name"><code>name</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 必填</small> | 事件中的后端名称。必须是非空字符串，不用于选择驱动。 |
| <a class="api-member" id="sandboxbackend-create-run" data-path="create.run" href="#sandboxbackend-create-run"><code>run</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessionscope">SessionScope</a>, dict&#91;str, Any&#93;, Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;&#93;, Awaitable&#91;dict&#93;&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 二选一 · 默认 `None`</small> | 按调用接收作用域、协议帧和回调。默认 open 将作用域绑定到本次会话。 |
| <a class="api-member" id="sandboxbackend-create-open" data-path="create.open" href="#sandboxbackend-create-open"><code>open</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessionscope">SessionScope</a>&#93;, Awaitable&#91;<a href="./backendexecution">BackendExecution</a>&#93;&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 二选一 · 默认 `None`</small> | 按会话返回独立的 BackendExecution 句柄。与 run 互斥。 |
| <a class="api-member" id="sandboxbackend-create-close" data-path="create.close" href="#sandboxbackend-create-close"><code>close</code></a><br><code class="api-type">Callable&#91;&#91;&#93;, Awaitable&#91;None&#93;&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 所有会话结束后释放共享资源。省略时无需额外清理。 |
| <a class="api-member" id="sandboxbackend-create-supports-commands" data-path="create.supports_commands" href="#sandboxbackend-create-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 是否处理命令回调。默认关闭。 |
| <a class="api-member" id="sandboxbackend-create-shared-sync-input" data-path="create.shared_sync_input" href="#sandboxbackend-create-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 将工作区的文件数量和字节限制应用到所有同步输入的合计。默认关闭。 |
| <a class="api-member" id="sandboxbackend-create-supports-incremental" data-path="create.supports_incremental" href="#sandboxbackend-create-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 是否处理增量工作区的分块与清理。默认关闭。 |
| <a class="api-member" id="sandboxbackend-create-supports-network" data-path="create.supports_network" href="#sandboxbackend-create-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 是否能实施网络策略。默认关闭。 |

## 定义与源码注释

```python
class SandboxBackend(ABC):
    """Implement run for independent calls, or open for a session-owned execution."""
    volume_mode = 'sync'
    platform: str | None = None
    supports_network = False
    supports_process = False
    supports_commands = False
    shared_sync_input = False
    supports_incremental = False
    read_only_fuse = False

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable event label, independent of the execution driver."""
        ...

    async def run(
        self,
        scope: SessionScope,
        frame: dict[str, Any],
        dispatch: Callable[[dict], Awaitable[Any]],
    ) -> dict:
        """Stateless entry point. Backends overriding open use their own handle instead."""
        ...

    async def open(self, scope: SessionScope) -> BackendExecution:
        """Bind run to this scope. Override to acquire a session-specific resource."""
        ...

    async def close(self) -> None:
        """Release shared resources once the sandbox has closed all sessions."""
        ...

    @staticmethod
    def create(
        *,
        name: str,
        run: Callable[
            [SessionScope, dict[str, Any], Callable[[dict], Awaitable[Any]]],
            Awaitable[dict],
        ]
        | None = None,
        open: Callable[[SessionScope], Awaitable[BackendExecution]] | None = None,
        close: Callable[[], Awaitable[None]] | None = None,
        supports_commands: bool = False,
        shared_sync_input: bool = False,
        supports_incremental: bool = False,
        supports_network: bool = False,
    ) -> SandboxBackend:
        """Build a backend with exactly one run or open callback and an optional shared cleanup."""
        ...
```

<!-- /api -->
