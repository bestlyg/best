---
title: RuntimeKind · TypeScript API
pageClass: api-reference api-detail
---

# RuntimeKind {#runtimekind}

[TypeScript API](../typescript) · [脚本运行时](../typescript#脚本运行时)

统一执行入口 `session.run(kind, code, options)` 接受的语言标识，也是 `session.runtimes` 中的元素类型。Node 默认启用 `bash` 和 [`ts`](../../concepts/execution#typescript)，`python` 和 [`js`](../../concepts/execution#javascript) 按需开启。

<!-- api:RuntimeKind -->

类型 · `import type { RuntimeKind } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L16)

## 成员与类型

| [`RuntimeKind`](#runtimekind) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="runtimekind-value" data-path="value" href="#runtimekind-value"><code>RuntimeKind</code></a><br><code class="api-type">(<a href="./bashruntime.html">BashRuntime</a> &#124; <a href="./pythonruntime.html">PythonRuntime</a> &#124; <a href="./noderuntime.html">NodeRuntime</a>)&#91;"kind"&#93;</code><br><small>类型</small> | 可用于 run 的入口标识。它们来自内置运行时对象的 kind 字段。 |
| <a class="api-member" id="runtimekind-bash" data-path="bash" href="#runtimekind-bash"><code>bash</code></a><br><code class="api-type">"bash"</code><br><small>取值 · 来自 [BashRuntime](./bashruntime)</small> | 非交互式 Bash 脚本，内联执行使用协议 1，文件执行使用协议 4。 |
| <a class="api-member" id="runtimekind-python" data-path="python" href="#runtimekind-python"><code>python</code></a><br><code class="api-type">"python"</code><br><small>取值 · 来自 [PythonRuntime](./pythonruntime)</small> | 隔离模式下的 Python 3 脚本，内联执行使用协议 1，文件执行使用协议 4。 |
| <a class="api-member" id="runtimekind-js" data-path="js" href="#runtimekind-js"><code>js</code></a><br><code class="api-type">"js"</code><br><small>取值 · 来自 [NodeRuntime](./noderuntime)</small> | Node.js JavaScript，内联执行使用协议 2，文件执行使用协议 4，需要显式启用。 |
| <a class="api-member" id="runtimekind-ts" data-path="ts" href="#runtimekind-ts"><code>ts</code></a><br><code class="api-type">"ts"</code><br><small>取值 · 来自 [NodeRuntime](./noderuntime)</small> | Node.js 原生 TypeScript 模块，内联执行使用协议 3，文件执行使用协议 4。Node SDK 默认启用。 |

## 定义与源码注释

```ts
/** Built-in runtime identifiers accepted by session.run and trusted configuration. */
export type RuntimeKind = (
  BashRuntime | PythonRuntime | NodeRuntime
)["kind"];
```

<!-- /api -->
