---
title: InstancePoolEvent · Python API
pageClass: api-reference api-detail
---

# InstancePoolEvent {#instancepoolevent}

[Python API](../python)

在管理器进程观察实例与租约变动。

<!-- api:InstancePoolEvent -->

类 · `from best_sandbox import InstancePoolEvent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/plugins.py#L76)

## 成员与类型

| [`InstancePoolEvent`](#instancepoolevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="instancepoolevent-instance-id" data-path="instance_id" href="#instancepoolevent-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 必填</small> | instance.open 记录的后端实例号。具体后端可能不提供。 |
| <a class="api-member" id="instancepoolevent-backend" data-path="backend" href="#instancepoolevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="instancepoolevent-action" data-path="action" href="#instancepoolevent-action"><code>action</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 分配 allocate、租用 acquire、续期 renew、释放 release、退役 retire 或清理失败 cleanup_failed。 |
| <a class="api-member" id="instancepoolevent-leases" data-path="leases" href="#instancepoolevent-leases"><code>leases</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 必填</small> | 事件发生时该实例上持有的租约数量。 |
| <a class="api-member" id="instancepoolevent-op" data-path="op" href="#instancepoolevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'instance.pool'&#93;</code><br><small>只读 · 固定 · 值 `'instance.pool'`</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class InstancePoolEvent:
    """Lease or provider lifecycle observation from the manager process."""
    instance_id: str | None
    backend: str
    action: str
    leases: int
    op: Literal['instance.pool'] = field(init=False, default='instance.pool')
```

<!-- /api -->
