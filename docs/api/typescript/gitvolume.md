---
title: GitVolume · TypeScript API
pageClass: api-reference api-detail
---

# GitVolume {#gitvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `GitVolume`](../python/gitvolume)

[Git 版本卷](../../volumes/git)读取本地仓库中固定提交的普通文件。依赖宿主 Git。只读，跳过链接和子模块，清单最多 4 MiB。

<!-- api:GitVolume -->

类 · `import { GitVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/archives.mts#L76)

**方法索引**　[`constructor`](#gitvolume-constructor) · [`executionView`](#gitvolume-executionview) · [`listTree`](#gitvolume-listtree) · [`metadataSizes`](#gitvolume-metadatasizes) · [`view`](#gitvolume-view) · [`searchCandidates`](#gitvolume-searchcandidates) · [`listDir`](#gitvolume-listdir) · [`iterDir`](#gitvolume-iterdir) · [`metadataSize`](#gitvolume-metadatasize) · [`stat`](#gitvolume-stat) · [`readRange`](#gitvolume-readrange) · [`commit`](#gitvolume-commit) · [`unlink`](#gitvolume-unlink) · [`rename`](#gitvolume-rename) · [`mkdir`](#gitvolume-mkdir) · [`rmdir`](#gitvolume-rmdir) · [`read`](#gitvolume-read)

## 成员与类型

| [`GitVolume`](#gitvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-synconly" data-path="syncOnly" href="#gitvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="gitvolume-capabilities" data-path="capabilities" href="#gitvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="gitvolume-composable" data-path="composable" href="#gitvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="gitvolume-rangemode" data-path="rangeMode" href="#gitvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="gitvolume-pinsmetadata" data-path="pinsMetadata" href="#gitvolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`GitVolume`](#gitvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-constructor" data-path="constructor" href="#gitvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./gitvolume">GitVolume</a></code><br><small>构造</small> | 读取本地仓库中固定提交的普通文件。依赖宿主 Git。只读，跳过链接和子模块，清单最多 4 MiB。 |
| <a class="api-member" id="gitvolume-constructor-repository" data-path="constructor.repository" href="#gitvolume-constructor-repository"><code>repository</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 宿主可信的本地 Git 仓库路径。需要本机能运行 git。 |
| <a class="api-member" id="gitvolume-constructor-commitid" data-path="constructor.commitId" href="#gitvolume-constructor-commitid"><code>commitId</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 40 位或 64 位小写十六进制提交 ID。拒绝分支名、标签和短摘要。 |

## `executionView`

| [`GitVolume`](#gitvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-executionview" data-path="executionView" href="#gitvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`GitVolume`](#gitvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-listtree" data-path="listTree" href="#gitvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="gitvolume-listtree-path" data-path="listTree.path" href="#gitvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#gitvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="gitvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#gitvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`GitVolume`](#gitvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-metadatasizes" data-path="metadataSizes" href="#gitvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="gitvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#gitvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`GitVolume`](#gitvolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-view" data-path="view" href="#gitvolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="gitvolume-view-budget" data-path="view.budget" href="#gitvolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="gitvolume-view-root" data-path="view.root" href="#gitvolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`GitVolume`](#gitvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-searchcandidates" data-path="searchCandidates" href="#gitvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="gitvolume-searchcandidates-path" data-path="searchCandidates.path" href="#gitvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#gitvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="gitvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#gitvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="gitvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#gitvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `listDir`

| [`GitVolume`](#gitvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-listdir" data-path="listDir" href="#gitvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="gitvolume-listdir-path" data-path="listDir.path" href="#gitvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterDir`

| [`GitVolume`](#gitvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-iterdir" data-path="iterDir" href="#gitvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="gitvolume-iterdir-path" data-path="iterDir.path" href="#gitvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `metadataSize`

| [`GitVolume`](#gitvolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-metadatasize" data-path="metadataSize" href="#gitvolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="gitvolume-metadatasize-path" data-path="metadataSize.path" href="#gitvolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`GitVolume`](#gitvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-stat" data-path="stat" href="#gitvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="gitvolume-stat-path" data-path="stat.path" href="#gitvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `readRange`

| [`GitVolume`](#gitvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-readrange" data-path="readRange" href="#gitvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="gitvolume-readrange-path" data-path="readRange.path" href="#gitvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-readrange-offset" data-path="readRange.offset" href="#gitvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="gitvolume-readrange-length" data-path="readRange.length" href="#gitvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`GitVolume`](#gitvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-commit" data-path="commit" href="#gitvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="gitvolume-commit-path" data-path="commit.path" href="#gitvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-commit-content" data-path="commit.content" href="#gitvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="gitvolume-commit-opts" data-path="commit.opts" href="#gitvolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`GitVolume`](#gitvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-unlink" data-path="unlink" href="#gitvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="gitvolume-unlink-path" data-path="unlink.path" href="#gitvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`GitVolume`](#gitvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-rename" data-path="rename" href="#gitvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="gitvolume-rename-source" data-path="rename.source" href="#gitvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="gitvolume-rename-target" data-path="rename.target" href="#gitvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`GitVolume`](#gitvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-mkdir" data-path="mkdir" href="#gitvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="gitvolume-mkdir-path" data-path="mkdir.path" href="#gitvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`GitVolume`](#gitvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-rmdir" data-path="rmdir" href="#gitvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="gitvolume-rmdir-path" data-path="rmdir.path" href="#gitvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`GitVolume`](#gitvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="gitvolume-read" data-path="read" href="#gitvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="gitvolume-read-path" data-path="read.path" href="#gitvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="gitvolume-read-maxbytes" data-path="read.maxBytes" href="#gitvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## 定义与源码注释

```ts
/** Read tracked regular files from a trusted local Git commit, never the working tree. */
export declare class GitVolume extends Volume {
  constructor(repository: string, commitId: string);
  read(
    path: string,
    { maxBytes }?: VolumeReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
}
```

<!-- /api -->
