---
title: SubVolume · Python API
pageClass: api-reference api-detail
---

# SubVolume {#subvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `SubVolume`](../typescript/subvolume)

[子目录卷](../../volumes/sub)将来源卷中的一个目录作为只读根。该目录下后续新增的文件也可见，需授权整棵子树。

<!-- api:SubVolume -->

类 · `from best_sandbox import SubVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/views.py#L166)

**方法索引**　[`__init__`](#subvolume-init) · [`execution_view`](#subvolume-execution-view) · [`list_tree`](#subvolume-list-tree) · [`metadata_sizes`](#subvolume-metadata-sizes) · [`listdir`](#subvolume-listdir) · [`read`](#subvolume-read) · [`stat`](#subvolume-stat) · [`read_range`](#subvolume-read-range) · [`commit`](#subvolume-commit) · [`unlink`](#subvolume-unlink) · [`rename`](#subvolume-rename) · [`mkdir`](#subvolume-mkdir) · [`rmdir`](#subvolume-rmdir) · [`search_candidates`](#subvolume-search-candidates) · [`iterdir`](#subvolume-iterdir)

## 成员与类型

| [`SubVolume`](#subvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-capabilities" data-path="capabilities" href="#subvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="subvolume-composable" data-path="composable" href="#subvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="subvolume-sync-only" data-path="sync_only" href="#subvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="subvolume-range-mode" data-path="range_mode" href="#subvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`SubVolume`](#subvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-init" data-path="__init__" href="#subvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./subvolume">SubVolume</a></code><br><small>构造</small> | 将来源卷中的一个目录作为只读根。该目录下后续新增的文件也可见，需授权整棵子树。 |
| <a class="api-member" id="subvolume-init-source" data-path="__init__.source" href="#subvolume-init-source"><code>source</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 可读且可列举的来源卷，不能嵌套 bind。 |
| <a class="api-member" id="subvolume-init-prefix" data-path="__init__.prefix" href="#subvolume-init-prefix"><code>prefix</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 来源卷下非空目录的相对路径，例如 reports/2026。 |

## `execution_view`

| [`SubVolume`](#subvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-execution-view" data-path="execution_view" href="#subvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`SubVolume`](#subvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-list-tree" data-path="list_tree" href="#subvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="subvolume-list-tree-path" data-path="list_tree.path" href="#subvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#subvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="subvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#subvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`SubVolume`](#subvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-metadata-sizes" data-path="metadata_sizes" href="#subvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="subvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#subvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`SubVolume`](#subvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-listdir" data-path="listdir" href="#subvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="subvolume-listdir-path" data-path="listdir.path" href="#subvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`SubVolume`](#subvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-read" data-path="read" href="#subvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="subvolume-read-path" data-path="read.path" href="#subvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-read-max-bytes" data-path="read.max_bytes" href="#subvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 来自 [Volume](./volume)</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `stat`

| [`SubVolume`](#subvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-stat" data-path="stat" href="#subvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="subvolume-stat-path" data-path="stat.path" href="#subvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read_range`

| [`SubVolume`](#subvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-read-range" data-path="read_range" href="#subvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="subvolume-read-range-path" data-path="read_range.path" href="#subvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-read-range-offset" data-path="read_range.offset" href="#subvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="subvolume-read-range-length" data-path="read_range.length" href="#subvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`SubVolume`](#subvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-commit" data-path="commit" href="#subvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="subvolume-commit-path" data-path="commit.path" href="#subvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-commit-content" data-path="commit.content" href="#subvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="subvolume-commit-version" data-path="commit.version" href="#subvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`SubVolume`](#subvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-unlink" data-path="unlink" href="#subvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="subvolume-unlink-path" data-path="unlink.path" href="#subvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`SubVolume`](#subvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-rename" data-path="rename" href="#subvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="subvolume-rename-source" data-path="rename.source" href="#subvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="subvolume-rename-target" data-path="rename.target" href="#subvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`SubVolume`](#subvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-mkdir" data-path="mkdir" href="#subvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="subvolume-mkdir-path" data-path="mkdir.path" href="#subvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`SubVolume`](#subvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-rmdir" data-path="rmdir" href="#subvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="subvolume-rmdir-path" data-path="rmdir.path" href="#subvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `search_candidates`

| [`SubVolume`](#subvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-search-candidates" data-path="search_candidates" href="#subvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="subvolume-search-candidates-path" data-path="search_candidates.path" href="#subvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-search-candidates-glob" data-path="search_candidates.glob" href="#subvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="subvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#subvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="subvolume-search-candidates-limit" data-path="search_candidates.limit" href="#subvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 候选路径数量上限。 |

## `iterdir`

| [`SubVolume`](#subvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-iterdir" data-path="iterdir" href="#subvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="subvolume-iterdir-path" data-path="iterdir.path" href="#subvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## 定义与源码注释

```python
class SubVolume(Volume):
    """Expose a single relative directory of a source as a read-only root."""
    def __init__(self, source: Volume, prefix: str): ...

    def search_candidates(self, path: str, glob: str, pattern: str | None, limit: int): ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...
```

<!-- /api -->
