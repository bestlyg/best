---
title: SandboxConfig · Python API
pageClass: api-reference api-detail
---

# SandboxConfig {#sandboxconfig}

[Python API](../python) · [配置与权限](../python#配置与权限) · [TypeScript 的 `SandboxConfig`](../typescript/sandboxconfig)

从字典或受信的 [TOML 文件](../../configuration)创建配置。`from_files` 依次合并配置，只有第一层能指定后端。`permissions(profile)` 返回与管理员上限求交后的策略，`create` 使用它同步构造 Sandbox。

[TOML 全部字段](../../toml) · [主配置](../../toml/sandbox) · [管理员限制](../../toml/requirements)

<!-- api:SandboxConfig -->

类 · `from best_sandbox import SandboxConfig` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py#L232)

**方法索引**　[`__init__`](#sandboxconfig-init) · [`from_files`](#sandboxconfig-from-files) · [`from_file`](#sandboxconfig-from-file) · [`permissions`](#sandboxconfig-permissions) · [`create`](#sandboxconfig-create)

## 成员与类型

| [`SandboxConfig`](#sandboxconfig) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-backend" data-path="backend" href="#sandboxconfig-backend"><code>backend</code></a><br><code class="api-type">dict</code><br><small>属性 · 调用约定</small> | 保存后端原始配置表。创建 Sandbox 时据此选择后端。 |

## `__init__`

| [`SandboxConfig`](#sandboxconfig) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-init" data-path="__init__" href="#sandboxconfig-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./sandboxconfig">SandboxConfig</a></code><br><small>构造</small> | 校验受信配置、解析模板继承并计算权限上限。 |
| <a class="api-member" id="sandboxconfig-init-data" data-path="__init__.data" href="#sandboxconfig-init-data"><code>data</code></a><br><code class="api-type">dict</code><br><small>参数 · 必填 · 调用约定</small> | 解析后的根配置，接受 backend、mounts、runtimes、env、limits、lifecycle、workspace_path、temp_path、workspace_mode、workspace_commit、permissions 和 default_permissions。 |
| <a class="api-member" id="sandboxconfig-init-requirements" data-path="__init__.requirements" href="#sandboxconfig-init-requirements"><code>requirements</code></a><br><code class="api-type">dict &#124; None</code><br><small>参数 · 可选 · 默认 `None` · 调用约定</small> | 已经解析的管理员权限字典。与各模板求交，省略时不额外收紧。 |
| <a class="api-member" id="sandboxconfig-init-data-workspace-path" data-path="__init__.data.workspace_path" href="#sandboxconfig-init-data-workspace-path"><code>data.<wbr>workspace_path</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandboxconfig-init-data-temp-path" data-path="__init__.data.temp_path" href="#sandboxconfig-init-data-temp-path"><code>data.<wbr>temp_path</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandboxconfig-init-data-workspace-mode" data-path="__init__.data.workspace_mode" href="#sandboxconfig-init-data-workspace-mode"><code>data.<wbr>workspace_mode</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandboxconfig-init-data-workspace-commit" data-path="__init__.data.workspace_commit" href="#sandboxconfig-init-data-workspace-commit"><code>data.<wbr>workspace_commit</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandboxconfig-init-data-limits" data-path="__init__.data.limits" href="#sandboxconfig-init-data-limits"><code>data.<wbr>limits</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 资源限制表。使用下划线字段，仅第一层可指定。 |
| <a class="api-member" id="sandboxconfig-init-data-lifecycle" data-path="__init__.data.lifecycle" href="#sandboxconfig-init-data-lifecycle"><code>data.<wbr>lifecycle</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 使用下划线字段设置会话的空闲期限、最长寿命和检查间隔。仅第一层可以指定。 |
| <a class="api-member" id="sandboxconfig-init-data-lifecycle-session-idle-seconds" data-path="__init__.data.lifecycle.session_idle_seconds" href="#sandboxconfig-init-data-lifecycle-session-idle-seconds"><code>data.<wbr>lifecycle.<wbr>session_idle_seconds</code></a><br><code class="api-type">int</code><br><small>字段 · 可选 · 调用约定</small> | 会话连续空闲达到此秒数时关闭。脚本、工作区操作、文件读写及服务调用结束后重新计时。0 关闭空闲回收。默认 900。取值 0–86400。 |
| <a class="api-member" id="sandboxconfig-init-data-lifecycle-session-max-seconds" data-path="__init__.data.lifecycle.session_max_seconds" href="#sandboxconfig-init-data-lifecycle-session-max-seconds"><code>data.<wbr>lifecycle.<wbr>session_max_seconds</code></a><br><code class="api-type">int</code><br><small>字段 · 可选 · 调用约定</small> | 从会话创建起计算的最长寿命，单位为秒。到期请求取消排队和执行中的脚本。0 关闭最长寿命限制。默认 3600。取值 0–86400。 |
| <a class="api-member" id="sandboxconfig-init-data-lifecycle-cleanup-interval-seconds" data-path="__init__.data.lifecycle.cleanup_interval_seconds" href="#sandboxconfig-init-data-lifecycle-cleanup-interval-seconds"><code>data.<wbr>lifecycle.<wbr>cleanup_interval_seconds</code></a><br><code class="api-type">int</code><br><small>字段 · 可选 · 调用约定</small> | 宿主检查活动会话的最大间隔秒数。已知截止时间更近时提前检查。此值不控制云实例池或 Runner 磁盘扫描。默认 60。取值 1–3600。 |
| <a class="api-member" id="sandboxconfig-init-data-backend" data-path="__init__.data.backend" href="#sandboxconfig-init-data-backend"><code>data.<wbr>backend</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 后端配置表。type 选择后端，具体参数放在同名子表中。默认 local，按宿主平台选择。 |
| <a class="api-member" id="sandboxconfig-init-data-mounts" data-path="__init__.data.mounts" href="#sandboxconfig-init-data-mounts"><code>data.<wbr>mounts</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 按名称声明宿主目录。type 为 directory，path 为已存在的绝对路径，mode 默认 sync，writable 默认 false。仅允许第一层配置，目标名不得与程序传入的卷重复。 |
| <a class="api-member" id="sandboxconfig-init-data-env" data-path="__init__.data.env" href="#sandboxconfig-init-data-env"><code>data.<wbr>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 宿主提供的基础变量。create、spawn 和单次执行可以按名称覆盖。 |
| <a class="api-member" id="sandboxconfig-init-data-runtimes" data-path="__init__.data.runtimes" href="#sandboxconfig-init-data-runtimes"><code>data.<wbr>runtimes</code></a><br><code class="api-type">list&#91;<a href="./runtimekind">RuntimeKind</a>&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 配置中只能写入口名。默认值在 Python 包是 bash、python，在 Node 包是 bash、ts。 |
| <a class="api-member" id="sandboxconfig-init-data-permissions" data-path="__init__.data.permissions" href="#sandboxconfig-init-data-permissions"><code>data.<wbr>permissions</code></a><br><code class="api-type">dict&#91;str, dict&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 按名称定义权限模板。extends 可指向父模板，不允许循环继承，最终权限受管理员策略限制。 |
| <a class="api-member" id="sandboxconfig-init-data-default-permissions" data-path="__init__.data.default_permissions" href="#sandboxconfig-init-data-default-permissions"><code>data.<wbr>default_permissions</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 省略 profile 时选用的模板名。若未指定则采用默认策略并叠加管理员限制。 |

## `from_files`

| [`SandboxConfig`](#sandboxconfig) · `from_files` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-from-files" data-path="from_files" href="#sandboxconfig-from-files"><code>from_files()</code></a><br><code class="api-type"><a href="./sandboxconfig">SandboxConfig</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 按顺序合并受信 TOML 文件。只有首层可指定后端、运行时、挂载、会话生命周期、资源上限和工作区策略。 |
| <a class="api-member" id="sandboxconfig-from-files-paths" data-path="from_files.paths" href="#sandboxconfig-from-files-paths"><code>paths</code></a><br><code class="api-type">Iterable&#91;str &#124; Path&#93;</code><br><small>参数 · 必填 · 调用约定</small> | 从基础层到覆盖层排列的文件路径，至少一项。后续表按键合并，数组整体替换。 |
| <a class="api-member" id="sandboxconfig-from-files-requirements" data-path="from_files.requirements" href="#sandboxconfig-from-files-requirements"><code>requirements</code></a><br><code class="api-type">str &#124; Path &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

## `from_file`

| [`SandboxConfig`](#sandboxconfig) · `from_file` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-from-file" data-path="from_file" href="#sandboxconfig-from-file"><code>from_file()</code></a><br><code class="api-type"><a href="./sandboxconfig">SandboxConfig</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 从单个 TOML 文件创建配置，可同时指定独立的管理员上限。 |
| <a class="api-member" id="sandboxconfig-from-file-path" data-path="from_file.path" href="#sandboxconfig-from-file-path"><code>path</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填 · 调用约定</small> | 配置文件路径。相对路径以进程当前目录为起点。 |
| <a class="api-member" id="sandboxconfig-from-file-requirements" data-path="from_file.requirements" href="#sandboxconfig-from-file-requirements"><code>requirements</code></a><br><code class="api-type">str &#124; Path &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 单独的管理员策略文件路径。加载后作为各模板的权限上限。 |

## `permissions`

| [`SandboxConfig`](#sandboxconfig) · `permissions` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-permissions" data-path="permissions" href="#sandboxconfig-permissions"><code>permissions()</code></a><br><code class="api-type"><a href="./sandboxpermissions">SandboxPermissions</a></code><br><small>方法返回 · 调用约定</small> | 返回应用管理员上限后的权限对象。 |
| <a class="api-member" id="sandboxconfig-permissions-profile" data-path="permissions.profile" href="#sandboxconfig-permissions-profile"><code>profile</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 可选 · 默认 `None` · 调用约定</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |

## `create`

| [`SandboxConfig`](#sandboxconfig) · `create` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxconfig-create" data-path="create" href="#sandboxconfig-create"><code>create()</code></a><br><code class="api-type"><a href="./sandbox">Sandbox</a></code><br><small>方法返回 · 调用约定</small> | 用选定的后端和权限模板创建 Sandbox。未启动计算实例。 |
| <a class="api-member" id="sandboxconfig-create-profile" data-path="create.profile" href="#sandboxconfig-create-profile"><code>profile</code></a><br><code class="api-type">str &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None` · 调用约定</small> | 权限模板名。省略时选择配置的默认模板，未知名称会报错。 |
| <a class="api-member" id="sandboxconfig-create-env" data-path="create.env" href="#sandboxconfig-create-env"><code>env</code></a><br><code class="api-type">Mapping&#91;str, str&#93; &#124; None</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `None`</small> | 显式传给脚本的字符串映射。按键覆盖上一层，合并后上限 64 KiB。不要放入密钥。 |
| <a class="api-member" id="sandboxconfig-create-kwargs" data-path="create.&#42;&#42;kwargs" href="#sandboxconfig-create-kwargs"><code>&#42;&#42;kwargs</code></a><br><code class="api-type">Any</code><br><small>透传 · 调用约定</small> | 转发其他宿主配置，包括 identity、runtimes、mounts、commands、services 和 plugins。 |
| <a class="api-member" id="sandboxconfig-create-identity" data-path="create.identity" href="#sandboxconfig-create-identity"><code>identity</code></a><br><code class="api-type"><a href="./sandboxidentity">SandboxIdentity</a> &#124; str &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`create`](./sandbox#sandbox-create)</small> | 宿主指定的隔离键或身份对象。省略时创建随机身份，版本默认为 1。 |
| <a class="api-member" id="sandboxconfig-create-runtimes" data-path="create.runtimes" href="#sandboxconfig-create-runtimes"><code>runtimes</code></a><br><code class="api-type">Sequence&#91;<a href="./runtimekind">RuntimeKind</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `配置中的 runtimes` · 转交 [`create`](./sandbox#sandbox-create)</small> | 显式传入时替换配置的入口列表。配置也未指定时，默认启用 bash 和 python。 |
| <a class="api-member" id="sandboxconfig-create-mounts" data-path="create.mounts" href="#sandboxconfig-create-mounts"><code>mounts</code></a><br><code class="api-type"><a href="./volumemounts">VolumeMounts</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`create`](./sandbox#sandbox-create)</small> | 从逻辑顶层路径到卷实例的映射。目标路径必须唯一，默认没有额外挂载。 |
| <a class="api-member" id="sandboxconfig-create-vfs" data-path="create.vfs" href="#sandboxconfig-create-vfs"><code>vfs</code></a><br><code class="api-type"><a href="./virtualfilesystem">VirtualFileSystem</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`create`](./sandbox#sandbox-create)</small> | 复制宿主虚拟文件系统的挂载表和路径限制，卷对象继续共享。含工作区卷的视图只能传给 spawn。 |
| <a class="api-member" id="sandboxconfig-create-plugins" data-path="create.plugins" href="#sandboxconfig-create-plugins"><code>plugins</code></a><br><code class="api-type">Sequence&#91;<a href="./sandboxplugin">SandboxPlugin</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 转交 [`create`](./sandbox#sandbox-create)</small> | 按声明顺序接收所有会话的事件，默认空。每个插件先调用通用钩子，再调用相应的专用钩子。 |
| <a class="api-member" id="sandboxconfig-create-limits" data-path="create.limits" href="#sandboxconfig-create-limits"><code>limits</code></a><br><code class="api-type"><a href="./resourcelimits">ResourceLimits</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`create`](./sandbox#sandbox-create)</small> | 宿主指定的资源上限，调用参数只能收紧。 |
| <a class="api-member" id="sandboxconfig-create-lifecycle" data-path="create.lifecycle" href="#sandboxconfig-create-lifecycle"><code>lifecycle</code></a><br><code class="api-type"><a href="./sandboxlifecycle">SandboxLifecycle</a> &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 转交 [`create`](./sandbox#sandbox-create)</small> | 会话空闲期限、最长寿命和清理间隔。默认分别为 900、3600 和 60 秒。与已加载的 lifecycle 配置互斥。 |
| <a class="api-member" id="sandboxconfig-create-workspace-path" data-path="create.workspace_path" href="#sandboxconfig-create-workspace-path"><code>workspace_path</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 可选 · 默认 `"/workspace"` · 转交 [`create`](./sandbox#sandbox-create)</small> | 工作区单层逻辑路径，默认 /workspace。宿主文件 API、快照和增量传输使用该路径。脚本从 BEST_SANDBOX_WORKSPACE 获取实际路径。 |
| <a class="api-member" id="sandboxconfig-create-temp-path" data-path="create.temp_path" href="#sandboxconfig-create-temp-path"><code>temp_path</code></a><br><code class="api-type">str</code><br><small>参数 · 关键字 · 可选 · 默认 `"/tmp"` · 转交 [`create`](./sandbox#sandbox-create)</small> | 临时目录的单层逻辑路径，默认 /tmp。与工作区及卷路径互斥。脚本读取 TMPDIR 获取实际目录，临时文件不进入工作区快照。 |
| <a class="api-member" id="sandboxconfig-create-workspace-mode" data-path="create.workspace_mode" href="#sandboxconfig-create-workspace-mode"><code>workspace_mode</code></a><br><code class="api-type">Literal&#91;'sync', 'incremental'&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `'sync'` · 转交 [`create`](./sandbox#sandbox-create)</small> | 私有工作区的传输方式。默认 sync 内联，incremental 用摘要和分块传输。 |
| <a class="api-member" id="sandboxconfig-create-workspace-commit" data-path="create.workspace_commit" href="#sandboxconfig-create-workspace-commit"><code>workspace_commit</code></a><br><code class="api-type">Literal&#91;'success', 'completed', 'manual'&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `'success'` · 转交 [`create`](./sandbox#sandbox-create)</small> | 暂存卷提交策略。默认 success，completed 接受完整的非零退出结果，manual 由宿主决定。 |
| <a class="api-member" id="sandboxconfig-create-commands" data-path="create.commands" href="#sandboxconfig-create-commands"><code>commands</code></a><br><code class="api-type">Sequence&#91;<a href="./command">Command</a>&#93;</code><br><small>参数 · 关键字 · 可选 · 默认 `()` · 调用约定 · 转交 [`create`](./sandbox#sandbox-create)</small> | 允许脚本调用的宿主命令。默认空，重复名称会在注册时被拒绝。 |
| <a class="api-member" id="sandboxconfig-create-services" data-path="create.services" href="#sandboxconfig-create-services"><code>services</code></a><br><code class="api-type">Mapping&#91;str, Callable&#93; &#124; None</code><br><small>参数 · 关键字 · 可选 · 默认 `None` · 调用约定 · 转交 [`create`](./sandbox#sandbox-create)</small> | 按名注册宿主函数，仅能由会话的 call 调用。默认空。 |

## 定义与源码注释

```python
class SandboxConfig:
    """Load trusted TOML layers and intersect the selected permission profile with administrator limits."""
    def __init__(self, data, requirements=None): ...

    @classmethod
    def from_files(cls, paths, *, requirements=None): ...

    @classmethod
    def from_file(cls, path, *, requirements=None): ...

    def permissions(self, profile=None): ...

    def create(self, *, profile=None, env: Mapping[str, str] | None = None, **kwargs): ...
```

<!-- /api -->
