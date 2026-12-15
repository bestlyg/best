---
title: dsh.sandboxTools · TypeScript API
pageClass: api-reference api-detail
---

# dsh.sandboxTools {#dsh-sandboxtools}

[TypeScript API](../typescript) · [DeepSeek Harness](../typescript#deepseek-harness)

返回 DSH 工具定义数组，适合只选择其中一个工具或自行管理注册。传递框架调用 ID 和取消信号。

<!-- api:dsh.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L9)

## 参数与返回值

| [`dsh.sandboxTools`](#dsh-sandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-sandboxtools-session" data-path="session" href="#dsh-sandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="./runner.html">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="dsh-sandboxtools-options" data-path="options" href="#dsh-sandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="./tooloptions.html">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="dsh-sandboxtools-return" data-path="return" href="#dsh-sandboxtools-return"><code>返回值</code></a><br><code class="api-type">ToolDefinition&#91;&#93;</code><br><small>返回</small> | DSH 工具定义数组。每项只接收 code，执行时沿用框架的信号和调用 ID，返回 JSON 文本。 |
| <a class="api-member" id="dsh-sandboxtools-return-parameters-code" data-path="return.parameters.code" href="#dsh-sandboxtools-return-parameters-code"><code>返回项.<wbr>parameters.<wbr>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## 定义与源码注释

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): ToolDefinition[];
```

<!-- /api -->
