# 验证与发布

## 从仓库构建

仓库根目录同时管理两个工作区。使用 [uv](https://docs.astral.sh/uv/getting-started/installation/) 和 [pnpm](https://pnpm.io/installation)。从源码构建还需要 Rust 1.83 以上和 Cargo。开发环境默认 Python 3.12，CI 使用 Node.js 24，pnpm 版本见根目录 `package.json` 的 `packageManager` 字段。

```sh
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
cargo test --locked --manifest-path runtime/Cargo.toml
uv run --locked pytest -q
pnpm run test
pnpm run examples
```

- `uv sync --locked` 按 `uv.lock` 建立根目录的 `.venv`。默认开发组包含本地 Python SDK、云端客户端、OpenDAL 和测试依赖。各示例独立声明框架依赖。通过 `uv run` 运行命令，无需手动激活环境。
- `pnpm install --frozen-lockfile --ignore-scripts` 使用 `pnpm-lock.yaml` 安装根项目和 `typescript/`，示例通过 `workspace:*` 引用本地 SDK。先执行 `pnpm run build`，为跨语言集成测试生成 TypeScript 产物。
- `uv run --locked pytest -q` 同时运行 Python 单元测试和跨语言集成测试。只跑其中一组时，在命令末尾加上 `python/tests` 或 `integration`。
- 修改 Python SDK 的依赖时，使用 `uv add --package best-sandbox 包名`。修改 TypeScript SDK 时，使用 `pnpm --filter best-sandbox add 包名`。提交对应清单及锁文件。

`pnpm run examples` 逐个进入 `examples/` 下的应用目录，从各自的入口启动，核对输出并运行 TypeScript 严格类型检查。Python 验证使用隔离环境，只安装该项目声明的依赖。

命令测试共用 `contracts/command.json`。每一行依次给出 Bash 命令、退出码、标准输出和标准错误。运行 `uv run --locked pytest -q python/tests/test_command.py` 和 `pnpm run build && node --test typescript/test/command.test.mjs` 可单独比对两端解析和校验行为。

共享 Runner 的 Rust 入口在 `runtime/src/main.rs`。两个 SDK 都调用 Cargo 编译它。只改 Rust 源码时，先运行 `pnpm run build` 更新两端本地二进制。仅开发 Python 时也可以运行 `cargo build --release --locked --manifest-path runtime/Cargo.toml`。Python wheel 带本机二进制，sdist 包含 Rust 源码，Node 包按系统与 CPU 架构查找二进制。两个 SDK 共享 `contracts` 下的身份样本、配置和测试协议。

## 单独启动示例

每个 `-py` 目录都有 `pyproject.toml` 和 `main.py`，每个 `-ts` 目录都有 `package.json`、`tsconfig.json` 和 `main.ts`。两类项目分别共用 uv 与 pnpm 工作区的锁文件，引用仓库里的 SDK。请保留整个源码目录。无需提前构建 SDK。

下面以[三语言示例](./concepts/execution#让三种语言共享文件)为例，两组命令分别从仓库根目录开始，预期输出 `30`。

::: code-group
```sh [Python]
cd examples/javascript-py
uv run --locked python main.py
```

```sh [TypeScript]
cd examples/javascript-ts
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
pnpm run typecheck
```
:::

| 内容 | Python 目录 | TypeScript 目录 |
|---|---|---|
| [快速接入](./guide) | `quickstart-py` | `quickstart-ts` |
| [命令参数与结果校验](./plugins/command) | `typed-command-py` | `typed-command-ts` |
| [环境变量](./concepts/environment) | `environment-py` | `environment-ts` |
| [执行 JavaScript](./concepts/execution#让三种语言共享文件) | `javascript-py` | `javascript-ts` |
| [日志和指标](./plugins/plugin) | `plugins-py` | `plugins-ts` |
| [RxPY 和 RxJS](./plugins/reactive) | `reactive-py` | `reactive-ts` |
| [后端探针](#在指定后端运行) | `probe-py` | `probe-ts` |
| [LangChain 工具](./agents/langchain) | `langchain-tools-py` | `langchain-tools-ts` |
| [LangChain 中间件](./agents/langchain) | `langchain-middleware-py` | `langchain-middleware-ts` |
| [DeepSeek Harness](./agents/dsh) | `dsh-py` | `dsh-ts` |
| [DSH 调用 Python](./agents/dsh) | 由调用端启动执行进程 | `dsh-python-ts` |
| [Pi Agent](./agents/piagent) | `piagent-py` | `piagent-ts` |

TypeScript 示例首次安装依赖后，后续可直接运行 `pnpm start`。使用本地 TypeScript SDK 的项目会在启动前自动编译。`dsh-python-ts` 会用 uv 启动同仓库的 `dsh-py` 执行进程。

## 执行矩阵

| 后端 | 默认测试 | 可选实机验证 |
|---|---|---|
| macOS | 运行原生命令、WebDAV 只读挂载、拒绝读取、版本冲突和超时 | 开启 macFUSE 5 |
| Linux | Linux 上运行 Bubblewrap 同步模式 | 开启 FUSE |
| WSL2 | 校验启动参数、双向回调和平台限制 | Windows 上配置 WSL2 和 Linux Runner |
| ProjFS | 校验卷选择、只读回调、名称及分块范围 | Windows 启用 Client-ProjFS 并配置解释器 |
| WinFsp | 校验配置、路径、协议和拒绝宿主命令 | Windows 上安装 WinFsp 并配置解释器 |
| Docker | 默认跳过 | 本地守护程序与预装镜像 |
| E2B / Cube | 官方 SDK 连接本地 REST 和 Connect RPC 服务，检查身份、授权头、回调和释放。独立测试验证实例池 | 真实模板与凭据 |
| MicroVM | 本地替代 SSH 传输，在 Linux 上执行本机 Rust Runner | 已配置的 SSH 主机别名 |
| AgentENV | 本地模拟 CLI 在 Linux 上执行上传、解释器调用与清理 | 已认证的 aenv CLI 与模板 |
| Custom | 注入应用端后端、取消执行、观测与关闭 | 应用自行加入契约测试 |

使用下列环境变量打开 Docker 与 FUSE 实机测试。未具备条件时仅启用可用的目标。测试程序不会自动修改系统权限。

```sh
docker pull python:3.12-slim
uv sync --locked
export BEST_TEST_DOCKER=1
export BEST_TEST_FUSE=1
uv run --locked pytest -q python/tests
pnpm run test
```

JavaScript 容器测试独立开启。只有在 `BEST_TEST_NODE_IMAGE` 中指定已经预装 Node.js 的本地镜像名称时才会运行，测试不会拉取或构建镜像。测试检查 Node.js 进程能否读取注入的变量，并把文件写回工作区。

## macOS WebDAV 实机验证 {#macos-webdav}

在 macOS 上从仓库根目录运行，测试使用本地 HTTP 服务和虚构数据，无需开启 macFUSE。测试覆盖按需读取、拒绝写入、未授权请求、工作区回写、取消和超时清理。

```sh
pnpm run build
uv run --locked python -m pytest -q python/tests/test_webdav.py
node --test typescript/test/webdav.test.mjs
```

可将 `contracts/macos.toml` 作为后端探针参数显式测试 WebDAV。切换 `sync` 无需安装扩展。另行验证 FUSE 时需安装 macFUSE 5。

## Windows 实机验证 {#windows-validation}

在 Windows 主机上先按 [WSL2](./backend/wsl)、[ProjFS](./backend/projfs) 或 [WinFsp](./backend/winfsp) 准备环境。以下命令从仓库根目录启动，使用 PowerShell。按环境选择一个开关。不要用 Windows 宿主的 `BEST_TEST_FUSE` 代替这些专用开关。

```powershell
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
$env:BEST_TEST_PROJFS = "1"
# 另两个后端分别使用 BEST_TEST_WSL 和 BEST_TEST_WINFSP
uv run --locked pytest -q -rs python/tests/test_windows.py python/tests/test_webdav.py
node --test typescript/test/windows.test.mjs typescript/test/webdav.test.mjs
```

ProjFS 与 macOS WebDAV 共用本地 HTTP 源站测试。检查嵌套目录、中文文件名、只读保护、凭据、未访问文件的 GET 次数和按文件执行。WSL2 测试使用系统默认发行版。Python 检查实时卷读写、只读保护、同步回写、失败时保留原工作区，以及 WSL2 的命令回调或原生 AppContainer 的私有文件隔离。Node 从工作区启动 TypeScript 文件并校验读写和失败后保留的文件。确认目标后端的测试实际运行，不能将跳过记为通过。切换后端前可用 `Remove-Item Env:BEST_TEST_PROJFS` 清除前一个开关。

探针还会跨两条命令检查工作区，原生模式需要额外安装 Git for Windows。把文件名换成 `winfsp.toml` 或 `wsl.toml` 可测试其他 Windows 后端。

```powershell
uv run --locked --project examples/probe-py python examples/probe-py/main.py contracts/projfs.toml
pnpm --dir examples/probe-ts start ../../contracts/projfs.toml
```

预期输出 `projfs ok`、`winfsp ok` 或 `wsl ok`。对比 `sync` 和按需挂载时，请使用独立的 TOML 文件，保留仓库里的实时挂载测试配置。

## 本地验证远程协议

`integration/` 通过同一组测试驱动 Python 和 Node 客户端。先运行 `pnpm run build` 并安装上方列出的 Python 扩展。这些测试均无需真实云端凭据或模板。

| 测试 | 运行环境 | 验收内容 |
|---|---|---|
| `test_llms.py` | macOS 或 Linux | 从 [AI 纯文本指南](/llms.txt) 提取两个最小程序和两个宿主命令示例，分别执行并核对输出 |
| `test_portable_vfs.py` | macOS 或 Linux | Python 保存 ZIP，Node 恢复并运行项目，Python 再读回结果。两端通过 OpenDAL 访问本地模拟的 S3 条件读写接口 |
| `test_storage.py` | macOS 或 Linux | 两端对相同的隔离键、版本和任务编号生成完全一致的存储路径 |
| `test_cloud.py` | macOS 或 Linux | 两端通过官方客户端连接本地服务，覆盖预装、分块上传、缺依赖回收和 Cube 认证、超时与取消 |
| `test_guests.py` | 安装 Bubblewrap 的 Linux | SSH 和 AgentENV 替身执行真实 Linux Runner，覆盖预装、版本不匹配、上传校验和缓存重建 |

云端协议测试使用官方 E2B 客户端和只监听本机的测试服务。控制面处理创建、续期和删除请求。来宾端模拟进程 RPC，将一条命令回调拆成两段输出，再检查 SDK 是否回传宿主执行结果。测试会检查创建实例时已禁用互联网出站，Cube 还必须关闭公开入站。控制密钥只允许出现在控制面。Cube 请求必须同时携带实例路由信息、来宾认证和流量令牌。实例分配成功却没有收到流量令牌时，测试要求 SDK 跳过执行并释放实例。

Linux 来宾测试替换 SSH 和 AgentENV 的传输命令。测试将本机编译的 Runner 加入来宾 PATH，再由它启动 Bubblewrap，执行 Bash、Python 或 TypeScript。测试验证工作区写回、新会话隔离和上传临时文件清理。AgentENV 测试让首次就绪检查返回失败，随后检查上传与执行次数。单元测试另行覆盖等候就绪期间的取消和实例删除。这组模拟测试无法验证远程登录、服务配额和 VM 调度。

## 目录遍历与实时卷限额

`uv run --locked pytest -q python/tests/test_volume_metadata.py python/tests/test_resources.py` 和 `node --test typescript/test/volume-metadata.test.mjs typescript/test/resources.test.mjs` 覆盖配置传递、目录分页、缓存淘汰、条件读取和多个会话的共享限制。先执行 `pnpm run build` 更新本地 Runner 和 Node SDK。

在已配置 FUSE 的 macOS 或 Linux 上执行 `BEST_TEST_FUSE=1 uv run --locked pytest -q python/tests/test_volume_metadata.py -k real_glob`。真实挂载测试使用每页 2 项的配置，逐项核对 `ls -d */*/` 和 `find . -maxdepth 2` 的结果。每条命令应只向提供方列举根目录和 3 个子目录。操作系统回调次数可能不同。

## 在指定后端运行

编辑独立的 TOML 文件，参考[配置示例](./configuration)。探针使用调用方指定的真实计算环境。云端调用会产生资源费用，请先确认模板和配额。

```sh
(cd examples/probe-py && uv run --locked python main.py ../../contracts/base.toml)
(cd examples/probe-ts && pnpm start ../../contracts/base.toml)
```

省略配置路径时，两个项目都会读取各自的 `sandbox.toml`，macOS 使用默认的 WebDAV 读取输入卷，Linux 和 WSL2 使用同步模式。传入的相对路径以命令运行目录为准。预期在默认主机输出 `macos ok`、`linux ok` 或 `wsl ok`。探针从输入卷读取数字，Python 端执行 Bash 和 Python，Node 端执行 Bash 和 TypeScript，并校验跨命令计算结果。使用真实远程配置时，需要看到相应后端名称并确认实例已回收。协议测试不证明远程环境可用。

### 核对云端实例复用

在私有 Cube 或 E2B 配置中设置 `idle_seconds = 30` 和 `max_instances = 1`，选择模板支持的 `volume_mode`。保持脚本命令回调可用。传入受信配置文件，避免提交密钥或内部地址。

```sh
(cd examples/probe-py && uv run --locked python main.py /path/to/cloud.toml --reuse)
(cd examples/probe-ts && pnpm start /path/to/cloud.toml --reuse)
```

以 Cube 为例，成功时两条命令分别输出 `cube reuse ok`。探针先在第一个会话写入文件并完成计算，然后切换会话，验证实例 ID 相同、新来宾工作区中不存在旧文件，并且宿主回调读取到了第二次执行的 ID。两次会话都会显式关闭，随后关闭 Backend。请通过控制面独立核对实例是否销毁。若服务端未返回流量令牌，请核对模板和私有入口配置，保留来宾认证与 TLS 校验。

### 复测增量传输与跨进程租约

先从仓库根目录构建。下列测试使用临时工作区和私有套接字。最后一条命令只在测试环境临时安装 WebSocket 客户端和服务端。

```sh
pnpm run build
uv run --locked pytest -q python/tests/test_incremental.py python/tests/test_history_limits.py
uv run --locked pytest -q python/tests/test_resources.py python/tests/test_script_io.py
uv run --locked pytest -q python/tests/test_manager.py integration/test_managed.py
uv run --locked --with 'websockets>=15' python -m pytest -q integration/test_relay.py
```

- 同一会话连续执行三次，对 9 MiB 输入统计 `workspace.transfer`。应得到 9 MiB、0、0。再加入 24 MiB 和 64 MiB 文件，每次只传新增文件。将文件换成超过预算的版本时，执行前拒绝整次请求，原文件保持不变。
- 对比 `success`、`completed` 和 `manual`。检查正常退出、非零退出、完整超时终态、输出超限、主动取消和断开连接后的文件内容。检查写入前版本，避免覆盖宿主后续修改。
- 两个进程共享容量上限 1、租约上限 2。相同身份并发操作同名文件时结果独立，额外租约应被拒绝。回环代理测试检查未授权连接、9 MiB 双向传输、命令回调、取消和撤销。退出后查看管理器状态，并用云控制面独立核对归属。

### 本版验证范围

| 环境 | 已核对内容 |
|---|---|
| macOS | 两端 SDK、WebDAV、跨语言历史快照、独立管理器和回环 WebSocket 传输 |
| Linux | 非 root 宿主的 Bubblewrap、FUSE、资源限制和取消后后台进程清理 |
| Cube | 临时 Linux VM 上的 FUSE、降权、同实例并发、命令文件交接、Python 与 Node 跨进程调用、闲置释放和重启对账 |
| E2B 公有云 | 使用官方 SDK 连接本机协议服务。未向公有云申请实例 |
| Windows | [Windows CI](https://github.com/bestlyg/best-sandbox/actions/runs/49603051790) 已实测 AppContainer 与 ProjFS，包括 HTTP 只读卷、Node 文件入口和执行后清理。WinFsp 和 WSL2 的真实挂载仍需单独验证 |
| Docker、MicroVM、AgentENV | 需要在目标环境复测镜像、虚拟机和服务生命周期 |

Cube 文件链路测试使用合成输入。将一个带有 9 MiB 随机附件的工作簿、一页 PDF、20 MiB 二进制文件和 300 个未选条目映射到同一 HTTP 卷。用 openpyxl 只读打开工作簿，pypdfium2 读取 PDF，再随机读取二进制文件的两个区间。一次测试用时 4.18 秒，源站 5 次 GET 合计 792,714 字节，其中工作簿 267,081 字节，未选条目无正文请求。额外使用 LibreOffice 将文本转成 PDF 并校验页数。计时包含来宾执行和回调，实际下载量取决于文件布局、读取方式和预读策略。

当时的真实测试实例临时安装了匹配的 Runner、Bubblewrap 和 libfuse 2。验证[自动部署](./concepts/protocol#guest-setup)时，选用已提供系统依赖但未安装 Runner 的实例，确认首次上传、第二次复用缓存和最终回收。企业身份、业务资源授权和生产代理路由由应用单独验收。

## 构建文档与发行包

[构建与发布](./release)列出了从干净工作区打包、核对运行时和本地安装的步骤。

### 离线文档和 Playground

按[离线启动说明](./release#离线文档和-playground)运行文档 ZIP，可在断网时搜索和使用 Playground。

### 使用本地发行包

在仓库外[安装 wheel 与 npm 压缩包](./release#使用本地发行包)，再运行快速示例，避免工作区依赖遮蔽打包问题。

### 手动发布

验证通过后，可按[手动发布说明](./release#手动发布)分别发布两个 SDK。仅更新文档时无需发布 SDK。

## 大摘要与文件交付

用 `uv run --locked pytest -q python/tests/test_script_io.py` 和 `node --test typescript/test/script-io.test.mjs` 复测。先校验 84,292 字节摘要和 83,215 字节文件，再同时交付各 1,000,000 字节的标准输出与标准错误和 8 MiB 文件。同一条 Shell 必须能立即核对文件大小，两路文本中任一路超出预算 1 字节都必须保留原文件。两个 SDK 已在 macOS、Linux 和临时 Cube 实例上验证该场景。

## 隔离与就绪回归

执行 `uv run --locked pytest -q integration/test_cloud.py`，两个 SDK 均覆盖数据面先后返回 502、503、204，拒绝认证、缺少流量令牌、取消和等待超时。失败路径检查没有启动业务命令且已删除本次实例。

执行 `uv run --locked pytest -q python/tests/test_linux_isolation.py python/tests/test_incremental.py`，验证强制隔离和增量传输的独立时限。在非特权 Linux 宿主及由 root 启动 Runner 的临时 Cube 实例上，验证脚本身份、只读资源、私有临时目录、资源配额、命令回调和通信限制。一次 Cube 复测中，64 MiB 新增文件耗时约 47 秒，实际脚本时限为 1 秒，统计文件大小的命令成功。该数值取决于网络与实例负载。
