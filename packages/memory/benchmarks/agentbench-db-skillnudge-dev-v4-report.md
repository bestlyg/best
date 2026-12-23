# AgentMemoryBench DBBench 原生 SkillNudge 配对评估

2026-12-11，远程服务器 192.168.110.14（T440-14）。沿用 [标准数据库评估](agentbench-db-native-v1-report.md) 的官方源数据、151/149 道表身份隔离面板、MySQL 8.0.44 独立任务库、官方评分与 qwen38_27b_junlian_tp4、8192 token 原生思考回答设置。本轮对照为上游 `SkillNudgeMemory`，候选为结构化 `EvidenceCurator` 的 `trajectory-skill`（成功经历派生技能）。两臂形成模型与上限一致，原生回答提示和任务反馈保持相同协议。

- best-memory 冻结运行提交 `2a77e71d67646b2c84c5b1e190657b23c61bba91`，harness SHA256 `d8f5d87825643916880b06cdbdaf38e50bf5119a773f39f7ff9d960a0f16ed9f`，adapter SHA256 `66df16885461bc69e593ead47c9b21fbcfc3af847e34a7ead2cbccd0a743903d`，engine tree SHA256 `62e256981e724c5d37e0c86a1d3108648b359d9275dbdce1b7ecfd64a259007d`。
- 面板 SHA256 `a4a8ead98c97de55d4f72350dc62f2f00a0c1a1226b9cc6a1f795a0cca09e3ec`，候选 24,000 字符预算、limit=30，形成 4096 token。
- 回执 `$HOME/best-memory-eval/receipts/agentbench-db-structured-dev-v4.json`，SHA256 `49f55a12bfcdbd94a0e599cb24e40530732744a16b3df45d122571753ff60020`。

| 官方题类 | 共同有效 | SkillNudge | best-memory | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 151 | 110/151 (72.85%) | 110/151 (72.85%) | 9/9 |
| INSERT | 47 | 28/47 | 32/47 | 7/3 |
| UPDATE | 53 | 47/53 | 44/53 | 0/3 |
| aggregation-AVG | 3 | 3/3 | 3/3 | 0/0 |
| aggregation-MAX | 4 | 2/4 | 2/4 | 0/0 |
| aggregation-MIN | 3 | 3/3 | 3/3 | 0/0 |
| aggregation-SUM | 4 | 2/4 | 2/4 | 0/0 |
| comparison | 7 | 2/7 | 2/7 | 0/0 |
| counting | 9 | 7/9 | 6/9 | 0/1 |
| other | 10 | 8/10 | 9/10 | 1/0 |
| ranking | 11 | 8/11 | 7/11 | 1/2 |

151 道共同有效、0 道无效，配对差值 0 pp，精确双侧 McNemar p=1.0000。两种形成策略总体相同，尚未证实稳定优势。冻结此版本和两臂开发状态，使用 `--split holdout --training-receipt "$B/receipts/agentbench-db-structured-dev-v4.json"` 对独立 149 道任务执行复验，留出期间不更新记忆。原生形成响应及 SkillNudge 状态从原回执恢复。 [独立留出结果](agentbench-db-skillnudge-holdout-v4-report.md)
