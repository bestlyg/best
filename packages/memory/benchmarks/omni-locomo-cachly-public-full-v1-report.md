# LoCoMo 官方 1,540 题研究复测

**原协议补跑后，1,514 对共同有效。BestMemory 重排版答对 1,316 题（86.92%），cachly 发布上下文答对 1,337 题（88.31%）。** 差值为 −1.39 个百分点，按 10 份历史重抽的描述性 95% 区间为 [−3.00, +0.36] 个百分点。实验重排继续作为研究配置。见[补跑回执](#按原协议补跑失败配对)。

2026-12-14 在 14 服务器完成 [f1b049a](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/f1b049a45a170b3f52ed2c50d6a4c415f12a160b) 的公开集复测。官方类别 1–4 全部入组，共 1,540 题。原有开发和留出都在其中。以下分数仅代表双方共同取得有效判分的子集。[产品基线](product-baseline.md#对话与在线任务复核)的 120 道开发题另行统计。公开表中 [cachly 的 90.71%](sota-reference.md)使用不同回答和裁判模型，不能直接比较。

## 首轮同题表现

| 官方类别 | 尝试 | 共同有效 | BestMemory 正确 | cachly 正确 | BestMemory 独赢 / 独输 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 282 | 261 | 209 | 213 | 15 / 19 |
| 2 | 321 | 315 | 271 | 273 | 10 / 12 |
| 3 | 96 | 91 | 62 | 65 | 4 / 7 |
| 4 | 841 | 832 | 766 | 774 | 18 / 26 |
| 合计 | 1,540 | 1,499 | 1,308 | 1,325 | 47 / 64 |

各侧先执行 770 次，没有整对补跑。双方均答对 1,261 题，均答错 127 题。共同有效题的上下文摘要全部不同。按历史看，BestMemory 在 3 份历史多答对、5 份少答对、2 份持平。各份历史贡献 78 至 193 道有效题。逐题双侧精确 McNemar p = 0.1285。考虑到同一历史内的问题相关，另对完整历史有放回重抽 10,000 次。类别只用于事后报告。

## 无效项及其影响

共 41 对没有共同判分。仅 BestMemory 失败 16 对，仅 cachly 失败 15 对，双方失败 10 对。两侧各阶段的缺失如下。

| 原因 | BestMemory | cachly |
| --- | ---: | ---: |
| 回答超时 | 2 | 7 |
| 长度耗尽且无正文 | 10 | 8 |
| 官方解析器无法从裁判输出提取标签 | 14 | 10 |
| 合计 | 26 | 25 |

原始审计重建 3,080 份上下文，复核 3,029 个有效判分。另用 [2b485dd 的复核器](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/2b485ddce9951919281651c1f7fc3a34f5b57630) 重放 24 条已有返回的裁判失败记录。每条回答、裁判请求及返回都与保存的指纹一致，官方解析器均未提取到标签。没有改写原判分或请求模型补判。

保留所有已知的单侧结果，BestMemory 已知正确 1,314 题，对照 1,337 题。其余判分只考虑全错和全对的上下界，全部 1,540 题中正确数差可从 −48 到 +3，折合 [−3.12, +0.19] 个百分点。这一范围只衡量缺失结果的影响，不能当作置信区间或完整题集分数。

## 按原协议补跑失败配对

2026 年 12 月 16 日，在 14 服务器用同一冻结版本、数据、预算、模型和 OmniMemEval 协议重新回答并判分原先失败的 41 对。已共同有效的 1,499 对逐条保持原样。本次恢复 15 对，共取得 **1,514/1,540** 对共同有效。BestMemory 重排版为 **1,316/1,514（86.92%）**，cachly 发布上下文为 **1,337/1,514（88.31%）**。重排版独胜 47 题、独负 68 题，差值 −1.39 个百分点。按 10 份完整历史成组重抽，95% 描述性区间为 [−3.00, +0.36] 个百分点。

重新核验了 3,080 份原生上下文和 3,045 个已有判分，双方仍有 26 对缺共同判分。BestMemory 缺 17 个判分，其中 11 个回答耗尽长度但无正文、6 个裁判解析失败。cachly 缺 18 个判分，两种原因各 9 个。保留已知单侧判分，把缺失项分别取错或对，全部 1,540 题的差值范围为 [−2.60, −0.32] 个百分点。这次公开复测不足以支持晋升或独立留出结论。

在 14 上运行下列命令重新核对原件和生成报告。脚本在原冻结检出重放原生评分，在独立检出核对补跑范围。补跑回执保存在 `$B/receipts/omni-public-recovery-y9x1dRzH/locomo-recovery.json`。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/locomo-final-recovery-repeat-XXXXXXXX")
bash "$B/receipts/pending-dialogue-audits-GMVlCq8o/audit.sh" "$D" locomo
```

| 14 原件 | SHA-256 |
| --- | --- |
| 补跑回执 | `9be5b7e6b3ba3c39c4d4cc18b1e5cf40aad3d0631d9f3c6a89da670446542c02` |
| `locomo-final-recovery-review-dkQeLJnG/locomo-recovery-chain.json` | `0527bf26ae1e7f38d56708a057160e97af95a2b9e6f324bd59070fef75019fa3` |
| `locomo-final-recovery-review-dkQeLJnG/locomo-native-audit.json` | `f137713dd6fdece5799b82839ed590eaf0bb0a5c301bf3c2b882464d96577c87` |
| `locomo-final-recovery-review-dkQeLJnG/locomo-report.md` | `157a79a581f2ef11ff30882162fc23bf56e79e5ec20a2274dce0a47ced66c45d` |

## 条件和成本

双方均使用 OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e` 和 `qwen38_27b_junlian_tp4`。回答上限 8,192 token，开启思考。裁判上限 512 token，关闭思考。共同预算 48,000 字符，种子 `best-memory-omni-v1`，并发 1。BestMemory 使用 `hybrid-rerank`、E5、BGE 重排器和 160 条上限。对照来自 [cachly 发布归档](https://github.com/cachly-dev/OmniMemEval/releases/tag/cachly-locomo-results-20261030)，沿用原生共享上下文去重后重新答题与判分。无法比较在线检索服务的延迟。

| 实测 | BestMemory | cachly 发布上下文 |
| --- | ---: | ---: |
| 全部 1,540 题召回 p50 / p95，秒 | 27.70 / 46.95 | 无在线检索计时 |
| 1,499 对交付字符中位数 | 27,778 | 27,041 |
| 1,499 对回答加判分 p50 / p95，秒 | 10.83 / 86.92 | 11.06 / 119.13 |
| 含重试的真实请求数 | 未完整记录 | 未完整记录 |

## 在 14 上复算

复跑按[全量复测协议](omni-protocol.md#官方题集全量复测)选择 `K=locomo`。以下命令只重放已有原件，写入新目录，不访问模型。

```bash
set -eu
B="$HOME/best-memory-eval"
R="$B/receipts/omni-locomo-cachly-public-full-v1.json"
P="$B/receipts/omni-locomo-official-full-v1.json"
A="$B/assets/omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz"
OMNI="$B/upstream/OmniMemEval-ff13e4a5"
F="$OMNI/data/locomo/locomo10.json"
V="$B/omni-venv/bin/python"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="src:benchmarks" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd "$B/checkouts/evolution-f1b049a45a"
test "$(git rev-parse HEAD)" = f1b049a45a170b3f52ed2c50d6a4c415f12a160b
test -z "$(git status --porcelain)"
D=$(mktemp -d "$B/receipts/locomo-full-review-XXXXXXXX");echo "$D"
"$V" benchmarks/replay_omni_contexts.py --receipt "$R" --panels "$P" --dataset "$F" --omni "$OMNI" --archive "$A" > "$D/audit.json"
cmp "$D/audit.json" "${R%.json}-audit.json"
cd "$B/checkouts/evolution-49dcfaffaa"
"$V" benchmarks/paired_round_report.py "$R" --panels "$P" --baseline cachly-public --candidate hybrid-rerank --omni-audit "$D/audit.json" --output "$D/report.md"
sha256sum "$F" "$P" "$R" "$A" "$D/audit.json" "$D/report.md"
OLD="$B/receipts/locomo-full-review-kGY4H22z"
cmp "$OLD/report.md" "$D/report.md"
```

补查旧回执中已收到裁判返回的失败项。在上段命令执行后，切换到新复核器的检出。原版本的模型交换协议和发布上下文适配器摘要与此处一致。

```bash
cd "$B/checkouts/evolution-2b485ddce9"
R="$B/receipts/omni-locomo-cachly-public-full-v1.json"
V="$B/omni-venv/bin/python"
"$V" - "$B" "$R" <<'PY'
import asyncio, hashlib, json, sys
from collections import Counter
from pathlib import Path
from replay_omni_contexts import runner, published, from_history, verify_grade
b, r = map(Path, sys.argv[1:])
p = json.loads(r.read_bytes())
cfg = p["protocol"]
up = b / "upstream/OmniMemEval-ff13e4a5"
src = up / "data/locomo/locomo10.json"
assert runner.digest(src) == cfg["dataset"]
archive = b / "assets/omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz"
data = list(runner.cases("locomo", json.loads(src.read_bytes())))
histories = {key: h for key, h, _ in data}
questions = {(key, q[0]): q for key, _, query in data for q in query}
official = runner.load_omni(up)
from locomo.locomo_responses import _dedup_shared_context
from locomo.locomo_eval import extract_label_json
release = cfg["published_replay"]
assert release == dict(published.archive_protocol(release["profile"], archive, "locomo", cfg["dataset"]),
                       adapter_sha=runner.digest(Path(published.__file__)))
public = published.load_contexts(release, archive, data, _dedup_shared_context)
checked = Counter()
for row in p["rows"]:
    key = row["case"], row["index"]
    for name, arm in row["arms"].items():
        if arm.get("error_stage") != "judge":
            continue
        assert arm["error"] == "ValueError" and extract_label_json(text=arm["judge_output"]) is None
        ctx = public[key] if name == release["profile"] else from_history(arm, histories[key[0]], cfg["budget"])
        assert hashlib.sha256(ctx.encode()).hexdigest() == arm["context_sha256"]
        asyncio.run(verify_grade(cfg, official, questions[key], ctx, arm))
        checked[name] += 1
print(checked)
PY
```

| 原件 | SHA-256 |
| --- | --- |
| LoCoMo 数据 | `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4` |
| 题单 | `039ac5cf68f7686ec8cd65f94030ec88debf414494a8947a4877ab7332fd7a85` |
| cachly 归档 | `fae88340204ed2a2986252d27bc2f4875b310b4bd05248cce44b695f74cf5045` |
| E5 清单 | `e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091` |
| BGE 重排清单 | `12bff7ba1a198c7d56291c868298c58bdedaf4b61d002b438845962206ece12d` |
| 原始回执 | `1f5c75fa91df84281ec80fc21ad93326c41a2aa43015417e138597c9413a9af8` |
| 原生审计 | `ffef1d9b223e36b954f728889e8a4fb4c1176396b8e9b25ecae98d575ce55d47` |
| 配对报告 | `3cf3e7bd971f0a9752062a170885a281b14ef04a5c8a5cc4b9bf8f4b85ccf3a4` |
