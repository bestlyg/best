# 固定候选池的证据条数对照

2026 年 12 月 15 日，14 服务器。对照使用 `BestMemory.recommended`，48,000 字符、160 条证据及 640 条各通道候选上限。实验只将交付条数上限设为 320。将 `RecallPipeline.candidate_multiplier` 从 4 调为 2，使各检索通道仍最多生成 640 条。两臂共享模型权重、全文通道、RRF、完整历史、查询、字符计费及渲染。模型不读取任务标签、参考答案或标注。两边按题交替先执行。只复用开发数据。

| 面板 | 离线配对 | 原文发生变化 | 完整标注，160 → 320 | 所有标注齐全，160 → 320 | 召回 p50 毫秒，160 → 320 |
| --- | ---: | ---: | --- | --- | --- |
| LoCoMo | 120 | 120 | 142/178 → 161/178 | 93/119 → 103/119 | 163.61 → 163.90 |
| LongMemEval-S | 120 | 0 | 211/218 → 211/218 | 112/118 → 112/118 | 197.59 → 192.41 |

240 题都保留 160 条版本已交付的全部引用、原文区间和相对顺序。在新检出中独立重建 480 份交付，逐题核对引用、原文、区间、顺序和渲染摘要，全部一致。LoCoMo 覆盖 8 份对话，一题的标注位置无法确认。LongMemEval-S 有 2 题无正向消息标注。两侧都使用完整可见历史，共 195.314 秒，包含索引和原文覆盖复算。召回耗时受并行任务影响。原型的内存统计曾将元组区间与 JSON 数组直接比较，错误地把完整命中列为部分。逐题重建原文后更正。该问题仅影响原型的覆盖汇总，原件中的引用和区间保持原样。

以产品 v1 回执作只读事后诊断。115 道取得判分的推荐版输入与本轮 160 条摘要完全相同。其中 13 道答错，改为 320 条后有 2 道补齐全部标注。其余失分题没有新增标注原话。没有把旧判分当成本轮对照，也没有根据此诊断替换答题样本。

## LoCoMo 原生答题

按冻结开发面板前 5 题使用 OmniMemEval 原生回答和评分。两边使用同一 `qwen38_27b_junlian_tp4`。回答开启思考，8,192 token。裁判关闭思考，512 token。5 对共同有效，原生正确数 **5/5 → 5/5**，0 胜 0 负 5 平。实际 11 次答题尝试、10 次裁判，耗时 267.247 秒。5 对原文均改变，此批对照均已答对，无法观察正确率上升。改动会增加交付正文；保留现有产品条数。按原生函数重放 10 份回答请求和裁判结果用时 9.840 秒，无模型请求。

### 扩大到 120 道冻结开发题

14 上已完成完整开发池的原生配对。两臂逐题使用已离线复核的原文和顺序，保持原有的 640 条各通道候选、48,000 字符预算和同一答题、裁判模型。按 8 份完整历史平衡先行顺序，两臂各先行 60 次。同一题两臂依次执行，最多并行两题。旧 5 对只提供流程参照，本轮重新成对答题。LongMemEval-S 已核实两个条数上限的交付相同，此处只运行实际改变交付的 LoCoMo 面板。

| 交付条数上限 | 两侧共同有效 | 答对 | 独胜 | 交付字符中位数 | 模型请求，含重试 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 160 | 116/120 | 104/116 | 1 | 29,716 | 251 |
| 320 | 116/120 | 104/116 | 1 | 47,990 | 251 |

按 8 份完整历史成组重抽，320 条减 160 条的 95% 描述性区间为 [−2.56, +2.46] 个百分点。116 个共同有效题全部改变了输入，其中 49 题改变回答。共同有效题的交付字符总量增加 61.4%，准确率保持同分。共 4 对缺少共同判分，其中一对两臂都失败。160 条侧有 2 次回答耗尽长度却没有正文、1 次裁判解析错误；320 条侧分别有 1 次和 1 次。原生交互及模型等待合计 3,692.928 秒，继续以 160 条作为推荐上限。此轮使用冻结开发题。

14 服务器的运行原件为 `$B/receipts/dialogue-limit-native-pairs-P7O77DwX/answers.json`，SHA-256 为 `0ba35f45888c61b8bd8dbbc08996a19afb8210c4b1039242122a6b091441c747`。用 [4a3420e](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/4a3420ee0aabf33092f806e43ce3110c54a0649a) 独立重建全部 240 份输入，复核 237 次有效回答交换及已有裁判返回，结果与原运行汇总逐项一致。复核文件 `$B/receipts/dialogue-limit-native-audit-R8XuLTs4/audit.json` 的 SHA-256 为 `480796d6a44aa3ec849382a4655dfa1eb0c92f5283d0eb523920673d18e61498`。

在 14 的固定入口中执行下列命令。复跑与复核分别使用 `--run` 和 `--audit-only`。复跑时模型地址和凭据由环境提供。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/dialogue-limit-native-pairs-P7O77DwX"
O="$B/upstream/OmniMemEval-ff13e4a5"
cd "$D/checkout"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
inputs=(--omni "$O" --dataset "$O/data/locomo/locomo10.json"
        --manifest "$B/receipts/omni-locomo-panels-v1.json"
        --frozen "$B/receipts/dialogue-evidence-limit-jiHYZYBU/locomo.json")
"$B/omni-venv/bin/python" -P benchmarks/answer_dialogue_limit.py "${inputs[@]}" \
  --audit-only --receipt "$D/answers.json"
