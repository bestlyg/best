---
title: SyncBackend · Python API
pageClass: api-reference api-detail
---

# SyncBackend {#syncbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `SyncBackend`](../typescript/syncbackend)

用一个异步回调连接已有的隔离执行服务。SDK 负责整理授权文件、核对返回路径和提交差异。详见[同步接入自有服务](../../backend/sync)。

<!-- api:SyncBackend -->

类 · `from best_sandbox import SyncBackend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/sync.py#L46)

## 成员与类型

| [`SyncBackend`](#syncbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-volume-mode" data-path="volume_mode" href="#syncbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |
| <a class="api-member" id="syncbackend-supports-network" data-path="supports_network" href="#syncbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="syncbackend-supports-process" data-path="supports_process" href="#syncbackend-supports-process"><code>supports_process</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 支持双向字节流，单次调用期间保持挂载。 |
| <a class="api-member" id="syncbackend-supports-commands" data-path="supports_commands" href="#syncbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="syncbackend-supports-incremental" data-path="supports_incremental" href="#syncbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="syncbackend-read-only-fuse" data-path="read_only_fuse" href="#syncbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="syncbackend-shared-sync-input" data-path="shared_sync_input" href="#syncbackend-shared-sync-input"><code>shared_sync_input</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 所有同步卷是否共享工作区的输入条目和字节额度。无论是否共享，sync_input_bytes 总上限始终生效。 |
| <a class="api-member" id="syncbackend-name" data-path="name" href="#syncbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'sync'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `__init__`

| [`SyncBackend`](#syncbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-init" data-path="__init__" href="#syncbackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./syncbackend">SyncBackend</a></code><br><small>构造</small> | 适配已有的隔离执行服务。仅支持同步挂载。 |
| <a class="api-member" id="syncbackend-init-execute" data-path="__init__.execute" href="#syncbackend-init-execute"><code>execute</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./syncrequest">SyncRequest</a>&#93;, Awaitable&#91;<a href="./syncresult">SyncResult</a>&#93;&#93;</code><br><small>参数 · 必填</small> | 受信的异步回调。每次调用负责把文件送入隔离环境、运行任务并清理，禁止在宿主直接执行脚本。 |

## `close`

| [`SyncBackend`](#syncbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-close" data-path="close" href="#syncbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`SyncBackend`](#syncbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncbackend-open" data-path="open" href="#syncbackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="syncbackend-open-scope" data-path="open.scope" href="#syncbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class SyncBackend(SandboxBackend):
    """Bridge a trusted isolated job API using absolute paths and bytes, without a local execution process."""
    shared_sync_input = True
    name = 'sync'

    def __init__(self, execute: Callable[[SyncRequest], Awaitable[SyncResult]]): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
