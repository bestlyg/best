# FactCon 单跳 32K 文档与片段计分开发对照

2026-12-12 在 14 服务器完成冻结面板的 100 道配对，全部有效。文档级计分胜出，片段计分继续作为可配选项。

| 策略 | 原生答对 | 候选独胜 / 独负 |
| --- | ---: | ---: |
| 文档级 BM25 | 72/100 | |
| 片段级 BM25 | 68/100 | 6 / 10 |

配对差值 −4 个百分点，逐题双侧精确 McNemar p=0.4545。所有问题共享一份原始历史，显著性只作描述。复算全部 200 份官方判分，确认没有无效题且 100 对证据上下文指纹均不同。证据字符数中位数为 47,890 与 47,881.5。

两臂均使用同一 E5、800 字符窗口、160 字符重叠、每来源每通道最多三个区间、每侧 1,024 字符的上下文。本轮沿用 48,000 字符、最多十份来源的证据预算，Qwen3.8 27B、温度 0、关闭思考、官方模板和 `substring_exact_match` 判分。冻结运行版本先于顺序修复，片段臂先行 56 次，文档臂 44 次，第二臂可以复用查询编码。耗时不用于决策。

此前[只测词法通道的覆盖诊断](memoryagentbench-lexical-coverage-dev-v2-report.md)显示可匹配答案文本的首窗口从 52 题变为 53 题。完整答题中成绩下降。片段级策略本轮不晋级到 FactCon 多跳留出。对照的两臂均为 BestMemory 内部配置。

## 复现

运行版本 `d5d486307cd46b2bc0a4da035fedadb70e835621`。按[官方评估协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照)使用 `Factconsolidation_sh_32k.yaml` 与 `Conflict_Resolution-00000-of-00001.parquet`，传入 `--official-full --split dev --count 100 --baseline hybrid-lexical-spans --candidate hybrid-passage-spans`。复核使用版本 `3561245c33a4a31b616409440c3dc617be8edd03`，通过 `merge_memoryagentbench_shards.py --regrade` 加载同一配置和数据。

| 14 服务器回执目录中的文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-sh32k-source-order-panel-v1.json | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| memoryagentbench-factcon-sh32k-passage-vs-document-dev-v1.json | `79ed68e0760b654da2dc98bd77ffeeacf54d344ab807cb0223e9a8d07a127a22` |
| memoryagentbench-factcon-sh32k-passage-vs-document-dev-audit-v1.json | `6e400192e4c893aaa0b8f1298f5319d9e49cc475bf750a95ea7b51a869789878` |
