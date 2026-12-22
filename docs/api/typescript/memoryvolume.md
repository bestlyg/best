---
title: MemoryVolume · TypeScript API
pageClass: api-reference api-detail
---

# MemoryVolume {#memoryvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `MemoryVolume`](../python/memoryvolume)

以相对路径到内容的映射初始化[内存卷](../../volumes/memory)，文本按 UTF-8 编码。默认只读。复用同一可写对象会共享后续修改。需要任务隔离时为每个会话创建新卷。

<!-- api:MemoryVolume -->

类 · `import { MemoryVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L189)

**方法索引**　[`constructor`](#memoryvolume-constructor) · [`executionView`](#memoryvolume-executionview) · [`listTree`](#memoryvolume-listtree) · [`metadataSizes`](#memoryvolume-metadatasizes) · [`view`](#memoryvolume-view) · [`searchCandidates`](#memoryvolume-searchcandidates) · [`iterDir`](#memoryvolume-iterdir) · [`stat`](#memoryvolume-stat) · [`readRange`](#memoryvolume-readrange) · [`lookup`](#memoryvolume-lookup) · [`metadataSize`](#memoryvolume-metadatasize) · [`children`](#memoryvolume-children) · [`listDir`](#memoryvolume-listdir) · [`read`](#memoryvolume-read) · [`commit`](#memoryvolume-commit) · [`unlink`](#memoryvolume-unlink) · [`mkdir`](#memoryvolume-mkdir) · [`rmdir`](#memoryvolume-rmdir) · [`rename`](#memoryvolume-rename)

## 成员与类型

| [`MemoryVolume`](#memoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-capabilities" data-path="capabilities" href="#memoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="memoryvolume-composable" data-path="composable" href="#memoryvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="memoryvolume-pinsmetadata" data-path="pinsMetadata" href="#memoryvolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |
| <a class="api-member" id="memoryvolume-synconly" data-path="syncOnly" href="#memoryvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="memoryvolume-rangemode" data-path="rangeMode" href="#memoryvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `constructor`

| [`MemoryVolume`](#memoryvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-constructor" data-path="constructor" href="#memoryvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./memoryvolume">MemoryVolume</a></code><br><small>构造</small> | 建立内存文件树。释放最后一个引用后数据不会持久保存。 |
| <a class="api-member" id="memoryvolume-constructor-files" data-path="constructor.files" href="#memoryvolume-constructor-files"><code>files</code></a><br><code class="api-type">Record&lt;string, string &#124; Uint8Array&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 卷内相对路径到文本或字节内容的映射。默认空，文本按 UTF-8 编码并自动建立父目录。 |
| <a class="api-member" id="memoryvolume-constructor-opts" data-path="constructor.opts" href="#memoryvolume-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumeoptions">VolumeOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 可通过 capabilities 指定允许的卷操作。省略时只允许读与列目录。 |

## `executionView`

| [`MemoryVolume`](#memoryvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-executionview" data-path="executionView" href="#memoryvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`MemoryVolume`](#memoryvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-listtree" data-path="listTree" href="#memoryvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="memoryvolume-listtree-path" data-path="listTree.path" href="#memoryvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#memoryvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="memoryvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#memoryvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`MemoryVolume`](#memoryvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-metadatasizes" data-path="metadataSizes" href="#memoryvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="memoryvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#memoryvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`MemoryVolume`](#memoryvolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-view" data-path="view" href="#memoryvolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="memoryvolume-view-budget" data-path="view.budget" href="#memoryvolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="memoryvolume-view-root" data-path="view.root" href="#memoryvolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`MemoryVolume`](#memoryvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-searchcandidates" data-path="searchCandidates" href="#memoryvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="memoryvolume-searchcandidates-path" data-path="searchCandidates.path" href="#memoryvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#memoryvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="memoryvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#memoryvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="memoryvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#memoryvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `iterDir`

| [`MemoryVolume`](#memoryvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-iterdir" data-path="iterDir" href="#memoryvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="memoryvolume-iterdir-path" data-path="iterDir.path" href="#memoryvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `stat`

| [`MemoryVolume`](#memoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-stat" data-path="stat" href="#memoryvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="memoryvolume-stat-path" data-path="stat.path" href="#memoryvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `readRange`

| [`MemoryVolume`](#memoryvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-readrange" data-path="readRange" href="#memoryvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="memoryvolume-readrange-path" data-path="readRange.path" href="#memoryvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-readrange-offset" data-path="readRange.offset" href="#memoryvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="memoryvolume-readrange-length" data-path="readRange.length" href="#memoryvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `lookup`

| [`MemoryVolume`](#memoryvolume) · `lookup` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-lookup" data-path="lookup" href="#memoryvolume-lookup"><code>lookup()</code></a><br><code class="api-type"><a href="./volumeentry">VolumeEntry</a> &#124; undefined</code><br><small>方法返回</small> | 读取给定父目录下的单条元数据，找不到时返回未定义。 |
| <a class="api-member" id="memoryvolume-lookup-parent" data-path="lookup.parent" href="#memoryvolume-lookup-parent"><code>parent</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内父目录，空串表示根目录。 |
| <a class="api-member" id="memoryvolume-lookup-name" data-path="lookup.name" href="#memoryvolume-lookup-name"><code>name</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 单个文件或目录名称。 |

## `metadataSize`

| [`MemoryVolume`](#memoryvolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-metadatasize" data-path="metadataSize" href="#memoryvolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number&gt;</code><br><small>方法返回</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="memoryvolume-metadatasize-path" data-path="metadataSize.path" href="#memoryvolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `children`

| [`MemoryVolume`](#memoryvolume) · `children` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-children" data-path="children" href="#memoryvolume-children"><code>children()</code></a><br><code class="api-type">Iterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 遍历直接子项，不递归读取内容。 |
| <a class="api-member" id="memoryvolume-children-path" data-path="children.path" href="#memoryvolume-children-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listDir`

