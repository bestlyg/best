---
title: backends.diagnose_backend · Python API
pageClass: api-reference api-detail
---

# backends.diagnose_backend {#diagnose-backend}

[Python API](../python) · [后端预检](../../backends#diagnostics) · [TypeScript 对应函数](../typescript/diagnosebackend)

只检查本机可见的运行条件。`passed` 是已检测项，`missing` 是未找到的依赖，`manual` 是仍需实测的条件。不会启动进程、访问云端或创建挂载。

<!-- api:backends.diagnose_backend -->

函数 · `from best_sandbox.backends import diagnose_backend` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L500)

## 参数与返回值

| [`backends.diagnose_backend`](#diagnose-backend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="diagnose-backend-backend" data-path="backend" href="#diagnose-backend-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>参数 · 必填</small> | 待检查的后端实例。按内置实现及其默认卷模式检查，第三方实现交给宿主确认。 |
| <a class="api-member" id="diagnose-backend-return" data-path="return" href="#diagnose-backend-return"><code>返回值</code></a><br><code class="api-type">dict&#91;str, list&#91;str&#93;&#93;</code><br><small>返回</small> | 本机预检报告。passed 是已检测项，missing 是未找到的依赖，manual 是仍需人工确认的条件。仅凭报告不能确认实机可用。 |

## 定义与源码注释

```python
def diagnose_backend(backend: SandboxBackend) -> dict[str, list[str]]:
    """Inspect host prerequisites without starting a process, mounting or contacting a service."""
    ...
```

<!-- /api -->
