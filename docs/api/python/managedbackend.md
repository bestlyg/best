---
title: ManagedBackend · Python API
pageClass: api-reference api-detail
---

# ManagedBackend {#managedbackend}

[Python API](../python)

通过受信 Unix 套接字连接实例管理器。

<!-- api:ManagedBackend -->

类 · `from best_sandbox import ManagedBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/manager.py#L54)

**方法索引**　[`__init__`](#managedbackend-init) · [`close`](#managedbackend-close) · [`status`](#managedbackend-status) · [`open`](#managedbackend-open)

## 成员与类型

| [`ManagedBackend`](#managedbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-supports-network" data-path="supports_network" href="#managedbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="managedbackend-supports-process" data-path="supports_process" href="#managedbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="managedbackend-shared-sync-input" data-path="shared_sync_input" href="#managedbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="managedbackend-read-only-fuse" data-path="read_only_fuse" href="#managedbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="managedbackend-name" data-path="name" href="#managedbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'managed'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="managedbackend-supports-commands" data-path="supports_commands" href="#managedbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="managedbackend-supports-incremental" data-path="supports_incremental" href="#managedbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="managedbackend-volume-mode" data-path="volume_mode" href="#managedbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse", "webdav"&#93;</code><br><small>属性 · 调用约定</small> | 与管理器一致的服务卷模式。默认 sync，按需选择 fuse 或 webdav。 |

## `__init__`

| [`ManagedBackend`](#managedbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-init" data-path="__init__" href="#managedbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./managedbackend">ManagedBackend</a></code><br><small>构造</small> | 创建管理器客户端，首次申请计算实例时建立连接。 |
| <a class="api-member" id="managedbackend-init-socket-path" data-path="__init__.socket_path" href="#managedbackend-init-socket-path"><code>socket_path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 管理器的私有 Unix 套接字路径。 |
| <a class="api-member" id="managedbackend-init-volume-mode" data-path="__init__.volume_mode" href="#managedbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'`</small> | 与管理器执行端一致的服务卷模式，默认 sync。 |

## `close`

| [`ManagedBackend`](#managedbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-close" data-path="close" href="#managedbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `status`

| [`ManagedBackend`](#managedbackend) · `status` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-status" data-path="status" href="#managedbackend-status"><code>status()</code></a><br><code class="api-type">list&#91;dict&#93;</code><br><small>async · 方法返回</small> | 查询实例编号、租用数量与退役状态，查询本身不申请实例。 |

## `open`

| [`ManagedBackend`](#managedbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="managedbackend-open" data-path="open" href="#managedbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为会话申请租约。收到中断后，该句柄不能再次提交脚本。 |
| <a class="api-member" id="managedbackend-open-scope" data-path="open.scope" href="#managedbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class ManagedBackend(SandboxBackend):
    """Use the trusted manager over a private Unix socket. Each session has one non-replayable lease."""
    name = 'managed'
    supports_commands = True
    supports_incremental = True

    def __init__(self, socket_path: str | Path, *, volume_mode: str = "sync"): ...

    async def status(self) -> list[dict]:
        """Read provider IDs, active lease counts and retirement state without opening a lease."""
        ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
