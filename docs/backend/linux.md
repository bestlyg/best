# Linux 与 Bubblewrap

适合在已配置 Bubblewrap 的 Linux 主机或来宾中运行脚本。默认通过 [FUSE](../volumes/fuse) 访问服务卷。

## 优势与限制

- **优势**　直接启动隔离进程，支持系统工具和宿主命令回调。FUSE 可让脚本只读取大目录中的少量输入，也能向授权卷实时写入。
- **限制**　脚本与宿主共享内核。受限容器可能禁止创建命名空间，部分主机也没有开放 `/dev/fuse`。实时写入一旦提交，后续脚本失败也不会将其撤销。
- **如何选择**　仅缺 FUSE 时可用 `sync`，仍需 Bubblewrap。任务需要独立来宾内核时，把 Runner 部署到[预置 VM](./microvm) 或按需创建的 [Cube 实例](./cube)。

## 运行环境

安装 `bubblewrap`、Bash 和选定语言的解释器，确认当前账户可以使用所需命名空间。用户若运行在受限容器内，请先通过平台管理员验证。SDK 遇到启动失败会报错，不回退到宿主执行。不要为了通过测试关闭整台主机的安全策略。

`fuse` 只对非工作区、非物理目录的服务卷生效。需要 `/dev/fuse`、libfuse 2 和可用的卸载工具。无此条件时显式选 `volume_mode="sync"` / `volumeMode: "sync"`。隔离根只读，默认禁网。Linux 来宾模板需要在 `/usr` 或 `/bin` 中提供工具。

## 显式选择同步模式

::: code-group
```python [Python]
from best_sandbox import LinuxSandboxBackend
backend = LinuxSandboxBackend(volume_mode="sync")
```
```ts [TypeScript]
import { LinuxSandboxBackend } from "best-sandbox"
const backend = new LinuxSandboxBackend({ volumeMode: "sync" })
```
```toml [TOML]
[backend]
type = "linux"

[backend.linux]
volume_mode = "sync"
```
:::

在宿主测试 `command -v bwrap`、`command -v bash`，再按所选语言检查 `node --version` 或 `python3 --version` 后，运行[实机探针](../testing#在指定后端运行)。若使用容器或云端模板，检查的是实际运行共享程序的 Linux 环境。

## 如何判断失败层级

- 同步模式也失败时，先检查 Bubblewrap 是否存在、当前用户能否创建所需命名空间、解释器和依赖是否位于可见系统目录。
- 只有启用实时卷后失败时，核对 [FUSE 环境](../volumes/fuse)和卸载工具。直接读取宿主文件接口不会触发挂载。
- 忘记设置工作目录时，脚本从隔离根目录开始。将产物写入 `workspace/`，使用 `/tmp` 仅保留本次进程的临时数据。

## 进程身份与工具依赖

Linux Runner 以 root 启动时，Bubblewrap 在新的用户命名空间内将脚本映射到 UID 和 GID 65534，移除能力。进程看到独立 PID 命名空间的只读 `/proc`、私有 `/tmp` 和选定的只读系统目录。模板中存在的字体及 LibreOffice 配置允许只读访问。仅挂载已授权的输入和工作区，默认不继承宿主环境变量。

CPU、虚拟地址空间、进程数与单文件大小可通过 [ResourceLimits](../api/python/resourcelimits) 限制。进程上限按实际用户计数，特权进程可能豁免。临时目录限额需要 Bubblewrap 支持 `--size`。部署前检查目标版本，宿主或 VM 仍需限制总资源。测试后台进程回收可执行 `uv run --locked pytest -q python/tests/test_history_limits.py`。

## 强制隔离检查

在 Linux x86-64 和 ARM64 上要求 Bubblewrap 支持用户、网络与 PID 命名空间和 `--seccomp`。无论 Runner 由哪种宿主账户启动，脚本的 UID、GID 均为 65534，创建文件使用 077 掩码。脚本不得连接宿主 Unix 套接字，也不能向指定套接字地址发送数据。进程内部使用的 socketpair 和本地监听仍可用。内置命令通过每次执行的私有管道调用宿主。

使用 `uv run --locked pytest -q python/tests/test_linux_isolation.py` 验证身份、私有文件、环境清理、权限、资源限制和命令回调。依赖缺失时启动失败。生产机器仍需独立设置并发和磁盘配额。
