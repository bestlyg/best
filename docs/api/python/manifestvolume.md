---
title: ManifestVolume · Python API
pageClass: api-reference api-detail
---

# ManifestVolume {#manifestvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `ManifestVolume`](../typescript/manifestvolume)

[清单卷](../../volumes/manifest)只公开宿主选中的文件，可以跨卷重命名。映射固定，源内容仍可变化。每个别名都要单独授权。

<!-- api:ManifestVolume -->

类 · `from best_sandbox import ManifestVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/views.py#L137)

**方法索引**　[`__init__`](#manifestvolume-init) · [`execution_view`](#manifestvolume-execution-view) · [`list_tree`](#manifestvolume-list-tree) · [`metadata_sizes`](#manifestvolume-metadata-sizes) · [`listdir`](#manifestvolume-listdir) · [`read`](#manifestvolume-read) · [`search_candidates`](#manifestvolume-search-candidates) · [`read_range`](#manifestvolume-read-range) · [`commit`](#manifestvolume-commit) · [`unlink`](#manifestvolume-unlink) · [`rename`](#manifestvolume-rename) · [`mkdir`](#manifestvolume-mkdir) · [`rmdir`](#manifestvolume-rmdir) · [`stat`](#manifestvolume-stat) · [`iterdir`](#manifestvolume-iterdir)

## 成员与类型

| [`ManifestVolume`](#manifestvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-capabilities" data-path="capabilities" href="#manifestvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="manifestvolume-composable" data-path="composable" href="#manifestvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="manifestvolume-sync-only" data-path="sync_only" href="#manifestvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="manifestvolume-range-mode" data-path="range_mode" href="#manifestvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`ManifestVolume`](#manifestvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-init" data-path="__init__" href="#manifestvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./manifestvolume">ManifestVolume</a></code><br><small>构造</small> | 只公开宿主选中的文件，可以跨卷重命名。映射固定，源内容仍可变化。每个别名都要单独授权。 |
| <a class="api-member" id="manifestvolume-init-files" data-path="__init__.files" href="#manifestvolume-init-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, tuple&#91;<a href="./volume">Volume</a>, str&#93;&#93;</code><br><small>参数 · 必填</small> | 键是公开的相对路径，值是来源卷和源文件相对路径的二元组。只列出明确选中的文件及其父目录。 |

## `execution_view`

| [`ManifestVolume`](#manifestvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-execution-view" data-path="execution_view" href="#manifestvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`ManifestVolume`](#manifestvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-list-tree" data-path="list_tree" href="#manifestvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="manifestvolume-list-tree-path" data-path="list_tree.path" href="#manifestvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="manifestvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#manifestvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="manifestvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#manifestvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`ManifestVolume`](#manifestvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-metadata-sizes" data-path="metadata_sizes" href="#manifestvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="manifestvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#manifestvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`ManifestVolume`](#manifestvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-listdir" data-path="listdir" href="#manifestvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="manifestvolume-listdir-path" data-path="listdir.path" href="#manifestvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`ManifestVolume`](#manifestvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-read" data-path="read" href="#manifestvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="manifestvolume-read-path" data-path="read.path" href="#manifestvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="manifestvolume-read-max-bytes" data-path="read.max_bytes" href="#manifestvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 来自 [Volume](./volume)</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `search_candidates`

| [`ManifestVolume`](#manifestvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-search-candidates" data-path="search_candidates" href="#manifestvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="manifestvolume-search-candidates-path" data-path="search_candidates.path" href="#manifestvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="manifestvolume-search-candidates-glob" data-path="search_candidates.glob" href="#manifestvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="manifestvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#manifestvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="manifestvolume-search-candidates-limit" data-path="search_candidates.limit" href="#manifestvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `read_range`

| [`ManifestVolume`](#manifestvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-read-range" data-path="read_range" href="#manifestvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="manifestvolume-read-range-path" data-path="read_range.path" href="#manifestvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="manifestvolume-read-range-offset" data-path="read_range.offset" href="#manifestvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="manifestvolume-read-range-length" data-path="read_range.length" href="#manifestvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`ManifestVolume`](#manifestvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-commit" data-path="commit" href="#manifestvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="manifestvolume-commit-path" data-path="commit.path" href="#manifestvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="manifestvolume-commit-content" data-path="commit.content" href="#manifestvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="manifestvolume-commit-version" data-path="commit.version" href="#manifestvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`ManifestVolume`](#manifestvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-unlink" data-path="unlink" href="#manifestvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="manifestvolume-unlink-path" data-path="unlink.path" href="#manifestvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`ManifestVolume`](#manifestvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-rename" data-path="rename" href="#manifestvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="manifestvolume-rename-source" data-path="rename.source" href="#manifestvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="manifestvolume-rename-target" data-path="rename.target" href="#manifestvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`ManifestVolume`](#manifestvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-mkdir" data-path="mkdir" href="#manifestvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="manifestvolume-mkdir-path" data-path="mkdir.path" href="#manifestvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`ManifestVolume`](#manifestvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-rmdir" data-path="rmdir" href="#manifestvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="manifestvolume-rmdir-path" data-path="rmdir.path" href="#manifestvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`ManifestVolume`](#manifestvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-stat" data-path="stat" href="#manifestvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="manifestvolume-stat-path" data-path="stat.path" href="#manifestvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `iterdir`

| [`ManifestVolume`](#manifestvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="manifestvolume-iterdir" data-path="iterdir" href="#manifestvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="manifestvolume-iterdir-path" data-path="iterdir.path" href="#manifestvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## 定义与源码注释

```python
class ManifestVolume(Volume):
    """Expose only explicitly mapped files, under host-selected names."""
    def __init__(self, files: Mapping[str, tuple[Volume, str]]): ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...
```

<!-- /api -->
