---
title: MacOSSandboxBackend · Python API
pageClass: api-reference api-detail
---

# MacOSSandboxBackend {#macossandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `MacOSSandboxBackend`](../typescript/macossandboxbackend)

使用 [macOS Seatbelt](../../backend/macos)，默认通过 [WebDAV](../../volumes/webdav) 按需读取只读服务卷。默认模式下，可写服务卷同步回写。显式选择 `fuse` 需要 macFUSE 5，遇到可写服务卷会拒绝执行。选择 `sync` 可跳过挂载。

<!-- api:MacOSSandboxBackend -->

类 · `from best_sandbox import MacOSSandboxBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L65)

**方法索引**　[`__init__`](#macossandboxbackend-init) · [`open`](#macossandboxbackend-open) · [`close`](#macossandboxbackend-close) · [`run`](#macossandboxbackend-run)

## 成员与类型

| [`MacOSSandboxBackend`](#macossandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-supports-network" data-path="supports_network" href="#macossandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="macossandboxbackend-shared-sync-input" data-path="shared_sync_input" href="#macossandboxbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="macossandboxbackend-name" data-path="name" href="#macossandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'macos'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="macossandboxbackend-supports-process" data-path="supports_process" href="#macossandboxbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="macossandboxbackend-supports-commands" data-path="supports_commands" href="#macossandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="macossandboxbackend-supports-incremental" data-path="supports_incremental" href="#macossandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="macossandboxbackend-platform" data-path="platform" href="#macossandboxbackend-platform"><code>platform</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'darwin'`</small> | 可选的宿主系统名，通过 sys.platform 或 process.platform 对照。省略时不限制宿主。与事件中的后端名称独立。 |
| <a class="api-member" id="macossandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#macossandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="macossandboxbackend-volume-mode" data-path="volume_mode" href="#macossandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"webdav", "sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷与目录卷使用 sync。显式 fuse 需要 macFUSE 5，遇到可写服务卷会拒绝执行。其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-python" data-path="python" href="#macossandboxbackend-python"><code>python</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="macossandboxbackend-runtime-paths" data-path="runtime_paths" href="#macossandboxbackend-runtime-paths"><code>runtime_paths</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>属性 · 调用约定</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## `__init__`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-init" data-path="__init__" href="#macossandboxbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./macossandboxbackend">MacOSSandboxBackend</a></code><br><small>构造</small> | 使用 macOS 的本地隔离环境。 |
| <a class="api-member" id="macossandboxbackend-init-volume-mode" data-path="__init__.volume_mode" href="#macossandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"webdav", "sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'webdav'` · 调用约定</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷与目录卷使用 sync。显式 fuse 需要 macFUSE 5，遇到可写服务卷会拒绝执行。其他平台不接受 webdav。 |
| <a class="api-member" id="macossandboxbackend-init-python" data-path="__init__.python" href="#macossandboxbackend-init-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `sys.executable` · 调用约定</small> | macOS 使用的 Python 解释器。Linux、WSL2 和 Docker 在各自的执行环境中查找 python3。 |
| <a class="api-member" id="macossandboxbackend-init-runtime-paths" data-path="__init__.runtime_paths" href="#macossandboxbackend-init-runtime-paths"><code>runtime_paths</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()` · 调用约定</small> | 仅 macOS。最多 32 个受信依赖的绝对路径。只读授权文件或整个目录树，不会修改 PATH。 |

## `open`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-open" data-path="open" href="#macossandboxbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="macossandboxbackend-open-scope" data-path="open.scope" href="#macossandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [SandboxBackend](./sandboxbackend)</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `close`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-close" data-path="close" href="#macossandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `run`

| [`MacOSSandboxBackend`](#macossandboxbackend) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="macossandboxbackend-run" data-path="run" href="#macossandboxbackend-run"><code>run()</code></a><br><code class="api-type">dict</code><br><small>async · 方法返回</small> | 无状态后端的单次执行入口，默认 open 将会话作用域传入。覆盖 open 的后端通过返回的句柄执行。 |
| <a class="api-member" id="macossandboxbackend-run-scope" data-path="run.scope" href="#macossandboxbackend-run-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |
| <a class="api-member" id="macossandboxbackend-run-frame" data-path="run.frame" href="#macossandboxbackend-run-frame"><code>frame</code></a><br><code class="api-type">dict&#91;str, Any&#93;</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="macossandboxbackend-run-dispatch" data-path="run.dispatch" href="#macossandboxbackend-run-dispatch"><code>dispatch</code></a><br><code class="api-type">Callable&#91;&#91;dict&#93;, Awaitable&#91;Any&#93;&#93;</code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |

## 定义与源码注释

```python
class MacOSSandboxBackend(SandboxBackend):
    """Use Seatbelt with read-only WebDAV service mounts by default and staged writes."""
    name = 'macos'
    supports_process = True
    supports_commands = True
    supports_incremental = True
    platform: str = 'darwin'
    read_only_fuse = True

    def __init__(
        self, *, volume_mode="webdav", python=sys.executable, runtime_paths=()
    ): ...

    async def run(
        self,
        scope: SessionScope,
        frame: dict[str, Any],
        dispatch: Callable[[dict], Awaitable[Any]],
    ) -> dict: ...
```

<!-- /api -->
