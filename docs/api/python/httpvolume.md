---
title: HttpVolume · Python API
pageClass: api-reference api-detail
---

# HttpVolume {#httpvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `HttpVolume`](../typescript/httpvolume)

将固定 URL 映射为[只读远程文件](../../volumes/http)。列目录从映射读取，下载由宿主发起，拒绝自动跳转。请求头会应用到该卷的所有地址，请只配置受信来源。

宿主执行 `uv add 'best-sandbox[http]'`。首次网络请求时加载 HTTPX，列目录无需网络。

<!-- api:HttpVolume -->

类 · `from best_sandbox import HttpVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/volumes.py#L629)

**方法索引**　[`__init__`](#httpvolume-init) · [`execution_view`](#httpvolume-execution-view) · [`list_tree`](#httpvolume-list-tree) · [`metadata_sizes`](#httpvolume-metadata-sizes) · [`search_candidates`](#httpvolume-search-candidates) · [`commit`](#httpvolume-commit) · [`unlink`](#httpvolume-unlink) · [`rename`](#httpvolume-rename) · [`mkdir`](#httpvolume-mkdir) · [`rmdir`](#httpvolume-rmdir) · [`listdir`](#httpvolume-listdir) · [`iterdir`](#httpvolume-iterdir) · [`aclose`](#httpvolume-aclose) · [`stat`](#httpvolume-stat) · [`read`](#httpvolume-read) · [`read_range`](#httpvolume-read-range)

## 成员与类型

| [`HttpVolume`](#httpvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-capabilities" data-path="capabilities" href="#httpvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 默认 `VolumeCapabilities()` · 调用约定 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="httpvolume-composable" data-path="composable" href="#httpvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>属性 · 默认 `True` · 调用约定 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="httpvolume-sync-only" data-path="sync_only" href="#httpvolume-sync-only"><code>sync_only</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="httpvolume-range-mode" data-path="range_mode" href="#httpvolume-range-mode"><code>range_mode</code></a><br><code class="api-type">Literal&#91;'whole', 'range', 'adaptive'&#93;</code><br><small>只读 · 属性</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `__init__`

| [`HttpVolume`](#httpvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-init" data-path="__init__" href="#httpvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./httpvolume">HttpVolume</a></code><br><small>构造</small> | 建立只读 URL 映射。内置下载器不跟随重定向。 |
| <a class="api-member" id="httpvolume-init-files" data-path="__init__.files" href="#httpvolume-init-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>参数 · 必填</small> | 卷内文件名到受信 HTTP(S) URL 的固定映射。目录从文件名推导，读取时由宿主下载。 |
| <a class="api-member" id="httpvolume-init-headers" data-path="__init__.headers" href="#httpvolume-init-headers"><code>headers</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 宿主下载请求附带的头字段。只应发送给受信端点。 |

## `execution_view`

| [`HttpVolume`](#httpvolume) · `execution_view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-execution-view" data-path="execution_view" href="#httpvolume-execution-view"><code>execution_view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `list_tree`

