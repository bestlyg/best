---
title: Runner · TypeScript API
pageClass: api-reference api-detail
---

# Runner {#runner}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

框架适配器从 `runtimes` 读取工具列表。默认使用 `bash` 和 `ts`，声明 `python` 或 `js` 时还需提供对应方法。

<!-- api:Runner -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/harness.mts#L3)

**方法索引**　[`bash`](#runner-bash) · [`python`](#runner-python) · [`ts`](#runner-ts) · [`js`](#runner-js)

## 成员与类型

| [`Runner`](#runner) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-runtimes" data-path="runtimes" href="#runner-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind.html">RuntimeKind</a>&#91;&#93;</code><br><small>只读 · 属性 · 可选 · 来自 [SandboxSession](./sandboxsession)</small> | 可执行的语言标识，顺序与工具注册顺序一致。 |
| <a class="api-member" id="runner-value" data-path="value" href="#runner-value"><code>Runner</code></a><br><code class="api-type">Pick&lt;<a href="./sandboxsession.html">SandboxSession</a>, "bash" &#124; "ts"&gt; &amp; Partial&lt;Pick&lt;<a href="./sandboxsession.html">SandboxSession</a>, "runtimes" &#124; "js" &#124; "python"&gt;&gt;</code><br><small>类型</small> | 框架适配器需要的会话子集。未提供 runtimes 时默认注册 Bash 与 TypeScript。启用 python 或 js 时还须实现相应方法。 |

## `bash`

| [`Runner`](#runner) · `bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-bash" data-path="bash" href="#runner-bash"><code>bash()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回 · 来自 [SandboxSession](./sandboxsession)</small> | 在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。 |
| <a class="api-member" id="runner-bash-code" data-path="bash.code" href="#runner-bash-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](./sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-bash-opts" data-path="bash.opts" href="#runner-bash-opts"><code>opts</code></a><br><code class="api-type"><a href="./runoptions.html">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](./sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `python`

| [`Runner`](#runner) · `python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-python" data-path="python" href="#runner-python"><code>python()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回 · 可选 · 来自 [SandboxSession](./sandboxsession)</small> | 在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。 |
| <a class="api-member" id="runner-python-code" data-path="python.code" href="#runner-python-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](./sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-python-opts" data-path="python.opts" href="#runner-python-opts"><code>opts</code></a><br><code class="api-type"><a href="./runoptions.html">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](./sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `ts`

| [`Runner`](#runner) · `ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-ts" data-path="ts" href="#runner-ts"><code>ts()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回 · 来自 [SandboxSession](./sandboxsession)</small> | 以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。 |
| <a class="api-member" id="runner-ts-code" data-path="ts.code" href="#runner-ts-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](./sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-ts-opts" data-path="ts.opts" href="#runner-ts-opts"><code>opts</code></a><br><code class="api-type"><a href="./runoptions.html">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](./sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `js`

| [`Runner`](#runner) · `js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runner-js" data-path="js" href="#runner-js"><code>js()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回 · 可选 · 来自 [SandboxSession](./sandboxsession)</small> | 按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。 |
| <a class="api-member" id="runner-js-code" data-path="js.code" href="#runner-js-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [SandboxSession](./sandboxsession)</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="runner-js-opts" data-path="js.opts" href="#runner-js-opts"><code>opts</code></a><br><code class="api-type"><a href="./runoptions.html">RunOptions</a></code><br><small>参数 · 可选 · 默认 `{}` · 来自 [SandboxSession](./sandboxsession)</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## 定义与源码注释

```ts
export type Runner = Pick<SandboxSession, "bash" | "ts"> &
  Partial<Pick<SandboxSession, "runtimes" | "js" | "python">>;
```

<!-- /api -->
