---
title: SandboxSession · Python API
pageClass: api-reference api-detail
---

# SandboxSession {#sandboxsession}

[Python API](../python) · [入口与会话](../python#入口与会话) · [TypeScript 的 `SandboxSession`](../typescript/sandboxsession)

[会话](../../concepts/session)由 `box.spawn()` 创建。文件路径使用 `/workspace/file.txt` 形式的逻辑绝对路径。脚本里的等价写法为 `workspace/file.txt`。

<!-- api:SandboxSession -->

类 · `from best_sandbox import SandboxSession` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/core.py#L503)

**方法索引**　[`__init__`](#sandboxsession-init) · [`inspect`](#sandboxsession-inspect) · [`listdir`](#sandboxsession-listdir) · [`download`](#sandboxsession-download) · [`read_file`](#sandboxsession-read-file) · [`upload`](#sandboxsession-upload) · [`write_file`](#sandboxsession-write-file) · [`mkdir`](#sandboxsession-mkdir) · [`remove`](#sandboxsession-remove) · [`rename`](#sandboxsession-rename) · [`archive`](#sandboxsession-archive) · [`snapshot`](#sandboxsession-snapshot) · [`restore`](#sandboxsession-restore) · [`call`](#sandboxsession-call) · [`set_resource`](#sandboxsession-set-resource) · [`commit`](#sandboxsession-commit) · [`discard`](#sandboxsession-discard) · [`bind_runtime`](#sandboxsession-bind-runtime) · [`run`](#sandboxsession-run) · [`run_file`](#sandboxsession-run-file) · [`bash`](#sandboxsession-bash) · [`python`](#sandboxsession-python) · [`ts`](#sandboxsession-ts) · [`js`](#sandboxsession-js) · [`cancel`](#sandboxsession-cancel) · [`close`](#sandboxsession-close)

## 成员与类型

| [`SandboxSession`](#sandboxsession) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-vfs" data-path="vfs" href="#sandboxsession-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem.html">VirtualFileSystem</a></code><br><small>属性 · 调用约定</small> | 与会话共享文件和权限的固定视图，不能再挂载新卷。会话关闭后停止服务。 |
| <a class="api-member" id="sandboxsession-mounts" data-path="mounts" href="#sandboxsession-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts.html">VolumeMounts</a></code><br><small>属性 · 调用约定</small> | 逻辑根路径到卷实例的只读映射，包括默认的 /workspace。直接访问卷会跳过会话路径限制。 |
| <a class="api-member" id="sandboxsession-owner" data-path="owner" href="#sandboxsession-owner"><code>owner</code></a><br><code class="api-type"><a href="./sandbox.html">Sandbox</a></code><br><small>属性 · 调用约定</small> | 拥有此会话的 Sandbox，负责后端及会话生命周期。 |
| <a class="api-member" id="sandboxsession-scope" data-path="scope" href="#sandboxsession-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>属性 · 调用约定</small> | 当前身份与权限快照。会话默认环境可从 scope.env 读取。 |
| <a class="api-member" id="sandboxsession-commands" data-path="commands" href="#sandboxsession-commands"><code>commands</code></a><br><code class="api-type">dict&#91;str, <a href="./command.html">Command</a>&#93;</code><br><small>属性 · 调用约定</small> | 当前可由脚本调用的命令定义，按命令名称索引。 |
| <a class="api-member" id="sandboxsession-services" data-path="services" href="#sandboxsession-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93;</code><br><small>属性 · 调用约定</small> | 当前宿主服务及其处理函数。模型看不到此对象。 |
| <a class="api-member" id="sandboxsession-runtimes" data-path="runtimes" href="#sandboxsession-runtimes"><code>runtimes</code></a><br><code class="api-type">tuple&#91;Literal&#91;'bash', 'python', 'js', 'ts'&#93;, ...&#93;</code><br><small>只读 · 属性</small> | 可执行的语言标识，顺序由宿主配置决定。 |
| <a class="api-member" id="sandboxsession-sandbox-id" data-path="sandbox_id" href="#sandboxsession-sandbox-id"><code>sandbox_id</code></a><br><code class="api-type">str</code><br><small>只读 · 属性 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-instance-id" data-path="instance_id" href="#sandboxsession-instance-id"><code>instance_id</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 属性 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |

## `__init__`

| [`SandboxSession`](#sandboxsession) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-init" data-path="__init__" href="#sandboxsession-init"><code>__init__()</code></a><br><code class="api-type"><a href="./sandboxsession.html">SandboxSession</a></code><br><small>构造</small> | 会话的底层构造器。应用应使用 Sandbox.spawn 以正确登记和清理会话。 |
| <a class="api-member" id="sandboxsession-init-owner" data-path="__init__.owner" href="#sandboxsession-init-owner"><code>owner</code></a><br><code class="api-type"><a href="./sandbox.html">Sandbox</a></code><br><small>参数 · 必填 · 调用约定</small> | 创建此句柄的 Sandbox，提供共享配置和后端。 |
| <a class="api-member" id="sandboxsession-init-scope" data-path="__init__.scope" href="#sandboxsession-init-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填 · 调用约定</small> | 当前调用的身份、编号、权限和环境。应由 spawn 建立。 |
| <a class="api-member" id="sandboxsession-init-mounts" data-path="__init__.mounts" href="#sandboxsession-init-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts.html">VolumeMounts</a></code><br><small>参数 · 必填</small> | 合并后的路径到卷的映射，目标必须唯一。 |
| <a class="api-member" id="sandboxsession-init-commands" data-path="__init__.commands" href="#sandboxsession-init-commands"><code>commands</code></a><br><code class="api-type">dict&#91;str, <a href="./command.html">Command</a>&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 已校验且按名称索引的命令定义。 |
| <a class="api-member" id="sandboxsession-init-services" data-path="__init__.services" href="#sandboxsession-init-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 合并后的宿主服务，提供给 call 方法。 |

## `inspect`

| [`SandboxSession`](#sandboxsession) · `inspect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-inspect" data-path="inspect" href="#sandboxsession-inspect"><code>inspect()</code></a><br><code class="api-type">dict</code><br><small>方法返回 · 调用约定</small> | 返回此刻的挂载名、实例 ID 和执行状态快照，不包含源码、环境变量或文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-sandboxid" data-path="inspect.return.sandboxId" href="#sandboxsession-inspect-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">str</code><br><small>字段 · 必填 · 调用约定</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-inspect-return-instanceid" data-path="inspect.return.instanceId" href="#sandboxsession-inspect-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">str &#124; None</code><br><small>字段 · 必填 · 调用约定</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-inspect-return-mounts" data-path="inspect.return.mounts" href="#sandboxsession-inspect-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions" data-path="inspect.return.executions" href="#sandboxsession-inspect-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">dict&#91;str, str&#93;</code><br><small>字段 · 必填 · 调用约定</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |

## `listdir`

| [`SandboxSession`](#sandboxsession) · `listdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-listdir" data-path="listdir" href="#sandboxsession-listdir"><code>listdir()</code></a><br><code class="api-type">list&#91;<a href="./volumeentry.html">VolumeEntry</a>&#93;</code><br><small>async · 方法返回</small> | 列举可见的直接子项，返回名称、类型和可用的元数据。拒绝读取的路径不会列出。 |
| <a class="api-member" id="sandboxsession-listdir-path" data-path="listdir.path" href="#sandboxsession-listdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 逻辑目录路径。传 / 列出顶层挂载，传 /workspace 列出工作区内容。 |

## `download`

| [`SandboxSession`](#sandboxsession) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-download" data-path="download" href="#sandboxsession-download"><code>download()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="sandboxsession-download-path" data-path="download.path" href="#sandboxsession-download-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-download-max-bytes" data-path="download.max_bytes" href="#sandboxsession-download-max-bytes"><code>max_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VOLUME_MAX_BYTES` · 调用约定</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `read_file`

| [`SandboxSession`](#sandboxsession) · `read_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-read-file" data-path="read_file" href="#sandboxsession-read-file"><code>read_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="sandboxsession-read-file-path" data-path="read_file.path" href="#sandboxsession-read-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `upload`

| [`SandboxSession`](#sandboxsession) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-upload" data-path="upload" href="#sandboxsession-upload"><code>upload()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="sandboxsession-upload-path" data-path="upload.path" href="#sandboxsession-upload-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-upload-data" data-path="upload.data" href="#sandboxsession-upload-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填 · 调用约定</small> | 要保存的二进制内容，最大 64 MiB。 |
| <a class="api-member" id="sandboxsession-upload-exclusive" data-path="upload.exclusive" href="#sandboxsession-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `write_file`

| [`SandboxSession`](#sandboxsession) · `write_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-write-file" data-path="write_file" href="#sandboxsession-write-file"><code>write_file()</code></a><br><code class="api-type">str</code><br><small>async · 方法返回 · 调用约定</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="sandboxsession-write-file-path" data-path="write_file.path" href="#sandboxsession-write-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-write-file-text" data-path="write_file.text" href="#sandboxsession-write-file-text"><code>text</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="sandboxsession-write-file-kwargs" data-path="write_file.&#42;&#42;kwargs" href="#sandboxsession-write-file-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">bool</code><br><small>透传 · 调用约定</small> | 传给 upload 的关键字选项。exclusive 默认为 False，设为 True 可防止意外覆盖。 |
| <a class="api-member" id="sandboxsession-write-file-exclusive" data-path="write_file.exclusive" href="#sandboxsession-write-file-exclusive"><code>exclusive</code></a><br><code class="api-type">bool</code><br><small>参数 · 关键字 · 可选 · 默认 `False` · 调用约定 · 转交 [`upload`](./sandboxsession#sandboxsession-upload)</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `mkdir`

| [`SandboxSession`](#sandboxsession) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-mkdir" data-path="mkdir" href="#sandboxsession-mkdir"><code>mkdir()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在已挂载的卷内创建目录。父目录须已存在，且卷必须允许 mkdir。 |
| <a class="api-member" id="sandboxsession-mkdir-path" data-path="mkdir.path" href="#sandboxsession-mkdir-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `remove`

| [`SandboxSession`](#sandboxsession) · `remove` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-remove" data-path="remove" href="#sandboxsession-remove"><code>remove()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 删除单个文件或空目录，不做递归删除。 |
| <a class="api-member" id="sandboxsession-remove-path" data-path="remove.path" href="#sandboxsession-remove-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-remove-directory" data-path="remove.directory" href="#sandboxsession-remove-directory"><code>directory</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False` · 调用约定</small> | 默认按文件删除。删除空目录时必须设为真。 |

## `rename`

| [`SandboxSession`](#sandboxsession) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-rename" data-path="rename" href="#sandboxsession-rename"><code>rename()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 在同一个卷内移动或重命名，跨卷操作会被拒绝。 |
| <a class="api-member" id="sandboxsession-rename-path" data-path="rename.path" href="#sandboxsession-rename-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-rename-target" data-path="rename.target" href="#sandboxsession-rename-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 目标的逻辑绝对路径，必须与源路径属于同一挂载。 |

## `archive`

| [`SandboxSession`](#sandboxsession) · `archive` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-archive" data-path="archive" href="#sandboxsession-archive"><code>archive()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 将可见的工作区内容打包为内存 ZIP，不包括其他挂载。 |

## `snapshot`

| [`SandboxSession`](#sandboxsession) · `snapshot` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-snapshot" data-path="snapshot" href="#sandboxsession-snapshot"><code>snapshot()</code></a><br><code class="api-type">bytes</code><br><small>async · 方法返回</small> | 等待前面的脚本完成，再把可见的工作区保存为 ZIP 字节。 |

## `restore`

| [`SandboxSession`](#sandboxsession) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-restore" data-path="restore" href="#sandboxsession-restore"><code>restore()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 在脚本队列中验证并恢复 ZIP。默认要求可见工作区为空。 |
| <a class="api-member" id="sandboxsession-restore-data" data-path="restore.data" href="#sandboxsession-restore-data"><code>data</code></a><br><code class="api-type">bytes</code><br><small>参数 · 必填</small> | 内存 ZIP 字节，只包含工作区根目录下的相对路径。 |
| <a class="api-member" id="sandboxsession-restore-replace" data-path="restore.replace" href="#sandboxsession-restore-replace"><code>replace</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 显式开启后替换可见工作区，删除快照中没有的可见文件。默认关闭。 |

## `call`

| [`SandboxSession`](#sandboxsession) · `call` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-call" data-path="call" href="#sandboxsession-call"><code>call()</code></a><br><code class="api-type">Any</code><br><small>async · 方法返回 · 调用约定</small> | 直接调用宿主注册的服务，可等待异步结果。不会为此启动计算实例。 |
| <a class="api-member" id="sandboxsession-call-name" data-path="call.name" href="#sandboxsession-call-name"><code>name</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 服务注册名，必须在会话服务表中存在。 |
| <a class="api-member" id="sandboxsession-call-input" data-path="call.input" href="#sandboxsession-call-input"><code>input</code></a><br><code class="api-type">Any</code><br><small>参数 · 必填 · 调用约定</small> | 传给服务的业务参数。处理器的第一个参数由 SDK 注入会话作用域。 |

## `set_resource`

| [`SandboxSession`](#sandboxsession) · `set_resource` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-set-resource" data-path="set_resource" href="#sandboxsession-set-resource"><code>set_resource()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 在执行队列中增删或替换本会话的动态只读卷，不能修改固定挂载。 |
| <a class="api-member" id="sandboxsession-set-resource-target" data-path="set_resource.target" href="#sandboxsession-set-resource-target"><code>target</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 唯一的顶层逻辑路径，例如 /skills。 |
| <a class="api-member" id="sandboxsession-set-resource-source" data-path="set_resource.source" href="#sandboxsession-set-resource-source"><code>source</code></a><br><code class="api-type"><a href="./volume.html">Volume</a> &#124; None</code><br><small>参数 · 必填</small> | 由宿主授权的只读卷。传入 None 或 null 撤销已添加的资源。 |

## `commit`

| [`SandboxSession`](#sandboxsession) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-commit" data-path="commit" href="#sandboxsession-commit"><code>commit()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 提交手动模式下待处理的暂存卷差异。版本冲突时拒绝覆盖。 |

## `discard`

| [`SandboxSession`](#sandboxsession) · `discard` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-discard" data-path="discard" href="#sandboxsession-discard"><code>discard()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回</small> | 放弃待处理的暂存卷差异，保留宿主当前的文件。 |

## `bind_runtime`

| [`SandboxSession`](#sandboxsession) · `bind_runtime` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bind-runtime" data-path="bind_runtime" href="#sandboxsession-bind-runtime"><code>bind_runtime()</code></a><br><code class="api-type"><a href="./runtimeexecutor.html">RuntimeExecutor</a></code><br><small>方法返回</small> | 为现有工具绑定执行函数，固定会话、语言和资源上限。绑定时不启动计算或注册工具。 |
| <a class="api-member" id="sandboxsession-bind-runtime-kind" data-path="bind_runtime.kind" href="#sandboxsession-bind-runtime-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'bash', 'python', 'js', 'ts'&#93;</code><br><small>参数 · 必填</small> | 宿主从 runtimes 选择一个已启用的入口。禁用的入口在绑定时就会报错。 |
| <a class="api-member" id="sandboxsession-bind-runtime-timeout" data-path="bind_runtime.timeout" href="#sandboxsession-bind-runtime-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30`</small> | 每次执行的超时秒数，默认 30 秒，不计排队时间。 |
| <a class="api-member" id="sandboxsession-bind-runtime-max-output-bytes" data-path="bind_runtime.max_output_bytes" href="#sandboxsession-bind-runtime-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `65536`</small> | 单次执行的合计输出上限，默认 65,536 字节。 |

## `run`

| [`SandboxSession`](#sandboxsession) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-run" data-path="run" href="#sandboxsession-run"><code>run()</code></a><br><code class="api-type"><a href="./sandboxresult.html">SandboxResult</a></code><br><small>async · 方法返回</small> | 按已启用的语言名称执行代码，返回输出、退出码和调用编号。超时通常返回 124，取消会中断等待。 |
| <a class="api-member" id="sandboxsession-run-kind" data-path="run.kind" href="#sandboxsession-run-kind"><code>kind</code></a><br><code class="api-type">Literal&#91;'bash', 'python', 'js', 'ts'&#93;</code><br><small>参数 · 必填</small> | 内置入口 bash、python、ts 或 js。未启用的名称在入队前报错。 |
| <a class="api-member" id="sandboxsession-run-code" data-path="run.code" href="#sandboxsession-run-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-run-timeout" data-path="run.timeout" href="#sandboxsession-run-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30` · 调用约定</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-run-max-output-bytes" data-path="run.max_output_bytes" href="#sandboxsession-run-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `1048576` · 调用约定</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-run-argv" data-path="run.argv" href="#sandboxsession-run-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()`</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="sandboxsession-run-cwd" data-path="run.cwd" href="#sandboxsession-run-cwd"><code>cwd</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 已授权的挂载内工作目录，使用逻辑绝对路径。默认在挂载根目录执行。 |
| <a class="api-member" id="sandboxsession-run-stdin" data-path="run.stdin" href="#sandboxsession-run-stdin"><code>stdin</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="sandboxsession-run-call-id" data-path="run.call_id" href="#sandboxsession-run-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |
| <a class="api-member" id="sandboxsession-run-env" data-path="run.env" href="#sandboxsession-run-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |

## `run_file`

| [`SandboxSession`](#sandboxsession) · `run_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-run-file" data-path="run_file" href="#sandboxsession-run-file"><code>run_file()</code></a><br><code class="api-type"><a href="./sandboxresult.html">SandboxResult</a></code><br><small>async · 方法返回</small> | 按逻辑路径执行已挂载的文件。后缀选择运行时，未启用的语言会被拒绝。 |
| <a class="api-member" id="sandboxsession-run-file-path" data-path="run_file.path" href="#sandboxsession-run-file-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-run-file-timeout" data-path="run_file.timeout" href="#sandboxsession-run-file-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `30` · 调用约定</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-run-file-max-output-bytes" data-path="run_file.max_output_bytes" href="#sandboxsession-run-file-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `1048576` · 调用约定</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-run-file-argv" data-path="run_file.argv" href="#sandboxsession-run-file-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `()`</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="sandboxsession-run-file-cwd" data-path="run_file.cwd" href="#sandboxsession-run-file-cwd"><code>cwd</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 已授权的挂载内工作目录，使用逻辑绝对路径。默认在挂载根目录执行。 |
| <a class="api-member" id="sandboxsession-run-file-stdin" data-path="run_file.stdin" href="#sandboxsession-run-file-stdin"><code>stdin</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="sandboxsession-run-file-call-id" data-path="run_file.call_id" href="#sandboxsession-run-file-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |
| <a class="api-member" id="sandboxsession-run-file-env" data-path="run_file.env" href="#sandboxsession-run-file-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |

## `bash`

| [`SandboxSession`](#sandboxsession) · `bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bash" data-path="bash" href="#sandboxsession-bash"><code>bash()</code></a><br><code class="api-type"><a href="./sandboxresult.html">SandboxResult</a></code><br><small>async · 方法返回 · 调用约定</small> | 在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。 |
| <a class="api-member" id="sandboxsession-bash-code" data-path="bash.code" href="#sandboxsession-bash-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-bash-env" data-path="bash.env" href="#sandboxsession-bash-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-bash-kwargs" data-path="bash.&#42;&#42;kwargs" href="#sandboxsession-bash-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-bash-timeout" data-path="bash.timeout" href="#sandboxsession-bash-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-bash-max-output-bytes" data-path="bash.max_output_bytes" href="#sandboxsession-bash-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-bash-argv" data-path="bash.argv" href="#sandboxsession-bash-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="sandboxsession-bash-cwd" data-path="bash.cwd" href="#sandboxsession-bash-cwd"><code>cwd</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 已授权的挂载内工作目录，使用逻辑绝对路径。默认在挂载根目录执行。 |
| <a class="api-member" id="sandboxsession-bash-stdin" data-path="bash.stdin" href="#sandboxsession-bash-stdin"><code>stdin</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="sandboxsession-bash-call-id" data-path="bash.call_id" href="#sandboxsession-bash-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

## `python`

| [`SandboxSession`](#sandboxsession) · `python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-python" data-path="python" href="#sandboxsession-python"><code>python()</code></a><br><code class="api-type"><a href="./sandboxresult.html">SandboxResult</a></code><br><small>async · 方法返回 · 调用约定</small> | 在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。 |
| <a class="api-member" id="sandboxsession-python-code" data-path="python.code" href="#sandboxsession-python-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-python-env" data-path="python.env" href="#sandboxsession-python-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-python-kwargs" data-path="python.&#42;&#42;kwargs" href="#sandboxsession-python-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-python-timeout" data-path="python.timeout" href="#sandboxsession-python-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-python-max-output-bytes" data-path="python.max_output_bytes" href="#sandboxsession-python-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-python-argv" data-path="python.argv" href="#sandboxsession-python-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="sandboxsession-python-cwd" data-path="python.cwd" href="#sandboxsession-python-cwd"><code>cwd</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 已授权的挂载内工作目录，使用逻辑绝对路径。默认在挂载根目录执行。 |
| <a class="api-member" id="sandboxsession-python-stdin" data-path="python.stdin" href="#sandboxsession-python-stdin"><code>stdin</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="sandboxsession-python-call-id" data-path="python.call_id" href="#sandboxsession-python-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

## `ts`

| [`SandboxSession`](#sandboxsession) · `ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-ts" data-path="ts" href="#sandboxsession-ts"><code>ts()</code></a><br><code class="api-type"><a href="./sandboxresult.html">SandboxResult</a></code><br><small>async · 方法返回</small> | 以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。 |
| <a class="api-member" id="sandboxsession-ts-code" data-path="ts.code" href="#sandboxsession-ts-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-ts-env" data-path="ts.env" href="#sandboxsession-ts-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-ts-kwargs" data-path="ts.&#42;&#42;kwargs" href="#sandboxsession-ts-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-ts-timeout" data-path="ts.timeout" href="#sandboxsession-ts-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-ts-max-output-bytes" data-path="ts.max_output_bytes" href="#sandboxsession-ts-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-ts-argv" data-path="ts.argv" href="#sandboxsession-ts-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="sandboxsession-ts-cwd" data-path="ts.cwd" href="#sandboxsession-ts-cwd"><code>cwd</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 已授权的挂载内工作目录，使用逻辑绝对路径。默认在挂载根目录执行。 |
| <a class="api-member" id="sandboxsession-ts-stdin" data-path="ts.stdin" href="#sandboxsession-ts-stdin"><code>stdin</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="sandboxsession-ts-call-id" data-path="ts.call_id" href="#sandboxsession-ts-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

## `js`

| [`SandboxSession`](#sandboxsession) · `js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-js" data-path="js" href="#sandboxsession-js"><code>js()</code></a><br><code class="api-type"><a href="./sandboxresult.html">SandboxResult</a></code><br><small>async · 方法返回 · 调用约定</small> | 按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。 |
| <a class="api-member" id="sandboxsession-js-code" data-path="js.code" href="#sandboxsession-js-code"><code>code</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-js-env" data-path="js.env" href="#sandboxsession-js-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 仅覆盖本次执行、子进程与命令回调的变量。下一次调用仍使用会话默认值。 |
| <a class="api-member" id="sandboxsession-js-kwargs" data-path="js.&#42;&#42;kwargs" href="#sandboxsession-js-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">int &#124; float &#124; str &#124; None</code><br><small>透传 · 调用约定</small> | 其余关键字与 run 一致。超时默认 30 秒，输出上限默认 1 MiB，调用 ID 默认自动生成。 |
| <a class="api-member" id="sandboxsession-js-timeout" data-path="js.timeout" href="#sandboxsession-js-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>参数 · 关键字 · 可选 · 默认 `30` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 脚本开始运行后的时间预算，默认 30 秒，范围大于 0 且不超过 3600。排队时间不计入。 |
| <a class="api-member" id="sandboxsession-js-max-output-bytes" data-path="js.max_output_bytes" href="#sandboxsession-js-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>参数 · 关键字 · 可选 · 默认 `1048576` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 标准输出与标准错误共用的字节上限。默认 1 MiB，最大 32 MiB，内置运行器超限时停止进程并返回退出码 1。 |
| <a class="api-member" id="sandboxsession-js-argv" data-path="js.argv" href="#sandboxsession-js-argv"><code>argv</code></a><br><code class="api-type">Sequence&#91;str&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 逐项传给脚本的参数。最多 256 项，每项不超过 8192 字节，合计最多 64 KiB。 |
| <a class="api-member" id="sandboxsession-js-cwd" data-path="js.cwd" href="#sandboxsession-js-cwd"><code>cwd</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 已授权的挂载内工作目录，使用逻辑绝对路径。默认在挂载根目录执行。 |
| <a class="api-member" id="sandboxsession-js-stdin" data-path="js.stdin" href="#sandboxsession-js-stdin"><code>stdin</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 单独写入标准输入的 UTF-8 文本，最多 8 MiB。 |
| <a class="api-member" id="sandboxsession-js-call-id" data-path="js.call_id" href="#sandboxsession-js-call-id"><code>call_id</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`run`](./sandboxsession#sandboxsession-run)</small> | 本次脚本的唯一编号，省略时自动生成。即使任务已结束，同一会话也不能重复使用。 |

## `cancel`

| [`SandboxSession`](#sandboxsession) · `cancel` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-cancel" data-path="cancel" href="#sandboxsession-cancel"><code>cancel()</code></a><br><code class="api-type">bool</code><br><small>async · 方法返回 · 调用约定</small> | 请求取消指定任务。返回真表示找到待处理调用，仍应等待原任务完成清理。 |
| <a class="api-member" id="sandboxsession-cancel-call-id" data-path="cancel.call_id" href="#sandboxsession-cancel-call-id"><code>call_id</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 提交脚本时指定或由 SDK 生成的调用编号。 |

## `close`

| [`SandboxSession`](#sandboxsession) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-close" data-path="close" href="#sandboxsession-close"><code>close()</code></a><br><code class="api-type">None</code><br><small>async · 方法返回 · 调用约定</small> | 取消未完成任务并释放后端句柄。关闭后不能再提交脚本或访问工作区。 |

## 定义与源码注释

```python
class SandboxSession:
    """A private workspace and a serial queue of executions. Host file and service calls can run independently."""
    def __init__(self, owner, scope, mounts: VolumeMounts, commands, services): ...

    @property
    def runtimes(self) -> tuple[Literal["bash", "python", "js", "ts"], ...]:
        """The immutable runtime list selected by the sandbox owner."""
        ...

    @property
    def sandbox_id(self): ...

    @property
    def instance_id(self): ...

    def inspect(self):
        """Return execution states and mount names without exposing script text or file data."""
        ...

    async def listdir(self, path: str) -> list[VolumeEntry]:
        """List the visible children of a logical directory, excluding denied paths."""
        ...

    async def download(self, path, *, max_bytes=VOLUME_MAX_BYTES):
        """Read a logical file as bytes, rejecting content above the supplied byte limit."""
        ...

    async def read_file(self, path):
        """Decode a logical file as UTF-8."""
        ...

    async def upload(self, path, data, *, exclusive=False):
        """Conditionally replace a file or create it. Exclusive mode always requests a new file."""
        ...

    async def write_file(self, path, text, **kwargs):
        """Encode text as UTF-8 and apply the same version checks as a binary upload."""
        ...

    async def mkdir(self, path): ...

    async def remove(self, path, *, directory=False): ...

    async def rename(self, path, target):
        """Move an entry within a single volume after checking both paths."""
        ...

    async def archive(self) -> bytes:
        """Immediately export the visible workspace as a ZIP, without waiting for queued scripts."""
        ...

    async def snapshot(self) -> bytes:
        """Capture a workspace ZIP after previously queued scripts have finished."""
        ...

    async def restore(self, data: bytes, *, replace: bool = False) -> None:
        """Serialize a workspace restore with scripts. Replacing visible contents requires explicit opt-in."""
        ...

    async def call(self, name, input):
        """Invoke a trusted host service without booting compute or registering a shell command."""
        ...

    async def set_resource(self, target: str, source: Volume | None) -> None:
        """Queue an authorized read-only resource for later scripts. Pass None to revoke it."""
        ...

    async def commit(self) -> None:
        """Apply pending staged changes after checking the original versions."""
        ...

    async def discard(self) -> None:
        """Drop a pending staged result without writing any files."""
        ...

    def bind_runtime(
        self,
        kind: Literal["bash", "python", "js", "ts"],
        *,
        timeout: float = 30,
        max_output_bytes: int = 65536,
    ) -> RuntimeExecutor:
        """Bind one enabled runtime to a callback without creating tools or changing the agent."""
        ...

    async def run(
        self,
        kind: Literal["bash", "python", "js", "ts"],
        code: str,
        *,
        timeout=30,
        max_output_bytes=1048576,
        argv: Sequence[str] = (),
        cwd: str | None = None,
        stdin: str | None = None,
        call_id=None,
        env: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        """Serialize commands per session. The execution timeout excludes time spent waiting in the queue."""
        ...

    async def run_file(
        self,
        path: str,
        *,
        timeout=30,
        max_output_bytes=1048576,
        argv: Sequence[str] = (),
        cwd: str | None = None,
        stdin: str | None = None,
        call_id=None,
        env: Mapping[str, str] | None = None,
    ) -> SandboxResult:
        """Run an existing mounted script by filename, using its extension to select an enabled runtime."""
        ...

    async def bash(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves."""
        ...

    async def python(self, code, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not."""
        ...

    async def ts(
        self, code: str, *, env: Mapping[str, str] | None = None, **kwargs
    ) -> SandboxResult:
        """Run TypeScript as a Node.js ES module with erasable types and no type checking."""
        ...

    async def js(self, code: str, *, env: Mapping[str, str] | None = None, **kwargs):
        """Run a fresh Node.js ES module. Enable js in Sandbox.create before use."""
        ...

    async def cancel(self, call_id):
        """Request cancellation by call ID. Return false when that call is no longer pending."""
        ...

    async def close(self):
        """Cancel queued and running work, then release the execution handle."""
        ...
```

<!-- /api -->