```

### 答错时已交付了什么

在同一批 116 个共同有效题上复算原话区间。两臂各有 12 道答错。这些题的官方消息标注均可解析。

| 失分题的交付情况 | 160 条 | 320 条 |
| --- | ---: | ---: |
| 官方标注消息全文齐全 | 7/12 | 9/12 |
| 至少一条标注消息缺失或不完整 | 5/12 | 3/12 |
| 某个已交付的连续原文区间可逐词找到参考答案 | 5/12 | 5/12 |
| 上一行限于官方标注消息 | 2/12 | 2/12 |

两题补齐全部标注后仍答错。一胜一负的两题在两侧都交付了完整标注。逐词匹配只观察参考答案的字面形式，无法判断同名词是否支持答案，也不覆盖改写、计算和跨消息推理。覆盖统计使用已经判完的开发回执。

在上面的原生答题检出和 Bash 环境中复算。

```bash
"$B/omni-venv/bin/python" -P - "$D/answers.json" "$O/data/locomo/locomo10.json" \
  "$B/receipts/omni-locomo-panels-v1.json" "$B/receipts/dialogue-evidence-limit-jiHYZYBU/locomo.json" <<'PY'
from collections import Counter
import json, re, sys, unicodedata
from pathlib import Path
from answer_dialogue_limit import panel_inputs
from omni_dialogue import cases

receipt, dataset, manifest, frozen = map(Path, sys.argv[1:])
items, _ = panel_inputs(frozen, manifest, dataset)
raw = json.loads(dataset.read_bytes())
annotations = {(c["sample_id"], str(i)): set(q["evidence"])
               for c in raw for i, q in enumerate(c["qa"])}
texts = {k: {row[1]: row[4] for row in history if row[4]}
         for k, history, _ in cases("locomo", raw)}

def words(text):
    return " " + " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", str(text)).casefold())) + " "

counts = {cap: Counter() for cap in ("160", "320")}
for (key, question, _, pools), row in zip(items, json.loads(receipt.read_bytes())["rows"], strict=True):
    assert key == (row["case"], row["index"])
    if not all(type(arm.get("correct")) is bool for arm in row["arms"].values()):
        continue
    for cap, arm in row["arms"].items():
        if arm["correct"]:
            continue
        ranges = pools[cap]["evidence_ranges"]
        assert arm["context_sha256"] == pools[cap]["context_sha256"]
        original, marked = texts[key[0]], annotations[key[0], str(key[1])]
        assert marked and marked <= original.keys()
        exact = words(question[2])
        matching = {ref for ref, spans in ranges.items() for a, b in spans
                    if exact.strip() and exact in words(original[ref][a:b])}
        counts[cap].update(
            wrong=1, complete=int(all(ranges.get(m) == [[0, len(original[m])]] for m in marked)),
            literal=int(bool(matching)), marked_literal=int(bool(matching & marked)),
        )
print(counts)
PY
```

## 漏交发生的阶段与一轮去重复验

2026 年 12 月 16 日在 14 对上述同一 LoCoMo 开发池继续复查。使用 `ac6401f` 的推荐装配、同一完整历史、E5 和字符及条数预算。先逐题复现已归档推荐版的交付引用及渲染摘要，再用原话标注核对每个阶段。对照获准候选的编号只在开发复核中暂存。

| LoCoMo 开发池 | 结果 |
| --- | ---: |
| 原始请求 / 完整历史 | 120 / 8 |
| 可定位标注的请求 / 标注消息 | 119 / 178 |
| 完整交付的标注 / 漏交 | 142 / 36 |
| 漏交标注已进入至少一个检索通道 / 两个通道 | 36 / 23 |
| 耗尽 160 条交付名额的漏交 / 其他阶段 | 36 / 0 |
| 已交付同一会话其它原话的漏交 | 35 / 36 |

漏交消息的最终排名为第 166～574 位。逐题复现预算遍历，归因发生在当前顺序下的条数耗尽。已经判错的 13 道旧开发题中，5 道共有 5 条可定位标注遗漏，另外 8 道已交付全部标注。不能据此把答错归因于漏交，也没有扩大 LoCoMo 的条数上限。

随后只替换组装器，验证最大边际相关性选材。候选从同一个 SDK、原始历史和有效候选池出发。在归一化相关分数中等权扣减同一发言人已选证据的最大相邻词对 Jaccard 相似度。只有实际入选的原话产生扣减，完全同分沿用原排名。每次按真实位置重新计入格式成本。策略只使用当前证据的正文、发言人和相关分数。对照采用已验证的同预算推荐交付，不增加候选名额或调用模型。

| LoCoMo 离线配对 | 原方案 | 最大边际相关性 |
| --- | ---: | ---: |
| 完整标注消息 | 142/178 | 143/178 |
| 标注原话齐全的请求 | 93/119 | 94/119 |
| 每题召回 p50 毫秒 | 159.38 | 465.43 |

120 次交付摘要全部改变。标注消息新增 3 条、移除 2 条，齐全题新增 1 题、减少 0 题。按 8 份完整历史重抽，消息覆盖差值的描述性 95% 区间为 [−1.10, +2.48] 个百分点，题级差值区间为 [0, +2.65]。逐题重建两侧 240 份交付，核对原话、位置、字符限制及摘要。本轮只测证据交付。

接下来的命令在 14 的原 SDK 检出验证已完成的 LoCoMo 原件。阶段重放和候选回放分别用时 44.176 秒、64.970 秒，包含该臂索引、召回和计数。对照的索引耗时沿用旧原件，两个阶段并非独立实时延时对照。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/dialogue-miss-stage-ACl7qc2R"
D="$B/receipts/dialogue-redundancy-budget-fkpTYi62"
cd "$B/receipts/action-observed-lesson-bwhwHrb7/checkout"
export PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
"$B/omni-venv/bin/python" -P "$D/audit.py" "$B" "$D/locomo.json" "$S/locomo.json" locomo \
  | cmp - "$D/locomo-audit.json"
```

| 原件 | SHA-256 |
| --- | --- |
| `$S/stages.py` | `174e6f392f3a0fd7fc42e41d1feef3e901d2f1a6e10bf62b9a0ccd9a6354dc2d` |
| `$S/locomo.json` | `f18483776d2f5c331558bc7c22cd5727d80755d016d545630c80871d39d01371` |
| `$D/compare.py` | `016d5ca1b30e5587b1e819a8f798a4c8d65e3b752811a4fa2be349c7dc90dfb9` |
| `$D/locomo.json` | `6302c3f91f20f866ec7779b9051edffcb1013941cd8998c1360e095828535ba3` |
| `$D/audit.py` | `57cf49c33279ad63fc48df67df862c30bbe2ee4e6922aed918d4293689046374` |
| `$D/locomo-audit.json` | `62bcbc4cbbebc7592d5220323ee678fa223aabc0529d8970f3c228498420a153` |

