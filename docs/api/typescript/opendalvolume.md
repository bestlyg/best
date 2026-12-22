---
title: OpenDALVolume · TypeScript API
pageClass: api-reference api-detail
---

# OpenDALVolume {#opendalvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `OpenDALVolume`](../python/opendalvolume)

[OpenDAL 卷](../../volumes/opendal)使用宿主配置连接存储。默认只读。新建和覆盖需要服务端分别支持相应的条件写入。

<!-- api:OpenDALVolume -->

类 · `import { OpenDALVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/opendal.mts#L36)

**方法索引**　[`constructor`](#opendalvolume-constructor) · [`executionView`](#opendalvolume-executionview) · [`listTree`](#opendalvolume-listtree) · [`metadataSizes`](#opendalvolume-metadatasizes) · [`view`](#opendalvolume-view) · [`searchCandidates`](#opendalvolume-searchcandidates) · [`metadataSize`](#opendalvolume-metadatasize) · [`unlink`](#opendalvolume-unlink) · [`rename`](#opendalvolume-rename) · [`rmdir`](#opendalvolume-rmdir) · [`listDir`](#opendalvolume-listdir) · [`iterDir`](#opendalvolume-iterdir) · [`stat`](#opendalvolume-stat) · [`read`](#opendalvolume-read) · [`readRange`](#opendalvolume-readrange) · [`commit`](#opendalvolume-commit) · [`mkdir`](#opendalvolume-mkdir)

## 成员与类型

| [`OpenDALVolume`](#opendalvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-synconly" data-path="syncOnly" href="#opendalvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="opendalvolume-capabilities" data-path="capabilities" href="#opendalvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="opendalvolume-composable" data-path="composable" href="#opendalvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="opendalvolume-rangemode" data-path="rangeMode" href="#opendalvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="opendalvolume-pinsmetadata" data-path="pinsMetadata" href="#opendalvolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`OpenDALVolume`](#opendalvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-constructor" data-path="constructor" href="#opendalvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./opendalvolume">OpenDALVolume</a></code><br><small>构造</small> | 通过可选的 OpenDAL 依赖打开一个存储服务。初始化时检查是否支持请求的能力。 |
| <a class="api-member" id="opendalvolume-constructor-scheme" data-path="constructor.scheme" href="#opendalvolume-constructor-scheme"><code>scheme</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | OpenDAL 服务名，例如 memory 或 s3。必须来自受信配置。 |
| <a class="api-member" id="opendalvolume-constructor-options" data-path="constructor.options" href="#opendalvolume-constructor-options"><code>options</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 传给宿主 Operator 的服务配置。键使用 snake_case，存储凭证不会随卷传给脚本。 |
| <a class="api-member" id="opendalvolume-constructor-opts" data-path="constructor.opts" href="#opendalvolume-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumeoptions">VolumeOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可通过 capabilities 指定允许的卷操作。省略时只允许读与列目录。 |

## `executionView`

| [`OpenDALVolume`](#opendalvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-executionview" data-path="executionView" href="#opendalvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`OpenDALVolume`](#opendalvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-listtree" data-path="listTree" href="#opendalvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="opendalvolume-listtree-path" data-path="listTree.path" href="#opendalvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#opendalvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="opendalvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#opendalvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`OpenDALVolume`](#opendalvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-metadatasizes" data-path="metadataSizes" href="#opendalvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="opendalvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#opendalvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`OpenDALVolume`](#opendalvolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-view" data-path="view" href="#opendalvolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="opendalvolume-view-budget" data-path="view.budget" href="#opendalvolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="opendalvolume-view-root" data-path="view.root" href="#opendalvolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`OpenDALVolume`](#opendalvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-searchcandidates" data-path="searchCandidates" href="#opendalvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="opendalvolume-searchcandidates-path" data-path="searchCandidates.path" href="#opendalvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#opendalvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="opendalvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#opendalvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="opendalvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#opendalvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `metadataSize`

| [`OpenDALVolume`](#opendalvolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-metadatasize" data-path="metadataSize" href="#opendalvolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="opendalvolume-metadatasize-path" data-path="metadataSize.path" href="#opendalvolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `unlink`

| [`OpenDALVolume`](#opendalvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-unlink" data-path="unlink" href="#opendalvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="opendalvolume-unlink-path" data-path="unlink.path" href="#opendalvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`OpenDALVolume`](#opendalvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-rename" data-path="rename" href="#opendalvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="opendalvolume-rename-source" data-path="rename.source" href="#opendalvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="opendalvolume-rename-target" data-path="rename.target" href="#opendalvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `rmdir`

| [`OpenDALVolume`](#opendalvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-rmdir" data-path="rmdir" href="#opendalvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="opendalvolume-rmdir-path" data-path="rmdir.path" href="#opendalvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listDir`

| [`OpenDALVolume`](#opendalvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-listdir" data-path="listDir" href="#opendalvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="opendalvolume-listdir-path" data-path="listDir.path" href="#opendalvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterDir`

| [`OpenDALVolume`](#opendalvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-iterdir" data-path="iterDir" href="#opendalvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="opendalvolume-iterdir-path" data-path="iterDir.path" href="#opendalvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `stat`

| [`OpenDALVolume`](#opendalvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-stat" data-path="stat" href="#opendalvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件字节长度和服务返回的 ETag。缺少 ETag 的文件无法条件覆盖。 |
| <a class="api-member" id="opendalvolume-stat-path" data-path="stat.path" href="#opendalvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`OpenDALVolume`](#opendalvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-read" data-path="read" href="#opendalvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="opendalvolume-read-path" data-path="read.path" href="#opendalvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-read-maxbytes" data-path="read.maxBytes" href="#opendalvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 必填</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `readRange`

| [`OpenDALVolume`](#opendalvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-readrange" data-path="readRange" href="#opendalvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 按偏移和可用长度向服务请求字节范围，超出文件尾返回空字节。 |
| <a class="api-member" id="opendalvolume-readrange-path" data-path="readRange.path" href="#opendalvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-readrange-offset" data-path="readRange.offset" href="#opendalvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="opendalvolume-readrange-length" data-path="readRange.length" href="#opendalvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`OpenDALVolume`](#opendalvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-commit" data-path="commit" href="#opendalvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 创建时要求目标不存在，覆盖时以 ETag 检查版本。不支持所需条件时拒绝写入。 |
| <a class="api-member" id="opendalvolume-commit-path" data-path="commit.path" href="#opendalvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="opendalvolume-commit-content" data-path="commit.content" href="#opendalvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="opendalvolume-commit-version" data-path="commit.version" href="#opendalvolume-commit-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>参数 · `VolumeCommitOptions` 内 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `mkdir`

| [`OpenDALVolume`](#opendalvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="opendalvolume-mkdir" data-path="mkdir" href="#opendalvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 请求服务创建目录或目录标记，需要显式授予 mkdir。 |
| <a class="api-member" id="opendalvolume-mkdir-path" data-path="mkdir.path" href="#opendalvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## 定义与源码注释

```ts
/** Optional host-side Apache OpenDAL adapter. The default is read-only. */
export declare class OpenDALVolume extends Volume {
  constructor(
    scheme: string,
    options?: Record<string, string>,
    opts?: VolumeOptions,
  );
  listDir(path: string): Promise<VolumeEntry[]>;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
  stat(path: string): Promise<VolumeFileStat>;
  read(
    path: string,
    { maxBytes }: VolumeReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
  commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ): Promise<string>;
  mkdir(path: string): Promise<void>;
}
```

<!-- /api -->
