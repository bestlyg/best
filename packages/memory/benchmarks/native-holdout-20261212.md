# 2026-12-12 原生历史留出验证

> 以下为各实验当时冻结的任务划分。2026-12-13 [历史审计](evaluation-tiers.md#历史样本重合审计)确认这三份留出清单均已完整执行。后续版本使用相同清单只能报告公开复验。

在 192.168.110.14 以 qwen38_27b_junlian_tp4 完成三组配对。表中每一行均超过 100 个共同有效样本。三个任务的单位和评分不同，不合并计算准确率。运行版本均早于本次插件架构演化。

| 任务与主要指标 | 参照 | BestMemory | 差值 | 候选独赢 / 独输 | 逐题 McNemar p |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MemoryArena 旅行](memoryarena-travel-full-source-dev-v1-report.md) 个人完全通过 PS | long_context 36/142 (25.35%) | 45/142 (31.69%) | +6.34 pp | 25 / 16 | 0.2110 |
| [ALFWorld](agentbench-alfworld-feedback-dev-v1-report.md) 游戏成功 | SkillNudge 73/109 (66.97%) | 81/109 (74.31%) | +7.34 pp | 12 / 4 | 0.0768 |
| [Shell OS](agentbench-os-feedback-dev-v1-report.md) 常规任务成功 | SkillNudge 82/143 (57.34%) | 82/143 (57.34%) | 0 pp | 8 / 8 | 1.0000 |

旅行与 ALFWorld 的观察分数更高，Shell OS 持平。旅行者共享组内轨迹，游戏也共享场景，逐题检验仅供描述。三组数据尚不足以证明公开 SOTA。保留所有失败结果，本批留出不参与下一轮选型。

## MemoryArena

沿用开发运行版本 `ee0dc3366ed3ce2d162818d203464cca3fa630fa`、hybrid-full-source、120000 token 共享记忆上限和官方工具。开发与留出协议除 split、groups、分片和合并器指纹外一致。21 个留出组与 20 个开发组的任务 ID 互斥。逐人核对 284 条原生提交判分后，官方评分器重算长上下文的 SPS 为 86.39%、SR 为 0/21，BestMemory 的 SPS 为 88.35%、SR 为 2/21。

