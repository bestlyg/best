---
title: CompositeVolume · Python API
pageClass: api-reference api-detail
---

# CompositeVolume {#compositevolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `CompositeVolume`](../typescript/compositevolume)

[组合卷](../../volumes/composite)把多个来源放到互不重叠的一级子目录。只读。每个目录绑定一个卷，不合并同名路径。

<!-- api:CompositeVolume -->

类 · `from best_sandbox import CompositeVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/views.py#L187)

**方法索引**　[`__init__`](#compositevolume-init) · [`execution_view`](#compositevolume-execution-view) · [`list_tree`](#compositevolume-list-tree) · [`metadata_sizes`](#compositevolume-metadata-sizes) · [`listdir`](#compositevolume-listdir) · [`read`](#compositevolume-read) · [`read_range`](#compositevolume-read-range) · [`commit`](#compositevolume-commit) · [`unlink`](#compositevolume-unlink) · [`rename`](#compositevolume-rename) · [`mkdir`](#compositevolume-mkdir) · [`rmdir`](#compositevolume-rmdir) · [`stat`](#compositevolume-stat) · [`search_candidates`](#compositevolume-search-candidates) · [`iterdir`](#compositevolume-iterdir)

## 成员与类型

| [`CompositeVolume`](#compositevolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-capabilities" data-path="capabilities" href="#compositevolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="compositevolume-composable" data-path="composable" href="#compositevolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="compositevolume-sync-only" data-path="sync_only" href="#compositevolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="compositevolume-range-mode" data-path="range_mode" href="#compositevolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`CompositeVolume`](#compositevolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-init" data-path="__init__" href="#compositevolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./compositevolume">CompositeVolume</a></code><br><small>构造</small> | 把多个来源放到互不重叠的一级子目录。只读。每个目录绑定一个卷，不合并同名路径。 |
| <a class="api-member" id="compositevolume-init-children" data-path="__init__.children" href="#compositevolume-init-children"><code>children</code></a><br><code class="api-type">Mapping&#91;str, <a href="./volume">Volume</a>&#93;</code><br><small>参数 · 必填</small> | 单段目录名到来源卷的映射。各卷需要允许读取和列举，不接受 bind 目录。 |

## `execution_view`

| [`CompositeVolume`](#compositevolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-execution-view" data-path="execution_view" href="#compositevolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`CompositeVolume`](#compositevolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-list-tree" data-path="list_tree" href="#compositevolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="compositevolume-list-tree-path" data-path="list_tree.path" href="#compositevolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#compositevolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="compositevolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#compositevolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`CompositeVolume`](#compositevolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-metadata-sizes" data-path="metadata_sizes" href="#compositevolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="compositevolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#compositevolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`CompositeVolume`](#compositevolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-listdir" data-path="listdir" href="#compositevolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="compositevolume-listdir-path" data-path="listdir.path" href="#compositevolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`CompositeVolume`](#compositevolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-read" data-path="read" href="#compositevolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="compositevolume-read-path" data-path="read.path" href="#compositevolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-read-max-bytes" data-path="read.max_bytes" href="#compositevolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 来自 [Volume](./volume)</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`CompositeVolume`](#compositevolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-read-range" data-path="read_range" href="#compositevolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="compositevolume-read-range-path" data-path="read_range.path" href="#compositevolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-read-range-offset" data-path="read_range.offset" href="#compositevolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="compositevolume-read-range-length" data-path="read_range.length" href="#compositevolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`CompositeVolume`](#compositevolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-commit" data-path="commit" href="#compositevolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="compositevolume-commit-path" data-path="commit.path" href="#compositevolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-commit-content" data-path="commit.content" href="#compositevolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="compositevolume-commit-version" data-path="commit.version" href="#compositevolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`CompositeVolume`](#compositevolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-unlink" data-path="unlink" href="#compositevolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="compositevolume-unlink-path" data-path="unlink.path" href="#compositevolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`CompositeVolume`](#compositevolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-rename" data-path="rename" href="#compositevolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="compositevolume-rename-source" data-path="rename.source" href="#compositevolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="compositevolume-rename-target" data-path="rename.target" href="#compositevolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`CompositeVolume`](#compositevolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-mkdir" data-path="mkdir" href="#compositevolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="compositevolume-mkdir-path" data-path="mkdir.path" href="#compositevolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`CompositeVolume`](#compositevolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-rmdir" data-path="rmdir" href="#compositevolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="compositevolume-rmdir-path" data-path="rmdir.path" href="#compositevolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`CompositeVolume`](#compositevolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-stat" data-path="stat" href="#compositevolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="compositevolume-stat-path" data-path="stat.path" href="#compositevolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `search_candidates`

| [`CompositeVolume`](#compositevolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-search-candidates" data-path="search_candidates" href="#compositevolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="compositevolume-search-candidates-path" data-path="search_candidates.path" href="#compositevolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-search-candidates-glob" data-path="search_candidates.glob" href="#compositevolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="compositevolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#compositevolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="compositevolume-search-candidates-limit" data-path="search_candidates.limit" href="#compositevolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 候选路径数量上限。 |

## `iterdir`

| [`CompositeVolume`](#compositevolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-iterdir" data-path="iterdir" href="#compositevolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="compositevolume-iterdir-path" data-path="iterdir.path" href="#compositevolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## 定义与源码注释

```python
class CompositeVolume(Volume):
    """Present multiple sources as disjoint read-only child directories."""
    def __init__(self, children: Mapping[str, Volume]): ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    def search_candidates(self, path: str, glob: str, pattern: str | None, limit: int): ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...
```

<!-- /api -->
