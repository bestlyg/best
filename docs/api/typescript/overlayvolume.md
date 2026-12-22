---
title: OverlayVolume · TypeScript API
pageClass: api-reference api-detail
---

# OverlayVolume {#overlayvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `OverlayVolume`](../python/overlayvolume)

[写时复制卷](../../volumes/overlay)保留私有文件修改和删除记录，原卷不变。限定已有目录。无改名、建删目录或自动合并，修改随实例释放。

<!-- api:OverlayVolume -->

类 · `import { OverlayVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/views.mts#L310)

**方法索引**　[`constructor`](#overlayvolume-constructor) · [`executionView`](#overlayvolume-executionview) · [`listTree`](#overlayvolume-listtree) · [`metadataSizes`](#overlayvolume-metadatasizes) · [`view`](#overlayvolume-view) · [`searchCandidates`](#overlayvolume-searchcandidates) · [`listDir`](#overlayvolume-listdir) · [`metadataSize`](#overlayvolume-metadatasize) · [`rename`](#overlayvolume-rename) · [`mkdir`](#overlayvolume-mkdir) · [`rmdir`](#overlayvolume-rmdir) · [`stat`](#overlayvolume-stat) · [`iterDir`](#overlayvolume-iterdir) · [`read`](#overlayvolume-read) · [`readRange`](#overlayvolume-readrange) · [`commit`](#overlayvolume-commit) · [`unlink`](#overlayvolume-unlink)

## 成员与类型

| [`OverlayVolume`](#overlayvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-synconly" data-path="syncOnly" href="#overlayvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="overlayvolume-composable" data-path="composable" href="#overlayvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="overlayvolume-rangemode" data-path="rangeMode" href="#overlayvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="overlayvolume-pinsmetadata" data-path="pinsMetadata" href="#overlayvolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |
| <a class="api-member" id="overlayvolume-capabilities" data-path="capabilities" href="#overlayvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |

## `constructor`

| [`OverlayVolume`](#overlayvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-constructor" data-path="constructor" href="#overlayvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./overlayvolume">OverlayVolume</a></code><br><small>构造</small> | 保留私有文件修改和删除记录，原卷不变。限定已有目录。无改名、建删目录或自动合并，修改随实例释放。 |
| <a class="api-member" id="overlayvolume-constructor-lower" data-path="constructor.lower" href="#overlayvolume-constructor-lower"><code>lower</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 内容稳定且可读可列举的底层卷。创建新副本时可再次引用它。 |
| <a class="api-member" id="overlayvolume-constructor-maxbytes" data-path="constructor.maxBytes" href="#overlayvolume-constructor-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `8 << 20`</small> | 覆盖内容和修改记录的合计预算。每个修改路径另计 192 字节和 UTF-8 路径长度。默认 8 MiB，最大 64 MiB。 |

## `executionView`

| [`OverlayVolume`](#overlayvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-executionview" data-path="executionView" href="#overlayvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`OverlayVolume`](#overlayvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-listtree" data-path="listTree" href="#overlayvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="overlayvolume-listtree-path" data-path="listTree.path" href="#overlayvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#overlayvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="overlayvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#overlayvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`OverlayVolume`](#overlayvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-metadatasizes" data-path="metadataSizes" href="#overlayvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="overlayvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#overlayvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`OverlayVolume`](#overlayvolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-view" data-path="view" href="#overlayvolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="overlayvolume-view-budget" data-path="view.budget" href="#overlayvolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="overlayvolume-view-root" data-path="view.root" href="#overlayvolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`OverlayVolume`](#overlayvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-searchcandidates" data-path="searchCandidates" href="#overlayvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="overlayvolume-searchcandidates-path" data-path="searchCandidates.path" href="#overlayvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#overlayvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="overlayvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#overlayvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="overlayvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#overlayvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `listDir`

| [`OverlayVolume`](#overlayvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-listdir" data-path="listDir" href="#overlayvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="overlayvolume-listdir-path" data-path="listDir.path" href="#overlayvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `metadataSize`

| [`OverlayVolume`](#overlayvolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-metadatasize" data-path="metadataSize" href="#overlayvolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="overlayvolume-metadatasize-path" data-path="metadataSize.path" href="#overlayvolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`OverlayVolume`](#overlayvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-rename" data-path="rename" href="#overlayvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="overlayvolume-rename-source" data-path="rename.source" href="#overlayvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="overlayvolume-rename-target" data-path="rename.target" href="#overlayvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`OverlayVolume`](#overlayvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-mkdir" data-path="mkdir" href="#overlayvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="overlayvolume-mkdir-path" data-path="mkdir.path" href="#overlayvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`OverlayVolume`](#overlayvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-rmdir" data-path="rmdir" href="#overlayvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="overlayvolume-rmdir-path" data-path="rmdir.path" href="#overlayvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`OverlayVolume`](#overlayvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-stat" data-path="stat" href="#overlayvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="overlayvolume-stat-path" data-path="stat.path" href="#overlayvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `iterDir`

| [`OverlayVolume`](#overlayvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-iterdir" data-path="iterDir" href="#overlayvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="overlayvolume-iterdir-path" data-path="iterDir.path" href="#overlayvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`OverlayVolume`](#overlayvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-read" data-path="read" href="#overlayvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBufferLike&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="overlayvolume-read-path" data-path="read.path" href="#overlayvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-read-opts" data-path="read.opts" href="#overlayvolume-read-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumereadoptions">VolumeReadOptions</a></code><br><small>参数 · 可选 · 默认 `{ maxBytes: VOLUME_MAX_BYTES }`</small> | 用 maxBytes 限制单次读取字节数。 |

## `readRange`

| [`OverlayVolume`](#overlayvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-readrange" data-path="readRange" href="#overlayvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="overlayvolume-readrange-path" data-path="readRange.path" href="#overlayvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-readrange-offset" data-path="readRange.offset" href="#overlayvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="overlayvolume-readrange-length" data-path="readRange.length" href="#overlayvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`OverlayVolume`](#overlayvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-commit" data-path="commit" href="#overlayvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;&#96;${string}-${string}-${string}-${string}-${string}&#96;&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="overlayvolume-commit-path" data-path="commit.path" href="#overlayvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="overlayvolume-commit-content" data-path="commit.content" href="#overlayvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="overlayvolume-commit-opts" data-path="commit.opts" href="#overlayvolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`OverlayVolume`](#overlayvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="overlayvolume-unlink" data-path="unlink" href="#overlayvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="overlayvolume-unlink-path" data-path="unlink.path" href="#overlayvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## 定义与源码注释

```ts
/** Keep bounded, private file edits and deletions over a stable lower tree. */
export declare class OverlayVolume extends Volume {
  capabilities: VolumeCapabilities;
  constructor(lower: Volume, maxBytes?: number);
  stat(path: string): Promise<VolumeFileStat>;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
  read(
    path: string,
    opts?: VolumeReadOptions,
  ): Promise<Uint8Array<ArrayBufferLike>>;
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
  commit(
    path: string,
    content: Uint8Array,
    opts: VolumeCommitOptions,
  ): Promise<`${string}-${string}-${string}-${string}-${string}`>;
  unlink(path: string): Promise<void>;
}
```

<!-- /api -->
