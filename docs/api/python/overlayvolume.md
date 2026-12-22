---
title: OverlayVolume · Python API
pageClass: api-reference api-detail
---

# OverlayVolume {#overlayvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `OverlayVolume`](../typescript/overlayvolume)

[写时复制卷](../../volumes/overlay)保留私有文件修改和删除记录，原卷不变。限定已有目录。无改名、建删目录或自动合并，修改随实例释放。

<!-- api:OverlayVolume -->

类 · `from best_sandbox import OverlayVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/views.py#L282)

**方法索引**　[`__init__`](#overlayvolume-init) · [`execution_view`](#overlayvolume-execution-view) · [`list_tree`](#overlayvolume-list-tree) · [`metadata_sizes`](#overlayvolume-metadata-sizes) · [`listdir`](#overlayvolume-listdir) · [`search_candidates`](#overlayvolume-search-candidates) · [`rename`](#overlayvolume-rename) · [`mkdir`](#overlayvolume-mkdir) · [`rmdir`](#overlayvolume-rmdir) · [`stat`](#overlayvolume-stat) · [`iterdir`](#overlayvolume-iterdir) · [`read`](#overlayvolume-read) · [`read_range`](#overlayvolume-read-range) · [`commit`](#overlayvolume-commit) · [`unlink`](#overlayvolume-unlink)

## 成员与类型

| [`OverlayVolume`](#overlayvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-composable" data-path="composable" href="#overlayvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="overlayvolume-sync-only" data-path="sync_only" href="#overlayvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="overlayvolume-range-mode" data-path="range_mode" href="#overlayvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="overlayvolume-capabilities" data-path="capabilities" href="#overlayvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities(write=True, create=True, delete=True)` · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `__init__`

| [`OverlayVolume`](#overlayvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-init" data-path="__init__" href="#overlayvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./overlayvolume">OverlayVolume</a></code><br><small>构造</small> | 保留私有文件修改和删除记录，原卷不变。限定已有目录。无改名、建删目录或自动合并，修改随实例释放。 |
| <a class="api-member" id="overlayvolume-init-lower" data-path="__init__.lower" href="#overlayvolume-init-lower"><code>lower</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 内容稳定且可读可列举的底层卷。创建新副本时可再次引用它。 |
| <a class="api-member" id="overlayvolume-init-max-bytes" data-path="__init__.max_bytes" href="#overlayvolume-init-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `8 << 20`</small> | 覆盖内容和修改记录的合计预算。每个修改路径另计 192 字节和 UTF-8 路径长度。默认 8 MiB，最大 64 MiB。 |

## `execution_view`

| [`OverlayVolume`](#overlayvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-execution-view" data-path="execution_view" href="#overlayvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`OverlayVolume`](#overlayvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-list-tree" data-path="list_tree" href="#overlayvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="overlayvolume-list-tree-path" data-path="list_tree.path" href="#overlayvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#overlayvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="overlayvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#overlayvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`OverlayVolume`](#overlayvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-metadata-sizes" data-path="metadata_sizes" href="#overlayvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="overlayvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#overlayvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`OverlayVolume`](#overlayvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-listdir" data-path="listdir" href="#overlayvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="overlayvolume-listdir-path" data-path="listdir.path" href="#overlayvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `search_candidates`

| [`OverlayVolume`](#overlayvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-search-candidates" data-path="search_candidates" href="#overlayvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="overlayvolume-search-candidates-path" data-path="search_candidates.path" href="#overlayvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-search-candidates-glob" data-path="search_candidates.glob" href="#overlayvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="overlayvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#overlayvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="overlayvolume-search-candidates-limit" data-path="search_candidates.limit" href="#overlayvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `rename`

| [`OverlayVolume`](#overlayvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-rename" data-path="rename" href="#overlayvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="overlayvolume-rename-source" data-path="rename.source" href="#overlayvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="overlayvolume-rename-target" data-path="rename.target" href="#overlayvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`OverlayVolume`](#overlayvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-mkdir" data-path="mkdir" href="#overlayvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="overlayvolume-mkdir-path" data-path="mkdir.path" href="#overlayvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`OverlayVolume`](#overlayvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-rmdir" data-path="rmdir" href="#overlayvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="overlayvolume-rmdir-path" data-path="rmdir.path" href="#overlayvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`OverlayVolume`](#overlayvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-stat" data-path="stat" href="#overlayvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="overlayvolume-stat-path" data-path="stat.path" href="#overlayvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `iterdir`

| [`OverlayVolume`](#overlayvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-iterdir" data-path="iterdir" href="#overlayvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="overlayvolume-iterdir-path" data-path="iterdir.path" href="#overlayvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`OverlayVolume`](#overlayvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-read" data-path="read" href="#overlayvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="overlayvolume-read-path" data-path="read.path" href="#overlayvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-read-max-bytes" data-path="read.max_bytes" href="#overlayvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`OverlayVolume`](#overlayvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-read-range" data-path="read_range" href="#overlayvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="overlayvolume-read-range-path" data-path="read_range.path" href="#overlayvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-read-range-offset" data-path="read_range.offset" href="#overlayvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="overlayvolume-read-range-length" data-path="read_range.length" href="#overlayvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`OverlayVolume`](#overlayvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-commit" data-path="commit" href="#overlayvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="overlayvolume-commit-path" data-path="commit.path" href="#overlayvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-commit-content" data-path="commit.content" href="#overlayvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="overlayvolume-commit-version" data-path="commit.version" href="#overlayvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`OverlayVolume`](#overlayvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-unlink" data-path="unlink" href="#overlayvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="overlayvolume-unlink-path" data-path="unlink.path" href="#overlayvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## 定义与源码注释

```python
class OverlayVolume(Volume):
    """Keep bounded, private file edits and deletions over a stable lower tree."""
    capabilities = VolumeCapabilities(write=True, create=True, delete=True)

    def __init__(self, lower: Volume, *, max_bytes: int = 8 << 20): ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str: ...

    async def unlink(self, path: str): ...
```

<!-- /api -->
