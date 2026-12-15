---
title: SandboxIdentity · Python API
pageClass: api-reference api-detail
---

# SandboxIdentity {#sandboxidentity}

[Python API](../python) · [身份与上下文](../python#身份与上下文) · [TypeScript 的 `SandboxIdentity`](../typescript/sandboxidentity)

宿主用[隔离键](../../concepts/identity)和版本划分存储与空闲实例的复用范围。创建 Sandbox 时可以传入非空白字符串或 `SandboxIdentity`，也可以省略以生成随机键。`version` 默认为 1，必须是正的安全整数。

<!-- api:SandboxIdentity -->

类 · `from best_sandbox import SandboxIdentity` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L54)

## 成员与类型

| [`SandboxIdentity`](#sandboxidentity) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxidentity-key" data-path="key" href="#sandboxidentity-key"><code>key</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `_id()`</small> | 非空白 Unicode 字符串，按原样参与散列。使用稳定值可复用存储命名空间，Python 省略时生成随机键。 |
| <a class="api-member" id="sandboxidentity-version" data-path="version" href="#sandboxidentity-version"><code>version</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `1`</small> | 正整数，默认 1，最大 2⁵³ − 1。递增会换用新的存储前缀与空闲实例池，不会迁移旧数据。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class SandboxIdentity:
    """Host-defined isolation key. Increment version to start a new storage and idle VM namespace."""
    key: str = field(default_factory=_id)
    version: int = 1
```

<!-- /api -->
