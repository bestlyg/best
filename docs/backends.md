---
pageClass: backend-guide
---

# 执行后端

同一段脚本可以在本机、容器或远端虚拟机里运行。选型时先看**脚本在哪里执行、文件何时传输、谁负责释放资源**。例如，报表脚本从一千份远端文件里只读两份，按需读取能减少无用传输。如果脚本还要调用宿主的 `quote` 命令，就得同时检查[命令回调支持](#capabilities)。

不指定后端时，两个 SDK 都按**宿主系统**选择本地后端。macOS 用 Seatbelt，Linux 用 Bubblewrap，Windows 用 WSL2。SDK 运行在 WSL2 内时走 Linux 后端。Python 的 `local_backend()` 和 TypeScript 的 `localBackend()` 也遵循这条规则。

## 各后端的优劣 {#comparison}

### 本机与容器

<div class="choice-table">

| 后端 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [macOS](./backend/macos) | 直接使用本机工具，系统自带 WebDAV 可按需读取只读服务卷 | 与宿主共享内核。可写卷需暂存，系统可能预读文件 |
| [Linux](./backend/linux) | 无需为每次任务创建容器。支持 FUSE 实时读写和命令回调 | 与宿主共享内核。依赖命名空间，实时卷还需 FUSE 设备和库 |
| [WSL2](./backend/wsl) | Windows 应用可使用 Linux 工具、路径和命令回调 | 要维护发行版及 Linux Runner，首次启动有额外等待 |
| [ProjFS](./backend/projfs) | Windows 原生解释器可按需读取只读输入，无需第三方驱动 | 需要系统可选组件和 NTFS。不能实时写入服务卷或调用宿主命令 |
| [WinFsp](./backend/winfsp) | Windows 原生进程可实时读写已授权的服务卷 | 实时模式需安装驱动。已提交的写入可能在脚本失败后保留，不支持命令回调 |
| [Docker](./backend/docker) | 在镜像中固定解释器和依赖，每条脚本从新容器启动 | 每次都需启动容器并准备同步卷，不支持按需挂载和命令回调 |

</div>

Windows 后端仍处于实验阶段。需要原生程序时，先看只读投影是否足够，再决定是否引入 WinFsp。需要脚本调用宿主命令时，选择 WSL2。部署前请在[目标 Windows 环境验证](./testing#windows-validation)。

### 远程执行

这四种后端在打开执行句柄时都会[检查并按需上传 Linux Runner](./concepts/protocol#guest-setup)。云平台仍需指定模板。预装匹配版本可以节省首次传输时间，部署方负责提供解释器和系统依赖。

<div class="choice-table">

| 后端 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [Cube](./backend/cube) | 适合已有私有来宾入口的部署。默认用 FUSE 读取服务卷，可复用空闲 VM | 需同时配置控制面、来宾认证和模板。频繁小块读取会增加远程往返 |
| [E2B](./backend/e2b) | 用已有模板按需分配和释放云实例，默认同步模式无需挂载设备 | 受实例配额、启动等待和费用影响。同步卷会传输全部可见输入 |
| [MicroVM](./backend/microvm) | 用 SSH 连接预先部署的 Linux VM，沿用自己的镜像、网络和调度 | 需自行维护机器、容量和密钥。关闭会话不会销毁 VM |
| [AgentENV](./backend/agentenv) | 复用已有 CLI 和模板，SDK 负责申请、等待就绪和请求删除 | 每条脚本都要上传执行请求。缺少双向通道，不支持 FUSE、增量工作区和命令回调 |

</div>

选择远端执行时，先确认代码和授权文件能否传到目标环境。VM 能把执行环境与应用主机分开，但同一台 VM 上的任务仍会竞争资源。冷启动、文件传输和脚本本身的耗时应分别测量。

### 多进程与自定义平台

<div class="choice-table">

| 后端 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [独立管理器](./backend/pool) | 多个 Python 和 Node 进程共用实例配额，集中管理凭据、续期和回收 | 要运行独立管理器并保护 Unix 套接字。隔离能力取决于底层后端 |
| [自定义后端](./backend/custom) | 接入现有调度器，保留 SDK 的会话、卷和调用方式 | 平台接入方需要自行实现并验证隔离、通信、取消、超时与清理 |

</div>

只有一个进程需要复用云实例时，先用 [Cube 或 E2B 的内置实例池](./backend/pool#单进程后端参数)。多个进程需要遵守同一个容量上限时，再接入[独立管理器](./backend/pool#manager)。

## 服务卷与命令回调 {#capabilities}

下面的[挂载模式](./volumes/modes)适用于服务卷。`DirectoryVolume` 使用同步视图，`/workspace` 单独选择[同步或增量传输](./concepts/workspace#传输与提交)。脚本侧 [Command](./plugins/command) 需要双向通道，宿主侧 [Service](./plugins/service) 可独立使用。

<div class="backend-modes">

| 构造器 | 服务卷模式 | 命令回调 |
|---|---|---|
| [`MacOSSandboxBackend`](./backend/macos) | 默认 `webdav`，可选 `sync` 或只读 `fuse` | 支持 |
| [`LinuxSandboxBackend`](./backend/linux) | 默认 `fuse`，可选 `sync` | 支持 |
| [`WSLBackend`](./backend/wsl) | 默认 `fuse`，可选 `sync` | 支持 |
| [`ProjFSBackend`](./backend/projfs) | 默认 `projfs`，可选 `sync` | 不支持 |
| [`WinFspBackend`](./backend/winfsp) | 默认 `fuse`，可选 `sync` | 不支持 |
| [`DockerSandboxBackend`](./backend/docker) | 仅 `sync` | 不支持 |
| [`CubeSandboxBackend`](./backend/cube) | 默认 `fuse`，可选 `sync` | 支持 |
| [`E2BSandboxBackend`](./backend/e2b) | 默认 `sync`，可选 `fuse` | 支持 |
| [`MicroVMBackend`](./backend/microvm) | 默认 `sync`，可选 `fuse` | 支持 |
| [`AgentEnvBackend`](./backend/agentenv) | 仅 `sync` | 不支持 |
| [`ManagedBackend`](./backend/pool#manager) | 默认 `sync`，可选 `fuse` 或 `webdav`，须与管理器一致 | 支持 |
| [`CustomBackend`](./backend/custom) | 默认 `sync` | 由实现决定 |

</div>

- **只用到少量输入文件**时，可选按需读取。WebDAV 和 ProjFS 要求服务卷可读、可列举且没有有效写权限，可写卷走同步。检查源站实际收到的请求，目录查询和系统预读也可能产生开销。
- **输入小且会全部读取**时，[同步模式](./volumes/sync)可避免脚本反复等待远端回调。先核对文件数和总字节数是否在限额内。
- **需要在脚本失败后保留原文件**时，优先把结果写进私有工作区，使用默认的成功提交策略。可写 [FUSE](./volumes/fuse) 卷可能提前提交，脚本失败不会撤销已有写入。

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
| 独立管理器 | 客户端通过受信 Unix 套接字传给管理器，再由管理器使用底层后端投递 |
| 自定义后端 | 实现方负责请求传输、隔离和临时文件回收 |

内联代码随请求传入 Runner，默认通过标准输入交给解释器。另传 `stdin` 时，代码改由解释器参数传入。内联代码不会自动出现在工作区 ZIP 里。临时文件、服务端日志和故障残留的保留策略也应在目标环境核对。需要留存的源码请先用文件 API 显式写入卷。

## 后端怎样接入会话

在 `Sandbox.create` 时传入所选的 `backend`。SDK 调用 `Backend.open` 传递授权范围，获得提供 `run`、`close` 和可选 `instanceId` 的句柄。以下示例只运行一个脚本。若要核对输入卷、文件传递、隔离和资源回收，使用[后端探针](./testing#在指定后端运行)。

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

## 如何比较两种候选方案

以读取 `assets/report.csv`、生成 `workspace/summary.txt` 为例。让两个后端运行同一份脚本，使用相同的输入卷、权限和输出限制。

1. **启动等待**　分别记录新会话的首次执行和同一会话内第二次执行的耗时。若开启了[实例复用](./backend/pool)，再比较新会话复用空闲实例的情况。
2. **文件开销**　先只读一份报告，再遍历整个目录。对 HTTP 卷核对源站请求次数与响应字节。对增量工作区查看 [`workspace.transfer`](./plugins/events) 事件，两者统计的是不同的数据。
3. **失败后的状态**　让脚本写入报告后以非零状态退出。检查工作区、实时卷和宿主回调各自留下哪些结果，再关闭会话，核对挂载和实例是否按预期释放。

## 安全边界

内置后端只支持脚本禁网策略。生产环境还应独立实施资源配额、任务隔离和凭据管理。参见[隔离边界](./concepts/isolation)及[验证范围](./testing#本版验证范围)。
