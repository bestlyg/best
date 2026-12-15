---
title: dsh.sandboxPlugin · TypeScript API
pageClass: api-reference api-detail
---

# dsh.sandboxPlugin {#dsh-sandboxplugin}

[TypeScript API](../typescript) · [DeepSeek Harness](../typescript#deepseek-harness)

生成可传给 `ctx.plugin` 的插件。加载后通过 DSH 工具服务注册，卸载插件时一并释放。

<!-- api:dsh.sandboxPlugin -->

函数 · `import { sandboxPlugin } from "best-sandbox/dsh"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/dsh.mts#L53)

## 参数与返回值

| [`dsh.sandboxPlugin`](#dsh-sandboxplugin) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="dsh-sandboxplugin-session" data-path="session" href="#dsh-sandboxplugin-session"><code>session</code></a><br><code class="api-type"><a href="./runner.html">Runner</a></code><br><small>参数 · 必填</small> | 已经打开的会话。按已启用的语言依次创建工具，调用方需保持会话存活至本轮 Agent 结束。 |
| <a class="api-member" id="dsh-sandboxplugin-options" data-path="options" href="#dsh-sandboxplugin-options"><code>options</code></a><br><code class="api-type"><a href="./tooloptions.html">ToolOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可选的宿主预算。省略时超时为 30 秒，输出上限为 64 KiB。 |
| <a class="api-member" id="dsh-sandboxplugin-return" data-path="return" href="#dsh-sandboxplugin-return"><code>返回值</code></a><br><code class="api-type">{ name: string; inject: string&#91;&#93;; apply(ctx: { tools: Pick&lt;ToolsService, "register"&gt;; }): void; }</code><br><small>返回</small> | 可传给 ctx.plugin 的插件对象。工具随 DSH 插件作用域卸载。 |
| <a class="api-member" id="dsh-sandboxplugin-return-name" data-path="return.name" href="#dsh-sandboxplugin-return-name"><code>返回值.<wbr>name</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 固定插件名 best-sandbox。 |
| <a class="api-member" id="dsh-sandboxplugin-return-inject" data-path="return.inject" href="#dsh-sandboxplugin-return-inject"><code>返回值.<wbr>inject</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 声明对 tools 服务的依赖。 |
| <a class="api-member" id="dsh-sandboxplugin-return-apply" data-path="return.apply" href="#dsh-sandboxplugin-return-apply"><code>返回值.<wbr>apply()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 插件挂载时注册当前会话的工具，清理由 DSH 管理。 |
| <a class="api-member" id="dsh-sandboxplugin-return-apply-ctx" data-path="return.apply.ctx" href="#dsh-sandboxplugin-return-apply-ctx"><code>返回值.<wbr>apply.<wbr>ctx</code></a><br><code class="api-type">{ tools: Pick&lt;ToolsService, "register"&gt;; }</code><br><small>参数 · 必填</small> | 当前 DSH 注册作用域，要能访问工具服务。 |
| <a class="api-member" id="dsh-sandboxplugin-return-apply-ctx-tools" data-path="return.apply.ctx.tools" href="#dsh-sandboxplugin-return-apply-ctx-tools"><code>返回值.<wbr>apply.<wbr>ctx.<wbr>tools</code></a><br><code class="api-type">Pick&lt;ToolsService, "register"&gt;</code><br><small>字段 · 必填</small> | 只需要 ToolsService 的 register 方法，每次注册会返回对应的卸载函数。 |

## 定义与源码注释

```ts
/**
 * Mount with ctx.plugin(sandboxPlugin(session)). DSH binds the registrations
 * to the plugin fiber and disposes them when the plugin is unloaded.
 */
export declare function sandboxPlugin(
  session: Runner,
  options?: ToolOptions,
): {
  name: string;
  inject: string[];
  apply(ctx: { tools: Pick<ToolsService, "register"> }): void;
};
```

<!-- /api -->
