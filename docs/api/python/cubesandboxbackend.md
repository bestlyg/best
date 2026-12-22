---
title: CubeSandboxBackend · Python API
pageClass: api-reference api-detail
---

# CubeSandboxBackend {#cubesandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `CubeSandboxBackend`](../typescript/cubesandboxbackend)

使用 [Cube](../../backend/cube) 的控制面和私有来宾入口。`api_key`、`max_instances` 和 `idle_seconds` 等参数通过 `**kwargs` 传给 [E2BSandboxBackend](./e2bsandboxbackend)。服务卷默认 `fuse`。虽然 `sandbox_url` 的默认值写作 `None`，构造时会同时校验两个地址，因此必须显式提供有效的 `endpoint` 和 `sandbox_url`。

<!-- api:CubeSandboxBackend -->

类 · `from best_sandbox import CubeSandboxBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/cloud.py#L447)

**方法索引**　[`__init__`](#cubesandboxbackend-init) · [`open`](#cubesandboxbackend-open) · [`open_existing`](#cubesandboxbackend-open-existing) · [`close`](#cubesandboxbackend-close)

## 成员与类型

| [`CubeSandboxBackend`](#cubesandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-supports-network" data-path="supports_network" href="#cubesandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="cubesandboxbackend-shared-sync-input" data-path="shared_sync_input" href="#cubesandboxbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="cubesandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#cubesandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="cubesandboxbackend-supports-process" data-path="supports_process" href="#cubesandboxbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="cubesandboxbackend-supports-commands" data-path="supports_commands" href="#cubesandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="cubesandboxbackend-supports-incremental" data-path="supports_incremental" href="#cubesandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="cubesandboxbackend-volume-mode" data-path="volume_mode" href="#cubesandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="cubesandboxbackend-name" data-path="name" href="#cubesandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'cube'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `__init__`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-init" data-path="__init__" href="#cubesandboxbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./cubesandboxbackend">CubeSandboxBackend</a></code><br><small>构造</small> | 通过兼容 E2B 的控制面申请实例。 |
| <a class="api-member" id="cubesandboxbackend-init-template" data-path="__init__.template" href="#cubesandboxbackend-init-template"><code>template</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 非空的实例模板名或模板 ID，模板需要包含所选语言的解释器。 |
| <a class="api-member" id="cubesandboxbackend-init-endpoint" data-path="__init__.endpoint" href="#cubesandboxbackend-init-endpoint"><code>endpoint</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 必填 · 调用约定</small> | 必填的控制面 HTTP(S) 地址，用于申请和管理实例。不能包含用户名、密码、查询串或片段。 |
| <a class="api-member" id="cubesandboxbackend-init-sandbox-url" data-path="__init__.sandbox_url" href="#cubesandboxbackend-init-sandbox-url"><code>sandbox_url</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 必填的来宾服务地址，必须通过地址校验。Python 签名允许传 None，但初始化时会拒绝缺失值。 |
| <a class="api-member" id="cubesandboxbackend-init-volume-mode" data-path="__init__.volume_mode" href="#cubesandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'fuse'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，可写内存卷仍会暂存。 |
| <a class="api-member" id="cubesandboxbackend-init-kwargs" data-path="__init__.&#42;&#42;kwargs" href="#cubesandboxbackend-init-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">Any</code><br><small>透传 · 调用约定</small> | 转交给 E2BSandboxBackend。必须提供 api_key，实例上限、空闲复用和工厂沿用父类设置。 |
| <a class="api-member" id="cubesandboxbackend-init-api-key" data-path="__init__.api_key" href="#cubesandboxbackend-init-api-key"><code>api_key</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 必填 · 调用约定 · 转交 [`__init__`](./e2bsandboxbackend#e2bsandboxbackend-init)</small> | 控制面鉴权使用的非空密钥。由宿主保管，不放入脚本环境。TOML 配置改用 api_key_file 指定密钥文件的绝对路径。 |
| <a class="api-member" id="cubesandboxbackend-init-max-instances" data-path="__init__.max_instances" href="#cubesandboxbackend-init-max-instances"><code>max_instances</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `4` · 调用约定 · 转交 [`__init__`](./e2bsandboxbackend#e2bsandboxbackend-init)</small> | 本后端同时占用的实例数上限，取 1 到 128 的整数，默认 4。全部在用时新申请会失败。 |
| <a class="api-member" id="cubesandboxbackend-init-idle-seconds" data-path="__init__.idle_seconds" href="#cubesandboxbackend-init-idle-seconds"><code>idle_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `0` · 调用约定 · 转交 [`__init__`](./e2bsandboxbackend#e2bsandboxbackend-init)</small> | 关闭会话后允许复用空闲实例的秒数。取 0 到 600 的整数，默认 0 立即回收。复用按身份与版本隔离。 |
| <a class="api-member" id="cubesandboxbackend-init-failure-retention-seconds" data-path="__init__.failure_retention_seconds" href="#cubesandboxbackend-init-failure-retention-seconds"><code>failure_retention_seconds</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `0` · 调用约定 · 转交 [`__init__`](./e2bsandboxbackend#e2bsandboxbackend-init)</small> | 直接云后端在最后一次命令明确失败后隔离保留实例的秒数，范围 0 到 600。默认关闭。 |
| <a class="api-member" id="cubesandboxbackend-init-provider" data-path="__init__.provider" href="#cubesandboxbackend-init-provider"><code>provider</code></a><br><code class="api-type">Callable&#91;..., Awaitable&#91;CloudVM&#93;&#93; &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`__init__`](./e2bsandboxbackend#e2bsandboxbackend-init)</small> | 自定义的异步实例工厂。默认使用云 SDK。工厂收到的配置含凭证，只能交给受信代码。 |

## `open`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-open" data-path="open" href="#cubesandboxbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="cubesandboxbackend-open-scope" data-path="open.scope" href="#cubesandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `open_existing`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `open_existing` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-open-existing" data-path="open_existing" href="#cubesandboxbackend-open-existing"><code>open_existing()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 仅取得本后端空闲池中匹配身份、版本和实例 ID 的句柄。未命中会报错，调用方负责关闭句柄。 |
| <a class="api-member" id="cubesandboxbackend-open-existing-scope" data-path="open_existing.scope" href="#cubesandboxbackend-open-existing-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 受信宿主提供的会话上下文。 |
| <a class="api-member" id="cubesandboxbackend-open-existing-instance-id" data-path="open_existing.instance_id" href="#cubesandboxbackend-open-existing-instance-id"><code>instance_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 已知的云实例标识。 |

## `close`

| [`CubeSandboxBackend`](#cubesandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="cubesandboxbackend-close" data-path="close" href="#cubesandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [E2BSandboxBackend](./e2bsandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```python
class CubeSandboxBackend(E2BSandboxBackend):
    """Use an E2B-compatible control plane and a separately authenticated guest endpoint."""
    name = 'cube'

    def __init__(
        self, template, *, endpoint, sandbox_url=None, volume_mode="fuse", **kwargs
    ): ...
```

<!-- /api -->
