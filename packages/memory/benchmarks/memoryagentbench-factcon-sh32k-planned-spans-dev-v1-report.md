# FactCon 单跳 32K 的跨区间补查

2026-12-12，14 服务器完成 100 道共同有效配对。开启一次可选补查后，BestMemory 答对 78 题，单轮检索答对 73 题。两臂使用相同的区间选择器。**保留补查为可选插件，进入独立迁移验证。** 这轮只比较内部配置。

| 交付给答题模型的上下文 | 题数 | 单轮答对 | 允许补查答对 | 补查独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 100 | 73 | 78 | 6 / 1 |
| 不同 | 53 | 35 | 39 | 5 / 1 |
| 相同 | 47 | 37 | 38 | 1 / 0 |

候选实际发起 54 次补查，其中 53 题交付的原文区间与上下文指纹都发生变化。相同上下文下有一次模型输出和判分变化，不能把净增的 5 题全部归因于检索。分组按运行后的证据变化划分，只用于诊断。整轮精确 McNemar p=0.125，100 题共享同一份历史且已用于多个开发对照，不构成跨历史优势或公开排名证据。

单轮和补查的召回耗时中位数分别为 123.78 和 656.79 ms。两臂的来源数中位数均为 9，证据字符数中位数分别为 47,905.5 和 47,895.5。运行时有其他并发任务。两臂分别先行 50 次，回执没有整题重试记录。

## 冻结与复算

运行版本 `f7faf3a6c0b5fd655047105982ef14ca1a5a6f40`，审计版本 `83387c52370b882edc1d9f542ec346420c3ade74`。按[运行和回放命令](omni-protocol.md#补查是否改变交付内容)在不同检出目录下执行。两臂均采用 E5、文档 BM25、跨通道区间融合、48,000 字符和 10 个来源上限。候选额外启用命中位置取样的规划插件，最多两轮。使用 qwen38_27b_junlian_tp4，温度 0、关闭思考、原生答题上限 10 token、官方模板和 substring_exact_match。未给规划器、召回或生成传入参考答案。

全部 200 份上下文从官方原始分块和交付区间还原，字符数与 SHA-256 一致，官方评分复算一致。另核对执行次序、题目全集、运行入口和模型指纹。

| 14 服务器 receipts 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-sh32k-source-order-panel-v1.json | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| memoryagentbench-factcon-sh32k-planned-spans-dev-v1.json | `eb1ac6a36e5b8d9c72fa7d1efc9f306263b6568842f05bbcd70dd9d319e72aa2` |
| memoryagentbench-factcon-sh32k-planned-spans-dev-v1-audit.json | `e84515d0437e0f3f2ba4b179817be8d863269fcd8a5f9518c987e3113aade200` |

## 跨任务留出

[QA1 完整复核](memoryagentbench-ruler-qa1-planned-spans-holdout-v1-report.md)中两臂各答对 86/100，补查未产生净增益。

FactCon 多跳 32K 与单跳 32K 的原文存在包含关系。EventQA 128K 新候选面板与该系列其他长度的上下文也存在包含关系。两者均不用于检验这次改动的独立迁移。

采用官方 `Accurate_Retrieval/Ruler/QA/Ruler_qa1_197k.yaml` 的全部 100 道问题，原生分块为 50 段。与 FactCon 单跳 32K、EventQA 64K 和完整长度逐一比较，问题文本没有交集，完整上下文没有相互包含。此检查不排除局部语句重叠。保留相同运行提交、策略、模型和检索预算。使用该任务原生模板与 50 token 答题上限。

沿用上述执行命令，数据文件改用 `Accurate_Retrieval-00000-of-00001.parquet`，传入 `--split holdout --official-full --count 100`。题单 `memoryagentbench-ruler-qa1-holdout-panel-v1.json` 的 SHA-256 为 `280491a4fdfa6efac3859cd6d51f2c133e3eddc9c44077ead80290ca20d1d874`。回执 `memoryagentbench-ruler-qa1-planned-spans-holdout-v1.json` 单独保存。该任务只有一份历史，不能据此推广到多历史任务。
