---
title: NodeRuntime · Python API
pageClass: api-reference api-detail
---

# NodeRuntime {#noderuntime}

[Python API](../python) · [脚本运行时](../python#脚本运行时) · [TypeScript 的 `NodeRuntime`](../typescript/noderuntime)

使用 `NodeRuntime("ts")` 选择 TypeScript，`NodeRuntime()` 保留 JavaScript 模式。两者都使用 [Node.js ES 模块](../../concepts/execution#导入挂载的模块)，支持顶层 `await`。可直接在 `runtimes` 列表中写 `"ts"` 或 `"js"`。

<!-- api:NodeRuntime -->

类 · `from best_sandbox import NodeRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L23)

## 成员与类型

| [`NodeRuntime`](#noderuntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="noderuntime-kind" data-path="kind" href="#noderuntime-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'js', 'ts'&#93;</code><br><small>只读 · 字段 · 默认 `'js'`</small> | 用 ts 启用原生类型擦除，用 js 执行普通 JavaScript。为兼容已有的显式配置，单独构造 NodeRuntime() 默认取 js。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class NodeRuntime:
    """Select Node.js ES modules. Use 'ts' for type stripping or 'js' for plain JavaScript."""
    kind: Literal['js', 'ts'] = 'js'
```

<!-- /api -->
