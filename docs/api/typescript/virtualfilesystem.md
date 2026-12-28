---
title: VirtualFileSystem · TypeScript API
pageClass: api-reference api-detail
---

# VirtualFileSystem {#virtualfilesystem}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `VirtualFileSystem`](../python/virtualfilesystem)

[虚拟文件系统](../../volumes/vfs)统一解析挂载和路径权限。可以在计算实例启动前准备文件，再把挂载传给沙箱或会话。

`snapshot` 需要 `pnpm add fflate@^0.8.4`，`restore` 需要 `pnpm add yauzl@^3.4.0`。

<!-- api:VirtualFileSystem -->

类 · `import { VirtualFileSystem } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/vfs.mts#L89)

**方法索引**　[`constructor`](#virtualfilesystem-constructor) · [`mount`](#virtualfilesystem-mount) · [`unmount`](#virtualfilesystem-unmount) · [`iterDir`](#virtualfilesystem-iterdir) · [`listDir`](#virtualfilesystem-listdir) · [`readRange`](#virtualfilesystem-readrange) · [`stat`](#virtualfilesystem-stat) · [`find`](#virtualfilesystem-find) · [`searchCandidates`](#virtualfilesystem-searchcandidates) · [`download`](#virtualfilesystem-download) · [`upload`](#virtualfilesystem-upload) · [`readFile`](#virtualfilesystem-readfile) · [`writeFile`](#virtualfilesystem-writefile) · [`commit`](#virtualfilesystem-commit) · [`mkdir`](#virtualfilesystem-mkdir) · [`remove`](#virtualfilesystem-remove) · [`rename`](#virtualfilesystem-rename) · [`snapshot`](#virtualfilesystem-snapshot) · [`restore`](#virtualfilesystem-restore)

## `constructor`

| [`VirtualFileSystem`](#virtualfilesystem) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-constructor" data-path="constructor" href="#virtualfilesystem-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a></code><br><small>构造</small> | 创建独立的宿主文件视图。可用 mount 添加卷。快照操作需要指定一个已挂载的卷。 |
| <a class="api-member" id="virtualfilesystem-constructor-mounts" data-path="constructor.mounts" href="#virtualfilesystem-constructor-mounts"><code>mounts</code></a><br><code class="api-type">VolumeMounts</code><br><small>参数 · 可选 · 默认 `{}`</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="virtualfilesystem-constructor-permissions" data-path="constructor.permissions" href="#virtualfilesystem-constructor-permissions"><code>permissions</code></a><br><code class="api-type">Pick&lt;<a href="./sandboxpolicy">SandboxPolicy</a>, "denyRead" &#124; "denyWrite"&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 路径限制，传入会话时只合并文件拒绝规则。网络由沙箱策略控制。 |

## `mount`

| [`VirtualFileSystem`](#virtualfilesystem) · `mount` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-mount" data-path="mount" href="#virtualfilesystem-mount"><code>mount()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 添加顶层挂载。系统路径和 /tmp 不可挂载。与现有路径重名时失败，会话内的视图不可再添加挂载。 |
| <a class="api-member" id="virtualfilesystem-mount-target" data-path="mount.target" href="#virtualfilesystem-mount-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 单层逻辑绝对路径，例如 /input。 |
| <a class="api-member" id="virtualfilesystem-mount-source" data-path="mount.source" href="#virtualfilesystem-mount-source"><code>source</code></a><br><code class="api-type">Volume</code><br><small>参数 · 必填</small> | 应用授权的卷对象。多个视图可引用同一对象。 |

## `unmount`

| [`VirtualFileSystem`](#virtualfilesystem) · `unmount` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-unmount" data-path="unmount" href="#virtualfilesystem-unmount"><code>unmount()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 解除独立文件树的顶层挂载。已创建的会话保留原绑定。 |
| <a class="api-member" id="virtualfilesystem-unmount-target" data-path="unmount.target" href="#virtualfilesystem-unmount-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已挂载的顶层绝对路径。 |

## `iterDir`

| [`VirtualFileSystem`](#virtualfilesystem) · `iterDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-iterdir" data-path="iterDir" href="#virtualfilesystem-iterdir"><code>iterDir()</code></a><br><code class="api-type">AsyncIterable&lt;VolumeEntry&gt;</code><br><small>方法返回</small> | 按卷提供的顺序流式枚举目录。挂载变更或会话关闭后停止读取。 |
| <a class="api-member" id="virtualfilesystem-iterdir-path" data-path="iterDir.path" href="#virtualfilesystem-iterdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `listDir`

