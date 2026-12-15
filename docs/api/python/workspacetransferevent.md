---
title: WorkspaceTransferEvent · Python API
pageClass: api-reference api-detail
---

# WorkspaceTransferEvent {#workspacetransferevent}

[Python API](../python)

观察增量工作区发送和接收的原始字节数。

<!-- api:WorkspaceTransferEvent -->

类 · `from best_sandbox import WorkspaceTransferEvent` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/plugins.py#L65)

## 成员与类型

| [`WorkspaceTransferEvent`](#workspacetransferevent) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacetransferevent-sandbox-id" data-path="sandbox_id" href="#workspacetransferevent-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="workspacetransferevent-backend" data-path="backend" href="#workspacetransferevent-backend"><code>backend</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 发出事件的会话所用后端名称。 |
| <a class="api-member" id="workspacetransferevent-sent-bytes" data-path="sent_bytes" href="#workspacetransferevent-sent-bytes"><code>sent_bytes</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 必填</small> | 从 SDK 向 Runner 发送的文件正文总字节数。 |
| <a class="api-member" id="workspacetransferevent-received-bytes" data-path="received_bytes" href="#workspacetransferevent-received-bytes"><code>received_bytes</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 必填</small> | 从 Runner 收回的变化文件正文总字节数。 |
| <a class="api-member" id="workspacetransferevent-op" data-path="op" href="#workspacetransferevent-op"><code>op</code></a><br><code class="api-type">Literal&#91;'workspace.transfer'&#93;</code><br><small>只读 · 固定 · 值 `'workspace.transfer'`</small> | 事件名称，可取 session.open、instance.open、execution.start、execution.end 或 session.close。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class WorkspaceTransferEvent:
    """Raw incremental file bytes transferred for one completed Runner request."""
    sandbox_id: str
    backend: str
    sent_bytes: int
    received_bytes: int
    op: Literal['workspace.transfer'] = field(init=False, default='workspace.transfer')
```

<!-- /api -->
