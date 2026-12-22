---
title: DirectoryVolume · TypeScript API
pageClass: api-reference api-detail
---

# DirectoryVolume {#directoryvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `DirectoryVolume`](../python/directoryvolume)

把已存在的私有宿主目录映射成[目录卷](../../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本默认使用同步副本，本地 Linux 或 Docker 可显式选择 [bind](../../volumes/bind) 直接访问整个目录。宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `import { DirectoryVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/directory.mts#L18)

**方法索引**　[`constructor`](#directoryvolume-constructor) · [`executionView`](#directoryvolume-executionview) · [`listTree`](#directoryvolume-listtree) · [`metadataSizes`](#directoryvolume-metadatasizes) · [`searchCandidates`](#directoryvolume-searchcandidates) · [`stat`](#directoryvolume-stat) · [`listDir`](#directoryvolume-listdir) · [`iterDir`](#directoryvolume-iterdir) · [`read`](#directoryvolume-read) · [`readRange`](#directoryvolume-readrange) · [`commit`](#directoryvolume-commit) · [`mkdir`](#directoryvolume-mkdir) · [`rmdir`](#directoryvolume-rmdir) · [`unlink`](#directoryvolume-unlink) · [`rename`](#directoryvolume-rename)

## 成员与类型

| [`DirectoryVolume`](#directoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-capabilities" data-path="capabilities" href="#directoryvolume-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>属性 · 来自 [Volume](./volume)</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="directoryvolume-root" data-path="root" href="#directoryvolume-root"><code>root</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 解析后的宿主根目录。调用方需保证执行期间该目录内的条目不会被外部进程替换。 |
| <a class="api-member" id="directoryvolume-mode" data-path="mode" href="#directoryvolume-mode"><code>mode</code></a><br><code class="api-type">"sync" &#124; "bind"</code><br><small>只读 · 属性</small> | 目录投影模式。sync 准备同步副本，bind 将整个宿主目录交给本地 Linux 或 Docker。 |
| <a class="api-member" id="directoryvolume-synconly" data-path="syncOnly" href="#directoryvolume-synconly"><code>syncOnly</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否要求同步副本。为真时即使后端支持实时挂载也按提交策略回写。默认关闭，可写内存卷和同步目录卷默认开启。直挂仍需显式授权。 |
| <a class="api-member" id="directoryvolume-rangemode" data-path="rangeMode" href="#directoryvolume-rangemode"><code>rangeMode</code></a><br><code class="api-type">"whole" &#124; "range" &#124; "adaptive"</code><br><small>只读 · 属性</small> | 实时读取策略。whole 走有界整读，range 原生分块，adaptive 为可能整读的分块请求预留回退额度。 |

## `constructor`

| [`DirectoryVolume`](#directoryvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-constructor" data-path="constructor" href="#directoryvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./directoryvolume">DirectoryVolume</a></code><br><small>构造</small> | 将一个宿主目录映射成卷。默认只读。 |
| <a class="api-member" id="directoryvolume-constructor-root" data-path="constructor.root" href="#directoryvolume-constructor-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。 |
| <a class="api-member" id="directoryvolume-constructor-opts" data-path="constructor.opts" href="#directoryvolume-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumeoptions">VolumeOptions</a> &amp; { mode?: "sync" &#124; "bind"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | capabilities 默认只读，mode 默认 sync。本地 Linux 和 Docker 可显式选择 bind。 |
| <a class="api-member" id="directoryvolume-constructor-opts-mode" data-path="constructor.opts.mode" href="#directoryvolume-constructor-opts-mode"><code>opts.<wbr>mode</code></a><br><code class="api-type">"sync" &#124; "bind"</code><br><small>字段 · 可选</small> | sync 为默认值。bind 直接挂载整个目录，写入立即改变源文件，不能逐文件过滤。 |

## `executionView`

| [`DirectoryVolume`](#directoryvolume) · `executionView` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-executionview" data-path="executionView" href="#directoryvolume-executionview"><code>executionView()</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 为单次执行创建只读查询视图。默认返回自身，同一来源的实时读取与元数据请求共用此视图。 |

## `listTree`

| [`DirectoryVolume`](#directoryvolume) · `listTree` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-listtree" data-path="listTree" href="#directoryvolume-listtree"><code>listTree()</code></a><br><code class="api-type">Promise&lt;ReadonlyMap&lt;string, readonly <a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 一次获取当前目录及其直接子目录的完整列表。相对键为空字符串表示当前目录，无法完整返回时请返回空值，由 SDK 分页读取。 |
| <a class="api-member" id="directoryvolume-listtree-path" data-path="listTree.path" href="#directoryvolume-listtree-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-listtree-maxentries" data-path="listTree.maxEntries" href="#directoryvolume-listtree-maxentries"><code>maxEntries</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次所有目录累计允许的最大条目数。 |
| <a class="api-member" id="directoryvolume-listtree-maxbytes" data-path="listTree.maxBytes" href="#directoryvolume-listtree-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 本批次元数据预算，单位为字节。无需读取正文。 |

## `metadataSizes`

| [`DirectoryVolume`](#directoryvolume) · `metadataSizes` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-metadatasizes" data-path="metadataSizes" href="#directoryvolume-metadatasizes"><code>metadataSizes()</code></a><br><code class="api-type">Promise&lt;readonly (number &#124; undefined)&#91;&#93; &#124; undefined&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 按输入顺序批量返回文件大小，单项可未知。整体省略时 SDK 以受限并发逐个查询。 |
| <a class="api-member" id="directoryvolume-metadatasizes-paths" data-path="metadataSizes.paths" href="#directoryvolume-metadatasizes-paths"><code>paths</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 同一来源当前页的已授权相对文件路径，顺序与返回值一致。 |

## `searchCandidates`

| [`DirectoryVolume`](#directoryvolume) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-searchcandidates" data-path="searchCandidates" href="#directoryvolume-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">AsyncIterable&lt;string&gt; &#124; undefined</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 可选搜索下推，返回相对于查询目录的候选文件路径。返回空值时使用受限遍历。 |
| <a class="api-member" id="directoryvolume-searchcandidates-path" data-path="searchCandidates.path" href="#directoryvolume-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-searchcandidates-glob" data-path="searchCandidates.glob" href="#directoryvolume-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 文件名筛选提示。不要漏掉可能匹配的路径。 |
| <a class="api-member" id="directoryvolume-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#directoryvolume-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 可选内容表达式，仅供可信索引预筛选。 |
| <a class="api-member" id="directoryvolume-searchcandidates-limit" data-path="searchCandidates.limit" href="#directoryvolume-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 候选路径数量上限。 |

## `stat`

| [`DirectoryVolume`](#directoryvolume) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-stat" data-path="stat" href="#directoryvolume-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;<a href="./volumefilestat">VolumeFileStat</a>&gt;</code><br><small>方法返回 · 来自 [Volume](./volume)</small> | 查询文件大小和内容版本。默认实现读取文件并对字节计算 SHA-256。 |
| <a class="api-member" id="directoryvolume-stat-path" data-path="stat.path" href="#directoryvolume-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填 · 来自 [Volume](./volume)</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `listDir`

| [`DirectoryVolume`](#directoryvolume) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-listdir" data-path="listDir" href="#directoryvolume-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回直接子项，目录用 type 标识，名称不含父路径和斜线。 |
| <a class="api-member" id="directoryvolume-listdir-path" data-path="listDir.path" href="#directoryvolume-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `iterDir`

| [`DirectoryVolume`](#directoryvolume) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-iterdir" data-path="iterDir" href="#directoryvolume-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;<a href="./volumeentry">VolumeEntry</a>&gt;</code><br><small>方法返回</small> | 按顺序产出直接子项。默认遍历完整列表，支持分页的数据源可覆盖此方法逐页获取。 |
| <a class="api-member" id="directoryvolume-iterdir-path" data-path="iterDir.path" href="#directoryvolume-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内目录，空字符串表示卷根目录。 |

## `read`

| [`DirectoryVolume`](#directoryvolume) · `read` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-read" data-path="read" href="#directoryvolume-read"><code>read()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取文件的完整字节内容。实现应在读取时限制大小。 |
| <a class="api-member" id="directoryvolume-read-path" data-path="read.path" href="#directoryvolume-read-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-read-maxbytes" data-path="read.maxBytes" href="#directoryvolume-read-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · `VolumeReadOptions` 内 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `readRange`

| [`DirectoryVolume`](#directoryvolume) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-readrange" data-path="readRange" href="#directoryvolume-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 读取指定字节区间。默认实现先读取完整文件再切片，大文件服务可覆写。 |
| <a class="api-member" id="directoryvolume-readrange-path" data-path="readRange.path" href="#directoryvolume-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-readrange-offset" data-path="readRange.offset" href="#directoryvolume-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 从 0 开始的字节偏移，按字节定位。 |
| <a class="api-member" id="directoryvolume-readrange-length" data-path="readRange.length" href="#directoryvolume-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数，接近文件末尾时结果可能更短。 |

## `commit`

| [`DirectoryVolume`](#directoryvolume) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-commit" data-path="commit" href="#directoryvolume-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 校验版本后写入文件并返回新版本。基类和只读卷拒绝写入。 |
| <a class="api-member" id="directoryvolume-commit-path" data-path="commit.path" href="#directoryvolume-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |
| <a class="api-member" id="directoryvolume-commit-content" data-path="commit.content" href="#directoryvolume-commit-content"><code>content</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 文件的完整新内容。这次写入会替换旧内容。 |
| <a class="api-member" id="directoryvolume-commit-version" data-path="commit.version" href="#directoryvolume-commit-version"><code>version</code></a><br><code class="api-type">string &#124; null</code><br><small>参数 · `VolumeCommitOptions` 内 · 必填</small> | 已有文件的预期版本。传空值（Python 的 None 或 TS 的 null）仅允许新建，版本不一致时拒绝覆盖。 |

## `mkdir`

| [`DirectoryVolume`](#directoryvolume) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-mkdir" data-path="mkdir" href="#directoryvolume-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 新建子目录，内置可写卷要求父目录已经存在。 |
| <a class="api-member" id="directoryvolume-mkdir-path" data-path="mkdir.path" href="#directoryvolume-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rmdir`

| [`DirectoryVolume`](#directoryvolume) · `rmdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rmdir" data-path="rmdir" href="#directoryvolume-rmdir"><code>rmdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 移除空目录，有剩余条目时失败。 |
| <a class="api-member" id="directoryvolume-rmdir-path" data-path="rmdir.path" href="#directoryvolume-rmdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `unlink`

| [`DirectoryVolume`](#directoryvolume) · `unlink` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-unlink" data-path="unlink" href="#directoryvolume-unlink"><code>unlink()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件。只读卷拒绝该操作。 |
| <a class="api-member" id="directoryvolume-unlink-path" data-path="unlink.path" href="#directoryvolume-unlink-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 卷内的相对 POSIX 路径，例如 reports/today.txt。不要带挂载名前缀。 |

## `rename`

| [`DirectoryVolume`](#directoryvolume) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-rename" data-path="rename" href="#directoryvolume-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在卷内把源条目移动到未占用的目标路径。内存卷的实现只处理文件。 |
| <a class="api-member" id="directoryvolume-rename-source" data-path="rename.source" href="#directoryvolume-rename-source"><code>source</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已有条目的卷内相对路径。 |
| <a class="api-member" id="directoryvolume-rename-target" data-path="rename.target" href="#directoryvolume-rename-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的卷内相对路径，不能与已有条目冲突。 |

## 定义与源码注释

```ts
/** Project a private host directory. Other processes must not replace its entries during execution. */
export declare class DirectoryVolume extends Volume {
  readonly root: string;
  readonly mode: "sync" | "bind";
  get syncOnly(): boolean;
  constructor(
    root: string,
    opts?: VolumeOptions & {
      mode?: "sync" | "bind";
    },
  );
  listDir(path: string): Promise<VolumeEntry[]>;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
  read(
    path: string,
    { maxBytes }?: VolumeReadOptions,
  ): Promise<Uint8Array<ArrayBuffer>>;
  get rangeMode(): "whole" | "range" | "adaptive";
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
  rmdir(path: string): Promise<void>;
  unlink(path: string): Promise<void>;
  rename(source: string, target: string): Promise<void>;
}
```

<!-- /api -->
