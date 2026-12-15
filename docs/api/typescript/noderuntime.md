---
title: NodeRuntime · TypeScript API
pageClass: api-reference api-detail
---

# NodeRuntime {#noderuntime}

[TypeScript API](../typescript) · [脚本运行时](../typescript#脚本运行时) · [Python 的 `NodeRuntime`](../python/noderuntime)

使用 `NodeRuntime("ts")` 选择 TypeScript，`NodeRuntime()` 保留 JavaScript 模式。两者都使用 [Node.js ES 模块](../../concepts/execution#导入挂载的模块)，支持顶层 `await`。可直接在 `runtimes` 列表中写 `"ts"` 或 `"js"`。

<!-- api:NodeRuntime -->

类 · `import { NodeRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L10)

## 成员与类型

| [`NodeRuntime`](#noderuntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="noderuntime-kind" data-path="kind" href="#noderuntime-kind"><code>kind</code></a><br><code class="api-type">"js" &#124; "ts"</code><br><small>只读 · 属性</small> | 用 ts 启用原生类型擦除，用 js 执行普通 JavaScript。为兼容已有的显式配置，单独构造 NodeRuntime() 默认取 js。 |

## `constructor`

| [`NodeRuntime`](#noderuntime) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="noderuntime-constructor" data-path="constructor" href="#noderuntime-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./noderuntime.html">NodeRuntime</a></code><br><small>构造</small> | 选择 Node.js 的 ES 模块解析模式。 |
| <a class="api-member" id="noderuntime-constructor-kind" data-path="constructor.kind" href="#noderuntime-constructor-kind"><code>kind</code></a><br><code class="api-type">"js" &#124; "ts"</code><br><small>参数 · 可选 · 默认 `"js"`</small> | 可选 ts 或 js。ts 支持可擦除的 TypeScript 类型，js 使用纯 JavaScript 解析。 |

## 定义与源码注释

```ts
/** Run an ES module using Node's type stripping ("ts") or plain JavaScript ("js"). */
export declare class NodeRuntime {
  readonly kind: "js" | "ts";
  constructor(kind?: "js" | "ts");
}
```

<!-- /api -->
