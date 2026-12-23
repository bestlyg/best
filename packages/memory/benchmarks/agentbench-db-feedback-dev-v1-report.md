# AgentMemoryBench DBBench 执行反馈开发评估

2026-12-12 在 `192.168.110.14` 完成。两臂使用官方合成 MySQL 标准任务、相同的原生评分与工具、Qwen3.8 27B、8192 token 思考回答、4096 token 非思考形成模型。参照为原生 SkillNudge。候选 `trajectory-feedback` 根据实际任务结果记录成功和失败经历，用通用 Curator 形成技能，召回限定为 Skill 层，证据预算为 24,000 字符和 30 条。

| 题类 | 共同有效 | SkillNudge | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 150 | 108/150（72.00%） | 109/150（72.67%） | 9 / 8 |
| INSERT | 46 | 29/46 | 27/46 | 3 / 5 |
| UPDATE | 53 | 45/53 | 45/53 | 2 / 2 |
| 查询 | 51 | 34/51 | 37/51 | 4 / 1 |

151 道尝试中 1 道缺少双臂有效成绩。候选配对差值为 +0.67 个百分点，双侧精确 McNemar `p=1.0000`。按预先冻结的方案，使用两臂完整开发结束时的记忆状态，在 149 道表隔离任务上验证泛化。在线开发结果仅代表该题序下的形成过程。

## 复现

冻结提交 `4da8d153fc561824453e1be206f9aa85d38ccdb5`。以 [DBBench 原生协议](omni-protocol.md#agentmemorybench-dbbench-标准任务) 为入口，指定 `--memory-profile trajectory-feedback --baseline skill_nudge --formation-max-tokens 4096`。镜像固定为 `sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63`。留出追加 `--split holdout --training-receipt "$B/receipts/agentbench-db-feedback-dev-v1.json"`，输出使用独立文件。

| 文件或执行组件 | SHA-256 |
| --- | --- |
| `agentbench-db-panel-v1.json` | `a4a8ead98c97de55d4f72350dc62f2f00a0c1a1226b9cc6a1f795a0cca09e3ec` |
| `agentbench-db-feedback-dev-v1.json` | `1ed560dc10e6d9a51e411c44ba4a3fa222af945a152431a0f75b36c07a92fbb8` |
| 官方 `standard.jsonl` | `cf8dec6fb8051f46e6171136824aaa8b8707c3affbb3185c0bad2b39bc6b71e2` |
| 原生运行入口 | `1a295e8794989a59f01cd2671c76094895c9fbcfde734d4f0dc869f8284385fb` |
