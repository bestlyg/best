# 配置与权限

查具体键名、默认值和可选范围，请打开 [TOML 字段参考](./toml)。也可以直接查看[后端参数](./toml/backend)、[权限模板](./toml/permissions)或[管理员文件](./toml/requirements)。

应用可以直接传对象或显式指定 TOML 文件。配置只从宿主选择的路径读取。管理员上限通过独立的 `requirements` 传入。脚本对工作区的写权限不会改变部署设置。

编辑器可加载 [Sandbox JSON Schema](/sandbox.schema.json) 和 [Requirements JSON Schema](/requirements.schema.json) 校验字段。继承关系、挂载归属和最终权限由 SDK 在运行时检查。

## 选择配置来源 {#comparison}

<div class="choice-table">

| 配置来源 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [代码构造](./concepts/sandbox) | 在 `Sandbox.create` 传入对象和函数，能按请求装配卷、后端和处理器，适合应用内动态选择 | 两端的参数命名不同。若把部署参数写死在源码中，切换环境也需要改代码 |
| [基础 TOML](#基础文件) | Python 和 TypeScript 共用同一份配置，便于审查默认权限、运行时和后端 | 只能描述 Schema 支持的字段。插件、命令处理器等可执行逻辑仍由宿主提供 |
| [分层 TOML](#分层加载) | 在基础文件上叠加环境或项目差异，避免重复维护整份模板 | 加载顺序影响结果。后续文件不能重新声明运行时和后端，数组替换可能移除原有规则 |
| [管理员上限](#管理员上限) | 部署方用独立的 `requirements.toml` 约束最终权限，应用切换模板时仍会受限 | 只能收紧权限。宿主必须在加载时显式指定并保护该文件，不能用它配置运行时或处理器 |

</div>

这些方式可以组合。例如，两个 SDK 共用基础模板，部署方限定只读目录，应用再在 `spawn` 时挂入当前任务的数据。

## 基础文件

把下面的内容保存为 `base.toml`。两个 SDK 的契约测试读取的是同一份文件。默认选择 `offline`，应用可以切换到继承它的 `reports`。

<<< ../contracts/base.toml

### Windows 后端选择

`type = "local"` 根据运行 SDK 的系统选择后端。在 Windows 上使用 [WSL2](./backend/wsl)。容器执行需显式指定 `type = "docker"`。原生 Windows 后端需显式指定 `type = "projfs"` 或 `type = "winfsp"`。以下三份配置可以直接用于[后端探针](./testing#windows-validation)。

::: code-group
<<< ../contracts/wsl.toml{toml} [WSL2]

<<< ../contracts/projfs.toml{toml} [ProjFS]

<<< ../contracts/winfsp.toml{toml} [WinFsp]
:::

## 脚本与文件访问上限

使用 `[limits]` 或代码中的 `ResourceLimits` 设置额度。脚本运行时间、进程内存、CPU 和工作区容量见[资源隔离](./concepts/isolation)。若需要限制目录遍历、文件分块、缓存和并发，请看[实时卷的缓存与 I/O 限制](./volumes/budgets)，其中列出了 TOML、Python 和 TypeScript 的等价配置。

## 脚本运行时

0.4.0 支持在基础文件开头的顶层指定 `runtimes`。它决定可用的脚本入口，不会修改 Agent 工具列表。Python 端默认为 `["bash", "python"]`，Node 端默认为 `["bash", "ts"]`。显式配置会替换默认列表。只执行 [TypeScript](./concepts/execution#typescript) 时使用 `runtimes = ["ts"]`，只执行 [JavaScript](./concepts/execution#javascript) 时使用 `runtimes = ["js"]`。列表不能为空，重复或未知名称会报错。

```toml
runtimes = ["bash", "python", "js"]
```

受信应用还可以在 `config.create` 中显式替换列表。应用将选择好的语言[绑定到现有工具](./harness)，只向模型开放原本的参数。部署时需要为执行端准备相应解释器。

## 环境变量

在基础文件或后续受信配置中添加 `[env]` 表。示例中的输入路径要求宿主另行挂载 `/input`。数值也要写成字符串。

<<< ../contracts/env.toml

相同键由后加载的文件覆盖。`config.create`、`spawn` 和单次脚本选项还可以逐层覆盖。管理员的 `requirements.toml` 只用于权限。详见[环境变量与命令回调](./concepts/environment)。

## 管理员上限

把下列规则单独保存为 `requirements.toml`，由部署方维护。即使应用切换模板，仍然不能修改 `/workspace/managed`。

<<< ../contracts/requirements.toml

## 分层加载

在同一目录保存第三个文件 `local.toml`。这里把默认模板改为 `reports`，保留基础文件中的后端和权限表。

```toml
default_permissions = "reports"
```

以下代码从进程当前目录读取三个文件。服务启动目录不固定时使用绝对路径。只加载单个配置时可以改用 `from_file` 或 `fromFile`。

::: code-group
```python [Python]
from best_sandbox import SandboxConfig

config = SandboxConfig.from_files(
    ["base.toml", "local.toml"],
    requirements="requirements.toml",
)
box = config.create()
```
```ts [TypeScript]
import { SandboxConfig } from "best-sandbox"

const config = await SandboxConfig.fromFiles(
  ["base.toml", "local.toml"],
  { requirements: "requirements.toml" }
)
const box = await config.create()
```
:::

默认模板来自最后一次设置的 `default_permissions`。需要按任务明确选择时，可调用 `config.create(profile="reports")` 或 `await config.create({ profile: "reports" })`。用完后关闭 `box`，参见 [Sandbox](./concepts/sandbox)。

1. 只有第一个文件可以选择后端和 `runtimes`。后续文件递归覆盖表，数组整体替换。
2. `extends` 按父模板再子模板的顺序合并配置。循环继承和不存在的模板都会报错。模板继承用于复用配置，管理员强制策略始终放在独立文件。
3. 选中的模板与管理员上限求交集。读取拒绝也阻止写入。路径必须是已挂载的顶层目录或其子路径，按路径分段匹配。
4. `spawn` 可以增加拒绝规则，无法取消原有限制。卷本身的能力同样构成上限。
5. 通过 `config.create` 创建实例以保留管理约束。部署方应限制谁可以选择模板、后端、解释器和凭据文件。

示例中 `reports` 禁止读取 `/workspace/private`，同时禁止写入 `/workspace/locked` 和管理员限制的 `/workspace/managed`。网络策略支持 `deny`、`allowlist` 与 `allow` 的表达。域名交集按相同条目匹配，内置后端目前只接受有效策略为 `deny` 的任务。

## 配置排错

| 现象 | 检查顺序 |
|---|---|
| 找不到模板 | 检查拼写、`extends` 链以及合并后的 `default_permissions` |
| 后续文件无法加载 | 确认没有重复声明 `runtimes`、`[backend]` 或其子表，再用 Schema 检查未知字段 |
| 拒绝规则变少 | 检查子模板是否替换了整个数组，将强制限制移到 `requirements.toml` |
| 读写结果和模板不同 | 对照[权限交集](./concepts/permissions)、[挂载](./volumes/vfs#bindings)和[卷能力](./volumes/capabilities)，逐层确认路径和操作 |

## 云端配置

下方展示 [Cube](./backend/cube) 的后端表。使用时替换基础文件的后端配置，保留需要的权限模板。示例域名仅用于说明字段。

```toml
[backend]
type = "cube"

[backend.cube]
endpoint = "https://api.example.org"
sandbox_url = "https://guest.example.org"
template = "python-bwrap"
api_key_file = "/run/secrets/compute-key"
volume_mode = "sync"
max_instances = 4
idle_seconds = 0
```

只把密钥文件的绝对路径写入 TOML。不要提交真实部署配置。`type` 还可以选择 `local`、`macos`、`linux`、`wsl`、`projfs`、`winfsp`、`docker`、`microvm`、`e2b`、`agentenv`。为具体后端设置参数时，使用下表对应的 `[backend.<type>]` 配置表。

| 表 | 可配置参数 |
|---|---|
| macos | volume_mode 默认 [webdav](./volumes/webdav)，可选 sync 或 fuse。python 指定解释器 |
| linux | volume_mode 默认 fuse，可选 sync |
| wsl | distribution 可指定发行版。volume_mode 默认 fuse，可选 sync |
| projfs | volume_mode 默认 [projfs](./backend/projfs)，可选 sync。python 可指定 Windows 解释器 |
| winfsp | volume_mode 默认 [fuse](./backend/winfsp)，可选 sync。python 可指定 Windows 解释器 |
| docker | image |
| microvm | host、port、identity_file、ssh、volume_mode |
| agentenv | template、cli |
| e2b | template、api_key_file、volume_mode、max_instances、idle_seconds |
| cube | 与 e2b 相同，另加 endpoint、sandbox_url |

`local` 只负责选择平台。设置 `type = "local"` 时，参数写在 `[backend.macos]`、`[backend.linux]` 或 `[backend.wsl]` 中。正式部署之前请用[双端实机探针](./testing)验证镜像和运行环境。
