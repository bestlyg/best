---
title: HttpVolume · TypeScript API
pageClass: api-reference api-detail
---

# HttpVolume {#httpvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `HttpVolume`](../python/httpvolume)

将固定 URL 映射为[只读远程文件](../../volumes/http)。列目录从映射读取，下载由宿主发起，拒绝自动跳转。请求头会应用到该卷的所有地址，请只配置受信来源。

<!-- api:HttpVolume -->

类 · `import { HttpVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/http.mts#L15)

**方法索引**　[`constructor`](#httpvolume-constructor) · [`executionView`](#httpvolume-executionview) · [`listTree`](#httpvolume-listtree) · [`metadataSizes`](#httpvolume-metadatasizes) · [`searchCandidates`](#httpvolume-searchcandidates) · [`commit`](#httpvolume-commit) · [`unlink`](#httpvolume-unlink) · [`rename`](#httpvolume-rename) · [`mkdir`](#httpvolume-mkdir) · [`rmdir`](#httpvolume-rmdir) · [`view`](#httpvolume-view) · [`listDir`](#httpvolume-listdir) · [`close`](#httpvolume-close) · [`iterDir`](#httpvolume-iterdir) · [`metadataSize`](#httpvolume-metadatasize) · [`stat`](#httpvolume-stat) · [`read`](#httpvolume-read) · [`readRange`](#httpvolume-readrange)

## 成员与类型

| [`HttpVolume`](#httpvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-synconly" data-path="syncOnly" href="#httpvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="httpvolume-capabilities" data-path="capabilities" href="#httpvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="httpvolume-composable" data-path="composable" href="#httpvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="httpvolume-rangemode" data-path="rangeMode" href="#httpvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"adaptive"</code><br><small>只读 · 属性</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="httpvolume-pinsmetadata" data-path="pinsMetadata" href="#httpvolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`HttpVolume`](#httpvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-constructor" data-path="constructor" href="#httpvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./httpvolume">HttpVolume</a></code><br><small>构造</small> | 建立只读 URL 映射。内置下载器不跟随重定向。 |
| <a class="api-member" id="httpvolume-constructor-files" data-path="constructor.files" href="#httpvolume-constructor-files"><code>files</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>参数 · 必填</small> | 卷内文件名到受信 HTTP(S) URL 的固定映射。目录从文件名推导，读取时由宿主下载。 |
| <a class="api-member" id="httpvolume-constructor-options" data-path="constructor.options" href="#httpvolume-constructor-options"><code>options</code></a><br><code class="api-type">{ headers?: Record&lt;string, string&gt;; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 外部下载选项，默认不额外添加请求头。 |
| <a class="api-member" id="httpvolume-constructor-options-headers" data-path="constructor.options.headers" href="#httpvolume-constructor-options-headers"><code>options.<wbr>headers</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>字段 · 可选</small> | 由宿主发送的 HTTP 头。不要对多个不同信任域共用敏感头。 |

## `executionView`

| [`HttpVolume`](#httpvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-executionview" data-path="executionView" href="#httpvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`HttpVolume`](#httpvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-listtree" data-path="listTree" href="#httpvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="httpvolume-listtree-path" data-path="listTree.path" href="#httpvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#httpvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="httpvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#httpvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`HttpVolume`](#httpvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-metadatasizes" data-path="metadataSizes" href="#httpvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="httpvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#httpvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `searchCandidates`

| [`HttpVolume`](#httpvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-searchcandidates" data-path="searchCandidates" href="#httpvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="httpvolume-searchcandidates-path" data-path="searchCandidates.path" href="#httpvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#httpvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="httpvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#httpvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="httpvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#httpvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `commit`

| [`HttpVolume`](#httpvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-commit" data-path="commit" href="#httpvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="httpvolume-commit-path" data-path="commit.path" href="#httpvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-commit-content" data-path="commit.content" href="#httpvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="httpvolume-commit-opts" data-path="commit.opts" href="#httpvolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`HttpVolume`](#httpvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-unlink" data-path="unlink" href="#httpvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="httpvolume-unlink-path" data-path="unlink.path" href="#httpvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`HttpVolume`](#httpvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rename" data-path="rename" href="#httpvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="httpvolume-rename-source" data-path="rename.source" href="#httpvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="httpvolume-rename-target" data-path="rename.target" href="#httpvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`HttpVolume`](#httpvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-mkdir" data-path="mkdir" href="#httpvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="httpvolume-mkdir-path" data-path="mkdir.path" href="#httpvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`HttpVolume`](#httpvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-rmdir" data-path="rmdir" href="#httpvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="httpvolume-rmdir-path" data-path="rmdir.path" href="#httpvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `view`

| [`HttpVolume`](#httpvolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-view" data-path="view" href="#httpvolume-view"><code>view()</code></a><br><code class="api-type"><a href="./httpvolume">HttpVolume</a></code><br><small>方法返回</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="httpvolume-view-budget" data-path="view.budget" href="#httpvolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="httpvolume-view-root" data-path="view.root" href="#httpvolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 本次访问在卷中的根路径。 |

## `listDir`

| [`HttpVolume`](#httpvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-listdir" data-path="listDir" href="#httpvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="httpvolume-listdir-path" data-path="listDir.path" href="#httpvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `close`

| [`HttpVolume`](#httpvolume) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-close" data-path="close" href="#httpvolume-close"><code>close()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 释放当前读取视图占用的资源。 |

## `iterDir`

| [`HttpVolume`](#httpvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-iterdir" data-path="iterDir" href="#httpvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="httpvolume-iterdir-path" data-path="iterDir.path" href="#httpvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `metadataSize`

| [`HttpVolume`](#httpvolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-metadatasize" data-path="metadataSize" href="#httpvolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="httpvolume-metadatasize-path" data-path="metadataSize.path" href="#httpvolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`HttpVolume`](#httpvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-stat" data-path="stat" href="#httpvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 优先读取 HEAD 的大小与强 ETag。HEAD 不可用时限量读取文件。 |
| <a class="api-member" id="httpvolume-stat-path" data-path="stat.path" href="#httpvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `read`

| [`HttpVolume`](#httpvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-read" data-path="read" href="#httpvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="httpvolume-read-path" data-path="read.path" href="#httpvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-read-maxbytes" data-path="read.maxBytes" href="#httpvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 读取此 URL 时允许返回的最大字节数。必须传入，超限时读取失败。 |

## `readRange`

| [`HttpVolume`](#httpvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="httpvolume-readrange" data-path="readRange" href="#httpvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 按 256 KiB 对齐请求字节区间，校验 Content-Range、长度与版本。同一区间并发读取共享一次下载。 |
| <a class="api-member" id="httpvolume-readrange-path" data-path="readRange.path" href="#httpvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="httpvolume-readrange-offset" data-path="readRange.offset" href="#httpvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="httpvolume-readrange-length" data-path="readRange.length" href="#httpvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## 定义与源码注释

```ts
/** Read authorized HTTP resources via HEAD and bounded, versioned Range requests. */
export declare class HttpVolume extends Volume {
  constructor(
    files: Record<string, string>,
    options?: {
      headers?: Record<string, string>;
    },
  );
  get rangeMode(): "adaptive";
  get pinsMetadata(): boolean;
  view(budget: Budget, root: string): HttpVolume;
  listDir(path: string): Promise<VolumeEntry[]>;
  /** Release connections and retained range data after the final request. */
  close(): void;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
  metadataSize(path: string): Promise<number | undefined>;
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
}
```

<!-- /api -->
