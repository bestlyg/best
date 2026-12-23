# FactConsolidation 多跳 64K 留出结果

2026-12-12 在 14 服务器完成。100 个互异问题均取得双侧原生判分。BestMemory 的窗口重排和 BM25 各答对 2 题，各自独胜 1 题，另有 97 题双方都错。准确率差为 0 个百分点，双侧精确 McNemar p=1。窗口重排在[单跳 32K 开发轮](memoryagentbench-factcon-sh32k-windowed-dev-v1-report.md)的 5 个百分点优势没有在这里复现。

| 方法 | 正确 | 来源数中位数 | 上下文字符数中位数 | 召回耗时中位数 |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 2/100 | 2 | 33,645.5 | 1.14 毫秒 |
| hybrid-windowed-rerank | 2/100 | 3 | 37,350 | 133.47 秒 |

97 对的来源序列不同。两边的 200 个回答均非空。17 个原文块中每题通常交付两三块，仅凭来源列表无法区分中间证据缺失、推理失败和输出受限各占多少。官方配置的生成上限为 10 token，保持不变。耗时来自多任务并行的 14 服务器，含候选侧的窗口打分。

本轮使用一份冻结历史，与单跳 32K、262K 没有相同问题或完整历史包含关系，但有局部文本重合。本轮同时改变了任务跳数和历史长度，不能单独归因于任一因素。多跳 32K 和 262K 分别有 3 和 1 道同文本问题，不直接用于新增独立验证。保留该轮作为迁移失败记录，后续选型只用开发集。

## 复现与核对

- 运行提交 `29faa8592a562839100abfba85c29b9fdf16a685`，使用[原生入口](omni-protocol.md#memoryagentbench-官方-eventqa-对照)和开发轮的 E5、BGE 模型。指定 `Conflict_Resolution/Factconsolidation_mh_64k.yaml`、`Conflict_Resolution-00000-of-00001.parquet`，传入 `--official-full --count 100 --split holdout --baseline bm25 --candidate hybrid-windowed-rerank --budget 48000 --limit 10`。双方均用 qwen38_27b_junlian_tp4、温度 0、关闭思考、4096 token 分块。BM25 先执行 54 次，候选先执行 46 次，逐题符合冻结的哈希顺序。
- 复核提交 `ab19c5e36465f5f32d9a8cc3750a13e709da3953`。用 `merge_memoryagentbench_shards.py --regrade` 和官方代码逐题复算 200 份 substring_exact_match 及 100 次 BM25 排名与预算筛选，未改动原始行。另核验代码和模型清单指纹、两臂所选来源对应的上下文长度。旧协议没有上下文指纹，无法逐字校验当时的模型输入。
- 14 上的回执位于 `$HOME/best-memory-eval/receipts`。本轮没有重试。

| 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-mh64k-source-order-holdout-panel-v1.json | `c331c05e0b16ae115f097c395dd95f64c4ec716a822bb722194627e1100309dd` |
| memoryagentbench-factcon-mh64k-windowed-holdout-v1.json | `8646c894a050554a008c13ec05d7bdeab180f1e50aacef5e51978eb18ae194c5` |
| memoryagentbench-factcon-mh64k-windowed-holdout-v1-audit.json | `4939697690cd8a67da15a602f543eacb14a7f05e799c5fa584e98cfc7eee50dc` |
