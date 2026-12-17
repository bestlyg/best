---
title: SandboxBackend · Python API
pageClass: api-reference api-detail
---

# SandboxBackend {#sandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `SandboxBackend`](../typescript/sandboxbackend)

[后端抽象类](../../backend/custom)。子类声明 `name` 和能力，按会话实现 `open`。返回的 [BackendExecution](./backendexecution) 由会话关闭，后端的 `close` 在所有会话结束后释放共享资源。

<!-- api:SandboxBackend -->

类 · `from best_sandbox import SandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L90)

## 成员与类型

| [`SandboxBackend`](#sandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-name" data-path="name" href="#sandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="sandboxbackend-volume-mode" data-path="volume_mode" href="#sandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse", "webdav", "projfs"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定</small> | 卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。 |
| <a class="api-member" id="sandboxbackend-supports-network" data-path="supports_network" href="#sandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="sandboxbackend-supports-commands" data-path="supports_commands" href="#sandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="sandboxbackend-supports-incremental" data-path="supports_incremental" href="#sandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="sandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#sandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |

## `open`

| [`SandboxBackend`](#sandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-open" data-path="open" href="#sandboxbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="sandboxbackend-open-scope" data-path="open.scope" href="#sandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `close`

| [`SandboxBackend`](#sandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-close" data-path="close" href="#sandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```python
class SandboxBackend(ABC):
    """Own backend-wide resources and open one execution handle per session."""
    volume_mode = 'sync'
    supports_network = False
    supports_commands = True
    supports_incremental = True
    read_only_fuse = False

    @property
    @abstractmethod
    def name(self) -> str:
        """Stable backend name used by lifecycle events. A class attribute is sufficient."""
        ...

    @abstractmethod
    async def open(self, scope: SessionScope) -> BackendExecution:
        """Acquire the session handle. Release partial allocations on failure."""
        ...

    async def close(self) -> None:
        """Release shared resources once the sandbox has closed all sessions."""
        ...
```

<!-- /api -->
