---
title: GitVolume · Python API
pageClass: api-reference api-detail
---

# GitVolume {#gitvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `GitVolume`](../typescript/gitvolume)

[Git 版本卷](../../volumes/git)读取本地仓库中固定提交的普通文件。依赖宿主 Git。只读，跳过链接和子模块，清单最多 4 MiB。

<!-- api:GitVolume -->

类 · `from best_sandbox import GitVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/archives.py#L76)

**方法索引**　[`__init__`](#gitvolume-init) · [`execution_view`](#gitvolume-execution-view) · [`list_tree`](#gitvolume-list-tree) · [`metadata_sizes`](#gitvolume-metadata-sizes) · [`listdir`](#gitvolume-listdir) · [`iterdir`](#gitvolume-iterdir) · [`search_candidates`](#gitvolume-search-candidates) · [`stat`](#gitvolume-stat) · [`read_range`](#gitvolume-read-range) · [`commit`](#gitvolume-commit) · [`unlink`](#gitvolume-unlink) · [`rename`](#gitvolume-rename) · [`mkdir`](#gitvolume-mkdir) · [`rmdir`](#gitvolume-rmdir) · [`read`](#gitvolume-read)

## 成员与类型

| [`GitVolume`](#gitvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-capabilities" data-path="capabilities" href="#gitvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="gitvolume-composable" data-path="composable" href="#gitvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="gitvolume-sync-only" data-path="sync_only" href="#gitvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="gitvolume-range-mode" data-path="range_mode" href="#gitvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`GitVolume`](#gitvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-init" data-path="__init__" href="#gitvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./gitvolume">GitVolume</a></code><br><small>构造</small> | 读取本地仓库中固定提交的普通文件。依赖宿主 Git。只读，跳过链接和子模块，清单最多 4 MiB。 |
| <a class="api-member" id="gitvolume-init-repository" data-path="__init__.repository" href="#gitvolume-init-repository"><code>repository</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 宿主可信的本地 Git 仓库路径。需要本机能运行 git。 |
| <a class="api-member" id="gitvolume-init-commit-id" data-path="__init__.commit_id" href="#gitvolume-init-commit-id"><code>commit_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 40 位或 64 位小写十六进制提交 ID。拒绝分支名、标签和短摘要。 |

## `execution_view`

| [`GitVolume`](#gitvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-execution-view" data-path="execution_view" href="#gitvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`GitVolume`](#gitvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-list-tree" data-path="list_tree" href="#gitvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="gitvolume-list-tree-path" data-path="list_tree.path" href="#gitvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#gitvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="gitvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#gitvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`GitVolume`](#gitvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-metadata-sizes" data-path="metadata_sizes" href="#gitvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="gitvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#gitvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`GitVolume`](#gitvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-listdir" data-path="listdir" href="#gitvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="gitvolume-listdir-path" data-path="listdir.path" href="#gitvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterdir`

| [`GitVolume`](#gitvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-iterdir" data-path="iterdir" href="#gitvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="gitvolume-iterdir-path" data-path="iterdir.path" href="#gitvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `search_candidates`

| [`GitVolume`](#gitvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-search-candidates" data-path="search_candidates" href="#gitvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="gitvolume-search-candidates-path" data-path="search_candidates.path" href="#gitvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-search-candidates-glob" data-path="search_candidates.glob" href="#gitvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="gitvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#gitvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="gitvolume-search-candidates-limit" data-path="search_candidates.limit" href="#gitvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `stat`

| [`GitVolume`](#gitvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-stat" data-path="stat" href="#gitvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="gitvolume-stat-path" data-path="stat.path" href="#gitvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read_range`

| [`GitVolume`](#gitvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-read-range" data-path="read_range" href="#gitvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="gitvolume-read-range-path" data-path="read_range.path" href="#gitvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-read-range-offset" data-path="read_range.offset" href="#gitvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="gitvolume-read-range-length" data-path="read_range.length" href="#gitvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`GitVolume`](#gitvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-commit" data-path="commit" href="#gitvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="gitvolume-commit-path" data-path="commit.path" href="#gitvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-commit-content" data-path="commit.content" href="#gitvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="gitvolume-commit-version" data-path="commit.version" href="#gitvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`GitVolume`](#gitvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-unlink" data-path="unlink" href="#gitvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="gitvolume-unlink-path" data-path="unlink.path" href="#gitvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`GitVolume`](#gitvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-rename" data-path="rename" href="#gitvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="gitvolume-rename-source" data-path="rename.source" href="#gitvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="gitvolume-rename-target" data-path="rename.target" href="#gitvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`GitVolume`](#gitvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-mkdir" data-path="mkdir" href="#gitvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="gitvolume-mkdir-path" data-path="mkdir.path" href="#gitvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`GitVolume`](#gitvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-rmdir" data-path="rmdir" href="#gitvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="gitvolume-rmdir-path" data-path="rmdir.path" href="#gitvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`GitVolume`](#gitvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-read" data-path="read" href="#gitvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="gitvolume-read-path" data-path="read.path" href="#gitvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-read-max-bytes" data-path="read.max_bytes" href="#gitvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## 定义与源码注释

```python
class GitVolume(Volume):
    """Read tracked regular files from a trusted local Git commit, never the working tree."""
    def __init__(self, repository: str | Path, commit_id: str): ...

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...
```

<!-- /api -->
