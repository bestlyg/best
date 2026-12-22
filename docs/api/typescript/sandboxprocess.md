---
title: SandboxProcess · TypeScript API
pageClass: api-reference api-detail
---

# SandboxProcess {#sandboxprocess}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话) · [Python 的 `SandboxProcess`](../python/sandboxprocess)

进程运行期间保持挂载和隔离策略。发送完输入后结束写入，持续消费输出，最后等待执行结果。

<!-- api:SandboxProcess -->

类型 · `import type { SandboxProcess } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/process.mts#L5)

## 成员与类型

| [`SandboxProcess`](#sandboxprocess) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxprocess-stdin" data-path="stdin" href="#sandboxprocess-stdin"><code>stdin</code></a><br><code class="api-type">Writable</code><br><small>字段 · 必填</small> | 二进制可写流，结束输入后可等待进程退出。 |
| <a class="api-member" id="sandboxprocess-stdout" data-path="stdout" href="#sandboxprocess-stdout"><code>stdout</code></a><br><code class="api-type">Readable</code><br><small>字段 · 必填</small> | 二进制可读流，必须持续消费以解除背压。 |
| <a class="api-member" id="sandboxprocess-result" data-path="result" href="#sandboxprocess-result"><code>result</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>字段 · 必填</small> | 等待执行结果和工作区回写。标准输出通过流单独读取。 |
| <a class="api-member" id="sandboxprocess-kill" data-path="kill" href="#sandboxprocess-kill"><code>kill</code></a><br><code class="api-type">() =&gt; void</code><br><small>字段 · 必填</small> | 请求取消执行。 |
| <a class="api-member" id="sandboxprocess-kill-return" data-path="kill.return" href="#sandboxprocess-kill-return"><code>kill.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 请求已发出，等待 result 确认结束。 |

## 定义与源码注释

```ts
/** A binary pipe for one isolated process. End stdin to request graceful shutdown. */
export type SandboxProcess = {
  stdin: Writable;
  stdout: Readable;
  result: Promise<SandboxResult>;
  kill: () => void;
};
```

<!-- /api -->
