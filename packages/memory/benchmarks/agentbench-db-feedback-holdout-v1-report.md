# AgentMemoryBench DBBench 执行反馈独立留出

2026-12-12 在 `192.168.110.14` 完成。两臂使用同一官方合成 MySQL 任务、原生工具和判分。MySQL 版本为 8.0.44，回答使用 `qwen38_27b_junlian_tp4`，启用思考，最多生成 8,192 token。BestMemory `trajectory-feedback` 从开发阶段的成功和失败轨迹形成技能。参照采用原生 SkillNudge。形成模型预算为 4,096 token，召回预算为 24,000 字符和 30 条证据。

| 题类 | 共同有效 | SkillNudge | BestMemory | 候选独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 149 | 106/149（71.14%） | 107/149（71.81%） | 9 / 8 |
| INSERT | 53 | 30/53 | 31/53 | 5 / 4 |
| UPDATE | 47 | 44/47 | 45/47 | 3 / 2 |
| 查询 | 49 | 32/49 | 31/49 | 1 / 2 |

149 道尝试全部取得双方有效判分。候选的配对差值为 +0.67 个百分点，双侧精确 McNemar `p=1.0000`。开发轮为 BestMemory 109/150、SkillNudge 108/150。 [开发报告](agentbench-db-feedback-dev-v1-report.md)

核验了开发和留出涉及的表名无交集，留出题序和 149 条原生双臂日志逐项匹配。BestMemory 的 150 条开发形成响应仅使用保存的原始响应离线重放，逐条核对请求指纹。留出回执中 SkillNudge 冻结状态与开发结束时一致，两臂均使用固定记忆。

## 复现

冻结提交 `4da8d153fc561824453e1be206f9aa85d38ccdb5`。沿用开发环境并传入 `--memory-profile trajectory-feedback --baseline skill_nudge --formation-max-tokens 4096 --split holdout --training-receipt "$B/receipts/agentbench-db-feedback-dev-v1.json"`，写入独立回执。MySQL 镜像 ID 为 `sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63`。 [原生评估入口](omni-protocol.md#agentmemorybench-dbbench-标准任务)

| 回执或复现资产 | SHA-256 |
| --- | --- |
| `agentbench-db-feedback-dev-v1.json` | `1ed560dc10e6d9a51e411c44ba4a3fa222af945a152431a0f75b36c07a92fbb8` |
| `agentbench-db-feedback-holdout-v1.json` | `0487d8bde92a7d831b032491e473643f8c2a4d85290837893d481a6bce4df50a` |
| `agentbench-db-feedback-holdout-v1.log` | `8f68e09d66b2ed7d8d26771ad8a98c492d8b3919eb58cd2c0ffb145362d031cd` |
| `agentbench-db-panel-v1.json` | `a4a8ead98c97de55d4f72350dc62f2f00a0c1a1226b9cc6a1f795a0cca09e3ec` |
| 官方 `standard.jsonl` | `cf8dec6fb8051f46e6171136824aaa8b8707c3affbb3185c0bad2b39bc6b71e2` |
