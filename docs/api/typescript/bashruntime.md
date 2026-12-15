---
title: BashRuntime · TypeScript API
pageClass: api-reference api-detail
---

# BashRuntime {#bashruntime}

[TypeScript API](../typescript) · [脚本运行时](../typescript#脚本运行时) · [Python 的 `BashRuntime`](../python/bashruntime)

启用 `bash`，以非交互方式执行脚本。等价于在 `runtimes` 列表中写 `"bash"`。

<!-- api:BashRuntime -->

类 · `import { BashRuntime } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/runtimes.mts#L2)

## 成员与类型

| [`BashRuntime`](#bashruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="bashruntime-kind" data-path="kind" href="#bashruntime-kind"><code>kind</code></a><br><code class="api-type">"bash"</code><br><small>只读 · 属性</small> | 固定为 bash，选择不加载 profile 和 rc 文件的 Bash 进程。 |

## 定义与源码注释

```ts
/** Select non-interactive Bash without profile or rc files. */
export declare class BashRuntime {
  readonly kind = "bash";
}
```

<!-- /api -->
