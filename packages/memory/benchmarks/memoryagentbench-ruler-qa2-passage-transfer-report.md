# RULER QA2 421K 关联片段跨任务复测

按[预先登记的规则](omni-protocol.md#有序词对的开发对照与跨任务复测)从[两组开发对照](memoryagentbench-bigram-dev-report.md)选出仅词项的 `hybrid-session-compose`，在 14 服务器与原生 BM25 配对。100 对全部有效，每侧先执行 50 题。候选多答对 26 题，交付的正文更短，召回耗时明显增加。

| 方法 | 原生正确数 | 交付字符中位数 | 召回耗时中位数 | 达到回答长度上限 |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 46/100 | 35528.5 | 2.56 毫秒 | 4 |
| BestMemory 关联片段与按序交付 | 72/100 | 525 | 1865.28 毫秒 | 0 |

共同正确 43 题，BestMemory 独胜 29 题、独负 3 题，共同答错 25 题。按题配对的双侧精确 McNemar p 约为 0.00000256。100 道题共享同一份历史，统计量只描述这个面板，无法衡量跨历史的不确定性。该面板此前已用于其他方法，本次没有按其成绩调参，也未计算参考文字覆盖率。结果仍低于[公开参考](sota-reference.md#memoryagentbench)的 75%，该参考的模型和系统不同。

## 用相同问题核对复测

[此前的补查和区间选择](memoryagentbench-ruler-qa2-bm25-planned-spans-holdout-v1-report.md)也得到 72 对 46。按历史和问题索引核对，两个 BestMemory 方案的 100 份交付指纹全部不同，67 题均答对、23 题均答错，各有 5 题只有一种方法答对。BM25 两次的交付指纹和逐题判分一致，97 份回答完全相同。两轮没有增加独立历史数，也没有证明新方案优于原方案。

## 方法与复核

执行与审计提交 `c43f68d512c1cf78d49f168bb8b251d6a75cd400`。使用同一 `qwen38_27b_junlian_tp4`、温度 0、原生模板和 `substring_exact_match`，答题上限 50 token，交付上限 10 项、48000 字符。候选侧使用 E5、词项关联、模型选择和顺序组装，单批 16000 字符，选择阶段输出最多 1024 token。96 次执行模型选择，另 4 题筛选器放弃选择，保留上一步证据。召回计时包含选择模型调用，未计建库和最终答题。两侧模型开销不同，整体差异不能单独归因于某一个插件。

按[复测命令](omni-protocol.md#有序词对的开发对照与跨任务复测)设置 `CANDIDATE=hybrid-session-compose`。首次有一对在候选召回阶段超时，初次合并只取得 99 个有效配对。保留原始文件，将原始 JSON 复制到带 -retry 后缀的新文件后以相同参数续跑。核对 99 对逐行未变，恢复的 1 对保留原始尝试。对恢复后文件重新执行完整审计，重建 100 份 BM25 排序和 100 份 SDK 检索，核对筛选、区间、上下文及回答指纹，复算 200 份官方判分。回执位于 `$HOME/best-memory-eval/receipts`。

| 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-ruler-qa2-holdout-panel-v1.json | `ccf824495de8f6f48ee20959d2343783d8df3c2aa2dacf373a3485d2e8da2467` |
| memoryagentbench-ruler-qa2-passage-transfer-v1.json | `54485f1e41943e5cb64794d06ca8d47f4ff262dbb48e629fca2da7f9a718b41c` |
| memoryagentbench-ruler-qa2-passage-transfer-v1-audit.json | `3af0e9784f8cc64543e5f321b0d88a3ae2c592636667313e1a002de59404d1b5` |
| memoryagentbench-ruler-qa2-passage-transfer-v1-retry.json | `e8f4e4d6a7b13cc0e7943c440dd7c259688e02021d0e45efc32dca3c914fecff` |
| memoryagentbench-ruler-qa2-passage-transfer-v1-retry-audit.json | `88f4ae17f1c54e155ff19d1176d7744b40c26ea762f428e942fdc87e57da9314` |
