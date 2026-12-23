# DBBench 只用当前经历的形成对照

2026-12-13 在 14 服务器完成 151 对开发题，覆盖 130 张表。**BestMemory 107/151（70.86%），原生 SkillNudge 108/151（71.52%）**。BestMemory 的 151 次形成请求没有产生任何技能提案，每道题交付的技能都是零条。因而这轮只能观察到没有技能注入时的答题表现，不能证明记忆提高了正确率。

| 任务 | 有效配对 | SkillNudge | BestMemory | BestMemory 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: |
| INSERT | 47 | 29 | 28 | 2 / 3 |
| UPDATE | 53 | 45 | 46 | 2 / 1 |
| 查询 | 51 | 34 | 33 | 1 / 2 |
| 合计 | 151 | 108 | 107 | 5 / 6 |

两侧都正确 102 题，都错误 38 题。BestMemory 有 1 题达到步数上限，按协议计错。配对正确率差 −0.66 个百分点，双侧精确 McNemar p = 1。按[前轮方法](agentbench-db-ranked-balanced-dev-report.md)以表为单位重采样，描述性 95% 区间为 −4.88 至 +3.52 个百分点。在线学习的经历会在不同表之间传递，不能视为独立试验。BestMemory 先答 76 题，独赢 3、独输 4。SkillNudge 先答 75 题，双方各独赢 2 题。每张表内先答次数之差最多为 1。

## 形成与交付

按[预先登记的协议](omni-protocol.md#dbbench-形成回放与单条经历对照)，从冻结的 `cd5dc7086d1a670e612b70439d44f5507268ca25` 执行，增加 `--no-related-support`。整理器只接收当前经历和可供修订的旧技能。使用相同原生任务与判分、MySQL 8.0.44 和 `qwen38_27b_junlian_tp4`。答题和形成的输出上限分别是 8192 与 4096 token。引擎先召回后学习，交付上限为 24000 字符、30 条。

- 逐题重放实际形成响应并核对请求和边界。零提案、零可读技能、零注入字符。将原生历史中第一次助手发言之前的消息用 `benchmark_online.messages_digest` 计算摘要，BestMemory 151 次均与实际首轮请求一致。SkillNudge 有 44 次一致、107 次不同，双方首轮请求共 44 次相同。指纹检查只覆盖客户端构造的消息。
- [包含相关经历的前轮](agentbench-db-ranked-balanced-dev-report.md)产生两条技能。与前轮同题比较，BestMemory 从错变对 7 题、从对变错 4 题，SkillNudge 分别为 7、6 题。两轮独立调用模型，代码指纹也不同，不能把跨轮净变化直接解释为关闭相关经历的效果。保留默认设置。另行评估[从先前成功操作提取示例](omni-protocol.md#用已完成操作补充技能)，不与此轮合并。
- 交互中位时长为 BestMemory 8.49 秒、SkillNudge 11.67 秒，助手动作中位数分别为 3 和 4。包含共享服务等待，未计之后的形成和复核。

## 原生重放与限制

保留完整首轮回执，不重新答题。原始复核器在任务 2 的第 1 个动作后失败。能恢复临时库名的 `f40212d` 在任务 169 的第 2 个动作后失败。这两次没有通过复核，日志没有足够信息判定全部原因。

使用等待 MySQL 最终服务就绪的 `0c9187720e8da81a31b9720574b96883f55e623b` 复核器，一个实例内逐臂新建独立库，完整复核了 302 条轨迹和 1231 个动作。原始提交上的记忆回放核对了 151 个首轮输入和 151 次形成。换实例重放在原生索引 169 的第 5 号消息（从零起算）遇到工具正文不一致。对应动作查询元数据，没有指定排序。增加行序诊断的 `cd8755dbfd59e71e9b9501d9dbe60635589ef2e2` 又一次完整通过，仅复核器摘要不同。诊断只识别可无损读回的完整行列表，保留重复次数、行内类型和列序。工具结果即使仅次序不同也判复核失败。

单独固定任务 169 的 SkillNudge 侧历史，依次在四个新实例中各重放一次。第 1、4 个实例完整复现全部 5 个动作，第 2、3 个实例均在同一位置检测到行内容及重复次数完全相同、次序不同，按原规则停止。这个诊断确认存在行序漂移，不足以把早期每次中断都归因于它。两次完整通过也不能保证每次换实例都可逐字复现。

复现时在原评估目录按[原生复核步骤](omni-protocol.md#dbbench-双方平衡先行与原生复核)设置变量。分别把 `AUDITOR` 指向上述两次成功检出的 `benchmarks/replay_dbbench.py`，每次从原环境开始，输出到新路径。整轮共用一个 MySQL 实例，省略 `--tasks-per-fixture`。记忆回放使用原提交和首次成功的审计文件。

```bash
export PYTHONPATH="$PYTHONPATH:$(dirname "$AUDITOR")"
"$V" -P "$AUDITOR" "${inputs[@]}" --receipt "$R" --output "$NATIVE"
"$V" benchmarks/replay_trajectory_memory.py --receipt "$R" --native-audit "$NATIVE" --output "$MEMORY"
```

远程目录为 `$HOME/best-memory-eval/receipts`，文件名前缀为 `agentbench-db-current-episode-dev-v1`。

| 后缀 | SHA-256 |
| --- | --- |
| `.json` | `8b86e72366941abb6ac2324359477a0d06482b86832dd501b5e47ed74bc8341e` |
| `-native-audit.json` | `baf442c15facbbcfe8c830df27d1a75da92bb789552760b62a0f9d453d3e888b` |
| `-memory-audit.json` | `395f70f85e06cf3b4bce7ebee875ef952f95307b057ca39ffce161d6f46bbc87` |
| `-row-analysis.json` | `371718685f8de7da2b6790cfd13dc69c05cbdd85ccd9a8ae3909436bec2158be` |
