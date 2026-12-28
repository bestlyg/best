---
title: WorkspaceSyncResult · TypeScript API
pageClass: api-reference api-detail
---

# WorkspaceSyncResult {#workspacesyncresult}

[TypeScript API](../typescript) · [Python 的 `WorkspaceSyncResult`](../python/workspacesyncresult)

从会话读取最近一次同步状态。手动提交、冲突和部分写入应结合待处理路径判断。实时卷与直挂目录的即时修改不在报告内。

<!-- api:WorkspaceSyncResult -->

接口 · `import type { WorkspaceSyncResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/staging.mts#L94)

## 成员与类型

| [`WorkspaceSyncResult`](#workspacesyncresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacesyncresult-status" data-path="status" href="#workspacesyncresult-status"><code>status</code></a><br><code class="api-type">"pending" &#124; "committed" &#124; "discarded" &#124; "failed" &#124; "skipped"</code><br><small>只读 · 字段 · 必填</small> | 暂存待提交、已提交、已丢弃、提交失败或执行策略跳过。 |
| <a class="api-member" id="workspacesyncresult-complete" data-path="complete" href="#workspacesyncresult-complete"><code>complete</code></a><br><code class="api-type">boolean</code><br><small>只读 · 字段 · 必填</small> | 仅当已接受的暂存修改全部写回时为真。 |
| <a class="api-member" id="workspacesyncresult-written" data-path="written" href="#workspacesyncresult-written"><code>written</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 字段 · 必填</small> | 已创建或写入的逻辑路径，包含目录。 |
| <a class="api-member" id="workspacesyncresult-deleted" data-path="deleted" href="#workspacesyncresult-deleted"><code>deleted</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 字段 · 必填</small> | 已移除的逻辑路径，包含目录。 |
| <a class="api-member" id="workspacesyncresult-pending" data-path="pending" href="#workspacesyncresult-pending"><code>pending</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 字段 · 必填</small> | 已经识别但尚未全部应用的变更路径。失败时可能仅有部分信息。 |
| <a class="api-member" id="workspacesyncresult-conflicts" data-path="conflicts" href="#workspacesyncresult-conflicts"><code>conflicts</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 字段 · 必填</small> | 出现版本不一致或别名冲突的逻辑路径。 |
| <a class="api-member" id="workspacesyncresult-unknown" data-path="unknown" href="#workspacesyncresult-unknown"><code>unknown</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 字段 · 必填</small> | 底层结果无法通过当前状态核对的路径。再次提交会停止，还需由宿主复核。 |
| <a class="api-member" id="workspacesyncresult-sentbytes" data-path="sentBytes" href="#workspacesyncresult-sentbytes"><code>sentBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 必填</small> | 增量工作区实际发出的正文大小，其他模式为零。 |
| <a class="api-member" id="workspacesyncresult-receivedbytes" data-path="receivedBytes" href="#workspacesyncresult-receivedbytes"><code>receivedBytes</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 必填</small> | 增量工作区实际接收的正文大小，其他模式为零。 |

## 定义与源码注释

```ts
/** Last staged publication. All paths are logical and exclude live and bind writes. */
export interface WorkspaceSyncResult {
  readonly status:
    "pending" | "committed" | "discarded" | "failed" | "skipped";
  readonly complete: boolean;
  readonly written: readonly string[];
  readonly deleted: readonly string[];
  readonly pending: readonly string[];
  readonly conflicts: readonly string[];
  readonly unknown: readonly string[];
  readonly sentBytes: number;
  readonly receivedBytes: number;
}
```

<!-- /api -->
