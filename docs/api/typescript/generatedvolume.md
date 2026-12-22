---
title: GeneratedVolume · TypeScript API
pageClass: api-reference api-detail
---

# GeneratedVolume {#generatedvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `GeneratedVolume`](../python/generatedvolume)

[生成卷](../../volumes/generated)首次读取时调用宿主函数生成文件。结果占宿主内存。同步挂载会在脚本启动前读取全部可见文件。

<!-- api:GeneratedVolume -->

类 · `import { GeneratedVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/views.mts#L244)

**方法索引**　[`constructor`](#generatedvolume-constructor) · [`executionView`](#generatedvolume-executionview) · [`listTree`](#generatedvolume-listtree) · [`metadataSizes`](#generatedvolume-metadatasizes) · [`view`](#generatedvolume-view) · [`searchCandidates`](#generatedvolume-searchcandidates) · [`listDir`](#generatedvolume-listdir) · [`metadataSize`](#generatedvolume-metadatasize) · [`commit`](#generatedvolume-commit) · [`unlink`](#generatedvolume-unlink) · [`rename`](#generatedvolume-rename) · [`mkdir`](#generatedvolume-mkdir) · [`rmdir`](#generatedvolume-rmdir) · [`stat`](#generatedvolume-stat) · [`iterDir`](#generatedvolume-iterdir) · [`read`](#generatedvolume-read) · [`readRange`](#generatedvolume-readrange)

## 成员与类型

| [`GeneratedVolume`](#generatedvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-synconly" data-path="syncOnly" href="#generatedvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="generatedvolume-capabilities" data-path="capabilities" href="#generatedvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="generatedvolume-composable" data-path="composable" href="#generatedvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |
| <a class="api-member" id="generatedvolume-rangemode" data-path="rangeMode" href="#generatedvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |
| <a class="api-member" id="generatedvolume-pinsmetadata" data-path="pinsMetadata" href="#generatedvolume-pinsmetadata"><code>pinsMetadata</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性 · 来自 [Volume](./volume)</small> | 当前视图是否对后续读取固定元数据版本。 |

## `constructor`

| [`GeneratedVolume`](#generatedvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-constructor" data-path="constructor" href="#generatedvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./generatedvolume">GeneratedVolume</a></code><br><small>构造</small> | 首次读取时调用宿主函数生成文件。结果占宿主内存。同步挂载会在脚本启动前读取全部可见文件。 |
| <a class="api-member" id="generatedvolume-constructor-files" data-path="constructor.files" href="#generatedvolume-constructor-files"><code>files</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, () =&gt; string &#124; Uint8Array &#124; Promise&lt;string &#124; Uint8Array&gt;&gt;&gt;</code><br><small>参数 · 必填</small> | 每个相对路径对应一个无参数宿主函数，可同步或异步返回 UTF-8 文本或字节。 |
| <a class="api-member" id="generatedvolume-constructor-maxbytes" data-path="constructor.maxBytes" href="#generatedvolume-constructor-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `8 << 20`</small> | 同一实例所有生成文件的内容总上限，默认 8 MiB，最大 64 MiB。回调本身要限制计算和临时分配。 |

## `executionView`

| [`GeneratedVolume`](#generatedvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-executionview" data-path="executionView" href="#generatedvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`GeneratedVolume`](#generatedvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-listtree" data-path="listTree" href="#generatedvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="generatedvolume-listtree-path" data-path="listTree.path" href="#generatedvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#generatedvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="generatedvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#generatedvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`GeneratedVolume`](#generatedvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-metadatasizes" data-path="metadataSizes" href="#generatedvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="generatedvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#generatedvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `view`

| [`GeneratedVolume`](#generatedvolume) · `view` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-view" data-path="view" href="#generatedvolume-view"><code>view()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按本次操作的预算和路径创建读取视图。无状态卷可直接返回自身。 |
| <a class="api-member" id="generatedvolume-view-budget" data-path="view.budget" href="#generatedvolume-view-budget"><code>budget</code></a><br><code class="api-type">Budget</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 由当前执行持有的 I/O 与缓存预算。 |
| <a class="api-member" id="generatedvolume-view-root" data-path="view.root" href="#generatedvolume-view-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本次访问在卷中的根路径。 |

## `searchCandidates`

| [`GeneratedVolume`](#generatedvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-searchcandidates" data-path="searchCandidates" href="#generatedvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="generatedvolume-searchcandidates-path" data-path="searchCandidates.path" href="#generatedvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#generatedvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="generatedvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#generatedvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="generatedvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#generatedvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `listDir`

| [`GeneratedVolume`](#generatedvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-listdir" data-path="listDir" href="#generatedvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="generatedvolume-listdir-path" data-path="listDir.path" href="#generatedvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内目录，空字符串表示卷根目录。 |

## `metadataSize`

| [`GeneratedVolume`](#generatedvolume) · `metadataSize` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-metadatasize" data-path="metadataSize" href="#generatedvolume-metadatasize"><code>metadataSize()</code></a><br><code class="api-type">Promise&lt;number &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询单个文件的字节数。无法确定时返回未定义。 |
| <a class="api-member" id="generatedvolume-metadatasize-path" data-path="metadataSize.path" href="#generatedvolume-metadatasize-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `commit`

| [`GeneratedVolume`](#generatedvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-commit" data-path="commit" href="#generatedvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="generatedvolume-commit-path" data-path="commit.path" href="#generatedvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-commit-content" data-path="commit.content" href="#generatedvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="generatedvolume-commit-opts" data-path="commit.opts" href="#generatedvolume-commit-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumecommitoptions">VolumeCommitOptions</a></code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 必须显式给出 version，区分创建和覆盖。 |

## `unlink`

| [`GeneratedVolume`](#generatedvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-unlink" data-path="unlink" href="#generatedvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="generatedvolume-unlink-path" data-path="unlink.path" href="#generatedvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`GeneratedVolume`](#generatedvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-rename" data-path="rename" href="#generatedvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="generatedvolume-rename-source" data-path="rename.source" href="#generatedvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="generatedvolume-rename-target" data-path="rename.target" href="#generatedvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## `mkdir`

| [`GeneratedVolume`](#generatedvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-mkdir" data-path="mkdir" href="#generatedvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="generatedvolume-mkdir-path" data-path="mkdir.path" href="#generatedvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`GeneratedVolume`](#generatedvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-rmdir" data-path="rmdir" href="#generatedvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="generatedvolume-rmdir-path" data-path="rmdir.path" href="#generatedvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `stat`

| [`GeneratedVolume`](#generatedvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-stat" data-path="stat" href="#generatedvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="generatedvolume-stat-path" data-path="stat.path" href="#generatedvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `iterDir`

| [`GeneratedVolume`](#generatedvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-iterdir" data-path="iterDir" href="#generatedvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="generatedvolume-iterdir-path" data-path="iterDir.path" href="#generatedvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`GeneratedVolume`](#generatedvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-read" data-path="read" href="#generatedvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="generatedvolume-read-path" data-path="read.path" href="#generatedvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-read-maxbytes" data-path="read.maxBytes" href="#generatedvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `readRange`

| [`GeneratedVolume`](#generatedvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="generatedvolume-readrange" data-path="readRange" href="#generatedvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="generatedvolume-readrange-path" data-path="readRange.path" href="#generatedvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="generatedvolume-readrange-offset" data-path="readRange.offset" href="#generatedvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="generatedvolume-readrange-length" data-path="readRange.length" href="#generatedvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## 定义与源码注释

```ts
/** Render a fixed list of host callbacks on demand, once per successful file. */
export declare class GeneratedVolume extends Volume {
  constructor(
    files: Readonly<
      Record<
        string,
        () => string | Uint8Array | Promise<string | Uint8Array>
      >
    >,
    maxBytes?: number,
  );
  stat(path: string): Promise<VolumeFileStat>;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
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
