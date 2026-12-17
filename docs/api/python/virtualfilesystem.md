---
title: VirtualFileSystem · Python API
pageClass: api-reference api-detail
---

# VirtualFileSystem {#virtualfilesystem}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `VirtualFileSystem`](../typescript/virtualfilesystem)

[虚拟文件系统](../../volumes/vfs)统一解析挂载和路径权限。可以在计算实例启动前准备文件，再把挂载传给沙箱或会话。

<!-- api:VirtualFileSystem -->

类 · `from best_sandbox import VirtualFileSystem` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/vfs.py#L61)

**方法索引**　[`__init__`](#virtualfilesystem-init) · [`mount`](#virtualfilesystem-mount) · [`listdir`](#virtualfilesystem-listdir) · [`download`](#virtualfilesystem-download) · [`read_file`](#virtualfilesystem-read-file) · [`upload`](#virtualfilesystem-upload) · [`write_file`](#virtualfilesystem-write-file) · [`mkdir`](#virtualfilesystem-mkdir) · [`remove`](#virtualfilesystem-remove) · [`rename`](#virtualfilesystem-rename) · [`snapshot`](#virtualfilesystem-snapshot) · [`restore`](#virtualfilesystem-restore)

## 成员与类型

| [`VirtualFileSystem`](#virtualfilesystem) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-workspace-path" data-path="workspace_path" href="#virtualfilesystem-workspace-path"><code>workspace_path</code></a><br><code class="api-type">str</code><br><small>只读 · 属性</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |

## `__init__`

| [`VirtualFileSystem`](#virtualfilesystem) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-init" data-path="__init__" href="#virtualfilesystem-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a></code><br><small>构造</small> | 创建独立的宿主文件视图。独立使用时可用 mount 添加卷，工作区需自行挂载。 |
| <a class="api-member" id="virtualfilesystem-init-mounts" data-path="__init__.mounts" href="#virtualfilesystem-init-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a> &#124; None</code><br><small>参数 · 可选 · 默认 `None`</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="virtualfilesystem-init-permissions" data-path="__init__.permissions" href="#virtualfilesystem-init-permissions"><code>permissions</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a> &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 路径限制，传入会话时只合并文件拒绝规则。网络由沙箱策略控制。 |
| <a class="api-member" id="virtualfilesystem-init-workspace-path" data-path="__init__.workspace_path" href="#virtualfilesystem-init-workspace-path"><code>workspace_path</code></a><br><code class="api-type">str</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `"/workspace"`</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |

## `mount`

| [`VirtualFileSystem`](#virtualfilesystem) · `mount` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-mount" data-path="mount" href="#virtualfilesystem-mount"><code>mount()</code></a><br><code class="api-type">None</code><br><small>方法返回</small> | 添加顶层挂载。与现有路径重名时失败，会话内的视图不可再添加挂载。 |
| <a class="api-member" id="virtualfilesystem-mount-target" data-path="mount.target" href="#virtualfilesystem-mount-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 单层逻辑绝对路径，例如 /input。 |
| <a class="api-member" id="virtualfilesystem-mount-source" data-path="mount.source" href="#virtualfilesystem-mount-source"><code>source</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 应用授权的卷对象。多个视图可引用同一对象。 |

## `listdir`

| [`VirtualFileSystem`](#virtualfilesystem) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-listdir" data-path="listdir" href="#virtualfilesystem-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 列举可见的直接子项，返回名称、类型和可用的元数据。拒绝读取的路径不会列出。 |
| <a class="api-member" id="virtualfilesystem-listdir-path" data-path="listdir.path" href="#virtualfilesystem-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 逻辑目录路径。传 / 列出顶层挂载，传工作区路径（默认 /workspace）列出工作区内容。 |

## `download`

| [`VirtualFileSystem`](#virtualfilesystem) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-download" data-path="download" href="#virtualfilesystem-download"><code>download()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="virtualfilesystem-download-path" data-path="download.path" href="#virtualfilesystem-download-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-download-max-bytes" data-path="download.max_bytes" href="#virtualfilesystem-download-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 调用约定</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_file`

| [`VirtualFileSystem`](#virtualfilesystem) · `read_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-read-file" data-path="read_file" href="#virtualfilesystem-read-file"><code>read_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="virtualfilesystem-read-file-path" data-path="read_file.path" href="#virtualfilesystem-read-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `upload`

| [`VirtualFileSystem`](#virtualfilesystem) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-upload" data-path="upload" href="#virtualfilesystem-upload"><code>upload()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="virtualfilesystem-upload-path" data-path="upload.path" href="#virtualfilesystem-upload-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-upload-data" data-path="upload.data" href="#virtualfilesystem-upload-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 要保存的二进制内容，最大 64 MiB。 |
| <a class="api-member" id="virtualfilesystem-upload-exclusive" data-path="upload.exclusive" href="#virtualfilesystem-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `write_file`

| [`VirtualFileSystem`](#virtualfilesystem) · `write_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-write-file" data-path="write_file" href="#virtualfilesystem-write-file"><code>write_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="virtualfilesystem-write-file-path" data-path="write_file.path" href="#virtualfilesystem-write-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-write-file-text" data-path="write_file.text" href="#virtualfilesystem-write-file-text"><code>text</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="virtualfilesystem-write-file-kwargs" data-path="write_file.&#42;&#42;kwargs" href="#virtualfilesystem-write-file-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">bool</code><br><small>透传 · 调用约定</small> | 传给 upload 的关键字选项。exclusive 默认为 False，设为 True 可防止意外覆盖。 |
| <a class="api-member" id="virtualfilesystem-write-file-exclusive" data-path="write_file.exclusive" href="#virtualfilesystem-write-file-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 关键字 · 可选 · 默认 `False` · 调用约定 · 转交 [`upload`](./virtualfilesystem#virtualfilesystem-upload)</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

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
| <a class="api-member" id="virtualfilesystem-snapshot" data-path="snapshot" href="#virtualfilesystem-snapshot"><code>snapshot()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 立即导出已挂载的工作区 中的可见文件和目录。需要等待脚本时使用会话的 snapshot。 |

## `restore`

| [`VirtualFileSystem`](#virtualfilesystem) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-restore" data-path="restore" href="#virtualfilesystem-restore"><code>restore()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 立即验证并恢复 ZIP 到已挂载的工作区。需要排队时使用会话的 restore。 |
| <a class="api-member" id="virtualfilesystem-restore-data" data-path="restore.data" href="#virtualfilesystem-restore-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 内存 ZIP 字节，只包含工作区根目录下的相对路径。 |
| <a class="api-member" id="virtualfilesystem-restore-replace" data-path="restore.replace" href="#virtualfilesystem-restore-replace"><code>replace</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 显式开启后替换可见工作区，删除快照中没有的可见文件。默认关闭。 |

## 定义与源码注释

```python
class VirtualFileSystem:
    """Route absolute paths to host volumes without allocating compute. Session views have fixed mounts."""
    def __init__(
        self,
        mounts: VolumeMounts | None = None,
        *,
        permissions: SandboxPermissions | None = None,
        workspace_path: str = _DEFAULT_WORKSPACE_PATH,
    ): ...

    @property
    def workspace_path(self) -> str:
        """Logical root used by workspace snapshots and restores."""
        ...

    def mount(self, target: str, source: Volume) -> None:
        """Add a top-level mount to a standalone view. Existing session views stay unchanged."""
        ...

    @_tracked
    async def listdir(self, path: str) -> list[VolumeEntry]:
        """List authorized direct children without exposing hidden paths."""
        ...

    @_tracked
    async def download(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        ...

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        ...

    @_tracked
    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        ...

    async def write_file(self, path, text, **kwargs):
        """Encode text as UTF-8 and apply the same version checks as a binary upload."""
        ...

    @_tracked
    async def mkdir(self, path): ...

    @_tracked
    async def remove(self, path, *, directory=False): ...

    @_tracked
    async def rename(self, path, target):
        """Move an entry within a single volume after checking both paths."""
        ...

    @_tracked
    async def snapshot(self) -> bytes:
        """Build an in-memory ZIP of the visible workspace."""
        ...

    @_tracked
    async def restore(self, data: bytes, *, replace: bool = False) -> None:
        """Restore a validated ZIP to an empty workspace, or explicitly replace its visible contents."""
        ...
```

<!-- /api -->
