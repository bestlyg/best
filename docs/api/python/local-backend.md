---
title: local_backend · Python API
pageClass: api-reference api-detail
---

# local_backend {#local-backend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `localBackend`](../typescript/localbackend)

macOS 使用 Seatbelt，Linux 使用 Bubblewrap。Windows 默认使用 [WSL2](../../backend/wsl)，提供 `image` 时选择 Docker。原生 Windows 运行请显式创建 [WinFspBackend](./winfspbackend)。

<!-- api:local_backend -->

函数 · `from best_sandbox import local_backend` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/backends.py#L250)

## 参数与返回值

| [`local_backend`](#local-backend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-backend-kwargs" data-path="&#42;&#42;kwargs" href="#local-backend-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">str</code><br><small>透传 · 调用约定</small> | 转交给当前平台的构造器。macOS 和 Linux 可传 volume_mode、python，Windows 默认使用 WSL2，可传 distribution、volume_mode。指定 image 时使用 Docker。 |
| <a class="api-member" id="local-backend-return" data-path="return" href="#local-backend-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxbackend.html">SandboxBackend</a></code><br><small>返回 · 调用约定</small> | 按当前平台选择 macOS、Linux、WSL2 或带镜像的 Docker 后端。未支持的平台会报错。 |

## 定义与源码注释

```python
def local_backend(**kwargs):
    """Select the platform backend. Windows uses WSL2 unless a Docker image is specified."""
    ...
```

<!-- /api -->
