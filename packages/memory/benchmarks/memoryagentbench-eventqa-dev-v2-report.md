# MemoryAgentBench EventQA 64K 完整来源召回配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14）。沿用第一轮 [官方配对协议](memoryagentbench-eventqa-dev-v1-report.md) 的数据、开发面板、模型和生成设置。两臂重新执行；候选仅切换向量匹配后的完整来源返回配置，分块、索引、排序及官方问题与评分保持原策略。

- best-memory `3ae5e1c3e94419aa4559c3eb388bbab93085569e`，runner SHA256 `8f530639d9f619269c92b56a5dfb47a05ac2c17a4c688b4e58047ca58a6aa433`，共享召回适配器 SHA256 `7c513ba64954d178d2a5c562b0f4c549e12799c4297166a45e43ff7e090ba44f`。
- 冻结面板 SHA256 `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610`。
- 原始回执 `$HOME/best-memory-eval/receipts/memoryagentbench-eventqa-full-source-dev-v2.json`，SHA256 `d5adcf724c947f747c0c4cb6d2fcba212cf262e7f67544f867796ef8edb684fb`。

## 同环境配对

120 道尝试题，120 道共同有效，0 道无效。

| 指标 | BM25 | best-memory hybrid-full-source |
| --- | ---: | ---: |
| 官方准确率 | 118/120 (98.33%) | 119/120 (99.17%) |
| EventQA Recall | 118/120 | 119/120 |
| Exact Match | 118/120 | 119/120 |
| 平均实际上下文字符数 | 34,683 | 35,801 |
| 平均入选来源数 | 2 | 3 |

候选独胜 1 道、独负 0 道，配对差值 +0.83 pp，双侧精确 McNemar p=1.0000。候选相较第一轮向量区间模式的 113/120 改善到 119/120，同轮 BM25 分数一致。现有证据表明完整来源召回在本开发面板中更充分利用统一字符预算。

在本轮结果后冻结 `3ae5e1c`、`hybrid-full-source`、原生 4096 token 分块、48,000 字符预算、limit=10 及官方回答设置，直接执行独立的两份历史、120 道留出题。留出回执 `memoryagentbench-eventqa-full-source-holdout-v2.json`，使用 `--split holdout --candidate hybrid-full-source` 与独立输出复现。留出完成前不作 SOTA 声明。
