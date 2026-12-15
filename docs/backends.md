# 执行后端

选择后端时，先确定运行位置，再检查是否需要[按需挂载服务卷](./volumes/modes)、脚本命令回调和跨任务复用。`Backend.open` 接收本次授权范围，返回提供 `run`、`close` 和可选 `instanceId` 的句柄。

| 构造器 | 运行位置 | 默认服务卷模式 | 脚本命令回调 |
|---|---|---|---|
| [`MacOSSandboxBackend`](./backend/macos) | macOS Seatbelt | [webdav](./volumes/webdav)，可选 sync 或 fuse | 支持 |
| [`LinuxSandboxBackend`](./backend/linux) | Linux Bubblewrap | fuse，可选 sync | 支持 |
| [`WSLBackend`](./backend/wsl) | Windows 宿主，WSL2 内运行 Bubblewrap | fuse，可选 sync | 支持 |
| [`ProjFSBackend`](./backend/projfs) | 原生 Windows AppContainer | 只读卷默认 projfs，可写卷用 sync，可显式选择全量 sync | 拒绝注册 |
| [`WinFspBackend`](./backend/winfsp) | 原生 Windows AppContainer | fuse，可选 sync | 拒绝注册 |
| [`DockerSandboxBackend`](./backend/docker) | 本地 Docker Engine | sync | 拒绝注册 |
| [`CubeSandboxBackend`](./backend/cube) | Cube VM，E2B 协议 | fuse，可选 sync | 支持 |
| [`E2BSandboxBackend`](./backend/e2b) | E2B 云端模板 | sync，可选 fuse | 支持 |
| [`MicroVMBackend`](./backend/microvm) | 已启动的 Firecracker 或 Cloud Hypervisor Linux VM | sync，可选 fuse | 支持 |
| [`ManagedBackend`](./backend/pool#manager) | 受信 Unix 套接字连接独立管理器 | sync、fuse 或 webdav，须与管理器一致 | 支持 |
| [`AgentEnvBackend`](./backend/agentenv) | kvcache-ai/AgentENV | sync | 拒绝注册 |
| [`CustomBackend`](./backend/custom) | 应用提供 | 由扩展实现决定 | 可声明关闭 |

## 源码保存在哪里

从 [VFS](./volumes/vfs) 中[按文件执行](./concepts/execution#按文件执行)时，源码保留在所挂载的卷里。默认 `/workspace` 是私有内存卷，计算实例销毁后能否再次打开项目，取决于宿主是否复用了这个卷或保存了[工作区快照](./concepts/archive)。

| 后端 | 如何接收执行请求 |
|---|---|
| macOS、Linux | SDK 把请求写入本机 Rust Runner，通过进程隔离提供文件视图 |
| WSL2 | Windows SDK 通过 `wsl.exe` 调用发行版内的 Linux Runner，文件操作经标准输入输出回传 |
| ProjFS | Windows Runner 在临时 NTFS 目录按需提供只读文件，退出后停止投影 |
| WinFsp | Windows Runner 用 AppContainer 执行程序，按需将实时卷挂到临时目录 |
| Docker | 本机 Runner 将同步视图挂入临时容器，容器退出后移除 |
| MicroVM | 通过 SSH 把请求传给来宾 Runner |
| E2B、Cube | 通过云端执行通道把请求传给来宾 Runner |
| AgentENV | CLI 把请求暂存为文件并上传，正常退出时清理来宾临时文件，宿主清理本地副本 |
| CustomBackend | 实现方负责请求传输、隔离和临时文件回收 |

内联脚本由 Runner 写入临时文件作为解释器的标准输入。它不会自动出现在工作区 ZIP 里。临时文件、服务端日志和故障残留的保留策略也应在目标环境核对。需要留存的源码请先用文件 API 显式写入卷。

## 后端怎样接入会话

获得本节各页的 `backend` 对象后，在 `Sandbox.create` 时传入。以下示例只运行一个脚本。若要核对输入卷、文件传递、隔离和资源回收，使用[后端探针](./testing#在指定后端运行)。

::: code-group
```python [Python]
from best_sandbox import Sandbox
box = Sandbox.create(backend=backend)
try:
    async with box.spawn() as s:
        result = await s.python("print(6 * 7)")
        print(result.exit_code, result.stdout, result.stderr)
finally:
    await box.close()
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"
const box = Sandbox.create({ backend })
try {
  const s = await box.spawn()
  try {
    const result = await s.ts("console.log(6 * 7)")
    console.log(result.exitCode, result.stdout, result.stderr)
  } finally { await s.close() }
} finally { await box.close() }
```
:::

## macOS

[Seatbelt 后端](./backend/macos)适合在开发机运行，默认用 [WebDAV](./volumes/webdav) 按需挂载只读服务卷，可写卷保持同步。仅显式选择 `fuse` 时需要 macFUSE。

## Linux

[Bubblewrap 后端](./backend/linux)依赖 Linux 命名空间。服务卷默认使用 FUSE，环境没有挂载能力时可以显式使用同步模式。

## Windows

Windows 默认选择 [WSL2](./backend/wsl)，支持 Linux 命令和宿主回调。使用原生 Windows 解释器时，优先选 [ProjFS](./backend/projfs) 按需读取远端文件。需要实时写入服务卷时选 [WinFsp](./backend/winfsp)。两种原生后端均可显式选择 `sync`，无需安装文件系统组件。Windows 支持仍处于实验阶段，请先完成[实机验证](./testing#windows-validation)。使用镜像时选择 [Docker](./backend/docker)。

## Docker

[Docker 后端](./backend/docker)适合依赖封装在镜像内的任务。每次执行创建临时容器，工作区由 SDK 在命令之间传递。

## Cube 与 E2B

[Cube](./backend/cube) 使用独立的控制面和来宾入口。[E2B](./backend/e2b) 使用官方云端客户端。两者都支持[实例池](./backend/pool)，首次接入建议保留默认的按次释放。

## MicroVM

[MicroVM 后端](./backend/microvm)通过 SSH 使用已配置的 Linux 来宾机。机器的创建、快照和销毁由基础设施管理。

## AgentENV

[AgentENV 后端](./backend/agentenv)通过 CLI 启动和删除任务环境。已有其他环境服务时，可按[自定义后端](./backend/custom)实现执行句柄。

## 安全边界

内置后端只支持脚本禁网策略。生产环境还应独立实施资源配额、任务隔离和凭据管理。参见[隔离边界](./concepts/isolation)及[验证范围](./testing#本版验证范围)。
