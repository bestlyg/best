# 快速接入与核心概念

用一次小任务验证沙箱是否可用。应用把三条数据挂到只读目录，Bash 写入任务编号，再用 Python 或 TypeScript 把合计值写进同一个工作区。完整示例不需要模型密钥。

::: tip 直接试用
[打开 Playground](./playground) 可以在浏览器中体验工作区切换和只读策略。下方程序会在本机执行 Bash 和所选 SDK 的默认脚本语言。
:::

## 安装

本文介绍 `0.3.0` 的接口。Python 使用 [uv](https://docs.astral.sh/uv/getting-started/installation/)，TypeScript 使用 [pnpm](https://pnpm.io/installation)。在自己的项目里选择对应语言安装。已有 `pyproject.toml` 或 `package.json` 时，跳过对应的初始化命令。

| 环境 | 要求 |
|---|---|
| Python | Python 3.11 以上，安装平台 wheel 后同步模式无需额外的 Python 包 |
| TypeScript | Node.js 22.19 以上，ESM。本地 0.3.0 包的默认入口无需 Python |
| macOS | 系统提供的 Seatbelt 和 `sandbox-exec`。默认通过系统自带的 [WebDAV](./volumes/webdav) 读取只读服务卷，无需 macFUSE |
| Linux | 安装 Bubblewrap 并允许创建所需的命名空间。快速示例使用同步模式 |
| Windows | 默认使用 [WSL2](./backend/wsl)。快速示例依赖 Command。原生程序可选 [ProjFS](./backend/projfs) 按需读取或 [WinFsp](./backend/winfsp) 实时读写。Windows 支持处于实验阶段 |
| 远程 | 需要提供已配置的来宾环境，参考[后端指南](./backends) |

以下命令安装已发布的 `0.2.1`，该版仍使用 Python Runner。本页示例使用 `0.3.0` 的新接口，请从源码运行或[安装本地构建包](./release#使用本地发行包)。已有项目请先查看[迁移步骤](./concepts/storage#migration)。

::: code-group
```bash [Python · uv]
uv init --bare --python 3.12
uv add 'best-sandbox==0.2.1'
```

```bash [TypeScript · pnpm]
pnpm init --bare
pnpm add best-sandbox@0.2.1
```
:::

uv 自动管理项目虚拟环境和 `uv.lock`，可直接使用 `uv run` 执行。pnpm 将依赖写入 `package.json` 和 `pnpm-lock.yaml`。下载源码后开发 SDK 时，使用[仓库工作区安装步骤](./testing#从仓库构建)。

Node 的 SDK 是原生 ESM，随包提供 `.mjs` 和 `.d.mts`。0.3.0 使用独立 Rust Runner。两个 SDK 从源码构建时都需要 Rust 1.83 以上和 Cargo，安装预编译包时无需 Rust。参见[双端架构](./architecture)。

## 生成一份报告

使用源码时，直接进入对应的示例目录即可启动。每个示例有自己的依赖清单，使用仓库内的 SDK。以下两组命令分别从仓库根目录开始。

::: code-group
```sh [Python]
cd examples/quickstart-py
uv run --locked main.py
```

```sh [TypeScript]
cd examples/quickstart-ts
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```
:::

在已经安装 SDK 的外部项目里，也可以将下方代码保存为 `quickstart.py` 或 `quickstart.mts`，执行 `uv run quickstart.py` 或 `pnpm exec node quickstart.mts`。

::: code-group
<<< ../examples/quickstart-py/main.py{python}

<<< ../examples/quickstart-ts/main.ts{ts}
:::

预期输出为两行。

```text
report-1
10
```

第一行来自宿主提供的 [Command](./plugins/command)，第二行来自脚本读取[内存卷](./volumes/memory)后的计算结果。看不到输出时先检查脚本的 `stderr`，再核对[后端环境](./backends)。

## 生命周期

1. [Sandbox](./concepts/sandbox) 定义哪些能力可以共享，并绑定一个[隔离键](./concepts/identity)，省略时自动生成。
2. [Session](./concepts/session) 对应一次 `spawn`，包含独立工作区。[Scope](./concepts/scope) 将隔离键、逻辑会话编号和执行编号传入受信回调。
3. 首次[执行](./concepts/execution)按需打开后端。相同会话里的脚本串行运行，文件可以传给下一次调用。
4. 导出必要结果，等待工具调用完成并关闭会话，最后关闭 Sandbox。

进入[深入使用](./advanced)，可以按任务查找概念、复制最小会话模板，或查看如何[取消一次调用](./concepts/cancellation)。

## 路径和持久化

宿主调用 `read_file("/workspace/report.txt")` 或 `readFile("/workspace/report.txt")`。脚本从当前目录读取 `workspace/report.txt`。会话关闭后，默认工作区随之释放。

| 希望实现 | 下一步 |
|---|---|
| 把文件路径和任务参数传给脚本 | [环境变量](./concepts/environment) |
| 执行已有项目中的入口文件 | [按文件执行](./concepts/execution#按文件执行) |
| 切换后端后继续编辑项目 | [VFS 挂载](./volumes/vfs) 与 [工作区快照](./concepts/archive) |
| 读取 S3 等对象存储 | [OpenDALVolume](./volumes/opendal) |
| 下载单个文件 | [文件操作](./concepts/files) |
| 打包本次任务产物 | [工作区归档](./concepts/archive) |
| 在后续会话继续编辑 | [替换工作区](./concepts/workspace)和[目录卷](./volumes/directory) |
| 按隔离键和逻辑会话组织外部存储 | [存储键](./concepts/storage) |

## API 速查

按语言查看 [TypeScript API](./api/typescript) 或 [Python API](./api/python)。两页都列出导入路径、声明、源码注释和成员类型，可以从索引直接跳到目标符号。

| Python | TypeScript | 语义 |
|---|---|---|
| `bash` / `python` | `bash` / [`ts`](./concepts/execution#typescript) | 默认脚本入口，超时 30 秒，输出上限 1 MiB |
| `ts` / `js` | `python` / `js` | 在 [`runtimes`](./configuration#脚本运行时) 中显式启用。两端都可按需选择 [JavaScript](./concepts/execution#javascript) |
| `bind_runtime` | `bindRuntime` | 为[已有工具](./harness)绑定执行函数，固定语言和预算 |
| `run` | `run` | 按名称选择当前会话已启用的入口 |
| `listdir` | `listDir` | 列举可见子项，目录名以斜线结尾 |
| `read_file` / `write_file` | `readFile` / `writeFile` | UTF-8 文本。可选 `exclusive` 禁止覆盖 |
| `download` / `upload` | `download` / `upload` | 字节传输 |
| `mkdir` / `remove` / `rename` | 同名 | 创建、移除、同卷重命名 |
| `call` | `call` | 受信宿主服务 |
| `archive` | `archive` | 返回工作区 ZIP |
| `inspect` / `cancel` | 同名 | 查询状态、按调用 ID 取消 |
| `box.list` / `box.get` | 同名 | 查看当前对象的活动句柄 |

## 从早期版本升级

从 0.2.1 升级时，将宿主定义的稳定字符串传给 `identity`，将逻辑会话编号传给 `session_id` / `sessionId`。依赖存储路径的应用需先完成[旧存储迁移](./concepts/storage#migration)。

Node 项目如果已有 `s.python(...)` 调用，创建 Sandbox 时可传 `{ runtimes: ["bash", "python"] }` 保留这两个脚本入口。使用远程 Linux 模板时，先[安装同版本 Runner](./concepts/protocol#构建和自检)。

Python 的 `Workspace` 与 `temporary_workspace()` 继续用于受信代码的临时目录管理。原进程保留全部系统权限。执行不受信任的输入前，请阅读[隔离边界](./backends#安全边界)。

## 接入现有 Agent

已使用 [LangChain](./agents/langchain)、[DeepSeek Harness](./agents/dsh) 或 [Pi Agent](./agents/piagent) 时，保留现有工具，在处理函数中调用[绑定到会话的执行函数](./harness)。框架依赖由应用自行管理。
