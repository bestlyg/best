---
title: piagent.sandboxTools · TypeScript API
pageClass: api-reference api-detail
---

# piagent.sandboxTools {#piagent-sandboxtools}

[TypeScript API](../typescript) · [Pi Agent](../typescript#pi-agent) · [Python 的 `piagent.sandbox_tools`](../python/piagent-sandbox-tools)

返回顺序执行的 Pi 工具。读取 `details` 获取结果，非零退出检查 `isError`。输入定义见 [parameters](./parameters)。

<!-- api:piagent.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/piagent"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/piagent.mts#L8)

## 参数与返回值

| [`piagent.sandboxTools`](#piagent-sandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="piagent-sandboxtools-session" data-path="session" href="#piagent-sandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="./runner.html">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="piagent-sandboxtools-options" data-path="options" href="#piagent-sandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="./tooloptions.html">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="piagent-sandboxtools-return" data-path="return" href="#piagent-sandboxtools-return"><code>返回值</code></a><br><code class="api-type">AgentTool&lt;typeof parameters, <a href="./sandboxresult.html">SandboxResult</a>&gt;&#91;&#93;</code><br><small>返回</small> | 按语言返回 Pi 工具。输入只有 code，成功时 content 包含 JSON 文本，details 保存结构化执行结果。 |
| <a class="api-member" id="piagent-sandboxtools-return-parameters-code" data-path="return.parameters.code" href="#piagent-sandboxtools-return-parameters-code"><code>返回项.<wbr>parameters.<wbr>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## 定义与源码注释

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): AgentTool<typeof parameters, SandboxResult>[];
```

<!-- /api -->
