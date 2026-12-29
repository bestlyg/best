# Best 开发指南

根目录由 uv 与 pnpm 共同管理。先读 [仓库导航](README.md)。只操作文件时直接使用 [BestVFS](packages/vfs/AGENTS.md)。卷实现、静态路径权限、快照与文件 API 归 BestVFS。BestSandbox 负责执行后端、会话、实时挂载与写回。BestMemory 管理版本、证据链、形成、召回和授权视图。Sandbox 和 Memory 各自依赖 VFS，互相独立。改动共享契约后在根目录运行 `pnpm run test:py` 与 `pnpm test`，跨包测试见 [Python](packages/sandbox/python/tests/test_best_vfs.py) 和 [Node](packages/sandbox/typescript/test/best-vfs.test.mjs)。


## 新会话从这里开始

1. 在仓库根目录运行 `git rev-parse --show-toplevel`、`git status -sb`、`git log -5 --oneline`。确认分支和已有改动，续接未完成的任务时也看 `git diff` 和 `git diff --cached`。
2. 先读[一次执行的流程](docs/architecture.mdx)，再按下表找源码和对应测试。[开发规范](docs/development.mdx)用传输时限演示一次跨语言修改。了解 SDK 用法可看 [README](README.md) 或 [llms.txt](docs/public/llms.txt)。
3. 涉及脚本、凭据、文件访问或实例复用时，先读[安全边界](SECURITY.md)。判断当前行为以所在分支的源码和测试为准，线上文档可能来自另一提交。

## 版本化存储

[BestStore](packages/store/README.md) 独立保存内容对象、目录历史、分支和保留点。核心只用标准库。可选适配器 `best_store.vfs` 与 `best-store/vfs` 实现 BestVFS 的 Volume 契约。Sandbox 和 Memory 可使用专用卷，不直接依赖 BestStore。修改对象或引用时同步双端、[共享样本](packages/store/contracts/v1.json)与跨语言往返测试，运行 `pnpm run test:store` 和 `pnpm run examples:store`。远端驱动测试见产品 README。API 由 `scripts/sdk_api_reference.py` 同步生成。

## 记忆引擎

先核对[迁移验收](packages/memory/MIGRATION.md)、[持续目标](packages/memory/GOAL.md)与[逐项清单](packages/memory/contracts/coverage.toml)。**自 2026-12-28 起，SOTA 研发与在线评测主体已全面切换为 TypeScript 引擎（[packages/memory/typescript/src/](packages/memory/typescript/src/)，Node 24 + `node:sqlite`）**；Python 仅保留外部基准评测壳、官方判分器与历史对照（`packages/memory/scripts/eval.py` 默认 `--candidate-runtime ts`，经 `benchmarks/ts_candidate.py` → `typescript/src/eval-bridge.mts` 驱动真实 TS 引擎，24 评估机已预装 `~/best-memory-eval/node` Node 24 与 `~/best-memory-eval/ts-env`），资产与回执留在评估主机。允许直接 breaking change，不背历史遗留包袱。从 [Memory 快速开始](docs/memory/guide.mdx) 和 [双端验证范围](docs/memory/parity.md) 进入。Python 与 TypeScript 分别在 [Python](packages/memory/python/src/best_memory/) 和 [TypeScript](packages/memory/typescript/src/) 内原生实现。跨语言验证只在测试进程间交换用例或不可变正文。宿主决定身份与空间，禁止把存储卷当作授权视图。共享用例放在 [contracts](packages/memory/contracts/)，执行 `pnpm run test:memory`、`pnpm run test:memory:integration` 和 `pnpm run examples:memory`。新增策略时验证撤回与权限收窄；新增形成或记录插件（`SpaceProcessor` / `Reviewer` / `Curator` / 宿主记录器）须声明 `consumes_layers` 与 `produces_layers`，并验证层契约与拓扑校验。公开分发范围见 [Memory README](packages/memory/README.md)。

