# DBBench 用成功操作示例补充技能的开发评估

2026-12-13，14 服务器完成 151 道共同有效配对，覆盖 130 张合成表。**BestMemory 答对 113/151（74.83%），原生 SkillNudge 答对 106/151（70.20%）**。本轮相差 4.64 个百分点，双侧精确 McNemar 检验 p = 0.0923。当前证据支持继续做表隔离复验，尚不能据此认定稳定领先或公开 SOTA。

| 官方任务 | 配对 | BestMemory | SkillNudge | BestMemory 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| INSERT | 47 | 31 | 25 | 7 / 1 |
| UPDATE | 53 | 48 | 47 | 2 / 1 |
| 其余查询 | 51 | 34 | 34 | 1 / 1 |
| 合计 | 151 | 113 | 106 | 10 / 3 |

双方均正确 103 题，均错误 35 题。所有轨迹正常结束，无缺失配对。BestMemory 先答 76 次，独赢 5、独输 2。SkillNudge 先答 75 次，BestMemory 独赢 5、独输 1。两侧动作数中位数都是 4，回执中单臂耗时中位数依次为 13.13 秒、15.75 秒。

按表整体有放回重采样 10,000 次，描述性 95% 区间为 0.00 至 +9.33 个百分点。按表在回执中首次出现的顺序，用 Python `Random(0).choices` 每次抽 130 张表，按抽到的总题数计算差值，取排序结果中从零开始的第 250、9749 项。在线学习会在表间传递信息。该区间没有覆盖重做在线学习的波动。

## 示例来自哪里

