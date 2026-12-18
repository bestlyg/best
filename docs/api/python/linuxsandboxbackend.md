---
title: LinuxSandboxBackend · Python API
pageClass: api-reference api-detail
---

# LinuxSandboxBackend {#linuxsandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `LinuxSandboxBackend`](../typescript/linuxsandboxbackend)

使用 [Bubblewrap](../../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。工作区可选[增量传输](../../concepts/workspace#传输与提交)，本地目录默认同步，也可显式选择 [bind](../../volumes/bind)。

<!-- api:LinuxSandboxBackend -->

类 · `from best_sandbox import LinuxSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L110)

**方法索引**　[`__init__`](#linuxsandboxbackend-init) · [`open`](#linuxsandboxbackend-open) · [`close`](#linuxsandboxbackend-close) · [`run`](#linuxsandboxbackend-run)

## 成员与类型

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-supports-network" data-path="supports_network" href="#linuxsandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="linuxsandboxbackend-shared-sync-input" data-path="shared_sync_input" href="#linuxsandboxbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="linuxsandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#linuxsandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="linuxsandboxbackend-name" data-path="name" href="#linuxsandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'linux'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="linuxsandboxbackend-supports-process" data-path="supports_process" href="#linuxsandboxbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="linuxsandboxbackend-supports-commands" data-path="supports_commands" href="#linuxsandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="linuxsandboxbackend-supports-incremental" data-path="supports_incremental" href="#linuxsandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="linuxsandboxbackend-platform" data-path="platform" href="#linuxsandboxbackend-platform"><code>platform</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'linux'`</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |
| <a class="api-member" id="linuxsandboxbackend-volume-mode" data-path="volume_mode" href="#linuxsandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

## `__init__`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-init" data-path="__init__" href="#linuxsandboxbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./linuxsandboxbackend">LinuxSandboxBackend</a></code><br><small>构造</small> | 用 Bubblewrap 建立本地 Linux 隔离环境。 |
| <a class="api-member" id="linuxsandboxbackend-init-volume-mode" data-path="__init__.volume_mode" href="#linuxsandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'fuse'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |

## `open`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-open" data-path="open" href="#linuxsandboxbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="linuxsandboxbackend-open-scope" data-path="open.scope" href="#linuxsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [SandboxBackend](./sandboxbackend)</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `close`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-close" data-path="close" href="#linuxsandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `run`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-run" data-path="run" href="#linuxsandboxbackend-run"><code>run()</code></a><br><code class="api-type">dict</code><br><small>async · 方法返回</small> | 无状态后端的单次执行入口，默认 open 将会话作用域传入。覆盖 open 的后端通过返回的句柄执行。 |
| <a class="api-member" id="linuxsandboxbackend-run-scope" data-path="run.scope" href="#linuxsandboxbackend-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="linuxsandboxbackend-run-frame" data-path="run.frame" href="#linuxsandboxbackend-run-frame"><code>frame</code></a><br><code class="api-type">dict&#91;str, Any&#93;</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="linuxsandboxbackend-run-dispatch" data-path="run.dispatch" href="#linuxsandboxbackend-run-dispatch"><code>dispatch</code></a><br><code class="api-type">Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;</code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |

## 定义与源码注释

```python
class LinuxSandboxBackend(SandboxBackend):
    """Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged."""
    name = 'linux'
    supports_process = True
    supports_commands = True
    supports_incremental = True
    platform: str = 'linux'

    def __init__(self, *, volume_mode="fuse"): ...

    async def run(
        self,
        scope: SessionScope,
        frame: dict[str, Any],
        dispatch: Callable[[dict], Awaitable[Any]],
    ) -> dict: ...
```

<!-- /api -->
