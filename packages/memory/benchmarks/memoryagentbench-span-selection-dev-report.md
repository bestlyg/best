# 同一原文内的区间选择

同一项目会有多次修订。只追加覆盖新查询词的片段，可能把后续陈述当成重复内容删掉。我们先测试这种压缩的损失，再测试只调整区间顺序、保留所有候选的策略。默认仍用原来的区间覆盖策略。

## 开发面板

[运行协议和参数](omni-protocol.md#原文区间选择对照)固定相同的文档级 BM25 和 E5 混合通道、原始分块、48,000 字符预算和最多 10 份来源。每组基线都是同轮的 hybrid-lexical-spans。14 服务器使用 qwen38_27b_junlian_tp4 和 MemoryAgentBench 官方 substring_exact_match。没有修改问答提示、读取答案调参或按题型切换插件。先后顺序按历史平衡，FactCon 两臂各先行 50 次，EventQA 各 60 次。

| 选择方式和面板 | 共同有效 | 基线正确 | 候选正确 | 独胜 / 独负 | 双侧精确 McNemar p | 上下文改变 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 查询词去重 · FactCon 单跳 32K | 100 | 75 | 57 | 7 / 25 | 0.0021 | 100 |
| 查询词去重 · EventQA 64K | 120 | 116 | 116 | 2 / 2 | 1 | 120 |
| 低频词优先 · FactCon 单跳 32K | 100 | 76 | 76 | 4 / 4 | 1 | 54 |
| 低频词优先 · EventQA 64K | 120 | 116 | 116 | 1 / 1 | 1 | 119 |

每份面板做了两次独立运行，题目相同。不能将配对数相加来扩大独立样本量。FactCon 只有一份历史，EventQA 有三份。逐题 p 值仅供描述。低频词优先的 FactCon 对照中，46 题交付上下文完全相同，其中 3 题判分仍不同。不能把每次答题变化都解释为记忆质量差异。

| 选择方式和面板 | 上下文中位数，基线 / 候选，字符 | 召回中位数，基线 / 候选，毫秒 |
| --- | ---: | ---: |
| 查询词去重 · FactCon | 47,905.5 / 8,394 | 67.10 / 80.14 |
| 查询词去重 · EventQA | 47,876.5 / 47,844.5 | 276.64 / 298.92 |
| 低频词优先 · FactCon | 47,905.5 / 47,906.5 | 80.94 / 107.88 |
| 低频词优先 · EventQA | 47,876.5 / 47,884 | 232.28 / 290.57 |

## 重复出现的查询词去了哪里

在 FactCon 开发历史的所有原始分块上，按每题的非零全局出现次数升序、词典序次序选择一个查询词，排除只出现一次的词。81 题共涉及 423 个原文位置。逐题按完整词的起止字符是否都落在同一交付区间判定。该诊断不使用标准答案。它在完整历史中统计，插件本身只在本次获准的备选区间内统计。

| 策略 | 保留的位置 | 保留该词全部位置的题数 |
| --- | ---: | ---: |
| 同轮基线 | 366 | 72 |
| 查询词去重 | 248 | 46 |
| 低频词优先 | 360 | 73 |

去重使 35 题少见到该词的部分原文位置，没有题目增加。按低频词优先时有 5 题增加，1 题减少。该计数不能确定词所在的陈述是否支持答案。扩大区间还可能在预算内挤掉其他证据。两轮选型均无充分证据替换默认策略。

## 复核

查询词去重冻结于 `6742f7e130a956d71e46e9bbc3523ee0f789f84e`，低频词优先冻结于 `d41079937dc7f4c3f51f99e34a7e9515a4557c88`。后续 `a00ce5e0efce046faf02ff940d54e8732eda3122` 修复窗口在英文单词中间截断时的错误计数，表内分数属于原运行版本。修正后从空索引重新检索 100 道 FactCon 和 120 道 EventQA 的低频词候选。所有来源、交付区间与上下文指纹一致，未重新答题。

合并器按历史和题号校验完整题单与先行分配，从原始分块重建交付文本并核对指纹，使用原生评分器复算两臂判分。四组最终回执的 880 份原生判分复算一致。低频词组 EventQA 首次有一道题在回答阶段发生 APITimeoutError，原始共同有效 119 对，两臂均答对 115 题，239 份有效判分已复算。在独立副本重跑唯一无效配对，核验其他 119 行不变，重试保留首次两臂输出，前后两侧的上下文指纹均未改变。

此外，在对应代码版本从空索引重新执行了去重组两臂、低频词组 FactCon 两臂和 EventQA 候选的召回，760 份来源序列、原文范围和上下文指纹一致。低频词组 EventQA 基线与已复现的去重组基线逐题核对，120 份完全相同。两轮 FactCon 基线上下文也逐题相同，但 3 题判分不同。

| 14 服务器 receipts 下的文件 | SHA-256 |
| --- | --- |
| memoryagentbench-factcon-sh32k-query-cover-dev-v1.json | `cd0e400af5ea9a84b6b663554f1c05bd40715eb95cf14e6caf2cd6731b88511c` |
| memoryagentbench-factcon-sh32k-query-cover-dev-v1-audit.json | `a3cc2097630f1403feb6c9f736de0eed6e8f49c1c6803661004781ceaee2b4db` |
| memoryagentbench-eventqa-query-cover-dev-v1.json | `cccffa35875491ab0d3e42a968394fc0865024ffc3a3b76de705b307919d5ae9` |
| memoryagentbench-eventqa-query-cover-dev-v1-audit.json | `d187e1386f5d6f22e0701a17c5aa02bbd0e3b3bb48f7a3bc061d0d5f9808c744` |
| memoryagentbench-factcon-sh32k-anchor-spans-dev-v1.json | `a2ae3f87b60faae25f5e493a1d1541953ef6828707efd1cffbadebe726f2625f` |
| memoryagentbench-factcon-sh32k-anchor-spans-dev-v1-audit.json | `063ca0ff5644ef37694eb9cc110427bd1787e79db19e08d32644ee958de2d15a` |
| memoryagentbench-eventqa-anchor-spans-dev-v1.json | `18fcda372808d03d12f96b2a5f1113ad779625eef93e6bcb4eecd6a96f9fca9b` |
| memoryagentbench-eventqa-anchor-spans-dev-v1-audit.json | `7d005cb745a5a9f7b69596b603702bca9038d3637067b1aa7cc4a423116a68b4` |
| memoryagentbench-eventqa-anchor-spans-dev-v1-retry.json | `303bda549b341b2e442cf00b6f05c0a01511ffda2bbb17e0570a68e3021c861c` |
| memoryagentbench-eventqa-anchor-spans-dev-v1-retry-audit.json | `777b2d6686ae1c888dee176671f8ef85a98414ded1539181863e9d342fce6cf4` |
