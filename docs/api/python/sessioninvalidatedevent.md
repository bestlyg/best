---
title: SessionInvalidatedEvent · Python API
pageClass: api-reference api-detail
---

# SessionInvalidatedEvent {#sessioninvalidatedevent}

[Python API](../python) · [TypeScript 的 `SessionInvalidatedEvent`](../typescript/sessioninvalidatedevent)

主动撤销或生命周期过期时触发一次。宿主应停止复用旧终端和句柄，正常关闭只触发关闭事件。

<!-- api:SessionInvalidatedEvent -->

类 · `from best_sandbox import SessionInvalidatedEvent` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/plugins.py#L26)

## 成员与类型

| [`SessionInvalidatedEvent`](#sessioninvalidatedevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessioninvalidatedevent-sandbox-id" data-path="sandbox_id" href="#sessioninvalidatedevent-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sessioninvalidatedevent-backend" data-path="backend" href="#sessioninvalidatedevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="sessioninvalidatedevent-reason" data-path="reason" href="#sessioninvalidatedevent-reason"><code>reason</code></a><br><code class="api-type">Literal&#91;'identity_changed', 'configuration_changed', 'permission_revoked', 'instance_expired', 'instance_reclaimed', 'connection_lost'&#93;</code><br><small>只读 · 字段 · 必填</small> | 身份变更 identity_changed、配置变更 configuration_changed、权限撤销 permission_revoked、过期 instance_expired、回收 instance_reclaimed 或断连 connection_lost。 |
| <a class="api-member" id="sessioninvalidatedevent-op" data-path="op" href="#sessioninvalidatedevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'session.invalidated'&#93;</code><br><small>只读 · 固定 · 值 `'session.invalidated'`</small> | 事件名称，用于区分会话、实例、执行和工作区传输事件。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class SessionInvalidatedEvent:
    """A session is retiring. Previously issued handles must be dropped."""
    sandbox_id: str
    backend: str
    reason: Literal['identity_changed', 'configuration_changed', 'permission_revoked', 'instance_expired', 'instance_reclaimed', 'connection_lost']
    op: Literal['session.invalidated'] = field(init=False, default='session.invalidated')
```

<!-- /api -->
