---
title: ArchiveVolume · TypeScript API
pageClass: api-reference api-detail
---

# ArchiveVolume {#archivevolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `ArchiveVolume`](../python/archivevolume)

[ZIP 归档卷](../../volumes/archive)直接查看内存中的 ZIP，保留空目录。首次访问建立目录索引，读取时才解压并校验选中的文件。只读，解压后累计最多 32 MiB。

读取 ZIP 前运行 `pnpm add yauzl@^3.4.0`。首次访问归档时加载。

<!-- api:ArchiveVolume -->

类 · `import { ArchiveVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/archives.mts#L27)

**方法索引**　[`constructor`](#archivevolume-constructor) · [`executionView`](#archivevolume-executionview) · [`listTree`](#archivevolume-listtree) · [`metadataSizes`](#archivevolume-metadatasizes) · [`view`](#archivevolume-view) · [`searchCandidates`](#archivevolume-searchcandidates) · [`listDir`](#archivevolume-listdir) · [`iterDir`](#archivevolume-iterdir) · [`metadataSize`](#archivevolume-metadatasize) · [`stat`](#archivevolume-stat) · [`commit`](#archivevolume-commit) · [`unlink`](#archivevolume-unlink) · [`rename`](#archivevolume-rename) · [`mkdir`](#archivevolume-mkdir) · [`rmdir`](#archivevolume-rmdir) · [`read`](#archivevolume-read) · [`readRange`](#archivevolume-readrange)

## 成员与类型

| [`ArchiveVolume`](#archivevolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-synconly" data-path="syncOnly" href="#archivevolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="archivevolume-capabilities" data-path="capabilities" href="#archivevolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="archivevolume-composable" data-path="composable" href="#archivevolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="archivevolume-rangemode" data-path="rangeMode" href="#archivevolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="archivevolume-pinsmetadata" data-path="pinsMetadata" href="#archivevolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`ArchiveVolume`](#archivevolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-constructor" data-path="constructor" href="#archivevolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./archivevolume">ArchiveVolume</a></code><br><small>构造</small> | 直接查看内存中的 ZIP，保留空目录。首次访问只建立目录索引，读取文件时解压并校验该条目。只读，解压后累计最多 32 MiB。 |
| <a class="api-member" id="archivevolume-constructor-data" data-path="constructor.data" href="#archivevolume-constructor-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 完整 ZIP 字节，输入最多 64 MiB。首次访问时统一检查路径、条目类型、数量和解压大小。 |

## `executionView`

| [`ArchiveVolume`](#archivevolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-executionview" data-path="executionView" href="#archivevolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`ArchiveVolume`](#archivevolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-listtree" data-path="listTree" href="#archivevolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="archivevolume-listtree-path" data-path="listTree.path" href="#archivevolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-listtree-maxentries" data-path="listTree.maxEntries" href="#archivevolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="archivevolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#archivevolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`ArchiveVolume`](#archivevolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-metadatasizes" data-path="metadataSizes" href="#archivevolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="archivevolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#archivevolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`ArchiveVolume`](#archivevolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-view" data-path="view" href="#archivevolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="archivevolume-view-budget" data-path="view.budget" href="#archivevolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="archivevolume-view-root" data-path="view.root" href="#archivevolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`ArchiveVolume`](#archivevolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-searchcandidates" data-path="searchCandidates" href="#archivevolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="archivevolume-searchcandidates-path" data-path="searchCandidates.path" href="#archivevolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#archivevolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="archivevolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#archivevolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="archivevolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#archivevolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `listDir`

| [`ArchiveVolume`](#archivevolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-listdir" data-path="listDir" href="#archivevolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="archivevolume-listdir-path" data-path="listDir.path" href="#archivevolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterDir`

| [`ArchiveVolume`](#archivevolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-iterdir" data-path="iterDir" href="#archivevolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="archivevolume-iterdir-path" data-path="iterDir.path" href="#archivevolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `metadataSize`

| [`ArchiveVolume`](#archivevolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-metadatasize" data-path="metadataSize" href="#archivevolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="archivevolume-metadatasize-path" data-path="metadataSize.path" href="#archivevolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`ArchiveVolume`](#archivevolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-stat" data-path="stat" href="#archivevolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="archivevolume-stat-path" data-path="stat.path" href="#archivevolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `commit`

| [`ArchiveVolume`](#archivevolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-commit" data-path="commit" href="#archivevolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="archivevolume-commit-path" data-path="commit.path" href="#archivevolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-commit-content" data-path="commit.content" href="#archivevolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="archivevolume-commit-opts" data-path="commit.opts" href="#archivevolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`ArchiveVolume`](#archivevolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-unlink" data-path="unlink" href="#archivevolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="archivevolume-unlink-path" data-path="unlink.path" href="#archivevolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`ArchiveVolume`](#archivevolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-rename" data-path="rename" href="#archivevolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="archivevolume-rename-source" data-path="rename.source" href="#archivevolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="archivevolume-rename-target" data-path="rename.target" href="#archivevolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`ArchiveVolume`](#archivevolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-mkdir" data-path="mkdir" href="#archivevolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="archivevolume-mkdir-path" data-path="mkdir.path" href="#archivevolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`ArchiveVolume`](#archivevolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-rmdir" data-path="rmdir" href="#archivevolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="archivevolume-rmdir-path" data-path="rmdir.path" href="#archivevolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`ArchiveVolume`](#archivevolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-read" data-path="read" href="#archivevolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="archivevolume-read-path" data-path="read.path" href="#archivevolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-read-maxbytes" data-path="read.maxBytes" href="#archivevolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `readRange`

| [`ArchiveVolume`](#archivevolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="archivevolume-readrange" data-path="readRange" href="#archivevolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="archivevolume-readrange-path" data-path="readRange.path" href="#archivevolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="archivevolume-readrange-offset" data-path="readRange.offset" href="#archivevolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="archivevolume-readrange-length" data-path="readRange.length" href="#archivevolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## 定义与源码注释

```ts
/** Read a validated ZIP in memory without extracting paths on the host. */
export declare class ArchiveVolume extends Volume {
  constructor(data: Uint8Array);
  read(
    path: string,
    { maxBytes }?: VolumeReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
}
```

<!-- /api -->
