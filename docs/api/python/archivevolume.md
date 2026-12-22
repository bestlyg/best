---
title: ArchiveVolume · Python API
pageClass: api-reference api-detail
---

# ArchiveVolume {#archivevolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `ArchiveVolume`](../typescript/archivevolume)

[ZIP 归档卷](../../volumes/archive)直接查看内存中的 ZIP，保留空目录。首次访问建立目录索引，读取时才解压并校验选中的文件。只读，解压后累计最多 32 MiB。

<!-- api:ArchiveVolume -->

类 · `from best_sandbox import ArchiveVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/archives.py#L30)

**方法索引**　[`__init__`](#archivevolume-init) · [`execution_view`](#archivevolume-execution-view) · [`list_tree`](#archivevolume-list-tree) · [`metadata_sizes`](#archivevolume-metadata-sizes) · [`listdir`](#archivevolume-listdir) · [`iterdir`](#archivevolume-iterdir) · [`search_candidates`](#archivevolume-search-candidates) · [`stat`](#archivevolume-stat) · [`commit`](#archivevolume-commit) · [`unlink`](#archivevolume-unlink) · [`rename`](#archivevolume-rename) · [`mkdir`](#archivevolume-mkdir) · [`rmdir`](#archivevolume-rmdir) · [`read`](#archivevolume-read) · [`read_range`](#archivevolume-read-range)

## 成员与类型

| [`ArchiveVolume`](#archivevolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-capabilities" data-path="capabilities" href="#archivevolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="archivevolume-composable" data-path="composable" href="#archivevolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="archivevolume-sync-only" data-path="sync_only" href="#archivevolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="archivevolume-range-mode" data-path="range_mode" href="#archivevolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`ArchiveVolume`](#archivevolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-init" data-path="__init__" href="#archivevolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./archivevolume">ArchiveVolume</a></code><br><small>构造</small> | 直接查看内存中的 ZIP，保留空目录。首次访问只建立目录索引，读取文件时解压并校验该条目。只读，解压后累计最多 32 MiB。 |
| <a class="api-member" id="archivevolume-init-data" data-path="__init__.data" href="#archivevolume-init-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 完整 ZIP 字节，输入最多 64 MiB。首次访问时统一检查路径、条目类型、数量和解压大小。 |

## `execution_view`

| [`ArchiveVolume`](#archivevolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-execution-view" data-path="execution_view" href="#archivevolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`ArchiveVolume`](#archivevolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-list-tree" data-path="list_tree" href="#archivevolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="archivevolume-list-tree-path" data-path="list_tree.path" href="#archivevolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#archivevolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="archivevolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#archivevolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`ArchiveVolume`](#archivevolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-metadata-sizes" data-path="metadata_sizes" href="#archivevolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="archivevolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#archivevolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`ArchiveVolume`](#archivevolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-listdir" data-path="listdir" href="#archivevolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="archivevolume-listdir-path" data-path="listdir.path" href="#archivevolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterdir`

| [`ArchiveVolume`](#archivevolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-iterdir" data-path="iterdir" href="#archivevolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="archivevolume-iterdir-path" data-path="iterdir.path" href="#archivevolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `search_candidates`

| [`ArchiveVolume`](#archivevolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-search-candidates" data-path="search_candidates" href="#archivevolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="archivevolume-search-candidates-path" data-path="search_candidates.path" href="#archivevolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-search-candidates-glob" data-path="search_candidates.glob" href="#archivevolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="archivevolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#archivevolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="archivevolume-search-candidates-limit" data-path="search_candidates.limit" href="#archivevolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `stat`

| [`ArchiveVolume`](#archivevolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-stat" data-path="stat" href="#archivevolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="archivevolume-stat-path" data-path="stat.path" href="#archivevolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `commit`

| [`ArchiveVolume`](#archivevolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-commit" data-path="commit" href="#archivevolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="archivevolume-commit-path" data-path="commit.path" href="#archivevolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-commit-content" data-path="commit.content" href="#archivevolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="archivevolume-commit-version" data-path="commit.version" href="#archivevolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`ArchiveVolume`](#archivevolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-unlink" data-path="unlink" href="#archivevolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="archivevolume-unlink-path" data-path="unlink.path" href="#archivevolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`ArchiveVolume`](#archivevolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-rename" data-path="rename" href="#archivevolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="archivevolume-rename-source" data-path="rename.source" href="#archivevolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="archivevolume-rename-target" data-path="rename.target" href="#archivevolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`ArchiveVolume`](#archivevolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-mkdir" data-path="mkdir" href="#archivevolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="archivevolume-mkdir-path" data-path="mkdir.path" href="#archivevolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`ArchiveVolume`](#archivevolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-rmdir" data-path="rmdir" href="#archivevolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="archivevolume-rmdir-path" data-path="rmdir.path" href="#archivevolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`ArchiveVolume`](#archivevolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-read" data-path="read" href="#archivevolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="archivevolume-read-path" data-path="read.path" href="#archivevolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-read-max-bytes" data-path="read.max_bytes" href="#archivevolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`ArchiveVolume`](#archivevolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-read-range" data-path="read_range" href="#archivevolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="archivevolume-read-range-path" data-path="read_range.path" href="#archivevolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-read-range-offset" data-path="read_range.offset" href="#archivevolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="archivevolume-read-range-length" data-path="read_range.length" href="#archivevolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## 定义与源码注释

```python
class ArchiveVolume(Volume):
    """Read a validated ZIP in memory without extracting paths on the host."""
    def __init__(self, data: bytes): ...

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...
```

<!-- /api -->
