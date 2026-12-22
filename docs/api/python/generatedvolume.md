---
title: GeneratedVolume · Python API
pageClass: api-reference api-detail
---

# GeneratedVolume {#generatedvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `GeneratedVolume`](../typescript/generatedvolume)

[生成卷](../../volumes/generated)首次读取时调用宿主函数生成文件。结果占宿主内存。同步挂载会在脚本启动前读取全部可见文件。

<!-- api:GeneratedVolume -->

类 · `from best_sandbox import GeneratedVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/views.py#L229)

**方法索引**　[`__init__`](#generatedvolume-init) · [`execution_view`](#generatedvolume-execution-view) · [`list_tree`](#generatedvolume-list-tree) · [`metadata_sizes`](#generatedvolume-metadata-sizes) · [`listdir`](#generatedvolume-listdir) · [`search_candidates`](#generatedvolume-search-candidates) · [`commit`](#generatedvolume-commit) · [`unlink`](#generatedvolume-unlink) · [`rename`](#generatedvolume-rename) · [`mkdir`](#generatedvolume-mkdir) · [`rmdir`](#generatedvolume-rmdir) · [`stat`](#generatedvolume-stat) · [`iterdir`](#generatedvolume-iterdir) · [`read`](#generatedvolume-read) · [`read_range`](#generatedvolume-read-range)

## 成员与类型

| [`GeneratedVolume`](#generatedvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-capabilities" data-path="capabilities" href="#generatedvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="generatedvolume-composable" data-path="composable" href="#generatedvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="generatedvolume-sync-only" data-path="sync_only" href="#generatedvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="generatedvolume-range-mode" data-path="range_mode" href="#generatedvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`GeneratedVolume`](#generatedvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-init" data-path="__init__" href="#generatedvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./generatedvolume">GeneratedVolume</a></code><br><small>构造</small> | 首次读取时调用宿主函数生成文件。结果占宿主内存。同步挂载会在脚本启动前读取全部可见文件。 |
| <a class="api-member" id="generatedvolume-init-files" data-path="__init__.files" href="#generatedvolume-init-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, Callable&#91;&#91;&#93;, str &#124; bytes &#124; Awaitable&#91;str &#124; bytes&#93;&#93;&#93;</code><br><small>参数 · 必填</small> | 每个相对路径对应一个无参数宿主函数，可同步或异步返回 UTF-8 文本或字节。 |
| <a class="api-member" id="generatedvolume-init-max-bytes" data-path="__init__.max_bytes" href="#generatedvolume-init-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `8 << 20`</small> | 同一实例所有生成文件的内容总上限，默认 8 MiB，最大 64 MiB。回调本身要限制计算和临时分配。 |

## `execution_view`

| [`GeneratedVolume`](#generatedvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-execution-view" data-path="execution_view" href="#generatedvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`GeneratedVolume`](#generatedvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-list-tree" data-path="list_tree" href="#generatedvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="generatedvolume-list-tree-path" data-path="list_tree.path" href="#generatedvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#generatedvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="generatedvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#generatedvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`GeneratedVolume`](#generatedvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-metadata-sizes" data-path="metadata_sizes" href="#generatedvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="generatedvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#generatedvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `listdir`

| [`GeneratedVolume`](#generatedvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-listdir" data-path="listdir" href="#generatedvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="generatedvolume-listdir-path" data-path="listdir.path" href="#generatedvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `search_candidates`

| [`GeneratedVolume`](#generatedvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-search-candidates" data-path="search_candidates" href="#generatedvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="generatedvolume-search-candidates-path" data-path="search_candidates.path" href="#generatedvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-search-candidates-glob" data-path="search_candidates.glob" href="#generatedvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="generatedvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#generatedvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="generatedvolume-search-candidates-limit" data-path="search_candidates.limit" href="#generatedvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `commit`

| [`GeneratedVolume`](#generatedvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-commit" data-path="commit" href="#generatedvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="generatedvolume-commit-path" data-path="commit.path" href="#generatedvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-commit-content" data-path="commit.content" href="#generatedvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="generatedvolume-commit-version" data-path="commit.version" href="#generatedvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`GeneratedVolume`](#generatedvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-unlink" data-path="unlink" href="#generatedvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="generatedvolume-unlink-path" data-path="unlink.path" href="#generatedvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`GeneratedVolume`](#generatedvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-rename" data-path="rename" href="#generatedvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="generatedvolume-rename-source" data-path="rename.source" href="#generatedvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="generatedvolume-rename-target" data-path="rename.target" href="#generatedvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`GeneratedVolume`](#generatedvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-mkdir" data-path="mkdir" href="#generatedvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="generatedvolume-mkdir-path" data-path="mkdir.path" href="#generatedvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`GeneratedVolume`](#generatedvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-rmdir" data-path="rmdir" href="#generatedvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="generatedvolume-rmdir-path" data-path="rmdir.path" href="#generatedvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`GeneratedVolume`](#generatedvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-stat" data-path="stat" href="#generatedvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="generatedvolume-stat-path" data-path="stat.path" href="#generatedvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `iterdir`

| [`GeneratedVolume`](#generatedvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-iterdir" data-path="iterdir" href="#generatedvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="generatedvolume-iterdir-path" data-path="iterdir.path" href="#generatedvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`GeneratedVolume`](#generatedvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-read" data-path="read" href="#generatedvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="generatedvolume-read-path" data-path="read.path" href="#generatedvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-read-max-bytes" data-path="read.max_bytes" href="#generatedvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`GeneratedVolume`](#generatedvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-read-range" data-path="read_range" href="#generatedvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="generatedvolume-read-range-path" data-path="read_range.path" href="#generatedvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-read-range-offset" data-path="read_range.offset" href="#generatedvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="generatedvolume-read-range-length" data-path="read_range.length" href="#generatedvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## 定义与源码注释

```python
class GeneratedVolume(Volume):
    """Render a fixed list of host callbacks on demand, once per successful file."""
    def __init__(
        self,
        files: Mapping[str, Callable[[], str | bytes | Awaitable[str | bytes]]],
        *,
        max_bytes: int = 8 << 20,
    ): ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...

    async def read(self, path: str, *, max_bytes: int = VOLUME_MAX_BYTES) -> bytes: ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...
```

<!-- /api -->
