# BestMemory

TypeScript 的自定义记忆层在 `BestMemory({ layers })` 中注册。内置和宿主层共用写入校验、索引与授权回读。投递由 `deliveryPolicy` 配置。详见 [层定义](https://bestlyg.github.io/best/memory/layers#definitions) 与 [投递策略](https://bestlyg.github.io/best/memory/injection#policy)。

BestMemory 将宿主授权的来源整理为可追溯、可撤回的记忆。Python 与 TypeScript 各自运行，依赖 BestVFS。应用可选用 BestSandbox 消费只读视图。

- Python 入口在 `packages/memory/python/src/best_memory`，TypeScript 入口在 `packages/memory/typescript/src`。服务适配和核心 SDK 独立导入。
- `packages/memory/contracts` 提供共享样本，`packages/memory/integration` 对照服务、正文互读、配置与检索输出。
- 从 `packages/memory/examples/quickstart-py` 运行 `uv run --locked python main.py`，或从 `quickstart-ts` 运行 `pnpm start`。首次运行先在仓库根目录安装依赖并执行 `pnpm run build:memory`。
- 在仓库根目录执行 `pnpm run test:memory`、`pnpm run test:memory:integration` 和 `pnpm run examples:memory`。双端验证范围见 `docs/memory/parity.md`。

当前为源码开发版，请从 [Best 的 main 分支](https://github.com/bestlyg/best/tree/main/packages/memory) 运行。Python 通用运行时及回归用例的基线为 `95c05e6816eac299cfd00263e6bda3733a6bebbc`，未迁入内部模型预设、评测数据或业务配置。此目录尚未单独声明开源许可。发布到 npm 和 PyPI 前需完成双端验收并确认分发许可。
