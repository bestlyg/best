---
title: WorkspaceHistory · Python API
pageClass: api-reference api-detail
---

# WorkspaceHistory {#workspacehistory}

[Python API](../python)

按内容保存工作区版本、比较差异并恢复单个文件。

<!-- api:WorkspaceHistory -->

类 · `from best_sandbox import WorkspaceHistory` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/history.py#L26)

**方法索引**　[`__init__`](#workspacehistory-init) · [`capture`](#workspacehistory-capture) · [`open`](#workspacehistory-open) · [`diff`](#workspacehistory-diff) · [`read`](#workspacehistory-read) · [`restore`](#workspacehistory-restore)

## `__init__`

| [`WorkspaceHistory`](#workspacehistory) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-init" data-path="__init__" href="#workspacehistory-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./workspacehistory">WorkspaceHistory</a></code><br><small>构造</small> | 创建内容寻址的工作区快照存储。 |
| <a class="api-member" id="workspacehistory-init-store" data-path="__init__.store" href="#workspacehistory-init-store"><code>store</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 独立的宿主存储卷，读取时要求可读，保存时还要求允许创建对象。请按授权范围隔离。 |

## `capture`

| [`WorkspaceHistory`](#workspacehistory) · `capture` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-capture" data-path="capture" href="#workspacehistory-capture"><code>capture()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 排队保存指定卷的可见内容。相同内容复用已有分块，返回清单的 SHA-256。 |
| <a class="api-member" id="workspacehistory-capture-session" data-path="capture.session" href="#workspacehistory-capture-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 要保存的已打开会话。 |
| <a class="api-member" id="workspacehistory-capture-mount" data-path="capture.mount" href="#workspacehistory-capture-mount"><code>mount</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 必填，要保存的源挂载点，例如 /project。 |

## `open`

| [`WorkspaceHistory`](#workspacehistory) · `open` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-open" data-path="open" href="#workspacehistory-open"><code>open()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>async · 方法返回</small> | 验证版本清单，返回只读文件卷。读取时只加载涉及的内容块，当前工作区保持原样。 |
| <a class="api-member" id="workspacehistory-open-version" data-path="open.version" href="#workspacehistory-open-version"><code>version</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 由 capture 返回的完整清单摘要。 |

## `diff`

| [`WorkspaceHistory`](#workspacehistory) · `diff` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-diff" data-path="diff" href="#workspacehistory-diff"><code>diff()</code></a><br><code class="api-type">dict&#91;str, list&#91;str&#93;&#93;</code><br><small>async · 方法返回</small> | 只读取两份清单，返回新增、删除与变化的相对路径列表。 |
| <a class="api-member" id="workspacehistory-diff-before" data-path="diff.before" href="#workspacehistory-diff-before"><code>before</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 旧版本的清单摘要。 |
| <a class="api-member" id="workspacehistory-diff-after" data-path="diff.after" href="#workspacehistory-diff-after"><code>after</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 新版本的清单摘要。 |

## `read`

| [`WorkspaceHistory`](#workspacehistory) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-read" data-path="read" href="#workspacehistory-read"><code>read()</code></a><br><code class="api-type">AsyncIterator&#91;bytes&#93;</code><br><small>async · 方法返回</small> | 逐块校验并读取指定版本的文件，无需启动计算实例。 |
| <a class="api-member" id="workspacehistory-read-version" data-path="read.version" href="#workspacehistory-read-version"><code>version</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 版本清单摘要。 |
| <a class="api-member" id="workspacehistory-read-path" data-path="read.path" href="#workspacehistory-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `restore`

| [`WorkspaceHistory`](#workspacehistory) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspacehistory-restore" data-path="restore" href="#workspacehistory-restore"><code>restore()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 恢复可见文件，支持完整版本或指定单个文件。覆盖已有文件需要显式确认。 |
| <a class="api-member" id="workspacehistory-restore-session" data-path="restore.session" href="#workspacehistory-restore-session"><code>session</code></a><br><code class="api-type"><a href="./sandboxsession">SandboxSession</a></code><br><small>参数 · 必填</small> | 接收内容的会话。 |
| <a class="api-member" id="workspacehistory-restore-version" data-path="restore.version" href="#workspacehistory-restore-version"><code>version</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 要读取的版本清单摘要。 |
| <a class="api-member" id="workspacehistory-restore-mount" data-path="restore.mount" href="#workspacehistory-restore-mount"><code>mount</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 必填</small> | 必填，接收文件的目标挂载点，例如 /project。 |
| <a class="api-member" id="workspacehistory-restore-path" data-path="restore.path" href="#workspacehistory-restore-path"><code>path</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="workspacehistory-restore-replace" data-path="restore.replace" href="#workspacehistory-restore-replace"><code>replace</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 明确允许覆盖现有内容。默认假。 |

## 定义与源码注释

```python
class WorkspaceHistory:
    """Capture immutable versions in a dedicated host volume outside the guest view."""
    def __init__(self, store: Volume): ...

    async def capture(self, session: SandboxSession, mount: str) -> str:
        """Queue a capture. Return the SHA-256 of the canonical UTF-8 manifest."""
        ...

    async def open(self, version: str) -> Volume:
        """Mount an immutable manifest without restoring or reading all its blocks."""
        ...

    async def diff(self, before: str, after: str) -> dict[str, list[str]]:
        """List added, changed and removed relative paths without loading file bodies."""
        ...

    async def read(self, version: str, path: str) -> AsyncIterator[bytes]:
        """Stream verified file blocks without starting a session."""
        ...

    async def restore(
        self,
        session: SandboxSession,
        version: str,
        *,
        mount: str,
        path: str | None = None,
        replace: bool = False,
    ) -> None:
        """Restore one relative file or the full version. Overwriting existing data requires replace=True."""
        ...
```

<!-- /api -->
