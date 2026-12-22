---
title: WinFspBackend · Python API
pageClass: api-reference api-detail
---

# WinFspBackend {#winfspbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `WinFspBackend`](../typescript/winfspbackend)

通过 [Windows AppContainer](../../backend/winfsp) 隔离原生程序。实时挂载需要 WinFsp 2.x、本地 NTFS、目录符号链接权限和每卷一个空闲盘符。`sync` 无需驱动。宿主命令不可用。

<!-- api:WinFspBackend -->

类 · `from best_sandbox import WinFspBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L219)

## 成员与类型

| [`WinFspBackend`](#winfspbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-supports-network" data-path="supports_network" href="#winfspbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="winfspbackend-supports-process" data-path="supports_process" href="#winfspbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="winfspbackend-supports-commands" data-path="supports_commands" href="#winfspbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="winfspbackend-shared-sync-input" data-path="shared_sync_input" href="#winfspbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="winfspbackend-read-only-fuse" data-path="read_only_fuse" href="#winfspbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="winfspbackend-name" data-path="name" href="#winfspbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'winfsp'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="winfspbackend-supports-incremental" data-path="supports_incremental" href="#winfspbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="winfspbackend-volume-mode" data-path="volume_mode" href="#winfspbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="winfspbackend-python" data-path="python" href="#winfspbackend-python"><code>python</code></a><br><code class="api-type">str &#124; None</code><br><small>属性 · 调用约定</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `__init__`

| [`WinFspBackend`](#winfspbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-init" data-path="__init__" href="#winfspbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./winfspbackend">WinFspBackend</a></code><br><small>构造</small> | 使用 AppContainer 和 Job Object 启动 Windows 进程。默认使用 WinFsp 2.x，每个实时卷需要一个空闲盘符和目录符号链接权限。sync 不加载驱动。两种模式均不支持宿主命令。 |
| <a class="api-member" id="winfspbackend-init-volume-mode" data-path="__init__.volume_mode" href="#winfspbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'fuse'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="winfspbackend-init-python" data-path="__init__.python" href="#winfspbackend-init-python"><code>python</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 系统级 Python 可执行文件路径。省略时在宿主 PATH 上查找 python.exe，AppContainer 必须能读取该安装目录。 |

## `close`

| [`WinFspBackend`](#winfspbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-close" data-path="close" href="#winfspbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`WinFspBackend`](#winfspbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="winfspbackend-open" data-path="open" href="#winfspbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="winfspbackend-open-scope" data-path="open.scope" href="#winfspbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class WinFspBackend(SandboxBackend):
    """Run native Windows programs in AppContainer with WinFsp service mounts."""
    name = 'winfsp'
    supports_incremental = True

    def __init__(self, *, volume_mode="fuse", python: str | None = None): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