插件参考由 [Memory 文档生成器](scripts/memory_reference.py) 读取内置注册表和预设生成。运行 `pnpm run docs:memory` 更新本地生成物，新增端口同步中文职责和分组，验证[插件目录](docs/memory/plugins.mdx)、[插件化与抽象接口](docs/memory/plugin-system.mdx)和[视图层](docs/memory/views.mdx)。

## 桥接层的边界

[设计理念](docs/concepts/bridge.mdx)以 Volume、VFS 和 Backend 为核心。数据源与平台独立扩展。先确定是否需要计算、实时访问和回调。文件操作可独立使用 VFS。已有隔离作业服务用 [SyncBackend](docs/backend/sync.mdx)，实现见 [Python](packages/sandbox/python/src/best_sandbox/sync.py) 和 [TypeScript](packages/sandbox/typescript/src/sync.mts)。两端测试分别为 `test_sync_backend.py` 和 `sync-backend.test.mjs`。标准后端由各自 SDK 实现。平台无法满足隔离与权限时拒绝执行。

## 沿一次调用定位代码

从 [Python 示例](packages/sandbox/examples/quickstart-py/main.py) 或 [TypeScript 示例](packages/sandbox/examples/quickstart-ts/main.ts) 跟踪 `Sandbox.create → spawn → session.bash → session.close → box.close`。两端各自实现宿主逻辑，标准执行后端按本 SDK 语言独立实现。默认延迟分配实例，选择预分配时会在 `spawn` 阶段打开后端。

卷、文件视图和数据源的实现位于 [BestVFS Python](packages/vfs/python/src/best_vfs/) 与 [BestVFS TypeScript](packages/vfs/typescript/src/)。下表其余 Python 文件位于 [packages/sandbox/python/src/best_sandbox](packages/sandbox/python/src/best_sandbox/)，TypeScript 文件位于 [packages/sandbox/typescript/src](packages/sandbox/typescript/src/)。

