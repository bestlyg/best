---
title: SyncResult · TypeScript API
pageClass: api-reference api-detail
---

# SyncResult {#syncresult}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `SyncResult`](../python/syncresult)

[同步适配器](../../backend/sync)只需返回发生变化的文件和显式删除的路径。提交时机沿用会话的工作区策略。

<!-- api:SyncResult -->

类型 · `import type { SyncResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/sync.mts#L28)

## 成员与类型

| [`SyncResult`](#syncresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncresult-exitcode" data-path="exitCode" href="#syncresult-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 退出状态。0 表示成功。宿主命令输入错误为 2，处理器或输出错误为 1。脚本也可自行指定退出码。 |
| <a class="api-member" id="syncresult-stdout" data-path="stdout" href="#syncresult-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="syncresult-stderr" data-path="stderr" href="#syncresult-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 标准错误文本。命令失败时 SDK 仅给出固定提示，避免泄露宿主异常或校验详情。 |
| <a class="api-member" id="syncresult-timedout" data-path="timedOut" href="#syncresult-timedout"><code>timedOut</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 仅在服务确认任务已超时并终止后设为真，退出码须为 124。 |
| <a class="api-member" id="syncresult-files" data-path="files" href="#syncresult-files"><code>files</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, Uint8Array &#124; null&gt;&gt;</code><br><small>字段 · 可选</small> | 仅返回新建或更新的逻辑绝对路径。文件用原始字节，目录用 None 或 null。未返回的路径保持不变。 |
| <a class="api-member" id="syncresult-removed" data-path="removed" href="#syncresult-removed"><code>removed</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 明确删除的逻辑绝对路径列表。删除目录须包含子项，不能与 files 重复。 |

## 定义与源码注释

```ts
/** Return only changed files and explicit deletions. Omitted paths stay intact. */
export type SyncResult = {
  exitCode: number;
  stdout?: string;
  stderr?: string;
  timedOut?: boolean;
  files?: Readonly<Record<string, Uint8Array | null>>;
  removed?: readonly string[];
};
```

<!-- /api -->
