---
title: ExecutionStartEvent · Python API
pageClass: api-reference api-detail
---

# ExecutionStartEvent {#executionstartevent}

[Python API](../python) · [生命周期插件](../python#生命周期插件) · [TypeScript 的 `ExecutionStartEvent`](../typescript/executionstartevent)

脚本进入执行队列时发送。可用会话标识和调用编号关联 [ExecutionEndEvent](./executionendevent)。事件不包含脚本正文和环境变量。

<!-- api:ExecutionStartEvent -->

类 · `from best_sandbox import ExecutionStartEvent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/plugins.py#L42)

## 成员与类型

| [`ExecutionStartEvent`](#executionstartevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executionstartevent-sandbox-id" data-path="sandbox_id" href="#executionstartevent-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="executionstartevent-backend" data-path="backend" href="#executionstartevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="executionstartevent-call-id" data-path="call_id" href="#executionstartevent-call-id"><code>call_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | execution.start 和 execution.end 中用于关联同一次执行的编号。 |
| <a class="api-member" id="executionstartevent-kind" data-path="kind" href="#executionstartevent-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'bash', 'python', 'js', 'ts'&#93;</code><br><small>只读 · 字段 · 必填</small> | execution.start 中要运行的语言名称。 |
| <a class="api-member" id="executionstartevent-op" data-path="op" href="#executionstartevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'execution.start'&#93;</code><br><small>只读 · 固定 · 值 `'execution.start'`</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class ExecutionStartEvent:
    """An enabled execution has entered the queue. Script contents are excluded."""
    sandbox_id: str
    backend: str
    call_id: str
    kind: Literal['bash', 'python', 'js', 'ts']
    op: Literal['execution.start'] = field(init=False, default='execution.start')
```

<!-- /api -->
