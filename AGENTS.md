# BestSandbox 开发指南

## 新会话从这里开始

1. 在仓库根目录运行 `git rev-parse --show-toplevel`、`git status -sb`、`git log -5 --oneline`。确认分支和已有改动，续接未完成的任务时也看 `git diff` 和 `git diff --cached`。
2. 先读[一次执行的流程](docs/architecture.md)，再按下表找源码和对应测试。了解 SDK 用法可看 [README](README.md) 或 [llms.txt](docs/public/llms.txt)。
3. 涉及脚本、凭据、文件访问或实例复用时，先读[安全边界](SECURITY.md)。判断当前行为以所在分支的源码和测试为准，线上文档可能来自另一提交。

## 沿一次调用定位代码

从 [Python 示例](examples/quickstart-py/main.py)或 [TypeScript 示例](examples/quickstart-ts/main.ts) 跟踪 `Sandbox.create → spawn → session.bash → session.close → box.close`。两端各自实现宿主逻辑，共用 Rust 可执行程序 `best-sandbox-runner`。需要实例的内置后端在首次执行时才申请资源。

下表中的 Python 文件位于 [python/src/best_sandbox](python/src/best_sandbox/)，TypeScript 文件位于 [typescript/src](typescript/src/)。

| 要改什么 | Python | TypeScript | 优先核对 |
|---|---|---|---|
| 导出、会话、执行参数、取消 | `__init__.py`、`core.py` | `index.mts`、`core.mts`、`contracts.mts` | 两端 SDK 测试和公开类型 |
| 环境、命令解析与校验、事件 | `_environment.py`、`_command.py`、`core.py`、`plugins.py` | `environment.mts`、`command.mts`、`contracts.mts`、`plugins.mts` | [共享用例](contracts/)，尤其是 `command.json` |
| 挂载、权限、工作区增量、历史 | `vfs.py`、`volumes.py`、`_workspace.py`、`history.py` | `vfs.mts`、`volumes.mts`、`workspace.mts`、`history.mts` | [工作区](docs/concepts/workspace.md)、[跨语言快照](integration/test_portable_vfs.py) |
| 本地和远端执行、回调、实例回收 | `backends.py` | `backends.mts` | [后端矩阵](docs/backends.md)、[集成测试](integration/) |
| 跨进程租约 | `manager.py` | `managed.mts` | Python 提供 `InstanceManager`，两端均有 `ManagedBackend`。[租约测试](integration/test_managed.py) |
| TOML 与运行时选择 | `config.py`、`runtimes.py` | `config.mts`、`runtimes.mts` | [配置说明](docs/configuration.md)、[运行时](docs/concepts/runtime.md) |

Rust 从 [runtime/src/main.rs](runtime/src/main.rs) 解析[逐行 JSON 协议](docs/concepts/protocol.md)。进程启动、回收和限制看 `launch.rs`、`process.rs`、`limits.rs`，回调和增量传输看 `bridge.rs`、`workspace.rs`。协议变动要一起核对两端请求、返回类型、回调和来宾 Runner 版本。独立管理器使用另一套长度前缀协议。

排查挂载时先确认实际后端和卷模式。macOS 默认用 WebDAV 读取只读服务卷，Linux 默认用 FUSE，Windows 默认走 WSL2，原生后端可选 ProjFS 或 WinFsp。远程执行时，在来宾环境核对 Runner、解释器和系统依赖。本地示例使用 `sync`，不能验证按需读取。

## 保持的设计约定

- 通用 SDK 只接收宿主提供的隔离键和版本。业务身份、资源授权和路由由应用决定。凭据留在宿主，显式传入 `env` 的值对脚本可见。
- Python 默认启用 `bash`、`python`，TypeScript 默认启用 `bash`、`ts`。按需显式开启 `js`。Agent 保留原工具名和审批流程，在处理函数内调用会话。SDK 不自动注册工具。
- 挂载用路径到 Volume 的映射。同步卷默认在成功退出后按文件回写，实时可写卷可能在执行中生效。超时或取消不能保证回滚。
- Command 的输入和输出由 Pydantic 或 Zod 校验。日志和观测走插件。公共接口改名时同步清理旧入口、示例和文档，不保留旧版别名。

## 首次运行

在仓库根目录使用 Python 3.12、Node.js 24、Rust 1.83+ 和 Cargo。用 uv 和 pnpm 管理两个工作区，pnpm 版本见 [package.json](package.json)。本地隔离依赖见[验证指南](docs/testing.md)。

```sh
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
(cd examples/quickstart-py && uv run --locked python main.py)
(cd examples/quickstart-ts && pnpm start)
```

两个示例都应依次打印 `report-1` 和 `10`。改 Rust 后先重新执行 `pnpm run build`，它会编译 release Runner、复制 Node 端二进制并编译 TypeScript。直接运行 Node 测试或跨语言测试前也要有最新构建。

## 按改动选择验证

- 改命令可先跑 `uv run --locked pytest -q python/tests/test_command.py` 和 `node --test typescript/test/command.test.mjs`。其他功能按 [Python 测试](python/tests/)和 [Node 测试](typescript/test/) 中的对应文件定位。
- 两端回归用 `uv run --locked pytest -q python/tests`、`pnpm run test`，跨语言用 `uv run --locked pytest -q integration`。每个示例都是独立项目，`pnpm run examples` 验证启动和类型检查。
- Rust 用 `cargo test --locked --manifest-path runtime/Cargo.toml`。格式、Clippy、平台依赖和 Windows 专项测试见 [SDK CI](.github/workflows/test.yml)。区分跳过、模拟服务和实机验证，云端实例需单独核对回收。
- 改公开 API 时同步两端索引、每个导出的独立页面和 `scripts/api_notes.mjs`，需要展开成员时更新 `scripts/api_members.mjs`，再跑 `pnpm run docs:api`。改 TOML 时核对 [两份 Schema](docs/public/) 和 `scripts/toml_reference.py`，再跑 `pnpm run docs:toml`。生成区外维护说明和示例。
- 按[生成规则](docs/release.md)检查用户指南、示例及 `docs/public/llms.txt`。站点验证依次运行 `pnpm run docs:build`、`pnpm run docs:test`，后者需要 Chrome。推送到 main 会触发 [Pages 部署](.github/workflows/docs.yml)，软件包发布是独立流程。

## 交接未完成的任务

在交接消息中写下目标与验收条件、分支和提交、未提交的文件、已跑的测试与跳过项、下一步。记录可复现的命令，省略密钥和临时实例地址。长期设计决定更新到对应文档，当前进度从 Git 和对应提交的 CI 记录核对。
