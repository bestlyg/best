---
title: LinuxSandboxBackend · Python API
pageClass: api-reference api-detail
---

# LinuxSandboxBackend {#linuxsandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `LinuxSandboxBackend`](../typescript/linuxsandboxbackend)

使用 [Bubblewrap](../../backend/linux)。服务卷默认 `fuse`，没有挂载能力时可显式选择 `sync`。工作区和物理目录始终同步。

<!-- api:LinuxSandboxBackend -->

类 · `from best_sandbox import LinuxSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L157)

## 成员与类型

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-supports-network" data-path="supports_network" href="#linuxsandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="linuxsandboxbackend-supports-commands" data-path="supports_commands" href="#linuxsandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="linuxsandboxbackend-volume-mode" data-path="volume_mode" href="#linuxsandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="linuxsandboxbackend-python" data-path="python" href="#linuxsandboxbackend-python"><code>python</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="linuxsandboxbackend-name" data-path="name" href="#linuxsandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'linux'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |

## `__init__`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-init" data-path="__init__" href="#linuxsandboxbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="./linuxsandboxbackend.html">LinuxSandboxBackend</a></code><br><small>构造</small> | 用 Bubblewrap 建立本地 Linux 隔离环境。 |
| <a class="api-member" id="linuxsandboxbackend-init-volume-mode" data-path="__init__.volume_mode" href="#linuxsandboxbackend-init-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'fuse'` · 调用约定</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="linuxsandboxbackend-init-kwargs" data-path="__init__.&#42;&#42;kwargs" href="#linuxsandboxbackend-init-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">str</code><br><small>透传 · 调用约定</small> | 转发基类的 python 参数。Linux 沙箱执行时由隔离环境解析 python3。 |
| <a class="api-member" id="linuxsandboxbackend-init-python" data-path="__init__.python" href="#linuxsandboxbackend-init-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 可选 · 默认 `sys.executable` · 调用约定 · 转交 [`__init__`](./backends-local#backends-local-init)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

## `close`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-close" data-path="close" href="#linuxsandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`LinuxSandboxBackend`](#linuxsandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="linuxsandboxbackend-open" data-path="open" href="#linuxsandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="linuxsandboxbackend-open-scope" data-path="open.scope" href="#linuxsandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```python
class LinuxSandboxBackend(_Local):
    """Run through Bubblewrap. Service mounts default to FUSE, while the workspace stays staged."""
    name = 'linux'

    def __init__(self, *, volume_mode="fuse", **kwargs): ...
```

<!-- /api -->
