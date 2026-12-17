---
title: SandboxBackend · Python API
pageClass: api-reference api-detail
---

# SandboxBackend {#sandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `SandboxBackend`](../typescript/sandboxbackend)

[执行后端](../../backends)根据会话作用域打开句柄。`open` 返回可执行 `run` 与 `close` 的对象，后端本身的 `close` 释放空闲资源。命令回调、网络和卷模式必须与实际隔离能力一致。

<!-- api:SandboxBackend -->

类 · `from best_sandbox import SandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L113)

## 成员与类型

| [`SandboxBackend`](#sandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-name" data-path="name" href="#sandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'custom'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="sandboxbackend-volume-mode" data-path="volume_mode" href="#sandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse", "webdav", "projfs"&#93;</code><br><small>属性 · 默认 `'sync'` · 调用约定</small> | 卷进入脚本的方式。sync 暂存文件，fuse 实时转发操作。webdav 和 projfs 分别在 macOS 和 Windows 按需读取只读服务卷。 |
| <a class="api-member" id="sandboxbackend-supports-network" data-path="supports_network" href="#sandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="sandboxbackend-supports-commands" data-path="supports_commands" href="#sandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="sandboxbackend-supports-incremental" data-path="supports_incremental" href="#sandboxbackend-supports-incremental"><code>supports_incremental</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定</small> | 是否可按块交换工作区差异。声明不支持时，SDK 在创建阶段拒绝 incremental。 |
| <a class="api-member" id="sandboxbackend-read-only-fuse" data-path="read_only_fuse" href="#sandboxbackend-read-only-fuse"><code>read_only_fuse</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 仅限制 FUSE 挂载。为真时拒绝可写的实时卷，其他模式仍由各自的规则决定。 |

## `open`

| [`SandboxBackend`](#sandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-open" data-path="open" href="#sandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="sandboxbackend-open-scope" data-path="open.scope" href="#sandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 该句柄绑定的身份、会话与执行编号、权限和默认环境。 |

## `close`

| [`SandboxBackend`](#sandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxbackend-close" data-path="close" href="#sandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## 定义与源码注释

```python
class SandboxBackend:
    """Open a session-scoped execution handle and release any retained resources on close."""
    name = 'custom'
    volume_mode = 'sync'
    supports_network = False
    supports_commands = True
    supports_incremental = True
    read_only_fuse = False

    async def open(self, scope): ...

    async def close(self): ...
```

<!-- /api -->