### LongMemEval-S 跨场景复验

同一组装策略在 120 份 LongMemEval-S 开发历史上用相同候选池、预算和 SDK 复验。120 道独立历史各一道题，118 道具有可定位标注。原方案漏交 7 条标注，均已进入全文和向量通道，排名第 42～141，遍历交付时因字符不足被跳过。

| LongMemEval-S 离线配对 | 原方案 | 最大边际相关性 |
| --- | ---: | ---: |
| 完整标注消息 | 211/218 | 203/218 |
| 标注原话齐全的请求 | 112/118 | 107/118 |

所有 120 道题的交付摘要均改变。候选少交付 8 条完整标注，未增加完整标注，5 道原本齐全的题出现缺失。按历史重抽的描述性 95% 差值区间，消息为 [−6.41, −1.37] 个百分点，齐全题为 [−8.47, −0.85] 个百分点。复核逐题重建 240 份交付的原文和格式摘要。阶段回放和候选回放分别用时 9,818.733 秒、9,317.228 秒，含索引、召回与统计，两者在并行运行中计时。证据退化使该策略止于离线筛选，现有推荐配置继续使用原组装。

在上面的 Bash 环境和 14 上的同一检出中运行。

```bash
"$B/omni-venv/bin/python" -P "$D/audit.py" "$B" "$D/longmemeval-s.json" "$S/longmemeval-s.json" longmemeval-s \
  | cmp - "$B/receipts/longmem-delivery-stage-review-Qde7ugmz/audit.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$S/longmemeval-s.json` | `37649dfe71b4fe884c17ed76c4068b1e33ce2127541ad2297334777a8e0536d8` |
| `$D/longmemeval-s.json` | `8274d69313a99d0b3a2ed5c0612cc76e05d893be3a032f291e055f9a40ac22b6` |
| `longmem-delivery-stage-review-Qde7ugmz/audit.json` | `1e912c1d235e0d2a62c88a723bf92dde2f20a4b23fda14112689263583847694` |

## 保留前 90% 原证据后的邻句试验

