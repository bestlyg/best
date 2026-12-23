# MemoryAgentBench 独立留出及跨任务迁移配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14）。完整来源配置在 EventQA 开发面板冻结后执行留出及两个独立官方子任务。两臂均使用各任务原生数据、4096 token 分块、RAG 答题模板、官方评分、相同 Qwen3.8 27B、temperature=0、非思考、48,000 字符预算和 limit=10。

## 共同有效配对

| 官方任务 | 题数 | BM25 | hybrid-full-source | 差值 | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| EventQA 64K 独立历史留出 | 120 | 118/120 (98.33%) | 117/120 (97.50%) | -0.83 pp | 0/1 |
| FactConsolidation SH 64K 全量独立任务 | 100 | 57/100 | 54/100 | -3.00 pp | 14/17 |
| ICL Banking77 全量独立任务，官方 exact match | 100 | 0/100 | 0/100 | 0.00 pp | 0/0 |

三轮均无无效配对。EventQA、FactConsolidation、ICL 的双侧精确 McNemar p 值分别为 1.0000、0.7201、1.0000。EventQA 开发轮次的 119/120 小幅领先未在独立历史留出复现；完整来源召回未超过 BM25。FactConsolidation 和 ICL 也是冻结候选的独立任务验证，不能用于宣称同任务开发后的独立泛化。

## ICL 声明格式诊断

官方 RAG 模板要求 `label: <数字>`，而官方 README 明确说明带前缀格式与严格 exact match 的差异。两臂全部 100 个回答均遵守声明格式；各自官方主分数仍为 0。以完整数值标签语法解析后调用原始 `calculate_metrics` 得到 BM25 96/100、hybrid-full-source 92/100。这是独立诊断，正式结果保持上表。诊断 SHA256 `b97193573f155355076447b5b7c6bd4bafe4f7e3fa2264365e216428e53cebed`。

## 可复现回执

| 回执（`$HOME/best-memory-eval/receipts/`） | SHA256 |
| --- | --- |
| `memoryagentbench-eventqa-full-source-holdout-v2.json` | `dc4b234ae1107dccf2649af3e5c0b35d708bec5fd20aa8d0ef95957ae994dadc` |
| `memoryagentbench-conflict-sh64k-transfer-v1.json` | `7513059196038150604004e9fcafa40ba5d96e7fe0b19d946bf354434e1077f7` |
| `memoryagentbench-icl-banking77-transfer-v1.json` | `7f33e90c49dcfb90057778f3be130145acee3d056b336d9fa0a765851511286f` |
| `memoryagentbench-icl-banking77-format-diagnostic-v1.json` | `b97193573f155355076447b5b7c6bd4bafe4f7e3fa2264365e216428e53cebed` |

EventQA 留出使用冻结提交 `3ae5e1c3e94419aa4559c3eb388bbab93085569e`、面板 `49d19ff6ba22e03edfcfbdd7a1151915d87de61af6ce3c6f9e41437ad6c44610`。两个完整迁移任务使用 `aee9bf287d450076b0cbcea452b3e7d264c9ea02`（召回及形成引擎同一版本，增加全量面板和无效配对重试审计），对应面板 SHA256 `a8e74cb83de399a6684dda38f985f891e9676543e2b7d207a56224599657ce76`、`d9c695ebd3a0acb44fd835ca22cd12abfd2a61a3d1b8390061c03ed20574c75b`。官方生成上限分别为 40、10、20 token，主指标按官方任务定义。完整复现命令见 [评估协议](omni-protocol.md)。

当前结果没有建立 MemoryAgentBench 的 SOTA 优势。后续机制决策使用独立开发任务，保留上述留出结果。