| [`HttpVolume`](#httpvolume) · `list_tree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-list-tree" data-path="list_tree" href="#httpvolume-list-tree"><code>list_tree()</code></a><br><code class="api-type">Mapping&#91;str, list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="httpvolume-list-tree-path" data-path="list_tree.path" href="#httpvolume-list-tree-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-list-tree-max-entries" data-path="list_tree.max_entries" href="#httpvolume-list-tree-max-entries"><code>max_entries</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="httpvolume-list-tree-max-bytes" data-path="list_tree.max_bytes" href="#httpvolume-list-tree-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadata_sizes`

| [`HttpVolume`](#httpvolume) · `metadata_sizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-metadata-sizes" data-path="metadata_sizes" href="#httpvolume-metadata-sizes"><code>metadata_sizes()</code></a><br><code class="api-type">list&#91;int &#124; None&#93; &#124; None</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="httpvolume-metadata-sizes-paths" data-path="metadata_sizes.paths" href="#httpvolume-metadata-sizes-paths"><code>paths</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `search_candidates`

| [`HttpVolume`](#httpvolume) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-search-candidates" data-path="search_candidates" href="#httpvolume-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">AsyncIterator&#91;str&#93; &#124; None</code><br><small>方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="httpvolume-search-candidates-path" data-path="search_candidates.path" href="#httpvolume-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-search-candidates-glob" data-path="search_candidates.glob" href="#httpvolume-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="httpvolume-search-candidates-pattern" data-path="search_candidates.pattern" href="#httpvolume-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="httpvolume-search-candidates-limit" data-path="search_candidates.limit" href="#httpvolume-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `commit`

| [`HttpVolume`](#httpvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-commit" data-path="commit" href="#httpvolume-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="httpvolume-commit-path" data-path="commit.path" href="#httpvolume-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-commit-content" data-path="commit.content" href="#httpvolume-commit-content"><code>content</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="httpvolume-commit-version" data-path="commit.version" href="#httpvolume-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填 · 来自 [Volume](./volume)</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`HttpVolume`](#httpvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-unlink" data-path="unlink" href="#httpvolume-unlink"><code>unlink()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="httpvolume-unlink-path" data-path="unlink.path" href="#httpvolume-unlink-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`HttpVolume`](#httpvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rename" data-path="rename" href="#httpvolume-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="httpvolume-rename-source" data-path="rename.source" href="#httpvolume-rename-source"><code>source</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="httpvolume-rename-target" data-path="rename.target" href="#httpvolume-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`HttpVolume`](#httpvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-mkdir" data-path="mkdir" href="#httpvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="httpvolume-mkdir-path" data-path="mkdir.path" href="#httpvolume-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`HttpVolume`](#httpvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rmdir" data-path="rmdir" href="#httpvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="httpvolume-rmdir-path" data-path="rmdir.path" href="#httpvolume-rmdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listdir`

| [`HttpVolume`](#httpvolume) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-listdir" data-path="listdir" href="#httpvolume-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="httpvolume-listdir-path" data-path="listdir.path" href="#httpvolume-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterdir`

| [`HttpVolume`](#httpvolume) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-iterdir" data-path="iterdir" href="#httpvolume-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterator&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="httpvolume-iterdir-path" data-path="iterdir.path" href="#httpvolume-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `aclose`

| [`HttpVolume`](#httpvolume) · `aclose` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-aclose" data-path="aclose" href="#httpvolume-aclose"><code>aclose()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 在最后一次读取后立即释放连接池。再次访问会按需重新创建。 |

## `stat`

| [`HttpVolume`](#httpvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-stat" data-path="stat" href="#httpvolume-stat"><code>stat()</code></a><br><code class="api-type"><a href="./volumefilestat">VolumeFileStat</a></code><br><small>async · 方法返回</small> | 优先读取 HEAD 的大小与强 ETag。HEAD 不可用时限量读取文件。 |
| <a class="api-member" id="httpvolume-stat-path" data-path="stat.path" href="#httpvolume-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`HttpVolume`](#httpvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-read" data-path="read" href="#httpvolume-read"><code>read()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="httpvolume-read-path" data-path="read.path" href="#httpvolume-read-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-read-max-bytes" data-path="read.max_bytes" href="#httpvolume-read-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 调用约定</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_range`

| [`HttpVolume`](#httpvolume) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-read-range" data-path="read_range" href="#httpvolume-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 按 256 KiB 对齐请求字节区间，校验 Content-Range、长度与版本。同一区间并发读取共享一次下载。 |
| <a class="api-member" id="httpvolume-read-range-path" data-path="read_range.path" href="#httpvolume-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-read-range-offset" data-path="read_range.offset" href="#httpvolume-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="httpvolume-read-range-length" data-path="read_range.length" href="#httpvolume-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## 定义与源码注释

```python
class HttpVolume(Volume):
    """Read authorized HTTP resources via HEAD and bounded, versioned Range requests."""
    def __init__(
        self, files: Mapping[str, str], *, headers: Mapping[str, str] | None = None
    ): ...

    @property
    def range_mode(self) -> Literal["whole", "range", "adaptive"]: ...

    async def listdir(self, path: str) -> list[VolumeEntry]: ...

    async def iterdir(self, path: str) -> AsyncIterator[VolumeEntry]: ...

    async def aclose(self) -> None:
        """Release idle HTTP connections after the last read."""
        ...

    async def stat(self, path: str) -> VolumeFileStat: ...

    async def read(self, path, *, max_bytes=VOLUME_MAX_BYTES): ...

    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...
```

<!-- /api -->
