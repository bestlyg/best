---
title: E2BSandboxBackend · Python API
pageClass: api-reference api-detail
---

# E2BSandboxBackend {#e2bsandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `E2BSandboxBackend`](../typescript/e2bsandboxbackend)

通过 [E2B](../../backend/e2b) 申请受限实例。服务卷默认同步。默认容量为 4，空闲保留为 0 秒。打开[实例复用](../../backend/pool)前请核对身份边界与资源费用。

<!-- api:E2BSandboxBackend -->

类 · `from best_sandbox import E2BSandboxBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/cloud.py#L107)

**方法索引**　[`__init__`](#e2bsandboxbackend-init) · [`open`](#e2bsandboxbackend-open) · [`open_existing`](#e2bsandboxbackend-open-existing) · [`close`](#e2bsandboxbackend-close)

## 成员与类型

| [`E2BSandboxBackend`](#e2bsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-supports-network" data-path="supports_network" href="#e2bsandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="e2bsandboxbackend-shared-sync-input" data-path="shared_sync_input" href="#e2bsandboxbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="e2bsandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#e2bsandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="e2bsandboxbackend-name" data-path="name" href="#e2bsandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'e2b'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="e2bsandboxbackend-supports-process" data-path="supports_process" href="#e2bsandboxbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="e2bsandboxbackend-supports-commands" data-path="supports_commands" href="#e2bsandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="e2bsandboxbackend-supports-incremental" data-path="supports_incremental" href="#e2bsandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="e2bsandboxbackend-volume-mode" data-path="volume_mode" href="#e2bsandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |

## `__init__`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-init" data-path="__init__" href="#e2bsandboxbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./e2bsandboxbackend">E2BSandboxBackend</a></code><br><small>构造</small> | 为每个活动会话独占租用一台云实例。 |
| <a class="api-member" id="e2bsandboxbackend-init-template" data-path="__init__.template" href="#e2bsandboxbackend-init-template"><code>template</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="e2bsandboxbackend-init-api-key" data-path="__init__.api_key" href="#e2bsandboxbackend-init-api-key"><code>api_key</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="e2bsandboxbackend-init-volume-mode" data-path="__init__.volume_mode" href="#e2bsandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="e2bsandboxbackend-init-max-instances" data-path="__init__.max_instances" href="#e2bsandboxbackend-init-max-instances"><code>max_instances</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `4` · 调用约定</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="e2bsandboxbackend-init-idle-seconds" data-path="__init__.idle_seconds" href="#e2bsandboxbackend-init-idle-seconds"><code>idle_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `0` · 调用约定</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="e2bsandboxbackend-init-failure-retention-seconds" data-path="__init__.failure_retention_seconds" href="#e2bsandboxbackend-init-failure-retention-seconds"><code>failure_retention_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `0` · 调用约定</small> | 直接云后端在最后一次命令明确失败后隔离保留实例的秒数，范围 0 到 600。默认关闭。 |
| <a class="api-member" id="e2bsandboxbackend-init-provider" data-path="__init__.provider" href="#e2bsandboxbackend-init-provider"><code>provider</code></a><br><code class="api-type">Callable&#91;..., Awaitable&#91;CloudVM&#93;&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |

## `open`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-open" data-path="open" href="#e2bsandboxbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="e2bsandboxbackend-open-scope" data-path="open.scope" href="#e2bsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `open_existing`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `open_existing` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-open-existing" data-path="open_existing" href="#e2bsandboxbackend-open-existing"><code>open_existing()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 仅取得本后端空闲池中匹配身份、版本和实例 ID 的句柄。未命中会报错，调用方负责关闭句柄。 |
| <a class="api-member" id="e2bsandboxbackend-open-existing-scope" data-path="open_existing.scope" href="#e2bsandboxbackend-open-existing-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 受信宿主提供的会话上下文。 |
| <a class="api-member" id="e2bsandboxbackend-open-existing-instance-id" data-path="open_existing.instance_id" href="#e2bsandboxbackend-open-existing-instance-id"><code>instance_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 已知的云实例标识。 |

## `close`

| [`E2BSandboxBackend`](#e2bsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="e2bsandboxbackend-close" data-path="close" href="#e2bsandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```python
class E2BSandboxBackend(SandboxBackend):
    """Lease one cloud VM per session. Idle reuse is opt-in and keyed by the identity namespace."""
    name = 'e2b'
    supports_process = True
    supports_commands = True
    supports_incremental = True

    def __init__(
        self,
        template,
        *,
        api_key,
        volume_mode="sync",
        max_instances=4,
        idle_seconds=0,
        failure_retention_seconds=0,
        provider=None,
    ): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...

    async def open_existing(
        self, scope: SessionScope, instance_id: str
    ) -> BackendExecution:
        """Claim only an idle lease of this exact identity and ID. Never allocate."""
        ...

    async def close(self): ...
```

<!-- /api -->
