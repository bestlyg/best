---
title: CustomBackend · Python API
pageClass: api-reference api-detail
---

# CustomBackend {#custombackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `CustomBackend`](../typescript/custombackend)

将受信任的异步工厂包装为[自定义后端](../../backend/custom)。工厂负责分配资源，句柄负责执行、取消和释放。默认允许命令回调并拒绝脚本联网。

<!-- api:CustomBackend -->

类 · `from best_sandbox import CustomBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L114)

## 成员与类型

| [`CustomBackend`](#custombackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-volume-mode" data-path="volume_mode" href="#custombackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 只使用同步视图，在脚本成功退出后校验并应用差异。 |
| <a class="api-member" id="custombackend-supports-incremental" data-path="supports_incremental" href="#custombackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="custombackend-read-only-fuse" data-path="read_only_fuse" href="#custombackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="custombackend-name" data-path="name" href="#custombackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="custombackend-supports-network" data-path="supports_network" href="#custombackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="custombackend-supports-commands" data-path="supports_commands" href="#custombackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |

## `__init__`

| [`CustomBackend`](#custombackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-init" data-path="__init__" href="#custombackend-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./custombackend">CustomBackend</a></code><br><small>构造</small> | 将已有执行工厂适配成后端。默认允许命令回调并拒绝联网。 |
| <a class="api-member" id="custombackend-init-opener" data-path="__init__.opener" href="#custombackend-init-opener"><code>opener</code></a><br><code class="api-type">Callable&#91;&#91;<a href="./sessionscope">SessionScope</a>&#93;, Awaitable&#91;执行句柄&#93;&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 异步接收作用域，返回带 instance_id、run 和 close 的会话句柄。 |
| <a class="api-member" id="custombackend-init-name" data-path="__init__.name" href="#custombackend-init-name"><code>name</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'custom'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="custombackend-init-supports-commands" data-path="__init__.supports_commands" href="#custombackend-init-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="custombackend-init-supports-network" data-path="__init__.supports_network" href="#custombackend-init-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |

## `close`

| [`CustomBackend`](#custombackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-close" data-path="close" href="#custombackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`CustomBackend`](#custombackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="custombackend-open" data-path="open" href="#custombackend-open"><code>open()</code></a><br><code class="api-type"><a href="./backendexecution">BackendExecution</a></code><br><small>async · 方法返回</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="custombackend-open-scope" data-path="open.scope" href="#custombackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class CustomBackend(SandboxBackend):
    """Wrap a trusted execution factory. The provider must enforce the capabilities it advertises."""
    name = 'custom'

    def __init__(
        self, opener, *, name="custom", supports_commands=True, supports_network=False
    ): ...

    async def open(self, scope: SessionScope) -> BackendExecution: ...
```

<!-- /api -->