根据[遗漏位置复核](omni-protocol.md#已交付原话附近的遗漏)，在既有轮换开发清单上固定推荐版候选、48,000 字符预算和 160 条交付上限。先按原组装得到选择，保留最靠前的 90%（向上取整）及其顺序。随后让当前获准候选中与保留原话同会话、序号相差 1 的完整邻句优先进入剩余位置。原名次用于决定同一锚点下的顺序。剩余项沿用原预算计费。缺少位置、位置冲突或跨会话的来源不建立邻接。标注只在证据选完后核对。

14 上的 LoCoMo 开发轮覆盖 120 道题、8 份完整历史。两侧采用同一候选规模和宿主 SDK。以下计数仅针对能定位标注的 119 道题，另一道已有无法定位的标注。

| LoCoMo 离线配对 | 原方案 | 保留前排并补邻句 |
| --- | ---: | ---: |
| 完整标注原话 | 142/178 | 152/178 |
| 标注原话齐全的题 | 93/119 | 100/119 |
| 齐全且同会话标注原话顺序颠倒 | 2 | 5 |

120 道实际呈现的上下文都发生变化，交付新增和移除各 1,802 个引用，其中新增 13 条完整标注并损失 3 条。8 道题从缺失变齐全，1 道从齐全变缺失。轮次用时 28.937 秒，候选召回中位数 169.53 毫秒。另用独立脚本重建两侧 240 次交付，逐一检查预算、原顺序前缀、正文摘要及原文覆盖。该结果用于筛选召回策略。

同一参数复跑 LongMemEval-S 的 120 份开发历史，完整标注原话从 **211/218** 增至 **213/218**，标注齐全的请求从 **112/118** 增至 **114/118**。增加的 2 条原话分属两题，原先命中的标注均保留。120 道实际交付都发生变化，新增和移除引用分别为 575 和 409。运行用时 153.130 秒，召回中位数 211.02 毫秒。

LoCoMo 另固定开发清单开头 5 道题，来自 4 份历史，调用同一 OmniMemEval 答题模型和裁判。5 道题均有效，双方都答对 **5/5**，实际输入全部改变，有 3 道答案文本不同。两侧各 10 次模型请求，运行 32.915 秒，没有请求失败。独立重放核对了 10 份实际答题交换与判分。扩大原生配对已在 14 启动，使用两套各 120 道的完整开发清单，候选配置指纹均为 `edff9fb6a98d53b7bf1e5ed344d91fc14d7b720b88aeca94b75adea11c553111`。运行原件在 `receipts/dialogue-retained-neighbor-native-w3AG9GfN`。运行器 SHA-256 为 `603721a626486870f8c8f0479b4b8950fd9523a409f08192e5a24f579941158d`。


在 14 使用 `ac6401f` 的冻结检出复算。LoCoMo 和 LongMemEval-S 入口共用策略，面板名只用于装入官方历史和事后标注。独立回放只读已保存回执，在该轮的 `$D/native-checkout` 运行。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/dialogue-retained-neighbor-ZteU9WO7"
cd "$D/native-checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P "$D/verify_lo.py" "$B" "$D" | cmp - "$D/verify-lo.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/compare.py` | `43bca54c5ff9e3f32cf45b4ea83fad23c1e4baf881d07e3ebf1653010ac9e865` |
| `$D/locomo.json` | `f771faf8104e7d931548b5108880c8f43639e42e2c1d049a4617b8b608a25d1c` |
| `$D/verify_lo.py` | `884b9f110db5aa2a48a129fde8584d9d7b7320e3644e538bb9c6ff42afbf44bc` |
| `$D/verify-lo.json` | `5f0d68cf67991f746f863d744bd29eedbdddd140a6aee45c15d68517417074ca` |
| `$D/longmemeval-s.json` | `a70cbf9364ba01540abe1abec3881aef399e84bd9eea3c71c4d5828471b327fc` |
| `$D/native.py` | `a7d0d1be4c1570ac210491288ac3fdb8bef9bf2b669879330fa74d2489cd4f61` |
| `$D/native.json` | `790422a5d5830b496cd05ae9e0f0b5bdd77af9400d4160efb1c510400a3bb758` |
| `$D/native-audit.json` | `508731902ccf0aa5331e7eac48d4aa0185bb71ba0c78a29f9264df9db2bf218b` |

### LongMemEval-S 扩大原生配对

在 14 服务器完成 120 道共同有效开发题，对应 120 份历史。同一 Qwen3.8 27B 和 OmniMemEval 原生调用，答题开启思考且上限 8,192 token，裁判关闭思考且上限 512 token。原推荐版答对 **108/120**，邻句策略答对 **112/120**，4 胜 0 负，双侧精确 McNemar `p = 0.125`。两侧实际输入逐题变化，94 题答案正文有变化。实际调用分别为 242 和 241 次，包含重试，墙钟 1,623.179 秒。独立复核了 240 份原生问答交换和判分。

4 道候选独胜中只有 1 道增加了标注原话。完整的 120 题共有 2 道增加标注原话，没有丢掉此前完整命中的标注。其余答题差异不能直接由标注覆盖解释。以上属于已接触的开发历史。

策略已作为可选 SDK 组装器 [`retained_neighbor.compose`](../docs/guides/retrieval.md#保留前排证据再补邻句) 提供接入，保留比例默认 90。统一开发评估用 `--evidence-plugin retained_neighbor.compose` 选用相同的 SDK 装配。

### SDK 与统一评估入口复核

在 14 从 GitLab 检出 `331b467`，用具名插件重放冻结的 LoCoMo 和 LongMemEval-S 各 120 道开发题。逐题对照研究版和 SDK 版的来源引用、字符区间、交付顺序和正文摘要，240/240 对完全一致。LoCoMo 用时 23.666 秒，LongMemEval-S 用时 101.462 秒。SDK 193 项测试、评估契约 37 项测试、Ruff 和 MyPy 均通过。

`e0358d7` 的标准评估入口另跑 L3 轮换样本。两套对话各 5 次完整历史证据回放，共 10 次，耗时 29.638 秒。该轮只验证装配、装载与召回，无答题或判分调用。执行时在该提交运行以下命令。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/retained-neighbor-harness-XXXXXXXX")
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P benchmarks/evaluate.py --tier l3 --rotation 2026-W51-retained-neighbors \
  --panels locomo longmemeval-s --jobs 2 --evidence-only \
  --evidence-plugin retained_neighbor.compose --output "$D/offline"
```

| `retained-neighbor-sdk-verify-jRP805kw` 内的原件 | SHA-256 |
| --- | --- |
| `sdk_pair.py` | `ed6820a9b3c73a5f4f4917d9e5eddc3f9f639aeba79a567116f2903f8f78ff44` |
| `locomo.json` | `eb306adebaa4a6390c018a9685f8898b9db3b5dce5001bef16beae550ed59efc` |
| `longmemeval-s.json` | `ef6cb1a92bbd84f704e0f87d4cddf5d63b56dc948e2dbb52453b464552c208b0` |
| `tests.log` | `bbd79b84ff4a02e0c3015cabebf6f277746bb46dc2e042ed6e01d78fb4b18de8` |

### LongMemEval-S 原生回执复算

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/dialogue-retained-neighbor-ZteU9WO7"
N="$B/receipts/dialogue-retained-neighbor-native-w3AG9GfN"
A="$B/receipts/retained-neighbor-native-audit-mGXY9kCs"
cd "$D/native-checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P "$N/pair.py" "$B" "$D" "$N" longmemeval-s audit
"$B/omni-venv/bin/python" -P "$A/movement.py" "$B" "$D/longmemeval-s.json" "$N/longmemeval-s.json" \
  | cmp - "$A/movement.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$N/longmemeval-s.json` | `0aeff45fe5aa30ac848dd1edea0af73cc538cf42805bf9ad2e5157fdb99a93eb` |
| `$A/movement.py` | `8834ab05bc235fab3018591c95944b250137b74f11661bbe79cba9bc590436a5` |
| `$A/movement.json` | `dde3bfaf2875d3654e3b36fc41850a99c1b64ee862b343722939d3f8f3b78372` |

### 对同题的 Maasv 历史对照

同一开发清单的 120 道题中，有 1 道 Maasv 发布上下文超过 48,000 字符上限。对其余 119 道逐题重建完整发布上下文，复用已保存的原生模型响应。复核在 14 上覆盖推荐版、邻句版和 Maasv 三侧共 357 份原生输入及判分。两份历史运行使用同一模型标识、接口、OmniMemEval 提交、思考开关和输出上限。Maasv 来自此前公开集评估的已核验回执，生成时点与本轮不同。

| 119 道同预算开发题 | 答对 | 相对 Maasv 独胜 / 独负 |
| --- | ---: | ---: |
| Maasv 原始发布上下文 | 109 | — |
| 推荐版 | 107 | 2 / 4 |
| 保留前排并补邻句 | 111 | 3 / 1 |

邻句版领先 1.68 个百分点，双侧精确 McNemar `p = 0.625`。按历史编号重抽的描述性 95% 区间为 [−1.68, +5.04] 个百分点。这批题来自已接触的公开开发集，也未在同一运行中调度两侧。结果用于确定后续同时运行强对照的价值。

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/retained-neighbor-maasv-replay-RnpnUAs9"
cd "$B/receipts/retained-neighbor-sdk-verify-jRP805kw/checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P "$A/maasv.py" "$B" | cmp - "$A/maasv.json"
```

`$A/maasv.py` 的 SHA-256 为 `72ae524465eb3cd19d26e5cd70aaee659f7663327deb552781ea3ebf4c2d838a`，`$A/maasv.json` 为 `8aace33630905df307514e16a2cc4dfc4608cdf4252cc6130d15cd30313b2cf4`。

### LoCoMo 扩大原生配对与 cachly 历史对照

在 14 完成冻结开发清单的 120 道题，来自 8 份完整对话，和 LongMemEval-S 使用同一插件配置、48,000 字符、160 条、Qwen3.8 27B 与 OmniMemEval 原生回答及判分。推荐版与邻句版共同有效 **116/120**。推荐版答对 **103/116**，邻句版答对 **107/116**，5 胜 1 负。双侧精确 McNemar `p = 0.2188`，按历史重抽的描述性 95% 区间为 [−1.75, +9.38] 个百分点。推荐版缺 4 个判分，其中 3 个回答耗尽长度、1 个裁判响应无法解析。两侧实发模型请求分别为 251 和 245 次，含重试。墙钟 3,000.207 秒，独立重放核对了 237 份已有原生回答及对应评分。

使用此前同端点、模型标识、思考开关和输出上限运行的 cachly 发布上下文作历史对照。120 题均可在 48,000 字符内恢复原上下文。邻句版与 cachly 共 **119 对有效**，分别答对 **108/119** 与 **109/119**，5 胜 6 负。三侧共同有效的 **116 题**中，推荐版、邻句版和 cachly 分别答对 **103、107、108**。历史对照来自不同运行时段。两套原生对话开发配对都比推荐版多答对四题，仍需独立历史和同批强对照来验证，插件保持可选。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/dialogue-retained-neighbor-ZteU9WO7"
N="$B/receipts/dialogue-retained-neighbor-native-w3AG9GfN"
A="$B/receipts/retained-neighbor-cachly-replay-Zo3ieEOd"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
(cd "$D/native-checkout" && \
  "$B/omni-venv/bin/python" -P "$N/pair.py" "$B" "$D" "$N" locomo audit) \
  | jq -cS 'del(.audit_seconds)' | cmp - <(jq -cS 'del(.audit_seconds)' "$A/native.json")
(cd "$B/receipts/retained-neighbor-sdk-verify-jRP805kw/checkout" && \
  "$B/omni-venv/bin/python" -P "$A/cachly.py" "$B") | cmp - "$A/cachly.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$N/locomo.json` | `0b82e95fe52312884d80e1700895f2c7c207664c494760c1dcc3a1cba9a7bc5d` |
| `$A/native.json` | `fb9ca773d2603cc816ec7fa531f7cfad00c00e90c207e7278609a7d74e158438` |
| `$A/cachly.py` | `34b960ce729b0162dcd9f093673dd529aad4e6f1c66f79a4545760f5c4783472` |
| `$A/cachly.json` | `57189c14eb5d2bcc53a18177146f0e44fbf354e8b7c7e526aa016abc2f9b9425` |
| `$A/three-way.json` | `cda1167adc7d2aaadffe1aeda4b3c6c10c3ebc8270720de497ee0ad96246e43a` |

### 两套对话的失分与已交付原文

在 14 用两套完整开发回执和 SDK 重放原件，逐题核对呈现正文摘要后统计标注。仅计双方均有判分的题。标注仅在评估结束后用于诊断，原文齐全也不能证明其内容足以回答问题。

| 观察量 | LoCoMo 推荐版 → 邻句版 | LongMemEval-S 推荐版 → 邻句版 |
| --- | ---: | ---: |
| 答错 | 13 → 9 | 12 → 8 |
| 答错且标注消息全文已齐全 | 7 → 6 | 9 → 7 |
| 答错且仍缺至少一条可定位的标注消息 | 6 → 3 | 1 → 0 |
| 答错且无可判定的标注 | 0 → 0 | 2 → 1 |
| 候选独胜中实际增加标注消息的题 | 1/5 | 1/4 |

LongMemEval-S 的 120 份完整历史各不相同。按非空消息的正文与角色核对，19 段带标注的可见会话也出现在其他题的历史中，涉及 32 题。只按这些标注会话连接得到 102 组。若将所有共享会话均作为连边，120 题连成同一组。上文按整条历史重抽的区间仅作描述，不能作为独立留出的置信区间。

14 复算脚本在 `$B/receipts/retained-neighbor-loss-stage-eOroIM2L`。从 `$B/receipts/retained-neighbor-sdk-verify-jRP805kw/checkout` 运行，使用与上节相同的 `PYTHONPATH`。

```bash
A="$B/receipts/retained-neighbor-loss-stage-eOroIM2L"
"$B/omni-venv/bin/python" -P "$A/audit.py" "$B" | cmp - "$A/audit.json"
```

`$A/audit.py` 的 SHA-256 为 `3dd9345929df5e674436fd710db12cd46a7fd7aa12677375f108664485a1727a`，`$A/audit.json` 为 `31f98c9b07fd75f28c80f3dd55e706e664a12efb6e5ef95a88d2706acd78e141`。

### 同批重跑公开对照

在 14 冻结同一组开发题、选材及模型设置，重跑当前 SDK 的邻句版与两套公开发布上下文。核对 [OmniMemEval 当前公布的结果](https://github.com/MemTensor/OmniMemEval/blob/main/docs/user_memory/results.md)，LoCoMo 与 LongMemEval 的已复现表对应分数最高的发布结果仍是 cachly 和 Maasv。按同一个 48,000 字符上限，LoCoMo 入组 120 道、来自 8 份对话，两侧各先答 60 道。LongMemEval-S 有一道发布上下文超限，入组 119 道，两侧分别先答 59 和 60 道。发布上下文逐字保留，候选输入逐题按新 SDK 回放的来源和区间重建。两臂在同一轮以同一模型重新作答和判分。

运行目录为 `neighbor-concurrent-published-VOUZuMCi`。冻结输入不含已保存的答案或判分。准备和预检不调用模型，完成后的审计只从官方题面、冻结交付和回执重建问答交换。

```bash
B="$HOME/best-memory-eval"
A="$B/receipts/neighbor-concurrent-published-VOUZuMCi"
S="$B/receipts/retained-neighbor-sdk-verify-jRP805kw"
N="$B/receipts/dialogue-retained-neighbor-native-w3AG9GfN"
O=$(mktemp -d "$B/receipts/neighbor-concurrent-published-repeat-XXXXXXXX")
cd "$S/checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
for panel in locomo longmemeval-s; do
  "$B/omni-venv/bin/python" -P "$A/prepare.py" "$B" "$O/$panel-frozen.json" "$S" "$N" "$panel"
  cmp "$A/$panel-frozen.json" "$O/$panel-frozen.json"
  "$B/omni-venv/bin/python" -P "$A/pair.py" "$B" "$O" "$panel" preflight
done
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$A/prepare.py` | `c7d68a467ab1551051209208917f45e95f914d6cccc8e9ceb9a950777a73f365` |
| `$A/pair.py` | `f1249daa25ab8ce4e2a36bc1927980711c0ab9813e66210c513b56949a2654e9` |
| `$A/locomo-frozen.json` | `f37d5cd8f58a7ed4a462542ab5345b5f2e0f240902ca749d235fa5c795bf606e` |
| `$A/longmemeval-s-frozen.json` | `7aa360d77aa535a6dfa7767290cffc600ac4923040ff2e4c9f23902ab65b1f6b` |

#### LongMemEval-S 同批配对完成

119/119 对共同有效。邻句版答对 **109/119**，Maasv 发布上下文答对 **112/119**，候选 2 胜 5 负。两侧同一轮重新回答、判分，分别发送 239 次和 241 次模型请求，包含重试。在线墙钟 1,655.853 秒。独立复核在 14 重放 238 次答题交换及原生判分，两侧实际交付字符中位数分别为 47,985 和 15,940。此处复用已冻结交付，在线阶段未重新计量召回耗时。

逐题差值为 −2.52 个百分点，双侧精确 McNemar `p = 0.453125`。按 119 份完整历史重抽的描述性区间为 [−6.72, +1.68] 个百分点。把跨题共享的带标注会话也作为连边后剩 101 组，区间为 [−6.35, +0.86] 个百分点。若计入全部共用背景会话，119 题连成同一组。仍按公开开发题复验报告。

历史对照中观察到的领先没有复现。逐侧比较同题、同上下文的旧答复，邻句版 119 个共同有效题中有 78 个回答正文变化，2 个判分变化。Maasv 有 118 个共同有效题，81 个正文变化，2 个判分变化。两侧四次判分变化都伴随回答变化。两次运行记录了相同的模型标识与生成参数。当前 10 道候选错题中，8 道已交付所有可定位的标注消息，1 道少一条，1 道无可判定标注。标注只用于事后诊断。继续把邻句版作为可选组装器。

```bash
R="$B/receipts/dialogue-repeat-agreement-cRb5Xszs"
cd "$S/checkout"
env -u MODEL_ENDPOINT -u BEST_MEMORY_API_KEY "$B/omni-venv/bin/python" -P "$A/pair.py" "$B" "$A" longmemeval-s audit
env -u MODEL_ENDPOINT -u BEST_MEMORY_API_KEY "$B/omni-venv/bin/python" -P "$R/agreement.py" "$B" longmemeval-s final \
  | cmp - "$R/longmemeval-s.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$A/longmemeval-s.json` | `685153cc059d5f48f017e835e3b4280fd5e3220b9d2b4456b8cf345dd4f97266` |
| `$R/longmemeval-s-native-audit.json` | `13ab2d8d9072da252dfcfdb33d9daf5b69737bff65b7525d776a12dfd6661c34` |
| `$R/agreement.py` | `fb71e6c07bcdc27ec15911be9964d2dad50f5546ddfc5a7e5df3bb86eb6b73b0` |
| `$R/longmemeval-s.json` | `f9e8bfd4699156c9cb951f26a4aae3f9ca369be5d750cde8f7e6db0f1ee99c62` |

#### LoCoMo 同批配对完成

120 道冻结开发题全部尝试，覆盖 8 份完整历史，得到 **114 对共同有效**。邻句版答对 **101/114**，Cachly 发布上下文答对 **104/114**，候选 3 胜 6 负。两臂分别发送 248 次和 247 次模型请求，含重试。答题及判分墙钟 2,720.614 秒。候选 2 次因达到回答上限而无正文，另有 1 次裁判响应无法解析。Cachly 有 3 次回答达到上限而无正文。6 对各有一侧缺少有效判分，原件保留失败。独立复核在 14 重放 235 次已有回答交换及原生判分。实际交付字符中位数分别为 30,011 和 26,694。

共同有效题的差值为 −2.63 个百分点，按完整历史重抽的描述性 95% 区间为 [−9.02, +4.20] 个百分点，双侧精确 McNemar `p = 0.5078125`。把 6 对未完成按差值最不利与最有利两端分别计入后，全批差值界限为 [−4.17, +0.83] 个百分点。

与各自前次已保存的相同输入分别对照。邻句版有 117 对共同有效，其中 57 份回答正文变化，5 份判分变化。Cachly 有 116 对共同有效，其中 52 份回答正文变化，3 份判分变化。8 次判分变化都伴随回答变化。本次邻句版的 13 道错题中，10 道的标注原文齐全，3 道至少缺一条标注消息。标注只参与完成后的诊断。两项同批开发面板都没有显示候选超过对应的公开发布上下文，邻句组装继续保持可选。

沿用上段的 Bash 路径和环境，在同一检出重放。

```bash
env -u MODEL_ENDPOINT -u BEST_MEMORY_API_KEY "$B/omni-venv/bin/python" -P "$A/pair.py" "$B" "$A" locomo audit
env -u MODEL_ENDPOINT -u BEST_MEMORY_API_KEY "$B/omni-venv/bin/python" -P "$R/agreement.py" "$B" locomo final \
  | cmp - "$R/locomo.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$A/locomo.json` | `d9c8f6bcb03ad4cdc86e765046170428de7416deee0661f62de48169fbd09b50` |
| `$R/locomo-native-audit.json` | `0972fa1fcd4acae14ab8c37f0ff3888dcdce527a1fb76e4e8b8bacddf0adad79` |
| `$R/locomo.json` | `7c9db11509f7207829da5140cefb905180c3a806c98ba215f7a7cfbb14cdfc08` |

### 保持候选池的交付字符预算对照

2026 年 12 月 16 日在 14 回放两套各 120 道的冻结开发题。每题只生成一份已核验的排名候选，交给同一个 `retained_neighbor.compose` 组装器。上游召回仍使用 48,000 字符和 160 条的同一请求配置。只在最终组装器内部替换字符上限，依次比较 48,000、36,000 和 24,000。三侧共享完整历史、向量、前排保留比例和原文成本计算。所有 240 份 48,000 字符的交付摘要与既有同批对照完全相同。原件均逐条重建正文和区间，另用独立复核器对 720 份交付复算。

| 面板 | 最终上限 | 改变交付 | 完整标注消息 | 标注原话齐全 | 实际交付字符中位数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 48,000 | 0/120 | 152/178 | 100/119 | 30,011 |
| LoCoMo | 36,000 | 0/120 | 152/178 | 100/119 | 30,011 |
| LoCoMo | 24,000 | 120/120 | 144/178 | 96/119 | 23,986 |
| LongMemEval-S | 48,000 | 0/120 | 213/218 | 114/118 | 47,985.5 |
| LongMemEval-S | 36,000 | 120/120 | 208/218 | 110/118 | 35,986 |
| LongMemEval-S | 24,000 | 120/120 | 198/218 | 103/118 | 23,988 |

LoCoMo 离线回放用时 33.741 秒，LongMemEval-S 用时 167.911 秒，均未请求模型。标注只在交付后计数。压缩到一半使两项都少交付完整原文。36,000 在 LoCoMo 的交付逐字相同，在 LongMemEval-S 减少约四分之一正文，同时少交付 5 条标注消息。

后续原生探针固定取原清单第 6～10 题，只比较 48,000 与 36,000。两项各覆盖 5 份历史。LoCoMo 输入相同并跳过答题，LongMemEval-S 逐题重答和判分。格式、先行顺序分派规则与模型配置沿用同批对照。选材仅使用原始可见历史和实际查询。

LongMemEval-S 取得 5/5 个有效配对，两侧均为 **4/5**，0 胜 0 负。5 份上下文均改变，4 份实际回答正文不同。完整标注消息从 9/9 降为 8/9。总共 20 次答题及裁判请求，在线耗时 55.512 秒，无失败。独立复核重放 10 份已有回答及其原生判分。该轮没有显示缩减预算能提高答题分，推荐版仍用 48,000 字符上限。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/dialogue-final-composition-budget-esQ0j4F4"
cd "$B/receipts/retained-neighbor-sdk-verify-jRP805kw/checkout"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
"$B/omni-venv/bin/python" -P "$D/audit.py" "$B" "$D" | cmp - "$D/audit.json"
for panel in locomo longmemeval-s; do
  "$B/omni-venv/bin/python" -P "$D/native.py" "$B" "$D" "$panel" preflight
done
"$B/omni-venv/bin/python" -P "$D/native.py" "$B" "$D" longmemeval-s audit | cmp - "$D/native-audit.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/budget.py` | `3c5e33bc78781bb3ce80aec7dfef6c37f6c1bf51e8f139332907a1e326aad53a` |
| `$D/locomo.json` | `ebef8b8b605eea0dd7b7d292a0a6c33526087569215159422b5b3ebd230566a8` |
| `$D/longmemeval-s.json` | `552d87dcc89ca7f18e08af6d5134734b5c3486a5b8ecc4448487d0c484f4c01a` |
| `$D/audit.py` | `f4a54ddfb87cae373c6b7cbdd8f5462b68b59671eed0ff766f20ee816e216a01` |
| `$D/audit.json` | `b2adfe629f7bf4b9c9fd5674a9f9ba36a0d35adce96c23567aba155aafb7a8c3` |
| `$D/native.py` | `6885232e4f69a64de8394f95ef66bf1c0c6e0f72ccb12edabbd833c4b9adf033` |
| `$D/longmemeval-s-native.json` | `7988f45c0fe54ce54ef5da917eaa598524a0c471cdf63be65a207b7de67c6a6a` |
| `$D/native-audit.json` | `cc1a8919e129d1f74c5287375c4ad7fc70d29f98aeba74389df920922e494a5f` |

#### 同批失分题上的答案字面可见性

对两份完整同批回执的共同有效题，先重建已核验的候选和公开对照上下文，再只检查候选答错的题。把官方参考答案归一化为词序列，检查候选单个连续原文区间或公开侧发布正文是否完整包含它。词序列重复可能来自无关提及。改写、时间计算与跨段推理可能无法字面匹配。该统计仅作失分诊断。

| 面板 | 候选答错 | 标注原话齐全 | 候选能字面找到参考答案 | 仅公开侧能字面找到参考答案，且公开侧答对 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 13 | 10 | 6 | 1 |
| LongMemEval-S | 10 | 8 | 4 | 0 |

两套同批对照的 11 道候选独负题中，只有 1 道满足最后一列的条件。其余情况仍需检查上下文是否支持答案、对象与时间关系是否清楚，以及模型如何使用这些内容。此处不把字面缺失直接归因给召回。

```bash
"$B/omni-venv/bin/python" -P "$D/failures.py" "$B" | cmp - "$D/failures.json"
```

`failures.py` 与 `failures.json` 的 SHA-256 分别为 `e6bda5d5d70b6c2ee80aa5426a6551de43e20309c333e5ea6fefb370fee13ccb` 和 `ee390f0a9115535e4fac818355dde1af87bfaa1aa5708e0450bacc2fe2a2870a`。复核读取已完成的原件，无需模型。

### 在 BGE 重排之后补邻句

在 14 使用 `c996431` 和两项冻结开发清单各自的前五道题。两臂共享 E5、候选池及 BGE 的前 320 条重排。每题按数据指纹复用同一次 BGE 计分，两侧只切换预算组装器，呈现仍按原生历史顺序。LoCoMo 对照的五份输入与此前 BGE 冻结回执逐份相同。两项共用 48,000 字符和 160 条上限。两项各 5/5 共同有效，所有十对输入都改变。

| 面板 | 可见标注消息 | BGE | BGE 后补邻句 | 候选胜 / 负 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo，4 份历史 | 均为 7/8 | 4/5 | 5/5 | 1 / 0 |
| LongMemEval-S，5 份历史 | 均为 12/12 | 5/5 | 4/5 | 0 / 1 |

两项分别用时 70.151 和 80.745 秒，各 20 次答题及判分请求。20 次原生回答交换及判分已独立重放。小样本未显示稳定组合收益，BGE 与补邻句仍可由宿主分别配置。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/retained-neighbor-bge-preflight-WQLZOsOc"
N="$B/receipts/retained-neighbor-bge-native-7AaBKUTp"
cd "$B/receipts/lesson-cited-steps-sdk-oC1AD4O5/checkout"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
for panel in locomo longmemeval-s; do
  "$B/omni-venv/bin/python" -P "$N/pair.py" "$B" "$D" "$N" "$panel" audit
done
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/locomo.json` | `8c363e343b9bd1062067b93479394634cffa7c00022a962da86511e3438f1216` |
| `$D/longmemeval-s.json` | `f0486c77fab771b17b29a4721d79d07f17229367b598940d1b14dfbaf857807a` |
| `$N/pair.py` | `3eef6f15c7693353c9c52b4e5b2d25b5e5dc9cc9ec3359010eda72be9c8318ff` |
| `$N/locomo.json` | `738eb862059ec4852ddc73e8951fb4d89e914a5ae757b5b4d0ce5a6dd82af119` |
| `$N/longmemeval-s.json` | `54fd17e395f43793162b6af0288e190c739e68aa7f9014dfa50741da2a3ce088` |

## 复现

在 14 使用提交 `3a037fc` 的 SDK 和复核入口。输出到新的目录。完整回执保留在 14，仅发布摘要。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-3a037fc28a"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
D=$(mktemp -d "$B/receipts/dialogue-cap-repeat-XXXXXXXX")
"$B/omni-venv/bin/python" -P benchmarks/replay_dialogue_limit.py --root "$B" --output "$D/current"
```

| 14 回执路径 | SHA-256 |
| --- | --- |
| `dialogue-evidence-limit-jiHYZYBU/locomo.json` | `556a783b532424371d6d1f674f2ac5dfb51268b7e3aa3bbe561351f37b578695` |
| `dialogue-evidence-limit-jiHYZYBU/locomo-audit.json` | `2a12b3115889afd319ed6d5539874e51afe8d3736d923a5d81e7d4f9a0b73369` |
| `dialogue-evidence-limit-jiHYZYBU/longmemeval-s.json` | `ec4a8e0335ff8c43be63ae49403fdefe2c000c72a9dd856b7a537f4fc43c3036` |
| `dialogue-evidence-limit-jiHYZYBU/longmemeval-s-audit.json` | `77b4875f17200a86829e554333fdabed5052916e2d386e4bd3d7657ae2c3d04d` |
| `dialogue-cap-dev-EUqcUfUs/audit.json` | `01fdd478213ea42c6c702faaa833cf56aafb202a670659f5ac88572755f5ef54` |

原生重放使用 `6d8f771` 的原 SDK 检出。校验冻结面板和执行先后，按区间恢复两臂原始输入，再调用 OmniMemEval 的原生函数复算判分。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-6d8f7711fc"
set -eu
export PYTHONPATH=src:benchmarks
"$B/omni-venv/bin/python" -P - "$B" <<'PY'
from pathlib import Path
import asyncio,json,sys,hashlib,time
from benchmark_order import candidate_first_questions
from omni_dialogue import cases,load_omni
from product_baseline import fingerprint
from replay_omni_contexts import from_history,verify_grade
from smoke import digest

b=Path(sys.argv[1])
u=b/'upstream/OmniMemEval-ff13e4a5'
point=b/'receipts/dialogue-evidence-limit-jiHYZYBU/locomo.json'
path=b/'receipts/dialogue-cap-dev-EUqcUfUs/audit.json'
panel=b/'receipts/omni-locomo-panels-v1.json'
dataset=u/'data/locomo/locomo10.json'
assert digest(path)=='01fdd478213ea42c6c702faaa833cf56aafb202a670659f5ac88572755f5ef54'
assert digest(point)=='556a783b532424371d6d1f674f2ac5dfb51268b7e3aa3bbe561351f37b578695'
report=json.loads(path.read_bytes());p=report['protocol']
source=json.loads(point.read_bytes())
manifest=json.loads(panel.read_bytes())
assert report['done'] and fingerprint(p)==report['protocol_sha']
assert (digest(point),digest(panel),digest(dataset))==(p['frozen'],p['panel'],source['protocol']['dataset'])
assert p['units']==manifest['panels']['dev'][:5] and p['seed']==manifest['seed']
rows={(r['case'],r['index']):r['arms'] for r in source['rows']}
original={k:(h,{q[0]:q for q in qs}) for k,h,qs in cases('locomo',json.loads(dataset.read_bytes()))}
first=candidate_first_questions(p['units'],p['seed'])
async def main():
    start=time.perf_counter()
    official=load_omni(u)
    totals=[0,0]
    for (k,i), row in zip(p['units'],report['rows'],strict=True):
        assert (k,i)==(row['case'],row['index'])
        assert row['order']==(['320','160'] if (k,i) in first else ['160','320'])
        hist,qs=original[k]
        for j,cap in enumerate(('160','320')):
            arm=row['arms'][cap]
            evidence=rows[k,i][cap]
            ctx=from_history(evidence,hist,source['protocol']['budget'],preserve_order=True)
            assert hashlib.sha256(ctx.encode()).hexdigest()==arm['context']==evidence['context_sha256']
            assert len(evidence['evidence'])<=int(cap) and len(ctx)==evidence['context_chars']
            await verify_grade(dict(p,kind='locomo'),official,qs[i],ctx,arm)
            totals[j]+=arm['correct']
    print('native valid pairs',len(report['rows']),totals,'seconds',round(time.perf_counter()-start,3))
asyncio.run(main())
PY
```

