---
title: RuntimeExecutor · TypeScript API
pageClass: api-reference api-detail
---

# RuntimeExecutor {#runtimeexecutor}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话) · [Python 的 `RuntimeExecutor`](../python/runtimeexecutor)

用 [session.bindRuntime](./sandboxsession#sandboxsession-bindruntime) 取得异步执行函数。宿主绑定语言和资源上限，应用的 `bash(command)` 工具把 `command` 传给它，并把 [SandboxResult](./sandboxresult) 转回工具原有的格式。会话关闭后调用会报错。详见[已有工具接入](../../harness)。

<!-- api:RuntimeExecutor -->

类型 · `import type { RuntimeExecutor } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/session.mts#L52)

## 成员与类型

| [`RuntimeExecutor`](#runtimeexecutor) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runtimeexecutor-code" data-path="code" href="#runtimeexecutor-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 应用从原工具参数中提取的非空脚本文本，例如 bash 的 command。 |
| <a class="api-member" id="runtimeexecutor-context" data-path="context" href="#runtimeexecutor-context"><code>context</code></a><br><code class="api-type">{ callId?: string; signal?: AbortSignal; }</code><br><small>参数 · 可选</small> | 宿主可选的调用上下文，只转发调用编号和取消信号。 |
| <a class="api-member" id="runtimeexecutor-context-callid" data-path="context.callId" href="#runtimeexecutor-context-callid"><code>context.<wbr>callId</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 宿主提供的调用编号，在同一个会话中必须唯一。省略时由 SDK 生成。 |
| <a class="api-member" id="runtimeexecutor-context-signal" data-path="context.signal" href="#runtimeexecutor-context-signal"><code>context.<wbr>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>字段 · 可选</small> | 可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。 |
| <a class="api-member" id="runtimeexecutor-return" data-path="return" href="#runtimeexecutor-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult">SandboxResult</a>&gt;</code><br><small>返回</small> | 沙箱的完整执行结果。工具自行决定如何处理退出码以及返回给模型的内容。 |

## 定义与源码注释

```ts
/** A session-bound callback. The application controls its tool name, schema and output. */
export type RuntimeExecutor = (
  code: string,
  context?: {
    callId?: string;
    signal?: AbortSignal;
  },
) => Promise<SandboxResult>;
```

<!-- /api -->