| [`MemoryVolume`](#memoryvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-listdir" data-path="listDir" href="#memoryvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="memoryvolume-listdir-path" data-path="listDir.path" href="#memoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`MemoryVolume`](#memoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-read" data-path="read" href="#memoryvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="memoryvolume-read-path" data-path="read.path" href="#memoryvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-read-maxbytes" data-path="read.maxBytes" href="#memoryvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `commit`

| [`MemoryVolume`](#memoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-commit" data-path="commit" href="#memoryvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="memoryvolume-commit-path" data-path="commit.path" href="#memoryvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="memoryvolume-commit-content" data-path="commit.content" href="#memoryvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="memoryvolume-commit-version" data-path="commit.version" href="#memoryvolume-commit-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>参数 · `VolumeCommitOptions` 内 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `unlink`

| [`MemoryVolume`](#memoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-unlink" data-path="unlink" href="#memoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="memoryvolume-unlink-path" data-path="unlink.path" href="#memoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `mkdir`

| [`MemoryVolume`](#memoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-mkdir" data-path="mkdir" href="#memoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="memoryvolume-mkdir-path" data-path="mkdir.path" href="#memoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`MemoryVolume`](#memoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rmdir" data-path="rmdir" href="#memoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="memoryvolume-rmdir-path" data-path="rmdir.path" href="#memoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`MemoryVolume`](#memoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="memoryvolume-rename" data-path="rename" href="#memoryvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="memoryvolume-rename-source" data-path="rename.source" href="#memoryvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="memoryvolume-rename-target" data-path="rename.target" href="#memoryvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## 定义与源码注释

```ts
/** An in-memory file tree with content-based versions. Share an instance only within one trust domain. */
export declare class MemoryVolume extends Volume {
  get syncOnly(): boolean;
  constructor(
    files?: Record<string, string | Uint8Array>,
    opts?: VolumeOptions,
  );
  stat(path: string): Promise<VolumeFileStat>;
  get rangeMode(): "whole" | "range" | "adaptive";
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
  lookup(parent: string, name: string): VolumeEntry | undefined;
  metadataSize(path: string): Promise<number>;
  children(path: string): Iterable<VolumeEntry>;
  listDir(path: string): Promise<VolumeEntry[]>;
  read(
    path: string,
    { maxBytes }?: VolumeReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
  commit(
    path: string,
    content: Uint8Array,
    { version }: VolumeCommitOptions,
  ): Promise<string>;
  unlink(path: string): Promise<void>;
  mkdir(path: string): Promise<void>;
  rmdir(path: string): Promise<void>;
  rename(source: string, target: string): Promise<void>;
}
```

<!-- /api -->
