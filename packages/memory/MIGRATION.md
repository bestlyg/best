# BestMemory 迁移验收

Python 迁移基线记录在 [README](README.md)。SOTA 研发和评估入口随 Python 一起维护：[GOAL](GOAL.md)、[benchmarks](benchmarks/) 和 [scripts/eval.py](scripts/eval.py)。迁移时先对照源提交，避免覆盖主仓库中已有的修改；共享 SDK 仍只保留通用算法、适配接口和可在本机运行的回归用例。

## 历史提交引用

迁移前的工作在独立仓 `bestlyg/best-memory` 上完成，`benchmarks/` 和 `docs/guides/` 里指向该仓的提交链接保留为历史引用：那些提交不在本仓，内容对应当时的运行回执。迁移基线是 `116c43af`，从那时起的改动都记录在本仓。新增报告里的文件页链接由 `benchmarks/evaluation_display.py` 从当前检出的远端推导，运行时必须指向本仓。

## 如何判断是否对齐

[插件清单](contracts/coverage.toml)逐项跟踪 Python 内置注册表。每项只归到一个状态。运行 `pnpm run test:memory` 时会检查注册表与清单是否一致。清单中的数字仅反映插件项，不能按比例换算整个引擎的完成度。

- `compared` 标明对照用例。只说明特定输入下的结果，两端配置项、失败条件和模型质量还要分别比较。
- `partial` 标明 TypeScript 端可供继续开发的模块。行为覆盖范围比 Python 小，或缺少对照用例。
- `pending` 按 Python 端口分组。尚未确认有独立的 Node 实现或行为证据。不得仅通过注册同名插件、调用 Python 服务或让配置静默回退来消除差异。

## 已落地的边界

| 领域 | Python | Node | 验收 |
| --- | --- | --- | --- |
| 内置注册表与预设 | [plugin_registry](python/src/best_memory/plugin_registry.py) | [plugins/registry](typescript/src/plugins/registry.mts) 与 [presets](typescript/src/presets.mts) | [跨语言对齐测试](integration/test_memory_parity.py)验证 159 个核心插件与 48 个端口 1:1 对齐；2 项 Python 研发期插件（`action.skill_window.processor`、`action.skills.active`）显式登记于 `coverage.toml` 的 `[pending]`（总计 161 项） |
| 语义存储 | [storage](python/src/best_memory/storage/) | [storage](typescript/src/storage.mts) | 独立 SQLite，分别管理精确版本与消费进度 |
| 正文及视图 | [vfs](python/src/best_memory/vfs.py) | [vfs](typescript/src/vfs.mts) | [正文互读](integration/test_memory_vfs.py)、[Python 会话](../../integration/test_memory_sandbox.py)和 [Node 会话](../../integration/memory-sandbox.test.mjs) |
| 配置 | [config/](python/src/best_memory/config) | [config](typescript/src/config.mts) | [共享 TOML](contracts/offline.toml)与覆盖顺序 |
| 检索与组装策略 | [retrieval](python/src/best_memory/plugins/retrieval/) | [plugins/retrieval-base](typescript/src/plugins/retrieval-base.mts)、[passages](typescript/src/plugins/passages.mts)、[composers](typescript/src/plugins/composers.mts) | [检索对照](integration/test_memory_retrieval.py)与[Unified v2 对照](integration/test_memory_parity.py)覆盖 BM25、融合、分块、长文档精排与会话聚合 |
| 形成、事实与经验 | [formation](python/src/best_memory/plugins/formation/) / [facts](python/src/best_memory/plugins/facts/) / [experience](python/src/best_memory/plugins/experience/) | [plugins/formation](typescript/src/plugins/formation.mts) / [facts](typescript/src/plugins/facts.mts) / [experience](typescript/src/plugins/experience.mts) | [TS 单元测试](typescript/test/parity.test.mjs)与[跨语言对照](integration/test_memory_parity.py)覆盖事实消解、行动示例与层契约校验 |
| 服务协议 | [ASGI](python/src/best_memory_server/) | [Node HTTP](typescript/src/server.mts) | [相同请求](integration/test_memory_http.py)比较成功响应和错误状态，生产服务不依赖另一语言 |
| DSH 插件与侧边配置 | — | [@best-memory/ui](../../packages/memory-ui/) 与 [@best-memory/dsh](../../adapters/dsh-memory/) | `pnpm run test:memory-dsh` 验证侧边配置、TOML 继承、0600 密钥隔离、召回与撤回 |

## 后续阶段

1. **检索与上下文**。优先覆盖长会话定位、来源投影、跨编码器、段落和成组证据。固定输入和排序器输出，对照证据 ID、分数、顺序、引用区间及预算不足时的行为。
2. **形成与演化**。按来源写入、修正、撤回和重新授权的顺序回放画像、语义场景、事实路径和执行经验。在处理器中断与重试后，检查修订和消费进度是否同时提交。
3. **运行时与交付**。核对插件依赖、可选目录与模型提供方、后台恢复、HTTP 详细跟踪以及资源关闭。对未支持的配置显式报错。
4. **效果与分发**。在有权使用的评测环境中对比两端结果。优先看任务完成、可验证引用、隐私与错误恢复，将上下文窗口视为容量限制。只记录可公开的结论。确认源代码分发许可、包名与版本、工作流授权和公开内容后再进入发布流程。

只测试通过部分路径时，保持两个包的私有发布标记，避免把尚未对齐的实现随工作区一起发布。
