---
title: ProjFSBackend · Python API
pageClass: api-reference api-detail
---

# ProjFSBackend {#projfsbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `ProjFSBackend`](../typescript/projfsbackend)

在 [Windows AppContainer](../../backend/projfs) 内运行原生解释器。默认用系统 ProjFS 按需读取只读服务卷。可写卷和工作区使用同步视图。选择 `sync` 可在未启用 ProjFS 时运行。宿主命令不可用。

<!-- api:ProjFSBackend -->

类 · `from best_sandbox import ProjFSBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L204)

## 成员与类型

| [`ProjFSBackend`](#projfsbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="projfsbackend-supports-network" data-path="supports_network" href="#projfsbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="projfsbackend-supports-process" data-path="supports_process" href="#projfsbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="projfsbackend-supports-commands" data-path="supports_commands" href="#projfsbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="projfsbackend-shared-sync-input" data-path="shared_sync_input" href="#projfsbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="projfsbackend-read-only-fuse" data-path="read_only_fuse" href="#projfsbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="projfsbackend-name" data-path="name" href="#projfsbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'projfs'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="projfsbackend-supports-incremental" data-path="supports_incremental" href="#projfsbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="projfsbackend-volume-mode" data-path="volume_mode" href="#projfsbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"projfs", "sync"&#93;</code><br><small>属性 · 调用约定</small> | 默认通过 Windows ProjFS 按需读取只读服务卷。可写卷与目录卷使用 sync。显式选择 sync 可跳过系统组件。 |
| <a class="api-member" id="projfsbackend-python" data-path="python" href="#projfsbackend-python"><code>python</code></a><br><code class="api-type">str &#124; None</code><br><small>属性 · 调用约定</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `__init__`

| [`ProjFSBackend`](#projfsbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="projfsbackend-init" data-path="__init__" href="#projfsbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./projfsbackend">ProjFSBackend</a></code><br><small>构造</small> | 在 Windows AppContainer 中启动进程，由系统 ProjFS 按需读取只读服务卷。拒绝注册宿主命令。 |
| <a class="api-member" id="projfsbackend-init-volume-mode" data-path="__init__.volume_mode" href="#projfsbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"projfs", "sync"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'projfs'` · 调用约定</small> | 默认通过 Windows ProjFS 按需读取只读服务卷。可写卷与目录卷使用 sync。显式选择 sync 可跳过系统组件。 |
| <a class="api-member" id="projfsbackend-init-python" data-path="__init__.python" href="#projfsbackend-init-python"><code>python</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `close`

| [`ProjFSBackend`](#projfsbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="projfsbackend-close" data-path="close" href="#projfsbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`ProjFSBackend`](#projfsbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="projfsbackend-open" data-path="open" href="#projfsbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="projfsbackend-open-scope" data-path="open.scope" href="#projfsbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class ProjFSBackend(SandboxBackend):
    """Run in Windows AppContainer with read-only ProjFS service volumes and staged writes."""
    name = 'projfs'
    supports_incremental = True

    def __init__(self, *, volume_mode="projfs", python: str | None = None): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
