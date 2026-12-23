# DBBench 均衡调度与冻结记忆留出复测

2026-12-13，14 服务器。149 题中 147 对有效。**BestMemory 106/147（72.11%），原生 SkillNudge 114/147（77.55%）**。相差 −5.44 个百分点。该配置在本轮落后，不能作为达到公开最优的证据。

## 配对结果

| 任务 | 共同有效 | SkillNudge | BestMemory | BestMemory 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| INSERT | 51 | 38 | 33 | 0 / 5 |
| UPDATE | 47 | 45 | 42 | 0 / 3 |
| 查询 | 49 | 31 | 31 | 1 / 1 |
| 合计 | 147 | 114 | 106 | 1 / 9 |

两侧同时答对 105 题，同时答错 32 题。SkillNudge 有 2 条 `task error` 无布尔判分，两侧都排除这两题。149 题先行方为 BestMemory 75 次、SkillNudge 74 次，有效题分别 75 和 72 次。双方原生交互耗时中位数为 9.34 秒和 14.52 秒，助手动作中位数为 3 和 4。耗时含共享服务等待。

逐题双侧精确 McNemar p = 0.0215。按[开发报告](agentbench-db-ranked-balanced-dev-report.md)的方法对有效题涉及的 134 张表重采样，差值的描述性 95% 区间为 −9.72 到 −1.39 个百分点。这是已在其他配置评估过的面板，未对多次比较校正，不用这次结果挑选参数。

## 训练和读取边界

[开发轮](agentbench-db-ranked-balanced-dev-report.md)有 151 题，和留出的 135 张表无交集。两侧恢复同一轮各自的最终记忆。149 道留出任务均无形成记录。复核器核对训练回执摘要、运行协议与基线状态，按原顺序重放 151 次 BestMemory 形成请求，重建两条版本 1 的技能。149 次检索都返回这两条，交付增加的字符数中位数与最大值均为 1089。只改变排名无法改变本轮可用的技能集合。该旧回执没有记录注入后首轮请求的摘要，因此只能确认冻结代码的重建结果，不能证明每次模型调用都收到了这些文本。

## 原生复核和复现

按[均衡调度协议](omni-protocol.md#dbbench-双方平衡先行与原生复核)，答题与形成运行器为 `062014101cc97c2c10af162efdabb9327621e259`，AgentMemoryBench 为 `9dfda8dede15bf16518524e4614ed89344795413`。同一 MySQL 8.0.44 镜像、相同工具和官方判分，模型 `qwen38_27b_junlian_tp4`。回答上限 8192 token，记忆预算 24000 字符、最多 30 条。

首轮复核器 `f40212d` 在任务 45 的第 2 个动作后停止。`cd8755d` 将差异定位到位置 5 的工具内容。MySQL 在列名错误中保留了随机数据库名。复核器 `6ca47585104de0eb9b51bf0e4280301668e28554` 只从工具错误的限定名恢复符合生成格式且唯一的临时库标识，使用全新隔离实例重新生成观察。没有改写历史消息、跳过差异或修改得分。全轮重放已逐字核验 **296 条有判分轨迹的 1225 个动作和终态**。另两条无分数的轨迹未计入核验。此前开发轮发现的无排序查询行序不稳定风险仍存在。

沿用协议里的 `B`、`V`、`U`、`D`、`P`、`PYTHONPATH`，在运行器的冻结检出执行。输出文件需要使用新路径。记忆重建使用能读取该版回执的 `073e18d30ebe9c500d047996b780286c861d8ddc`。

```bash
R="$B/receipts/agentbench-db-ranked-balanced-holdout-v1"
T="$B/receipts/agentbench-db-ranked-balanced-dev-v1.json"
AUDITOR="$B/checkouts/evolution-6ca4758510/benchmarks/replay_dbbench.py"
REPLAY="$B/checkouts/evolution-073e18d30e/benchmarks/replay_trajectory_memory.py"
export PYTHONPATH="$PYTHONPATH:$(dirname "$AUDITOR")"
"$V" -P "$AUDITOR" --agentbench "$U" --dataset "$D" --panel "$P" \
  --image sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63 \
  --receipt "$R.json" --training-receipt "$T" --output "$R-native-recheck.json"
"$V" -P "$REPLAY" --receipt "$R.json" --training-receipt "$T" \
  --native-audit "$R-native-recheck.json" --output "$R-memory-recheck.json"
```

原件位于 14 服务器的 `$HOME/best-memory-eval/receipts`，文件名前缀同上方 R。

| 文件 | SHA-256 |
| --- | --- |
| 训练回执 | `d083d2a681cf72b08b53b13f17b067e1683a7bb00ef8847219e7ffbab4ea9a32` |
| 题单 | `a4a8ead98c97de55d4f72350dc62f2f00a0c1a1226b9cc6a1f795a0cca09e3ec` |
| `.json` | `02ecf22a2c3f2538c8268c1522db3ed61a2a75252c910c9347394f33aed3a002` |
| `-native-audit.json` | `7473767df11d7bce8271feaaa3ad9642b40de067720eee6254eaa8a6661573b1` |
| `-memory-audit.json` | `789f8e492ede7b59fc5a08f6b839df5d2b666f18dcc2247f25629e8371aa5126` |
