# MemoryAgentBench FactConsolidation 单跳 32K 局部窗口重排开发评估

2026-12-12 在 192.168.110.14 完成。两臂使用官方的 4096 token 分块、RAG 答题模板与 `substring_exact_match` 评分。回复由同一 `qwen38_27b_junlian_tp4` 生成，温度为 0、关闭思考、最多 10 个输出 token。两臂最多保留 10 条证据，字符预算均为 48,000。

| 尝试 | 共同有效 | 原生 BM25 | BestMemory 局部窗口重排 | BestMemory 独胜 / 独负 |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 100 | 61/100 | 66/100 | 13 / 8 |

14 上用原生评分函数重新核验了两臂 200 份判分，题目身份与冻结面板一致。配对差值为 +5 个百分点，逐题精确 McNemar p=0.3833。100 道题共享同一份原始历史。另一次证据顺序消融中的混合召回答对 67 道，两次开发评估的配对参照分别为混合召回和 BM25。 [证据顺序消融](memoryagentbench-factcon-sh32k-source-order-dev-v1-report.md)

## 复现

BestMemory 冻结提交为 `29faa8592a562839100abfba85c29b9fdf16a685`。使用官方 `Factconsolidation_sh_32k.yaml`、对应的 `Conflict_Resolution-00000-of-00001.parquet`，传入 `--official-full --split dev --candidate hybrid-windowed-rerank --reranker-dir "$B/models/bge-reranker-base"`。候选对前 32 个来源使用 800 字符、重叠 160 字符的窗口评分，每来源最多 32 个窗口，取最高窗口得分与初排作倒数排名融合。提供给答题模型的仍是预算内完整原文块。

离线审计使用 `ab19c5e36465f5f32d9a8cc3750a13e709da3953` 的 `merge_memoryagentbench_shards.py --regrade`，重算全部 100 次 BM25 排名与字符预算筛选，交付来源顺序和字符数一致。旧回执没有正文指纹。两臂共 200 份评分均复算一致，逐题记录未改动。

[多跳留出结果](memoryagentbench-factcon-mh64k-windowed-holdout-v1-report.md)为两臂各 2/100。独立留出使用事先冻结的多跳 64K 原始历史和 100 道问题。与单跳 32K 和 262K 逐一比较，无相同问题文本或整份上下文包含关系，局部文字有重合。另与多跳 32K 和 262K 分别有 3 道和 1 道同文本问题，后两者不应直接作为新的独立留出。复验切换为官方 `Factconsolidation_mh_64k.yaml` 和 `--split holdout`，保持候选和模型配置，输出为 `memoryagentbench-factcon-mh64k-windowed-holdout-v1.json`。 [评估协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照)

| 文件或组件 | SHA-256 |
| --- | --- |
| `memoryagentbench-factcon-sh32k-source-order-panel-v1.json` | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| `memoryagentbench-factcon-sh32k-windowed-dev-v1.json` | `26f20326197ec13a6ca4ef51620d73163a9d28220a9b54e6bbe9de16732ee87b` |
| `memoryagentbench-factcon-mh64k-source-order-holdout-panel-v1.json` | `c331c05e0b16ae115f097c395dd95f64c4ec716a822bb722194627e1100309dd` |
| `memoryagentbench-factcon-sh32k-windowed-dev-v1-audit.json` | `d6effc4852e07c18d6f38486952348dd51eff02f75e0afa1068b00cf07ffb3a4` |
| BGE 重排模型 manifest | `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d` |