2026-12-13 [按起始行程复核](evaluation-tiers.md#旅行组和起始行程的重合)发现，两个划分各有 18 份基础行程，其中 6 份相同。保留全部原判分，按基础行程成组、有放回重抽 10,000 次，比较 BestMemory 减长上下文的逐人通过率。开发集差值为 +2.07 个百分点，描述性 95% 区间为 [−19.18, +23.72]。历史留出差值为 +6.34 个百分点，区间为 [−8.63, +21.37]。两次均包含零，不能证明跨行程稳定提升。重抽不会消除开发集与留出集的重合。

以下命令在 14 的 `7625d04` 检出中复算，原生 PS、SPS 和 SR 取自原回执。只按人物对计算 PS 差值区间，不按成功与否筛选组。

```bash
B="$HOME/best-memory-eval"
PYTHONPATH="src:benchmarks:$B/arena-deps" "$B/omni-venv/bin/python" - <<'PY'
from collections import defaultdict
import json
from pathlib import Path

from audit_travel_coverage import plan_split
from official_memoryarena_travel import freeze_panel
from product_report import group_interval
from smoke import digest

root = Path.home() / "best-memory-eval"
r = root / "receipts"
cases, panel = freeze_panel(root / "data/memoryarena-da1a37c8/group_travel_planner/data.jsonl",
                            r / "memoryarena-travel-panels-v1.json", "best-memory-arena-travel-v1")
_, plans, _, _ = plan_split(cases, panel)
for split in ("dev", "holdout"):
    path = r / f"memoryarena-travel-full-source-{split}-v1.json"
    data = json.loads(path.read_bytes())
    assert data["protocol"]["groups"] == panel[split]
    assert data["jointly_valid"] == len(data["rows"]) == panel["questions"][split]
    deltas = defaultdict(list)
    for row in data["rows"]:
        arms = row["arms"]
        deltas[plans[row["case"]]].append(
            arms["best-memory-hybrid"]["correct"] - arms["long_context"]["correct"]
        )
    print(split, digest(path), len(deltas), group_interval(deltas), data["official_metrics"])
PY
```

合并器取自 `921f4af944b9418d6b7828c2a074353ad29bd486`。在 14 的对应检出目录下运行以下命令，输出使用新路径，保留原回执。

```bash
B="$HOME/best-memory-eval"
p="$B/receipts/memoryarena-travel-full-source-holdout"
PYTHONPATH="src:$B/memoryagentbench-deps:$B/arena-deps" "$B/venv/bin/python" \
  benchmarks/merge_memoryarena_shards.py --task travel --split holdout \
  --upstream "$B/upstream/MemoryArena" \
  --dataset "$B/data/memoryarena-da1a37c8/group_travel_planner/data.jsonl" \
  --panel "$B/receipts/memoryarena-travel-panels-v1.json" \
  --receipt "$p-shard0.json" --receipt "$p-shard1.json" \
  --receipt "$p-shard2.json" --receipt "$p-shard3.json" --output "$p-audit.json"
```

## AgentMemoryBench

ALFWorld 运行版本 `81ba9a48594907eec84e58914bfcb90cfa91a73a`，Shell OS 运行版本 `c7d67320c8544ee06e430a3c837dcb6a3ce57e0d`。官方任务版本 `9dfda8dede15bf16518524e4614ed89344795413`。使用上表开发报告中的原生留出命令，分别恢复 120 和 150 题的训练回执。核对训练 SHA、评估入口指纹、冻结顺序、逐行运行日志和双臂布尔结果。两轮均未产生留出形成记录，SkillNudge 的最终状态等于开发快照。原始日志用于核对执行结果，本次没有重新执行游戏或 Shell 命令。

- ALFWorld 使用 new_std 的全部 109 个游戏，四个场景与训练集互斥。SkillNudge 与 BestMemory 的步数耗尽分别为 35 与 20 次，无效动作分别为 1 与 8 次。每臂每题耗时中位数为 20.90 和 15.04 秒。
- Shell OS 核验冻结面板标识与双臂轨迹存在性。各有 11 个任务用尽步数，50 个完成但未通过。耗时中位数为 13.18 和 11.93 秒。范围限于面板内的常规任务。

## 回执 SHA-256

以下 JSON 位于 14 的 `$HOME/best-memory-eval/receipts`，日志位于同级 logs。

| 文件 | SHA-256 |
| --- | --- |
| memoryarena-travel-full-source-holdout-shard0.json | e6848dab397a70da638eaf1aed96b3374519ca6f898a160a12c706d3598a9a00 |
| memoryarena-travel-full-source-holdout-shard1.json | c4cbb2abfffe5c8921bfe8c9669b3f132eae79dd24d36692cb19fbb5bdc0aa20 |
| memoryarena-travel-full-source-holdout-shard2.json | b39fe5f29139b2d7ad38f593b881debf5522e1483047a2907c75869296eb439c |
| memoryarena-travel-full-source-holdout-shard3.json | dbb02aa24ce60c26cf3c5d6dbd689a59ffa6d52c82505c6cd005849979114003 |
| memoryarena-travel-full-source-holdout-v1.json | c28e59532f749d4134293ce2fedd339f5027492f6ac7fb4b712de50200941450 |
| alfworld-feedback-holdout-v1.json | 5ed000e316bd4d3d4771128c0095390b6f3e3b8f5342240c01643981ea1af46e |
| alfworld-feedback-holdout-v1.log | 42c6dd9a81ac02324445260a17788b7ed11e472a34d22311c5f2b766539b9ee6 |
| agentbench-os-holdout-v1.json | 610fe4f4ed0a8bf12b85f8a65072f32ee596e3c9911070600bb5888a9feafcf6 |
| agentbench-os-holdout-v1.log | 567ff6a817aead4b8f4f0f6945ecf298ec4617e0e9f5a2797be55922cdc5c413 |
