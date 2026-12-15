---
title: DockerSandboxBackend · Python API
pageClass: api-reference api-detail
---

# DockerSandboxBackend {#dockersandboxbackend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `DockerSandboxBackend`](../typescript/dockersandboxbackend)

使用已预拉取的[本地镜像](../../backend/docker)。每次执行创建临时容器，只支持同步卷。镜像要提供所选的解释器，不能注册脚本命令回调。

<!-- api:DockerSandboxBackend -->

类 · `from best_sandbox import DockerSandboxBackend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L166)

## 成员与类型

| [`DockerSandboxBackend`](#dockersandboxbackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-supports-network" data-path="supports_network" href="#dockersandboxbackend-supports-network"><code>supports_network</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 是否能强制执行网络策略。默认关闭，声明支持后实现方负责落实域名等限制。 |
| <a class="api-member" id="dockersandboxbackend-volume-mode" data-path="volume_mode" href="#dockersandboxbackend-volume-mode"><code>volume_mode</code></a><br><code class="api-type">Literal&#91;"sync", "fuse"&#93;</code><br><small>属性 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | sync 在执行前暂存文件，执行后检查差异。fuse 按需访问符合条件的服务卷，私有工作区仍会暂存。 |
| <a class="api-member" id="dockersandboxbackend-python" data-path="python" href="#dockersandboxbackend-python"><code>python</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |
| <a class="api-member" id="dockersandboxbackend-name" data-path="name" href="#dockersandboxbackend-name"><code>name</code></a><br><code class="api-type">str</code><br><small>属性 · 默认 `'docker'` · 调用约定</small> | 区分后端的名称，记录到每个生命周期事件的 backend 字段。 |
| <a class="api-member" id="dockersandboxbackend-supports-commands" data-path="supports_commands" href="#dockersandboxbackend-supports-commands"><code>supports_commands</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `False` · 调用约定</small> | 是否可以把脚本中的命令转交宿主回调。为假时注册命令会导致会话创建失败。 |
| <a class="api-member" id="dockersandboxbackend-image" data-path="image" href="#dockersandboxbackend-image"><code>image</code></a><br><code class="api-type">str</code><br><small>属性 · 调用约定</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |

## `__init__`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-init" data-path="__init__" href="#dockersandboxbackend-init"><code>__init__()</code></a><br><code class="api-type"><a href="./dockersandboxbackend.html">DockerSandboxBackend</a></code><br><small>构造</small> | 用本机已有镜像离线运行。 |
| <a class="api-member" id="dockersandboxbackend-init-image" data-path="__init__.image" href="#dockersandboxbackend-init-image"><code>image</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 预先加载到本机的容器镜像引用。请确保镜像包含所需的执行环境。 |
| <a class="api-member" id="dockersandboxbackend-init-python" data-path="__init__.python" href="#dockersandboxbackend-init-python"><code>python</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `sys.executable` · 调用约定</small> | macOS 来宾使用的 Python 解释器。Rust Runner 直接启动，Linux 和 Docker 使用各自隔离环境里的 python3。 |

## `close`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-close" data-path="close" href="#dockersandboxbackend-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 释放后端保留的资源，包括云后端的空闲实例。单个会话的句柄由会话单独关闭。 |

## `open`

| [`DockerSandboxBackend`](#dockersandboxbackend) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dockersandboxbackend-open" data-path="open" href="#dockersandboxbackend-open"><code>open()</code></a><br><code class="api-type">执行句柄</code><br><small>async · 方法返回 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 为指定会话创建一个执行句柄。Python 句柄提供 instance_id、异步 run(frame, dispatch) 和 close()。 |
| <a class="api-member" id="dockersandboxbackend-open-scope" data-path="open.scope" href="#dockersandboxbackend-open-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 调用约定 · 来自 [backends._Local](./backends-local)</small> | 该句柄绑定的身份、会话、存储键、权限和默认环境。 |

## 定义与源码注释

```python
class DockerSandboxBackend(_Local):
    """Use a preloaded local container image with no network or host command callbacks."""
    name = 'docker'
    supports_commands = False

    def __init__(self, image, *, python=sys.executable): ...
```

<!-- /api -->
