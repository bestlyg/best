---
title: VirtualFileSystem · TypeScript API
pageClass: api-reference api-detail
---

# VirtualFileSystem {#virtualfilesystem}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `VirtualFileSystem`](../python/virtualfilesystem)

[虚拟文件系统](../../volumes/vfs)统一解析挂载和路径权限。可以在计算实例启动前准备文件，再把挂载传给沙箱或会话。

<!-- api:VirtualFileSystem -->

类 · `import { VirtualFileSystem } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/vfs.mts#L100)

**方法索引**　[`constructor`](#virtualfilesystem-constructor) · [`mount`](#virtualfilesystem-mount) · [`listDir`](#virtualfilesystem-listdir) · [`download`](#virtualfilesystem-download) · [`readFile`](#virtualfilesystem-readfile) · [`upload`](#virtualfilesystem-upload) · [`writeFile`](#virtualfilesystem-writefile) · [`mkdir`](#virtualfilesystem-mkdir) · [`remove`](#virtualfilesystem-remove) · [`rename`](#virtualfilesystem-rename) · [`snapshot`](#virtualfilesystem-snapshot) · [`restore`](#virtualfilesystem-restore)

## 成员与类型

| [`VirtualFileSystem`](#virtualfilesystem) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-workspacepath" data-path="workspacePath" href="#virtualfilesystem-workspacepath"><code>workspacePath</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |

## `constructor`

| [`VirtualFileSystem`](#virtualfilesystem) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-constructor" data-path="constructor" href="#virtualfilesystem-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a></code><br><small>构造</small> | 创建独立的宿主文件视图。独立使用时可用 mount 添加卷，工作区需自行挂载。 |
| <a class="api-member" id="virtualfilesystem-constructor-mounts" data-path="constructor.mounts" href="#virtualfilesystem-constructor-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a></code><br><small>参数 · 可选 · 默认 `{}`</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="virtualfilesystem-constructor-permissions" data-path="constructor.permissions" href="#virtualfilesystem-constructor-permissions"><code>permissions</code></a><br><code class="api-type">Pick&lt;<a href="./sandboxpolicy">SandboxPolicy</a>, "denyRead" &#124; "denyWrite"&gt;</code><br><small>参数 · 可选 · 默认 `{}`</small> | 路径限制，传入会话时只合并文件拒绝规则。网络由沙箱策略控制。 |
| <a class="api-member" id="virtualfilesystem-constructor-workspacepath" data-path="constructor.workspacePath" href="#virtualfilesystem-constructor-workspacepath"><code>workspacePath</code></a><br><code class="api-type">string</code><br><small>参数 · 可选 · 默认 `"/workspace"`</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |

## `mount`

| [`VirtualFileSystem`](#virtualfilesystem) · `mount` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-mount" data-path="mount" href="#virtualfilesystem-mount"><code>mount()</code></a><br><code class="api-type">void</code><br><small>方法返回</small> | 添加顶层挂载。与现有路径重名时失败，会话内的视图不可再添加挂载。 |
| <a class="api-member" id="virtualfilesystem-mount-target" data-path="mount.target" href="#virtualfilesystem-mount-target"><code>target</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 单层逻辑绝对路径，例如 /input。 |
| <a class="api-member" id="virtualfilesystem-mount-source" data-path="mount.source" href="#virtualfilesystem-mount-source"><code>source</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 应用授权的卷对象。多个视图可引用同一对象。 |

## `listDir`

| [`VirtualFileSystem`](#virtualfilesystem) · `listDir` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-listdir" data-path="listDir" href="#virtualfilesystem-listdir"><code>listDir()</code></a><br><code class="api-type">Promise&lt;<a href="./volumeentry">VolumeEntry</a>&#91;&#93;&gt;</code><br><small>方法返回</small> | 列举可见的直接子项，返回名称、类型和可用的元数据。拒绝读取的路径不会列出。 |
| <a class="api-member" id="virtualfilesystem-listdir-path" data-path="listDir.path" href="#virtualfilesystem-listdir-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 逻辑目录路径。传 / 列出顶层挂载，传工作区路径（默认 /workspace）列出工作区内容。 |

## `download`

| [`VirtualFileSystem`](#virtualfilesystem) · `download` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-download" data-path="download" href="#virtualfilesystem-download"><code>download()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBufferLike&gt;&gt;</code><br><small>方法返回</small> | 读取文件的原始字节。二进制文件使用此方法。 |
| <a class="api-member" id="virtualfilesystem-download-path" data-path="download.path" href="#virtualfilesystem-download-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-download-maxbytes" data-path="download.maxBytes" href="#virtualfilesystem-download-maxbytes"><code>maxBytes</code></a><br><code class="api-type">number</code><br><small>参数 · 可选 · 默认 `VOLUME_MAX_BYTES`</small> | 允许读取的最大字节数，默认 64 MiB。内容过大时读取失败，不返回截断数据。 |

## `readFile`

| [`VirtualFileSystem`](#virtualfilesystem) · `readFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-readfile" data-path="readFile" href="#virtualfilesystem-readfile"><code>readFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 读取文件并按 UTF-8 解码。需要原始数据时使用 download。 |
| <a class="api-member" id="virtualfilesystem-readfile-path" data-path="readFile.path" href="#virtualfilesystem-readfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |

