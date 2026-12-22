---
title: DatabaseVolume · TypeScript API
pageClass: api-reference api-detail
---

# DatabaseVolume {#databasevolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `DatabaseVolume`](../python/databasevolume)

[SQLite 文件卷](../../volumes/database)在 SQLite 中按命名空间持久保存文件和版本。默认只读。使用专用库，单文件原子更新，写入受 SQLite 锁约束。

<!-- api:DatabaseVolume -->

类 · `import { DatabaseVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/database.mts#L96)

**方法索引**　[`constructor`](#databasevolume-constructor) · [`executionView`](#databasevolume-executionview) · [`metadataSizes`](#databasevolume-metadatasizes) · [`view`](#databasevolume-view) · [`searchCandidates`](#databasevolume-searchcandidates) · [`listDir`](#databasevolume-listdir) · [`metadataSize`](#databasevolume-metadatasize) · [`listTree`](#databasevolume-listtree) · [`iterDir`](#databasevolume-iterdir) · [`stat`](#databasevolume-stat) · [`read`](#databasevolume-read) · [`readRange`](#databasevolume-readrange) · [`commit`](#databasevolume-commit) · [`mkdir`](#databasevolume-mkdir) · [`unlink`](#databasevolume-unlink) · [`rmdir`](#databasevolume-rmdir) · [`rename`](#databasevolume-rename)

## 成员与类型

| [`DatabaseVolume`](#databasevolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-synconly" data-path="syncOnly" href="#databasevolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="databasevolume-capabilities" data-path="capabilities" href="#databasevolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="databasevolume-composable" data-path="composable" href="#databasevolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="databasevolume-rangemode" data-path="rangeMode" href="#databasevolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="databasevolume-pinsmetadata" data-path="pinsMetadata" href="#databasevolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`DatabaseVolume`](#databasevolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-constructor" data-path="constructor" href="#databasevolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./databasevolume">DatabaseVolume</a></code><br><small>构造</small> | 在 SQLite 中按命名空间持久保存文件和版本。默认只读。使用专用库，单文件原子更新，写入受 SQLite 锁约束。 |
| <a class="api-member" id="databasevolume-constructor-database" data-path="constructor.database" href="#databasevolume-constructor-database"><code>database</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 宿主专用 SQLite 文件的绝对路径。只读实例要求库和表已存在。 |
| <a class="api-member" id="databasevolume-constructor-namespace" data-path="constructor.namespace" href="#databasevolume-constructor-namespace"><code>namespace</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 非空命名空间。同一数据库内按它隔离路径，由宿主负责授权。 |
| <a class="api-member" id="databasevolume-constructor-options" data-path="constructor.options" href="#databasevolume-constructor-options"><code>options</code></a><br><code class="api-type"><a href="./volumeoptions">VolumeOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可通过 capabilities 指定允许的卷操作。省略时只允许读与列目录。 |

## `executionView`

| [`DatabaseVolume`](#databasevolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-executionview" data-path="executionView" href="#databasevolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `metadataSizes`

| [`DatabaseVolume`](#databasevolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-metadatasizes" data-path="metadataSizes" href="#databasevolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="databasevolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#databasevolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`DatabaseVolume`](#databasevolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-view" data-path="view" href="#databasevolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="databasevolume-view-budget" data-path="view.budget" href="#databasevolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="databasevolume-view-root" data-path="view.root" href="#databasevolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`DatabaseVolume`](#databasevolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-searchcandidates" data-path="searchCandidates" href="#databasevolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="databasevolume-searchcandidates-path" data-path="searchCandidates.path" href="#databasevolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#databasevolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="databasevolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#databasevolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="databasevolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#databasevolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `listDir`

| [`DatabaseVolume`](#databasevolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-listdir" data-path="listDir" href="#databasevolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="databasevolume-listdir-path" data-path="listDir.path" href="#databasevolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `metadataSize`

| [`DatabaseVolume`](#databasevolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-metadatasize" data-path="metadataSize" href="#databasevolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="databasevolume-metadatasize-path" data-path="metadataSize.path" href="#databasevolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listTree`

| [`DatabaseVolume`](#databasevolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-listtree" data-path="listTree" href="#databasevolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="databasevolume-listtree-path" data-path="listTree.path" href="#databasevolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-listtree-maxentries" data-path="listTree.maxEntries" href="#databasevolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="databasevolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#databasevolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `iterDir`

| [`DatabaseVolume`](#databasevolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-iterdir" data-path="iterDir" href="#databasevolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="databasevolume-iterdir-path" data-path="iterDir.path" href="#databasevolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `stat`

| [`DatabaseVolume`](#databasevolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-stat" data-path="stat" href="#databasevolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="databasevolume-stat-path" data-path="stat.path" href="#databasevolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`DatabaseVolume`](#databasevolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-read" data-path="read" href="#databasevolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="databasevolume-read-path" data-path="read.path" href="#databasevolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-read-maxbytes" data-path="read.maxBytes" href="#databasevolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `readRange`

| [`DatabaseVolume`](#databasevolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-readrange" data-path="readRange" href="#databasevolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="databasevolume-readrange-path" data-path="readRange.path" href="#databasevolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-readrange-offset" data-path="readRange.offset" href="#databasevolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="databasevolume-readrange-length" data-path="readRange.length" href="#databasevolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`DatabaseVolume`](#databasevolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-commit" data-path="commit" href="#databasevolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="databasevolume-commit-path" data-path="commit.path" href="#databasevolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="databasevolume-commit-content" data-path="commit.content" href="#databasevolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="databasevolume-commit-opts" data-path="commit.opts" href="#databasevolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填</small> | 必须显式给出 version，区分创建和覆盖。 |

## `mkdir`

| [`DatabaseVolume`](#databasevolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-mkdir" data-path="mkdir" href="#databasevolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="databasevolume-mkdir-path" data-path="mkdir.path" href="#databasevolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `unlink`

| [`DatabaseVolume`](#databasevolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-unlink" data-path="unlink" href="#databasevolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="databasevolume-unlink-path" data-path="unlink.path" href="#databasevolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`DatabaseVolume`](#databasevolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-rmdir" data-path="rmdir" href="#databasevolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="databasevolume-rmdir-path" data-path="rmdir.path" href="#databasevolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`DatabaseVolume`](#databasevolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="databasevolume-rename" data-path="rename" href="#databasevolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="databasevolume-rename-source" data-path="rename.source" href="#databasevolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="databasevolume-rename-target" data-path="rename.target" href="#databasevolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## 定义与源码注释

```ts
/** Store files as SQLite blobs in a dedicated database and namespace. */
export declare class DatabaseVolume extends Volume {
  constructor(database: string, namespace: string, options?: VolumeOptions);
  listTree(
    path: string,
    maxEntries: number,
    maxBytes: number,
  ): Promise<ReadonlyMap<string, readonly VolumeEntry[]> | undefined>;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
  stat(path: string): Promise<VolumeFileStat>;
  read(
    path: string,
    { maxBytes }?: VolumeReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
  commit(
    path: string,
    content: Uint8Array,
    opts: VolumeCommitOptions,
  ): Promise<string>;
  mkdir(path: string): Promise<void>;
  unlink(path: string): Promise<void>;
  rmdir(path: string): Promise<void>;
  rename(source: string, target: string): Promise<void>;
}
```

<!-- /api -->
