# AgentMemoryBench DBBench 标准任务第一轮远程评估

2026-12-11，远程服务器 192.168.110.14。

- best-memory `a0d6de1b101a237ed77a65cfffc2a6af6f541621`；AgentMemoryBench 官方仓库 `9dfda8dede15bf16518524e4614ed89344795413`。直接调用官方 `DBBenchTask.start_sample`、工具定义和结果评分器。
- 官方标准合成 MySQL 数据 SHA256 `cf8dec6fb8051f46e6171136824aaa8b8707c3affbb3185c0bad2b39bc6b71e2`，表级分隔的冻结面板 SHA256 `a4a8ead98c97de55d4f72350dc62f2f00a0c1a1226b9cc6a1f795a0cca09e3ec`，开发 151 道、留出 149 道。
- MySQL 8.0.44，镜像 ID `sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63`。每臂每题独立合成数据库，容器仅通过私有 Unix socket 连接，模型账号限制在本库数据查询和行级修改。官方解析器对字面量使用 `ast.literal_eval`，两臂沿用相同评分。
- 相同 qwen38_27b_junlian_tp4、temperature=0、8192 token 原生思考，官方 max_round=15。候选使用默认全文召回与成功轨迹形成，无独立向量模型；budget=24,000 字符，limit=30。每题两臂完成后，成功历史才加入候选记忆。对照为官方无记忆模式。
- Harness SHA256 `a649dd8037ecae6daa7db0ad6f85e5061b0e0b90c53a562c5d97619d886a4b35`，Adapter SHA256 `259b9e580628cd412508224c79190f9838ae584a9568470cbcd960fd85aee5c5`，engine tree SHA256 `ea8ea45b27b9882c5e94ac94dbebba3a25d21b024a4a11edbc5315b2d21e0593`。
- 原始回执 `$HOME/best-memory-eval/receipts/agentbench-db-dev-v1.json`，SHA256 `dfdc83846826de833f2e45fc4d7d95988f93b7179a6c5be59a028cb0b72f9a5f`。

## 配对结果

尝试 151 道，共同有效 151 道，无效 0 道。候选累积 111 条成功轨迹。

| 官方题类 | 有效 | 无记忆 | best-memory | 候选独胜/独负 |
| --- | ---: | ---: | ---: | ---: |
| 全部 | 151 | 109/151 (72.19%) | 111/151 (73.51%) | 6/4 |
| INSERT | 47 | 30/47 | 33/47 | 4/1 |
| UPDATE | 53 | 46/53 | 45/53 | 1/2 |
| aggregation-AVG | 3 | 3/3 | 3/3 | 0/0 |
| aggregation-MAX | 4 | 2/4 | 2/4 | 0/0 |
| aggregation-MIN | 3 | 3/3 | 3/3 | 0/0 |
| aggregation-SUM | 4 | 2/4 | 2/4 | 0/0 |
| comparison | 7 | 2/7 | 2/7 | 0/0 |
| counting | 9 | 6/9 | 6/9 | 0/0 |
| other | 10 | 7/10 | 8/10 | 1/0 |
| ranking | 11 | 8/11 | 7/11 | 0/1 |

候选配对差值 +1.32 pp，精确双侧 McNemar p=0.7539。提升很小，未建立稳定增益或 SOTA。独立留出未评分。

下一轮独立候选从成功经历直接提炼通用技能，使用官方 `EvidenceCurator` 的跨层配置。提交 `08004e8` 的远程三题冒烟两臂均有效，形成模型响应记录数分别为 1、1、0，使用冻结的形成响应在无有效模型凭据时成功重放。相关冒烟回执 SHA256 `6073c843a4986a62e6f0332ed18687618fc7e464d855ba11c9b104113c53b0b4`。冒烟不计入正式配对分母。

复验使用 [DBBench 原生协议](omni-protocol.md) 与本报告提交、同一冻结面板及原始镜像。后续需完成技能形成和原生记忆机制对照，再执行独立留出。
