---
title: SessionOpenEvent · Python API
pageClass: api-reference api-detail
---

# SessionOpenEvent {#sessionopenevent}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `SessionOpenEvent`](../typescript/sessionopenevent)

打开会话时发送一次。此时已经可用 `box.list()` 查询会话。延迟启动时不会立即分配实例。

<!-- api:SessionOpenEvent -->

类 · `from best_sandbox import SessionOpenEvent` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/plugins.py#L45)

## 成员与类型

| [`SessionOpenEvent`](#sessionopenevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessionopenevent-sandbox-id" data-path="sandbox_id" href="#sessionopenevent-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sessionopenevent-backend" data-path="backend" href="#sessionopenevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="sessionopenevent-op" data-path="op" href="#sessionopenevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'session.open'&#93;</code><br><small>只读 · 固定 · 值 `'session.open'`</small> | 事件名称，用于区分会话、实例、执行和工作区传输事件。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class SessionOpenEvent:
    """The host has registered a new session, possibly before allocating compute."""
    sandbox_id: str
    backend: str
    op: Literal['session.open'] = field(init=False, default='session.open')
```

<!-- /api -->
