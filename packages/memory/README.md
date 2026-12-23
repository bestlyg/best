# BestMemory

BestMemory 将宿主授权的来源整理为可追溯、可撤回的记忆。Python 与 TypeScript 各自运行，依赖 BestVFS。应用可选用 BestSandbox 消费只读视图。

- [Python](python/src/best_memory/) 和 [TypeScript](typescript/src/) 是独立的引擎实现。
- [共享契约](contracts/)固定相同输入和预期行为。[集成测试](integration/)验证两个实现与文件系统的组合。
- [示例](examples/)可从各自目录运行。根目录执行 `pnpm run test:memory` 和 `pnpm run examples:memory`。
- [对齐清单](../../docs/memory/parity.md)列出已验证范围和剩余差异。

当前为本地迁移开发版。Python 通用运行时及回归用例的基线为 `95c05e6816eac299cfd00263e6bda3733a6bebbc`，未迁入内部模型预设、评测数据或业务配置。此目录尚未声明开源许可。公开分发前需完成双端验收并确认分发许可。
