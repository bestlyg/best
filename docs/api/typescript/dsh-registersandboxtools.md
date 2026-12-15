---
title: dsh.registerSandboxTools · TypeScript API
pageClass: api-reference api-detail
---

# dsh.registerSandboxTools {#dsh-registersandboxtools}

[TypeScript API](../typescript) · [DeepSeek Harness](../typescript#deepseek-harness)

在现有上下文中注册会话工具，返回手动卸载函数。中途注册失败时撤销本次已经完成的注册。

<!-- api:dsh.registerSandboxTools -->

函数 · `import { registerSandboxTools } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L30)

## 参数与返回值

| [`dsh.registerSandboxTools`](#dsh-registersandboxtools) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-registersandboxtools-ctx" data-path="ctx" href="#dsh-registersandboxtools-ctx"><code>ctx</code></a><br><code class="api-type">{ tools: Pick&lt;ToolsService, "register"&gt;; }</code><br><small>参数 · 必填</small> | 当前 DSH 注册作用域，要能访问工具服务。 |
| <a class="api-member" id="dsh-registersandboxtools-ctx-tools" data-path="ctx.tools" href="#dsh-registersandboxtools-ctx-tools"><code>ctx.<wbr>tools</code></a><br><code class="api-type">Pick&lt;ToolsService, "register"&gt;</code><br><small>字段 · 必填</small> | 只需要 ToolsService 的 register 方法，每次注册会返回对应的卸载函数。 |
| <a class="api-member" id="dsh-registersandboxtools-session" data-path="session" href="#dsh-registersandboxtools-session"><code>session</code></a><br><code class="api-type"><a href="./runner.html">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="dsh-registersandboxtools-options" data-path="options" href="#dsh-registersandboxtools-options"><code>options</code></a><br><code class="api-type"><a href="./tooloptions.html">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="dsh-registersandboxtools-return" data-path="return" href="#dsh-registersandboxtools-return"><code>返回值</code></a><br><code class="api-type">() =&gt; void</code><br><small>返回</small> | 返回统一卸载函数。若其中一次注册失败，会撤销本次已经完成的注册。 |
| <a class="api-member" id="dsh-registersandboxtools-return-return" data-path="return.return" href="#dsh-registersandboxtools-return-return"><code>返回值.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 按注册的逆序卸载本批工具，不关闭调用方的会话。 |

## 定义与源码注释

```ts
/** Register in the caller's DSH scope and release all registered tools together. */
export declare function registerSandboxTools(
  ctx: {
    tools: Pick<ToolsService, "register">;
  },
  session: Runner,
  options?: ToolOptions,
): () => void;
```

<!-- /api -->
