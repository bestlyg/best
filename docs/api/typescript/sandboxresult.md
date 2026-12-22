---
title: SandboxResult · TypeScript API
pageClass: api-reference api-detail
---

# SandboxResult {#sandboxresult}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话) · [Python 的 `SandboxResult`](../python/sandboxresult)

脚本结束后读取输出、退出码和调用 ID。用 `timedOut` 判断超时，用 `outputLimited` 判断输出超限。脚本可以自行选择退出码或打印相同错误文本，调用方应以标志为准。通信、结果校验或回写失败会抛出异常。

<!-- api:SandboxResult -->

类型 · `import type { SandboxResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L31)

## 成员与类型

| [`SandboxResult`](#sandboxresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxresult-stdout" data-path="stdout" href="#sandboxresult-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="sandboxresult-stderr" data-path="stderr" href="#sandboxresult-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 本次执行的标准错误文本。超时或输出超限时，内置后端返回固定诊断文本。 |
| <a class="api-member" id="sandboxresult-exitcode" data-path="exitCode" href="#sandboxresult-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填 · 来自 [CommandResult](./commandresult)</small> | 脚本退出状态。0 表示成功。结合超时和输出超限标志判断失败原因。 |
| <a class="api-member" id="sandboxresult-timedout" data-path="timedOut" href="#sandboxresult-timedout"><code>timedOut</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填</small> | 是否因超时结束，默认假。内置运行时超时返回 124，脚本主动退出 124 时该标记仍为假。 |
| <a class="api-member" id="sandboxresult-outputlimited" data-path="outputLimited" href="#sandboxresult-outputlimited"><code>outputLimited</code></a><br><code class="api-type">boolean</code><br><small>字段 · 必填</small> | 执行因输出超限而终止时为真，默认假。此时退出码非零，任何提交策略都不会发布此次暂存修改。 |
| <a class="api-member" id="sandboxresult-callid" data-path="callId" href="#sandboxresult-callid"><code>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 在该会话内唯一的调用 ID，可与 inspect 中的状态和执行事件对应。 |

## 定义与源码注释

```ts
/** Execution output with the call ID, timeout and output limit flags. */
export type SandboxResult = Omit<CommandResult, "file"> & {
  timedOut: boolean;
  outputLimited: boolean;
  callId: string;
};
```

<!-- /api -->
