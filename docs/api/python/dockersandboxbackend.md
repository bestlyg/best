---
title: DockerSandboxBackend · Python API
pageClass: api-reference api-detail
---

# DockerSandboxBackend {#dockersandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `DockerSandboxBackend`](../typescript/dockersandboxbackend)

使用已预拉取的[本地镜像](../../backend/docker)。默认每次执行创建临时容器，可选择会话复用。服务卷同步传递，本地目录可用 [bind](../../volumes/bind)。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `from best_sandbox import DockerSandboxBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L234)

## 成员与类型

| [`DockerSandboxBackend`](#dockersandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-volume-mode" data-path="volume_mode" href="#dockersandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |
| <a class="api-member" id="dockersandboxbackend-supports-network" data-path="supports_network" href="#dockersandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="dockersandboxbackend-supports-commands" data-path="supports_commands" href="#dockersandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="dockersandboxbackend-shared-sync-input" data-path="shared_sync_input" href="#dockersandboxbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="dockersandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#dockersandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="dockersandboxbackend-name" data-path="name" href="#dockersandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'docker'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="dockersandboxbackend-supports-process" data-path="supports_process" href="#dockersandboxbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `os.name != 'nt'` · 调用约定</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="dockersandboxbackend-supports-incremental" data-path="supports_incremental" href="#dockersandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="dockersandboxbackend-lifecycle" data-path="lifecycle" href="#dockersandboxbackend-lifecycle"><code>lifecycle</code></a><br><code class="api-type">Literal&#91;"execution", "session"&#93;</code><br><small>属性 · 调用约定</small> | execution 每次启动临时容器。session 仅在当前会话内复用干净的容器。 |
| <a class="api-member" id="dockersandboxbackend-image" data-path="image" href="#dockersandboxbackend-image"><code>image</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |

## `__init__`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-init" data-path="__init__" href="#dockersandboxbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./dockersandboxbackend">DockerSandboxBackend</a></code><br><small>构造</small> | 用本机已有镜像离线运行。 |
| <a class="api-member" id="dockersandboxbackend-init-image" data-path="__init__.image" href="#dockersandboxbackend-init-image"><code>image</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-init-lifecycle" data-path="__init__.lifecycle" href="#dockersandboxbackend-init-lifecycle"><code>lifecycle</code></a><br><code class="api-type">Literal&#91;'execution', 'session'&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'execution'`</small> | 默认 execution。session 在同一会话的连续成功调用间复用容器，关闭时回收。 |

## `close`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-close" data-path="close" href="#dockersandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-open" data-path="open" href="#dockersandboxbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="dockersandboxbackend-open-scope" data-path="open.scope" href="#dockersandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class DockerSandboxBackend(SandboxBackend):
    """Use a preloaded local container image with no network or host command callbacks."""
    name = 'docker'
    supports_process = os.name != 'nt'
    supports_incremental = True

    def __init__(
        self, image: str, *, lifecycle: Literal["execution", "session"] = "execution"
    ): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
