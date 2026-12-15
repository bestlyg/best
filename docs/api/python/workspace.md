---
title: Workspace · Python API
pageClass: api-reference api-detail
---

# Workspace {#workspace}

[Python API](../python) · [受信代码工作区](../python#受信代码工作区)

相对于 `root` 读写 UTF-8 文本。拒绝绝对路径和解析后离开根目录的路径。写入时补建父目录，并返回目标 `Path`。

<!-- api:Workspace -->

类 · `from best_sandbox import Workspace` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/workspace.py#L13)

## 成员与类型

| [`Workspace`](#workspace) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspace-root" data-path="root" href="#workspace-root"><code>root</code></a><br><code class="api-type">Path</code><br><small>只读 · 字段 · 必填</small> | 受信宿主的工作目录。调用读写方法时会将相对路径解析到该目录内。 |

## `read_text`

| [`Workspace`](#workspace) · `read_text` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspace-read-text" data-path="read_text" href="#workspace-read-text"><code>read_text()</code></a><br><code class="api-type">str</code><br><small>方法返回</small> | 同步读取 UTF-8 文件并返回文本。 |
| <a class="api-member" id="workspace-read-text-relative-path" data-path="read_text.relative_path" href="#workspace-read-text-relative-path"><code>relative_path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 工作目录下的相对路径。拒绝绝对路径和解析后越过工作目录的路径。 |

## `write_text`

| [`Workspace`](#workspace) · `write_text` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="workspace-write-text" data-path="write_text" href="#workspace-write-text"><code>write_text()</code></a><br><code class="api-type">Path</code><br><small>方法返回</small> | 自动创建缺失的父目录，按 UTF-8 写入文本，返回解析后的文件路径。 |
| <a class="api-member" id="workspace-write-text-relative-path" data-path="write_text.relative_path" href="#workspace-write-text-relative-path"><code>relative_path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 工作目录下的相对路径。拒绝绝对路径和解析后越过工作目录的路径。 |
| <a class="api-member" id="workspace-write-text-text" data-path="write_text.text" href="#workspace-write-text-text"><code>text</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 写入文件的完整文本。已有文件内容会被替换。 |

## 定义与源码注释

```python
@dataclass(frozen=True, slots=True)
class Workspace:
    """Read and write UTF-8 text relative to a workspace directory."""
    root: Path

    def read_text(self, relative_path: str | Path) -> str:
        """Read a UTF-8 text file in the workspace."""
        ...

    def write_text(self, relative_path: str | Path, text: str) -> Path:
        """Write a UTF-8 text file, creating its parent directories."""
        ...
```

<!-- /api -->
