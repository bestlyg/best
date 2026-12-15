---
title: langchain.sandboxMiddleware · TypeScript API
pageClass: api-reference api-detail
---

# langchain.sandboxMiddleware {#langchain-sandboxmiddleware}

[TypeScript API](../typescript) · [LangChain](../typescript#langchain)

按 `session.runtimes` 向 Agent 添加工具，并在需要时为本次请求补充工作区使用提示。中间件绑定已打开的会话，结束后由宿主关闭。

<!-- api:langchain.sandboxMiddleware -->

函数 · `import { sandboxMiddleware } from "best-sandbox/langchain"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/langchain.mts#L22)

## 参数与返回值

| [`langchain.sandboxMiddleware`](#langchain-sandboxmiddleware) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="langchain-sandboxmiddleware-session" data-path="session" href="#langchain-sandboxmiddleware-session"><code>session</code></a><br><code class="api-type"><a href="./runner.html">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="langchain-sandboxmiddleware-options" data-path="options" href="#langchain-sandboxmiddleware-options"><code>options</code></a><br><code class="api-type"><a href="./tooloptions.html">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="langchain-sandboxmiddleware-return" data-path="return" href="#langchain-sandboxmiddleware-return"><code>返回值</code></a><br><code class="api-type">AgentMiddleware&lt;…&gt;</code><br><small>返回</small> | 绑定工具的 LangChain 中间件。按请求追加工作区指引，原系统消息仍保留，会话由调用方关闭。 |

## 定义与源码注释

```ts
/**
 * Supply tools to a LangChain agent and extend its system message per request.
 * Scope the middleware to one agent and keep its caller-owned session open.
 */
export declare function sandboxMiddleware(
  session: Runner,
  options?: ToolOptions,
): import("langchain").AgentMiddleware<
  undefined,
  undefined,
  unknown,
  import("langchain").DynamicStructuredTool<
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
  >[],
  readonly []
>;
```

<!-- /api -->