| [`VirtualFileSystem`](#virtualfilesystem) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-listdir" data-path="listDir" href="#virtualfilesystem-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;VolumeEntry&#91;&#93;&gt;</code><br><small>方法返回</small> | 列举可见的直接子项，返回名称、类型和可用的元数据。拒绝读取的路径不会列出。 |
| <a class="api-member" id="virtualfilesystem-listdir-path" data-path="listDir.path" href="#virtualfilesystem-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 逻辑目录路径。传 / 列出顶层挂载，传 /workspace 列出工作区内容。 |
| <a class="api-member" id="virtualfilesystem-listdir-limit" data-path="listDir.limit" href="#virtualfilesystem-listdir-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `100000`</small> | 遍历条目硬上限。超限时报错，不返回截断列表。 |

## `readRange`

| [`VirtualFileSystem`](#virtualfilesystem) · `readRange` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-readrange" data-path="readRange" href="#virtualfilesystem-readrange"><code>readRange()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 按偏移读取授权文件。无分块能力的卷可能需要整读。 |
| <a class="api-member" id="virtualfilesystem-readrange-path" data-path="readRange.path" href="#virtualfilesystem-readrange-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-readrange-offset" data-path="readRange.offset" href="#virtualfilesystem-readrange-offset"><code>offset</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 起始字节偏移。 |
| <a class="api-member" id="virtualfilesystem-readrange-length" data-path="readRange.length" href="#virtualfilesystem-readrange-length"><code>length</code></a><br><code class="api-type">number</code><br><small>参数 · 必填</small> | 最多返回的字节数。 |

## `stat`

| [`VirtualFileSystem`](#virtualfilesystem) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-stat" data-path="stat" href="#virtualfilesystem-stat"><code>stat()</code></a><br><code class="api-type">Promise&lt;VolumeFileStat&gt;</code><br><small>方法返回</small> | 读取授权路径的元数据。优先使用卷提供的 stat，缺失字段保持未知。 |
| <a class="api-member" id="virtualfilesystem-stat-path" data-path="stat.path" href="#virtualfilesystem-stat-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `find`

| [`VirtualFileSystem`](#virtualfilesystem) · `find` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-find" data-path="find" href="#virtualfilesystem-find"><code>find()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回符合 glob 的可见文件路径。内容提示交给卷索引，调用方可再核实正文。 |
| <a class="api-member" id="virtualfilesystem-find-path" data-path="find.path" href="#virtualfilesystem-find-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-find-glob" data-path="find.glob" href="#virtualfilesystem-find-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 可选 · 默认 `"**/*"`</small> | 提供给卷索引的路径模式。 |
| <a class="api-member" id="virtualfilesystem-find-pattern" data-path="find.pattern" href="#virtualfilesystem-find-pattern"><code>pattern</code></a><br><code class="api-type">string</code><br><small>参数 · 可选</small> | 提供给卷索引的内容模式。 |
| <a class="api-member" id="virtualfilesystem-find-limit" data-path="find.limit" href="#virtualfilesystem-find-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `4096`</small> | 访问条目上限，默认 4096。 |
| <a class="api-member" id="virtualfilesystem-find-signal" data-path="find.signal" href="#virtualfilesystem-find-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 可选</small> | 中止候选遍历。 |

## `searchCandidates`

| [`VirtualFileSystem`](#virtualfilesystem) · `searchCandidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-searchcandidates" data-path="searchCandidates" href="#virtualfilesystem-searchcandidates"><code>searchCandidates()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 返回预算内的可见候选。需要最终匹配时使用 find 或自行过滤。 |
| <a class="api-member" id="virtualfilesystem-searchcandidates-path" data-path="searchCandidates.path" href="#virtualfilesystem-searchcandidates-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-searchcandidates-glob" data-path="searchCandidates.glob" href="#virtualfilesystem-searchcandidates-glob"><code>glob</code></a><br><code class="api-type">string</code><br><small>参数 · 可选 · 默认 `"**/*"`</small> | 提供给卷索引的文件名提示。 |
| <a class="api-member" id="virtualfilesystem-searchcandidates-pattern" data-path="searchCandidates.pattern" href="#virtualfilesystem-searchcandidates-pattern"><code>pattern</code></a><br><code class="api-type">string</code><br><small>参数 · 可选</small> | 提供给卷索引的内容提示。 |
| <a class="api-member" id="virtualfilesystem-searchcandidates-limit" data-path="searchCandidates.limit" href="#virtualfilesystem-searchcandidates-limit"><code>limit</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `4096`</small> | 访问条目上限，默认 4096。 |
| <a class="api-member" id="virtualfilesystem-searchcandidates-signal" data-path="searchCandidates.signal" href="#virtualfilesystem-searchcandidates-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 可选</small> | 中止候选遍历。 |

## `download`

| [`VirtualFileSystem`](#virtualfilesystem) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-download" data-path="download" href="#virtualfilesystem-download"><code>download()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBufferLike&gt;&gt;</code><br><small>方法返回</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="virtualfilesystem-download-path" data-path="download.path" href="#virtualfilesystem-download-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-download-maxbytes" data-path="download.maxBytes" href="#virtualfilesystem-download-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `upload`

| [`VirtualFileSystem`](#virtualfilesystem) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-upload" data-path="upload" href="#virtualfilesystem-upload"><code>upload()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="virtualfilesystem-upload-path" data-path="upload.path" href="#virtualfilesystem-upload-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-upload-data" data-path="upload.data" href="#virtualfilesystem-upload-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 要保存的二进制内容，最大 64 MiB。 |
| <a class="api-member" id="virtualfilesystem-upload-exclusive" data-path="upload.exclusive" href="#virtualfilesystem-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">boolean &#124; undefined</code><br><small>参数 · 选项对象内 · 可选 · 默认 `false`</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `readFile`

| [`VirtualFileSystem`](#virtualfilesystem) · `readFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-readfile" data-path="readFile" href="#virtualfilesystem-readfile"><code>readFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="virtualfilesystem-readfile-path" data-path="readFile.path" href="#virtualfilesystem-readfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `writeFile`

| [`VirtualFileSystem`](#virtualfilesystem) · `writeFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-writefile" data-path="writeFile" href="#virtualfilesystem-writefile"><code>writeFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="virtualfilesystem-writefile-path" data-path="writeFile.path" href="#virtualfilesystem-writefile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-writefile-text" data-path="writeFile.text" href="#virtualfilesystem-writefile-text"><code>text</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="virtualfilesystem-writefile-opts" data-path="writeFile.opts" href="#virtualfilesystem-writefile-opts"><code>opts</code></a><br><code class="api-type">{ exclusive?: boolean; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 透传给 upload 的写入选项。可传 { exclusive: true } 仅允许新建。 |
| <a class="api-member" id="virtualfilesystem-writefile-opts-exclusive" data-path="writeFile.opts.exclusive" href="#virtualfilesystem-writefile-opts-exclusive"><code>opts.<wbr>exclusive</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `commit`

| [`VirtualFileSystem`](#virtualfilesystem) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-commit" data-path="commit" href="#virtualfilesystem-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 提交手动模式下待处理的暂存卷差异。版本冲突时拒绝覆盖。 |
| <a class="api-member" id="virtualfilesystem-commit-path" data-path="commit.path" href="#virtualfilesystem-commit-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-commit-data" data-path="commit.data" href="#virtualfilesystem-commit-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 写入的完整二进制内容。 |
| <a class="api-member" id="virtualfilesystem-commit-options" data-path="commit.options" href="#virtualfilesystem-commit-options"><code>options</code></a><br><code class="api-type">VolumeCommitOptions</code><br><small>参数 · 必填</small> | 预期版本。新建文件使用空版本。 |

## `mkdir`

| [`VirtualFileSystem`](#virtualfilesystem) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-mkdir" data-path="mkdir" href="#virtualfilesystem-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在已挂载的卷内创建目录。父目录须已存在，且卷必须允许 mkdir。 |
| <a class="api-member" id="virtualfilesystem-mkdir-path" data-path="mkdir.path" href="#virtualfilesystem-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `remove`

| [`VirtualFileSystem`](#virtualfilesystem) · `remove` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-remove" data-path="remove" href="#virtualfilesystem-remove"><code>remove()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件或空目录，不做递归删除。 |
| <a class="api-member" id="virtualfilesystem-remove-path" data-path="remove.path" href="#virtualfilesystem-remove-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-remove-directory" data-path="remove.directory" href="#virtualfilesystem-remove-directory"><code>directory</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `false`</small> | 默认按文件删除。删除空目录时必须设为真。 |

## `rename`

| [`VirtualFileSystem`](#virtualfilesystem) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-rename" data-path="rename" href="#virtualfilesystem-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在同一个卷内移动或重命名，跨卷操作会被拒绝。 |
| <a class="api-member" id="virtualfilesystem-rename-path" data-path="rename.path" href="#virtualfilesystem-rename-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-rename-to" data-path="rename.to" href="#virtualfilesystem-rename-to"><code>to</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的逻辑绝对路径，必须与源路径属于同一挂载。 |

## `snapshot`

| [`VirtualFileSystem`](#virtualfilesystem) · `snapshot` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-snapshot" data-path="snapshot" href="#virtualfilesystem-snapshot"><code>snapshot()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 立即导出指定挂载点 中的可见文件和目录。需要等待脚本时使用会话的 snapshot。 |
| <a class="api-member" id="virtualfilesystem-snapshot-mount" data-path="snapshot.mount" href="#virtualfilesystem-snapshot-mount"><code>mount</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 必填，要保存的源挂载点，例如 /project。 |

## `restore`

| [`VirtualFileSystem`](#virtualfilesystem) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-restore" data-path="restore" href="#virtualfilesystem-restore"><code>restore()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 立即验证并恢复 ZIP 到指定挂载点。需要排队时使用会话的 restore。 |
| <a class="api-member" id="virtualfilesystem-restore-data" data-path="restore.data" href="#virtualfilesystem-restore-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 内存 ZIP 字节，只包含所选卷内的相对路径。 |
| <a class="api-member" id="virtualfilesystem-restore-options" data-path="restore.options" href="#virtualfilesystem-restore-options"><code>options</code></a><br><code class="api-type">{ mount: string; replace?: boolean; }</code><br><small>参数 · 必填</small> | 必填，指定目标卷和可选的替换策略。 |
| <a class="api-member" id="virtualfilesystem-restore-options-mount" data-path="restore.options.mount" href="#virtualfilesystem-restore-options-mount"><code>options.<wbr>mount</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 必填，接收文件的目标挂载点，例如 /project。 |
| <a class="api-member" id="virtualfilesystem-restore-options-replace" data-path="restore.options.replace" href="#virtualfilesystem-restore-options-replace"><code>options.<wbr>replace</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 显式允许覆盖目标卷的可见文件，默认关闭。 |

## 定义与源码注释

```ts
/** Route logical paths to host volumes without allocating compute. Session views have fixed mounts. */
export declare class VirtualFileSystem extends BaseFileSystem {
  constructor(
    mounts?: VolumeMounts,
    permissions?: Pick<SandboxPolicy, "denyRead" | "denyWrite">,
  );
  /** Add a top-level mount to a standalone view. Existing sessions retain their bindings. */
  mount(target: string, source: Volume): void;
  unmount(target: string): void;
  iterDir(path: string): AsyncIterable<VolumeEntry>;
  listDir(path: string, limit?: number): Promise<VolumeEntry[]>;
  readRange(
    path: string,
    offset: number,
    length: number,
  ): Promise<Uint8Array<ArrayBuffer>>;
  stat(path: string): Promise<VolumeFileStat>;
  /** Return file paths matching the glob. */
  find(
    path: string,
    glob?: string,
    pattern?: string,
    limit?: number,
    signal?: AbortSignal,
  ): Promise<string[]>;
  searchCandidates(
    path: string,
    glob?: string,
    pattern?: string,
    limit?: number,
    signal?: AbortSignal,
  ): Promise<string[]>;
  download(
    path: string,
    maxBytes?: number,
  ): Promise<Uint8Array<ArrayBufferLike>>;
  upload(
    path: string,
    data: Uint8Array,
    {
      exclusive,
    }?: {
      exclusive?: boolean | undefined;
    },
  ): Promise<string>;
  readFile(path: string): Promise<string>;
  writeFile(
    path: string,
    text: string,
    opts?: {
      exclusive?: boolean;
    },
  ): Promise<string>;
  commit(
    path: string,
    data: Uint8Array,
    options: VolumeCommitOptions,
  ): Promise<string>;
  mkdir(path: string): Promise<void>;
  remove(path: string, directory?: boolean): Promise<void>;
  rename(path: string, to: string): Promise<void>;
  /** Build a ZIP of the visible files under one mount. */
  snapshot(mount: string): Promise<Uint8Array<ArrayBuffer>>;
  /** Restore a validated ZIP to one mount. Existing contents require explicit replacement. */
  restore(
    data: Uint8Array,
    options: {
      mount: string;
      replace?: boolean;
    },
  ): Promise<void>;
}
```

<!-- /api -->
