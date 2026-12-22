---
title: backends.stage_files · Python API
pageClass: api-reference api-detail
---

# backends.stage_files {#stage-files}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `stageFiles`](../typescript/stagefiles)

将一个 `sync` 卷的 `files` 写入应用新建的私有空目录。文件使用 Base64，目录使用空值。路径和配额不合规时抛出异常。调用方负责清理目录，包括失败时已写入的内容。不能用于增量摘要。

<!-- api:backends.stage_files -->

函数 · `from best_sandbox.backends import stage_files` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/_transport.py#L318)

## 参数与返回值

| [`backends.stage_files`](#stage-files) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="stage-files-root" data-path="root" href="#stage-files-root"><code>root</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 应用控制的独立目录。暂存时必须为空，收集前停止所有写入。应用负责最终清理。 |
| <a class="api-member" id="stage-files-files" data-path="files" href="#stage-files-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, str &#124; None&#93;</code><br><small>参数 · 必填</small> | 单个同步卷的完整相对路径表，文件内容为 Base64，目录为 None 或 null。 |
| <a class="api-member" id="stage-files-limits" data-path="limits" href="#stage-files-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a> &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 文件数、单文件与总字节预算。每次同步最多 32 MiB，默认最多 4096 个条目。 |
| <a class="api-member" id="stage-files-return" data-path="return" href="#stage-files-return"><code>返回值</code></a><br><code class="api-type">None</code><br><small>返回</small> | 全部写入完成。校验失败时抛出异常，调用方应清理目录。 |

## 定义与源码注释

```python
async def stage_files(
    root: str | Path,
    files: Mapping[str, str | None],
    limits: ResourceLimits | None = None,
) -> None:
    """Materialize a synchronized mount in an empty private directory owned by the caller."""
    ...
```

<!-- /api -->
