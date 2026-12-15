---
title: ExecutionEndEvent · Python API
pageClass: api-reference api-detail
---

# ExecutionEndEvent {#executionendevent}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `ExecutionEndEvent`](../typescript/executionendevent)

终态事件包含最终状态和总耗时。执行超时只计算轮到本次调用后的时间。对比[执行和排队耗时](../../plugins/events)。

<!-- api:ExecutionEndEvent -->

类 · `from best_sandbox import ExecutionEndEvent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/plugins.py#L53)

## 成员与类型

| [`ExecutionEndEvent`](#executionendevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionendevent-sandbox-id" data-path="sandbox_id" href="#executionendevent-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="executionendevent-backend" data-path="backend" href="#executionendevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="executionendevent-call-id" data-path="call_id" href="#executionendevent-call-id"><code>call_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | execution.start 和 execution.end 中用于关联同一次执行的编号。 |
| <a class="api-member" id="executionendevent-status" data-path="status" href="#executionendevent-status"><code>status</code></a><br><code class="api-type">Literal&#91;'succeeded', 'failed', 'timed_out', 'cancelled'&#93;</code><br><small>只读 · 字段 · 必填</small> | execution.end 中的最终状态，可取 succeeded、failed、cancelled 或 timed_out。 |
| <a class="api-member" id="executionendevent-elapsed-ms" data-path="elapsed_ms" href="#executionendevent-elapsed-ms"><code>elapsed_ms</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 必填</small> | 从提交到结束的毫秒数，包含启动钩子和排队耗时，不含结束钩子。 |
| <a class="api-member" id="executionendevent-op" data-path="op" href="#executionendevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'execution.end'&#93;</code><br><small>只读 · 固定 · 值 `'execution.end'`</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class ExecutionEndEvent:
    """Final status and elapsed milliseconds since submission, including queue time."""
    sandbox_id: str
    backend: str
    call_id: str
    status: Literal['succeeded', 'failed', 'timed_out', 'cancelled']
    elapsed_ms: int
    op: Literal['execution.end'] = field(init=False, default='execution.end')
```

<!-- /api -->
