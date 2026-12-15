---
title: PythonRuntime · Python API
pageClass: api-reference api-detail
---

# PythonRuntime {#pythonruntime}

[Python API](../python) · [脚本运行时](../python#脚本运行时) · [TypeScript 的 `PythonRuntime`](../typescript/pythonruntime)

启用 `python`。每次调用启动独立的 Python 3 解释器。默认与 Bash 一同启用。

<!-- api:PythonRuntime -->

类 · `from best_sandbox import PythonRuntime` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/runtimes.py#L16)

## 成员与类型

| [`PythonRuntime`](#pythonruntime) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="pythonruntime-kind" data-path="kind" href="#pythonruntime-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'python'&#93;</code><br><small>只读 · 固定 · 值 `'python'`</small> | 固定为 python，使用隔离模式启动 Python 3 解释器。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class PythonRuntime:
    """Select a fresh, isolated Python 3 interpreter."""
    kind: Literal['python'] = field(default='python', init=False)
```

<!-- /api -->
