---
title: local_backend · Python API
pageClass: api-reference api-detail
---

# local_backend {#local-backend}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `localBackend`](../typescript/localbackend)

macOS 使用 Seatbelt，Linux 使用 Bubblewrap，Windows 使用 [WSL2](../../backend/wsl)。原生 Windows 运行请显式创建 [ProjFSBackend](./projfsbackend) 或 [WinFspBackend](./winfspbackend)。运行镜像请显式创建 [DockerSandboxBackend](./dockersandboxbackend)。

<!-- api:local_backend -->

函数 · `from best_sandbox import local_backend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L278)

## 参数与返回值

| [`local_backend`](#local-backend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="local-backend-kwargs" data-path="&#42;&#42;kwargs" href="#local-backend-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">str</code><br><small>透传 · 调用约定</small> | 各平台可传 volume_mode，macOS 还可传 python，Windows 可传 distribution。 |
| <a class="api-member" id="local-backend-return" data-path="return" href="#local-backend-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>返回 · 调用约定</small> | 按当前平台选择 macOS、Linux 或 WSL2 后端。未支持的平台会报错。 |

## 定义与源码注释

```python
def local_backend(**kwargs):
    """Select Seatbelt on macOS, Bubblewrap on Linux or WSL2 on Windows."""
    ...
```

<!-- /api -->
