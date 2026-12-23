# FactCon 单跳 32K 的区间重排与窗口重排

2026-12-12 在 14 服务器完成 100 道共同有效开发配对。区间重排答对 74 题，窗口重排答对 67 题。区间重排独胜 15 题、独负 8 题，精确 McNemar p=0.2100。100 题共享一份原始历史，已有其他开发对照使用过这组问题。保留两种可选配置，现有证据不足以改变默认策略或确认公开 SOTA。

| 运行次序 | 配对 | 窗口重排答对 | 区间重排答对 |
| --- | ---: | ---: | ---: |
| 窗口先行 | 44 | 34 | 37 |
| 区间先行 | 56 | 33 | 37 |
| 全部 | 100 | 67 | 74 |

| 交付和耗时中位数 | 窗口重排 | 区间重排 |
| --- | ---: | ---: |
| 来源数 | 3 | 9 |
| 上下文字符数 | 34,478 | 47,875 |
| 召回毫秒 | 64,546 | 39,553 |

全部 100 题的交付来源集合都有变化。窗口策略按局部最高分与来源初排做倒数排名融合，然后交付完整分块。区间策略使用词法和向量命中定位、跨通道合并与区间重排，交付原文片段。检索与投影方式同时变化，不能把差异单独归因于重排器。两个独立索引共享 E5 编码缓存，第二臂可能复用查询向量。机器有并发任务，耗时只描述此次运行。

## 复现与复核

运行提交 `20bd23d4368d64111de743b74aaa91f638a95076`。按[其他召回组合](omni-protocol.md#其他召回组合)使用 `--baseline hybrid-windowed-rerank --candidate hybrid-span-rerank --official-full --split dev --count 100 --budget 48000 --limit 10`，指定 multilingual-e5-small 和 bge-reranker-base。窗口宽 800 字符、重叠 160，每个来源最多 32 窗，最多 32 个来源参与窗口重排。联合区间每个通道每个来源最多 3 段，向两侧各扩展至多 1,024 字符，最多评估 160 个查询与区间对。

官方配置 `Conflict_Resolution/Factconsolidation_sh_32k.yaml`、数据 `Conflict_Resolution-00000-of-00001.parquet`。两臂使用 qwen38_27b_junlian_tp4、温度 0、关闭思考、官方模板与 10 token 上限。召回只使用原始问题和历史，无参考答案或分类定制提示。

在 `ab19c5e36465f5f32d9a8cc3750a13e709da3953` 上用 `merge_memoryagentbench_shards.py --regrade` 重算 200 份原生 substring_exact_match，逐题记录与原回执一致。核对了题目全集、模型清单、运行入口和旧版哈希确定的两臂先后顺序，无整题重试记录。旧回执未保存原文区间与上下文指纹，无法逐字重建交付内容。[多跳 64K 留出](memoryagentbench-factcon-sh32k-windowed-dev-v1-report.md)检验的是窗口策略与 BM25，不能用来证明本次区间策略相对窗口策略的迁移收益。

| 14 服务器 receipts 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-sh32k-source-order-panel-v1.json | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| memoryagentbench-factcon-sh32k-span-vs-window-dev-v1.json | `e144d9ac46a39dd0c082e4e7a661e12285efa0e76641c211e9d95429001234f7` |
| memoryagentbench-factcon-sh32k-span-vs-window-dev-v1-audit.json | `e18188a747904bb46fe66df820a20be1dc2c6aaa42b66b6f4c8104a21bb4c27e` |
