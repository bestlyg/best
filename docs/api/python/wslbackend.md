---
title: WSLBackend · Python API
pageClass: api-reference api-detail
---

# WSLBackend {#wslbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `WSLBackend`](../typescript/wslbackend)

在 Windows 宿主上通过 [WSL2](../../backend/wsl) 执行脚本。执行模块随宿主 SDK 提供。发行版需要能读取宿主安装目录，并提供 Bash、Bubblewrap、Python 3.11+。支持宿主命令。默认使用 FUSE，发行版内需要 `/dev/fuse`、libfuse 2 或 libfuse 3 和卸载工具。选择 `sync` 可跳过这些挂载依赖。

<!-- api:WSLBackend -->

类 · `from best_sandbox import WSLBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L133)

## 成员与类型

| [`WSLBackend`](#wslbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-supports-network" data-path="supports_network" href="#wslbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="wslbackend-shared-sync-input" data-path="shared_sync_input" href="#wslbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="wslbackend-read-only-fuse" data-path="read_only_fuse" href="#wslbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="wslbackend-name" data-path="name" href="#wslbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'wsl'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="wslbackend-supports-process" data-path="supports_process" href="#wslbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="wslbackend-supports-commands" data-path="supports_commands" href="#wslbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="wslbackend-supports-incremental" data-path="supports_incremental" href="#wslbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="wslbackend-distribution" data-path="distribution" href="#wslbackend-distribution"><code>distribution</code></a><br><code class="api-type">str &#124; None</code><br><small>属性 · 调用约定</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |
| <a class="api-member" id="wslbackend-volume-mode" data-path="volume_mode" href="#wslbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `__init__`

| [`WSLBackend`](#wslbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-init" data-path="__init__" href="#wslbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./wslbackend">WSLBackend</a></code><br><small>构造</small> | 通过 wsl.exe 在 WSL2 内启动 Linux 执行模块，支持宿主命令和实时卷。 |
| <a class="api-member" id="wslbackend-init-distribution" data-path="__init__.distribution" href="#wslbackend-init-distribution"><code>distribution</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | WSL2 发行版的注册名，省略时使用系统默认发行版。名称作为单独的参数传给 wsl.exe。 |
| <a class="api-member" id="wslbackend-init-volume-mode" data-path="__init__.volume_mode" href="#wslbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'fuse'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `close`

| [`WSLBackend`](#wslbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-close" data-path="close" href="#wslbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`WSLBackend`](#wslbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="wslbackend-open" data-path="open" href="#wslbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="wslbackend-open-scope" data-path="open.scope" href="#wslbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class WSLBackend(SandboxBackend):
    """Run the SDK execution module inside WSL2 via wsl.exe and wslpath."""
    name = 'wsl'
    supports_process = True
    supports_commands = True
    supports_incremental = True

    def __init__(self, *, distribution: str | None = None, volume_mode="fuse"): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