## `upload`

| [`VirtualFileSystem`](#virtualfilesystem) · `upload` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-upload" data-path="upload" href="#virtualfilesystem-upload"><code>upload()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 写入字节，返回卷产生的新版本标识。覆盖前先检查文件版本。 |
| <a class="api-member" id="virtualfilesystem-upload-path" data-path="upload.path" href="#virtualfilesystem-upload-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-upload-data" data-path="upload.data" href="#virtualfilesystem-upload-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 要保存的二进制内容，最大 64 MiB。 |
| <a class="api-member" id="virtualfilesystem-upload-exclusive" data-path="upload.exclusive" href="#virtualfilesystem-upload-exclusive"><code>exclusive</code></a><br><code class="api-type">boolean &#124; undefined</code><br><small>参数 · 选项对象内 · 可选 · 默认 `false`</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

## `writeFile`

| [`VirtualFileSystem`](#virtualfilesystem) · `writeFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-writefile" data-path="writeFile" href="#virtualfilesystem-writefile"><code>writeFile()</code></a><br><code class="api-type">Promise&lt;string&gt;</code><br><small>方法返回</small> | 把文本编码为 UTF-8 并写入，返回文件的新版本标识。 |
| <a class="api-member" id="virtualfilesystem-writefile-path" data-path="writeFile.path" href="#virtualfilesystem-writefile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 含挂载名的逻辑绝对路径，例如 /workspace/report.txt。不能包含空段、点段或反斜线。 |
| <a class="api-member" id="virtualfilesystem-writefile-text" data-path="writeFile.text" href="#virtualfilesystem-writefile-text"><code>text</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 要保存的完整文本。已有内容会被替换。 |
| <a class="api-member" id="virtualfilesystem-writefile-opts" data-path="writeFile.opts" href="#virtualfilesystem-writefile-opts"><code>opts</code></a><br><code class="api-type">{ exclusive?: boolean; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 透传给 upload 的写入选项。可传 { exclusive: true } 仅允许新建。 |
| <a class="api-member" id="virtualfilesystem-writefile-opts-exclusive" data-path="writeFile.opts.exclusive" href="#virtualfilesystem-writefile-opts-exclusive"><code>opts.<wbr>exclusive</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 默认允许覆盖已有文件并校验版本。设为真时只允许新建，目标已存在会失败。 |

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
| <a class="api-member" id="virtualfilesystem-snapshot" data-path="snapshot" href="#virtualfilesystem-snapshot"><code>snapshot()</code></a><br><code class="api-type">Promise&lt;Uint8Array&lt;ArrayBuffer&gt;&gt;</code><br><small>方法返回</small> | 立即导出已挂载的工作区 中的可见文件和目录。需要等待脚本时使用会话的 snapshot。 |

## `restore`

| [`VirtualFileSystem`](#virtualfilesystem) · `restore` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="virtualfilesystem-restore" data-path="restore" href="#virtualfilesystem-restore"><code>restore()</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>方法返回</small> | 立即验证并恢复 ZIP 到已挂载的工作区。需要排队时使用会话的 restore。 |
| <a class="api-member" id="virtualfilesystem-restore-data" data-path="restore.data" href="#virtualfilesystem-restore-data"><code>data</code></a><br><code class="api-type">Uint8Array</code><br><small>参数 · 必填</small> | 内存 ZIP 字节，只包含工作区根目录下的相对路径。 |
| <a class="api-member" id="virtualfilesystem-restore-replace" data-path="restore.replace" href="#virtualfilesystem-restore-replace"><code>replace</code></a><br><code class="api-type">boolean &#124; undefined</code><br><small>参数 · 选项对象内 · 可选 · 默认 `false`</small> | 显式开启后替换可见工作区，删除快照中没有的可见文件。默认关闭。 |

## 定义与源码注释

```ts
/** Route logical paths to host volumes without allocating compute. Session views have fixed mounts. */
export declare class VirtualFileSystem {
  readonly workspacePath: string;
  constructor(
    mounts?: VolumeMounts,
    permissions?: Pick<SandboxPolicy, "denyRead" | "denyWrite">,
    workspacePath?: string,
  );
  /** Add a top-level mount to a standalone view. Existing sessions retain their bindings. */
  mount(target: string, source: Volume): void;
  /** List the visible children of a logical directory, excluding denied paths. */
  listDir(path: string): Promise<VolumeEntry[]>;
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
  /** Build an in-memory ZIP of the visible workspace. */
  snapshot(): Promise<Uint8Array<ArrayBuffer>>;
  /** Restore a validated workspace ZIP. Existing contents require explicit replacement. */
  restore(
    data: Uint8Array,
    {
      replace,
    }?: {
      replace?: boolean | undefined;
    },
  ): Promise<void>;
}
```

<!-- /api -->
