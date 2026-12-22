---
title: backends.backend_from_config · Python API
pageClass: api-reference api-detail
---

# backends.backend_from_config {#backends-backend-from-config}

[Python API](../python) · [执行后端](../python#执行后端)

按 `cfg["type"]` 选择并返回后端，缺省为 `local`。读取云端凭据时要求 `api_key_file` 为绝对路径。通常通过 [SandboxConfig](./sandboxconfig) 调用。

<!-- api:backends.backend_from_config -->

函数 · `from best_sandbox.backends import backend_from_config` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/backends.py#L455)

## 参数与返回值

| [`backends.backend_from_config`](#backends-backend-from-config) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="backends-backend-from-config-cfg" data-path="cfg" href="#backends-backend-from-config-cfg"><code>cfg</code></a><br><code class="api-type">dict</code><br><small>参数 · 必填 · 调用约定</small> | 包含后端类型和该类型允许的构造参数的配置表。传入前应完成配置合并。 |
| <a class="api-member" id="backends-backend-from-config-return" data-path="return" href="#backends-backend-from-config-return"><code>返回值</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>返回 · 调用约定</small> | 校验后创建对应后端。未知类型和不匹配的参数会报错。 |

## 定义与源码注释

```python
def backend_from_config(cfg): ...
```

<!-- /api -->
