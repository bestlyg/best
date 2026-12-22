---
title: SubVolume · TypeScript API
pageClass: api-reference api-detail
---

# SubVolume {#subvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `SubVolume`](../python/subvolume)

[子目录卷](../../volumes/sub)将来源卷中的一个目录作为只读根。该目录下后续新增的文件也可见，需授权整棵子树。

<!-- api:SubVolume -->

类 · `import { SubVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/views.mts#L163)

**方法索引**　[`constructor`](#subvolume-constructor) · [`executionView`](#subvolume-executionview) · [`listTree`](#subvolume-listtree) · [`metadataSizes`](#subvolume-metadatasizes) · [`view`](#subvolume-view) · [`listDir`](#subvolume-listdir) · [`read`](#subvolume-read) · [`metadataSize`](#subvolume-metadatasize) · [`stat`](#subvolume-stat) · [`readRange`](#subvolume-readrange) · [`commit`](#subvolume-commit) · [`unlink`](#subvolume-unlink) · [`rename`](#subvolume-rename) · [`mkdir`](#subvolume-mkdir) · [`rmdir`](#subvolume-rmdir) · [`searchCandidates`](#subvolume-searchcandidates) · [`iterDir`](#subvolume-iterdir)

## 成员与类型

| [`SubVolume`](#subvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-synconly" data-path="syncOnly" href="#subvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="subvolume-capabilities" data-path="capabilities" href="#subvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="subvolume-composable" data-path="composable" href="#subvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="subvolume-rangemode" data-path="rangeMode" href="#subvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="subvolume-pinsmetadata" data-path="pinsMetadata" href="#subvolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`SubVolume`](#subvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-constructor" data-path="constructor" href="#subvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./subvolume">SubVolume</a></code><br><small>构造</small> | 将来源卷中的一个目录作为只读根。该目录下后续新增的文件也可见，需授权整棵子树。 |
| <a class="api-member" id="subvolume-constructor-volume" data-path="constructor.volume" href="#subvolume-constructor-volume"><code>volume</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 可读且可列举的来源卷，不能嵌套 bind。 |
| <a class="api-member" id="subvolume-constructor-prefix" data-path="constructor.prefix" href="#subvolume-constructor-prefix"><code>prefix</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 来源卷下非空目录的相对路径，例如 reports/2026。 |

## `executionView`

| [`SubVolume`](#subvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-executionview" data-path="executionView" href="#subvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`SubVolume`](#subvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-listtree" data-path="listTree" href="#subvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="subvolume-listtree-path" data-path="listTree.path" href="#subvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#subvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="subvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#subvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`SubVolume`](#subvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-metadatasizes" data-path="metadataSizes" href="#subvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="subvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#subvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`SubVolume`](#subvolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-view" data-path="view" href="#subvolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="subvolume-view-budget" data-path="view.budget" href="#subvolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="subvolume-view-root" data-path="view.root" href="#subvolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `listDir`

| [`SubVolume`](#subvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-listdir" data-path="listDir" href="#subvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="subvolume-listdir-path" data-path="listDir.path" href="#subvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`SubVolume`](#subvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-read" data-path="read" href="#subvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="subvolume-read-path" data-path="read.path" href="#subvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-read-options" data-path="read.options" href="#subvolume-read-options"><code>options</code></a><br><code class="api-type"><a href="./volumereadoptions">VolumeReadOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 传入 maxBytes 控制可读的字节上限。 |

## `metadataSize`

| [`SubVolume`](#subvolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-metadatasize" data-path="metadataSize" href="#subvolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="subvolume-metadatasize-path" data-path="metadataSize.path" href="#subvolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`SubVolume`](#subvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-stat" data-path="stat" href="#subvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="subvolume-stat-path" data-path="stat.path" href="#subvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `readRange`

| [`SubVolume`](#subvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-readrange" data-path="readRange" href="#subvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="subvolume-readrange-path" data-path="readRange.path" href="#subvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-readrange-offset" data-path="readRange.offset" href="#subvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="subvolume-readrange-length" data-path="readRange.length" href="#subvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`SubVolume`](#subvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-commit" data-path="commit" href="#subvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="subvolume-commit-path" data-path="commit.path" href="#subvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-commit-content" data-path="commit.content" href="#subvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="subvolume-commit-opts" data-path="commit.opts" href="#subvolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`SubVolume`](#subvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-unlink" data-path="unlink" href="#subvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="subvolume-unlink-path" data-path="unlink.path" href="#subvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`SubVolume`](#subvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-rename" data-path="rename" href="#subvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="subvolume-rename-source" data-path="rename.source" href="#subvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="subvolume-rename-target" data-path="rename.target" href="#subvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`SubVolume`](#subvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-mkdir" data-path="mkdir" href="#subvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="subvolume-mkdir-path" data-path="mkdir.path" href="#subvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`SubVolume`](#subvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-rmdir" data-path="rmdir" href="#subvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="subvolume-rmdir-path" data-path="rmdir.path" href="#subvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `searchCandidates`

| [`SubVolume`](#subvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-searchcandidates" data-path="searchCandidates" href="#subvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="subvolume-searchcandidates-path" data-path="searchCandidates.path" href="#subvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="subvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#subvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="subvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#subvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="subvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#subvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 候选路径数量上限。 |

## `iterDir`

| [`SubVolume`](#subvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="subvolume-iterdir" data-path="iterDir" href="#subvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="subvolume-iterdir-path" data-path="iterDir.path" href="#subvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## 定义与源码注释

```ts
/** Expose a single relative directory of a source as a read-only root. */
export declare class SubVolume extends Volume {
  constructor(volume: Volume, prefix: string);
  searchCandidates(
    path: string,
    glob: string,
    pattern: string | undefined,
    limit: number,
  ): AsyncIterable<string> | undefined;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
}
```

<!-- /api -->
