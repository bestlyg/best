# BestMemory 示例与配置配方目录

本目录按用途分为四类，避免示例脚本与 TOML 配方平铺混杂：

- [`quickstart-py/`](quickstart-py/) · [`quickstart-ts/`](quickstart-ts/) — Python 与 TypeScript 最小独立快速开始项目（离线可运行）。
- [`demos/`](demos/) — 8 个可运行的功能演示脚本（视图层、动态数据源、偏好演化、上下文注入、执行检查点、可选插件与双方案效用对比）。
- [`configs/`](configs/) — 17 份策略与场景 TOML 配方（默认配置、后台调度以及各类检索/重排/组装选配）。
- [`evaluation_candidate.py`](evaluation_candidate.py) 与 [`advanced_unified_v2.toml`](advanced_unified_v2.toml) — 供评估入口（`scripts/eval.py`）直接加载的候选工厂与当前统一候选 v2 实验配方。
