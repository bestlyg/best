---
title: Volume · TypeScript API
pageClass: api-reference api-detail
---

# Volume {#volume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `Volume`](../python/volume)

[自定义卷](../../volumes/custom)实现相对路径的列举与字节读取。根目录用空字符串表示，用 [`VolumeEntry`](./volumeentry) 的 `type` 区分目录和文件。默认元数据和范围读取会先读完整文件。写操作默认拒绝，开放写入时同时实现版本校验与对应的能力标记。

<!-- api:Volume -->

类 · `import { Volume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L96)

**方法索引**　[`executionView`](#volume-executionview) · [`listTree`](#volume-listtree) · [`metadataSizes`](#volume-metadatasizes) · [`view`](#volume-view) · [`searchCandidates`](#volume-searchcandidates) · [`listDir`](#volume-listdir) · [`iterDir`](#volume-iterdir) · [`read`](#volume-read) · [`metadataSize`](#volume-metadatasize) · [`stat`](#volume-stat) · [`readRange`](#volume-readrange) · [`commit`](#volume-commit) · [`unlink`](#volume-unlink) · [`rename`](#volume-rename) · [`mkdir`](#volume-mkdir) · [`rmdir`](#volume-rmdir)

## 成员与类型

| [`Volume`](#volume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-synconly" data-path="syncOnly" href="#volume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="volume-capabilities" data-path="capabilities" href="#volume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="volume-composable" data-path="composable" href="#volume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="volume-rangemode" data-path="rangeMode" href="#volume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="volume-pinsmetadata" data-path="pinsMetadata" href="#volume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 当前视图是否对后续读取固定元数据版本。 |

## `executionView`

| [`Volume`](#volume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-executionview" data-path="executionView" href="#volume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`Volume`](#volume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-listtree" data-path="listTree" href="#volume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="volume-listtree-path" data-path="listTree.path" href="#volume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-listtree-maxentries" data-path="listTree.maxEntries" href="#volume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="volume-listtree-maxbytes" data-path="listTree.maxBytes" href="#volume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`Volume`](#volume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-metadatasizes" data-path="metadataSizes" href="#volume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="volume-metadatasizes-paths" data-path="metadataSizes.paths" href="#volume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`Volume`](#volume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-view" data-path="view" href="#volume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="volume-view-budget" data-path="view.budget" href="#volume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="volume-view-root" data-path="view.root" href="#volume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`Volume`](#volume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-searchcandidates" data-path="searchCandidates" href="#volume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="volume-searchcandidates-path" data-path="searchCandidates.path" href="#volume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-searchcandidates-glob" data-path="searchCandidates.glob" href="#volume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="volume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#volume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="volume-searchcandidates-limit" data-path="searchCandidates.limit" href="#volume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 候选路径数量上限。 |

## `listDir`

| [`Volume`](#volume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-listdir" data-path="listDir" href="#volume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="volume-listdir-path" data-path="listDir.path" href="#volume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterDir`

| [`Volume`](#volume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-iterdir" data-path="iterDir" href="#volume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="volume-iterdir-path" data-path="iterDir.path" href="#volume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`Volume`](#volume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-read" data-path="read" href="#volume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="volume-read-path" data-path="read.path" href="#volume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-read-options" data-path="read.options" href="#volume-read-options"><code>options</code></a><br><code class="api-type"><a href="./volumereadoptions">VolumeReadOptions</a></code><br><small>参数 · 必填</small> | 传入 maxBytes 控制可读的字节上限。 |

## `metadataSize`

| [`Volume`](#volume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-metadatasize" data-path="metadataSize" href="#volume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="volume-metadatasize-path" data-path="metadataSize.path" href="#volume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`Volume`](#volume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-stat" data-path="stat" href="#volume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="volume-stat-path" data-path="stat.path" href="#volume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `readRange`

| [`Volume`](#volume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-readrange" data-path="readRange" href="#volume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="volume-readrange-path" data-path="readRange.path" href="#volume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-readrange-offset" data-path="readRange.offset" href="#volume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="volume-readrange-length" data-path="readRange.length" href="#volume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`Volume`](#volume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-commit" data-path="commit" href="#volume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="volume-commit-path" data-path="commit.path" href="#volume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="volume-commit-content" data-path="commit.content" href="#volume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="volume-commit-opts" data-path="commit.opts" href="#volume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`Volume`](#volume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-unlink" data-path="unlink" href="#volume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="volume-unlink-path" data-path="unlink.path" href="#volume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`Volume`](#volume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rename" data-path="rename" href="#volume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="volume-rename-source" data-path="rename.source" href="#volume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="volume-rename-target" data-path="rename.target" href="#volume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`Volume`](#volume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-mkdir" data-path="mkdir" href="#volume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="volume-mkdir-path" data-path="mkdir.path" href="#volume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`Volume`](#volume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volume-rmdir" data-path="rmdir" href="#volume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="volume-rmdir-path" data-path="rmdir.path" href="#volume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## 定义与源码注释

```ts
/** Host-side file provider. Paths are relative. List the root with an empty string. */
export declare abstract class Volume {
  get syncOnly(): boolean;
  capabilities: VolumeCapabilities;
  get composable(): boolean;
  /** Read strategy for file providers. Adaptive readers can require a whole-file reservation. */
  get rangeMode(): "whole" | "range" | "adaptive";
  /** Return a reader shared by this source's live callbacks in one execution. */
  executionView(): Volume;
  /** Complete listings keyed by "" for the requested path and immediate subdirectory names. Decline oversized batches. */
  listTree(
    path: string,
    maxEntries: number,
    maxBytes: number,
  ): Promise<ReadonlyMap<string, readonly VolumeEntry[]> | undefined>;
  /** Return byte sizes in input order, or undefined to let the SDK query individual files. */
  metadataSizes(
    paths: readonly string[],
  ): Promise<readonly (number | undefined)[] | undefined>;
  view(budget: Budget, root: string): Volume;
  get pinsMetadata(): boolean;
  /** Return candidate files relative to the search directory. The caller rechecks permissions and matches. */
  searchCandidates(
    path: string,
    glob: string,
    pattern: string | undefined,
    limit: number,
  ): AsyncIterable<string> | undefined;
  abstract listDir(path: string): Promise<VolumeEntry[]>;
  /** Stream children to the VFS. Paged providers can override this method. */
  iterDir(path: string): AsyncIterable<VolumeEntry>;
  abstract read(
    path: string,
    options: VolumeReadOptions,
  ): Promise<Uint8Array>;
  metadataSize(path: string): Promise<number | undefined>;
  stat(path: string): Promise<VolumeFileStat>;
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
  /** Compare the supplied version before replacing data. A missing version requests creation only. */
  commit(
    path: string,
    content: Uint8Array,
    opts: VolumeCommitOptions,
  ): Promise<string>;
  unlink(path: string): Promise<void>;
  rename(source: string, target: string): Promise<void>;
  mkdir(path: string): Promise<void>;
  rmdir(path: string): Promise<void>;
}
```

<!-- /api -->