| 要改什么 | Python | TypeScript | 优先核对 |
|---|---|---|---|
| 导出、会话、执行参数、取消 | `__init__.py`、`core.py`、`models.py`、`session.py` | `index.mts`、`core.mts`、`session.mts`、`contracts.mts` | 两端 SDK 测试和公开类型 |
| 环境、命令解析与校验、事件 | `_environment.py`、`_command.py`、`models.py`、`plugins.py` | `environment.mts`、`command.mts`、`contracts.mts`、`plugins.mts` | [共享用例](packages/sandbox/contracts/)，尤其是 `command.json` |
| 同步预算、执行结果校验、手动提交 | `_staging.py`、`sync.py` | `staging.mts`、`sync.mts` | [共享样本](packages/sandbox/contracts/backend-replies.json)、[两端测试](docs/testing.mdx#backend-contract) |
| 挂载、权限、工作区增量、历史 | `vfs.py`、`volumes.py`、`_workspace.py`、`history.py` | `vfs.mts`、`directory.mts`、`workspace.mts`、`history.mts` | [工作区](docs/concepts/workspace.mdx)、[跨语言快照](packages/sandbox/integration/test_portable_vfs.py) |
| 文件视图、Git、ZIP 和 SQLite | `views.py`、`archives.py`、`database.py` | `views.mts`、`archives.mts`、`database.mts` | [选型表](docs/volumes/volume.md)、两端 views 测试、跨语言 SQLite 版本与绑定目录重叠 |
| 实时卷目录项、分页、缓存、I/O | `_metadata.py`、`_budget.py` | `metadata.mts`、`budget.mts` | [实时卷预算](docs/volumes/budgets.mdx)、两端执行模块和两端 volume metadata 测试 |
| 外部文件源与宿主观测 | `opendal.py`、`fsspec.py`、`volumes.py`、`plugins.py` | `opendal.mts`、`http.mts`、`database-worker.mts`、`telemetry.mts` | [请求计数、属性测试与插件验证](docs/testing.mdx#volume-io) |
| 后端抽象类、会话句柄、公共函数 | `backends.py`、`_transport.py` | `contracts.mts`、`backend.mts`、`transport.mts` | [扩展指南](docs/backend/custom.mdx)、[Python 示例](packages/sandbox/examples/backend-py/)、[TypeScript 示例](packages/sandbox/examples/backend-ts/)、两端 backend extensions 测试 |
| 本地和远端执行、回调、实例回收 | `backends.py`、`cloud.py` | `backends.mts`、`cloud.mts` | [后端矩阵](docs/backends.mdx)、[集成测试](packages/sandbox/integration/) |
| 跨进程租约 | `manager.py` | `managed.mts` | Python 提供 `InstanceManager`，两端均有 `ManagedBackend`。[租约测试](packages/sandbox/integration/test_managed.py) |
| TOML、资源限制与运行时选择 | `config.py`、`runtimes.py` | `config.mts`、`limits.mts`、`runtimes.mts` | [配置说明](docs/configuration.mdx)、[运行时](docs/concepts/runtime.mdx) |

Python 的 `_execution.py` 和 TypeScript 的 `execution.mts` 各自实现[逐行 JSON 协议](docs/concepts/protocol.mdx)、挂载、隔离、回调和回收。Linux 来宾只上传对应的单个执行文件。macOS WebDAV 驱动按需加载 `_webdav.py` 或 `webdav.mts`。Windows 绑定分别在 `_windows.py` 与 `windows.mts`。修改后验证两端行为，特别是超时、取消、挂载回收与环境隔离。

远端初始化见 [自动部署](docs/concepts/protocol.mdx#guest-setup)。两端共用 `packages/sandbox/python/src/best_sandbox/_guest.sh`，Python 的 `_guest.py` 和 TypeScript 的 `guest.mts` 负责计算模块摘要与核对响应。改动后测试 `packages/sandbox/integration/test_cloud.py` 与 `packages/sandbox/integration/test_guests.py`。更新来宾程序时见[发行包构建](docs/release.mdx#guest-binaries)。

排查挂载时先确认实际后端和卷模式。macOS 默认用 WebDAV 读取只读服务卷，Linux 默认用 FUSE，Windows 默认走 WSL2，原生后端可选 ProjFS 或 WinFsp。远程执行时，在来宾环境核对执行模块、解释器和系统依赖。本地示例使用 `sync`，不能验证按需读取。

## 保持的设计约定

- `SandboxIdentity` 只表达隔离键和版本。宿主负责业务身份、资源授权、历史文件筛选和执行位置路由。凭据留在宿主，显式传入 `env` 的值对脚本可见。
- 通用能力同步核对 Python、TypeScript 和共享用例。Python 与 TOML 用 `snake_case`，TypeScript 用 `camelCase`，协议字段按协议定义。公开类型名带上所属概念，如 `VolumeOptions`、`VolumeCapability`。改名直接移除旧导出、旧配置解析和旧用法。
- Python 默认启用 `bash`、`python`，TypeScript 默认启用 `bash`、`ts`。运行时只用 `RuntimeKind` 字符串，按需显式开启 `js`。宿主读写统一走 `session.vfs`。会话的 `snapshot` 与脚本串行，`vfs.snapshot` 立即读取当前文件。Agent 保留原工具名和审批流程，在处理函数内调用会话。SDK 不自动注册工具。
- 应用显式[挂载数据卷](docs/concepts/workspace.mdx#paths)。SDK 不创建默认卷，`/workspace` 和 `/project` 规则相同。脚本用 `BEST_SANDBOX_ROOT` 与 `TMPDIR`。快照和历史指定挂载点，增量传输覆盖所有同步卷。DSH 在 [sandbox] 的 `cwd` 选择已有卷，`/` 表示无默认卷。仅省略且缺少 `/workspace` 时创建会话私有卷。历史和清空只作用于该私有卷。
- 挂载用路径到 Volume 的映射。创建会话和更换动态资源时校验整张表，失败保留原卷。执行模块请求按卷发送 `mounts` 记录，响应的 `trees` 只包含同步卷更新。目录卷默认同步，本机 Linux 和 Docker 可选 [bind](docs/volumes/bind.mdx)，仅允许整卷授权。直挂路径不能发给云端或实例管理器。同步卷默认在成功退出后按文件回写，实时可写卷可能在执行中生效。超时或取消不能保证回滚。
- 修改依赖前看[依赖选型与安装](docs/dependencies.md)。优先用标准库，新增直接依赖或调整作用域时更新[审核清单](scripts/dependencies.toml)，运行 `pnpm run deps:check`。功能依赖用 Python extra 和 Node 可选 peer，保持公开类型在最小安装下可用。打包后在工作区外验证基础路径与按需安装。
- 每次执行的临时输入由 `on_before_execute` / `onBeforeExecute` 提供。准备失败必须终止该次调用，观测钩子的错误独立处理。修改执行前准备、失效、回收、写回报告时同步运行 `test_execution_resources.py` 和 `execution-resources.test.mjs`。目录批量读取通过 `packages/sandbox/integration/test_portable_vfs.py` 对比两端事务数。
- Command 先用 argparse 或 `node:util.parseArgs` 解析参数，再用 Pydantic 或 Zod 校验输入、输出。处理器接收结构化对象。日志和观测走插件。
- 后端继承 `SandboxBackend`，每个会话的资源由 `BackendExecution` 持有。无状态后端实现 `run`，按会话持有资源时覆盖 `open`。`SandboxBackend.create` 接受二者之一。命令回调、增量工作区、网络策略能力默认关闭。进程、来宾准备与同步文件工具从 `best_sandbox.backends` 或 `best-sandbox/backend` 导入，避免从名称推断平台或授予宿主目录权限。检查第三方示例能否仅通过公开 API 运行。
- [会话生命周期](docs/concepts/session.mdx#expiry)由两个 SDK 的 Sandbox 计时。检查自动关闭、并发关闭、预分配和一次性插件事件时运行两端 lifecycle 测试。执行模块的遗留目录回收仅针对有租约标记的私有目录，跳过外部挂载和 Docker 执行目录。
- 增量工作区分开计算准备、执行、回收时限。传输中断或缺失完整终态时不发布暂存差异，不自动重放命令。改变实例复用时检查隔离键、版本、取消、撤销和回收。

Docker 默认按调用创建容器。改会话复用时核对两端执行模块的 `Container` 与 [Python](packages/sandbox/python/tests/test_bind.py)、[TypeScript](packages/sandbox/typescript/test/bind.test.mjs) 实机用例。使用预装镜像设置 `BEST_TEST_DOCKER=1`，禁止对直挂源目录递归改权。

## 首次运行

在仓库根目录使用 Python 3.12、Node.js 24。用 uv 和 pnpm 管理两个工作区，pnpm 版本见 [package.json](package.json)。本地隔离依赖见[验证指南](docs/testing.mdx)。

```sh
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
(cd packages/sandbox/examples/quickstart-py && uv run --locked python main.py)
(cd packages/sandbox/examples/quickstart-ts && pnpm start)
```

两个示例都应依次打印 `report-1` 和 `10`。直接运行 Node 或跨语言测试前先执行 `pnpm run build`。[构建准备脚本](scripts/prepare_typescript.mjs)复制来宾引导脚本并清理已删除模块的旧构建产物。

## 按改动选择验证

- 改命令可先跑 `uv run --locked pytest -q packages/sandbox/python/tests/test_command.py` 和 `node --test packages/sandbox/typescript/test/command.test.mjs`。其他功能按 [Python 测试](packages/sandbox/python/tests/) 和 [Node 测试](packages/sandbox/typescript/test/) 中的对应文件定位。
- 两端回归用 `uv run --locked pytest -q packages/sandbox/python/tests`、`pnpm run test`，跨语言用 `uv run --locked pytest -q integration packages/sandbox/integration`。每个示例都是独立项目，`pnpm run examples` 验证启动和类型检查。
- 修改后端时同步[预检](docs/backends.mdx#diagnostics)与[扩展契约](docs/testing.mdx#extension-contracts)。修改实时卷时在 Linux 或 macOS 运行 `pnpm run bench:volumes`，核对分页、调用数和进程峰值。改打包时验证最低运行版本和最小依赖安装。
- 平台依赖和 Windows 专项测试见 [SDK CI](.github/workflows/test.yml)。区分模拟服务、实机验证和跳过项。
- 改公开 API 时同步两端索引、每个导出的独立页面和 `scripts/api_notes.mjs`，需要展开成员时更新 `scripts/api_members.mjs`，再跑 `pnpm run docs:api`。改 TOML 时核对 [两份 Schema](docs/public/) 和 `scripts/toml_reference.py`，再跑 `pnpm run docs:toml`。资源限制以 `sandbox.schema.json` 为准，这条命令同时生成两端 SDK 的字段、上限和默认值。随后更新 API 并核对两端执行模块的行为。生成区外维护说明和示例。

- [交互进程](docs/concepts/process.mdx)由 `session.py`、`session.mts` 与 `process.mts` 负责，执行模块用 `pipe` 回调传输二进制数据。调整时测试提前退出、背压、取消和 EOF 后回写。Linux FUSE 2 和 3 的操作表与回调签名不同，改动后分别核对两端。
- [Agent 参数管理](docs/agents/sandbox-manager.mdx)由两端 `SandboxManager` 共享[工具用例](packages/sandbox/contracts/sandbox-manager.json)。框架绑定当前身份和审批，DSH 在 [sandbox-manager.ts](adapters/dsh/src/sandbox-manager.ts) 注册工具，管理密钥、主机和挂载的入口仅供所有者使用。
- [Pi 沙盒扩展](docs/agents/pi.md)和[记忆扩展](docs/memory/pi.md)位于 `adapters/pi` 和 `adapters/pi-memory`。用 `pnpm run test:pi` 在临时配置中加载两包。工具只走授权工作区，检查点在宿主保存，记忆默认手动记录、按会话隔离。
- [DSH 会话](docs/agents/dsh-native.mdx)使用 Host 和 Pool 管理租约，ExecHost 路由工具，Journal 管理私有检查点。[PTC 与 Workflow](docs/agents/dsh-native.mdx#ptc) 通过 `ptc.ts` 路由，`guest-channel.ts` 和 `guest.mts` 在同一个执行环境中传递工具和求值请求。DSH 依赖以实际安装的版本为准。验证 bundle 时使用独立 DSH_HOME、测试目录、临时配置和空闲临时端口，结束后关闭测试服务。不要占用日常 Web 的 3080 端口或重启日常服务。普通和 PTC 预设分别运行 `pnpm run test:dsh-web` 和 `BEST_TEST_DSH_PTC=1 pnpm run test:dsh-web`。确认测试进程已结束，不记录本地访问令牌。
- [配置器](packages/sandbox-ui/src/)和 [DSH 适配器](adapters/dsh/src/)独立于 SDK。用 `pnpm run test:console` 构建并验证原生文件工具、Bash 和管理接口。修改表单时核对 [Schema](docs/public/sandbox.schema.json) 与 [站点交互测试](docs/test-site.mjs)。接入约束见 [DSH 侧栏](docs/agents/dsh.mdx#panel)。[全局 TOML](docs/agents/dsh.mdx#global-toml) 的 `host.manager` 和 `host.routing` 只由 DSH 适配器应用。修改时同步 [宿主设置 Schema](docs/public/dsh-settings.schema.json)、[示例](docs/public/dsh-global.toml) 和 UI 模型，核对工作区与会话只接收 `sandbox.*`。作用域保存差异，适配器解析父层并校验授权。SDK 多文件加载只读可信输入。修改继承规则时同步 Python、`packages/sandbox/typescript/src/config-layer.mts` 以及共享样本，UI 构建直接复用该模块。

## 同步文档

| 读者 | 维护位置 | 何时更新 |
|---|---|---|
| 接手源码开发的助手 | 本文件 | 模块、工具链、测试入口或长期设计约定改变 |
| 使用 SDK 的编程助手 | [llms.txt](docs/public/llms.txt) | 安装、导入、默认行为、接入示例或安全边界改变。用 `uv run --locked pytest -q integration/test_llms.py` 直接验证文中程序 |
| 开发者和使用者 | [文档站](docs/) 与 [示例](packages/sandbox/examples/) | 概念和框架各自成页，脚本语言放在执行脚本页。新增指南登记到[侧栏](rspress.config.ts)，示例登记到[启动测试](scripts/test_examples.mjs) |

开发手记放在 [docs/blog](docs/blog/) 下，每篇一个 `.md` 或 `.mdx` 文件，填写 `title`、`description` 和带引号的 `date`（YYYY-MM-DD），设置 `sidebar: false` 和 `footer: false`，正文保留返回博客的链接。[博客首页](docs/blog.mdx)按日期倒序自动收录，文章不进文档侧栏。

同一抽象增加实现或策略时，更新[实现索引](docs/concepts.mdx#implementations)和对应的选型表。写明适用场景、优势、限制、默认值和运行条件，链接到具体用法。区分 SDK 内置实现、平台支持和应用侧示例。

站点使用 Rspress 和 React，组件放在 [theme](theme/) 中。纯文字使用 Markdown，交互示例和图表使用 MDX。用 `pnpm run docs:dev` 开发，[文档站维护说明](docs/development.mdx#维护文档站)列出内容入口。

站点首页是产品目录。新增产品时在 [产品列表](theme/products.ts) 登记文档入口和独立的路由前缀，在 [Rspress 配置](rspress.config.ts) 注册侧栏。每个产品有自己的快速开始与纯文本指南，入口汇总到 [llms.txt](docs/public/llms.txt)。BestVFS 独立示例只用文件 SDK，双包示例放在[组合使用](docs/vfs/sandbox.mdx)。既有 BestSandbox 指南和 API 保持原地址。

按[生成规则](docs/release.mdx)更新字段和签名。每个产品目录的 README 与本产品两个 SDK 保持同步。站点验证依次运行 `pnpm run docs:build`、`pnpm run docs:test`，后者需要 Chrome。推送到 `main` 后，Documentation 在站点检查通过时自动部署 Pages。

发布前运行 `uv run --locked pytest -q integration/test_release.py` 并核对[发布流程](docs/release.mdx#github-release)。推送到 `main` 时，两个发布工作流按 `scripts/check_release.py` 的清单逐包比较推送前后的版本，升级会正式发布对应的 npm 或 PyPI 包（含 BestStore）。仅验证流程时不要提高 `main` 上的版本。标签 `vfs-vX.Y.Z` 发布 BestVFS，`sandbox-vX.Y.Z` 发布 BestSandbox、UI 和 DSH。两组都更新时，先确认 BestVFS 在两个注册表可见，再推送 Sandbox 标签。恢复发布先重跑失败任务，不移动已发布标签。

## 交接未完成的任务

归档前可将下列内容放入任务说明或交接消息。新会话从实际工作树和对应提交的 CI 记录复核。长期决定写入上表对应文档，避免依赖某次对话、未跟踪的报告或本机路径。

```text
目标与验收条件
分支、提交、未提交的文件
已决事项及原因、仍待确认的条件
验证命令、环境、结果及跳过项
已提交 / 已推送 / 已部署 / 已发布的范围
下一步及对应源码或测试
```

省略密钥和临时实例地址。推送、部署及发布按当前任务授权执行。
