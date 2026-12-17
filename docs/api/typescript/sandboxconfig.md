---
title: SandboxConfig · TypeScript API
pageClass: api-reference api-detail
---

# SandboxConfig {#sandboxconfig}

[TypeScript API](../typescript) · [配置与权限](../typescript#配置与权限) · [Python 的 `SandboxConfig`](../python/sandboxconfig)

用 `await SandboxConfig.fromFiles(...)` 读取分层 [TOML](../../configuration)。`permissions` 同步返回最终策略。`backend` 异步构造后端，`create` 异步构造带策略上限的 Sandbox。构造器的字典类型见 [TomlTable](./tomltable)。

[TOML 全部字段](../../toml) · [主配置](../../toml/sandbox) · [管理员限制](../../toml/requirements)

<!-- api:SandboxConfig -->

类 · `import { SandboxConfig } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/config.mts#L82)

**方法索引**　[`constructor`](#sandboxconfig-constructor) · [`permissions`](#sandboxconfig-permissions) · [`fromFiles`](#sandboxconfig-fromfiles) · [`fromFile`](#sandboxconfig-fromfile) · [`backend`](#sandboxconfig-backend) · [`create`](#sandboxconfig-create)

## `constructor`

| [`SandboxConfig`](#sandboxconfig) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-constructor" data-path="constructor" href="#sandboxconfig-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./sandboxconfig">SandboxConfig</a></code><br><small>构造</small> | 校验受信配置、解析模板继承并计算权限上限。 |
| <a class="api-member" id="sandboxconfig-constructor-data" data-path="constructor.data" href="#sandboxconfig-constructor-data"><code>data</code></a><br><code class="api-type"><a href="./tomltable">TomlTable</a></code><br><small>参数 · 必填</small> | 解析后的根配置，接受 backend、mounts、runtimes、env、limits、lifecycle、workspace_path、temp_path、workspace_mode、workspace_commit、permissions 和 default_permissions。 |
| <a class="api-member" id="sandboxconfig-constructor-requirements" data-path="constructor.requirements" href="#sandboxconfig-constructor-requirements"><code>requirements</code></a><br><code class="api-type"><a href="./tomltable">TomlTable</a></code><br><small>参数 · 可选</small> | 已经解析的管理员权限字典。与各模板求交，省略时不额外收紧。 |
| <a class="api-member" id="sandboxconfig-constructor-data-workspace-path" data-path="constructor.data.workspace_path" href="#sandboxconfig-constructor-data-workspace-path"><code>data.<wbr>workspace_path</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandboxconfig-constructor-data-temp-path" data-path="constructor.data.temp_path" href="#sandboxconfig-constructor-data-temp-path"><code>data.<wbr>temp_path</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandboxconfig-constructor-data-workspace-mode" data-path="constructor.data.workspace_mode" href="#sandboxconfig-constructor-data-workspace-mode"><code>data.<wbr>workspace_mode</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandboxconfig-constructor-data-workspace-commit" data-path="constructor.data.workspace_commit" href="#sandboxconfig-constructor-data-workspace-commit"><code>data.<wbr>workspace_commit</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandboxconfig-constructor-data-limits" data-path="constructor.data.limits" href="#sandboxconfig-constructor-data-limits"><code>data.<wbr>limits</code></a><br><code class="api-type"><a href="./tomltable">TomlTable</a></code><br><small>字段 · 可选 · 调用约定</small> | 资源限制表。使用下划线字段，仅第一层可指定。 |
| <a class="api-member" id="sandboxconfig-constructor-data-lifecycle" data-path="constructor.data.lifecycle" href="#sandboxconfig-constructor-data-lifecycle"><code>data.<wbr>lifecycle</code></a><br><code class="api-type"><a href="./tomltable">TomlTable</a></code><br><small>字段 · 可选 · 调用约定</small> | 使用下划线字段设置会话的空闲期限、最长寿命和检查间隔。仅第一层可以指定。 |
| <a class="api-member" id="sandboxconfig-constructor-data-lifecycle-session-idle-seconds" data-path="constructor.data.lifecycle.session_idle_seconds" href="#sandboxconfig-constructor-data-lifecycle-session-idle-seconds"><code>data.<wbr>lifecycle.<wbr>session_idle_seconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 会话连续空闲达到此秒数时关闭。脚本、工作区操作、文件读写及服务调用结束后重新计时。0 关闭空闲回收。默认 900。取值 0–86400。 |
| <a class="api-member" id="sandboxconfig-constructor-data-lifecycle-session-max-seconds" data-path="constructor.data.lifecycle.session_max_seconds" href="#sandboxconfig-constructor-data-lifecycle-session-max-seconds"><code>data.<wbr>lifecycle.<wbr>session_max_seconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 从会话创建起计算的最长寿命，单位为秒。到期请求取消排队和执行中的脚本。0 关闭最长寿命限制。默认 3600。取值 0–86400。 |
| <a class="api-member" id="sandboxconfig-constructor-data-lifecycle-cleanup-interval-seconds" data-path="constructor.data.lifecycle.cleanup_interval_seconds" href="#sandboxconfig-constructor-data-lifecycle-cleanup-interval-seconds"><code>data.<wbr>lifecycle.<wbr>cleanup_interval_seconds</code></a><br><code class="api-type">number</code><br><small>字段 · 可选 · 调用约定</small> | 宿主检查活动会话的最大间隔秒数。已知截止时间更近时提前检查。此值不控制云实例池或 Runner 磁盘扫描。默认 60。取值 1–3600。 |
| <a class="api-member" id="sandboxconfig-constructor-data-backend" data-path="constructor.data.backend" href="#sandboxconfig-constructor-data-backend"><code>data.<wbr>backend</code></a><br><code class="api-type"><a href="./tomltable">TomlTable</a></code><br><small>字段 · 可选 · 调用约定</small> | 后端配置表。type 选择后端，具体参数放在同名子表中。默认 local，按宿主平台选择。 |
| <a class="api-member" id="sandboxconfig-constructor-data-mounts" data-path="constructor.data.mounts" href="#sandboxconfig-constructor-data-mounts"><code>data.<wbr>mounts</code></a><br><code class="api-type"><a href="./tomltable">TomlTable</a></code><br><small>字段 · 可选 · 调用约定</small> | 按名称声明宿主目录。type 为 directory，path 为已存在的绝对路径，mode 默认 sync，writable 默认 false。仅允许第一层配置，目标名不得与程序传入的卷重复。 |
| <a class="api-member" id="sandboxconfig-constructor-data-env" data-path="constructor.data.env" href="#sandboxconfig-constructor-data-env"><code>data.<wbr>env</code></a><br><code class="api-type">Record&lt;string, string&gt;</code><br><small>字段 · 可选 · 调用约定</small> | 宿主提供的基础变量。create、spawn 和单次执行可以按名称覆盖。 |
| <a class="api-member" id="sandboxconfig-constructor-data-runtimes" data-path="constructor.data.runtimes" href="#sandboxconfig-constructor-data-runtimes"><code>data.<wbr>runtimes</code></a><br><code class="api-type"><a href="./runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 配置中只能写入口名。默认值在 Python 包是 bash、python，在 Node 包是 bash、ts。 |
| <a class="api-member" id="sandboxconfig-constructor-data-permissions" data-path="constructor.data.permissions" href="#sandboxconfig-constructor-data-permissions"><code>data.<wbr>permissions</code></a><br><code class="api-type">Record&lt;string, <a href="./tomltable">TomlTable</a>&gt;</code><br><small>字段 · 可选 · 调用约定</small> | 按名称定义权限模板。extends 可指向父模板，不允许循环继承，最终权限受管理员策略限制。 |
| <a class="api-member" id="sandboxconfig-constructor-data-default-permissions" data-path="constructor.data.default_permissions" href="#sandboxconfig-constructor-data-default-permissions"><code>data.<wbr>default_permissions</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 调用约定</small> | 省略 profile 时选用的模板名。若未指定则采用默认策略并叠加管理员限制。 |

## `permissions`

| [`SandboxConfig`](#sandboxconfig) · `permissions` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-permissions" data-path="permissions" href="#sandboxconfig-permissions"><code>permissions()</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a></code><br><small>方法返回</small> | 返回应用管理员上限后的权限对象。 |
| <a class="api-member" id="sandboxconfig-permissions-profile" data-path="permissions.profile" href="#sandboxconfig-permissions-profile"><code>profile</code></a><br><code class="api-type">string &#124; undefined</code><br><small>参数 · 可选 · 默认 `this.name`</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |

## `fromFiles`

| [`SandboxConfig`](#sandboxconfig) · `fromFiles` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-fromfiles" data-path="fromFiles" href="#sandboxconfig-fromfiles"><code>fromFiles()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxconfig">SandboxConfig</a>&gt;</code><br><small>静态 · 方法返回</small> | 按顺序合并受信 TOML 文件。只有首层可指定后端、运行时、挂载、会话生命周期、资源上限和工作区策略。 |
| <a class="api-member" id="sandboxconfig-fromfiles-paths" data-path="fromFiles.paths" href="#sandboxconfig-fromfiles-paths"><code>paths</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>参数 · 必填</small> | 从基础层到覆盖层排列的文件路径，至少一项。后续表按键合并，数组整体替换。 |
| <a class="api-member" id="sandboxconfig-fromfiles-options" data-path="fromFiles.options" href="#sandboxconfig-fromfiles-options"><code>options</code></a><br><code class="api-type">{ requirements?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 可指定独立的管理员策略，省略时只采用配置文件本身的限制。 |
| <a class="api-member" id="sandboxconfig-fromfiles-options-requirements" data-path="fromFiles.options.requirements" href="#sandboxconfig-fromfiles-options-requirements"><code>options.<wbr>requirements</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

## `fromFile`

| [`SandboxConfig`](#sandboxconfig) · `fromFile` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-fromfile" data-path="fromFile" href="#sandboxconfig-fromfile"><code>fromFile()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxconfig">SandboxConfig</a>&gt;</code><br><small>静态 · 方法返回</small> | 从单个 TOML 文件创建配置，可同时指定独立的管理员上限。 |
| <a class="api-member" id="sandboxconfig-fromfile-path" data-path="fromFile.path" href="#sandboxconfig-fromfile-path"><code>path</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 配置文件路径。相对路径以进程当前目录为起点。 |
| <a class="api-member" id="sandboxconfig-fromfile-options" data-path="fromFile.options" href="#sandboxconfig-fromfile-options"><code>options</code></a><br><code class="api-type">{ requirements?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 可指定独立的管理员策略，省略时只采用配置文件本身的限制。 |
| <a class="api-member" id="sandboxconfig-fromfile-options-requirements" data-path="fromFile.options.requirements" href="#sandboxconfig-fromfile-options-requirements"><code>options.<wbr>requirements</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

## `backend`

| [`SandboxConfig`](#sandboxconfig) · `backend` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-backend" data-path="backend" href="#sandboxconfig-backend"><code>backend()</code></a><br><code class="api-type">Promise&lt;<a href="./sandboxbackend">SandboxBackend</a>&gt;</code><br><small>方法返回</small> | 按受信配置异步创建对应后端。云后端从 api_key_file 指定的文件读取凭证。 |

## `create`

| [`SandboxConfig`](#sandboxconfig) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-create" data-path="create" href="#sandboxconfig-create"><code>create()</code></a><br><code class="api-type">Promise&lt;<a href="./sandbox">Sandbox</a>&lt;T&gt;&gt;</code><br><small>方法返回</small> | 用选定的后端和权限模板创建 Sandbox。未启动计算实例。 |
| <a class="api-member" id="sandboxconfig-create-t" data-path="create.T" href="#sandboxconfig-create-t"><code>T</code></a><br><code class="api-type"><a href="./sandboxservices">SandboxServices</a></code><br><small>泛型约束 · 默认 `{}`</small> | 服务注册表的类型。键是可调用名称，值决定输入与返回类型。 |
| <a class="api-member" id="sandboxconfig-create-options" data-path="create.options" href="#sandboxconfig-create-options"><code>options</code></a><br><code class="api-type">Omit&lt;<a href="./sandboxoptions">SandboxOptions</a>&lt;T&gt;, "backend" &#124; "permissions"&gt; &amp; { profile?: string; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 宿主可传入共享选项和 profile。后端与权限由配置决定。 |
| <a class="api-member" id="sandboxconfig-create-options-profile" data-path="create.options.profile" href="#sandboxconfig-create-options-profile"><code>options.<wbr>profile</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |
| <a class="api-member" id="sandboxconfig-create-options-env" data-path="create.options.env" href="#sandboxconfig-create-options-env"><code>options.<wbr>env</code></a><br><code class="api-type">Readonly&lt;Record&lt;string, string&gt;&gt;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxconfig-create-options-mounts" data-path="create.options.mounts" href="#sandboxconfig-create-options-mounts"><code>options.<wbr>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandboxconfig-create-options-vfs" data-path="create.options.vfs" href="#sandboxconfig-create-options-vfs"><code>options.<wbr>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含工作区卷的视图只能传给 spawn。 |
| <a class="api-member" id="sandboxconfig-create-options-commands" data-path="create.options.commands" href="#sandboxconfig-create-options-commands"><code>options.<wbr>commands</code></a><br><code class="api-type"><a href="./command">Command</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandboxconfig-create-options-services" data-path="create.options.services" href="#sandboxconfig-create-options-services"><code>options.<wbr>services</code></a><br><code class="api-type">T &amp; <a href="./sandboxservices">SandboxServices</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |
| <a class="api-member" id="sandboxconfig-create-options-runtimes" data-path="create.options.runtimes" href="#sandboxconfig-create-options-runtimes"><code>options.<wbr>runtimes</code></a><br><code class="api-type">readonly <a href="./runtimekind">RuntimeKind</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 按注册顺序列出脚本入口。Python 包默认 bash、python，Node 包默认 bash、ts。显式列表替换默认值，不能为空或重复。 |
| <a class="api-member" id="sandboxconfig-create-options-limits" data-path="create.options.limits" href="#sandboxconfig-create-options-limits"><code>options.<wbr>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 宿主指定的资源上限，调用参数只能收紧。 |
| <a class="api-member" id="sandboxconfig-create-options-lifecycle" data-path="create.options.lifecycle" href="#sandboxconfig-create-options-lifecycle"><code>options.<wbr>lifecycle</code></a><br><code class="api-type"><a href="./sandboxlifecycle">SandboxLifecycle</a></code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 会话空闲期限、最长寿命和清理间隔。默认分别为 900、3600 和 60 秒。与已加载的 lifecycle 配置互斥。 |
| <a class="api-member" id="sandboxconfig-create-options-workspacepath" data-path="create.options.workspacePath" href="#sandboxconfig-create-options-workspacepath"><code>options.<wbr>workspacePath</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandboxconfig-create-options-temppath" data-path="create.options.tempPath" href="#sandboxconfig-create-options-temppath"><code>options.<wbr>tempPath</code></a><br><code class="api-type">string</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandboxconfig-create-options-workspacemode" data-path="create.options.workspaceMode" href="#sandboxconfig-create-options-workspacemode"><code>options.<wbr>workspaceMode</code></a><br><code class="api-type">"sync" &#124; "incremental"</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandboxconfig-create-options-workspacecommit" data-path="create.options.workspaceCommit" href="#sandboxconfig-create-options-workspacecommit"><code>options.<wbr>workspaceCommit</code></a><br><code class="api-type">"success" &#124; "completed" &#124; "manual"</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandboxconfig-create-options-identity" data-path="create.options.identity" href="#sandboxconfig-create-options-identity"><code>options.<wbr>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a> &#124; string</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandboxconfig-create-options-plugins" data-path="create.options.plugins" href="#sandboxconfig-create-options-plugins"><code>options.<wbr>plugins</code></a><br><code class="api-type">readonly <a href="./sandboxplugin">SandboxPlugin</a>&#91;&#93;</code><br><small>字段 · 可选 · 来自 [SandboxOptions](./sandboxoptions)</small> | 按声明顺序接收所有会话的事件，默认空。每个插件先调用通用钩子，再调用相应的专用钩子。 |

## 定义与源码注释

```ts
/** Load trusted TOML layers and intersect the selected permission profile with administrator limits. */
export declare class SandboxConfig {
  constructor(data: TomlTable, requirements?: TomlTable);
  permissions(profile?: string | undefined): SandboxPermissions;
  static fromFiles(
    paths: string[],
    options?: {
      requirements?: string;
    },
  ): Promise<SandboxConfig>;
  static fromFile(
    path: string,
    options?: {
      requirements?: string;
    },
  ): Promise<SandboxConfig>;
  backend(): Promise<SandboxBackend>;
  create<T extends SandboxServices = {}>(
    options?: Omit<SandboxOptions<T>, "backend" | "permissions"> & {
      profile?: string;
    },
  ): Promise<Sandbox<T>>;
}
```

<!-- /api -->
