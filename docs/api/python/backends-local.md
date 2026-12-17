---
title: backends._Local · Python API
pageClass: api-reference api-detail
---

# backends._Local {#backends-local}

[Python API](../python) · [签名依赖](../python#签名依赖)

仅为解释本地后端继承关系展示。使用公开的 [local_backend](./local-backend) 或具体后端类。

<!-- api:backends._Local -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L155)

## 成员与类型

| [`backends._Local`](#backends-local) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-name" data-path="name" href="#backends-local-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'custom'` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="backends-local-supports-network" data-path="supports_network" href="#backends-local-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="backends-local-supports-commands" data-path="supports_commands" href="#backends-local-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="backends-local-supports-incremental" data-path="supports_incremental" href="#backends-local-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="backends-local-read-only-fuse" data-path="read_only_fuse" href="#backends-local-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |
| <a class="api-member" id="backends-local-volume-mode" data-path="volume_mode" href="#backends-local-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"webdav", "sync", "fuse"&#93;</code><br><small>属性 · 调用约定</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |

## `__init__`

| [`backends._Local`](#backends-local) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-init" data-path="__init__" href="#backends-local-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type">_Local</code><br><small>构造</small> | 初始化本地执行后端的卷模式。 |
| <a class="api-member" id="backends-local-init-volume-mode" data-path="__init__.volume_mode" href="#backends-local-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"webdav", "sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'` · 调用约定</small> | macOS 默认用 webdav 按需读取只读服务卷，可写卷、工作区与目录卷使用 sync。显式 fuse 需要 macFUSE，其他平台不接受 webdav。 |

## `close`

| [`backends._Local`](#backends-local) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-close" data-path="close" href="#backends-local-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [SandboxBackend](./sandboxbackend)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`backends._Local`](#backends-local) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-local-open" data-path="open" href="#backends-local-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="backends-local-open-scope" data-path="open.scope" href="#backends-local-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## 定义与源码注释

```python
class _Local(SandboxBackend):
    def __init__(self, *, volume_mode="sync"): ...

    async def open(self, scope): ...
```

<!-- /api -->
