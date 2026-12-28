---
title: VirtualFileSystem · Python API
pageClass: api-reference api-detail
---

# VirtualFileSystem {#virtualfilesystem}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `VirtualFileSystem`](../typescript/virtualfilesystem)

[虚拟文件系统](../../volumes/vfs)统一解析挂载和路径权限。可以在计算实例启动前准备文件，再把挂载传给沙箱或会话。

<!-- api:VirtualFileSystem -->

类 · `from best_sandbox import VirtualFileSystem` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/vfs.py#L94)

**方法索引**　[`__init__`](#virtualfilesystem-init) · [`mount`](#virtualfilesystem-mount) · [`unmount`](#virtualfilesystem-unmount) · [`iterdir`](#virtualfilesystem-iterdir) · [`listdir`](#virtualfilesystem-listdir) · [`read_range`](#virtualfilesystem-read-range) · [`stat`](#virtualfilesystem-stat) · [`find`](#virtualfilesystem-find) · [`search_candidates`](#virtualfilesystem-search-candidates) · [`download`](#virtualfilesystem-download) · [`read_file`](#virtualfilesystem-read-file) · [`write_file`](#virtualfilesystem-write-file) · [`commit`](#virtualfilesystem-commit) · [`upload`](#virtualfilesystem-upload) · [`mkdir`](#virtualfilesystem-mkdir) · [`remove`](#virtualfilesystem-remove) · [`rename`](#virtualfilesystem-rename) · [`snapshot`](#virtualfilesystem-snapshot) · [`restore`](#virtualfilesystem-restore)

## `__init__`

| [`VirtualFileSystem`](#virtualfilesystem) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-init" data-path="__init__" href="#virtualfilesystem-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a></code><br><small>构造</small> | 创建独立的宿主文件视图。可用 mount 添加卷。快照操作需要指定一个已挂载的卷。 |
| <a class="api-member" id="virtualfilesystem-init-mounts" data-path="__init__.mounts" href="#virtualfilesystem-init-mounts"><code>mounts</code></a><br><code class="api-type">VolumeMounts &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="virtualfilesystem-init-permissions" data-path="__init__.permissions" href="#virtualfilesystem-init-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 路径限制，传入会话时只合并文件拒绝规则。网络由沙箱策略控制。 |

## `mount`

| [`VirtualFileSystem`](#virtualfilesystem) · `mount` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-mount" data-path="mount" href="#virtualfilesystem-mount"><code>mount()</code></a><br><code class="api-type">None</code><br><small>方法返回</small> | 添加顶层挂载。系统路径和 /tmp 不可挂载。与现有路径重名时失败，会话内的视图不可再添加挂载。 |
| <a class="api-member" id="virtualfilesystem-mount-target" data-path="mount.target" href="#virtualfilesystem-mount-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 单层逻辑绝对路径，例如 /input。 |
| <a class="api-member" id="virtualfilesystem-mount-source" data-path="mount.source" href="#virtualfilesystem-mount-source"><code>source</code></a><br><code class="api-type">Volume</code><br><small>参数 · 必填</small> | 应用授权的卷对象。多个视图可引用同一对象。 |

## `unmount`

| [`VirtualFileSystem`](#virtualfilesystem) · `unmount` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-unmount" data-path="unmount" href="#virtualfilesystem-unmount"><code>unmount()</code></a><br><code class="api-type">None</code><br><small>方法返回</small> | 解除独立文件树的顶层挂载。已创建的会话保留原绑定。 |
| <a class="api-member" id="virtualfilesystem-unmount-target" data-path="unmount.target" href="#virtualfilesystem-unmount-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 已挂载的顶层绝对路径。 |

## `iterdir`

| [`VirtualFileSystem`](#virtualfilesystem) · `iterdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-iterdir" data-path="iterdir" href="#virtualfilesystem-iterdir"><code>iterdir()</code></a><br><code class="api-type">AsyncIterable&#91;VolumeEntry&#93;</code><br><small>async · 方法返回 · 调用约定</small> | 按卷提供的顺序流式枚举目录。挂载变更或会话关闭后停止读取。 |
| <a class="api-member" id="virtualfilesystem-iterdir-path" data-path="iterdir.path" href="#virtualfilesystem-iterdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `listdir`

| [`VirtualFileSystem`](#virtualfilesystem) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-listdir" data-path="listdir" href="#virtualfilesystem-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;VolumeEntry&#93;</code><br><small>async · 方法返回</small> | 列举可见的直接子项，返回名称、类型和可用的元数据。拒绝读取的路径不会列出。 |
| <a class="api-member" id="virtualfilesystem-listdir-path" data-path="listdir.path" href="#virtualfilesystem-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 逻辑目录路径。传 / 列出顶层挂载，传 /workspace 列出工作区内容。 |
| <a class="api-member" id="virtualfilesystem-listdir-limit" data-path="listdir.limit" href="#virtualfilesystem-listdir-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 可选 · 默认 `100000`</small> | 遍历条目硬上限。超限时报错，不返回截断列表。 |

## `read_range`

| [`VirtualFileSystem`](#virtualfilesystem) · `read_range` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-read-range" data-path="read_range" href="#virtualfilesystem-read-range"><code>read_range()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 按偏移读取授权文件。无分块能力的卷可能需要整读。 |
| <a class="api-member" id="virtualfilesystem-read-range-path" data-path="read_range.path" href="#virtualfilesystem-read-range-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-read-range-offset" data-path="read_range.offset" href="#virtualfilesystem-read-range-offset"><code>offset</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 起始字节偏移。 |
| <a class="api-member" id="virtualfilesystem-read-range-length" data-path="read_range.length" href="#virtualfilesystem-read-range-length"><code>length</code></a><br><code class="api-type">int</code><br><small>参数 · 必填</small> | 最多返回的字节数。 |

## `stat`

| [`VirtualFileSystem`](#virtualfilesystem) · `stat` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-stat" data-path="stat" href="#virtualfilesystem-stat"><code>stat()</code></a><br><code class="api-type">VolumeFileStat</code><br><small>async · 方法返回</small> | 读取授权路径的元数据。优先使用卷提供的 stat，缺失字段保持未知。 |
| <a class="api-member" id="virtualfilesystem-stat-path" data-path="stat.path" href="#virtualfilesystem-stat-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `find`

| [`VirtualFileSystem`](#virtualfilesystem) · `find` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-find" data-path="find" href="#virtualfilesystem-find"><code>find()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回</small> | 返回符合 glob 的可见文件路径。内容提示交给卷索引，调用方可再核实正文。 |
| <a class="api-member" id="virtualfilesystem-find-path" data-path="find.path" href="#virtualfilesystem-find-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-find-glob" data-path="find.glob" href="#virtualfilesystem-find-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 可选 · 默认 `'**/*'`</small> | 提供给卷索引的路径模式。 |
| <a class="api-member" id="virtualfilesystem-find-pattern" data-path="find.pattern" href="#virtualfilesystem-find-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 提供给卷索引的内容模式。 |
| <a class="api-member" id="virtualfilesystem-find-limit" data-path="find.limit" href="#virtualfilesystem-find-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 可选 · 默认 `4096`</small> | 访问条目上限，默认 4096。 |

## `search_candidates`

| [`VirtualFileSystem`](#virtualfilesystem) · `search_candidates` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-search-candidates" data-path="search_candidates" href="#virtualfilesystem-search-candidates"><code>search_candidates()</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>async · 方法返回</small> | 返回预算内的可见候选。需要最终匹配时使用 find 或自行过滤。 |
| <a class="api-member" id="virtualfilesystem-search-candidates-path" data-path="search_candidates.path" href="#virtualfilesystem-search-candidates-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-search-candidates-glob" data-path="search_candidates.glob" href="#virtualfilesystem-search-candidates-glob"><code>glob</code></a><br><code class="api-type">str</code><br><small>参数 · 可选 · 默认 `'**/*'`</small> | 提供给卷索引的文件名提示。 |
| <a class="api-member" id="virtualfilesystem-search-candidates-pattern" data-path="search_candidates.pattern" href="#virtualfilesystem-search-candidates-pattern"><code>pattern</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 提供给卷索引的内容提示。 |
| <a class="api-member" id="virtualfilesystem-search-candidates-limit" data-path="search_candidates.limit" href="#virtualfilesystem-search-candidates-limit"><code>limit</code></a><br><code class="api-type">int</code><br><small>参数 · 可选 · 默认 `4096`</small> | 访问条目上限，默认 4096。 |

## `download`

| [`VirtualFileSystem`](#virtualfilesystem) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-download" data-path="download" href="#virtualfilesystem-download"><code>download()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="virtualfilesystem-download-path" data-path="download.path" href="#virtualfilesystem-download-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-download-max-bytes" data-path="download.max_bytes" href="#virtualfilesystem-download-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 调用约定</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_file`

| [`VirtualFileSystem`](#virtualfilesystem) · `read_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-read-file" data-path="read_file" href="#virtualfilesystem-read-file"><code>read_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="virtualfilesystem-read-file-path" data-path="read_file.path" href="#virtualfilesystem-read-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `write_file`

| [`VirtualFileSystem`](#virtualfilesystem) · `write_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-write-file" data-path="write_file" href="#virtualfilesystem-write-file"><code>write_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="virtualfilesystem-write-file-path" data-path="write_file.path" href="#virtualfilesystem-write-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-write-file-text" data-path="write_file.text" href="#virtualfilesystem-write-file-text"><code>text</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="virtualfilesystem-write-file-exclusive" data-path="write_file.exclusive" href="#virtualfilesystem-write-file-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `commit`

| [`VirtualFileSystem`](#virtualfilesystem) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-commit" data-path="commit" href="#virtualfilesystem-commit"><code>commit()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回</small> | 提交手动模式下待处理的暂存卷差异。版本冲突时拒绝覆盖。 |
| <a class="api-member" id="virtualfilesystem-commit-path" data-path="commit.path" href="#virtualfilesystem-commit-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-commit-data" data-path="commit.data" href="#virtualfilesystem-commit-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 写入的完整二进制内容。 |
| <a class="api-member" id="virtualfilesystem-commit-version" data-path="commit.version" href="#virtualfilesystem-commit-version"><code>version</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 必填</small> | 上次读取的文件版本，新建时传 None。 |

## `upload`

| [`VirtualFileSystem`](#virtualfilesystem) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-upload" data-path="upload" href="#virtualfilesystem-upload"><code>upload()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="virtualfilesystem-upload-path" data-path="upload.path" href="#virtualfilesystem-upload-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-upload-data" data-path="upload.data" href="#virtualfilesystem-upload-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 要保存的二进制内容，最大 64 MiB。 |
| <a class="api-member" id="virtualfilesystem-upload-exclusive" data-path="upload.exclusive" href="#virtualfilesystem-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `mkdir`

| [`VirtualFileSystem`](#virtualfilesystem) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-mkdir" data-path="mkdir" href="#virtualfilesystem-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在已挂载的卷内创建目录。父目录须已存在，且卷必须允许 mkdir。 |
| <a class="api-member" id="virtualfilesystem-mkdir-path" data-path="mkdir.path" href="#virtualfilesystem-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `remove`

| [`VirtualFileSystem`](#virtualfilesystem) · `remove` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-remove" data-path="remove" href="#virtualfilesystem-remove"><code>remove()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件或空目录，不做递归删除。 |
| <a class="api-member" id="virtualfilesystem-remove-path" data-path="remove.path" href="#virtualfilesystem-remove-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-remove-directory" data-path="remove.directory" href="#virtualfilesystem-remove-directory"><code>directory</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 默认按文件删除。删除空目录时必须设为真。 |

## `rename`

| [`VirtualFileSystem`](#virtualfilesystem) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-rename" data-path="rename" href="#virtualfilesystem-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在同一个卷内移动或重命名，跨卷操作会被拒绝。 |
| <a class="api-member" id="virtualfilesystem-rename-path" data-path="rename.path" href="#virtualfilesystem-rename-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-rename-target" data-path="rename.target" href="#virtualfilesystem-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 目标的逻辑绝对路径，必须与源路径属于同一挂载。 |

## `snapshot`

| [`VirtualFileSystem`](#virtualfilesystem) · `snapshot` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-snapshot" data-path="snapshot" href="#virtualfilesystem-snapshot"><code>snapshot()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 立即导出指定挂载点 中的可见文件和目录。需要等待脚本时使用会话的 snapshot。 |
| <a class="api-member" id="virtualfilesystem-snapshot-mount" data-path="snapshot.mount" href="#virtualfilesystem-snapshot-mount"><code>mount</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 必填，要保存的源挂载点，例如 /project。 |

## `restore`

| [`VirtualFileSystem`](#virtualfilesystem) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-restore" data-path="restore" href="#virtualfilesystem-restore"><code>restore()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 立即验证并恢复 ZIP 到指定挂载点。需要排队时使用会话的 restore。 |
| <a class="api-member" id="virtualfilesystem-restore-data" data-path="restore.data" href="#virtualfilesystem-restore-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 内存 ZIP 字节，只包含所选卷内的相对路径。 |
| <a class="api-member" id="virtualfilesystem-restore-mount" data-path="restore.mount" href="#virtualfilesystem-restore-mount"><code>mount</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 必填</small> | 必填，接收文件的目标挂载点，例如 /project。 |
| <a class="api-member" id="virtualfilesystem-restore-replace" data-path="restore.replace" href="#virtualfilesystem-restore-replace"><code>replace</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 显式开启后替换目标卷的可见文件，删除快照中没有的可见文件。默认关闭。 |

## 定义与源码注释

```python
class VirtualFileSystem(BaseFileSystem):
    """Route absolute paths to host volumes without allocating compute. Session views have fixed mounts."""
    def __init__(
        self,
        mounts: VolumeMounts | None = None,
        *,
        permissions: SandboxPermissions | None = None,
    ): ...

    def mount(self, target: str, source: Volume) -> None:
        """Add a top-level mount to a standalone view. Existing session views stay unchanged."""
        ...

    def unmount(self, target: str) -> None: ...

    async def iterdir(self, path: str): ...

    @_tracked
    async def listdir(self, path: str, limit: int = 100000) -> list[VolumeEntry]: ...

    @_tracked
    async def read_range(self, path: str, offset: int, length: int) -> bytes: ...

    @_tracked
    async def stat(self, path: str) -> VolumeFileStat: ...

    @_tracked
    async def find(
        self,
        path: str,
        glob: str = "**/*",
        pattern: str | None = None,
        limit: int = 4096,
    ) -> list[str]:
        """Return candidates for the host search tool, which checks the final match."""
        ...

    @_tracked
    async def search_candidates(
        self,
        path: str,
        glob: str = "**/*",
        pattern: str | None = None,
        limit: int = 4096,
    ) -> list[str]: ...

    @_tracked
    async def download(self, path, *, max_bytes=VOLUME_MAX_BYTES): ...

    async def read_file(self, path: str) -> str:
        """Read a UTF-8 text file through the session's authorized view."""
        ...

    async def write_file(self, path: str, text: str, *, exclusive: bool = False) -> str:
        """Write a UTF-8 text file using the session's version checks."""
        ...

    @_tracked
    async def commit(self, path: str, data: bytes, *, version: str | None) -> str: ...

    @_tracked
    async def upload(self, path, data, *, exclusive=False): ...

    @_tracked
    async def mkdir(self, path): ...

    @_tracked
    async def remove(self, path, *, directory=False): ...

    @_tracked
    async def rename(self, path, target): ...

    @_tracked
    async def snapshot(self, mount: str) -> bytes: ...

    @_tracked
    async def restore(self, data: bytes, *, mount: str, replace: bool = False) -> None: ...
```

<!-- /api -->
