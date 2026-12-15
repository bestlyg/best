---
title: PythonRuntime · TypeScript API
pageClass: api-reference api-detail
---

# PythonRuntime {#pythonruntime}

[TypeScript API](../typescript) · [脚本运行时](../typescript#脚本运行时) · [Python 的 `PythonRuntime`](../python/pythonruntime)

启用 `python`。每次调用启动独立的 Python 3 解释器。Node SDK 默认只启用 Bash 和 TypeScript，调用 `s.python` 前需显式加入 `"python"`。

<!-- api:PythonRuntime -->

类 · `import { PythonRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L6)

## 成员与类型

| [`PythonRuntime`](#pythonruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="pythonruntime-kind" data-path="kind" href="#pythonruntime-kind"><code>kind</code></a><br><code class="api-type">"python"</code><br><small>只读 · 属性</small> | 固定为 python，使用隔离模式启动 Python 3 解释器。 |

## 定义与源码注释

```ts
/** Select a fresh, isolated Python 3 interpreter. */
export declare class PythonRuntime {
  readonly kind = "python";
}
```

<!-- /api -->
