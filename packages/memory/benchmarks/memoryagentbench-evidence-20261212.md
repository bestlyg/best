# MemoryAgentBench 证据组织对照

2026-12-12 在 14 服务器完成三轮。模型为 qwen38_27b_junlian_tp4，预算 48,000 字符、最多 10 个来源。各轮的基线与候选使用相同官方问题、回答模板和评分函数。以下分数来自同环境对照，尚未验证公开榜单领先。

## 摘要复测

| 方法 | 共同有效 | 平均原生 F1 | 召回中位数 |
| --- | ---: | ---: | ---: |
| 原生 BM25 | 100 | 7.45% | 92 ms |
| 有序概览 ordered-overview | 100 | 16.82% | 14 ms |

有序概览按原文位置分配摘录，使用 800 字符窗口，每来源最多 16 个区间。概览侧 71 胜、15 负、14 平，配对差 +9.37 个百分点。以原文为单位重采样，95% 区间为 [+6.80, +12.08] 个百分点。耗时只计召回。对需要覆盖全文的请求，可在宿主选择概览插件。

[上轮](memoryagentbench-infbench-summary-transfer-v1-report.md)与本轮的 100 个历史和题目标识逐一相同。即使回执保留原面板的 holdout 名称，也只能作复测。不能把本轮和上轮的候选分差全部归因于概览。冻结版本 `8862fa137f30c3fc19bff20169c5e45a19e6dc1c`，按[摘要复核命令](omni-protocol.md#有序来源概览与摘要复核)重新运行。重建了 100 次 BM25 检索，复算了 200 份原生 F1，复用原裁判输出。

## 跨轮融合开发对照

固定提交 `38bfd00234a163d1dd4c9dfc070d3c765647eb5e`，两臂均独立规划，最多补查一次。参见[面板、配置和诊断方法](omni-protocol.md#跨轮融合的同环境对照)。未按题型切换策略。

| 开发面板 | 共同有效 | 默认 RRF | 轮间交替 | 交替独胜 / 独负 | 召回中位数，默认 / 交替 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 单跳 32K | 100 | 78 | 77 | 3 / 4 | 527 / 506 ms |
| EventQA 64K | 120 | 119 | 119 | 0 / 0 | 882 / 861 ms |

| 面板 | 规划输入不同 | 同输入响应不同 | 同规划区间变化 | 仅顺序变化 | 同规划同交付 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon | 0 | 2 | 28 | 17 | 53 |
| EventQA | 0 | 10 | 106 | 4 | 0 |

两组双侧精确 McNemar p 均为 1。FactCon 只有一份历史，EventQA 有三份，不能把同一历史下的题目视作独立文档。FactCon 有两题在相同上下文下判分不同。EventQA 每题的上下文都发生变化，正确与否逐题相同。交替融合保留为可选插件，不替换默认 RRF。

首次分别有 5 和 1 个配对出现 APITimeoutError。在独立副本上只重跑无效配对。按历史和题号比对，所有原有效行不变，重试行的 previous_attempts 与原始两臂一致。核对执行顺序后，按官方输入重建上下文并复算 200 和 240 份原生 substring_exact_match。

## 回执索引

文件位于 14 服务器 `$HOME/best-memory-eval/receipts`。复算使用 `c38d4dc731` 的合并器，原回执与审计回执分别存放。

| 文件 | SHA-256 |
| --- | --- |
| memoryagentbench-infbench-summary-overview-repeat-v1.json | `c484d3553424c6e02c0fdc3be06c753113fdbd18cba2fb8b9e85b9d78bbc8ff5` |
| memoryagentbench-infbench-summary-overview-repeat-v1-audit.json | `c293159197d7490021b74b3e444f74d1f74e822799bb548a0d229a8dad2ae774` |
| memoryagentbench-factcon-sh32k-interleave-dev-v1.json | `6996aa3c413f6eba5303815fcede8cb2d0ae50d05c8bed909f24e433839c6328` |
| memoryagentbench-factcon-sh32k-interleave-dev-v1-retry.json | `8a372659f7afd288cddba7e247e95bbb13d3d02d6ca71a5b433aee050539695f` |
| memoryagentbench-factcon-sh32k-interleave-dev-v1-retry-audit.json | `c2d82b30462677d2b69c7e36f61f173949fab4079d053d8f2a9693e5433028c1` |
| memoryagentbench-eventqa-interleave-dev-v1.json | `1feb2fe3254dfe0d882359ab4b02ae2d3a0db25f329efab6b03e744c9f2c902c` |
| memoryagentbench-eventqa-interleave-dev-v1-retry.json | `0caadb455af9ddcf87adb870209d8ff4a04ee44f6887ad5c97ea21ca221abc0e` |
| memoryagentbench-eventqa-interleave-dev-v1-retry-audit.json | `8188f9a1fbd60bc90554e6973d3395ed219a0153787e0165a1202ca3a1085302` |
