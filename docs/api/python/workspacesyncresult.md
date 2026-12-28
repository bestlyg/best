---
title: WorkspaceSyncResult · Python API
pageClass: api-reference api-detail
---

# WorkspaceSyncResult {#workspacesyncresult}

[Python API](../python) · [TypeScript 的 `WorkspaceSyncResult`](../typescript/workspacesyncresult)

从会话读取最近一次同步状态。手动提交、冲突和部分写入应结合待处理路径判断。实时卷与直挂目录的即时修改不在报告内。

<!-- api:WorkspaceSyncResult -->

类 · `from best_sandbox import WorkspaceSyncResult` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/models.py#L238)

## 成员与类型

| [`WorkspaceSyncResult`](#workspacesyncresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacesyncresult-status" data-path="status" href="#workspacesyncresult-status"><code>status</code></a><br><code class="api-type">Literal&#91;'pending', 'committed', 'discarded', 'failed', 'skipped'&#93;</code><br><small>只读 · 字段 · 必填</small> | 暂存待提交、已提交、已丢弃、提交失败或执行策略跳过。 |
| <a class="api-member" id="workspacesyncresult-written" data-path="written" href="#workspacesyncresult-written"><code>written</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 已创建或写入的逻辑路径，包含目录。 |
| <a class="api-member" id="workspacesyncresult-deleted" data-path="deleted" href="#workspacesyncresult-deleted"><code>deleted</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 已移除的逻辑路径，包含目录。 |
| <a class="api-member" id="workspacesyncresult-pending" data-path="pending" href="#workspacesyncresult-pending"><code>pending</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 已经识别但尚未全部应用的变更路径。失败时可能仅有部分信息。 |
| <a class="api-member" id="workspacesyncresult-conflicts" data-path="conflicts" href="#workspacesyncresult-conflicts"><code>conflicts</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 出现版本不一致或别名冲突的逻辑路径。 |
| <a class="api-member" id="workspacesyncresult-sent-bytes" data-path="sent_bytes" href="#workspacesyncresult-sent-bytes"><code>sent_bytes</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0`</small> | 增量工作区实际发出的正文大小，其他模式为零。 |
| <a class="api-member" id="workspacesyncresult-received-bytes" data-path="received_bytes" href="#workspacesyncresult-received-bytes"><code>received_bytes</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 默认 `0`</small> | 增量工作区实际接收的正文大小，其他模式为零。 |
| <a class="api-member" id="workspacesyncresult-unknown" data-path="unknown" href="#workspacesyncresult-unknown"><code>unknown</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 底层结果无法通过当前状态核对的路径。再次提交会停止，还需由宿主复核。 |
| <a class="api-member" id="workspacesyncresult-complete" data-path="complete" href="#workspacesyncresult-complete"><code>complete</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性</small> | 仅当已接受的暂存修改全部写回时为真。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class WorkspaceSyncResult:
    """Last staged publication. Paths are logical, counts exclude live and bind writes."""
    status: Literal['pending', 'committed', 'discarded', 'failed', 'skipped']
    written: tuple[str, ...] = ()
    deleted: tuple[str, ...] = ()
    pending: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()
    sent_bytes: int = 0
    received_bytes: int = 0
    unknown: tuple[str, ...] = ()

    @property
    def complete(self) -> bool: ...
```

<!-- /api -->
