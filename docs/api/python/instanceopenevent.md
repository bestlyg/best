---
title: InstanceOpenEvent · Python API
pageClass: api-reference api-detail
---

# InstanceOpenEvent {#instanceopenevent}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `InstanceOpenEvent`](../typescript/instanceopenevent)

首次打开后端执行句柄时发送。使用默认延迟启动时，此事件可能晚于第一次 `execution.start`。只读写文件的会话可能没有这个事件。

<!-- api:InstanceOpenEvent -->

类 · `from best_sandbox import InstanceOpenEvent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/plugins.py#L32)

## 成员与类型

| [`InstanceOpenEvent`](#instanceopenevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instanceopenevent-sandbox-id" data-path="sandbox_id" href="#instanceopenevent-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="instanceopenevent-backend" data-path="backend" href="#instanceopenevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="instanceopenevent-instance-id" data-path="instance_id" href="#instanceopenevent-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 必填</small> | instance.open 记录的后端实例号。具体后端可能不提供。 |
| <a class="api-member" id="instanceopenevent-op" data-path="op" href="#instanceopenevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'instance.open'&#93;</code><br><small>只读 · 固定 · 值 `'instance.open'`</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class InstanceOpenEvent:
    """The backend has opened an execution handle. A provider ID is optional."""
    sandbox_id: str
    backend: str
    instance_id: str | None
    op: Literal['instance.open'] = field(init=False, default='instance.open')
```

<!-- /api -->
