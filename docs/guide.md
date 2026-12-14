# 快速接入与核心概念

BestSandbox 给每次任务提供一个独立执行句柄。应用决定开放哪些数据、命令和服务。后端在指定位置运行代码，SDK 在任务结束后释放执行资源。

::: tip 先试用
[浏览器 Playground](./playground) 无需安装依赖。下文的程序会在真实系统隔离环境中运行，适合在本地验证接入。
:::

## 安装

::: warning 选择与文档一致的版本
本文对应两个 SDK 的 `0.2.1`。如果注册表尚未提供这个版本，请使用[本地构建与验证](./testing#从仓库构建)，或从[本地发行包安装](./testing#使用本地发行包)。下面的安装命令会获取各自注册表的最新版本。框架适配需要 `0.2.0` 以上，Cube 需要 `0.2.1` 以上。
:::

| 环境 | 要求 |
|---|---|
| Python | Python 3.11 以上，标准库即可运行本地同步模式 |
| TypeScript | Node.js 22.19 以上，ESM。使用本地后端时需要可执行的 Python 3.11 以上解释器 |
| macOS | 系统提供的 Seatbelt 和 `sandbox-exec`。同步模式不需要 macFUSE |
| Linux | 安装 Bubblewrap 并允许创建所需的命名空间。快速示例使用同步模式 |
| 远程 | 需要提供已配置的来宾环境，参考[后端指南](./backends) |

::: code-group
```bash [Python]
python3 -m venv .venv
source .venv/bin/activate
python -m pip install best-sandbox
```

```bash [TypeScript]
npm install best-sandbox
```
:::

[双端架构与运行协议](./architecture)介绍两端如何各自管理身份、权限、授权回调、执行队列和云服务客户端。两个发行包都携带同一份小型运行时程序。Node.js 端无需安装 Python 版 SDK。基础包不会自动安装云端依赖或下载容器镜像。

使用 Agent 框架时，可直接查看 [LangChain、DeepSeek Harness 与 Pi Agent 接入示例](./harness)。Node 包通过 ESM 的 `.mjs` 入口加载，同时提供 `.d.mts` 类型声明。

## 生成一份报告

下面的程序注册 `job_label` 命令，将三个数字挂载到只读目录。Bash 写入任务编号，Python 读取数字并追加求和结果。打开新会话就会得到新的私有工作区。

::: code-group
<<< ../examples/quickstart.py{python}

<<< ../examples/quickstart.mjs{ts}
:::

预期输出为两行。

```text
report-1
10
```

## 生命周期

| 对象 | 管理的内容 | 生命周期 |
|---|---|---|
| `SandboxIdentity` | 租户、用户、项目和正整数版本。只有用户标识必需，缺省身份随机生成 | 同一授权主体 |
| `Sandbox` | Backend、共享挂载、命令、服务、权限上限与事件接收器 | 应用创建和关闭 |
| `conversationId` | 宿主的会话归属 | 可跨多次执行 |
| `SandboxSession` | 独立的工作区、当前权限和排队中的执行 | 一次 `spawn` 到释放 |
| `executionId` | 应用指定的一轮任务标识 | 当前执行轮次 |
| `sandboxId` | SDK 为本次打开生成的唯一句柄标识 | 每次打开独立 |
| `instanceId` | 后端提供的实例标识。延迟启动时可为空 | 实例存续期间 |
| `callId` | 单次 Bash 或 Python 调用标识 | 同一 Session 内不可重复 |

`create` 只组装受信配置。`spawn` 接受会话私有挂载、动态命令和更严格的权限。默认在首次执行代码时打开后端，通过文件 API 浏览数据或调用服务无需创建 VM。需要提前分配时传 `defer_compute=False` 或 `deferCompute: false`。

Python 用 `async with`，TypeScript 用 `try/finally` 或支持异步资源管理的编译器与运行环境中的 `await using`。全部会话结束后调用 `await box.close()` 释放空闲实例。复用一个 Backend 的多个 Sandbox 应由同一个宿主管理关闭时机。

## 路径和持久化

SDK 的路径始终是 `/workspace/report.txt` 这样的逻辑绝对路径。脚本使用 `workspace/report.txt` 相对路径，能同时兼容 macOS 的动态视图目录和 Linux 的隔离根目录。也可以读取脚本环境中的 `BEST_SANDBOX_WORKSPACE`。

默认工作区是可读写的内存卷。相同的会话编号不会自动恢复文件。需要跨任务保存数据时，将独立目录挂到 `spawn` 的 `/workspace`，或保存 `archive()` 返回的 ZIP 字节。业务授权数据与共享卷不会被放进工作区归档。

::: code-group
```python [Python]
from pathlib import Path
from best_sandbox import DirectoryVolume, Mount, VolumeCapabilities

folder = Path("reports").resolve()
folder.mkdir(exist_ok=True)
volume = DirectoryVolume(folder, capabilities=VolumeCapabilities.read_write())
async with box.spawn("sales", mounts=[Mount("/workspace", volume)]) as session:
    await session.write_file("/workspace/summary.txt", "10")
    Path("report.zip").write_bytes(await session.archive())
```
```ts [TypeScript]
import { mkdir, writeFile } from "node:fs/promises"
import { DirectoryVolume, Mount, VolumeCapabilities } from "best-sandbox"

await mkdir("reports", { recursive: true })
const volume = new DirectoryVolume("reports", {
  capabilities: VolumeCapabilities.readWrite()
})
const s = await box.spawn({
  conversationId: "sales", mounts: [new Mount("/workspace", volume)]
})
try {
  await s.writeFile("/workspace/summary.txt", "10")
  await writeFile("report.zip", await s.archive())
} finally {
  await s.close()
}
```
:::

`session.scope.storage` 提供 `root`、`shared`、`conversation`、`workspace` 和 `snapshots` 等逻辑键。身份采用相同的编码和 SHA-256 计算，两端可以指向同一个存储前缀。宿主负责决定真实存储位置、认证和快照恢复。不要把租户传来的路径直接作为挂载目录。

## API 速查

| Python | TypeScript | 语义 |
|---|---|---|
| `bash` / `python` | `bash` / `python` | 执行源码，默认超时 30 秒，输出上限 1 MiB |
| `listdir` | `listDir` | 列举可见子项，目录名以斜线结尾 |
| `read_file` / `write_file` | `readFile` / `writeFile` | UTF-8 文本。可选 `exclusive` 禁止覆盖 |
| `download` / `upload` | `download` / `upload` | 字节传输 |
| `mkdir` / `remove` / `rename` | 同名 | 创建、移除、同卷重命名 |
| `call` | `call` | 受信宿主服务 |
| `archive` | `archive` | 返回工作区 ZIP |
| `inspect` / `cancel` | 同名 | 查询状态、按调用 ID 取消 |
| `box.list` / `box.get` | 同名 | 查看当前对象的活动句柄 |

同一 Session 内的脚本按队列串行执行。不同 Session 可以并发。`stdout`、`stderr`、`exit_code` / `exitCode`、`timed_out` / `timedOut` 和调用标识构成结果。非零退出时检查错误输出。超时按退出码 124 表示。配置、权限、传输或回写错误会抛出异常。取消不会自动重放命令。

## 从早期版本升级

Python 的 `Workspace` 与 `temporary_workspace()` 继续用于受信代码的临时目录管理。原进程保留全部系统权限。执行不受信任的输入前，请阅读[隔离边界](./backends#安全边界)。
