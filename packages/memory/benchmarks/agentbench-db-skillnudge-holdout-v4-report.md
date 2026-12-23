# AgentMemoryBench DBBench 独立留出配对评估

2026-12-12，在 192.168.110.14（T440-14）完成。参照臂采用原生 SkillNudge，候选采用 `trajectory-skill`。两臂使用同一官方合成 MySQL 任务、原生工具与评分、qwen38_27b_junlian_tp4、8192 token 思考回答。MySQL 版本为 8.0.44，镜像 ID 为 `sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63`。

- 原始回执 `$HOME/best-memory-eval/receipts/agentbench-db-structured-holdout-v4.json`，SHA256 `bba9b357d8087636a49a52315b67e4e1865daa94a967ec7ac452607eebe6267b`。
- 冻结训练回执 SHA256 `49f55a12bfcdbd94a0e599cb24e40530732744a16b3df45d122571753ff60020`。面板 SHA256 `a4a8ead98c97de55d4f72350dc62f2f00a0c1a1226b9cc6a1f795a0cca09e3ec`。逐题核验了官方面板身份和顺序，开发及留出涉及的表名无交集。
- 两臂从开发回执恢复冻结记忆。留出回执没有新增形成响应，SkillNudge 状态与开发结束时一致。两轮的引擎、适配器、评估脚本、数据和运行环境指纹一致。 [开发评估与冻结提交](agentbench-db-skillnudge-dev-v4-report.md)

| 官方题类 | 共同有效 | SkillNudge | best-memory | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 149 | 118/149（79.19%） | 116/149（77.85%） | 6/8 |
| INSERT | 53 | 41/53 | 39/53 | 3/5 |
| UPDATE | 47 | 45/47 | 45/47 | 1/1 |
| aggregation-AVG | 5 | 4/5 | 4/5 | 0/0 |
| aggregation-MAX | 4 | 1/4 | 1/4 | 0/0 |
| aggregation-MIN | 5 | 4/5 | 5/5 | 1/0 |
| aggregation-SUM | 4 | 2/4 | 2/4 | 0/0 |
| comparison | 10 | 7/10 | 7/10 | 1/1 |
| counting | 8 | 2/8 | 2/8 | 0/0 |
| other | 7 | 7/7 | 7/7 | 0/0 |
| ranking | 6 | 5/6 | 4/6 | 0/1 |

已尝试 149 道，共同有效 149 道。候选差值 -1.34 个百分点，双侧精确 McNemar p=0.7905。开发轮两臂均为 110/151，本轮独立复验未证实候选有优势。此前冻结的 `trajectory-feedback` 分别保留成功和失败轨迹，并以新的开发回执评估。 [执行反馈评估协议](omni-protocol.md#agentmemorybench-dbbench-标准任务)

复验使用原开发冻结提交 `2a77e71d67646b2c84c5b1e190657b23c61bba91` 和相同命令，增加 `--split holdout --training-receipt "$B/receipts/agentbench-db-structured-dev-v4.json"`，并使用独立输出路径。 [原生 DBBench 入口](omni-protocol.md#agentmemorybench-dbbench-标准任务)
