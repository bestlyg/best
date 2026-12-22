---
title: OpenDALVolume · Python API
pageClass: api-reference api-detail
---

# OpenDALVolume {#opendalvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `OpenDALVolume`](../typescript/opendalvolume)

[OpenDAL 卷](../../volumes/opendal)使用宿主配置连接存储。默认只读。新建和覆盖需要服务端分别支持相应的条件写入。

<!-- api:OpenDALVolume -->

类 · `from best_sandbox import OpenDALVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/opendal.py#L52)

**方法索引**　[`__init__`](#opendalvolume-init) · [`execution_view`](#opendalvolume-execution-view) · [`list_tree`](#opendalvolume-list-tree) · [`metadata_sizes`](#opendalvolume-metadata-sizes) · [`search_candidates`](#opendalvolume-search-candidates) · [`unlink`](#opendalvolume-unlink) · [`rename`](#opendalvolume-rename) · [`rmdir`](#opendalvolume-rmdir) · [`listdir`](#opendalvolume-listdir) · [`iterdir`](#opendalvolume-iterdir) · [`stat`](#opendalvolume-stat) · [`read`](#opendalvolume-read) · [`read_range`](#opendalvolume-read-range) · [`commit`](#opendalvolume-commit) · [`mkdir`](#opendalvolume-mkdir)

## 成员与类型

| [`OpenDALVolume`](#opendalvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-composable" data-path="composable" href="#opendalvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="opendalvolume-sync-only" data-path="sync_only" href="#opendalvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="opendalvolume-range-mode" data-path="range_mode" href="#opendalvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="opendalvolume-capabilities" data-path="capabilities" href="#opendalvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 调用约定</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `__init__`

| [`OpenDALVolume`](#opendalvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-init" data-path="__init__" href="#opendalvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./opendalvolume">OpenDALVolume</a></code><br><small>构造</small> | 通过可选的 OpenDAL 依赖打开一个存储服务。初始化时检查是否支持请求的能力。 |
| <a class="api-member" id="opendalvolume-init-scheme" data-path="__init__.scheme" href="#opendalvolume-init-scheme"><code>scheme</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | OpenDAL 服务名，例如 memory 或 s3。必须来自受信配置。 |
| <a class="api-member" id="opendalvolume-init-options" data-path="__init__.options" href="#opendalvolume-init-options"><code>options</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 传给宿主 Operator 的服务配置。键使用 snake_case，存储凭证不会随卷传给脚本。 |
| <a class="api-member" id="opendalvolume-init-capabilities" data-path="__init__.capabilities" href="#opendalvolume-init-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>参数 · 仅限关键字 · 可选 · 默认 `Volume.capabilities`</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `execution_view`

| [`OpenDALVolume`](#opendalvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-execution-view" data-path="execution_view" href="#opendalvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`OpenDALVolume`](#opendalvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-list-tree" data-path="list_tree" href="#opendalvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="opendalvolume-list-tree-path" data-path="list_tree.path" href="#opendalvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#opendalvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="opendalvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#opendalvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`OpenDALVolume`](#opendalvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-metadata-sizes" data-path="metadata_sizes" href="#opendalvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="opendalvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#opendalvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `search_candidates`

| [`OpenDALVolume`](#opendalvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-search-candidates" data-path="search_candidates" href="#opendalvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="opendalvolume-search-candidates-path" data-path="search_candidates.path" href="#opendalvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-search-candidates-glob" data-path="search_candidates.glob" href="#opendalvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="opendalvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#opendalvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="opendalvolume-search-candidates-limit" data-path="search_candidates.limit" href="#opendalvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `unlink`

| [`OpenDALVolume`](#opendalvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-unlink" data-path="unlink" href="#opendalvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="opendalvolume-unlink-path" data-path="unlink.path" href="#opendalvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`OpenDALVolume`](#opendalvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-rename" data-path="rename" href="#opendalvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="opendalvolume-rename-source" data-path="rename.source" href="#opendalvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="opendalvolume-rename-target" data-path="rename.target" href="#opendalvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `rmdir`

| [`OpenDALVolume`](#opendalvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-rmdir" data-path="rmdir" href="#opendalvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="opendalvolume-rmdir-path" data-path="rmdir.path" href="#opendalvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listdir`

| [`OpenDALVolume`](#opendalvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-listdir" data-path="listdir" href="#opendalvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="opendalvolume-listdir-path" data-path="listdir.path" href="#opendalvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterdir`

| [`OpenDALVolume`](#opendalvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-iterdir" data-path="iterdir" href="#opendalvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="opendalvolume-iterdir-path" data-path="iterdir.path" href="#opendalvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `stat`

| [`OpenDALVolume`](#opendalvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-stat" data-path="stat" href="#opendalvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件字节长度和服务返回的 ETag。缺少 ETag 的文件无法条件覆盖。 |
| <a class="api-member" id="opendalvolume-stat-path" data-path="stat.path" href="#opendalvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`OpenDALVolume`](#opendalvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-read" data-path="read" href="#opendalvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="opendalvolume-read-path" data-path="read.path" href="#opendalvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-read-max-bytes" data-path="read.max_bytes" href="#opendalvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`OpenDALVolume`](#opendalvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-read-range" data-path="read_range" href="#opendalvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 按偏移和可用长度向服务请求字节范围，超出文件尾返回空字节。 |
| <a class="api-member" id="opendalvolume-read-range-path" data-path="read_range.path" href="#opendalvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-read-range-offset" data-path="read_range.offset" href="#opendalvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="opendalvolume-read-range-length" data-path="read_range.length" href="#opendalvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`OpenDALVolume`](#opendalvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-commit" data-path="commit" href="#opendalvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 创建时要求目标不存在，覆盖时以 ETag 检查版本。不支持所需条件时拒绝写入。 |
| <a class="api-member" id="opendalvolume-commit-path" data-path="commit.path" href="#opendalvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-commit-content" data-path="commit.content" href="#opendalvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="opendalvolume-commit-version" data-path="commit.version" href="#opendalvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `mkdir`

| [`OpenDALVolume`](#opendalvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-mkdir" data-path="mkdir" href="#opendalvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 请求服务创建目录或目录标记，需要显式授予 mkdir。 |
| <a class="api-member" id="opendalvolume-mkdir-path" data-path="mkdir.path" href="#opendalvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## 定义与源码注释

```python
class OpenDALVolume(Volume):
    """Optional host-side Apache OpenDAL adapter. The default is read-only."""
    def __init__(
        self,
        scheme: str,
        options: Mapping[str, str] | None = None,
        *,
        capabilities: VolumeCapabilities = Volume.capabilities,
    ): ...

    async def listdir(self, path: str) -> list[VolumeEntry]: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    async def commit(self, path: str, content: bytes, *, version: str | None) -> str: ...

    async def mkdir(self, path: str) -> None: ...
```

<!-- /api -->
