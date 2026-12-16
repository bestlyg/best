# Windows AppContainer 与 WinFsp

`WinFspBackend` 让 Windows 应用在本机使用 Windows 版解释器。每次调用启动独立的 Rust Runner。Runner 创建临时文件视图，用 AppContainer 限制脚本进程的权限，用 Job Object 管理进程树，并通过 [WinFsp](https://winfsp.dev/) 按需访问宿主提供的服务卷。无需 WSL、Docker 或 Linux Runner。

::: warning 验证范围
该后端为实验性支持。Windows x64 目标已完成交叉编译和链接。实际驱动、应用容器权限及解释器兼容性需要在目标机器上做[实机验证](../testing#windows-validation)。在验证前请勿用于运行不可信代码。
:::

## 优势与限制

- **优势**　原生 Windows 程序可以像操作本地目录一样访问服务卷。卷允许写入时，宿主在脚本运行期间就能接收修改，适合边处理边交付文件的任务。
- **限制**　实时挂载需要部署 WinFsp 驱动，核对 NTFS 挂载点及 AppContainer 权限。实时写入不会随失败自动撤销，脚本也不能调用宿主 Command。
- **如何选择**　只有只读输入需要按需访问时，优先考虑系统可选组件 [ProjFS](./projfs)。要求成功后才交付的结果写入私有工作区，使用默认提交策略。

## 准备环境

- 使用支持 AppContainer 和进程创建时分配作业对象的 64 位 Windows 10 或 11。本机临时目录应位于支持目录挂载和访问控制的本地 NTFS 卷。
- 使用 `fuse` 实时卷时，从 [WinFsp 官网](https://winfsp.dev/)安装 WinFsp 2.x。Runner 从系统注册表定位已安装的 DLL。SDK 不安装驱动。只用同步卷时可以显式选择 `sync`。
- 按所需语言安装系统级解释器，确保 AppContainer 能读取程序和依赖文件。Bash 使用 `%ProgramFiles%\Git\usr\bin\bash.exe`，需安装 Git for Windows。Python 默认从 PATH 查找 `python.exe`，可指定完整路径。Node.js 从 PATH 查找 `node.exe`，建议 22.19 以上。

使用用户私有目录下的 Python 虚拟环境、应用执行别名或 Node 版本管理器时，解释器可能无法在 AppContainer 中启动。请使用受信的系统级安装。切勿向应用容器开放整个用户目录。

## 配置原生后端

::: code-group
```python [Python]
from best_sandbox import WinFspBackend

backend = WinFspBackend(
    volume_mode="fuse",
    python=r"C:\Program Files\Python312\python.exe",
)
```
```ts [TypeScript]
import { WinFspBackend } from "best-sandbox"

const backend = new WinFspBackend({ volumeMode: "fuse" })
```
```toml [TOML]
[backend]
type = "winfsp"

[backend.winfsp]
volume_mode = "fuse"
```
:::

把 `backend` 传给 [Sandbox.create](../backends#后端怎样接入会话)。Python 路径选项只对 Python 脚本生效。若项目仅用 Python 或 TypeScript，可将 `runtimes` 分别设置成 `["python"]` 或 `["ts"]`，无需安装 Git Bash。

## 挂载与回写

宿主 SDK 继续用 `/input`、`/workspace` 标识卷。Runner 将输入卷挂到本次执行目录的子目录。脚本使用相对路径 `input/value`、`workspace/result.txt`；需要绝对工作区路径时读取 `BEST_SANDBOX_WORKSPACE`。脚本不需要分配固定盘符。

| 视图 | 生效时间 |
| --- | --- |
| `/workspace` 和 `DirectoryVolume` | 默认在退出码为 0 后校验差异并写回，详见[提交策略](../concepts/workspace#传输与提交) |
| `fuse` 模式中的其他可读服务卷 | 由 WinFsp 转发目录查询、元数据和读写操作，写操作仍需卷授权 |
| `sync` 模式 | 全部卷使用[同步视图](../volumes/sync)，无需加载 WinFsp |

实时写入可能在脚本结束前提交。脚本失败后已提交的实时写入仍然存在。避免依赖大小写不同的同名文件，路径中禁止设备名、冒号、尾随空格和句点。同步回写拒绝重解析点与多重硬链接。

## 进程边界

每次调用创建独立的应用容器配置，不申请网络能力。宿主只通过显式环境变量和指定的标准输入输出句柄传入数据。Job Object 限制进程总数为 96，作业内存为 1 GiB。创建隔离环境失败会终止该次调用。Windows 自带的系统资源和授予所有应用容器访问权的目录仍可能可见。

原生后端拒绝注册脚本侧的 `Command`。应用仍可使用宿主侧 `Service`。需要命令回调、Linux Bash 或 POSIX 路径语义时，使用 [WSL2 后端](./wsl)。

完整参数见 [Python WinFspBackend](../api/python/winfspbackend) 和 [TypeScript WinFspBackend](../api/typescript/winfspbackend)。
