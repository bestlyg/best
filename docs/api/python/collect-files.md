---
title: backends.collect_files · Python API
pageClass: api-reference api-detail
---

# backends.collect_files {#collect-files}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `collectFiles`](../typescript/collectfiles)

所有写入者停止后读取私有目录，拒绝符号链接、多重硬链接和特殊文件。只将完整结果放入已授权的可写卷 `trees`。未提供该卷与提供空树的语义见[执行结果](../../concepts/protocol#执行结果)。

<!-- api:backends.collect_files -->

函数 · `from best_sandbox.backends import collect_files` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/_transport.py#L338)

## 参数与返回值

| [`backends.collect_files`](#collect-files) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="collect-files-root" data-path="root" href="#collect-files-root"><code>root</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 应用控制的独立目录。暂存时必须为空，收集前停止所有写入。应用负责最终清理。 |
| <a class="api-member" id="collect-files-limits" data-path="limits" href="#collect-files-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a> &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 文件数、单文件与总字节预算。每次同步最多 32 MiB，默认最多 4096 个条目。 |
| <a class="api-member" id="collect-files-return" data-path="return" href="#collect-files-return"><code>返回值</code></a><br><code class="api-type">dict&#91;str, str &#124; None&#93;</code><br><small>返回</small> | 返回同步卷的完整相对路径表，可用于结果的 trees 字段。 |

## 定义与源码注释

```python
async def collect_files(
    root: str | Path, limits: ResourceLimits | None = None
) -> dict[str, str | None]:
    """Read a complete synchronized file tree after the writer has stopped."""
    ...
```

<!-- /api -->
