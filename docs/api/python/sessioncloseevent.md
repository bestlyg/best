---
title: SessionCloseEvent · Python API
pageClass: api-reference api-detail
---

# SessionCloseEvent {#sessioncloseevent}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `SessionCloseEvent`](../typescript/sessioncloseevent)

会话离开活动列表后发送一次。预启动失败也会触发关闭事件。收到关闭事件不代表所有脚本都成功。

<!-- api:SessionCloseEvent -->

类 · `from best_sandbox import SessionCloseEvent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/plugins.py#L23)

## 成员与类型

| [`SessionCloseEvent`](#sessioncloseevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sessioncloseevent-sandbox-id" data-path="sandbox_id" href="#sessioncloseevent-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sessioncloseevent-backend" data-path="backend" href="#sessioncloseevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="sessioncloseevent-op" data-path="op" href="#sessioncloseevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'session.close'&#93;</code><br><small>只读 · 固定 · 值 `'session.close'`</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class SessionCloseEvent:
    """The session has left the active registry, including after a failed start."""
    sandbox_id: str
    backend: str
    op: Literal['session.close'] = field(init=False, default='session.close')
```

<!-- /api -->
