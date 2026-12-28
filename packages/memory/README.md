# BestMemory

TypeScript 的自定义记忆层在 `BestMemory({ layers })` 中注册。内置和宿主层共用写入校验、索引与授权回读。投递由 `deliveryPolicy` 配置。详见 [层定义](https://bestlyg.github.io/best/memory/layers#definitions) 与 [投递策略](https://bestlyg.github.io/best/memory/injection#policy)。

BestMemory 将宿主授权的来源整理为可追溯、可撤回的记忆。Python 与 TypeScript 各自运行，依赖 BestVFS。应用可选用 BestSandbox 消费只读视图。

[接入选型](../../docs/memory/integration.mdx) · [系统架构](../../docs/memory/architecture.mdx) · [预设方案](../../docs/memory/presets/qwen38-27b.mdx) · [插件目录](../../docs/memory/plugins.mdx) · [源码与存储](../../docs/memory/code.mdx) · [部署与排错](../../docs/memory/deployment.md)

- Python 入口在 `packages/memory/python/src/best_memory`，TypeScript 入口在 `packages/memory/typescript/src`。服务适配和核心 SDK 独立导入。
- `packages/memory/contracts` 提供共享样本，`packages/memory/integration` 对照服务、正文互读、配置与检索输出。
- 从 `packages/memory/examples/quickstart-py` 运行 `uv run --locked python main.py`，或从 `quickstart-ts` 运行 `pnpm start`。首次运行先在仓库根目录安装依赖并执行 `pnpm run build:memory`。
- 在仓库根目录执行 `pnpm run test:memory`、`pnpm run test:memory:integration` 和 `pnpm run examples:memory`。双端验证范围见 `docs/memory/parity.md`。

当前为源码开发版，请从 [Best 的 main 分支](https://github.com/bestlyg/best/tree/main/packages/memory) 运行。Python 引擎、回归用例和 SOTA 评估基线为 `116c43af`。`GOAL.md` 记录持续研发目标，`benchmarks/` 存放评估协议与回执，`scripts/eval.py` 是本地和远端共用入口。现行 SOTA 研发和候选评测使用 TypeScript，Python 负责外部评测、官方判分和历史对照。验证范围见[迁移验收](MIGRATION.md)。评估资产、模型权重和历史回执留在评估主机的 `$HOME/best-memory-eval`，不进入仓库。此目录尚未单独声明开源许可。发布到 npm 和 PyPI 前需完成双端验收并确认分发许可。
