# PersonaMem-v2 与 Maasv 公开检索上下文的同环境开发对照

2026-12-14 在 14 服务器完成。**BestMemory 推荐版答对 72/120，Maasv 公开检索正文答对 70/120。** 相差 +1.67 个百分点，按用户有放回重抽 10,000 次的 95% 区间为 [−6.67, +10.00] 个百分点。双侧精确 McNemar p = 0.850554。现有数据不能证明推荐版稳定领先。

## 比较范围

在[答题前登记的协议](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/cbd61f6e85bf65fc5bee30349cdb75ecf9f0d315/benchmarks/omni-protocol.md#personamem-v2-已暴露开发题的同环境对照)下，从 167 位用户的 365 道已暴露题中分层取 120 人各一题。120 份 32K 历史各不相同，和旧留出用户无交集。原生接入共核对 1,461 个批次、28,025 条可见消息。只有历史和问题进入记忆系统。

[推荐版运行器](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/3d32911ad37ad0d1c74a6e5242f4b67d40d757c4/benchmarks/omni_persona.py)在 14 现场建立索引和检索。另一侧完整使用 [Maasv v0.4.48 的公开检索正文](sota-reference.md#personamem-v2-公开检索归档)，无法验证其远端写入、索引、实时召回时延和费用。旧台账与发布归档在 4,805/5,000 题上的选项顺序不同。两侧均从原题重建选项并重新回答。

双方使用 OmniMemEval `ff13e4a5` 的 `build_options`、`pm_response` 和 `extract_choice_answer`，共用 `qwen38_27b_junlian_tp4` 及同一服务，温度 0，启用思考，输出上限 8,192 token。网关未提供权重摘要。同题串行，每侧先答 60 题，最多 4 位用户并发。全部 120 对有效，失败 0。独立重建 120 次 SDK 选材、区间及正文，重放两侧 240 份原生请求与判分，均与原件一致。

| 先答顺序 | 共同正确 | 推荐版独赢 | 推荐版独负 | 共同错误 |
| --- | ---: | ---: | ---: | ---: |
| 推荐版先答 | 29 | 9 | 6 | 16 |
| 对照先答 | 28 | 6 | 7 | 19 |
| 合计 | 57 | 15 | 13 | 35 |

## 成本与交付

| 方法 | 准确率 | 答题尝试含重试 | 上下文平均 / 最大字符 | 作答平均 / p50 / p95 秒 |
| --- | ---: | ---: | ---: | ---: |
| BestMemory 推荐版 | 60.00% | 130 | 47,977.108 / 47,999 | 44.244 / 20.928 / 123.299 |
| Maasv 公开上下文 | 58.33% | 124 | 12,086 / 26,571 | 27.914 / 14.836 / 86.750 |

推荐版平均上下文约为对照的 3.97 倍。两侧都在 48,000 字符内，未裁剪对照。这里统计交给原生回答函数的上下文，未计提示和选项，不能换算为实际输入 token 或费用。推荐版上限 160 条，入选条数中位数为 49。每人形成和索引的 p50 / p95 为 39,283.309 / 56,506.015 毫秒，召回为 145.338 / 268.356 毫秒。记忆形成、召回和原生选项判分均无生成模型调用。

检索阶段内部用时 4,886.437 秒，在线回答阶段 2,212.657 秒。另在 04:05:58 至 05:21:03 离线重建和复核，不重复作答。计时受当时并发负载影响。

**相邻发言。** 推荐版实际交付 5,972 条完整消息，其中用户 2,174 条、709,886 字符，助手 3,798 条、4,980,721 字符。[按相邻发言复核](product-baseline.md#相邻发言的缺失与顺序)，在同一上游批次中，用户发言紧接助手回复时，只交付用户发言 994 对，只交付回复 2,513 对。两条都完整的 983 对中，491 对倒序，452 对正序但被其他消息隔开，40 对正序且相邻。另有 8,357 对均未选，1,122 对跨批次单列。这里的批次是上游导入边界，无法据此还原真实会话边界。相邻不保证相关，以上数字不能证明助手消息应当降权，也不能将错题归因于顺序。

**结论边界。** 本轮只比较同环境下两种检索正文对回答的影响。样本来自已使用的开发题，无法证明独立泛化。公开重现表的最高行为 MemOS，评估使用另一模型和全部 5,000 题。此处不计算公开差距，不并入[产品 v1 的官方 val 面板](product-baseline.md)，不触发策略晋升。

## 复算

完整流程见[三阶段命令](omni-protocol.md#personamem-v2-已暴露开发题的同环境对照)。原始运行版本为 `3d32911ad37ad0d1c74a6e5242f4b67d40d757c4`。14 上原件保存在 `$HOME/best-memory-eval/receipts/omni-persona-3d32911-NtnMZJqv`。以下命令只复核原件和聚合统计，使用原提交还原题单和正文，再从独立检出加载只读诊断函数。原始对话、回答及服务凭据不进入仓库。

| 输入或原件 | SHA-256 |
| --- | --- |
| 选题及先后清单 | `52b99f25c6e601049c944407a9e02d80f048f7a92ad748b2b6a3155456d3794d` |
| 推荐配置 | `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4` |
| `run/retrieval.json` | `443862dc34be5cbf0ccb261cc268523bb9325776ac3b85fa4dfa76790a013b1f` |
| `run/answers.json` | `2b2090e218e739983d3f6262f47eb9bd39129298f1187c2ecb89fee9814fbd17` |
| `report.json` | `da96b3eb7363f6458f6b64f14b6a0fa53f8586fcb7183789e078dc5fe35265c3` |

```bash
set -eu
umask 077
B="$HOME/best-memory-eval"
D="$B/receipts/omni-persona-3d32911-NtnMZJqv"
cd "$B/checkouts/evolution-3d32911ad3"
test "$(git rev-parse HEAD)" = 3d32911ad37ad0d1c74a6e5242f4b67d40d757c4
export PYTHONHASHSEED=0 TOKENIZERS_PARALLELISM=false OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:benchmarks
P="$B/omni-venv/bin/python"
sha256sum "$D/run/retrieval.json" "$D/run/answers.json" "$D/report.json"
"$P" - "$B" "$D" <<'PY'
from collections import Counter
from pathlib import Path
from statistics import mean, median
import json, runpy, sys
from omni_persona import inputs, restore, history, CONTROL, PRODUCT
from omni_dialogue import digest

B, D = map(Path, sys.argv[1:])
script = B / "checkouts/evolution-347486c203/benchmarks/audit_delivery_order.py"
assert digest(script) == "4e6e3a22343b70b78f438595eb26857ce0d8084dbf2f87001f1bb34f1631d4a1"
adjacent = runpy.run_path(str(script))["adjacent_turns"]
p, tasks = inputs(B)
data, sha, jobs = restore(D / "run", p, tasks)
report = json.loads((D / "report.json").read_bytes())
answers = json.loads((D / "run/answers.json").read_bytes())
assert p == report["protocol"] == answers["protocol"]
assert sha == report["retrieval_sha256"] == answers["retrieval_sha256"]
assert digest(D / "run/answers.json") == report["receipt_sha256"]
counts, order = Counter(), Counter()
for task, item, row in zip(tasks, data["rows"], answers["rows"], strict=True):
    assert all(row[k] == v for k, v in task[0].items())
    source = history(task[1])
    counts.update(adjacent(source, item))
    for _, key, _, role, text in source:
        if key in item["evidence_ranges"]:
            assert item["evidence_ranges"][key] == [[0, len(text)]]
            counts[role] += 1
            counts[role + "_chars"] += len(text)
    order[row["arm_order"][0], row["arms"][PRODUCT]["correct"], row["arms"][CONTROL]["correct"]] += 1
print(counts, order)
for name in (PRODUCT, CONTROL):
    sizes = [len(j[-1][name]) for j in jobs]
    elapsed = sorted(r["arms"][name]["seconds"] for r in answers["rows"])
    print(name, round(mean(sizes), 3), max(sizes), round(mean(elapsed), 3),
          round(median(elapsed), 3), round(elapsed[113], 3))
PY
```

需要再次执行全部 SDK 召回与官方判分复核时，在同一终端继续运行。输出写到新目录，不覆盖已签发的报告。

```bash
CHECK=$(mktemp -d "$B/receipts/recheck-persona-XXXXXXXX")
"$P" benchmarks/omni_persona.py verify --run-dir "$D/run" > "$CHECK/report.json"
cmp "$D/report.json" "$CHECK/report.json"
```