冻结[开发协议](omni-protocol.md#用已完成操作补充技能)中的 3 条上限。两侧使用同一题单、MySQL 8.0.44、`qwen38_27b_junlian_tp4` 和原生评分器。BestMemory 先答题再学习，成功的工具轨迹可以进入后续召回。没有向检索器提供参考答案、任务类型或编号。双方均重新采样，不能把与[上轮](agentbench-db-ranked-balanced-dev-report.md)的分差全部归因于示例。

- 重放 151 次形成请求，只产生了 3 次新建，最终 3 条技能均可读取。129 题收到两条技能，19 题收到三条，1 题收到一条，2 题未收到技能。
- 148 题收到三条示例，另三题分别收到零、一、两条。447 次示例引用来自 89 条此前成功的不同轨迹。独立复核从原始动作重建每条示例，检查先后顺序、父版本、交付文本与首轮请求指纹。注入字符中位数 3,272，最大 4,333。
- 26 次引用来自与当前任务相同的表，涉及 19 题。这 19 题 BestMemory 和 SkillNudge 分别答对 15 和 12 题。另外 132 题分别答对 98 和 94 题。该分组是事后诊断，不能用于筛选成绩。已用完整 149 题表隔离面板复验，冻结双方开发记忆，沿用同一参数。该留出面板曾用于其他方案，属于复用留出。

## 原生复核与复现

早期复核器 `6ca4758` 在任务 169 的工具结果处停止。该次 MySQL 元数据行包含临时库名。新复核器只在实际生成的随机库名出现在新实例的工具结果中，且同一个合法等长标识能解释全部差异时，才用原标识独立重建一次该臂。保留首次失败日志，重新执行全部动作，严格比较工具输出、步数、终态与判分。未重写历史或忽略行序。按原开发轮的实例生命周期运行，每臂单独建库，逐字复现 **302 条轨迹、1,357 个动作**。另一次严格回放为每一对任务重建 MySQL 实例，再为两臂分别建库。151 对、302 条轨迹、1,357 个动作全部通过，双方判分仍是 113 对 106。对比两份来源审计，除绑定的原生审计文件指纹外，逐条重建结果及汇总完全一致。两次回放复用了同一批动作，不增加有效配对数。

原评估检出 `fe5ac5c2f331430f0610175be5e7ee2a41c9f234`，上游 `9dfda8dede15bf16518524e4614ed89344795413`。正式复核从原检出加载运行时，原生复核脚本位于 `f213a2fbfe121a87929f7b5038cd4b09a5984ce0`，来源追溯脚本位于 `0c2834b05afcbd7bec7909039df8e3f5ae84668d`。在 14 服务器使用新的输出名，保留已有回执。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-fe5ac5c2f3"
R="$B/receipts/agentbench-db-examples-dev-v1"
V="$B/dbbench-venv/bin/python"
A="$B/checkouts/evolution-f213a2fbfe/benchmarks/replay_dbbench.py"
O="$B/checkouts/evolution-0c2834b05a/benchmarks/replay_trajectory_memory.py"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$(dirname "$A")"
"$V" -P "$A" --agentbench "$B/upstream/AgentMemoryBench" \
  --dataset "$B/data/agentbench-db-native/standard.jsonl" \
  --panel "$B/receipts/agentbench-db-panel-v1.json" \
  --image sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63 \
  --receipt "$R.json" --output "$R-native-recheck.json"
"$V" -P "$O" --receipt "$R.json" --native-audit "$R-native-recheck.json" \
  --output "$R-origin-recheck.json"
```

复现逐题隔离检查时，在第一条命令增加 `--tasks-per-fixture 1`，改用新的输出路径。第二条命令的 `--native-audit` 传入该次原生复核的实际输出路径，同样使用新的输出名。

| 原件（同上方 R 前缀） | SHA-256 |
| --- | --- |
| 题单 | `a4a8ead98c97de55d4f72350dc62f2f00a0c1a1226b9cc6a1f795a0cca09e3ec` |
| `.json` | `cf1a9e50ac9b25e5690d4bff9e567b7d59f34813bf331421e706a9a63aede906` |
| `-identity-native-audit.json` | `4c7f75ce0bd8dcddf8ca06256440c7d5b6abbcdfaad8722d89b0638911cf67c8` |
| `-identity-origin-audit.json` | `46d2a56a305c54a1b78e1adc4dfd2df9b2b598d11e48384ded240948a79ad419` |
| `-separate-native-audit.json` | `8b4ddc899d4cff406fa5946944d4a923db2ae6e01779019081cd0b5f99f0e019` |
| `-separate-origin-audit.json` | `ccc6e1d15557deb6c0edd40db53cb1ef726fd9a0a224e0cceefcbf9f9e4d520f` |

## 跨表冻结复验

2026-12-13 在 14 服务器完成。原面板 149 题涉及 135 张表，所有表均与此轮开发集互斥。三道任务的一侧返回 `task error`，不补成错误或正确。剩余 146 个有效配对涉及 133 张表。BestMemory 111/146（76.03%），SkillNudge 116/146（79.45%）。差值 −3.42 个百分点。按表整体重采样 10,000 次，使用 [product_report.py](product_report.py) 的 `group_interval`、种子 20261213，95% 描述性区间为 [−9.46, +2.70] 个百分点。双侧精确 McNemar p = 0.3593。

| 先执行的一侧 | 共同有效 | BestMemory | SkillNudge | BestMemory 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory | 75 | 55 | 57 | 4 / 6 |
| SkillNudge | 71 | 56 | 59 | 3 / 6 |
| 合计 | 146 | 111 | 116 | 7 / 12 |

双方都正确 104 题、都错误 23 题。两臂在有效配对上的任务耗时中位数为 12.35 秒和 14.76 秒，助手动作数分别为 616 和 668。旧版回执没有拆分纯召回延迟与所有重试调用。冻结复验恢复了 151 个开发期形成请求和 3 个可读技能版本。149 次查询各带 3 条示例，总计引用 102 条不同的既有示例，注入字符中位数 3,682，最大 5,170。双方开发状态保持冻结，留出题没有发布新记忆。

**开发阶段的相对优势未在跨表复验中延续。** 这组题已用于其他方案验证，属于复用面板。不能据此断言加入示例带来负效应，因为同一轮对照为原生 SkillNudge，未单独隔离示例因素。这套方案保留为研究记录。

### 原生回放完整性

原始共享实例回放在任务 76 的工具输出处停止。独立诊断发现一次由二进制列组成的元数据行序差异，严格检查仍拒绝该次观测。后续使用原开发轮已有的逐对独立实例协议，完整重放了全部 295 条可判分轨迹和 1,313 个助手动作，核对消息、终态与评分，再独立重建首次注入指纹。未改写工具输出或最终判分。由于实例生命周期会影响元数据观察，不能保证每次执行都逐字相同。

使用上文同一检出、复核器和环境变量，以下脚本只执行离线复核。

```bash
T="$B/receipts/agentbench-db-examples-dev-v1.json"
R="$B/receipts/agentbench-db-examples-holdout-v1"
OUT=$(mktemp -d "$B/receipts/db-examples-check-XXXXXX")
"$V" -P "$A" --tasks-per-fixture 1 --agentbench "$B/upstream/AgentMemoryBench" \
  --dataset "$B/data/agentbench-db-native/standard.jsonl" --panel "$B/receipts/agentbench-db-panel-v1.json" \
  --image sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63 \
  --training-receipt "$T" --receipt "$R.json" --output "$OUT/native.json"
"$V" -P "$O" --training-receipt "$T" --receipt "$R.json" --native-audit "$OUT/native.json" \
  --output "$OUT/memory.json"
```

| 原件（同上方 R 前缀） | SHA-256 |
| --- | --- |
| `.json` | `d9befcc1e10d99ab2e9a8acdb5f302096e4291e1dfb8885f787c0d2da4421d99` |
| `-isolated-native-audit.json` | `623cdf6096b66359ca970fdbeba699b0136a615f0b842cfac25cb910cc0c6e4a` |
| `-isolated-memory-audit.json` | `ed9ff9f365b72bc3a3f6b10de974e9badd94076e75173041a8a6e201a47e395c` |
