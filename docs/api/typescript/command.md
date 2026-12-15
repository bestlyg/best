---
title: Command · TypeScript API
pageClass: api-reference api-detail
---

# Command {#command}

[TypeScript API](../typescript) · [宿主接口](../typescript#宿主接口) · [Python 的 `Command`](../python/command)

在脚本中按名称调用[宿主命令](../../plugins/command)。处理器接收当前 Scope 与字符串参数列表，可返回文本或 `CommandResult`，也可以异步完成。命令使用宿主权限，处理器应检查参数与访问权。

<!-- api:Command -->

类 · `import { Command } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L51)

## 成员与类型

| [`Command`](#command) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-name" data-path="name" href="#command-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-handler" data-path="handler" href="#command-handler"><code>handler</code></a><br><code class="api-type">(scope: <a href="./sessionscope.html">SessionScope</a>, args: readonly string&#91;&#93;) =&gt; string &#124; <a href="./commandresult.html">CommandResult</a> &#124; Promise&lt;string &#124; <a href="./commandresult.html">CommandResult</a>&gt;</code><br><small>只读 · 属性</small> | 宿主回调。接收作用域和参数列表，可同步或异步返回字符串或 CommandResult。仅返回字符串时作为成功的标准输出。 |
| <a class="api-member" id="command-handler-scope" data-path="handler.scope" href="#command-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 调用方的受信上下文，包含单次执行合并后的环境变量。 |
| <a class="api-member" id="command-handler-args" data-path="handler.args" href="#command-handler-args"><code>handler.<wbr>args</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 脚本传入的参数，不含命令名。最多 256 项，单项长度上限 8192。宿主需要校验内容和访问权限。 |
| <a class="api-member" id="command-handler-return" data-path="handler.return" href="#command-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">string &#124; <a href="./commandresult.html">CommandResult</a> &#124; Promise&lt;string &#124; <a href="./commandresult.html">CommandResult</a>&gt;</code><br><small>返回</small> | 字符串会被转换为成功结果。需要报告错误时返回带退出码的 CommandResult。 |

## `constructor`

| [`Command`](#command) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-constructor" data-path="constructor" href="#command-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./command.html">Command</a></code><br><small>构造</small> | 将一个受信宿主回调注册为脚本可调用的命令。 |
| <a class="api-member" id="command-constructor-name" data-path="constructor.name" href="#command-constructor-name"><code>name</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-constructor-handler" data-path="constructor.handler" href="#command-constructor-handler"><code>handler</code></a><br><code class="api-type">(scope: <a href="./sessionscope.html">SessionScope</a>, args: readonly string&#91;&#93;) =&gt; string &#124; <a href="./commandresult.html">CommandResult</a> &#124; Promise&lt;string &#124; <a href="./commandresult.html">CommandResult</a>&gt;</code><br><small>参数 · 必填</small> | 宿主回调。接收作用域和参数列表，可同步或异步返回字符串或 CommandResult。仅返回字符串时作为成功的标准输出。 |
| <a class="api-member" id="command-constructor-handler-scope" data-path="constructor.handler.scope" href="#command-constructor-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 调用方的受信上下文，包含单次执行合并后的环境变量。 |
| <a class="api-member" id="command-constructor-handler-args" data-path="constructor.handler.args" href="#command-constructor-handler-args"><code>handler.<wbr>args</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 脚本传入的参数，不含命令名。最多 256 项，单项长度上限 8192。宿主需要校验内容和访问权限。 |
| <a class="api-member" id="command-constructor-handler-return" data-path="constructor.handler.return" href="#command-constructor-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">string &#124; <a href="./commandresult.html">CommandResult</a> &#124; Promise&lt;string &#124; <a href="./commandresult.html">CommandResult</a>&gt;</code><br><small>返回</small> | 字符串会被转换为成功结果。需要报告错误时返回带退出码的 CommandResult。 |

## 定义与源码注释

```ts
/** Expose a named host callback to scripts. Treat every argument as untrusted input. */
export declare class Command {
  readonly name: string;
  readonly handler: (
    scope: SessionScope,
    args: readonly string[],
  ) => string | CommandResult | Promise<string | CommandResult>;
  constructor(
    name: string,
    handler: (
      scope: SessionScope,
      args: readonly string[],
    ) => string | CommandResult | Promise<string | CommandResult>,
  );
}
```

<!-- /api -->
