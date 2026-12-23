# 多跳原文关联的开发复验

2026 年 12 月 15 日，14 服务器。**只保留一条能逐字相连的路径，未改善答题，还丢失了原先可见的证据。** [文本关系链](../docs/guides/evolution.md#用原文检查跨段关联)保留为可选的解释工具。停止用单链替换原证据，未晋升。SDK 验证相邻片段是否确有共同词，无法据此推断关系成立、最新状态或指代唯一。

## 同输入的开发对照

使用 MemoryAgentBench 官方 FactConsolidation 多跳 262K 全量公开材料的前 5 题，顺序预先固定，来自 1 份完整历史。没有动独立留出。原生分块共 67 个。查询、来源和每次授权的连续区间提供给解释插件，标准答案只用于判分和事后诊断。

1. 用 `0c91549` 的 `recommended_config()` 加已有 `linked.passages`，沿用 `PASSAGE_POOL` 的 16 个起点、48 个关联区间和 2 跳。保持原全文、E5、RRF、48,000 字符和 160 条限制。两侧都使用这份研究配置的选材，**没有直接和推荐版比较**。每题 64 段，分布在 38 到 43 个来源版本中。首次建库、编码和召回共 147.629 秒，包含首次正文编码，超过 120 秒离线目标。5 次原始召回 p50 约 1.0 秒。
2. 以 `f3897f8` 在完整历史中重建两侧共有的选材和顺序。候选侧仅增加一次 `evidence.chain`，最多 8 步、输入 JSON 16,000 字符。模型只提出编号与连接词。逐步检查后只取对应的原文区间，沿用原引用和原文顺序，不注入生成的答案。无有效路径时保留全部原候选。插件额外用时 p50 951 毫秒。两侧共用 5 份固定输入，路径长度依次为 2、2、3、0、2，4 题改变交付。
3. 两侧使用相同的 `qwen38_27b_junlian_tp4`、温度 0、关闭思考，原生模板、10 token 生成上限和 `substring_exact_match`。推理提案最多 1,024 token。按 `chain-dev-v1` 固定先后顺序，相同输入的 1 题复用同一次原生调用。共 5 次提案、9 次回答、0 次模型判分。提案及重建约 6.90 秒，含回答 9.62 秒，不含进程初始化、原始分块和上一步独立建库。

| 指标 | 关联候选 | 只保留验证通过的链，无链沿用原选择 |
| --- | ---: | ---: |
| 原生答对 | 0/5 | 0/5 |
| 实际新回答次数 | 5 | 4 |
| 回执中达到长度限制的回答，含复用 | 5 | 2 |
| 5 题总交付字符 | 21,861 | 4,669 |
| 单个连续区间中出现参考文本的题数 | 2/5 | 0/5 |

有效 5/5，0 胜 0 负 5 平，无接口失败。均来自同一历史，不能估计跨历史置信区间。按官方归一化函数复核，5 题参考文本都出现在完整历史、均不在问题中。未用参考文本筛选候选或调节参数。引用足够短、模型正常停止、连接词能回切原文，均不能证明完整推理链正确。

## 在 14 重放

原件在 `~/best-memory-eval/receipts`。交付前的 5 组候选 `chain-base-f6tpyy5r/check.json` 摘要为 `e9f8903fdcb8544ce080ac306d350651ea7f8e6602c1ec8dfacb5fd6523bff70`。后续试验协议指纹 `e976c699cd1631cecce8842f45d77e2e64c339c96e2014dc927b03ddb0d73ed3`。以下命令从冻结的选材开始，重新执行原生分块、SDK 回读、连接核验、答题请求摘要和原生判分。不会重新编码向量或请求模型。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-f3897f88d9"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
"$B/venv/bin/python" - "$B" <<'PY'
import asyncio, json, sys, subprocess
from collections import Counter, defaultdict
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, TextSpan
from best_memory.plugins.evidence_chain import ChainConfig, EvidenceChainReader
from best_memory.ports import Model
from best_memory.text import project_spans
from benchmark_order import candidate_first_questions
from merge_memoryagentbench_shards import count_reference_presence
from official_memoryagentbench import (load_inputs, load_official, official_conversation, digest,
    RAG_AGENT, native_grade, render_context, UPSTREAM_REVISION)
from omni_dialogue import dialogue_digest
from product_baseline import MODEL, BUDGET, LIMIT, selection_digest, fingerprint

B = Path(sys.argv[1])
U = B / "upstream/MemoryAgentBench"
dataset = B / "data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
cfg = U / "configs/data_conf/Conflict_Resolution/Factconsolidation_mh_262k.yaml"
config, cases = load_inputs(U, cfg, dataset)
module, normalize, format_chat, score, get_template, _ = load_official(U)
from utils.eval_other_utils import normalize_answer
case, raw = next(iter(cases.items()))
chunks, qas, queries = official_conversation(module, normalize, config, raw)
base = B / "receipts/chain-base-f6tpyy5r/check.json"
audit = B / "receipts/chain-trial-n9gOT82D/audit.json"
assert digest(audit) == "4c4b003f7257418928c499238c636d4cea4a5b04893b2986c0c1e12a9eaaa8b4"
before = json.loads(base.read_bytes())
report = json.loads(audit.read_bytes())
p, ep = report["protocol"], before["protocol"]
assert p["base"] == digest(base) and ep["case"] == case and p["done"]
assert p["commit"] == subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip()
assert p["fingerprint"] == fingerprint({k:v for k,v in p.items() if k not in ("done","offline_seconds","fingerprint")})
assert (ep["dataset"], ep["upstream_config"], ep["budget"], ep["limit"]) == (digest(dataset), digest(cfg), BUDGET, LIMIT)
assert (p["model"], p["tokens"], p["official"]) == (MODEL, config["generation_max_length"], UPSTREAM_REVISION)
calls = iter(report["trace"])

class Replay(Model):
    """只提供原运行的连接提案。"""
    async def complete(self, *args):
        raise AssertionError

    async def complete_json(self, system, prompt, *, schema):
        call = next(calls)
        assert call["prompt_sha"] == fingerprint([system, prompt, schema])
        return call["response"]

async def run():
    space = SpaceRef("evaluation", case)
    scope = AccessContext("evaluation", case, {space}, {space})
    docs = [Source(SourceRef(space, "inline", str(i), "1"), {"session":case, "ordinal":i}, "user", None, text)
            for i,text in enumerate(chunks)]
    system = get_template(config["sub_dataset"], "system", RAG_AGENT)
    first = candidate_first_questions([(case,i) for i in range(5)], p["seed"])
    reader = EvidenceChainReader(ChainConfig(**p["chain_config"]), Replay())
    async with BestMemory(environ={}) as app:
        e = app.engine
        await e.observe(scope, space, docs)
        for i, r, s in zip(range(5), before["rows"], report["rows"], strict=True):
            assert i == r["index"] == s["index"]
            assert s["order"] == (["chain","base"] if (case,i) in first else ["base","chain"])
            full = await e.read_evidence_batch(scope, [docs[int(k)].ref for k in r["evidence"]], query=queries[i])
            hits = [project_spans(h, tuple(TextSpan(a,b) for a,b in r["evidence_ranges"][h.ref.source_id]))
                    for h in full]
            assert selection_digest(hits) == r["selected"]
            path = await reader.read(e, scope, queries[i], hits)
            assert fingerprint([asdict(step) for step in path]) == s["path_sha"]
            groups = defaultdict(list)
            for step in path:
                x = step.evidence
                groups[x.ref].extend(x.spans or (TextSpan(0, len(x.text)),))
            kept = [project_spans(x, groups[x.ref]) for x in full if x.ref in groups] if path else hits
            q, gold, _ = qas[i]
            for name, items in (("base",hits), ("chain",kept)):
                a = s["arms"][name]
                ctx, ids = render_context([(h.ref.source_id,h.text) for h in items], BUDGET)
                assert len(ids) == len(items) <= LIMIT and sha256(ctx.encode()).hexdigest() == a["context_sha256"]
                if name == "base":
                    assert a["context_sha256"] == r["context_sha256"]
                req = dict(model=MODEL, temperature=0, messages=format_chat(message=ctx+"\n"+q, system_message=system))
                assert dialogue_digest(req, False, p["tokens"], [a["answer"], a["finish_reason"]]) == a["exchange"]
                assert all(a[k] == v for k,v in native_grade(score,a["answer"],gold,config,dataset).items())
                a["evidence_ranges"] = {h.ref.source_id:[(span.start_char,span.end_char)
                    for span in h.spans or (TextSpan(0,len(h.text)),)] for h in items}
    assert next(calls, None) is None
    stats = {k:Counter() for k in ("base","chain")}
    count_reference_presence(stats, report["rows"], chunks, qas, queries, normalize_answer, None)
    for name,v in stats.items():
        print(name, v["checked"], v["visible"], sum(r["arms"][name]["correct"] for r in report["rows"]))

asyncio.run(run())
PY
```


## 保留全部原文的顺序对照

2026 年 12 月 15 日，在 14 使用 [3920511](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/392051179999174c7294ef328ffeef95fa8adea3) 复用上面的冻结片段池和 5 份连接提案。两侧均保留原始版本、正文、区间和预算。候选通过 `order_refs` 将有效的跨来源路径提前，其余来源保持相对顺序。源文本和截取范围相同。保持同一原生模板、判分、10 token 上限、模型和温度。重新回答 9 次，顺序相同的 1 对共用实际响应。连接提案全部按请求指纹复用，没有新增形成调用。

| 指标 | 原顺序 | 路径优先 |
| --- | ---: | ---: |
| 判分正确 / 有效 | 0/5 | 0/5 |
| 原生回答触及长度上限，含共用 | 5 | 4 |
| 连续原文含参考文字 | 2/5 | 2/5 |
| 交付字符合计 | 21,861 | 21,861 |

4 题改变原文顺序，无请求失败。运行 53.803 秒。多题共用一份历史，本轮没有可估计的跨历史区间。标准答案仅参与原生评分和事后覆盖统计。结果未证明只改变顺序能补齐关系或提高答题正确率，保留为可选展示方式。原件 SHA-256 为 `06733428c78051228d82d9a6054030ff3fdd75e06d94b81807c29b683e4d8bc2`，协议指纹 `6325e191684d7c76f54280c3db88621af3e2bfd5960c3625d3e5f68571694722`。复核重新执行分块、授权读取、区间和连接验证、答题指纹以及原生判分。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-3920511799"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
"$B/venv/bin/python" -P benchmarks/evidence_path_order.py --root "$B" \
    --output "$B/receipts/evidence-path-order-3gVUuNPl/audit.json" --replay
```

## 长上下文的整段预算回放

2026 年 12 月 16 日，在 14 对同一份冻结的邻句组装开发回执逐题重放。LoCoMo 和 LongMemEval-S 各 120 题。两侧严格匹配已经交付的上下文摘要，旧版 `ea4cb2d` 和新版 `9900d34` 仅改变关系链模型输入的打包方式。两侧均以 16,000 字符为上限，检查 JSON 转义、片段编号和分隔符，全段保留已核验的原文区间。模型边界由记录器捕获并返回空路径，未发送外部请求。

| 开发面板 | 成功交给关系链模型边界 | 整段标注原文计数 | 所有标注原文齐全的请求 |
| --- | ---: | ---: | ---: |
| LoCoMo | 0/120 → 120/120 | 0 → 125/152 | 0 → 84/120 |
| LongMemEval-S | 0/120 → 120/120 | 0 → 188/213 | 0 → 100/120 |

计数分母只包括原召回已完整交付、且标注可映射到当前历史的消息。标注仅用于事后诊断。两侧严格保持答题候选集合、版本、原始区间与顺序，旧版回放 68.864 秒，新版 68.720 秒。下节用真实模型验证能否形成可核验的路径并改变答题交付。

在 14 使用各自的 Git 检出重放，输出路径使用新文件。

```bash
B="$HOME/best-memory-eval"
O="$B/receipts/budgeted-chain-sdk-vPFZ39qe"
N="$B/receipts/budgeted-chain-sdk-verify-JXDDSPrm"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
for checkout in "$O/before" "$N/checkout"; do
  (cd "$checkout" && "$B/omni-venv/bin/python" -P "$N/check.py" "$B" "$(mktemp --suffix=.json)")
done
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$N/check.py` | `80c6472e94d9492bbb6a39fac2d60d3d3f54fe4aeed934d32cda055d3ce6f723` |
| `$O/before.json` | `f17e9b5dc6fe1852ed5db2a3a84e7db983bd0c08c30ef132bb23ac98d539203d` |
| `$N/current.json` | `dc10724a99b3166e1321c6b6ca4d76c665b7a8a806b6afcee9cf3920c97e73fc` |

### 冻结开发题上的真实关系链

沿用两项已登记清单各自的前 5 题和邻句组装后的原文。LoCoMo 来自 4 份完整历史，LongMemEval-S 来自 5 份。候选只重排当前原始来源，保持来源集合、区间和交付字符数。关系链使用同一 Qwen、温度 0、关闭思考、输出上限 1,024 tokens。均完成 5 次模型调用，分别用时 7.201 秒和 6.141 秒。保存的响应逐条重放通过。

| 开发面板 | 可核验的跨来源链 | 实际改变答题上下文 |
| --- | ---: | ---: |
| LoCoMo | 0/5 | 0/5 |
| LongMemEval-S | 1/5 | 1/5 |

LoCoMo 五个提案均未通过字面连接复核。三次连接词未出现在问题，两次未出现在所选原文。LongMemEval-S 的另四题包括一条只引用一个来源的有效链、一条空提案和两条连接词不符的提案。当前保留严格复核和原检索默认顺序。

唯一改变的 LongMemEval-S 题在同一 OmniMemEval 入口以两种顺序重新答题和判分。对照和候选均答对，答案相同，1/1 共同有效。合计四次请求，耗时 89.031 秒，无失败，两次原生答题交换均已复核。其余九题的答题上下文逐字相同，未重新请求答题模型。这一轮观察到的收益限于让长上下文能进入关系链推理。

沿用上一节的环境变量，在 14 的 `$N/checkout` 核对实际模型响应、引用顺序和答题上下文摘要。复核无需模型凭据。

```bash
D="$B/receipts/chain-budget-native-qzNgzbDp"
cd "$N/checkout"
for panel in locomo longmemeval-s; do
  "$B/omni-venv/bin/python" -P "$D/trace.py" "$B" "$panel" "$D/$panel.json" audit
done
"$B/omni-venv/bin/python" -P "$D/native.py" "$B" "$D" audit
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/trace.py` | `06f3579bb9ee0da055bfc4f3f23408c69ec3f80ae509ad05c37ae78dc31c8521` |
| `$D/locomo.json` | `cf9fee0be026c734b0a98fd2e46507a754805589b6586d004e784782e79c3ff2` |
| `$D/longmemeval-s.json` | `a21692577b4a0c0dd63cf42ba9fcc7588b1de79f65d5aba3d3cffb290310ffab` |
| `$D/native.py` | `0a10283a52e94ec30ebeff2b5fce428be601b59e0612bcca489d125b19970ec7` |
| `$D/longmemeval-s-native.json` | `4f43a8773752ba95b554aa1fe06a26974287b5f7dd5aa754a2d45de05cd723bd` |

再用同一批真实输出和原输入诊断连接词。逐步检查提案，即使前一跳已无法成立也不省略后续诊断。LoCoMo 的 10 个提议连接里 2 个满足原逐字规则，相邻文本间任意共享双词片段的有 3 个。LongMemEval-S 的 8 个提议连接里 4 个满足原规则，相邻文本间任意共享双词片段的有 8 个。两组被拒绝的连接均无法通过压缩空白恢复。任意双词重合只反映字面交集，不证明对象或关系相同。继续保留原文约束。

在 `$N/checkout` 沿用本页的环境设置，复算已有生成与逐跳统计。统计只使用模型提案、查询与原文。重放无需模型调用。

```bash
G="$B/receipts/grounded-bridge-diagnostic-ytefnMiJ"
for panel in locomo longmemeval-s; do
  "$B/omni-venv/bin/python" -P "$G/diagnose.py" "$B" "$panel" | tail -1 | cmp - <(tail -1 "$G/$panel.jsonl")
done
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$G/diagnose.py` | `bc0b031e1a8aff6cf66579139a342a7da8ba7c6f9073de2b8ca7be772d2d345c` |
| `$G/locomo.jsonl` | `5a7d7bfbc759ab8ca0f535747c19301a5e8561981c6323e27a87b56d902283c4` |
| `$G/longmemeval-s.jsonl` | `b38403253880d897c4a61020e0713bfe5d7fe0447c9c5559bf6dd48bc455ea4e` |

## 对比补入关系与只交付现行关系

24 从同一份已接触的 FactCon 多跳 262K 历史复原四道已登记追踪题的原始答题输入，核对官方数据、分词资源、原生编号事实、原请求摘要和原生判分。题序为 0、1、2、6。关系来自先前人工整理的追踪表。每条原句及其编号均回读自官方历史。对照复用原上下文；补全臂只在尾部追加原来缺少的已标定关系及其版本；缩减臂只保留已标定的关系及其版本；现行关系臂在缩减臂基础上按可见原生编号为每条关系保留最新版本。四组都沿用原题、原生模板、同一 Qwen 27B、关闭思考、温度 0 和原生 10 Token 答题上限。标准答案仅进入原生评分和事后的分歧分类。

| 证据交付方式 | 四道题的原生正确 | 三道编号链与参考相符的题 | 三道对齐题的触顶 |
| --- | ---: | ---: | ---: |
| 原归档上下文 | 1/4 | 1/3 | 1/3 |
| 原归档追加缺少的关系与版本 | 0/4 | 0/3 | 2/3 |
| 仅各跳记录，保留新旧版本 | 1/4 | 1/3 | 2/3 |
| 仅各跳最新记录 | 3/4 | 3/3 | 0/3 |

每个设置均执行两次，表中按唯一问题计数，两次正确性完全一致。原归档、追加和仅各跳记录的 24 次真实作答用时 **6.41 秒**，最新记录的 8 次用时 **2.03 秒**，全部通过独立判分、请求和收件复核。题序 1 原交付已含新旧关系，模型两次答旧值，筛选现行关系后两次正确。题序 0 补入缺少的关系和版本仍触顶，筛选现行关系后两次正确。题序 2 按已标定路径的最新编号得到的原文终点与官方参考不同，原生判分仍记错。单独将最新记录的输出上限从 10 调至 96 Token，8 次复验的回答及判分逐字相同。

这轮的现行关系由人工标定，适用于验证可见版本冲突如何影响答题。它支持优先验证 **自动形成可追溯的事实和当前路径**。正式候选仍需在完整历史中独立定位各跳、由宿主声明或来源证据确认单值策略，并复验动态、历史及多值请求。四道题、同一份公开历史的得分不计入统一 Advanced 成绩。

24 的原件目录在 `$HOME/best-memory-eval/receipts/`。分别以 `bash run.sh "$PWD" check` 核查冻结输入，及 `bash run.sh "$PWD" verify` 离线复算已有尝试。现行记录两轮在同命令末尾分别传入 `10`、`96`。重答用 `live` 模式及单独新目录，模型凭据由运行环境注入。

| 24 回执 `verified.json` 所在目录 | SHA-256 |
| --- | --- |
| `factcon-chain-completion-SK8qIXk8` | `b55847d33d2b3aa10dbfb3c3c7da2870f60d89bd5e8f2c6f036dc3132f55cb8a` |
| `factcon-current-chain-eRjOeul6` | `5f7ce4ae7681739d8b5e776797c34a0afd3d3850283aed8fc0264d55a407b4c6` |
| `factcon-current-chain-0mobppn1` | `8e1f20a1b234b3afdcd39f5752abe3379f39bc56b4b4d5f18fbda51dc377584f` |

### 用 SDK 形成并复现现行路径

使用运行时 `fact.model.review`、SQLite、文件正文和 `FactReader.paths` 核对自动形成能否达到上述现行关系交付。形成输入包含追踪表涉及的 **21** 条编号事实和同一可见历史按固定摘要种子抽取的 **21** 条干扰记录。宿主按该来源声明的原始顺序提供事实时间，形成模型只收编号来源正文。3 次 Qwen 调用形成 **42/42** 条均有可回切引文的事实，后台墙钟 **21.10 秒**，总量 **4,348 Token**。

关闭引擎并重开持久库后，宿主给定主体和类型化关系步骤。SDK 返回 **4/4** 条完整路径，恢复的入模输入与最新记录诊断逐字一致，复核并沿用 **8** 次真实原生作答。直接查询耗时 **1.65–3.71 毫秒**，新增在线模型调用为零。四个跨空间请求和四个白名单排除末跳的请求均返回空路径。阅读范围通过 42 条来源的受控样本验证，查询规划和完整历史召回仍待检验。

题序 2 的两条作者陈述都形成并保留了原文，但提取器把作者各自作为主体，谓词均为 `is`，反查得到两个候选，未能按同一本作品合并作者版本。该样本恰好只有一个分支具备后续完整关系，不能据此证明能稳定选出现行作者。这里的缺口是事实提取后的主体、谓词和单值键归并。

24 回执目录为 `$HOME/best-memory-eval/receipts/factcon-sdk-formed-chains-V6sXyRSi/`，含本次实际使用的 `memory.sqlite3` 和正文。 `verified.json` SHA-256 为 `fb2a9c5513d6afcccae643b437f5efdcb54f84e08ada7acdcf7f07912a7c2b9f`，`verified-paths.json` 为 `996244a82624e8846d38b2d63fc04b42272ff53b5220a5fb2adb4d309b8d5725`。复核通过目录内的 `paths.py` 在原环境重开数据库，读取现行记录的已评分回执，无需模型凭据。

### 按被描述实体形成具名属性

`76f59a9` 更新现有自由谓词模式，要求把具名属性归到被描述的实体，保留原文支撑的属性词组及值。例如同一作品的两条作者陈述写成同一作品主体、同一作者谓词，作者作为值。宿主声明该谓词是单值时，现有 `fact.latest` 即可保留现行和历史版本。原文区间核验、已配置谓词的提取方式和查询授权沿用各自的契约。应用接入见[从文本抽取带引文的事实](../docs/guides/formation.md#从文本抽取带引文的事实)。

24 在相同 **42** 条正文上从空库运行前后两版，均得到 **42** 条逐字可追溯事实。其中 **6/42** 条的主体、谓词或值改变，两条作者陈述归到同一作品键。形成各用 **3** 次 Qwen 调用；后台墙钟 **21.10→21.29 秒**，总量 **4,348→4,484 Token**。重开 SQLite 后，当前作者查询仅返回较新记录，按旧生效时点查询返回原作者。四条类型化路径仍复现同样的实际交付，沿用并复核 **8** 次原生回答；答题成绩保持 **3/4**，题序 2 仍按官方参考计为错误。四个跨空间请求及四个缺末跳请求均为空，四条查询耗时 **1.67–3.61 毫秒**，新增在线模型调用为零。

该提交在 24 的 SDK／HTTP 测试为 **329 通过、5 跳过**，Ruff 通过。原件 `$HOME/best-memory-eval/receipts/sdk-named-attribute-76f59a9-Gw9yAtoF/`，形成和路径的 SHA-256 分别为 `343e1809ac953e09cf74f9495dcd5608702db3a751ef67e0ae33aa35b1e9efb8`、`a9d80103f9703cb59ac603fd2e94346c557972eea7842c2c2d2c6af4849842d0`。候选提示实验与提交版的三个请求、收件和全部结构化事实逐项一致。当前证据覆盖这份有干扰记录的小样及宿主给定的路径，通用 Advanced 的默认配置和正式成绩沿用原验收。

### 从原始问题自动规划事实路径

`17e79b0` 增加可选的 [`fact.question` 规划插件](../docs/guides/evolution.md#从自然语言规划结构化查询)。模型只读取问题和宿主声明的谓词方向，输出起始实体及正反向步骤。插件校验实体确实出现在问题中，拒绝未配置的谓词和超出步数的计划。查询条件、读取范围及预算由宿主传给原有 `FactReader`。

24 从已验证的 SQLite 备份重开 42 条来源的受控样本。以四道官方原始问题和一份共用的谓词目录自动规划，四条路径、逐跳的原文版本和最终模型输入 **4/4** 与先前手工查询逐字一致，复核且复用了 **8** 份原生答案，按唯一问题为 **3/4**。另一题仍按官方参考计错。两条控制请求分别因模型弃权及起始主体缺少路径进入普通召回，返回与直接调用逐项一致。空白名单返回空结果，未调用模型。

四道路径题的线上规划耗时 **0.52–0.94 秒**，授权后路径读取 **4.91–7.90 毫秒**。四道题和两条控制共 **6** 次真实 Qwen 请求、**2,127** Token，均收到登记模型响应。330 项 SDK／HTTP 测试通过，5 项跳过，Ruff 通过。该验证只覆盖同一份已追踪的小样、宿主为来源声明的关系词表和固定路径读取，完整历史的自动定位及跨历史准确率待验。

24 回执 `$HOME/best-memory-eval/receipts/fact-question-plan-17e79b0-FXkEwwmc/verified.json` 的 SHA-256 为 `4ec27df5e4859fb222d3ac09a21b9fdf92257655dbd1d770158c20cd60e8e981`。同目录保留实际配置、隔离 SQLite、正文及运行入口。完整公开 262K 历史以同一 SDK 在 `$HOME/best-memory-eval/receipts/fact-full-262k-17e79b0-7UOztTLd/` 单独形成，18,332 条来源已写入。后台形成只接收可见来源正文，沿用共享限流，逐次归档生成收件。答题进程已排队，形成完成后在冻结的 20 题上自动执行。谓词供给基于已形成的关系频次和题面词法匹配；缺少唯一完整路径时沿用同题紧凑复序回执的实际上下文和作答。测试结果用于衡量完整历史中的自动路径能力。

### 正常召回交付限时事实路径

`69afb1d` 增加可选的 [`fact.path.recall` 装配](../docs/guides/evolution.md#在-sdk-与-http-召回中启用事实路径)。同一装配接受 SDK 调用及真实 `POST /v1/recall` 请求。唯一完整路径经证据会话按精确版本回读，多跳由最终预算和撤回复核整组交付。没有唯一完整路径、路径限额、预算不足或自己配置的限时到达时，执行原召回。原装配继续同步索引。

24 在前一轮 42 条来源的持久库备份上，用真实回环 HTTP 和 Qwen 核验四个原始问题。SDK 与 HTTP 的 **4/4** 组正文、版本、来源、出处区间和顺序逐项一致。直接以 HTTP 返回的结构化事实正文执行四次新的原生答题，原生 10 Token 上限下 **3/4** 正确，四个请求及判分均独立复算。另一题仍按官方参考计错。四道请求的 SDK 召回 P50／P95 为 **0.628／0.733 秒**，HTTP 为 **0.638／0.741 秒**。测量范围到召回返回正文，答题请求另计。

受控阻塞模型后，2 秒规划上限触发，真实 HTTP 响应在 **2.035 秒**返回。返回的证据与直接普通召回相同。空引用白名单响应为空，模型调用为零。实际网关收到并验证 12 个响应用于正常规划及答题。24 的 336 项 SDK／HTTP 测试全部通过，Ruff 通过。

原件位于 `$HOME/best-memory-eval/receipts/fact-path-recall-69afb1d-QrYpEfoi/`。 `verified.json` 的 SHA-256 为 `0267f81ef5cabf3113bf825e31bac17684e19422a97d6afaed6172b0d7967067`，离线 `independent-native.json` 为 `0549048639f37cfce403eb01ef85ae95f8c31c9279f401ac30ddd1dfec77dfb7`。当前仅验证受控小样和正常服务入口，官方 Advanced 配置沿用原版本。

### 同义关系键的版本回放

`bd7669b` 给自由谓词模式增加宿主声明的 [`predicate_aliases`](../docs/guides/formation.md#保留原文中的关系短语)。模型输入和引文要求照旧。SDK 在核验逐字谓词及来源区间后归并关系键，按该键进行事实读取和冲突处理。规则只影响启用该配置的新形成记录。

24 对完整历史后台运行的已提交前缀做只读审计。前 **1,920** 条来源形成 **1,753** 条事实，涉及 **147** 个原文谓词。诊断发现 **9** 个主体的同类谓词以不同词形存储且取值不同。按该来源声明的更新顺序，冻结 **5** 条等价写法，选取 18 条已形成来源做配对本地重放。两臂的 18 份提取输入摘要及已归档的提取结果一致，无新增模型调用。两臂均重开 SQLite 和正文目录核对引文字节和精确坐标。

| 读取对照 | 逐字谓词的当前值／历史值 | 采用别名的当前值／历史值 |
| --- | ---: | ---: |
| 前缀中已标记的 9 组版本冲突 | 4/9 ／ 5/9 | 9/9 ／ 9/9 |
| 第 1,921 至 2,304 条来源新增的不同主体，沿用冻结别名 | 1/2 ／ 1/2 | 2/2 ／ 2/2 |

后续两组共使用 4 条来源，按主体排除了先前用于选择别名的案例。按新版生效前一刻查询历史值，按来源版本和取值分别核对。该实验衡量已声明的同义关系对事实读取的影响，来源属于同一份公开开发历史，未重新评分原生答题。全历史当前批次沿用启动时的配置，继续独立提供逐字谓词对照。

24 的 `fact-predicate-alias-bd7669b-yJOksLAD/verified.json` SHA-256 为 `9373e6892695febcb2d194bf2a1a6286bd8555504365f8c11066b0937b062864`，`fact-predicate-alias-rollforward-2bY662V3/verified.json` 为 `a96c416731f18a6993f374db26b925277d6a061e7ff757d1e3e2ff7b7018e917`，均在 `$HOME/best-memory-eval/receipts/`。337 项 SDK／HTTP 测试及 Ruff 通过。

### 已持久化谓词的只读归并

`5a76fac` 为 `fact.reader` 增加可选 `predicate_aliases`。在同一授权范围读取宿主声明的规范键及旧写法，按规范键消解冲突，再返回精确版本与原文。正向、反向和历史读取共用同一解析，已有数据库无需重写。[配置与历史读取](../docs/guides/evolution.md#读取已存事实时合并同义谓词)

24 冻结原后台形成消费到 **8,736/18,332** 条来源时的 SQLite 快照，共 **7,838** 个已有事实出处。两臂用相同源版本和已冻结的 5 条同义写法，按主体排除了最初形成别名和随后复查的 11 组。以同一份独立 SQL 快照确定预期现行和历史版本，SDK 重开独立备份后验证精确值、版本和原文区间。正反向请求均以规范谓词为检索入口。

| 公开开发历史上的结构化检查 | 按规范字面查 | 读取时合并别名 |
| --- | ---: | ---: |
| 现行值与精确版本 | 75/165 | 165/165 |
| 前一时点的值与精确版本 | 90/165 | 165/165 |
| 反向命中当前主体 | 75/165 | 165/165 |
| 反向排除已被替代的值 | 75/165 | 165/165 |
| 完整两跳路径 | 53/120 | 120/120 |

现行读 P95 **1.80→3.35 毫秒**，两跳读取 P95 **2.83→5.15 毫秒**。所有链的跨空间及显式空白名单都返回空。复核无模型调用。这里的 165 个槽和 120 条链来自同一份公开历史的结构化核验，原生 20 道题继续沿用已冻结的全历史形成与评分协议。24 的 SDK／HTTP **339** 项测试通过，Ruff 通过。

原件位于 24 的 `$HOME/best-memory-eval/receipts/fact-read-alias-prefix-hywzTwqW/`。快照摘要为 `3f50b24cce13b167ffb104cd12d4f00e911fc24468df3f38f94da827cceaf625`。复算的 `alias-read-verified.json` SHA-256 为 `3d6ee727050c8196e8b0fd00417de36b26a7b714a6efddd071dc3fcb46fa9c81`，同目录 `replay-read.py` 可在快照副本上重跑。

### 编号引文保留带首字母的人名

在上面的 **8,736** 条已消费前缀中，匹配姓名首字母切分形态的有 **170** 条，原有形成仅覆盖 **8** 条。四道此前追踪题中的 21 条参考记录有 **12** 条已形成、**8** 条还未消费、**1** 条已消费但未形成。该行的原切分将姓名开头与关系正文分成两个编号片段，无法使用一个片段共同引证。其余缺失项按消费进度记录。

`77616d6` 修复编号引文中的拉丁姓名首字母拆分，保留普通句界和原始字符坐标。24 用现有 SDK 盲测 **24** 条匹配边界且排除了既有追踪来源的发言。至少形成一条带出处事实的来源为 **0/24→23/24**，完整姓名作为断言主体或值为 **0/24→21/24**。**12** 条切分未改变的对照两臂均为 **10/12**，形成请求摘要和获准的事实版本一致。另单列先前遗漏的诊断行，**0/1→1/1** 完整姓名入库。全部 **6/6** 次 Qwen 响应已核验，精确引文均从 SQLite 和原文反查。SDK／HTTP **339** 项测试通过。

对完整 **18,332** 条可见来源比较两个分段器，**359** 条编号边界改变，**17,973** 条一致。24 在独立目录补形成并重开复核全部 359 条。**348/359** 条至少形成一条带出处事实，**298/359** 条在断言主体或值中保留完整姓名。**15/15** 次 Qwen 响应通过收件检查，分组形成合计 **163.00 秒**。输入不含题目或参考答案，原全历史批次仍按原样执行。原生答题收益继续以冻结配对验收。

同一目录下的 `name-spans/verified-paired.json` SHA-256 为 `8969937acec19bd1f3ac1a134d140e171ef55a2df54ebeb00ec8c89e3793ec11`，用 `bash "$D/name-spans.sh" "$D" old verify` 和 `bash "$D/name-spans.sh" "$D" new verify` 独立重开两臂数据库。补形成的 `full-name-overlay/name-plan.json` 为 `8a7499fb94d6d6185d2a529fe5435b2e7ad0078241c5ba71a92f144518a9b35a`，对应的 `overlay-verified.json` 为 `5e9fe0d37d6c77636a80eb7f3e8f2916bee965e31d518d0d76c5e4f8397740c7`。

### 编号列表按完整条目定位引文

`04a04a41` 让原文切窗和段落编号使用同一套句界。同一行中，开头的数字编号与随后的正文共享一个区间。再按 SDK 原有逻辑核验精确版本、事实字段和来源坐标。旧版在“1. 陈述正文”处分出一个只有编号的候选，并可能把切窗断点落在编号后。

24 在两份已接触的公开 FactCon 单跳历史上重放完整来源。6K 的独立编号段 **455→1**，32K **2,310→4**。1,200 字符切窗中标记后的断点分别 **19→0**、**106→0**，窗口总数分别 **23** 和 **124**，原文可逐字重组。两份历史中共有 **2,760** 个编号并入同一行正文。并行检查三份 LoCoMo 公开开发对话，**1,774/1,774** 条消息的段落与切窗坐标完全一致。离线回放无模型调用。

从各历史第一份来源冻结开头的完整编号条目，使用同一 Qwen 27B 做小样形成，核验 4 次在线响应及所有发布事实的引文。6K 的 **12** 条原始编号条目，形成 **1→12** 条，含原编号出处 **0→12**。32K 的 **13** 条原始编号条目，形成 **13→13** 条，含原编号出处 **0→13**。事实形成样本来自完整开发历史的固定前缀，模型没有收到题面或参考答案。

原生答题复验使用同一入口和冻结 Dev 题单。旧版本的逐字引文、段落编号比较在 `$HOME/best-memory-eval/receipts/factcon-citation-native-wrSL8Xl7/`，分别覆盖 6K 的完整 100 题和 32K 的 20 题开发抽样。修复版的 6K 段落编号配对复验从 `$HOME/best-memory-eval/receipts/numbered-citation-boundaries-hKKPgcLQ/native-fixed/` 进入。这些运行分别绑定原始装配与新代码，原生得分按结算回执另报。

385 项 SDK／HTTP、144 项评估契约及改动文件 Ruff 通过。24 的归档从 `$HOME/best-memory-eval/receipts/numbered-citation-boundaries-hKKPgcLQ/report.md` 进入。坐标复核 `geometry-verification.json` SHA-256 为 `12e0c770c857b22984105d41a5433d7c8ee90164d358cc490b45cf5a940b2194`。各臂的 SQLite、真实形成收件和逐事实原文区间位于同一目录。

#### 6K 原生答题结算

24 在同一 FactCon 6K 单跳公开开发历史复算 **100/100** 个共同有效配对。保持各臂相同的原文、模型、温度、思考开关、48,000 字符、10 条证据、10 Token 作答和官方评分。每臂在隔离库重新形成。原条件是自由谓词的全文召回装配。

| 形成装配 | 同环境答对 | 本轮同题 BM25 |
| --- | ---: | ---: |
| 原代码逐字引文 | 71/100 | 49/100 |
| 原代码段落编号 | 66/100 | 48/100 |
| 编号切分修复后段落编号 | 69/100 | 49/100 |

修复后的段落编号比旧段落编号 **12 胜、79 平、9 负**，形成事实 **341→380**。较逐字引文 **12 胜、74 平、14 负**，旧逐字引文形成 **439** 条。修复臂相对同轮 BM25 **34 胜、52 平、14 负**，召回 P50／P95／P99 **12.77／21.03／25.82 毫秒**，后台形成 **24** 次请求、**312.47 秒**，包含共享网关排队。14 的同题归档原生 agentmemory **84/100**，比分参考相差 **15 个百分点**；本轮 24 的强竞品对照仍待验证。

修复臂 31 道错题中，**9** 道的参考字面未入模，**22** 道已经可见。在可见的错题中，**10** 道答案字面等于同主体、同谓词的另一个已交付值，并且其原文位置早于参考事实。另 **12** 道未出现这项严格匹配。诊断按官方规范化结果做事后核对，原文顺序作为该任务的可见线索。下一轮用固定证据集合比较顺序与冲突处理，随后用独立历史检查迁移。

原出处与 SDK SQL 复核 `6k/verification.json` SHA-256 为 `39e5f621b73545b44edbd68d83950bcc215cfc59de36ecd5d969658be1b330d2`，修复配对 `native-fixed/6k/boundary-verification.json` 为 `831426072855f8f7bf4a28853434280b98fbe12a33d6121e6ed56037820ab673`，事后错误诊断 `native-fixed/6k/error-diagnosis.json` 为 `8f757e0d288e0b658c2e858cad7aa4d0a6ce4d93a913064243a2912163a2ea2a`。同轮 32K 按冻结的 20 题清单完成 **20/20** 共同有效配对。原代码逐字引文 **15/20**，原代码段落编号 **12/20**，两轮 BM25 均 **17/20**。逐字引文对段落编号 **3 胜、17 平、0 负**，形成事实 **2,215／1,839** 条，形成各 **124** 次调用。两种证据交付的召回 P95 分别为 **26.53／31.54 毫秒**。原生复算 `32k/verification.json` SHA-256 为 `8e751dfee0ccd03d7ed48f42621626473cf7a039d43a79d74808aaac7625a3eb`。该轮 32K 比较绑定编号切窗修复前的 SDK。

#### 固定证据下的原文先后标注

24 冻结两份已接触的 FactCon 单跳公开开发历史。6K 使用修复后的段落编号交付（`04a04a41`），32K 使用原 20 题段落编号交付（`4122405c`）。逐题复原原入模请求，保持已交付正文、事实版本和证据集合。只有同空间、同来源流、同主体、同谓词、同条件且包含不同标量值的组进入比较。使用来源序号和逐字引文起点判断原文出现先后。先后描述原文中的位置，业务生效时间仍由来源或宿主定义。

做了两项独立消融。较新值前置只在竞争事实原有槽位内换序。标注来源先后保留原顺序及正文，为组内事实附上相对位置，并遵守原字符预算。沿用同一 Qwen 27B、温度 0、关闭思考、48,000 字符及 10 条证据上限、10 Token 作答和官方确定性评分。模型输入逐字相同的题复用归档判分所对应的答题回执。两组均无无效配对。

| 历史 | 共同有效 | 原交付 | 较新值前置 | 前置胜／平／负 | 标注来源先后 | 标注胜／平／负 |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| 6K | 100/100 | 69/100 | 49/100 | 0／80／20 | 77/100 | 8／92／0 |
| 32K | 20/20 | 12/20 | 8/20 | 0／16／4 | 12/20 | 0／20／0 |

6K／32K 分别有 **87／15** 题存在可定位的竞争值，前置实际改变 **83／14** 题，标注改变 **87／15** 题。两份历史有 **2** 个归一化题面重合，双边排除后原交付／前置／标注分别为 **68／48／75（98 题）** 和 **12／8／12（18 题）**。事后按题面包含主体且组内有参考字面的严格条件核对，**31/31** 和 **5/5** 题的参考值都在最后一个来源位置。该诊断只覆盖部分问题。

新增 **199** 个独立答题请求、**200** 次传输尝试，全部核验成功收件模型及原生判分。两份历史仅支持开发结论。6K 标注提升 **8 个百分点**，32K 持平，较新值前置在两份历史均退化。保留 Advanced 默认。后续在隔离的公开开发历史中验证标注，并同时覆盖历史值查询、更正和相互冲突的来源。该轮复用已交付证据，未重跑 SDK 召回、形成、BM25 或原生竞品，也未测首 Token 和在线召回 P95。

在 24 上从 `$HOME/best-memory-eval/receipts/factcon-frozen-conflict-order-V6VSsJE0/report.md` 进入。冻结计划 SHA-256 为 `ffd1bcd2a3615b2c5b5aa2f90feefec0e051c858f234873e3b4319fed48c8844`，独立判分核对为 `60eef99b1490987ecd92138876c3f7e5b9a9ccd6ec64d91a134b1e8331aacc33`，重合与原文位置检查为 `c4c81547c9330f0ea17a6e5005857e2516d3065a912ea4f20a466ca63dd12722`。可用 `bash "$D/run.sh" audit` 与 `bash "$D/diagnostics.sh"` 离线复算，`D` 为上述运行目录。

#### 6K 在 24 补跑原生 agentmemory

24 从空状态运行固定版本 agentmemory 0.9.29，用原生适配器按顺序读取完整 6K 历史。**455** 条事实全部持久化，原生服务记录 **48** 次替代。核验后台及召回分别 **455、100** 次 Conan 向量收件，请求模型 `Conan-embedding-v1`、返回 `Conan-embedding-v1-0`、维度 1,792。候选是已有事实全文检索研究装配，使用 24 的原入模回执，向量和重排角色均未启用。竞品用其原生检索流程，无生成式形成调用。两边逐题核对同一官方输入、Qwen 27B 网关、温度 0、关闭思考、10 Token 作答、10 条及 48,000 字符证据上限、官方确定性评分。两边在同一主机不同时段运行，结果仅对应此配置和公开开发题单。

| 配置 | 同题答对 | 相对 24 原生竞品 | 胜／平／负 |
| --- | ---: | ---: | --- |
| 24 原生 agentmemory | 80/100 | — | — |
| 固定证据原序标注 | 77/100 | −3 个百分点 | 14／69／17 |
| 修复后段落编号 | 69/100 | −11 个百分点 | 12／65／23 |
| 基础 BM25 | 49/100 | −31 个百分点 | 10／49／41 |

**100/100** 对共同有效，新增 **100** 次原生答题均通过模型身份和原生判分核对，14 归档的 **84/100** 保持历史参照。原生对照后台写入 **64.24 秒**，召回 P50／P95／P99 **230.59／449.10／491.10 毫秒**。候选基础召回 P95 **21.03 毫秒**来自原轮，标注策略未在线集成。该轮未测首 Token 与端到端等待。目前该标注方案仍低于同题原生竞品，Advanced 默认保持冻结。

按完整词边界核对入模字面覆盖，原生竞品 **99/100**，标注组 **91/100**。竞品独胜的 **17** 题中，**7** 题仅竞品交付含参考字面，另 **10** 题两组均有参考字面。标注组独胜 **14** 题中，**13** 题两组均有参考字面。需要同时改善合法新值的证据覆盖和有证据时的冲突判断。字面核对属于事后诊断，原生得分继续以官方判分为准。

独立检查 LongMemEval-S 已冻结的 120 份公开开发历史，各一题。按归档回执逐字复核实际交付正文。全部 **8,700** 条证据均带发生时间，该范围内的 **21** 道知识更新题均看到来自不同日期的证据。这项是适用性检查，未调用模型。现有日期无法自动确认哪一条是显式更正、哪一条是有效的历史值。后续优先验证基于原文明确更新的形成和交付，停止仅为这 100 题试更多位置标注。

在 24 的 `$HOME/best-memory-eval/receipts/factcon-6k-native-24-N9C2Gise/report.md` 查看完整回执。原生交付与向量索引收件 `recall.json` SHA-256 为 `2d0d3fba5a3aba6b419a483f1906bb645f25127a4ee2257cc62cf411d8d193a6`，独立复判 `verification.json` 为 `2d4ee24832a742331f345792df2c9f194669c04f4fbaec0a62825b7166d7f669`，LongMemEval-S 交付检查 `dialogue-transfer.json` 为 `379cff200e355baf5659802cb338ee6b5f625ff726b623d62916a3c359a614a4`，字面覆盖及向量收件复核 `attribution.json` 为 `61fc4a3073eeaeb85f151a73478848cada0a4bf08966f69f64748e070803d89c`。

### 在同一历史上复验切分修复

24 将原后台库已消费的前 **10,992/18,332** 条做成两份 SQLite 副本。两臂的 **18,332** 条原文及来源版本逐条比对一致。候选仅处理已有消费进度内受分段改变的 **224** 条，发布 **216** 条重新形成的事实，撤回 **12** 条旧事实，另有 **8** 条来源未产出新事实。**9,898** 条无关事实的当前版本保持一致，越出请求空间的来源读取返回空。原后台库继续独立运行。

两臂使用同一个问题计划、同一个从原库提取的谓词目录，以及 **48,000 字符、160 条**记忆预算。仍用同一 Qwen 27B、温度 0、关闭思考、原生 **10 Token** 答题和官方判分。无唯一完整路径时，两臂使用同一已核验的紧凑召回上下文。输入逐字一致的答案复用原回执。

| FactCon 多跳 262K，公开开发前缀 | 同题原生判分 | 独立事实读取 P95 | 完整且唯一的路径 |
| --- | ---: | ---: | ---: |
| 原切分＋同一读取器 | 1/20 | 7.98 毫秒 | 0/20 |
| 修复切分＋同一读取器 | 2/20 | 5.03 毫秒 | 1/20 |
| 归档紧凑召回 | 1/20 | 见原回执 | 不适用 |
| 同题原生 agentmemory | 0/20 | 见原回执 | 不适用 |

修复前后 **20/20** 对有效，**1 胜、19 平、0 负**，差 **+5.00 个百分点**。只改变一题的入模上下文，交付原文序号 2465、8453、10172、10793。独立重建 **40/40** 份入模上下文并复算全部原生判分。**20** 次规划和 **1** 次新作答均通过返回模型核验，在线规划 P95 **750.89 毫秒**，表中只计事实读取。除这一题外，八题未生成可用计划，十一题的计划没有读出完整路径。单独开启先前冻结的五条谓词别名有一题多走了一跳，20 题最终交付均相同，未再调用生成模型。

24 的运行根为 `$HOME/best-memory-eval/receipts/fact-full-overlay-native-yOq2FyOp`，从该目录的 `report.md` 进入。前缀 `prefix/complete.json` SHA-256 为 `6ed5f2b0e4c3d06795d7c62cce863bf54294f56a3064901ec952af4ce45fe633`，`prefix/independent-native.json` 为 `6be19a8b8f6d6a29abcd6ac8b32add5edadeabbbdee984cf5db367c7f488515f`，别名诊断见 `prefix/path-diagnosis.json`。两份库、正文、题目计划、原文、答案及分数均在同一目录中。

同一获益题再经正常 SDK 与真实回环 HTTP 验证。两条入口用同一冻结计划调用现有 `fact.path.recall`，返回完全一致的 **4** 条结构化事实及原文区间。只授权其中三条时退回普通召回，空引用名单无结果，未获授权的空间返回 **403**。实际交给模型的结构化上下文为 **257** 字符，实验原文上下文为 **270** 字符，同一 Qwen 及原生判分下均答对。固定计划回放的 SDK 和 HTTP 召回分别为 **12.74 毫秒、28.74 毫秒**，不含模型规划耗时。回执 `sdk-http-verified/verified.json` SHA-256 为 `2d86242680ef360262e04450cdfea92471c9221fdcb0805b99957724013b10aa`。这道题证明正常入口可以复现这条链的收益，仍需在更多历史上验证。

全历史形成完成，共 **18,332** 条来源和 **16,511** 条原库事实。首次构建全量对照时误将变更日志偏移当成来源计数，校验失败后保留原件。修正后按已消费的来源事件核对全部编号，日志终点为 **34,843**。隔离候选发布 **348** 条事实，撤回 **18** 条旧事实，确认 **16,493** 个无关事实头和全量原文版本一致。

冻结同一 20 个问题计划和原生评分规则，完整原库 **2/20**，修复切分后 **3/20**，**1 胜、19 平、0 负**。归档紧凑召回 **1/20**，同题原生 agentmemory **0/20**。完整唯一的路径 **2→3** 条。唯一的改动与前缀实验交付的四条原文逐字一致，按请求摘要复用原回答，并独立重算 **40** 个判分，未新增模型调用。全量副本和回执在 24 的 `$HOME/best-memory-eval/receipts/fact-overlay-complete-NOma32m5`，`full/replayed-native.json` SHA-256 为 `55d10282881c2152d5b291cdc01623e35953d1edfbcdd4ba6cc3250683cfebb1`。

同一公开历史的 **100** 道原生题已逐题重建并核验 `9c5384d` 归档长来源片段配置的回退上下文与原生判分。竞品归档有 **99/100** 份有效回执，缺失题在召回超时且未进入答题。公开 100 题扩测已在同一完整历史副本上结算，各方案单列如下。

| 比较 | 共同有效／计划 | 对照正确 | 修复切分候选正确 | 候选胜／平／负 |
| --- | ---: | ---: | ---: | ---: |
| 原切分＋同一事实路径 | 100/100 | 7 | 8 | 1／99／0 |
| `9c5384d` 归档长来源片段配置 | 100/100 | 2 | 8 | 6／94／0 |
| 同题归档原生 agentmemory | 99/100 | 2 | 8 | 8／89／2 |

独立重建 **200** 份入模上下文并复算 **200** 个原生判分，核验 **80** 次新规划及 **9** 次新作答的 Qwen 响应。两臂完整路径 **11→12/100**，只有前缀已见的一题改变了上下文。修复切分后 **33** 题无计划、**55** 题有计划但无完整路径。事实读取 P95 **36.61→11.75 毫秒**，在线新规划 P95 **910.85 毫秒**，规划耗时独立于读取。逐题和复算见同目录 `public-100/native-pair.json` 和 `public-100/independent-native.json`，前者 SHA-256 为 `8659c9a0aef2267266e13ec137153b249fea19d6d24d82a653b225c02f457baa`。这些是已接触的一份公开历史，独立留出继续封存，官方 Advanced 沿用现有装配。

### 核对路径断点与原生对照恢复

在前 **10,992** 条来源的同一冻结前缀，只读检查首跳和原文。20 题中 **1** 题读出完整路径、**8** 题无有效计划、**4** 题已知锚点缺少计划请求的谓词、**4** 题只在未消费后缀找到锚点、**1** 题在已消费原文能找到锚点但缺对应结构化边、**2** 题断在后续跳。原文出现锚点只用于归因，是否断言对应关系仍需核验。以题目中逐字命中的实体查同空间当前邻接关系，最多替换四条无问题词面匹配的候选键。在三题触发的消融中，完整路径 **1→2/20**，原生正确 **2→2/20**，逐题得分一致。新增路径只交付一条原文且仍答错。实际新规划 **3** 次、重答 **1** 次，重建并复算 **40** 个评分。目录 `fact-anchor-catalog-8j8JzikR` 下有 `first-unavailable.json`、`comparison.json` 和 `independent-native.json`。

全历史 100 题另做逐跳复核，沿用相同事实库、问题和已归档计划，不引入标准答案。**55** 道已有计划但未取完整路径的题中，**32** 道首跳在已知实体上缺所请求的谓词，**4** 道只在反方向存在该谓词，**3** 道实体出现在原文但没有可匹配的结构化边，**16** 道断在后续跳。这组结果用于定位应优先验证的规划条件，无法单独判断哪条关系回答正确。本轮的 `public-100/path-coverage.json` SHA-256 为 `e1013712480cad158a2707f1212076ed0b1e0727354cc18663870d011ad10865`。

原生快照冷启动的存活接口早于索引完成。评估器现按快照中实际可查的当前事实数等待原生完成，核对向量收件，将冷启动耗时和收件另记于 `restore-index.json`。24 的真实冷启动小样恢复 **8/8** 条可检索事实及向量，索引等待 **501.16 毫秒**，随后的原生查询独立取得一条 Conan 向量回执并命中预期原文。134 项评估契约和 Ruff 通过。原 100 题快照冷启动核验 **14,413/14,413** 条当前可检索事实和向量，耗时 **159.81 秒**。两道已归档控制题中只有一道逐字复现排名及上下文，旧轮保留 99 个有效对照。新空库竞品按同一完整历史和题单独立重跑，匹配请求摘要的原生回答可复用，不将不同状态的结果合并计分。

### 使用已核验首跳补一次规划

`8d32ffa` 让 `FactQuestionPlanner.plan` 接受宿主声明的起始实体、谓词和方向，规划返回必须同时满足三个约束。`463bc62` 将此能力接入可选的 `fact.path.recall`，只在初次没有完整路径时调用宿主候选提供方，核对授权、当前事实、来源和模型使用策略后再补一次规划。两个回合共用限时，SDK 与 HTTP 通过同一装配。[接入文档](../docs/guides/evolution.md#在-sdk-与-http-召回中启用事实路径)

24 沿用同一个完整形成库、同一套旧问题计划及回退上下文。实验只在原有事实路径缺失时补规划，向模型提供已核验的首跳，保持原谓词词表、Qwen 27B、关闭思考、48,000 字符、160 条及原生 10 Token 和官方评分。属于同一份已接触的公开历史。

| 对照 | 共同有效／计划 | 对照正确 | 首跳约束正确 | 候选胜／平／负 |
| --- | ---: | ---: | ---: | ---: |
| 修复切分后的原事实路径流程 | 100/100 | 8 | 12 | 5／94／1 |
| `9c5384d` 归档长来源片段 | 100/100 | 2 | 12 | 11／88／1 |
| 同题归档原生 agentmemory | 99/100 | 2 | 12 | 12／85／2 |

**63** 题有通过核验的首跳并触发补规划，完整唯一的路径从 **12** 增至 **32**，独立重建与复算 **200** 份入模上下文和判分。新增 **63** 次规划和 **20** 次原生作答均通过模型收件核验。实际运行中本地候选首跳核验 P95 **18.34 毫秒**，额外规划 P95 **983.35 毫秒**。这两项分开计时。20 道改变证据的题中有 **5** 道由错转对，**1** 道由对转错。没有跨历史泛化证据，Advanced 维持现装配。24 的 Ruff、SDK／HTTP **340** 项测试通过，正常 HTTP 确认不把受限来源提供给补规划模型。 经正常 SDK 召回入口重开完整历史的隔离副本，复放两阶段的实际模型计划。100 题的路由逐项一致，63 次补规划和 32 条已选路径的来源逐项一致。无新增模型调用，实际答题证据仍归于原生配对。

24 运行目录 `$HOME/best-memory-eval/receipts/fact-anchored-planning-x6QnNaZA`。在线配对见 `pair.json`，SHA-256 为 `49b171dc4b9836455fd53eef04408f1ed17d80443a2efb3ba76b2bb9354bed93`。独立复算见 `independent.json`，SHA-256 为 `d1f3dc1443205233d59496d0e9d8f591efcc3189bd9caee408acbc702a5e89c7`。

#### 新空库复验原生 agentmemory

在 24 用冻结的 agentmemory 0.9.29 从空库重跑完整公开历史。实际核验 **18,332** 次 Conan 写入收件与 **100** 次查询收件，全量安装与向量配置摘要均匹配原生协议。**99** 题的新原生上下文和答题请求逐字复现归档交换，重用对应回答并重新判分。此前缺失的一题重新用同网关的 Qwen 27B 作答。独立重建实际入模上下文和原生判分共 **200** 份。

| 同题对照 | 共同有效／计划 | 对照正确 | 首跳约束正确 | 候选胜／平／负 |
| --- | ---: | ---: | ---: | ---: |
| 新空库原生 agentmemory | 100/100 | 2 | 12 | 12／86／2 |
| 仅修复切分的原路径 | 100/100 | 8 | 12 | 5／94／1 |
| 归档长来源片段配置 | 100/100 | 2 | 12 | 11／88／1 |

新原生对照后台形成 **50.99 分钟**，在线召回 P50/P95/P99 为 **0.878／1.446／1.522 秒**。首跳约束实验额外规划 P95 为 **0.983 秒**，它和原生竞品的整条召回耗时口径分别记录。本轮领先 **10 个百分点**，归属该首跳约束配置以及这一份已接触的公开开发历史。统一 Advanced 和独立留出仍待验证。

在 24 设 `B="$HOME/best-memory-eval"`。新原生回执为 `$B/receipts/fact-overlay-complete-NOma32m5/fresh-native/native.json`，SHA-256 为 `6b60aa3e8616d8815ee5906d1996c6bbb80d745d79201cf6a8beb1567e2ba1e8`。独立复算运行 `bash "$B/receipts/factcon-fresh-control-audit-h0EAyDvh/watch.sh"`，该目录的 `verification.json` SHA-256 为 `2a21127c64c1a3dac63ce17b578397476b126caa78d79b16ded0250e44539ff4`。

#### 已核验路径前缀的续查与补交

24 用同一份公开历史的冻结计划与库副本重放 68 道未完成路径的请求。28 道缺少计划，10 道没有唯一且允许模型使用的前缀，30 道可沿唯一前缀继续读取。其中 9 道已支持至少两跳。30 道均能从断点核验到至少一个后续关系，其中 27 道有多个后续。诊断仅使用现行授权证据和原有的计划、谓词表。

按冻结题序从符合条件的失败请求均匀取样，每组 6 道，两组题目互不重叠，共用同一份已接触历史。两侧保持同一 Qwen 27B、48,000 字符、160 条、原生 10 Token 答题及确定性评分。

| 实验 | 共同有效 | 原回退 | 候选 | 同题原生 agentmemory | 同题归档 Advanced |
| --- | ---: | ---: | ---: | ---: | ---: |
| 固定已核验前缀，限制模型只规划剩余有向关系 | 6/6 | 0/6 | 0/6 | 1/6 | 0/6 |
| 原回退后追加前缀或下一跳的精确原文 | 6/6 | 0/6 | 0/6 | 0/6 | 0/6 |

第一组有 3 次弃权、1 次仍缺完整路径，剩余 2 次交付了唯一完整路径。独立复核 6 个规划响应及 2 次新回答，补规划 P50/P95 为 **0.403／1.598 秒**。第二组保留原回退正文及顺序，每题最多附加 8 条当前可回读的来源，实交 **41** 条次，6 道均产生新的入模正文并独立复算。该实验无新增规划调用，查询、核验及追加阶段 P50/P95 为 **0.163／2.363 秒**。两组均未观察到答题收益，Advanced 继续使用当前默认配置。

结算后将原生字符串匹配用于入模原文的诊断。第一组的参考文字覆盖 **2/6→1/6**，其中一道题用完整路径替换原文时丢失了参考文字。第二组两侧均为 **0/6**。原文中的字符串存在与否只衡量字面覆盖，参考答案未参与选材、续查或抽样。复算文件 `literal-diagnostic.json` SHA-256 为 `6af24186c03d0915471fd442466f8333c5c8327e424d141e6cb535320cde476a`。

24 的原件在 `$B/receipts/fact-prefix-frontier-wgvNoFsa/`，`diagnostic.json` SHA-256 为 `77589dc64b97db35bdbe07c23c60b5c24916c3f09327d87b9cdff28caa15ad91`。两组独立复算文件 `probe-verified.json` 和 `merge-verified.json` 分别为 `2624dd1eee00afd3696680993e16829abc33df9d9f3f2145a70f9475801a78aa` 和 `0552607a4a9ef0a59b2b64fd62d447ec121a41e992abc3f718a4bdacb35ac7f9`。目录中的 `probe-audit.py` 与 `merge.py <该目录> --audit` 可从隔离后的库重建实际正文及原生评分。

### 可信业务主体迁移到 PersonaMem-v2

`e434377` 允许宿主将当前认证用户或项目表示为有角色说明的主体，并在事实读取与首跳核验通过后用于一次补规划。模型得到题面及经核验的主体说明和候选方向。正常 HTTP 测试覆盖题面省略项目名称、宿主命名项目，以及限缩引用后受限来源无法进入模型。最后复核版本 `d934da4` 将有界候选在异步证据读取前固定。24 的 **340** 项 SDK／HTTP 测试及 Ruff 通过。

跨任务使用 24 已归档的四份 PersonaMem-v2 完整公开开发历史及同题 Qwen 27B、原生判分、48,000 字符和 160 条预算。保留已有事实库和实际回退正文。这 **26** 题均未逐字命中已存主体或候选实体。由可信宿主绑定当前用户后，结构化核验在 **26/26** 题均有可用且唯一的首跳，累计 **319** 个允许预选的首跳中有 **237** 个各有一条事实。该数字只描述可用性，由问题要求决定是否采用。

正常 SDK 实际触发 **24** 次补规划，另 **2** 题触及三秒限时。所有请求均回退到原上下文，未产生新入模证据，**26/26** 对有效且逐题持平。带后台事实的归档原流程和新候选均为 **11/26**，同题归档 Advanced **11/26**，原生 MemOS OSS **15/26**。候选相对归档 Advanced **1 胜、24 平、1 负**，相对 MemOS **2 胜、18 平、6 负**。本次增加的召回阶段 P95 **3.00 秒**，共尝试 **50** 次模型请求并核验 **48** 个响应，无新作答调用。独立复原候选与原流程 **52** 次评分及 **26** 次竞品评分。FactCon 的收益未迁移到这批个性化选择题，Advanced 继续沿用现有装配。

回执目录 `$HOME/best-memory-eval/receipts/fact-path-portability-qzf8mwYQ` 在 24。在线 `persona-context-paired.json` SHA-256 为 `7d9f14e87bb82d4e46761b7a1115c61d956a318f075430ca585f6f151ceb168c`。独立复算见 `persona-independent.json`，无需模型的首跳可用性检查见 `persona-preflight.json` 和 `persona-path-coverage.json`。独立留出继续封存。

### 同预算用去重余量补交精确原话

从 24 的四份 PersonaMem-v2 完整公开开发历史重开 **26** 份已归档交付。15 题已交付带出处的事实，但其中 **27** 个来源的相关区间未入模，字符预算仅余 **1–33** 字符，逐字补交无法直接放入。固定原排序和 **48,000 字符、160 条**预算，对比原交付、仅移除已被其同版本原文覆盖的事实副本、以及用相同余量补交未覆盖的精确引文。只从本次授权仍能读出的来源取片段，最多移除两条事实副本，原有证据的相对顺序保持。选材只用同版出处及预算。

两实验臂都改变 **15/26** 份交付，共移除 **17** 条事实副本。补交臂加入 **20** 个精确来源版本的 **22** 段引文。沿用同一 Qwen 27B、PersonaMem-v2 原生模板与评分，共核验 **30** 次新作答。原交付、仅去重、去重补交均 **11/26**，三臂逐题一致。归档官方 Advanced 同题 **11/26**，归档原生 MemOS OSS **15/26**。独立重建并复算 **78** 份输入与原生判分。这条路线目前只改善可追溯性，未发现任务得分收益，未启用 SDK 默认策略。

24 回执目录 `$HOME/best-memory-eval/receipts/persona-fact-source-pair-9XDgZ7kn`。逐题 `paired.json` SHA-256 为 `9acbfeac4d5df32bb698f071494103c95073826061aa4bf223e32cefc9defecc`，独立复算 `independent.json` 为 `9fde5a572a4fdee01dd327fbd572870e176f22168ccfd07b3a2366115674c238`。

EventQA 另用独立公开完整历史检验事实路径。24 已逐字核对五份开发档案中字符数最少的一份，含 **99** 个原生分块及 **1,682,739** 字符。在复用冻结 SDK 的前提下从原始输入开始形成，答题只使用形成完成后的库。锁定同题已有紧凑复序、官方 Advanced 和原生 BM25 回执，以及 **4** 道开发题的原生评分协议。后台形成与后续答题任务已启动，目录 `$HOME/best-memory-eval/receipts/eventqa-scoped-facts-Dt6WLzZz`。这是独立任务的公开开发验证，最终留出仍封存。

#### EventQA 完整历史的原生配对

24 的冻结任务已完成。后台处理全部 **99** 个分块，97 个分块产生事实，共形成 **1,957** 条。独立使用原生分块、原始版本、源链接和引文区间核验全部事实的主体、谓词和值均逐字出现在相应引文。后台形成 **36.96 分钟**，共尝试 **1,159** 次生成调用，**1,153** 次核验到同一 Qwen 27B 的返回。另一轮 SDK 切窗修复晚于任务冻结，成绩归属原形成配置。

| EventQA 已接触的独立任务历史 | 有效分母 | 答对 | 相对带首跳约束方案的逐题胜／平／负 |
| --- | ---: | ---: | ---: |
| 事实路径，带首跳约束 | 4/4 | 3 | — |
| 原事实路径 | 4/4 | 3 | 0／4／0 |
| 归档紧凑复序 | 4/4 | 3 | 0／4／0 |
| 归档官方 Advanced | 4/4 | 3 | 1／2／1 |
| 官方原生 BM25 | 4/4 | 3 | 1／2／1 |

四题合计 52 个首跳通过核验。首轮与补规划合计 **8** 次均取得响应，均未形成可执行的计划。四题入模逐字回退到紧凑复序，沿用同一实际输入的原生作答。独立复算五种交付的 **20** 份输入和原生判分。召回 P50/P95/P99 为 **0.969／1.926／1.926 秒**。该历史的问题需要判断事件先后，现有主体属性路径未给出可用事件序列。后续将按宿主已有的来源顺序验证事件证据组合，保持通用配置及封存留出。

`eventqa-scoped-facts-Dt6WLzZz/native-pair.json` SHA-256 为 `68faef29af2cedd1bd9836c13d994c15060993961822de1bb5037ed5a8cc15ea`。24 的独立复核目录为 `$HOME/best-memory-eval/receipts/eventqa-independent-audit-qmMgahx4/`，`verification.json` SHA-256 为 `89c5ed94fc1afaf195f8eacb79716a39c3edcde65faaacd32cc4143482a31f48`。

#### 长文切窗保留带首字母的人名

`ae57021` 在长文事实 Reviewer、遇到输出触顶时的递归切分和树摘要分叶中使用同一切窗规则。带首字母的人名不作为句界或空格切点。区间仍覆盖完整原文，找不到符合上限的切点时保持原来的硬上限行为。新测试经正常 SDK 形成一条原先被窗口拆断姓名的事实，并核对原文版本及引文。

24 用 EventQA 的五份已接触公开历史重放 **671** 个原始分块，固定窗口上限 1,600 字符。**6** 个分块的切点变化，切断姓名 **6→0** 次，内部切点总数 **7,371→7,372**。两侧全文均可逐字重建，窗口均未超过上限。只测切窗行为，复算无新生成调用。本次通过 341 项 SDK／HTTP 测试中的 335 项，6 项跳过，改动文件 Ruff 通过。回执为 `$HOME/best-memory-eval/receipts/fact-window-grounding-RXAXDThz/validated-windows.json`，SHA-256 为 `6d938d4d8583c78cd54ed733c65ff86e941d45754d44a92f4880d6e5b415ce5b`。

#### 原文顺序坐标的跨任务消融

固定紧凑复序已交付的原文、字符区间、选择结果及呈现次序。只在每条证据的标题提供宿主记录的来源序号和实际字符范围。序号表示文档内的位置，由当前原文版本的 `locator.ordinal` 和 `locator.session` 核验。模型继续使用原生问题模板。两项均运行于 24，使用同一 Qwen 27B 网关、48,000 字符及 160 条上限，各自保留原生 40／10 Token 答题上限。删去新增头部后，40 道题的完整上下文摘要全部与归档一致。

| 已接触公开开发任务 | 有效配对 | 原紧凑复序 | 显式位置 | 候选胜／平／负 | 同题官方 Advanced | 同题原生主对照 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| EventQA，五份历史完整冻结题单 | 20/20 | 18/20 | 19/20 | 1／19／0 | 15/20 | BM25 16/20 |
| FactCon 单跳 32K，从一份历史的 100 题等距取样 | 20/20 | 19/20 | 17/20 | 0／18／2 | 7/20 | agentmemory 17/20 |

EventQA 另在同网关使用原上下文重新作答，20 道逐题正误与归档一致，仍为 **18/20**。FactCon 两道退化题中，两侧模型给出的答案文字均已出现在原入模正文里，正文和证据区间均一致。新增标题的字符数中位数分别为 **566.5** 和 **425**，纯渲染 P95 分别为 **0.087** 和 **0.036 毫秒**；本轮无新形成或在线检索。两项位置候选完成 **40** 次新原生作答并复算双方及外部对照的 **120** 个原生判分，EventQA 原上下文另复核 **20** 次新作答。FactCon 位置臂和 EventQA 原上下文重跑各有一次网关超时，从已核验的 13 和 17 道续跑。EventQA 的局部增益未跨任务复现，Advanced 默认沿用冻结装配，最终留出未使用。

24 的原件在 `$HOME/best-memory-eval/receipts/trusted-context-positions-YkcF8BR9/`。使用目录内的 `probe.sh <原件目录> <eventqa 或 factcon-sh32k> audit` 复算，无需模型凭据。EventQA、FactCon 及 EventQA 原上下文重跑的独立复核 SHA-256 分别为 `6cee3b7b8d481117d8edf97af909da874a3fe2f2e312f856407a1a4d290fb394`、`60850087f7758f09f2eb22f5a6d35aada5353c1de722e784b1f80cfdc4c63605` 和 `4c4a4387ce24fafe5165dc73f5e9677ee1bbcfc948bb5846e388cd1de0c8842e`。正文不变性复核 `position-delivery-audit.json` 为 `53d987703c4d607e9f741d4d62cd8f03ac738343c09a7d86b3b251f446129d8f`。

#### 固定原文摘录，仅移除外层编号标题

24 从[同一轮自由补查归档](advanced.md#从已展示的证据原话补查)重开 SQLite，逐题按精确版本和字符区间重建原始交付。FactCon 多跳 262K（1 份完整历史）及 EventQA Full（5 份完整历史）各 20 道公开开发题。每题两份输入共享证据集合、顺序和原文正文，正文内的编号也保留。一臂精确重现 `Memory n:` 标题，另一臂只用空行分隔各条原文。沿用同一 Qwen 27B、原生模板、每题 48,000 字符与 160 条上限及各自的 10／40 Token 答题上限。两臂顺序在每题发起请求前固定。全部 **40** 份原始请求逐字复现。

| 公开开发任务 | 共同有效 | 带标题重答 | 保留正文和段落 | 同题归档原生对照 | 段落臂胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 多跳 262K | 20/20 | 0/20 | 0/20 | agentmemory 0/20 | 0／20／0 |
| EventQA Full | 20/20 | 18/20 | 17/20 | BM25 16/20 | 0／19／1 |

带标题重答在两个任务都逐题复现归档判分。FactCon 字符中位数 **871→769**、输出触顶 **16/20→13/20**，正确数持平。EventQA 字符中位数 **2,998→2,895.5**，少答对一道同题 BM25 已答对的问题。两臂各有 **40** 次 Qwen 请求和有效返回。答题耗时 P95（含共享准入）在 FactCon 为 **1.463→1.343 秒**，EventQA 为 **1.664→1.665 秒**，每臂每项 20 个样本。实验复用已经交付的证据，在线召回、后台形成和首 Token 无新增测量。开发结果支持维持现有呈现，最终留出未使用。

24 原件位于 `$HOME/best-memory-eval/receipts/fixed-evidence-format-cg2wWd1z/`。其中 `report.md` 链接逐题真实输入、回答和评分。将目录设为 `D` 后，运行 `bash "$D/run.sh" audit` 可离线复算，两臂无需再次请求模型。首次结算 `first-comparison.json` 的 SHA-256 为 `b969ca1cad84d23d16727ba5131c9266c0082bf2ce46531289b9bfa0afa51799`。独立复核 `verification.json` 为 `c8b26e8a32ba85b6c8f0d405fa17feb3fd541d0991fb99367440f773c5b0c49a`，确认 **80** 个原生判分及在线收件逐项一致。

#### 多个出处支持同一事实路径

`f37c7b0` 让 [普通事实路径召回](../docs/guides/evolution.md#在-sdk-与-http-召回中启用事实路径) 区分结论相同的多条路径和结论不同的分支。同一空间内，各跳主体、谓词、JSON 值、条件和业务有效区间都相同时，选择第一条能完整装入预算的路径。入模使用该路径的精确版本和出处，当前更正、未解决的分歧和源撤回仍按既有规则处理。FactReader 保留列举多个见证路径的能力。24 通过 **347** 项 SDK／HTTP 和 **138** 项评估回归，改动实现通过 Ruff。通过真实 HTTP 验证重复出处、引用白名单、现行值、较早业务时点和分歧回退共 **5** 种请求，另验证未认证拒绝及 SDK 历史查询返回两个原出处。

24 从隔离库复放 FactCon 多跳 262K 的 **100** 道公开开发请求，冻结先前真实模型生成的首轮和补查计划。两侧均有 **63** 次补规划、**32/100** 道选择结构化路径，路径出处和路由逐题一致。离线回放包含 SDK 路径查询，规划器播放已记录的响应，未新增模型调用或原生作答。该批样本未自然出现等价路径触发。

另从已有完整原路径的顺序中取前 **12** 道。在各自隔离库副本里重复发布它们首跳的结构化事实，沿用原有效期、条件和引文。原实现 **0/12** 道选择结构化路径，全部回退；新实现 **12/12** 道完整交付原路径和出处。计入普通回退的离线召回 P50／P95／P99 为 **229.75／361.34／361.34 → 12.06／19.52／19.52 毫秒**。缓存规划耗时和受控重复数据用于工程诊断。该路径插件继续选配。

对这 **12** 道重复断言复验题用同一 Qwen 27B、原生模板、10 Token 上限和原生评分独立重答，两侧任务原文和重复断言均相同。**12/12** 个配对有效，原实现 **0/12**，新实现 **7/12**，逐题 **7 胜、5 平、0 负**，两侧输出触顶分别为 **10/12** 和 **0/12**。**24** 次原生请求及判分均独立复算。答题结果仅归于重复断言的受控场景，完整历史自然题仍按上文的离线验证范围记录。

24 原件位于 `$HOME/best-memory-eval/receipts/equivalent-fact-path-tfg2UUI2/`。从 `report.md` 进入 100 道原始题回放、12 道重复断言对照和 HTTP 回执。配对复核 `comparison.json` 的 SHA-256 为 `f5a35166ebf3603389f528338fc6abd4384ab5d7822a00e045ea1e315dea72f5`，真实 HTTP 的 `http-verification.json` 为 `b6bc1ca466bdd8ee0918a3fa7523ec03c7b6ff02b12653f4279adfc7779a2107`，原生新答的 `native-comparison.json` 为 `6689fde8183be0bf5def3c080ad3f7a08694c1314b25b0c9b7fafb3d0adad84a`。在 24 将该目录设为 `D` 后运行 `bash "$D/audit-native.sh"` 可以离线复算原生配对。

#### 先核验证据，再规划首跳

`b0ef07e` 增加 [`prefer_verified_anchors`](../docs/guides/evolution.md#在-sdk-与-http-召回中启用事实路径)。开启后，宿主提供的候选先经过读范围、引用名单、当前版本、条件和模型使用策略的复核。规划器优先使用通过核验的首跳。没有可用首跳、模型弃权或未找到完整路径时，继续尝试完整谓词目录。沿用现有请求限时和精确证据交付。24 通过 **347** 项 SDK／HTTP 测试、**138** 项评估测试和改动 Python 文件的 Ruff 检查。真实 HTTP 回归核对过首跳优先仅调用一次规划模型，以及白名单排除首跳后只进行原规划。

**FactCon 多跳 262K。** 两侧都通过正常 SDK 召回，使用同一份公开开发历史事实库、候选词表、Qwen 27B、原生作答和评分、48,000 字符及 160 条上限。唯一配置变化是规划先后顺序。最终上下文逐字相同的 **97** 题共用一次实际答题，变化的上下文分别作答，两臂的有效原生判分全部复算。首次运行 **99/100** 对有效，目录优先和首跳优先均 **13/99**，首跳优先 **1 胜、97 平、1 负**。目录优先的一次模型传输超时按相同配置单独复跑，逐字恢复首跳优先已实际提交的上下文并沿用核验答案。补齐后两侧均为 **14/100**，同题归档原生 agentmemory 为 **2/100**，两侧均领先 **12 个百分点**。首次运行分母及错误原样保留。

目录优先有 **62/100** 题进入补规划，首跳优先在 **75/100** 题先用已核验首跳规划。首次运行的结构化路径交付 **31→32**，补齐超时后两臂各 **32**。按相同的 **99** 道首次成功召回计算，在线 P50／P95／P99 为 **0.934／2.060／2.667 秒 → 0.820／2.010／2.389 秒**。正式留出未使用，后续优先核对模型传输出错时能否继续完成普通召回。

**PersonaMem-v2 迁移。** 重用四份完整公开开发历史、已有事实库、可信宿主用户绑定和原回退正文。首跳优先 **26/26** 对有效，候选和原补规划都 **11/26**，同题原生 MemOS OSS **15/26**，对竞品 **2 胜、18 平、6 负**。候选触发 **26** 次首跳规划，其中 **2** 题触及三秒总限时。共 **51** 次规划调用、**49** 次核验到模型回包；此前补规划运行是 **50** 次调用、**48** 次核验到回包。召回 P95 **3.00→3.005 秒**。26 道题均回退到相同实际入模，沿用并独立复算三侧共 **78** 个原生判分，新增原生作答 **0** 次。这组个性化开发样本维持现有选材。

24 原件目录是 `$HOME/best-memory-eval/receipts/verified-anchor-first-YxbqGPom/`。入口 `report.md`。将目录设为 `D` 后运行 `bash "$D/run.sh" audit` 可从逐题原件复算 FactCon。FactCon 首次配对 `comparison.json` SHA-256 为 `d334a73683448c8a4976baf11ef4d6c486aa308412b2d4400dfdf48cc3dcdc3d`，补跑 `recovery/row-45.json` 为 `ffc1092136a2ac3e3128f144d7b4cf1a201a27cc4b86ea9e29e1cd0ce2c70c5c`。Persona 的在线回执 `persona/persona-context-paired.json` 为 `0ba7101646412e0d327a742a644de01ffbf47a55f2e307546c6e41f15b97f9d3`，离线独立复算 `persona/persona-independent.json` 为 `d321164000bdaa83c598af378bdb77eb6229016d93d3e8bd491f84a71cef12f1`。保留首跳优先为选配。

#### 规划传输失败后继续交付证据

`04d789b` 在可选的在线模型规划阶段识别短暂传输故障。事实路径改用已装配的普通召回，模型补查保留已核验轮次的候选。连接故障、传输超时、HTTP 408／429／5xx 由模型适配器分类。模型身份、鉴权、权限和输出解析错误保持各自的异常语义，后台形成继续按原模型调用契约处理。24 上 **348** 项 SDK／HTTP 测试、**138** 项评估测试及改动 Python 文件的 Ruff 检查通过。真实回环 HTTP 验证故障后的结果与普通召回一致。

24 从相同的 FactCon 多跳 262K 公开开发历史及隔离 SQLite 副本回放 **23** 次带受控故障的正常 SDK 请求。固定选择原题单前 20 题并加上原先传输失败的第 45 项。通过真实 OpenAI SDK 触发 **21** 次读超时，另在该历史复现 **503** 和 **401**。每次只尝试一次规划请求。原版的 **21** 次超时和 **1** 次 503 均使整次召回失败。修复版 **22/22** 次交付与直接普通召回逐项相同的证据；401 在两版均按认证失败上报。

对超时后已正常交付的 **21** 道题，按原生 Qwen 设置及评分复核。相对于无故障时的普通运行，正确数 **5/21→2/21**，**0 胜、18 平、3 负**。**16** 道逐字复现归档答题输入，复用已验证的回答并重算评分；其余 **5** 道使用变化后的实际交付重答。该结果量化了故障下的可用性及降级后的答题差距。正式留出未使用。

24 原件在 `$HOME/best-memory-eval/receipts/planning-transport-recovery-1uFNLoSX/`。从 `report.md` 进入逐题回执和运行入口。把目录设为 `D` 后，使用 `bash "$D/audit-native.sh"` 离线复算。原生配对 `comparison.json` SHA-256 为 `9de0c508d8895c6d57df28f821b31662a09b9402165141191d73d23df48d0e2e`，修复版 SDK 故障复验 `fixed/comparison-part.json` 为 `e25fec2f174f3dc2a8611ad99a579ab0c9b81a79d8b0507f4748a48961205d45`。

#### 临时超时后重新核验近期计划

`fbff74a` 为事实路径增加 [`fallback_plan_ttl_seconds`](../docs/guides/evolution.md#在-sdk-与-http-召回中启用事实路径)。成功找到无歧义路径后保留短时计划。规划端发生短暂传输错误时，同一主体、读取空间、引用名单、请求条件和已核验首跳的重复查询可复用计划，并重读事实、版本、时效及授权。冷请求、已过期或当前路径失效时继续普通召回。**348** 项 SDK／HTTP 测试、**138** 项评估测试和改动文件的 Ruff 检查通过。真实 HTTP 先复用到事实的新版本，再验证窄白名单与过期不复用。

24 使用与上一轮相同的 21 道 FactCon 多跳 262K 公开开发题。每题依次执行冷请求超时、逐请求摘要匹配的成功规划回放、暖请求超时。两次故障都经过真实 OpenAI 客户端的受控读超时，复用窗设为 600 秒。事实库、原生协议、Qwen 作答模型、48,000 字符预算和 160 条上限固定。暖请求 **5/21** 次复用计划，冷请求 **21/21** 逐字复现既有降级，暖请求 **21/21** 逐字复现无故障交付，其中 **16/21** 和冷请求相同。保持原上下文、引用、答题请求及回包摘要后复算原生判分，新增作答 **0** 次。

| 对照 | 共同有效 | 正确 | 暖请求差值 | 暖请求胜／平／负 |
| --- | ---: | ---: | ---: | ---: |
| 冷请求、普通召回降级 | 21/21 | 2/21 | +14.29 个百分点 | 3／18／0 |
| 无故障首跳规划 | 21/21 | 5/21 | 0 个百分点 | 0／21／0 |
| 同题归档原生 agentmemory | 21/21 | 1/21 | +19.05 个百分点 | 4／17／0 |
| 暖请求、重新核验计划 | 21/21 | 5/21 | — | — |

即时注入故障下，冷请求 P50／P95／P99 为 **232／395／450 毫秒**，暖请求为 **230／343／358 毫秒**。这些时延仅覆盖本轮存储、重读和本地故障注入，真实网络等待需单独验证。单一开发历史的同范围重复请求说明可恢复先前丢掉的三道正确答案，冷启动、跨历史及真实故障覆盖仍待验证。保持 Advanced 默认关闭，正式留出未使用。

24 原件在 `$HOME/best-memory-eval/receipts/warm-fact-plan-chFF1pPl/`。从 `report.md` 进入逐题回执，通过 `run.sh` 在新的隔离目录复跑。归档 `comparison.json` SHA-256 为 `5430a0357be307ae3d82f67dbd653c354ea749a370401a4ebabd1b73a3c8a8c6`。

#### 固定事实路径后移动末端事实

从 `b0ef07e` 的 FactCon 262K 多跳公开回执中，纳入完整交付至少两个版本化引用的所有 **19** 道开发题，不按答题结果抽样。逐条从归档 SQLite 和正文文件还原实际送答证据，重建原请求摘要，复算原生判分。三臂沿用同一 Qwen 27B、原生提问和 10 Token 输出上限，轮换执行顺序。末端前置臂保留所有证据和字符预算，末端单独呈现只用于定位答题模型对前置事实的依赖。参考答案只在冻结输入后用于评分和归因。

| 原生答题输入 | 共同有效 | 正确 | 相对原遍历的胜／平／负 |
| --- | ---: | ---: | ---: |
| 原路径遍历顺序 | 19/19 | 11/19 | — |
| 同组证据，末端事实放在第一条 | 19/19 | 11/19 | 0／19／0 |
| 仅末端事实 | 19/19 | 11/19 | 0／19／0 |
| 同题归档原生 agentmemory | 19/19 | 0/19 | 0／8／11 |

已交付结构化路径共 **32/100**。按最后一条断言的存储值复判，取值可按原生规则判正确的 **10/19** 题全部答对。其余 9 题答对 1 题。此处直接使用存储字段，反向关系的实际到达值见下一节。另有 **13** 道只交付一跳，均未答对。用原来的目录优先装配时，这 13 道也只交付一跳且全部答错。三臂的 **57/57** 次作答首次成功收件，原遍历、末端前置、仅末端的作答 P95 分别为 **347、274、323 毫秒**，复用实际证据，因此未重测在线召回。证据已完整交付的这批题无需改变排列。保持 Advanced 默认和原有成组交付，正式留出未使用。

24 的回执在 `$HOME/best-memory-eval/receipts/fact-terminal-presentation-SFVQkp7H/`。从 `fixed.json` 查看同题输入、归档引用和协议摘要，从 `rows/` 查看实际回答。将 `pair.py` 和 `run.sh` 复制到同级隔离目录后，用 `run.sh preflight` 离线重建冻结输入。汇总 `comparison.json` 的 SHA-256 为 `9db19f285abeccf3814258ef27877fea6d7dab28fd239a3e3c02488a5057a76d`，两类首跳装配的全量归因为 `route-diagnosis.json`，SHA-256 为 `6eb1efdc54aa545136577d5ffad3561413f4c323c35f959e7a6870fe7e14cfb8`。

#### 计划完成后有一跳失效

`cda084ee` 复用核心的整组暂存能力。计划生成后、整组通过交付前复核之前，如果来源撤回导致路径失效，使用同一授权范围和白名单执行原召回。候选与预算在暂存通过后才交给正式会话。选中路径在最终阶段仍需整组复核。

同一个受控用例在 24 的旧版返回空结果，修复后交付独立来源的备用证据。真实回环 HTTP 在撤回前返回两条精确版本的事实，撤回后返回一条备用证据，与 SDK 的实际引用一致。撤回的事实和白名单外来源均未交付。本项是工程正确性回归，零次远程模型调用。24 的 **350** 项 SDK／HTTP、**138** 项评估测试和改动文件的 Ruff 基本检查通过。原件位于 `$HOME/best-memory-eval/receipts/fact-path-withdrawal-EGClOnmp/`，包括旧版和修复版的测试日志、HTTP 探针和结果。[接入方式](../docs/guides/evolution.md#在-sdk-与-http-召回中启用事实路径)

#### 从已交付的事实末端补充授权关系

24 从归档计划和事实库恢复了 FactCon 多跳公开历史中 **32/32** 条实际交付的路径及方向。反向关系的到达节点是断言主体。修正这项归因后，原多步路径的末端值按原生规则可计正确 **11/19**，与实际作答正确数相同。覆盖全部已交付路径，无论原答对错。用当前请求的权限、原事实时点及精确引用检查下一跳，排除原路径已经使用的引用。最初的 **13** 道单跳题中，**12** 道有能接上的无歧义关系，**6** 道能到达可计正确的值，其中 **5** 道需要原规划词表之外的关系。答案只用于冻结候选后的离线复算。

三臂共用原 Qwen 27B、官方作答与计分、48,000 字符、160 条及原生 10 Token 输出上限。候选保留完整原路径，以同一个宿主索引查询经授权的后续方向。逐方向通过事实读取器核验证据，若该方向支持多种到达值则跳过。第二个候选额外让 Qwen 在这些证据里选一条。保持原路径，与追加装配实际交付正文逐题配对。

| 原生答题证据 | 共同有效 | 正确 | 相对原路径胜／平／负 | 单跳子集 |
| --- | ---: | ---: | ---: | ---: |
| 原路径 | 32/32 | 11/32 | — | 0/13 |
| 原路径及全部无歧义的下一跳 | 32/32 | 15/32 | 4／28／0 | 4/13 |
| 原路径及模型从同组候选中选一条 | 32/32 | 15/32 | 4／28／0 | 4/13 |
| 同题归档原生 agentmemory | 32/32 | 0/32 | 0／21／11 | 0/13 |

两个追加臂各在 **24/32** 道实际追加证据，逐题比较 **1 胜、30 平、1 负**。本轮核验到 **41/41** 次新增答题响应，模型单选另有 **24/24** 次响应，单选模型 P95 **369 毫秒**。两臂在单一开发历史上的收益相同，SDK 先实现无需额外规划的宿主补查。当前装配保持选配，正式留出未使用。

`a8ff2f08` 用真正的 SDK 召回重建这 32 道的实际输入。64 个方向上限逐字复现 **32/32** 份追加正文，补查和原流程均复用 **33** 次归档规划，没有远程召回调用。用默认的 16 个方向上限复现 **31/32** 份，剩余一题减少 3 条证据。沿用其原生协议重答，该题两侧仍错，合计保持 **15/32**。冻结规划的 64 方向回放中，原召回 P95 **101 毫秒**，追加 **945 毫秒**。16 方向追加 P95 **835 毫秒**。两批回放含实际存储和条件核验，不含在线规划，未测首 Token。真实 HTTP 与 SDK 逐项对照，验证了引用白名单和超时保留原路径。24 的 **351** 项 SDK／HTTP、**138** 项评估测试和改动文件的 Ruff 基本检查通过。

原件 `$HOME/best-memory-eval/receipts/fact-delivered-frontier-ey22mQIW/` 保存离线 `frontier.json`、冻结答题 `answer-plan.json` 和实际 `native-rows/`。原生配对 `native-comparison.json` SHA-256 为 `723e3f9a12fe75f46103a09f59d0fbeeac017bb688293e9e0f5baff0b539f637`。正式 SDK 回执位于同级 `sdk-fact-continuation-ONdc7804/`，可用 `replay.sh 16` 或 `replay.sh 64` 在隔离目录回放。64 方向汇总 `sdk-final-summary.json` SHA-256 为 `ad5c6cc5f2b4b3e44f0867b2cc3a8b84a6562eb559408890484fc23cdb9189db`，16 方向汇总 `sdk-cap16-summary.json` 为 `c1232fb80e32907fde94e74572337ecb234766ac3ea3707ec99bfe0ad127ce6a`，唯一变化题的重答 `cap16-difference.json` 为 `aac68808ec23cde9801b01cf5680f43130d95edb88b3bb198ae45458300b9a31`。[SDK 选配接入](../docs/guides/evolution.md#以宿主索引补充末端事实)

#### 按主体定位持久化事实

`221ef75d` 为内置 SQLite 和 InMemory 的指定主体查询建立索引。SQLite 从租户、空间及主体定位版本，再查当前头和断言。24 在原 FactCon 262K 库的副本上检查常见、稀少和不存在主体，共 **200/200** 次查询逐项同序，单次查询 P95 **7.64→0.17 毫秒**。包含 16,877 个记忆版本的库增加 **2,330,624 字节**，本轮创建索引用时 **74 毫秒**。

用相同事实库、16 个追加方向和缓存的真实规划，前后交替调用 SDK。32 个不同的公开题各复放两次，**64/64** 对的版本化引用、顺序及实际入模正文一致。两侧分别执行 **3,424** 次给定主体及 **266** 次未给定主体的断言查询。给定主体的查询 P95 **3.85→0.097 毫秒**。完整 SDK 召回的 P50/P95/P99 **66／363／1,255→22／124／351 毫秒**。这些是冻结规划下的回放数据，未计模型规划、作答及首 Token。另有 **180/180** 个公开事实查询核对精确值、主体和限定字段的组合，结果及顺序一致。真实 HTTP 核对了窄白名单和续查截止。24 上 **351** 项 SDK／HTTP 和 **138** 项评估测试通过。

在 24 的 `$HOME/best-memory-eval/receipts/sdk-sqlite-subject-0jcEM1MK/` 下可用 `replay.sh` 重建配对。汇总 `comparison.json` 的 SHA-256 为 `0fb992f717e0b2da49662cfa0328b1520ff713d96a1ea9df930ea859c846ec1b`。原始查询计划对照位于同级 `sqlite-fact-subject-JtuCdDiy/query-probe.json`。[存储接口](../docs/guides/storage-sources.md#自建后端需要实现什么)

#### 在另一份公开历史验证末端续查

在 24 用当前 SDK 重建并持久化 FactCon 64K 公开历史的 **69** 个来源版本和 **4,453** 条带精确引文的事实。形成复用归档，核验全部正文和出处，零次模型调用。64K 和前一轮 262K 的完整历史互不包含，仅有 **1** 条完全相同的原文行和 **1** 道归一化后相同的题。两份历史都已经用于公开开发实验。排除重复题后按原顺序等距冻结 10 题。

两臂均由正式 BestMemory 读持久库，使用该库的关系词表、同一 Qwen 27B、原生评分、48,000 字符、160 条上限、16 个下一跳方向上限。两轮只差是否启用续查。**10/10** 对有效，原路径 **1/10**、启用续查 **1/10**，逐题同分。两臂各选择 **3/10** 条结构化路径，续查在 **2/10** 题实际追加了证据，两题原生回答仍错。两臂轮换先行，复用摘要相同的规划结果并核对 **15/15** 次规划响应。观察到的两侧召回 P95 为 **2.64 和 2.67 秒**，包含不同位置的规划复用，不能作为独立的线上时延对照。

这批 64K 小样的正确数逐题持平，262K 的增益尚待跨历史复验。续查保持选配。按原请求摘要复用规划，**10/10** 题复现归档入模正文。七道回退题中，四道有部分关系可读但完整计划走不通，两道没有可用计划，一道能读到完整路径但最终未交付。此前 14 上同题归档混合检索 **3/10**、定向追加原文 **4/10**，沿用该轮原生回执，记忆装配和运行环境单列。最终留出未使用。24 回执 `$HOME/best-memory-eval/receipts/fact-continuation-public64k-2sUXo5Uq/` 中的 `preflight.json` SHA-256 为 `c852e85e8b86473838cb025f78224a22e704cb8dc595b71d00272afd4f8ab8a3`，`paired-transfer.json` 为 `752ee91a5c6b281372f48f92d3fd98228a72691eb3cb3ec6ac5013bc5aee7803`，离线归因 `fallback-diagnosis.json` 为 `d6892552b9d55678e0eee8dce0342b1d24032a0e232410f0f2c205c3dde0d1b5`。

#### 固定事实路径后加回普通召回原文

在 24 冻结同一份 FactCon 262K 多跳公开开发历史的 **100** 道题，包含全部 **32** 道已选中结构化路径的题及 **68** 道走普通回退的题。逐题重建已核验的原文区间、结构化路径、末端续查及同题原生 agentmemory 回执。对选中路径的题，追加原始紧凑召回交付的全部原话，保留路径和原文各自的内部顺序。所有原文与路径都能放进同一 **48,000 字符、160 条**预算。68 道未选中路径的题沿用其各自固定配置下的原有回退输入。作答沿用同一 Qwen 27B、原生模板、温度 0、关闭思考、**10 Token** 和原生评分。

| 原生证据 | 全历史正确／有效 | 结构化路径子集正确／有效 | 相对不追加原文的子集胜／平／负 |
| --- | ---: | ---: | ---: |
| 原结构化路径及其普通回退 | 14/100 | 11/32 | — |
| 末端续查及其普通回退 | 18/100 | 15/32 | — |
| 原路径加原文 | 4/100 | 1/32 | 1／20／11 |
| 末端续查加原文 | 5/100 | 2/32 | 1／17／14 |
| 归档紧凑原文 | 2/100 | 1/32 | — |
| 同题原生 agentmemory | 2/100 | 0/32 | — |

全部 **100/100** 道共同有效，独立核验 **56/57** 次实际新增作答收件，一次传输失败后恢复。八道原路径与续查没有差别，复用逐字相同的合并请求。新答批次墙钟 **64.41 秒**，使用冻结证据，未增加在线检索采样。

在 32 道结构化路径题中，按官方字面判分检查每条实际入模证据，原路径加原文后参考文字覆盖 **11→19/32**，续查后加原文为 **17→24/32**。触及原生输出上限分别 **4→25/32**、**7→25/32**。本轮原文补充增加了可见证据，也使两种路径的正确数下降。路径证据继续作为独立选配，最终留出未使用。

24 原件在 `$HOME/best-memory-eval/receipts/fact-path-raw-composition-ySchaNaR/`。冻结计划 `plan.json` SHA-256 为 `266469f934d7e00245c2b2ae8061038071d4f55756d3e3301ecc73a45382afdb`，独立复算 `independent.json` 为 `778e29a7243ce9fa01b591c3fa2e81c59b5d880c616854c5e785beb91712ae8c`。运行 `bash "$D/run.sh" audit` 可在 24 从原始回执重建上下文和评分，无需模型调用。

**隔离输出上限。** 对全部 **32** 道结构化路径题，逐题保持两侧的完整原生消息、证据顺序、采样和评分，只将输出上限提高到 **128 Token** 重答。续查路径从 **15/32→16/32**，**1 胜、31 平、0 负**。续查加原文从 **2/32→2/32**，逐题同分。128 Token 下两臂仍相差 **14** 题，续查加原文 **1 胜、16 平、15 负**。加原文的一侧仍有 **25/32** 次达到上限，网关用量逐条确认这 25 次实际生成 **128 Token**。该臂回答字符中位数从 **47→470.5**，答对题不变。单独放宽输出上限没有补回原文追加造成的净损失。此项为归因诊断，原生成绩仍用 10 Token。

两臂 **64/64** 个新响应均核验成功，诊断墙钟 **66.80 秒**。同目录 `max-output-plan.json` SHA-256 为 `5c490577bf902c2f692449adbb2a466d17f8e0e7a3a7faf7405852c2ca878d95`，独立复判 `max-output-independent.json` 为 `7e11c398deeac759d78aabb132e3ebbbec7dc4c785bdda8a0d3e6ddede9c316f`。运行 `bash "$D/run-max-output.sh" audit` 可在 24 离线复算。

#### 从题面实体检查事实末端的可达性

对同一份 **100** 题公开开发历史，只使用原问题里的精确字符串定位最多八个实体。从当前 SQLite 的隔离副本提取有向谓词，逐节点交给正式 `FactReader`，沿用有效期、授权及冲突解析，并排除不能进入模型的来源。每道最多遍历四跳、请求 160 次有向关系及保留 256 个到达值。结构化读取和下一节点的展开先完成，然后才用原生评分检查是否有到达值包含参考文字。本轮不使用生成模型，也不更改原生答案。

**93/100** 道找到至少一个题面实体，**70/100** 道在探索范围内可达至少一个包含参考文字的节点。其中首次匹配分别发生在第一跳 **1** 道、第二跳 **45** 道、第三跳 **14** 道、第四跳 **10** 道。原策略回退到普通召回的 68 道里仍有 **45/68** 道发现字面可达值，末端续查后依然答错的 82 道里为 **52/82**。全轮有 **84/100** 道触及某项搜索上限，共核验 **11,230** 次有结果的有向读取，其中 **1,826** 次存在多个不同字符串到达值。字面匹配只证明事实库给出了候选值，路径的关系组合是否回答了原问题还需独立核验。

回放在 24 用时 **243.50 秒**，不含准备隔离库的时间。这一开销属于离线诊断。下一轮路径选择对照需要保留同预算的原生交付，优先验证对真实邻接关系作有界选择能否减少无可用路径的请求。原件目录为 `$HOME/best-memory-eval/receipts/fact-verified-reachability-cGgvFACH/`，`reachability.json` SHA-256 为 `888a99d25bd5101c4006f0dd07bd83676fda0d6b240120f7d1b98b37ae4c68e2`，与原生路线交叉核验的 `coverage-stages.json` 为 `385776fb0e9ac4b06157803f629de2827a4dbf2c42ec9424dfe1e000eeec2426`。

#### 只从已核验的完整路径中选择

在同一份 **100** 题公开开发历史上，用题面实体和已存事实生成候选。每题最多六个精确起点、四跳，每层最多八条路径。每次扩展都用正式 `FactReader.paths` 复核整条路径的条件、版本、授权和所有来源的模型使用策略。按问题与谓词的词项交集排序，过滤重复路径与环路。只把实际可读的主体、关系、目标值和方向交给 Qwen，令模型返回一个路径编号或返回零。编号有效时按原顺序交付该路径各跳的事实正文。返回零或没有候选时复用同题冻结的末端续查交付。

预先固定 100 道题的题序和路径，按与赛果无关的摘要顺序先筛 20 道。规划最多 **12 Token**。作答沿用同一 Qwen 27B、原生模板和判分、温度 0、关闭思考、**10 Token**、**48,000 字符、160 条**预算。题型、参考答案和历史判分不参与路径候选、排序或模型选路。按原生判分检查字面值只在路径冻结后执行。

首批 **20/20** 对有效，核验路径与末端续查各 **3/20**，**1 胜、18 平、1 负**，同题原生 agentmemory **0/20**。18 道有候选，9 道选择了路径，8 道实际改变交付。按同一份冻结计划补齐其余 80 道，复用这 20 道的有效回执。

| 同题对照 | 对照正确／有效 | 核验路径正确／有效 | 候选胜／平／负 | 净差（百分点） |
| --- | ---: | ---: | ---: | ---: |
| 末端续查 | 18/100 | 21/100 | 10／83／7 | +3.00 |
| 原结构化路径 | 14/100 | 21/100 | 13／81／6 | +7.00 |
| 紧凑原文 | 2/100 | 21/100 | 21／77／2 | +19.00 |
| 同题原生 agentmemory | 2/100 | 21/100 | 20／79／1 | +19.00 |

共 **93** 道有合规候选，**49** 道选中了路径，**40** 道实际改变交付。候选末端含参考文字的题有 **53/100** 道。此前更宽的可达性搜索里有 **70/100** 道找到字面值，两轮扩展范围分别记录。与最强自有对照末端续查的配对精确 McNemar 检验为 **p=0.629**。公开开发历史只有一份，当前官方 Advanced 未采用该实验路径。

冻结查路 P50／P95／P99 为 **1.71／8.40／9.85 秒**。93 次真实选路请求中，含共享准入和传输的等待为 **1.94／6.57／52.28 秒**。把两阶段按同题相加得到 **4.40／14.45／55.36 秒**，这是对串行执行的估算。回放未测完整的 SDK 在线召回、端到端答题和首 Token。

**区分候选、选择和作答。** 53 道有字面匹配末端的题中，**19** 道选中该末端，**20** 道选中其他末端，**14** 道回退。19 道选中字面匹配末端的题里，最终按原生判分答对 **18** 道。另有 **17** 道在宽搜索中存在字面匹配末端，本轮有界候选中未出现。该分布优先指向关系筛选与选路。通过不同开发历史复验前，保持 Advanced 默认。

共核验选路 **93/94**、新增作答 **40/40** 次实际模型响应。一次选路传输失败后恢复。在线和离线复判的汇总逐字一致。24 原件在 `$HOME/best-memory-eval/receipts/fact-verified-route-select-bKuPoI82/`。冻结 `route-plan.json` SHA-256 为 `09e78db442814f7289a2dc505889ce2d68f33aacf602223938ea722e28d4cff6`，`audit-full.json` 为 `6e0fefb8f132f2607c25d9c2e76f0fc65489afabd0726272399600f1fa866a5f`，细分核验 `attribution.json` 为 `fe2d52dfc4656d7f7b0156b30d11eb7dcbc162f49de0b65d6e7248a9b1f4c247`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/fact-verified-route-select-bKuPoI82"
bash "$D/run.sh" "$B" "$D" audit-full
bash "$D/run.sh" "$B" "$D" attribute route-attribution.py
```

**只在原路径回退时选路。** 事后按原策略是否交付路径划分上述 100 道题。已有路径的 **32** 道由 **15→9/32**，**0 胜、26 平、6 负**。原本回退的 **68** 道由 **3→12/68**，**10 胜、57 平、1 负**。按运行时可见的“是否已有完整路径”重组已核验的回执，保留 32 道原路径并在 68 道回退题使用新方案，计为 **27/100** 对 **18/100**，**10 胜、89 平、1 负**。这是同一开发历史上的事后归因，未重新运行第三臂。重组回执 `guard-audit.json` SHA-256 为 `d19a0d7098c2c7d0e8b6575dc5832d502fc098ec5bb0fe4cae6cc6722da8cac4`。

在另一份已接触的 **64K** 开发历史上复用原有 10 道题和已核验的末端续查交付，按该轮预检排除与 262K 重叠的题。冻结后只给走回退的 **7** 道生成候选，其中 **6** 道有可选路径、**3** 道选中路径并真实重答。**10/10** 对均有效，两臂各 **1/10**，逐题同分，七道回退题均答错。保留的三道原路径输入逐字一致。核验 **6/6** 次选路与 **3/3** 次新增作答响应。冻结查路 P95 **0.58 秒**，选路等待 P95 **1.84 秒**，完整在线召回和本轮同环境原生竞品尚未复跑。第二份开发历史未复现收益，Advanced 默认保持原配置，最终留出继续封存。

24 原件为 `$HOME/best-memory-eval/receipts/fact-fallback-route-64k-954hs59R/`，`plan.json` SHA-256 为 `e98627db4a8312571cce24fd3cd023608d153ca8b4c278d14680a87a7665e9c3`，`independent.json` 为 `b0bbfa5856c1a60577c88ea0509cf2677977cd513d49872d7eb19c01603eeebd`。在 24 运行 `bash "$D/run.sh" "$HOME/best-memory-eval" "$D" audit` 可离线复算，`D` 指向本段的 64K 原件目录。

#### 同一搜索上限下按首跳关系轮选

24 回放同一份 FactCon 262K 多跳公开历史中先前按摘要冻结的 **20** 道开发题。两臂使用相同事实图、原题、业务时点与授权，最多六个起点、四跳、每层八条路径、每个端点六个扩展方向。原顺序按关系词匹配排序。轮选将已排序的路径按起点与首跳有向谓词分组，每组按原排序依次抽取。原策略的锚点、路径、读取次数和触及上限次数 **20/20** 复现归档。参考答案只用于两臂冻结后的末端字面覆盖统计。

两侧各保留 **409** 条路径，每题不同首跳关系组数加总各 **31**。**8/20** 道候选内容或顺序有变化，换入 **57** 条并移除 **57** 条。末端参考字面覆盖两侧均 **10/20**，无新增或丢失覆盖。查路 P50／P95 为 **2.86／8.84 → 3.19／9.55 秒**，整轮离线墙钟 **145.29 秒**。当前证据不足以将轮选纳入 SDK。该轮零模型调用，没有新增原生答题分数或完整线上耗时，正式留出继续封存。

24 原件 `fact-first-relation-replay-Dkctmu0m/` 的 `replay.json` SHA-256 为 `285edecf89e4f844c2de52cffef0d8ae3a250fd4dc104d272843135bd47926d3`。`audit.json` 离线复算逐字一致，SHA-256 为 `97a9c0fe38284edee198a36356edd1c42d1ae84d48cb754170202c449b55f8f8`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/fact-first-relation-replay-Dkctmu0m"
bash "$B/receipts/fact-verified-route-select-bKuPoI82/run.sh" "$B" "$D" audit first-relation.py
```

#### 区分路径候选、筛选、组装与选路

在 24 冻结先前 FactCon 262K 多跳原生对照的 **20** 道公开开发题。同一原始历史、题面、Qwen 27B、Conan、原生 **10 Token** 和 **48,000 字符／160 条**记忆预算。逐题校对原生模板、实际上下文、请求和判分。新选路仅读取已经用 `FactReader` 核验的候选边、方向及原请求，两臂共享同一批候选。

离线归因将 **376/376** 个候选事实版本映射到 SQLite 中的现行来源和精确引文区间。18 道题有候选路径，10 道至少有一条路径的末端包含原生参考字面。逐条从两种召回的实际候选区间和模型输入检查完整路径引文。该指标核对给定路径的原句是否可见，判断语义时还需核对每一跳是否回答问题。

| 原句齐全的题数 | 融合完成 | 交给组装 | 最终入模 |
| --- | ---: | ---: | ---: |
| 冻结 Advanced 宽召回 | 10 | 10 | 0 |
| 归档紧凑复序 | 10 | 2 | 2 |

宽召回的 10 道从组装候选到交付失去完整性，最终仅 2 道仍保留至少一跳。紧凑复序在片段筛选阶段失去 8 条完整链，10 道最终都有至少一跳的精确引文。归因仅覆盖可定位的候选路径，不将另外 10 道判成原始历史无证据。

同一候选池用两种方式重新选路。整条方案一次判断完整边序列。逐跳方案每次只展示已选前缀和当前可达边，可以结束或弃权。两臂轮换先行，选中路径时向原生答题模型交付相同格式的事实；弃权保持原 Advanced 同题入模及原生作答。参考答案只用于事后归因和评分。

| 20/20 对共同有效，无无效题 | 答对 | 相对整条选择胜／平／负 |
| --- | ---: | --- |
| 整条选择 | 1/20 | — |
| 逐跳选择 | 0/20 | 0／19／1 |
| 冻结 Advanced | 0/20 | 0／19／1 |
| 归档紧凑复序 | 1/20 | 1／18／1 |
| 原生 BM25 | 1/20 | 1／18／1 |
| 同题原生 agentmemory | 0/20 | 0／19／1 |

整条和逐跳分别选择了 **8／3** 条路径，选中末端包含参考字面的题为 **2／0**。在 10 道存在此类路径的题中，两臂分别 **4／8** 道弃权。两臂的选择等待 P50/P95/P99 为 **0.98／1.15／91.73 秒**和 **1.52／2.98／3.32 秒**，各 20 条记录。整条一条长尾包含传输失败后的重试。60 次选路尝试、8 次新原生作答，**67/68** 份成功响应全部核验，总墙钟 **95.60 秒**。独立重建请求、收件和原生判分。冻结图查询和 SDK 端到端在线时延、首 Token 未在此轮重测。逐跳的正确数和额外等待均未支持调整默认装配。最终留出封存。

**事后固定路径的答题诊断。** 人工逐条检查十条末端字面匹配的路径，排除了一条将关联宗教的创立者当作院校创立者、且终点是城市而问题要求国家的路径。对余下九条固定路径，分别交付结构化断言和同一版本的带编号原句。原句逐条在官方输入中唯一定位，保持原生 10 Token、答题提示和判分，**9/9** 对有效，结构化断言和原句均 **8/9**，逐题相同。18 次答题收件全部复核，墙钟 **3.38 秒**。九条路径经事后参照答案筛选，数字只反映固定路径下的答题表现。首次回查误取了包含该关系的整段，已单独保留回执；本段表述只使用精确原句复跑。精确复跑的 `proof-exact/proof-plan.json` SHA-256 为 `015b810b359654d3289b9f97e17325b58d0ba80719fa9d78362dc8e489c97ac9`，`proof-exact/proof-independent.json` 为 `2cdd2df08e7c4eb9c8d79c0ff151d9f0f085be0f419431b58cb0e0348323eeec`。

24 的 `$HOME/best-memory-eval/receipts/fact-route-prefix-native-Tb2tDLOa/` 包含 `run.sh audit`、原生回执和逐跳引文审计。清单 `plan.json` SHA-256 为 `58918ec14c0126a8b9e0e9fca45d52b2069b991b4c48b04c0350390e2b9f3023`，`independent.json` 为 `776b8f9b510c0f0e8694e9c1543315e21a32abacf46ace3ca03203bbb73b64cc`，`source-stage-audit.json` 为 `3aa78da8a2b02d7bb295de3894135385dfc66116b5885f6d29ae661aff6f57a4`。

#### 一次规划核验主路径与备选路径

在 `fact.question` 增加可选 `max_plans`，由同一模型调用提出主计划及备选。`fact.path.recall` 在同一请求时限内逐项读取。无可用证据的备选跳过，有多个结论时回到普通召回。只有完整可读且能放入预算的链参与组交付。跨空间、白名单和撤回继续用核心核验。默认仍为一个计划。[SDK 和 HTTP 配置](../docs/guides/evolution.md#在-sdk-与-http-召回中启用事实路径)

24 使用完全相同的冻结图、查询对应谓词表、Qwen 27B、预算和原生评分。两臂唯一的 SDK 配置差别为 `max_plans=1` 与 `max_plans=3`。先使用 `c6e6bbdf` 的列表形式运行 FactCon 262K 多跳公开开发面板。**19/20** 次返回空列表，另一次只有一个计划也未能交付。多计划 **0/20**，单计划 **2/20**。`eaf6cecb` 恢复独立的主计划字段，再用不同响应结构复跑同一批冻结题。两轮回执独立保留。

| 正式 SDK 路径的开发配对 | 共同有效 | 单计划 | 主计划和备选 | 同题归档 |
| --- | ---: | ---: | ---: | --- |
| FactCon 262K 多跳 | 20/20 | 2/20 | 1/20 | Advanced 0/20，紧凑复序 1/20，原生 agentmemory 0/20 |
| EventQA Full | 4/4 | 3/4 | 3/4 | Advanced 3/4，紧凑复序 3/4，原生 BM25 3/4 |

FactCon 有 **3/20** 次产生多于一条通过语法及主体核验的计划，完整链从 **3/20→2/20**，只有一道实际入模改变，**0 胜、19 平、1 负**。相对 Advanced 和 agentmemory 各多答对一题。两臂各 **20** 次规划，新增 **3** 次原生作答，墙钟 **27.67 秒**。规划与事实读取分支的 P50/P95/P99 为 **499／904／1,231 毫秒**和 **790／1,444／1,895 毫秒**。回退使用归档的同题 Advanced 输入，未重新计量普通召回及首 Token。这组仍是一份已接触历史的开发对照。

EventQA 使用不同任务的一份已接触完整历史，两个版本均未交付路径，**8** 次真实规划响应经复核，回退逐字复用 Advanced 的同题正文和判分。未新增作答。修正后的两个任务共重开事实库并用留存的实际规划响应复播 **48/48** 个 SDK 请求。结果继续支持将多计划保持选配。

24 的 **378** 项 SDK／HTTP、**144** 项评估契约和定向 Ruff 通过。真实 HTTP 回环用固定规划响应验证同一次调用提出两条计划、首选不可达时按组交付另一条完整路径、两个结论冲突时回退、引用白名单收窄及空间越权拒绝。HTTP 与 SDK 的两跳证据逐项一致。最初回环脚本误用了空间筛选字段，改用 HTTP 契约的 `spaces` 后复验为 403。

初轮 24 目录 `$B/receipts/fact-alternative-plans-native-C4q6SiS1/` 的 `independent.json` SHA-256 为 `4a36091a6e64f030cb0879487e868a82fbd1b58e62581d7d07b8b9272274dfac`。修正后的目录 `$B/receipts/fact-primary-alternatives-native-8LJlNwqu/` 中，FactCon 的 `independent.json` 为 `01c93167c768e432057cc7b05cf2052da5e5ae56013308c1dc9a745f3e35ab00`，`eventqa-transfer/independent.json` 为 `715e173ce7a53f9087e057fc06ae1c4676c347baaa613fb7eccdd0b5f8c3d022`，`http-verified.json` 为 `5fdda136ff73943c06f2b9b0c8fb0e402d76b72933917ca183bfec196c80f812`。每个原生运行目录可执行 `bash run.sh audit` 离线复算。最终留出继续封存。

#### 对整条已核验的事实路径重排

24 复用 FactCon 262K 多跳一份已接触的 **100** 题公开开发历史，以及同一批经事实读取、版本和来源策略核验的有界路径。共享 alime 收到题面和每条路径按遍历顺序排列的完整编号原句。只要有候选，就交付打分最高的一条路径，同分沿用冻结候选顺序。没有候选时沿用末端续查的同题交付。归档 Qwen 选路使用结构化关系和方向，可返回零而回退。两臂向答题模型交付同样格式的结构化断言组，使用同一 Qwen 27B、原生提示与判分、温度 0、关闭思考、**10 Token** 输出上限和 **48,000 字符／160 条**记忆预算。只在完整作答请求一致时复用回执。题型、参考答案和之前的判分均不参与重排。

| 同题对照 | 对照正确／有效 | 整链重排正确／有效 | 整链重排胜／平／负 | 净差（百分点） |
| --- | ---: | ---: | ---: | ---: |
| 归档 Qwen 选路 | 21/100 | 28/100 | 18／71／11 | +7.00 |
| 末端续查 | 18/100 | 28/100 | 22／66／12 | +10.00 |
| 原结构化路径 | 14/100 | 28/100 | 23／68／9 | +14.00 |
| 归档紧凑原文召回 | 2/100 | 28/100 | 28／70／2 | +26.00 |
| 同题原生 agentmemory | 2/100 | 28/100 | 28／70／2 | +26.00 |

两臂选自同 **2,091** 条合规路径，覆盖 **93/100** 道有候选的题。alime 交付 **93** 条路径，Qwen 交付 **49** 条。Qwen 已选路的 **49** 道中，两臂各 **18/49**，**8 胜、33 平、8 负**。净增来自 Qwen 回退的请求。事后字面复算中，**53** 道有候选末端可按原生评分计正确，alime 选中其中 **13** 道，Qwen **19** 道。总体答对数的增加与末端字面命中数的变化方向相反。两种选路使用不同输入表示和拒答规则，整轮差异只支持比较这两个组合。相对 Qwen 的配对精确检验为 **p=0.265**。

首轮从官方分块找回 **1,285** 条精确原句。另有一条的编号在前一分块末尾、正文在下一分块开头。首轮在 **3** 道题排除了依赖该句的 **27** 条路径，**100/100** 对有效，得分 **29/100**。随后在相邻分块和冻结的原始全文中同时核对这句，恢复全部候选，只重排受影响的 **3** 题，**2** 题原生重答，得分修正为 **28/100**。同题离线复判与实际运行汇总逐字一致。

最终汇总核验 **93** 次共享重排收件和 **80** 次有效新增作答，作答另有一次失败后重试。重排等待 P50／P95／P99 为 **119.52／352.01／368.02 毫秒**，Qwen 作答为 **922.09／1,258.06／46,997.11 毫秒**，含准入及传输重试。首轮作答墙钟 **56.54 秒**，边界补测 **0.94 秒**，均为批量作答阶段。候选图和事实形成来自冻结回执，未测 SDK／HTTP 完整在线召回或首 Token。

24 首轮原件为 `$B/receipts/fact-path-alime-native-8jvFEgyU/`。完整候选配对在 `$B/receipts/fact-path-alime-adjacent-4O5ePpFv/`，`plan.json` SHA-256 为 `837348f998f140b8042a56186659ad020685024b40550a3d152e38820ed69730`，`audit.json` 为 `83baac483574b3baf33a00b72fe96aa9560758cd8eee41e6dd45f8799e346623`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/fact-path-alime-adjacent-4O5ePpFv"
bash "$D/run.sh" "$B" "$D" audit
cmp "$D/native.json" "$D/audit.json"
```

按两种实际运行状态重组已有回执。保留 Qwen 已选路径、只在 Qwen 回退时采用 alime 为 **28/100**，相对原 Qwen 选路 **10 胜、87 平、3 负**。保留末端续查已有路径、只在其回退且存在候选时用 alime，此分支覆盖 **61/100** 道，重组得分 **34/100**，相对末端续查 **18 胜、80 平、2 负**。这两个数来自同一已接触历史的事后重组，尚无该组合的独立原生执行结果。`guard-attribution.json` 的 SHA-256 为 `a07c0be84596b149bb7ae1b44201e065cc5a95edbadc344a902026bd4343bc08`。

另一份已接触且按上一轮记录排除了题目重叠的 **64K** 历史，沿用原先冻结的 **10** 道题。保留已有完整路径的 **3** 道，在原回退的 **7** 道中共有 **6** 道用同一个 alime 装配重排整链。逐条从已核验的证据区间恢复所在的完整原句，并与该历史原文字面核对。**10/10** 对有效，整链重排 **2/10**、归档 Qwen 选路和末端续查各 **1/10**，均为 **1 胜、9 平、0 负**。该轮核验 **6** 次重排收件、真实新增作答 **4** 次，小样重排等待 P95 **310.84 毫秒**。尚缺该历史的同题原生 agentmemory 对照。

64K 原件为 `$B/receipts/fact-path-alime-64k-Vrukt0VJ/`。`plan.json` SHA-256 为 `e26dd8d4ce91ea9f149a878f449455ff580ab8855b0c693f75398ee8cc7eacd1`，`audit.json` 和 `run.json` 均为 `ed1c474d411d35d77b0d7e9e718b312eb703403e46f37e9022a8c5dc563abf9a`。在 24 执行上面的审计命令，将 `D` 改为该目录，最后比较 `run.json` 与 `audit.json`。这一证据支持扩大回退场景的对照。Advanced 默认配置继续沿用，最终留出保持封存。

#### SDK 中的整链重排回退和跨任务复验

`7fae96be` 新增可选的 `fact.path.rank_fallback`，接收宿主从题面和已形成的索引产生的路径提案。仅当主路径没有可执行计划时尝试。采用同一个读取器核验版本、空间、条件和全部依赖，遇到一个提案有多条不同结论时跳过该提案。共享重排服务接收获准的精确引文或事实，最终由 SDK 原子交付完整、有预算的事实组。`0af35a16` 在评分后再次执行所选路径，撤回、异步发布的勘误或冲突可以使旧结果失效。请求限时沿用主路径剩余时间。[接入方式](../docs/guides/evolution.md#仅在主计划没有路径时重排整链)

| 24 原生公开开发对照 | 共同有效 | 事实链回退 | 同题原交付 | 胜／平／负 | 差值 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 64K 多跳 | 10/10 | 1/10 | 末端续查 1/10 | 0／10／0 | 0.00 个百分点 |
| EventQA Full | 4/4 | 0/4 | 归档 Advanced 3/4，BM25 3/4 | 0／1／3 | −75.00 个百分点 |

两任务均重放实际收到的同题规划模型响应，开启候选臂的真实 alime 服务并核验收件。原生输出限制分别为 **10、40 Token**，使用各自官方评分。FactCon 实际重排及改变上下文 **5** 题，EventQA **4** 题。首个 SDK 版本实际新增作答分别 **5** 和 **4** 次。重新读取纠正后的 SDK，候选和最终入模逐字对齐，按完全一致的请求复用已核验原生回答。

FactCon 的早期独立重排探针在同题为 **2/10**。核对多答对的那一道，之前正确的路径仍可回读，但同一主体和谓词组合有 **2** 个不同末端。完整提案被 SDK 跳过，获选的另一条链保留了相同的前两跳，末端不同。后续工作应提升链的语义充分性，同时保留当前冲突约束。诊断回执位于 `$B/receipts/fact-ranked-fallback-sdk-ZY4M4ZG9/index-eligibility-diagnosis.json`，SHA-256 为 `4a5c17cd4095b43695f285016e4a0d95453d2f22d3109c75ba704166dfb6fa95`。

EventQA 中，四个请求的完整普通召回上下文 **42,592–44,974 字符**被 **63–238 字符**的事实链替换，链包含 **1–3** 条断言。其中三题丢失原生得分。路径本身可核验，但替换后的证据不足以支持原作答。该结果阻止将整链替换作为通用默认。下一轮先按完整原始交付量化链作为补充的价值，再在其他历史冻结复验。

更正后的 FactCon SDK 召回 P50／P95／P99 从 **261.41／356.92／356.92 毫秒**变为 **220.27／380.82／380.82 毫秒**。重排阶段 P95 **67.71 毫秒**。EventQA 候选事实分支 P95 **334.94 毫秒**。EventQA 的基准复用归档普通召回正文，计时仅覆盖本轮事实分支，完整在线规划与原召回时延未在该臂重测。两组都复用了规划回执，仍需量取真实规划的在线尾延迟和首 Token。本轮是已接触的开发历史，64K 尚缺同题原生 agentmemory，最终留出保持封存。

24 的 **379** 项 SDK／HTTP、**144** 项评估契约和定向 Ruff 通过。真实 HTTP 回环检查了精确引文、SDK 和 HTTP 整组结果一致、已命中路径跳过重排、空白名单、缩小白名单、错空间 **403**、评分时撤回回到普通召回。同步回归覆盖在模型调用期间发布更正，旧事实版本仍活跃时必须重新执行其事实解析。

最终 24 原件目录 `$B/receipts/fact-ranked-fallback-current-OMWfpbDs/`。FactCon `sdk-plan.json` SHA-256 `8ec26af6124868a7a485902fccabcca73b6de133f842c527c45696af91c094c9`，`audit.json` 为 `d361fac0a580b55c99d95fa8ca624e6d0a5c5fca0c06ef32dc9d93b70bf891d0`。EventQA 在子目录 `eventqa/`，`plan.json` 为 `1429cfabe362308e782c56237d7004c49a8fa088de8005d8bcec49960b883c6f`，`audit.json` 为 `bd640b0ad873f6df7a32eec7b9bccc59a987513d3220454590d16bac6e0b9785`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/fact-ranked-fallback-current-OMWfpbDs"
bash "$D/run.sh" audit
cmp "$D/native.json" "$D/audit.json"
```

#### 保留普通召回时补充已核验的事实链

在 24 冻结 **114** 道已接触的公开开发题。FactCon 64K 和 EventQA 复用正式 SDK 已核验的路径。FactCon 262K 复用研究版冻结排序，只在末端续查没有完整路径的请求里尝试补充，**32** 道已有路径保持交付。三项都用原生作答与评分，沿用同一 Qwen 27B、关闭思考、温度 0、**48,000 字符／160 条**。FactCon 和 EventQA 分别保留官方 **10／40 Token** 输出上限。

严格补充保留全部已交付证据和顺序，只追加缺失的精确版本。尾部交换在条数或字符不足时只移除放入整链所需的最短原交付尾部，移除条数以该链长度为上限。只删尾部对照重用相同的移除清单。所有候选及变体在读取新判分前冻结。路径精确版本在普通召回已出现时继续使用原条目。

| 面板 | 共同有效 | 原交付 | 整链替换 | 严格补充 | 尾部交换 | 只删尾部 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FactCon 64K 多跳 | 10/10 | 1/10 | 1/10 | 1/10 | 1/10 | 2/10 |
| EventQA Full | 4/4 | 3/4 | 0/4 | 3/4 | 3/4 | 3/4 |
| FactCon 262K 多跳 | 100/100 | 18/100 | 34/100 | 18/100 | 22/100 | 18/100 |

EventQA 的 **4** 道题可保留全部原文并追加，共 **7** 条次新增证据，原生判分与原交付逐题相同。同题归档 BM25 **3/4**。FactCon 64K 的 **5** 道可用路径中，**2** 道的整链已在原交付，剩余 **3** 道达到条数上限，严格补充未修改任何请求。尾部交换替换 **6** 条，逐题同分。只删尾部在其中一道多答对，相对尾部交换 **1 胜、9 平、0 负**。该历史的同题原生竞品仍待验证。

FactCon 262K 的 **61** 次路径恢复中，**10** 次整链已交付，另 **51** 次原交付达到条数上限。尾部交换共移除与补入各 **91** 条，相对原交付和只删尾部均 **4 胜、96 平、0 负**，精确 McNemar **p=0.125**。整链替换 **34/100** 复用上轮按原续查是否交付完整路径重组的回执，相对原交付 **18 胜、80 平、2 负**。同题归档原生 agentmemory **2/100**。该面板属于已接触历史的开发诊断。

初轮 **112** 次新增原生回答均收到可核验结果，含一次重试共 **113** 次尝试。现有入模消息完全一致时复用原生回执。事实形成、召回与选路从冻结回执读取，实测作答批次墙钟 **63.72 秒**，不计作 SDK 在线召回延迟。

事后核对 **51** 道尾部交换题的实际新增事实，**11** 道加入了原来没有的参考字面值，其中 **3** 道由错转对。另一个新增正确的请求原交付已经有参考字面值。64K 的 **3** 道实际交换没有加入参考字面值。这里的字面检查用于解释复判差异，全部发生在冻结候选和取得原生回答之后。

随后按同一批交换结果固定证据版本、正文、条数和总字符数。候选只把整链移动到普通召回中最早的同版本锚点处，其他正文保持相对顺序。262K 改变 **55** 道顺序，**100/100** 对有效，合计 **23/100**，相对尾部交换 **2 胜、97 平、1 负**，相对原交付 **6 胜、93 平、1 负**。64K 改变 **4** 道，两臂仍 **1/10** 且逐题同分。EventQA 没有同版本锚点，四题交付逐字一致，均 **3/4**。顺序消融核验 **59** 次新增原生回答，60 次尝试，批次墙钟 **73.68 秒**。现有证据不足以将相邻复序或尾部交换晋升为 Advanced 默认，下一步在冻结的其他开发历史验证交换效益和实际线上交付。正式留出保持封存。

24 原件位于 `$B/receipts/fact-path-append-native-t8Q5nkRS/`，`plan.json` SHA-256 为 `fb837c4f2bedb4afe6339e767b87b1dfc9150a637e132bdeb1714eb5fc177de6`，`audit.json` 为 `45d307711401d88345fce740d199ec2508a67a2cf1168dd0af6235355d433d99`，`exchange-attribution.json` 为 `315256f7dd92a58de4d8a2b1510693dc29480b274eea1ee3d70e62093c89d71e`。顺序消融的 `adjacent/plan.json` SHA-256 为 `3c14e16dc66e843e949c0e0e24c420d0d92a4bf3cdde1f8e5e9683d9563b4e40`，`adjacent/audit.json` 为 `7acbfd90f38602bc7c01185ac70684db61aefec7e042e53da058cf7d071bffae`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/fact-path-append-native-t8Q5nkRS"
bash "$D/run.sh" audit
cmp "$D/run.json" "$D/audit.json"
bash "$D/adjacent.sh" audit
cmp "$D/adjacent/group.json" "$D/adjacent/audit.json"
bash "$D/attribution.sh" audit
```

#### 通过 SDK 复验事实链补充

`2c55100e` 为 `fact.path.rank_fallback` 增加显式补充模式。余量足够时保留全部普通召回，条数或字符不足时在配置范围内尝试最短可移除尾部。移除操作不得切开原有交付组。候选以独立证据会话核验，普通证据与候选最后合用同一活跃版本检查。模型评分后的撤回、勘误、超时和空白名单回到原召回。[装配与追踪](../docs/guides/evolution.md#在普通召回后补充事实链)

同一可选模式在三项先前冻结公开开发历史上通过 SDK 实际重新回读、评分、核验和组装，统一设置最多交换 **4** 条，实际仍受事实链长度和完整组限制。64K 使用现行事实路径与词法召回，重放其真实规划响应。262K 将原有 **32** 道完整路径或续查交付以精确版本回放给同一个 SDK delegate，其他 **68** 道用同一 SDK 回读普通证据与冻结的语义候选。EventQA 通过 SDK 回读归档原交付的来源和区间。两组回放 delegate 的耗时不含初始向量检索或生成规划。原生作答采用同一 Qwen 27B、同一官方预算和评分，只有完整请求逐字一致时复用已有作答。

| 公开开发历史 | 共同有效 | 原交付 | SDK 补充 | 冻结尾部交换 | SDK 胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 262K 多跳 | 100/100 | 18/100 | 19/100 | 22/100 | 2／97／1 |
| FactCon 64K 多跳 | 10/10 | 1/10 | 1/10 | 1/10 | 0／10／0 |
| EventQA Full | 4/4 | 3/4 | 3/4 | 3/4 | 0／4／0 |

262K 的证据补充实际发生在 **52** 道题，补入、移除各 **94** 条，接收 **61** 次重排和 **30** 次真实新增答题响应。与冻结尾部交换逐字一致的输入为 **68/100**。64K **3/10** 道补入、移除各 **6** 条，**10/10** 复现上轮输入。EventQA **4/4** 道保留全部原始文档，共追加 **7** 条事实；同题 BM25 仍为 **3/4**。64K 尚缺同题原生竞品回执。

同题归档原生 agentmemory **2/100**，SDK 补充相对该对照 **19 胜、79 平、2 负**。在与冻结交换判分不一致的 **5** 道题中，SDK **1 胜、4 负**。其中冻结交换独胜的 **3** 道，归档路径仍可授权回读，但同一提案的不同断言组分别有 **4、3、3** 条，按当前规则跳过整项提案。另一道的归档路径可唯一读出，最终交付使用了不同路径。先验证如何用查询已给出的约束区分候选路径，再考虑变化默认策略。该归因在执行和判分冻结后进行，`262k/attribution.json` SHA-256 为 `52774b26ddbdf6f17d96fa733a3447c090511127eddde56728ff912e5b6407a5`。

| 计时范围 | 原交付 P50／P95／P99 毫秒 | 补充 P50／P95／P99 毫秒 |
| --- | ---: | ---: |
| FactCon 262K 归档候选的 SDK 回读分支 | 31.65／44.43／48.23 | 154.94／344.13／405.87 |
| FactCon 64K SDK 召回和重放规划 | 272.09／409.84／409.84 | 321.83／536.26／536.26 |
| EventQA 归档候选的 SDK 回读分支 | 1.12／1.87／1.87 | 262.76／344.50／344.50 |

24 的 **380** 项 SDK／HTTP、**144** 项评估契约和 Ruff 通过。真实 HTTP 回环比较 SDK 与 HTTP 证据，覆盖只交换最短尾部、条数不足时保住原交付、白名单收窄、错空间 **403** 及重排后撤回。SDK 回归覆盖独立勘误、尾部原组完整与已入模的事实去重。本配置继续显式选配，正式留出封存。

24 原件从 `$B/receipts/fact-path-supplement-sdk-FHFZhN9B/` 进入。FactCon 64K 的 `audit.json` SHA-256 为 `1bcd995c2ff32495f22a772d3d7bff9e7af4faef64029f639940b137bb2f04b4`，EventQA `eventqa/audit.json` 为 `329ed2ad627bbb95dcbf5a4e3396ce4251d5e5097cde9eb9eea943b1ef7c0696`，262K `262k/audit.json` 为 `c3aede3b778c1eb2a51638a60934dd02cb1b36e0b1193498f8b0f67f788e6054`。真实 HTTP 的 `http-verified.json` 为 `0085c32ac5aacce4c6bcefe69ef3748c76f00e8cc4ed65354e51612af31561ba`。

#### 跨来源路径与普通召回有重合时保持整组

在已形成事实的三份 EventQA 开发历史中，逐库比对 **11,496** 条事实的字符串值和主体，找到 **1,364** 条能在不同原文版本引用间按原样字面连接的上游事实。字面相同只产生候选，主体可能是代词或通用称呼。SDK 仍按原计划的有向谓词、结论一致性、时间、适用条件、读取范围和来源复核判断是否可交付。

`7578b84b` 修复普通召回已交付路径中一跳时的尾部追加。若能在允许交换的尾部内移除重合项，按原路径次序一起交付两个事实。若重合位于受保护的前缀，维持普通交付。已经完整出现于普通召回的路径沿用普通结果。尾部交换继续遵守原有组边界、条数和字符预算。24 上旧实现在重合用例丢失分组标记，新实现通过 **401** 项 SDK／HTTP 测试和 **151** 项评估契约。

从该版形成库冻结原有 **5** 道 EventQA 开发题，在同一 SDK 读范围用原始问题构造候选，宿主仅以可见文本和事实索引提出两跳。实际 alime 收件按请求摘要在两版复用，两个版本每题选中同一路径，每条路径的两个事实均引用不同原文版本。普通入模 **5/5** 逐字重建。旧实现有 **1/5** 道把缺失的一跳追加到尾部，与已有一跳分离且没有分组标记；新版保留这五道的原入模。其余四道在普通召回中已各有两跳。回放统计反映候选及交付，未新增形成或普通召回模型调用。

使用同一实际归档路径做对照探针。当重合的一跳在可交换的尾部时，新版把两跳依顺序作为同一组交付，旧版的两跳未成组。重合项在不可交换的首位，或任一跳经过引用名单排除时，新版回到普通交付。两个精确原文区间均能回读。证据目录为 `$HOME/best-memory-eval/receipts/atomic-fact-path-dk7auGzF`。逐题复核 `verified-replay.json` SHA-256 为 `c924d5f3ef64403abc6ae0c287d012263332a08905e8825f47ab22e7519a8b4f`，新 SDK 的 `checkout-archived-scope-probe.json` 为 `02062796f563a2d7b4d16fe7bed60aa980e06fcee522a12ddef968307b315054`。[组装配置](../docs/guides/evolution.md#在普通召回后补充事实链)

真实回环 HTTP 交付普通项和完整的两跳，两条事实都携带相同的顺序分组。跨租户和显式空范围均返回空。回执 `http-atomic-path.json` SHA-256 为 `c5483a35cdf5c7f91966bd8745231b6aca984007e43cf2883bea403c645eb86a`。

**原生答题复判。** 两版共 **5/5** 题有效，均为 **4/5**，逐题持平。四道两版入模相同，五道新版均逐字匹配前一轮已核验、返回模型身份一致的事实臂作答。旧版唯一改变入模的一题使用相同 Qwen、原生 40 Token 上限及判分重新作答，两版均答对。旧 BM25 **3/5** 单列。真实辅助模型给同一批候选提供 **5** 个重排收件、**80** 个分数，两版共享这些逐输入核验的分数。新答题等待 **125.85 秒**，包含共享准入，仅有一次实际生成，首 Token 未测。独立原生复判与首次结算逐字一致，`independent.json` SHA-256 为 `af40f90aaa4ff9fa6cb3e185883a62008dc7d0a93da7f39c4bcfc54f9ae5458d`。这一轮闭合了成组交付的契约缺口，跨任务答题收益仍待验证。

#### 交付时复核并发更正

`f29590af` 让经过主规划、续查或重排直接选中的事实路径在交付前再次使用当前事实解析。请求空间、可见引用、业务时间及适用条件沿用第一次选路。新发布的勘误即使使用不同记忆 ID，且被更正的事实仍有可回读的物理版本，也会使旧整组弃权。复核继承原路径时限。已经暂存的直接路径在失败时返回空证据，尾部补充失败时保留普通交付。

24 在三份公开 EventQA 历史上重放前一轮原生 **5/5** 道。与上一提交逐题核对原查询、选中版本、alime 收件、证据顺序和完整答题请求，五道全部一致。按同一次真实模型收件及判分复用，两版均 **4/5**、逐题持平，旧 BM25 **3/5** 单列。此次零新增生成调用。全部为已接触的公开开发历史。

保持同一条归档路径及 SQLite 正文库，在两份隔离副本上通过真实回环 HTTP 写入受控更正。每臂先发 **12** 次稳定请求，再在旧路径暂存完成、接收响应之前提交独立更正。旧版仍交付两跳，新版交付 **0** 条，随后两版的下一次请求均整组交付更正后的两跳。两臂的旧事实物理版本仍当前可读。不含每臂第一次请求的 **11** 次稳定回环，P50／P95／P99 为 **5.94／7.65／7.65→8.56／9.53／9.53 毫秒**，只反映本机 HTTP、SQLite 和受控规划。每臂 **14** 次规划由本地固定接入提供，首 Token 和生产网关时延未测。

24 上新回归在旧代码复现失败，在新代码通过。**402** 项 SDK／HTTP 和 **151** 项评估契约通过。原件 `$HOME/best-memory-eval/receipts/path-publication-4Su7NTSW`。回放 `checkout-deliveries.json` 的 SHA-256 为 `751bd0b972af40685b3d24f46e7db67367a949d5d7c908734ea1e9ac5c01724c`，真实 HTTP `live-legacy.json` 和 `live-candidate.json` 分别为 `cf5618502ecaef1935ad57599d21406d80aae7b4763063a8812162ca6274f77b` 和 `7f55581e8b6a031db8bcaf31f33adc1b798ef502b8f54561e29ab0b942b66cb2`。事实路径继续显式选配。跨来源事件形成候选需保留各跳原文版本和条件，并通过同一更正校验才适合交付。

#### 在后台预组织跨来源路径

`2eca1846` 提供可选 `fact.path.index`，用同空间事实中的主体和值建立正向两跳候选。两端分别绑定有效的事实版本和不同的原文版本。索引存候选谓词、匹配键和依据引用。在线 `FactReader` 按请求范围重新处理当前事实、条件、更正、歧义和来源约束。`039bc007` 按完整主体切词序列查找并压缩引用，`2086513b` 将版本解码移到实际入围的候选组。[接入与调度](../docs/guides/evolution.md#在后台预建跨来源事实路径)

24 对三份已接触的 EventQA 开发历史原样重建索引。共读取 **11,496** 条事实，写入 **61,291** 组跨来源支撑关系。三个索引合计由 **90.45 MB** 降至 **43.91 MB**，最后版每份完整构建耗时 **0.72–1.28 秒**。索引查询单次冻结回放由 **292–559 毫秒** 降到 **50–79 毫秒**，该样本仅五道。LongMemEval-S 十份已有形成库共 **45** 条事实，候选索引触发 **0/10**，因此只用于确认覆盖限制，未获得下游答题对照。

五道 EventQA 同时保留按需提案、初版索引、完整主体匹配版和按排名解码版。索引最初与按需方案选中的精确路径在 **4/5** 道不同，三个索引版本彼此选择一致。实际 alime 分别收到按需提案五批和索引五批，后续索引变体按实际请求摘要复用收件。五道的最终答题请求在四臂逐字一致。原生依赖环境重新校验请求和原来的实际 Qwen 收件，再独立复判，各臂均 **4/5**，同题旧 BM25 **3/5** 单列。此轮零新增答题调用。

24 在同一进程中对这五道各交替重复 **12** 次，计 **60** 对召回。双臂使用已核验的对应 alime 分数，隔离辅助网关等待。按需与最终索引的召回 P50／P95／P99 为 **146.62／207.68／268.28** 与 **152.49／220.26／285.16 毫秒**。在已接触历史中的答题和在线延迟均未显示收益。索引继续选配，独立留出封存。

真实回环 HTTP 与 SDK **3/3** 次证据逐项一致，覆盖手动构建、进程重开、独立更正无需等索引重建。测试也验证撤回和空白名单。未授权的处理器请求返回 **403**，跨租户和显式空范围均返回空。**403** 项 SDK／HTTP、**151** 项评估契约通过。

24 原件位于 `$HOME/best-memory-eval/receipts/indexed-fact-path-Seqm0IEC`。`native-verified.json` 的 SHA-256 为 `bea6a50c69187b1e0d2ecfee3a325234fee5f5a62bea7c8b2c39cdb6195797ea`，`paired-latency.json` 为 `b0e3dec1e9f47285bea26f332f15afda6fb57032781e335dbf91c2bd7f0c851e`，`longmem-index-inventory.json` 为 `ae5ae81a55038fa6fc2732d9d385171202f9da9f6e8c178701048824efadf577`，`http-index.json` 为 `58e97e14175a50cc74d5624be057ee0e53ae2ab78e3f5d660ec309b0d2a6469e`。

#### 核对题面约束并比较歧义处理

24 对已接触公开历史中的冻结选路执行实际 `FactReader` 回读。FactCon 262K 的 **61** 个已选提案中，**13** 个有多组不同结论。64K 的 **6** 个已选提案全部有多组结论。逐个比较问题中确实出现的非起点实体和路径的各跳到达值，**19** 个歧义提案里没有一例能由这项可见信号唯一选出分支。262K 的 **13/13** 个歧义提案有共享前缀，64K 为 **3/6**。保留当前事实冲突和勘误规则。

先用原生作答比较只补共享前缀、补入所有获准分支和原 SDK 补充。附带新证据时以冻结的普通召回为基础，在原预算内交换允许的最短尾部。无法完整补入或原交付已覆盖时沿用 SDK 结果。方案固定后才读取判分。262K 两种变体各改变 **6** 道题，均为 **20/100**，原 SDK **19/100**。共享前缀 **2 胜、97 平、1 负**，全部分支 **1 胜、99 平、0 负**。64K 变化分别 **1** 和 **4** 道，两臂及原 SDK 均 **1/10**。EventQA 原生归档对照 **3/4**，该次前缀与分支消融未应用于 EventQA。新增 **17** 次原生回答均可核验，运行墙钟 **22.94 秒**。

`00ccd56e` 增加显式弃权策略。它让完整可评分的歧义证据组与独立成立的路径一起排名。若歧义组得分最高或与最高分同分，保留普通召回。组内任何不可用于模型的来源或评分输入长度超限都会使该组跳过。最终交付继续使用原来的事实冲突和权限检查。[配置和追踪](../docs/guides/evolution.md#让高相关的歧义提案触发弃权)

| 24 公开开发历史 | 共同有效 | 原交付 | SDK 补充 | 补充加歧义弃权 | 对原 SDK 胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 262K 多跳 | 100/100 | 18/100 | 19/100 | 21/100 | 2／98／0 |
| FactCon 64K 多跳 | 10/10 | 1/10 | 1/10 | 1/10 | 0／10／0 |
| EventQA Full | 4/4 | 3/4 | 3/4 | 3/4 | 0／4／0 |

262K 实际弃权 **8** 次，**9** 次最终入模与原 SDK 有差异，核验 **61** 次重排收件。64K 实际弃权 **4** 次，**2** 次此前补充的路径恢复为原交付。EventQA 四题与原 SDK 的输入逐字一致，BM25 同为 **3/4**。262K 的同题归档原生 agentmemory 为 **2/100**，64K 该面板仍缺同题原生竞品。新 SDK 首次复验只需 **1** 次新增原生作答，其他结果均经完整请求摘要核对复用。

逐题复核两道由错转对的题。其中一道由歧义组胜出触发弃权，恢复普通召回。另一道未弃权，扩展重排候选后换了一条独立成立的路径。复跑重排时，后一道两侧共有的 13 条候选中最大分差约为 **0.00047**，首位随分数轻微变化而互换。当前证据只确认一道收益直接来自弃权。判分与重排明细位于同一运行的 `sdk/262k/flips.json` 和 `sdk/262k/rerank-input-diagnosis.json`。

262K 与 64K 的事实路径 SDK 分支 P95 分别为 **375.48 毫秒**和 **698.81 毫秒**；EventQA 为 **381.67 毫秒**。历史候选与规划状态来自回放，初始索引和答题服务耗时独立于这些计时。原封存留出未经使用，配对证据仍限于此前已接触历史。**381** 项 SDK／HTTP、**144** 项评估契约、真 HTTP 与定向 Ruff 均通过。HTTP 核验歧义同分时保留普通交付、白名单排除的分支未送评分、剩余唯一链可补充、错空间返回 **403**。保留显式选配状态。

24 原件位于 `$B/receipts/fact-path-constraints-SB2cA9vi/`。`diagnosis.json` SHA-256 为 `1db48ca70e48242ee20e39a46fb6477292a3c2bf767fbf002341c361ae664660`，前缀与分支的 `audit.json` 为 `980452959a9d9cce4f388ba31965544cc61e379540a3dede7495c4651bfbb0aa`。SDK 的 `sdk/262k/audit.json` SHA-256 为 `4b66b38e8312029c63252accd1610db03044f278aca265247fe671ab8a9ce830`，64K `sdk/audit.json` 为 `eb0b6697d4cb35c4d9d8c9121820f9e8b86028896b79d3b3886a91b8bd597ba7`，EventQA `sdk/eventqa/audit.json` 为 `f26c7d0aa2e2ca923fc40d1fe08f3585fc55a38c054d4495f33def7e14335daa`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/fact-path-constraints-SB2cA9vi"
bash "$D/run.sh" probe audit
for task in 64K 262k eventqa; do
  bash "$D/sdk/run.sh" "$task" audit
done
```


#### 让事实链沿用请求的适用条件

`6af36b37` 将事实读取的 `context` 传给实际核验各跳来源的会话。同一份条件既匹配事实的 `MemoryAtom.conditions`，也匹配派生事实从父记忆继承的 `recall.context`。此前带父条件的事实即使匹配请求，也会在读取时被遗漏。修复适用于 SDK 的直接事实查询、普通事实路径召回和重排回退。空间授权和白名单仍由证据会话核验。[接入说明](../docs/guides/evolution.md#按适用条件查询事实)

24 使用 SQLite、真实 HTTP 回环与相同的 Python SDK 调用配对。主路径及重排回退各交叉核对 **6/6** 项，两种入口的证据列表逐项一致。匹配请求中，主路径由普通召回恢复为两跳事实，重排回退恢复为普通召回加两跳事实。缺少属性、父条件不匹配、事实自身条件不匹配、白名单排除和原始来源撤回这五种情况继续保留普通召回。两条入口错空间请求均返回 **403**，只有满足条件的事实进入受控重排。382 项 SDK／HTTP、144 项评估契约及改动文件 Ruff 通过。

另回读 **114** 道已有公开开发题的 **1,131** 个冻结重排提案。FactCon 262K 为 **100** 题／**993** 个提案，64K 为 **10** 题／**82** 个提案，EventQA 为 **4** 题／**56** 个提案。三项共 **2,622** 条路径，精确版本、原文、出处、条件、生效时间与逐题路径顺序的摘要前后一致。回放使用空属性、无新模型调用。逐题摘要汇总 `frozen-verification.json` 的 SHA-256 为 `4bd7b7a4de9b6ff959445603304ca5fb1ec678cf9ada32fe5cfec1f47405f665`，可用 `bash replay.sh 262k` 等命令复现。

24 原件目录位于 `$HOME/best-memory-eval/receipts/fact-path-context-2iUQLnye/`。报告链接修复前后的 SQLite 存储、SDK／HTTP 回执和冻结读取结果。HTTP 对照存于 `native-before/http-context.json` 与 `native-after/http-context.json`，其 SHA-256 分别为 `fccb24b65b4440e8e0228cc2978ff6c8a221d8386cd0e88586e2f5ca3d9be0c9` 与 `39e9270359f829a90004ed24cd698cdb49a0decd41e7e7d4d9309d6a6ee35133`。回环使用受控规划和评分，结果只衡量证据交付。

## 从混合召回追加带引文的关系路径

24 重新核对两份已接触的 FactCon 多跳公开开发历史。两臂保留相同的混合检索交付、作答模型 Qwen 27B、原生 10 Token 输出上限、关闭思考及确定性评分。候选只在已形成的事实图上找到完整查询路径且能在预算内保留全部原交付时，追加路径上的逐字关系引文。路径查找用归档的模型规划和本地 E5 比较关系；按每轮控制组保存的配置核对。此装配属于研究对照，与当前官方 Advanced、统一 Conan 辅助模型和原生 agentmemory 对照分别报告。

| 已接触公开开发历史 | 共同有效 | 混合召回 | 加路径 | 胜／平／负 | 入模变化 |
| --- | ---: | ---: | ---: | --- | ---: |
| 32K 多跳 | 100/100 | 30/100 | 35/100 | 8／89／3 | 59 |
| 64K 多跳 | 100/100 | 27/100 | 26/100 | 3／93／4 | 60 |

64K 参考答案字面出现由 **43→47/100**，新增覆盖的四题中三题由错转对，一题判分不变。四道新增错误中三道在未追加的原交付已包含参考字面，另一道两侧都没有字面命中。32K 的字面覆盖为 **48→58/100**。同轮 64K BM25 基础线 **2/100**，原生强竞品同配置成绩待核验。64K 原生答题和复判共核查 **200** 份输入及 **200** 项结果，记录 **164** 次新答题尝试，矩阵中的 100 对全部有效，运行耗时 **206.575 秒**。完整在线召回、首 Token 和后台独立耗时另测。

另一次 64K 同证据位置对照将已经追加的同一块路径从末尾移动到开头。保持字面正文和其他顺序，**100/100** 对有效，末尾 **26/100**、前置 **25/100**，**0 胜、99 平、1 负**。32K 的答题收益未在 64K 复现。保持官方 Advanced 默认。两份历史已用于研究，后续独立验证按历史分组隔离这些输入及其派生题。

24 的 32K 独立审计为 `quoted-predicate-formation-i3GqLGrc/native-100-audit.json`，SHA-256 为 `e33a780948090994b6ff367be554473b00a5d2f2c759cc19d4dc02f1c347fb49`。64K 独立审计为 `quoted-predicate-public-64k-WMWrO2S6/native-audit.json`，SHA-256 为 `23bf7ae4a66c6ddf4820eaaff9aaa5828d8b96ee7a1c629b9330fee92a01d85e`。位置对照为 `factcon-64k-path-position-resume-zSreMQfb/audit.json`，SHA-256 为 `969278ef539154378230c119a5043793ca654479050dc831e04c24cc98fdc517`。在 24 执行以下命令可离线复算已核验的逐题回执，不读取未参与评估的题单。

```bash
B="$HOME/best-memory-eval"
python3 "$B/receipts/quoted-predicate-public-64k-WMWrO2S6/paired-recount-5gd87F51/recount.py"
```

复算输出 `recount.json` SHA-256 为 `fd557b55fca882365bb649f063f7e1d02140307bcdff15f98137b58173cda979`。原生评分原件保留在各自的运行目录。

### 只补原交付缺少的连续关系

在 24 复用上文两份已接触的公开开发历史。冻结原交付和候选路径后，逐条用路径原句匹配已经交付给模型的正文。只有路径以连续的可见引文开始，随后所有引文都缺失时才补入这段缺失后缀。其他请求沿用混合召回原交付。保留原证据、引文顺序、所用来源和原生 10 Token 输出限制，仍用同一 Qwen 27B、温度 0、关闭思考及确定性判分。判分标签未用于触发。两份历史各 100 题，规范化题面有 3 道重复，推断结论以这两份已接触历史为限。

| 公开开发历史 | 共同有效 | 混合召回 | 追加整条路径 | 只补缺失后缀 | 比混合召回胜／平／负 | 比整条路径胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 32K 多跳 | 100/100 | 30/100 | 35/100 | **32/100** | 3／96／1 | 3／91／6 |
| 64K 多跳 | 100/100 | 27/100 | 26/100 | **26/100** | 3／93／4 | 1／98／1 |

每份历史各有 **45** 题触发。只看这部分，32K 的两种追加各答对 **16/45**（**2 胜、41 平、2 负**），少交付 **3,160** 字符。64K 由完整路径的 **9/45** 降到 **8/45**（**0 胜、44 平、1 负**），少交付 **2,890** 字符。32K 中另有 **14** 题的原交付不包含任何路径引文，整条追加带来 **4 胜、9 平、1 负**。这部分收益会被基于可见前缀的规则放弃。引文前缀是否可见可以定位重复交付，尚不足以判断缺失关系是否值得补入。保持 Advanced 默认，后续优先验证关系选择本身是否吻合当前实体、时间与任务条件。

两份历史各以冻结题面摘要抽查 5 题，复跑混合召回和整条路径原入模请求。20 份复跑全部同判，19 份逐字回复一致。新增答题共 **110** 次，全部核对返回模型，无模型判分。32K 和 64K 网关答题 P95 分别为 **389、313 毫秒**，共享调度排队 P95 为 **626、1,627 毫秒**，调用阶段墙钟 **16.036、12.686 秒**（并行）。这些时间来自冻结输入重答，生产召回与首 Token 延迟未测。比较对象为原研究装配，统一 Conan 下的官方 Advanced 和原生强竞品未在该轮重跑。最终留出保持封存。

原件在 24 的 `$HOME/best-memory-eval/receipts/fact-path-overlap-dev-hqmEfKlG/`。每份历史的固定输入摘要和逐题调用分别由子目录的 `plan.json`、`live.json` 保存。`32k/audit.json` SHA-256 为 `df9997339bca76f293bed0f49484a3ff402c6bf0780b93a90849d1a093a83b5d`，`64k/audit.json` 为 `655dadf01027222939a8f72a88e95355e661920111053bcdff887cfc47b4a1c5`。在 24 可离线复算。

```bash
D="$HOME/best-memory-eval/receipts/fact-path-overlap-dev-hqmEfKlG"
bash "$D/replay.sh" "$D" audit
```

另用已冻结的主体、关系、取值和引文跨度复原路径方向。研究版从同一句事实建立主体到取值与取值到主体两条邻接边，两条边在查找时使用同一个谓词分数。32K 的 **40/59** 条已追加路径必须逆向走至少一跳，**31/59** 的最后一跳必须逆向。64K 分别为 **44/60、33/60**。逆向查询可以合法回答关系问题，后续应验证问题规划能否区分每一跳的方向，同时保留确实需要反查的路径。此项只复算了旧路径的证据区间和方向，没有判定反向路径是否正确或重跑答题。运行 `python3 "$D/direction.py" "$D"` 复算，归档 `direction.json` SHA-256 为 `8a79369f9c9c2ab81509c4c9c10897e1c5833d70e4c985bd7ae139081aa5d48b`。

### 固定候选路径后显式标明关系方向

在 24 对同两份已接触公开历史，各从有两条以上完整候选的 **55/100、59/100** 题中，按冻结题面摘要取 **20** 题。两个样本间没有规范化后相同的题面。每题给同一 Qwen 27B 展示相同的 2 至 6 条候选路径和相同顺序。对照展示各跳的进入实体、关系词和退出实体。候选另外标明原断言从进入实体指向退出实体，还是需要反向读取。两侧使用同一提示、64 Token 选路上限和关闭思考，允许弃权后沿用混合召回。用选定路径的逐字原文进行原生答题，沿用旧批次的原题、混合召回和 10 Token 作答预算。参考答案只用于判分和事后覆盖核查。

| 公开开发历史 | 共同有效 | 归档混合召回 | 归档原排序追加 | 模型选路 | 模型选路加方向 | 各组选中候选 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 32K 多跳 | 20/20 | 5/20 | 8/20 | 7/20 | 7/20 | 10/20 |
| 64K 多跳 | 20/20 | 4/20 | 4/20 | 2/20 | 2/20 | 8/20 |

四列在各历史内同为有效比较。方向标注 **0/40** 题改变选择。两侧使用完全相同的实际入模请求时复用同一次作答。模型选路相对归档原排序追加在 32K 为 **2 胜、15 平、3 负**，在 64K 为 **0 胜、18 平、2 负**。一共验证 **80** 次选路和 **40** 次答题的返回模型，无无效项。32K 两种选路的网关 P95 为 **322、332 毫秒**，64K 为 **447、332 毫秒**。含共享排队的 P95 分别为 **2.09／1.50 秒、1.20／1.28 秒**，两份各耗 **19.065、16.335 秒**并行完成。生产端在线召回和首 Token 未测。

事后核查候选末端可见文字。32K、64K 分别只有 **7/20、4/20** 的候选集中至少有一个末端包含参考文字。合计 11 题中，3 题选到相应末端、6 题选到另一末端、2 题弃权。原排序首条路径在两份历史分别有 **6/20、1/20** 的末端字面命中。字面命中用于定位候选覆盖和选择错误，不能代替原生答题得分。继续保留当前 Advanced，现有结果归属已接触原文与冻结本地 E5 研究装配。原生竞品和最终留出均不在本轮范围内。

把同一图、查询计划和引文预算下的搜索宽度从 24 扩到 96，首选路径 **40/40** 不变，前六条的末端字面覆盖仍为 **7/20、4/20**。进一步从同一查询锚点枚举一至四跳内不重复节点的原文路径，两份的搜索均未触及 20,000 个路径状态上限。限定在原计划跳数可触达包含参考文字的末端 **9/20、12/20**，放宽至一至四跳可触达 **17/20、19/20**。在原跳数不可达但其他跳数可达的 **15/40** 题中，实际查询仍需判别哪条路径符合请求。结果优先支持验证跳数灵活性和关系规划，末端碰到参考文字本身无法证明路径语义正确。

两份原件在 24 的 `$HOME/best-memory-eval/receipts/fact-relation-direction-dev-rZSUmXig/`。`32k/audit.json` SHA-256 为 `709650c11bae1df7a04a13bec9187821a5d670d87dd38fa0eeb8656641b9f2cd`，`64k/audit.json` 为 `aec4731609468254e33dcb9a2217b38c20c2a7ab931a7f3fcb5c40b2e56f43ad`。运行下列命令可离线重建候选、核对入模摘要、复算原生评分和候选覆盖。

```bash
D="$HOME/best-memory-eval/receipts/fact-relation-direction-dev-rZSUmXig"
bash "$D/experiment.sh" audit
bash "$D/experiment.sh" coverage
bash "$D/search-coverage.sh"
```

路径枚举的 `32k/search-coverage-audit.json` SHA-256 为 `852a013185fd2e5e8c900fb975f8849baf891a106486ce509beba66215dc7d16`，`64k/search-coverage-audit.json` 为 `de5396438d4bb0b9e9d0186058265255d5589c8fb0d6120647b66944f827e24a`。

### 可变跳数与同跳数短名单

在 24 沿用上节冻结的 40 道题、事实图、问题规划、Qwen 27B 和原生 10 Token 答题限制。固定组保留原候选。可变组保留最靠前的固定跳数路径，并用更短或更长的有证据路径替换至多一半的候选，保持各题候选总数相同。短名单组只保留可变组中的固定跳数路径，用于隔离增加不同跳数路径的贡献。三组用相同提示和 64 Token 选路上限，弃权时沿用同题混合召回。扩展优先保留原规划的关系，新增的一跳以可见问题匹配关系，候选最多四跳，追加原句仍受原字符预算约束。标准答案只进入评分和事后覆盖核验。

| 公开开发历史 | 共同有效 | 归档混合召回 | 归档原排序追加 | 固定跳数 | 可变跳数 | 同跳数短名单 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 32K 多跳 | 20/20 | 5/20 | 8/20 | 7/20 | 8/20 | 8/20 |
| 64K 多跳 | 20/20 | 4/20 | 4/20 | 2/20 | 3/20 | 4/20 |

可变组相对固定组在 32K 为 **3 胜、15 平、2 负**，64K 为 **1 胜、19 平、0 负**。直接与短名单相比，32K 为 **1 胜、18 平、1 负**，64K 为 **0 胜、19 平、1 负**。可变组在 8 题交付了不同跳数的路径。这些题贡献 **1 胜、5 平、2 负**，其余三道胜题仍选中原计划跳数。可变组的候选末端字面覆盖从固定组的 **7/20、4/20** 变为 **8/20、1/20**。当前替换策略在 64K 净少三个候选集合字面命中。可达性扩大后仍需判断路径能否支持问题，保持 Advanced 默认。在已接触题单上停止继续调整这两个参数，后续需在新开发历史验证。

第一轮发现候选请求的 JSON 字段顺序与归档不同，原回执完整保留，表内只使用统一序列化后的复跑。复跑共 **90** 次选路和 **45** 次答题，其中对原固定组抽查 **16** 次，同一输入选路一致 **15/16**，一致的 15 次原生重答判分全部相同。可变组选路网关 P95 为 **535、774 毫秒**，包含共享排队为 **6.62、2.63 秒**。短名单对应 **825、724 毫秒**和 **3.84、3.86 秒**。四组并行，各组调用阶段用时 **17.642–21.326 秒**。生产请求的召回和首 Token 未测。原生竞品未在该轮重跑，最终留出保持封存。

24 的归档目录为 `$HOME/best-memory-eval/receipts/fact-variable-hop-dev-BhD175J5/`。复算包含四份逐题调用、原生判分与跨臂比较，`comparison.json` SHA-256 为 `b843fa69acb7036ac78b8b8f20c96ac5f73a0b61f34a8ffabd980a24140eb2b6`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/fact-variable-hop-dev-BhD175J5"
bash "$D/canonical.sh" audit
"$B/venv/bin/python" "$D/summarize.py" "$D"
```

## 随事实路径交付已核验引文

`fdba36e6` 为 `fact.path.recall` 增加 `include_source_quotes`。每条路径事实保留原正文，所有直接来源的精确引用另以逐字切片交付。路径及引用共用一个交付组。多个区间来自同一版本时合并为同一条。叙述、目录、HTTP 和 Python 共用证据的空间、版本、保留、使用限制、撤回及预算核验。处理本次引用组时任一条件不满足，就按当前召回阶段回退。该模式缺省关闭。[接入选项](../docs/guides/evolution.md#随事实路径交付逐字引文)

24 在五道已接触的 EventQA 开发题上固定原查询、已核验的 alime 打分和两跳选路。两臂读取同一 SQLite 原文与语义快照，均以直接结构化路径作答。候选只增加逐字引文。**5/5** 题路径引用一致，候选新增 **10** 个原文版本及 **10** 段精确引文（每题两个）。相同原生模板和输出上限下用真实 Qwen 27B 重答，**10/10** 份返回与原生判分经离线复算逐字一致。仅事实与加引文均 **2/5**，**0 胜、5 平、0 负**，同题归档普通召回 **4/5**、BM25 **3/5**。仅事实与加引文总入模字符 **1,233→2,129**。本地评分重放下的 SDK P95 **131.12／126.73 毫秒**，每臂五次。该时间不代表真实网关或首 Token。

受控业务数据的真实 HTTP 与 SDK **3/3** 次一致，覆盖关闭重开、独立更正、租户和显式空范围。24 的 **405** 项 SDK／HTTP 与 **151** 项评估契约通过。逐字引文用于需要出处的宿主，现有开发题未显示作答收益。正式留出继续封存。

24 回执位于 `$B/receipts/quoted-fact-path-hmrVAH2u/`。`projection-audit.json` 为 `1447f603dc978bc41ace4ee67fcbd952ef733baf441f5dcc5083f158d6576df9`，`native-independent.json` 为 `cd40c8a6c5870788072bec88cac9ea602cbb5516e80c43c62fffe6657e9cbb36`，`http-quoted.json` 为 `58e97e14175a50cc74d5624be057ee0e53ae2ab78e3f5d660ec309b0d2a6469e`。独立复核入口是同目录的 `verify_projection.py` 与 `native.py --audit`。

## 结构化事实按引文展开

在 14 以 `418a792` 为固定 SDK 版本，用同一条 2,060 字符的结构化来源和 120 字符召回预算验证 [`fact.row.review` 的 `cite_fields`](../docs/guides/formation.md#映射结构化来源行)。两臂都从结构化事实出发，并通过 `source.lineage` 展开同一条直接来源。关闭字符引证时只交付事实，开启后另外交付 **49 字符**的原文，覆盖主体、字段值和声明的条件。两臂都用窄化的 `allowed_refs` 复验，仅授权事实时不返回来源正文或原文坐标。

这是 1 个合成配对，墙钟 0.152 秒，模型调用 0 次，用于核对固定预算下的交付行为。14 上的 206 项 SDK 测试、37 项评估契约以及 Ruff、mypy 同时通过。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/row-field-citations-418a792-Z2bWYKzX"
cd "$R/checkout"
PYTHONPATH=src "$B/venv/bin/python" -P "$R/probe.py"
```

`$R/probe.py` 的 SHA-256 为 `4628c8a28192642a0551b698b62ab45272327707490905b0daa57a85a0359257`。墙钟会随机器负载变化。

同一 JSON 解析器也用于召回投影。在 Travel 原始开发历史上重跑完整 SDK，145/145 次配对交付与[此前的来源绑定归档](memoryarena-travel-fields.md#来源连接绑定的证据回放)逐项相同。复用 9,864 段向量，耗时 67.687 秒。复放入口为上方检出的 `PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps" "$B/omni-venv/bin/python" -P "$R/replay_fields.py" "$B"`，回执 `$R/exact-replay.json` 的 SHA-256 为 `dc14ad8ba957afb6c00714b0baae6d9f12702d442eed0e79fe1890fc746e64a7`。

## 结构化事实反向遍历

[273a1de](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/273a1de315a597c434638e1db2966cb5693d7770) 在 14 的 SDK 回归中，从旧值反查实体后发布一条独立的明确更正。当前路径由一条降为零。查询新值返回两个正确的证据版本，读取更正前的知晓时间仍可还原原路径。排除第二跳的白名单使整条路径为空。路径来自结构化断言，本项不计入多跳公开评估。

另做一次内存 SQLite 的合成工程检查。写入 1,000 个主体、各两条断言，执行 100 个不同起始值的双跳查询，全部返回原始引用和正确值，合计 0.706 秒。附带的存储诊断逐题比较全谓词扫描后 Python 精确过滤和 `search_claims(text_value=...)`，两者返回相同引用，分别为 21.210 和 0.004 秒。前者是刻意构造的全记录回读对照，后者只计索引查引用。此处观察的是索引下推，耗时不能外推到其他后端。[接入与限制](../docs/guides/evolution.md#沿结构化关系查完整证据链)。

