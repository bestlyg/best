---
title: CompositeVolume · TypeScript API
pageClass: api-reference api-detail
---

# CompositeVolume {#compositevolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `CompositeVolume`](../python/compositevolume)

[组合卷](../../volumes/composite)把多个来源放到互不重叠的一级子目录。只读。每个目录绑定一个卷，不合并同名路径。

<!-- api:CompositeVolume -->

类 · `import { CompositeVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/views.mts#L189)

**方法索引**　[`constructor`](#compositevolume-constructor) · [`executionView`](#compositevolume-executionview) · [`listTree`](#compositevolume-listtree) · [`metadataSizes`](#compositevolume-metadatasizes) · [`view`](#compositevolume-view) · [`listDir`](#compositevolume-listdir) · [`read`](#compositevolume-read) · [`metadataSize`](#compositevolume-metadatasize) · [`readRange`](#compositevolume-readrange) · [`commit`](#compositevolume-commit) · [`unlink`](#compositevolume-unlink) · [`rename`](#compositevolume-rename) · [`mkdir`](#compositevolume-mkdir) · [`rmdir`](#compositevolume-rmdir) · [`stat`](#compositevolume-stat) · [`searchCandidates`](#compositevolume-searchcandidates) · [`iterDir`](#compositevolume-iterdir)

## 成员与类型

| [`CompositeVolume`](#compositevolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-synconly" data-path="syncOnly" href="#compositevolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="compositevolume-capabilities" data-path="capabilities" href="#compositevolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="compositevolume-composable" data-path="composable" href="#compositevolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="compositevolume-rangemode" data-path="rangeMode" href="#compositevolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="compositevolume-pinsmetadata" data-path="pinsMetadata" href="#compositevolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`CompositeVolume`](#compositevolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-constructor" data-path="constructor" href="#compositevolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./compositevolume">CompositeVolume</a></code><br><small>构造</small> | 把多个来源放到互不重叠的一级子目录。只读。每个目录绑定一个卷，不合并同名路径。 |
| <a class="api-member" id="compositevolume-constructor-children" data-path="constructor.children" href="#compositevolume-constructor-children"><code>children</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, <a href="./volume">Volume</a>&gt;&gt;</code><br><small>参数 · 必填</small> | 单段目录名到来源卷的映射。各卷需要允许读取和列举，不接受 bind 目录。 |

## `executionView`

| [`CompositeVolume`](#compositevolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-executionview" data-path="executionView" href="#compositevolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`CompositeVolume`](#compositevolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-listtree" data-path="listTree" href="#compositevolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="compositevolume-listtree-path" data-path="listTree.path" href="#compositevolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-listtree-maxentries" data-path="listTree.maxEntries" href="#compositevolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="compositevolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#compositevolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`CompositeVolume`](#compositevolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-metadatasizes" data-path="metadataSizes" href="#compositevolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="compositevolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#compositevolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`CompositeVolume`](#compositevolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-view" data-path="view" href="#compositevolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="compositevolume-view-budget" data-path="view.budget" href="#compositevolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="compositevolume-view-root" data-path="view.root" href="#compositevolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `listDir`

| [`CompositeVolume`](#compositevolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-listdir" data-path="listDir" href="#compositevolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="compositevolume-listdir-path" data-path="listDir.path" href="#compositevolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`CompositeVolume`](#compositevolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-read" data-path="read" href="#compositevolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="compositevolume-read-path" data-path="read.path" href="#compositevolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-read-options" data-path="read.options" href="#compositevolume-read-options"><code>options</code></a><br><code class="api-type"><a href="./volumereadoptions">VolumeReadOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 传入 maxBytes 控制可读的字节上限。 |

## `metadataSize`

| [`CompositeVolume`](#compositevolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-metadatasize" data-path="metadataSize" href="#compositevolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="compositevolume-metadatasize-path" data-path="metadataSize.path" href="#compositevolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `readRange`

| [`CompositeVolume`](#compositevolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-readrange" data-path="readRange" href="#compositevolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="compositevolume-readrange-path" data-path="readRange.path" href="#compositevolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-readrange-offset" data-path="readRange.offset" href="#compositevolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="compositevolume-readrange-length" data-path="readRange.length" href="#compositevolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`CompositeVolume`](#compositevolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-commit" data-path="commit" href="#compositevolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="compositevolume-commit-path" data-path="commit.path" href="#compositevolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-commit-content" data-path="commit.content" href="#compositevolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="compositevolume-commit-opts" data-path="commit.opts" href="#compositevolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`CompositeVolume`](#compositevolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-unlink" data-path="unlink" href="#compositevolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="compositevolume-unlink-path" data-path="unlink.path" href="#compositevolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`CompositeVolume`](#compositevolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-rename" data-path="rename" href="#compositevolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="compositevolume-rename-source" data-path="rename.source" href="#compositevolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="compositevolume-rename-target" data-path="rename.target" href="#compositevolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`CompositeVolume`](#compositevolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-mkdir" data-path="mkdir" href="#compositevolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="compositevolume-mkdir-path" data-path="mkdir.path" href="#compositevolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`CompositeVolume`](#compositevolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-rmdir" data-path="rmdir" href="#compositevolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="compositevolume-rmdir-path" data-path="rmdir.path" href="#compositevolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`CompositeVolume`](#compositevolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-stat" data-path="stat" href="#compositevolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="compositevolume-stat-path" data-path="stat.path" href="#compositevolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `searchCandidates`

| [`CompositeVolume`](#compositevolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-searchcandidates" data-path="searchCandidates" href="#compositevolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="compositevolume-searchcandidates-path" data-path="searchCandidates.path" href="#compositevolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="compositevolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#compositevolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="compositevolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#compositevolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="compositevolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#compositevolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 候选路径数量上限。 |

## `iterDir`

| [`CompositeVolume`](#compositevolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="compositevolume-iterdir" data-path="iterDir" href="#compositevolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="compositevolume-iterdir-path" data-path="iterDir.path" href="#compositevolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## 定义与源码注释

```ts
/** Present multiple sources as disjoint read-only child directories. */
export declare class CompositeVolume extends Volume {
  constructor(children: Readonly<Record<string, Volume>>);
  stat(path: string): Promise<VolumeFileStat>;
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
