# FactCon 单跳 32K 的规划输入对照

2026-12-12 在 14 服务器上完成 100 道共同有效题。两臂各答对 28 题。改变规划模型看到的摘录位置影响了补查决策，100 道题中没有一道改变最终交付的上下文指纹。该组合不进入独立留出。

| 规划摘录 | 触发补查 | 答对 | 召回耗时中位数 | 交付来源中位数 |
| --- | ---: | ---: | ---: | ---: |
| 原文开头 | 69/100 | 28/100 | 6,772 ms | 3 |
| 最佳命中附近 | 55/100 | 28/100 | 6,350 ms | 3 |

两臂都补查 46 题、都停止 22 题。仅开头臂补查 23 题，仅命中臂补查 9 题。两臂交付字符数中位数均为 34,501，99 题的回答逐字一致，所有题的布尔判分相同。逐题精确 McNemar p=1。服务器有并发负载。

原始运行使用整份来源与交叉编码器重排。一份来源既有全文又有局部命中时，合并区间可能直接覆盖整篇。补查产生额外区间，也可能不改变交付内容。此版本只保留最终上下文指纹，无法逐题从原文重建每次区间选择。另一轮[区间融合与补查对照](memoryagentbench-factcon-sh32k-planned-spans-dev-v1-report.md)检查了实际交付的原文范围。两轮的检索和排序配置不同，无法把分数差全部归因于规划输入。

## 复算

答题冻结提交 `0372cdf9e847ae5746a8af5d458cb3631c0ce89d`。按[协议](omni-protocol.md#memoryagentbench-官方-eventqa-对照)使用 `Factconsolidation_sh_32k.yaml`，`--official-full --split dev --count 100 --baseline hybrid-planned-rerank --candidate hybrid-planned-match-rerank --reranker-dir "$B/models/bge-reranker-base" --budget 48000 --limit 10`。同一份开发历史，E5、BGE、qwen38_27b_junlian_tp4、原始答题和评分模板一致。每臂先行 50 次。两臂都允许一次补查，至多 8 份摘录，每份至多 512 字符。

首次 2 道题遇到 APITimeoutError。等进程退出后复制答题回执，使用同一提交和参数对副本续跑。两题原始双臂输出保存在 previous_attempts，原来 98 份有效配对内容不变。使用 `633ccd933e10f8f7ebfb1e6818e6811d0a5dfc29` 的 `merge_memoryagentbench_shards.py --regrade` 对续跑后的全部 200 份回答调用官方 substring_exact_match，判分及指标均一致。

| 14 服务器 receipts 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-sh32k-source-order-panel-v1.json | `88ad45225ab320f48c3b890f5d567be693fa5ad51ea9711a2ad0432b10943dc0` |
| memoryagentbench-factcon-sh32k-planner-focus-dev-v1.json | `e0ef61cf1be61bacf6567d0db86dda1fe72d8a46fda6306ddfc169ac41bb6969` |
| memoryagentbench-factcon-sh32k-planner-focus-dev-v1-retry.json | `af0c989058083f057d8bb0f5935790f488eaf786425325a30df359c3099ffc60` |
| memoryagentbench-factcon-sh32k-planner-focus-dev-v1-retry-audit.json | `b50026f106e611f6e709d0838745575a758df1483cbe0010d7b7ae2df6bb9918` |
