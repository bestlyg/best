---
title: SandboxSession · TypeScript API
pageClass: api-reference api-detail
---

# SandboxSession {#sandboxsession}

[TypeScript API](../typescript) · [入口与会话](../typescript#入口与会话) · [Python 的 `SandboxSession`](../python/sandboxsession)

通过 `await box.spawn()` 获得[会话](../../concepts/session)。同一会话中的脚本排队运行，文件和服务直接由宿主处理。

<!-- api:SandboxSession -->

类 · `import { SandboxSession } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/core.mts#L247)

**方法索引**　[`constructor`](#sandboxsession-constructor) · [`inspect`](#sandboxsession-inspect) · [`start`](#sandboxsession-start) · [`listDir`](#sandboxsession-listdir) · [`download`](#sandboxsession-download) · [`readFile`](#sandboxsession-readfile) · [`upload`](#sandboxsession-upload) · [`writeFile`](#sandboxsession-writefile) · [`mkdir`](#sandboxsession-mkdir) · [`remove`](#sandboxsession-remove) · [`rename`](#sandboxsession-rename) · [`archive`](#sandboxsession-archive) · [`snapshot`](#sandboxsession-snapshot) · [`restore`](#sandboxsession-restore) · [`call`](#sandboxsession-call) · [`setResource`](#sandboxsession-setresource) · [`commit`](#sandboxsession-commit) · [`discard`](#sandboxsession-discard) · [`bindRuntime`](#sandboxsession-bindruntime) · [`run`](#sandboxsession-run) · [`runFile`](#sandboxsession-runfile) · [`bash`](#sandboxsession-bash) · [`python`](#sandboxsession-python) · [`ts`](#sandboxsession-ts) · [`js`](#sandboxsession-js) · [`cancel`](#sandboxsession-cancel) · [`close`](#sandboxsession-close)

## 成员与类型

| [`SandboxSession`](#sandboxsession) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-t" data-path="T" href="#sandboxsession-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices.html">SandboxServices</a></code><br><small>泛型约束 · 默认 `SandboxServices`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxsession-scope" data-path="scope" href="#sandboxsession-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>只读 · 属性</small> | 当前身份与权限快照。会话默认环境可从 scope.env 读取。 |
| <a class="api-member" id="sandboxsession-runtimes" data-path="runtimes" href="#sandboxsession-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind.html">RuntimeKind</a>&#91;&#93;</code><br><small>只读 · 属性</small> | 可执行的语言标识，顺序由宿主配置决定。 |
| <a class="api-member" id="sandboxsession-vfs" data-path="vfs" href="#sandboxsession-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem.html">VirtualFileSystem</a></code><br><small>只读 · 属性</small> | 与会话共享文件和权限的固定视图，不能再挂载新卷。会话关闭后停止服务。 |
| <a class="api-member" id="sandboxsession-sandboxid" data-path="sandboxId" href="#sandboxsession-sandboxid"><code>sandboxId</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-instanceid" data-path="instanceId" href="#sandboxsession-instanceid"><code>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>只读 · 属性</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-symbol-asyncdispose" data-path="&#91;Symbol.asyncDispose&#93;" href="#sandboxsession-symbol-asyncdispose"><code>&#91;Symbol.<wbr>asyncDispose&#93;()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 离开 await using 作用域时关闭会话并等待资源释放。 |

## `constructor`

| [`SandboxSession`](#sandboxsession) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-constructor" data-path="constructor" href="#sandboxsession-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./sandboxsession.html">SandboxSession</a></code><br><small>构造</small> | 会话的底层构造器。应用应使用 Sandbox.spawn 以正确登记和清理会话。 |
| <a class="api-member" id="sandboxsession-constructor-scope" data-path="constructor.scope" href="#sandboxsession-constructor-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 当前调用的身份、编号、权限和环境。应由 spawn 建立。 |
| <a class="api-member" id="sandboxsession-constructor-backend" data-path="constructor.backend" href="#sandboxsession-constructor-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend.html">SandboxBackend</a></code><br><small>参数 · 必填</small> | 当前会话委托计算的后端。直接构造时需自行管理它的生命周期。 |
| <a class="api-member" id="sandboxsession-constructor-mounts" data-path="constructor.mounts" href="#sandboxsession-constructor-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts.html">VolumeMounts</a></code><br><small>参数 · 必填</small> | 合并后的路径到卷的映射，目标必须唯一。 |
| <a class="api-member" id="sandboxsession-constructor-handlers" data-path="constructor.handlers" href="#sandboxsession-constructor-handlers"><code>handlers</code></a><br><code class="api-type">Map&lt;string, <a href="./command.html">Command</a>&gt;</code><br><small>参数 · 必填</small> | 按名称查找命令定义的映射，处理来宾发起的已授权回调。 |
| <a class="api-member" id="sandboxsession-constructor-services" data-path="constructor.services" href="#sandboxsession-constructor-services"><code>services</code></a><br><code class="api-type">T</code><br><small>参数 · 必填</small> | 合并后的宿主服务，提供给 call 方法。 |
| <a class="api-member" id="sandboxsession-constructor-emit" data-path="constructor.emit" href="#sandboxsession-constructor-emit"><code>emit</code></a><br><code class="api-type">(event: <a href="./sandboxevent.html">SandboxEvent</a>) =&gt; void</code><br><small>参数 · 必填</small> | 向持有者报告生命周期事件的回调。 |
| <a class="api-member" id="sandboxsession-constructor-emit-event" data-path="constructor.emit.event" href="#sandboxsession-constructor-emit-event"><code>emit.<wbr>event</code></a><br><code class="api-type"><a href="./sandboxevent.html">SandboxEvent</a></code><br><small>参数 · 必填</small> | 本次生命周期事件，根据 op 区分各类元数据。 |
| <a class="api-member" id="sandboxsession-constructor-emit-return" data-path="constructor.emit.return" href="#sandboxsession-constructor-emit-return"><code>emit.<wbr>return</code></a><br><code class="api-type">void</code><br><small>返回</small> | 同步发送，不读取回调返回值。 |
| <a class="api-member" id="sandboxsession-constructor-runtimes" data-path="constructor.runtimes" href="#sandboxsession-constructor-runtimes"><code>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind.html">RuntimeKind</a>&#91;&#93;</code><br><small>参数 · 可选</small> | 宿主允许的语言标识。省略时仅启用 Bash、TypeScript。 |
| <a class="api-member" id="sandboxsession-constructor-workspacemode" data-path="constructor.workspaceMode" href="#sandboxsession-constructor-workspacemode"><code>workspaceMode</code></a><br><code class="api-type">"sync" &#124; "incremental"</code><br><small>参数 · 可选 · 默认 `"sync"`</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandboxsession-constructor-workspacecommit" data-path="constructor.workspaceCommit" href="#sandboxsession-constructor-workspacecommit"><code>workspaceCommit</code></a><br><code class="api-type">"success" &#124; "completed" &#124; "manual"</code><br><small>参数 · 可选 · 默认 `"success"`</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandboxsession-constructor-limits" data-path="constructor.limits" href="#sandboxsession-constructor-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits.html">ResourceLimits</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 宿主指定的资源上限，调用参数只能收紧。 |

## `inspect`

| [`SandboxSession`](#sandboxsession) · `inspect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-inspect" data-path="inspect" href="#sandboxsession-inspect"><code>inspect()</code></a><br><code class="api-type">{ sandboxId: string; instanceId: string &#124; undefined; mounts: string&#91;&#93;; executions: { &#91;k: string&#93;: string; }; }</code><br><small>方法返回</small> | 返回此刻的挂载名、实例 ID 和执行状态快照，不包含源码、环境变量或文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-sandboxid" data-path="inspect.return.sandboxId" href="#sandboxsession-inspect-return-sandboxid"><code>返回值.<wbr>sandboxId</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 本次打开的句柄 ID。可传给 Sandbox.get 查询活动会话。 |
| <a class="api-member" id="sandboxsession-inspect-return-instanceid" data-path="inspect.return.instanceId" href="#sandboxsession-inspect-return-instanceid"><code>返回值.<wbr>instanceId</code></a><br><code class="api-type">string &#124; undefined</code><br><small>字段 · 必填</small> | 后端分配的实例 ID。延迟启动期间可能为空，复用云实例时不同句柄也可能相同。 |
| <a class="api-member" id="sandboxsession-inspect-return-mounts" data-path="inspect.return.mounts" href="#sandboxsession-inspect-return-mounts"><code>返回值.<wbr>mounts</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 可用挂载的逻辑根路径列表，例如 /workspace。快照中没有文件内容。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions" data-path="inspect.return.executions" href="#sandboxsession-inspect-return-executions"><code>返回值.<wbr>executions</code></a><br><code class="api-type">{ &#91;k: string&#93;: string; }</code><br><small>字段 · 必填</small> | 以调用 ID 为键的状态映射。值为 queued、running、succeeded、failed、timed_out 或 cancelled。 |
| <a class="api-member" id="sandboxsession-inspect-return-executions-key" data-path="inspect.return.executions.&#91;key&#93;" href="#sandboxsession-inspect-return-executions-key"><code>返回值.<wbr>executions.<wbr>&#91;key&#93;</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 单个调用最近一次记录的状态。键使用脚本的调用 ID。 |

## `start`

| [`SandboxSession`](#sandboxsession) · `start` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-start" data-path="start" href="#sandboxsession-start"><code>start()</code></a><br><code class="api-type">Promise&lt;<a href="./backendexecution.html">BackendExecution</a>&gt;</code><br><small>方法返回</small> | 显式打开或复用当前执行句柄。通常由首次脚本调用自动完成。 |
| <a class="api-member" id="sandboxsession-start-signal" data-path="start.signal" href="#sandboxsession-start-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 可选 · 默认 `new AbortController().signal`</small> | 可选取消信号。请求取消后仍应等待原调用结束，再使用同一份文件。 |

## `listDir`

| [`SandboxSession`](#sandboxsession) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-listdir" data-path="listDir" href="#sandboxsession-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;string&#91;&#93;&gt;</code><br><small>方法返回</small> | 列举可见的直接子项。目录条目以斜线结尾，拒绝读取的路径不会列出。 |
| <a class="api-member" id="sandboxsession-listdir-path" data-path="listDir.path" href="#sandboxsession-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 逻辑目录路径。传 / 列出顶层挂载，传 /workspace 列出工作区内容。 |

## `download`

| [`SandboxSession`](#sandboxsession) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-download" data-path="download" href="#sandboxsession-download"><code>download()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBufferLike&gt;&gt;</code><br><small>方法返回</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="sandboxsession-download-path" data-path="download.path" href="#sandboxsession-download-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-download-maxbytes" data-path="download.maxBytes" href="#sandboxsession-download-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `readFile`

| [`SandboxSession`](#sandboxsession) · `readFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-readfile" data-path="readFile" href="#sandboxsession-readfile"><code>readFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="sandboxsession-readfile-path" data-path="readFile.path" href="#sandboxsession-readfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `upload`

| [`SandboxSession`](#sandboxsession) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-upload" data-path="upload" href="#sandboxsession-upload"><code>upload()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="sandboxsession-upload-path" data-path="upload.path" href="#sandboxsession-upload-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-upload-data" data-path="upload.data" href="#sandboxsession-upload-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 要保存的二进制内容，最大 64 MiB。 |
| <a class="api-member" id="sandboxsession-upload-exclusive" data-path="upload.exclusive" href="#sandboxsession-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">boolean &#124; undefined</code><br><small>参数 · 选项对象内 · 可选 · 默认 `false`</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `writeFile`

| [`SandboxSession`](#sandboxsession) · `writeFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-writefile" data-path="writeFile" href="#sandboxsession-writefile"><code>writeFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="sandboxsession-writefile-path" data-path="writeFile.path" href="#sandboxsession-writefile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-writefile-text" data-path="writeFile.text" href="#sandboxsession-writefile-text"><code>text</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="sandboxsession-writefile-opts" data-path="writeFile.opts" href="#sandboxsession-writefile-opts"><code>opts</code></a><br><code class="api-type">{ exclusive?: boolean; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 透传给 upload 的写入选项。可传 { exclusive: true } 仅允许新建。 |
| <a class="api-member" id="sandboxsession-writefile-opts-exclusive" data-path="writeFile.opts.exclusive" href="#sandboxsession-writefile-opts-exclusive"><code>opts.<wbr>exclusive</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `mkdir`

| [`SandboxSession`](#sandboxsession) · `mkdir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-mkdir" data-path="mkdir" href="#sandboxsession-mkdir"><code>mkdir()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在已挂载的卷内创建目录。父目录须已存在，且卷必须允许 mkdir。 |
| <a class="api-member" id="sandboxsession-mkdir-path" data-path="mkdir.path" href="#sandboxsession-mkdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `remove`

| [`SandboxSession`](#sandboxsession) · `remove` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-remove" data-path="remove" href="#sandboxsession-remove"><code>remove()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 删除单个文件或空目录，不做递归删除。 |
| <a class="api-member" id="sandboxsession-remove-path" data-path="remove.path" href="#sandboxsession-remove-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-remove-directory" data-path="remove.directory" href="#sandboxsession-remove-directory"><code>directory</code></a><br><code class="api-type">boolean</code><br><small>参数 · 可选 · 默认 `false`</small> | 默认按文件删除。删除空目录时必须设为真。 |

## `rename`

| [`SandboxSession`](#sandboxsession) · `rename` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-rename" data-path="rename" href="#sandboxsession-rename"><code>rename()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在同一个卷内移动或重命名，跨卷操作会被拒绝。 |
| <a class="api-member" id="sandboxsession-rename-path" data-path="rename.path" href="#sandboxsession-rename-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-rename-to" data-path="rename.to" href="#sandboxsession-rename-to"><code>to</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 目标的逻辑绝对路径，必须与源路径属于同一挂载。 |

## `archive`

| [`SandboxSession`](#sandboxsession) · `archive` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-archive" data-path="archive" href="#sandboxsession-archive"><code>archive()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 将可见的工作区内容打包为内存 ZIP，不包括其他挂载。 |

## `snapshot`

| [`SandboxSession`](#sandboxsession) · `snapshot` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-snapshot" data-path="snapshot" href="#sandboxsession-snapshot"><code>snapshot()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 等待前面的脚本完成，再把可见的工作区保存为 ZIP 字节。 |

## `restore`

| [`SandboxSession`](#sandboxsession) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-restore" data-path="restore" href="#sandboxsession-restore"><code>restore()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在脚本队列中验证并恢复 ZIP。默认要求可见工作区为空。 |
| <a class="api-member" id="sandboxsession-restore-data" data-path="restore.data" href="#sandboxsession-restore-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 内存 ZIP 字节，只包含工作区根目录下的相对路径。 |
| <a class="api-member" id="sandboxsession-restore-opts" data-path="restore.opts" href="#sandboxsession-restore-opts"><code>opts</code></a><br><code class="api-type">{ replace?: boolean; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 恢复选项，默认不允许替换现有工作区。 |
| <a class="api-member" id="sandboxsession-restore-opts-replace" data-path="restore.opts.replace" href="#sandboxsession-restore-opts-replace"><code>opts.<wbr>replace</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 允许用快照替换当前可见文件。快照中缺失的可见文件会被删除。 |

## `call`

| [`SandboxSession`](#sandboxsession) · `call` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-call" data-path="call" href="#sandboxsession-call"><code>call()</code></a><br><code class="api-type">Promise&lt;Awaited&lt;ReturnType&lt;T&#91;K&#93;&gt;&gt;&gt;</code><br><small>方法返回</small> | 直接调用宿主注册的服务，可等待异步结果。不会为此启动计算实例。 |
| <a class="api-member" id="sandboxsession-call-k" data-path="call.K" href="#sandboxsession-call-k"><code>K</code></a><br><code class="api-type">keyof T</code><br><small>泛型约束</small> | 从当前服务表中选出的键。它决定后续参数与返回值的类型。 |
| <a class="api-member" id="sandboxsession-call-name" data-path="call.name" href="#sandboxsession-call-name"><code>name</code></a><br><code class="api-type">K</code><br><small>参数 · 必填</small> | 服务注册名，必须在会话服务表中存在。 |
| <a class="api-member" id="sandboxsession-call-input" data-path="call.input" href="#sandboxsession-call-input"><code>input</code></a><br><code class="api-type">Parameters&lt;T&#91;K&#93;&gt;&#91;1&#93;</code><br><small>参数 · 必填</small> | 传给服务的业务参数。处理器的第一个参数由 SDK 注入会话作用域。 |

## `setResource`

| [`SandboxSession`](#sandboxsession) · `setResource` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-setresource" data-path="setResource" href="#sandboxsession-setresource"><code>setResource()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 在执行队列中增删或替换本会话的动态只读卷，不能修改固定挂载。 |
| <a class="api-member" id="sandboxsession-setresource-target" data-path="setResource.target" href="#sandboxsession-setresource-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 唯一的顶层逻辑路径，例如 /skills。 |
| <a class="api-member" id="sandboxsession-setresource-source" data-path="setResource.source" href="#sandboxsession-setresource-source"><code>source</code></a><br><code class="api-type"><a href="./volume.html">Volume</a> &#124; null</code><br><small>参数 · 必填</small> | 由宿主授权的只读卷。传入 None 或 null 撤销已添加的资源。 |

## `commit`

| [`SandboxSession`](#sandboxsession) · `commit` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-commit" data-path="commit" href="#sandboxsession-commit"><code>commit()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 提交手动模式下待处理的暂存卷差异。版本冲突时拒绝覆盖。 |

## `discard`

| [`SandboxSession`](#sandboxsession) · `discard` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-discard" data-path="discard" href="#sandboxsession-discard"><code>discard()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 放弃待处理的暂存卷差异，保留宿主当前的文件。 |

## `bindRuntime`

| [`SandboxSession`](#sandboxsession) · `bindRuntime` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bindruntime" data-path="bindRuntime" href="#sandboxsession-bindruntime"><code>bindRuntime()</code></a><br><code class="api-type"><a href="./runtimeexecutor.html">RuntimeExecutor</a></code><br><small>方法返回</small> | 为现有工具绑定执行函数，固定会话、语言和资源上限。绑定时不启动计算或注册工具。 |
| <a class="api-member" id="sandboxsession-bindruntime-kind" data-path="bindRuntime.kind" href="#sandboxsession-bindruntime-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind.html">RuntimeKind</a></code><br><small>参数 · 必填</small> | 宿主从 runtimes 选择一个已启用的入口。禁用的入口在绑定时就会报错。 |
| <a class="api-member" id="sandboxsession-bindruntime-timeout" data-path="bindRuntime.timeout" href="#sandboxsession-bindruntime-timeout"><code>timeout</code></a><br><code class="api-type">number</code><br><small>参数 · 选项对象内 · 可选 · 默认 `30`</small> | 每次执行的超时秒数，默认 30 秒，不计排队时间。 |
| <a class="api-member" id="sandboxsession-bindruntime-maxoutputbytes" data-path="bindRuntime.maxOutputBytes" href="#sandboxsession-bindruntime-maxoutputbytes"><code>maxOutputBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 选项对象内 · 可选 · 默认 `65536`</small> | 单次执行的合计输出上限，默认 65,536 字节。 |

## `run`

| [`SandboxSession`](#sandboxsession) · `run` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-run" data-path="run" href="#sandboxsession-run"><code>run()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按已启用的语言名称执行代码，返回输出、退出码和调用编号。超时通常返回 124，取消会中断等待。 |
| <a class="api-member" id="sandboxsession-run-kind" data-path="run.kind" href="#sandboxsession-run-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind.html">RuntimeKind</a></code><br><small>参数 · 必填</small> | 内置入口 bash、python、ts 或 js。未启用的名称在入队前报错。 |
| <a class="api-member" id="sandboxsession-run-code" data-path="run.code" href="#sandboxsession-run-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-run-opts" data-path="run.opts" href="#sandboxsession-run-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions.html">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `runFile`

| [`SandboxSession`](#sandboxsession) · `runFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-runfile" data-path="runFile" href="#sandboxsession-runfile"><code>runFile()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按逻辑路径执行已挂载的文件。后缀选择运行时，未启用的语言会被拒绝。 |
| <a class="api-member" id="sandboxsession-runfile-path" data-path="runFile.path" href="#sandboxsession-runfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="sandboxsession-runfile-opts" data-path="runFile.opts" href="#sandboxsession-runfile-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions.html">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `bash`

| [`SandboxSession`](#sandboxsession) · `bash` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-bash" data-path="bash" href="#sandboxsession-bash"><code>bash()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 在独立的 Bash 进程里执行，返回执行结果。环境修改只在本次进程树中生效。 |
| <a class="api-member" id="sandboxsession-bash-code" data-path="bash.code" href="#sandboxsession-bash-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-bash-opts" data-path="bash.opts" href="#sandboxsession-bash-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions.html">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `python`

| [`SandboxSession`](#sandboxsession) · `python` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-python" data-path="python" href="#sandboxsession-python"><code>python()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 在独立的 Python 3 解释器中执行。变量不会跨调用保留，工作区文件可以保留。 |
| <a class="api-member" id="sandboxsession-python-code" data-path="python.code" href="#sandboxsession-python-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-python-opts" data-path="python.opts" href="#sandboxsession-python-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions.html">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `ts`

| [`SandboxSession`](#sandboxsession) · `ts` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-ts" data-path="ts" href="#sandboxsession-ts"><code>ts()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 以 Node.js ES 模块运行 TypeScript，执行前擦除类型，支持顶层 await。不会检查类型或读取 tsconfig。Python SDK 需显式启用 ts。 |
| <a class="api-member" id="sandboxsession-ts-code" data-path="ts.code" href="#sandboxsession-ts-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-ts-opts" data-path="ts.opts" href="#sandboxsession-ts-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions.html">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `js`

| [`SandboxSession`](#sandboxsession) · `js` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-js" data-path="js" href="#sandboxsession-js"><code>js()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxresult.html">SandboxResult</a>&gt;</code><br><small>方法返回</small> | 按 Node.js ES 模块执行，支持顶层 await。需要预先启用 js 并在执行端安装 Node。 |
| <a class="api-member" id="sandboxsession-js-code" data-path="js.code" href="#sandboxsession-js-code"><code>code</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 传给解释器的源码文本。需要返回值时写到标准输出或工作区文件。 |
| <a class="api-member" id="sandboxsession-js-opts" data-path="js.opts" href="#sandboxsession-js-opts"><code>opts</code></a><br><code class="api-type"><a href="./sandboxrunoptions.html">SandboxRunOptions</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 本次执行的超时、输出上限、调用编号、环境变量和取消信号。省略时使用默认预算。 |

## `cancel`

| [`SandboxSession`](#sandboxsession) · `cancel` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-cancel" data-path="cancel" href="#sandboxsession-cancel"><code>cancel()</code></a><br><code class="api-type">boolean</code><br><small>方法返回</small> | 请求取消指定任务。返回真表示找到待处理调用，仍应等待原任务完成清理。 |
| <a class="api-member" id="sandboxsession-cancel-id" data-path="cancel.id" href="#sandboxsession-cancel-id"><code>id</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 待取消的调用编号，与运行选项的 callId 相同。 |

## `close`

| [`SandboxSession`](#sandboxsession) · `close` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxsession-close" data-path="close" href="#sandboxsession-close"><code>close()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 取消未完成任务并释放后端句柄。关闭后不能再提交脚本或访问工作区。 |

## 定义与源码注释

```ts
/** A private workspace and a serial queue of executions. Host file and service calls can run independently. */
export declare class SandboxSession<
  T extends SandboxServices = SandboxServices,
> {
  readonly scope: SessionScope;
  readonly runtimes: readonly RuntimeKind[];
  readonly vfs: VirtualFileSystem;
  constructor(
    scope: SessionScope,
    backend: SandboxBackend,
    mounts: VolumeMounts,
    handlers: Map<string, Command>,
    services: T,
    emit: (event: SandboxEvent) => void,
    runtimes?: readonly RuntimeKind[],
    workspaceMode?: "sync" | "incremental",
    workspaceCommit?: "success" | "completed" | "manual",
    limits?: ResourceLimits,
  );
  get sandboxId(): string;
  get instanceId(): string | undefined;
  /** Return execution states and mount names without exposing script text or file data. */
  inspect(): {
    sandboxId: string;
    instanceId: string | undefined;
    mounts: string[];
    executions: {
      [k: string]: string;
    };
  };
  start(signal?: AbortSignal): Promise<BackendExecution>;
  /** List the visible children of a logical directory, excluding denied paths. */
  listDir(path: string): Promise<string[]>;
  /** Read a logical file as bytes, rejecting content above the supplied byte limit. */
  download(
    path: string,
    maxBytes?: number,
  ): Promise<Uint8Array<ArrayBufferLike>>;
  /** Decode a logical file as UTF-8. */
  readFile(path: string): Promise<string>;
  /** Conditionally replace a file or create it. Exclusive mode always requests a new file. */
  upload(
    path: string,
    data: Uint8Array,
    {
      exclusive,
    }?: {
      exclusive?: boolean | undefined;
    },
  ): Promise<string>;
  /** Encode text as UTF-8 and apply the same version checks as a binary upload. */
  writeFile(
    path: string,
    text: string,
    opts?: {
      exclusive?: boolean;
    },
  ): Promise<string>;
  mkdir(path: string): Promise<void>;
  remove(path: string, directory?: boolean): Promise<void>;
  /** Move an entry within a single volume after checking both paths. */
  rename(path: string, to: string): Promise<void>;
  /** Immediately export the visible workspace without waiting for queued scripts. */
  archive(): Promise<Uint8Array<ArrayBuffer>>;
  /** Capture a workspace ZIP after previously queued scripts finish. */
  snapshot(): Promise<Uint8Array<ArrayBuffer>>;
  /** Serialize a workspace restore with scripts. Replacing visible files requires explicit opt-in. */
  restore(
    data: Uint8Array,
    opts?: {
      replace?: boolean;
    },
  ): Promise<void>;
  /** Invoke a trusted host service without booting compute or registering a shell command. */
  call<K extends keyof T>(
    name: K,
    input: Parameters<T[K]>[1],
  ): Promise<Awaited<ReturnType<T[K]>>>;
  /** Queue a read-only resource for later scripts. Pass null to revoke it. */
  setResource(target: string, source: Volume | null): Promise<void>;
  /** Apply pending staged changes after checking the original versions. */
  commit(): Promise<void>;
  /** Drop a pending staged result without writing any files. */
  discard(): Promise<void>;
  /** Bind one enabled runtime and host limits without creating tools or changing the agent. */
  bindRuntime(
    kind: RuntimeKind,
    {
      timeout,
      maxOutputBytes,
    }?: {
      timeout?: number;
      maxOutputBytes?: number;
    },
  ): RuntimeExecutor;
  /** Serialize commands per session. The execution timeout excludes time spent waiting in the queue. */
  run(
    kind: RuntimeKind,
    code: string,
    opts?: SandboxRunOptions,
  ): Promise<SandboxResult>;
  /** Run a mounted file with its real filename, selecting an enabled runtime by extension. */
  runFile(path: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Run Bash with a timeout in seconds. Inspect the returned exit status even when the call resolves. */
  bash(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Run a fresh Python interpreter. Files persist across commands in this session, interpreter globals do not. */
  python(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Execute an ES module using Node's TypeScript type stripping. This does not type-check. */
  ts(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Run a fresh Node.js ES module. Enable js in Sandbox.create before use. */
  js(code: string, opts?: SandboxRunOptions): Promise<SandboxResult>;
  /** Request cancellation by call ID. Return false when that call is no longer pending. */
  cancel(id: string): boolean;
  /** Cancel queued and running work, then release the execution handle. */
  close(): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}
```

<!-- /api -->
