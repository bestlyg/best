# WSL2 与 Bubblewrap

Windows 应用需要运行 Bash、Linux 工具或宿主 [Command](../plugins/command) 时，选择 `WSLBackend`。Python 或 Node.js SDK 在 Windows 上运行。每次执行时，SDK 通过 `wsl.exe` 直接启动指定发行版内的 Linux Runner。脚本、文件和回调走标准输入输出，Windows 端管理会话和卷。

::: warning 验证范围
当前为实验性支持。已检查 Linux 目标编译、启动参数和模拟回调。真实挂载和隔离需要在目标 Windows 机器上运行[实机测试](../testing#windows-validation)。
:::

## 优势与限制

- **优势**　Windows 宿主可以保留现有 Python 或 Node 应用，脚本使用 Linux 路径和工具。需要在 Bash 里调用宿主注册的命令时，WSL2 支持完整的往返调用。
- **限制**　发行版内的 Runner、解释器和依赖需要单独安装和更新。每次执行都经过 `wsl.exe`，首次唤醒发行版还要额外等待。
- **如何选择**　项目依赖 Windows 原生扩展或程序时，读取远端只读文件可选 [ProjFS](./projfs)，实时修改服务卷可选 [WinFsp](./winfsp)。这两条原生路径都不支持脚本命令回调。

## 准备发行版

在 Windows PowerShell 中运行 `wsl.exe --list --verbose`，确认目标发行版的 VERSION 列为 `2`。没有发行版时先按 [Microsoft 的安装说明](https://learn.microsoft.com/windows/wsl/install)安装。以下示例使用 Ubuntu 24.04，名称以本机列表为准。

```powershell
wsl.exe --list --verbose
wsl.exe --distribution Ubuntu-24.04 --exec uname -r
```

使用带有 `microsoft` 和 `WSL2` 标记的 Microsoft WSL2 内核。在发行版内使用低权限账户运行 Runner。需要 Bash、Bubblewrap、所选解释器和可创建用户命名空间的环境。使用实时卷还需要 `/dev/fuse`、libfuse 2 和卸载程序。

```sh
sudo apt-get update
sudo apt-get install -y bubblewrap libfuse2t64 fuse3 bash python3
test -c /dev/fuse
command -v fusermount || command -v fusermount3
bwrap --version
```

如需运行 JS 或 TS，在发行版内安装 Linux 版 Node.js 22.19 或以上。通过非交互进程启动时也必须能在 PATH 中找到它。建议使用系统级安装。

## 安装 Linux Runner

在 WSL2 内安装 Rust 1.83 或以上工具链后，从该版本仓库根目录构建。Windows 包中的 `.exe` 只适用于 Windows 端。

```sh
cargo build --release --locked --manifest-path runtime/Cargo.toml
sudo install -m 0755 runtime/target/release/best-sandbox-runner /usr/local/bin/best-sandbox-runner
/usr/local/bin/best-sandbox-runner --version
```

SDK 固定调用 `/usr/local/bin/best-sandbox-runner --wsl2`，工作目录设为 `/`。脚本内容不进入 `wsl.exe` 的命令行。连接不依赖 SSH、Docker 或 WinFsp。请使用与 Windows SDK 同一源码版本的 Runner。

## 选择后端

::: code-group
```python [Python]
from best_sandbox import WSLBackend

backend = WSLBackend(distribution="Ubuntu-24.04", volume_mode="fuse")
```
```ts [TypeScript]
import { WSLBackend } from "best-sandbox"

const backend = new WSLBackend({
  distribution: "Ubuntu-24.04",
  volumeMode: "fuse",
})
```
```toml [TOML]
[backend]
type = "wsl"

[backend.wsl]
distribution = "Ubuntu-24.04"
volume_mode = "fuse"
```
:::

省略 `distribution` 时使用系统默认发行版。宿主上的 `local_backend()` / `localBackend()` 在 Windows 上默认选择 WSL2。若 SDK 本身已经运行在 WSL 内部，则直接使用 [Linux 后端](./linux)。

## 文件访问和排错

- 默认通过 Linux FUSE 按需访问允许读取的服务卷。`/workspace` 和目录卷仍使用同步视图。需要先验证执行链路时，显式选择 `sync`。
- 宿主目录通过 `DirectoryVolume` 授权。脚本从隔离根目录读取 `input/value`，无需知道 Windows 盘符。
- 发行版不存在、Runner 缺失、内核不匹配或 Bubblewrap 无法创建命名空间时，执行会失败。先用上面的非交互命令核对发行版与二进制，再运行[探针](../testing#windows-validation)。不要关闭系统安全策略。
- WSL2 的启动和发行版冷启动会占用调用方的超时预算。首次启动较慢时，可先在发行版内检查运行环境。

完整参数见 [Python WSLBackend](../api/python/wslbackend) 和 [TypeScript WSLBackend](../api/typescript/wslbackend)。
