---
title: SandboxResult · TypeScript API
pageClass: api-reference api-detail
---

# SandboxResult {#sandboxresult}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话) · [Python 的 `SandboxResult`](../python/sandboxresult)

在 [CommandResult](./commandresult) 的三个必填字段上增加超时标志和调用 ID。脚本退出非零时仍可能正常返回，通信或回写错误会拒绝 Promise。

<!-- api:SandboxResult -->

类型 · `import type { SandboxResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L30)

## 成员与类型

| [`SandboxResult`](#sandboxresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxresult-stdout" data-path="stdout" href="#sandboxresult-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="sandboxresult-stderr" data-path="stderr" href="#sandboxresult-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 本次执行的标准错误文本。无错误输出时为空字符串。 |
| <a class="api-member" id="sandboxresult-exitcode" data-path="exitCode" href="#sandboxresult-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 执行退出状态。0 表示成功，非零值应结合 stderr 和 timedOut 处理。 |
| <a class="api-member" id="sandboxresult-timedout" data-path="timedOut" href="#sandboxresult-timedout"><code>timedOut</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填</small> | 是否因超时结束，默认假。内置运行时超时返回 124，脚本主动退出 124 时该标记仍为假。 |
| <a class="api-member" id="sandboxresult-callid" data-path="callId" href="#sandboxresult-callid"><code>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。 |

## 定义与源码注释

```ts
/** Execution output with the session-local call ID and a separate timeout flag. */
export type SandboxResult = Omit<CommandResult, "file"> & {
  timedOut: boolean;
  callId: string;
};
```

<!-- /api -->
