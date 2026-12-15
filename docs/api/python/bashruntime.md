---
title: BashRuntime · Python API
pageClass: api-reference api-detail
---

# BashRuntime {#bashruntime}

[Python API](../python) · [脚本运行时](../python#脚本运行时) · [TypeScript 的 `BashRuntime`](../typescript/bashruntime)

启用 `bash`，以非交互方式执行脚本。等价于在 `runtimes` 列表中写 `"bash"`。

<!-- api:BashRuntime -->

类 · `from best_sandbox import BashRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L9)

## 成员与类型

| [`BashRuntime`](#bashruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="bashruntime-kind" data-path="kind" href="#bashruntime-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'bash'&#93;</code><br><small>只读 · 固定 · 值 `'bash'`</small> | 固定为 bash，选择不加载 profile 和 rc 文件的 Bash 进程。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class BashRuntime:
    """Select non-interactive Bash without profile or rc files."""
    kind: Literal['bash'] = field(default='bash', init=False)
```

<!-- /api -->
