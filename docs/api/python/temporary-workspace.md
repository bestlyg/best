---
title: temporary_workspace · Python API
pageClass: api-reference api-detail
---

# temporary_workspace {#temporary-workspace}

[Python API](../python) · [受信代码工作区](../python#受信代码工作区)

在 `with temporary_workspace() as workspace:` 中使用。上下文退出后自动删除整个目录，需保留的文件请提前复制出去。

<!-- api:temporary_workspace -->

函数 · `from best_sandbox import temporary_workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py#L39)

## 参数与返回值

| [`temporary_workspace`](#temporary-workspace) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="temporary-workspace-return" data-path="return" href="#temporary-workspace-return"><code>返回值</code></a><br><code class="api-type">Iterator&#91;<a href="./workspace.html">Workspace</a>&#93;</code><br><small>返回</small> | 使用 with 获取临时工作区。退出上下文时连同其中的文件一起清理。 |

## 定义与源码注释

```python
@contextmanager
def temporary_workspace() -> Iterator[Workspace]:
    """Yield a workspace whose directory is removed when the context exits."""
    ...
```

<!-- /api -->
