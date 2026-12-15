---
title: langchain.sandboxTools · TypeScript API
pageClass: api-reference api-detail
---

# langchain.sandboxTools {#langchain-sandboxtools}

[TypeScript API](../typescript) · [LangChain](../typescript#langchain) · [Python 的 `langchain.sandbox_tools`](../python/langchain-sandbox-tools)

为每个启用的运行时生成 LangChain 工具。输入为含一个非空 `code` 字段的对象，返回结果为 JSON 文本。

<!-- api:langchain.sandboxTools -->

函数 · `import { sandboxTools } from "best-sandbox/langchain"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/langchain.mts#L7)

## 参数与返回值

| [`langchain.sandboxTools`](#langchain-sandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxtools-session" data-path="session" href="#langchain-sandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="./runner.html">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandboxtools-options" data-path="options" href="#langchain-sandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="./tooloptions.html">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="langchain-sandboxtools-return" data-path="return" href="#langchain-sandboxtools-return"><code>返回值</code></a><br><code class="api-type">DynamicStructuredTool&lt;…&gt;&#91;&#93;</code><br><small>返回</small> | 按语言返回绑定到会话的 LangChain 工具。模型提交 code，调用结果为含执行状态的 JSON 文本。 |
| <a class="api-member" id="langchain-sandboxtools-return-parameters-code" data-path="return.parameters.code" href="#langchain-sandboxtools-return-parameters-code"><code>返回项.<wbr>parameters.<wbr>code</code></a><br><code class="api-type">string</code><br><small>字段 · 必填 · 调用约定</small> | 模型提供的非空白源码字符串，是唯一需要模型填写的参数。 |

## 定义与源码注释

```ts
/** Bind the enabled runtime tools to an existing session. Keep it open for the entire agent run. */
export declare function sandboxTools(
  session: Runner,
  options?: ToolOptions,
): import("langchain").DynamicStructuredTool<
  z.ZodObject<
    {
      code: z.ZodString;
    },
    z.core.$strict
  >,
  {
    code: string;
  },
  {
    code: string;
  },
  string,
  unknown,
  string
>[];
```

<!-- /api -->
