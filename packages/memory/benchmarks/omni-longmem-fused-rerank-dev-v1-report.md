# LongMemEval-S 重排融合开发对照

在 14 服务器使用同一批 120 道开发题，普通重排有 1 次 APITimeoutError，119 对共同有效。融合重排净少答对 3 题，双侧精确 McNemar p=0.375。当前不启用为默认策略。

| 题类 | 共同有效 | 普通重排 | 融合重排 | 融合独胜 / 独负 |
| --- | ---: | ---: | ---: | ---: |
| 总计 | 119 | 112（94.12%） | 109（91.60%） | 1 / 4 |
| knowledge-update | 21 | 19 | 18 | 0 / 1 |
| multi-session | 24 | 22 | 20 | 0 / 2 |
| single-session-assistant | 19 | 18 | 18 | 0 / 0 |
| single-session-preference | 10 | 9 | 9 | 1 / 1 |
| single-session-user | 13 | 13 | 13 | 0 / 0 |
| temporal-reasoning | 32 | 31 | 31 | 0 / 0 |

有效对中，两边的召回耗时中位数依次为 58.55 秒、57.01 秒，上下文长度中位数均为 47,976 字符。每题交付的来源序列都有差异。两侧都覆盖了 212 条标注会话，仍分别答错 7 题和 10 题。会话命中无法证明具体原话已交付，旧回执不含文本区间指纹。

## 顺序偏差与复验

v1 按题目标识的同一个哈希选取面板前缀并决定执行先后。复核所有行与旧规则一致，融合重排在 120 题中先执行 118 次，在共同有效题中先执行 117 次。该次运行不能排除先后顺序带来的影响。保留原回执，单独用 `balanced-by-history-v2` 复验，按同一开发面板独立排列历史并交替执行，两侧各先执行 60 次。新版本也包含证据预算与回执字段改动，不把两轮分差单独归因于执行顺序。

## 复现

使用 OmniMemEval `ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e` 原生回答与评分，qwen38_27b_junlian_tp4 答题开启思考、上限 8192 token，裁判关闭思考、上限 512 token。两边使用 E5 和 BGE，最多重排 320 条，融合方案使用 k=60 的倒数排名融合保留初排信息。按[对话评估协议](omni-protocol.md)运行 `omni_dialogue.py --kind longmemeval-s --baseline hybrid-rerank --candidate hybrid-fused-rerank --split dev --seed best-memory-omni-v1 --count 120 --budget 48000 --limit 160 --concurrency 1`，指定同一数据、面板、模型与资源目录。

- v1 提交 `8f6d0735f0ddf40943d909d67bb10ec0c0b41ff6`，回执 `omni-longmem-fused-rerank-dev-v1.json`，SHA-256 为 `5ae2c1064b4a08ef9d1a7b0c89901c37efd24b1bd7deff122a0ae69522dc5b57`。
- 使用 `67e297362d51d80df345c78236f40af13999a15d` 的 `paired_round_report.py --panels` 和 `omni_evidence_diagnostics.py` 复核题目、开发与留出历史标识互斥、配对计数、会话覆盖。另核验运行入口、E5 与 BGE 清单。无额外模型重判。
- v2 使用 `fb8e550bfa7f498b1a7816615cc12988a14b29af`，独立输出 `omni-longmem-fused-rerank-balanced-dev-v2.json`。两轮面板 `omni-longmemeval-s-panels-v1.json` 的 SHA-256 为 `310c09a37ac6d6fbd53030484ed95e1152d88eb04dc6d4493ff33c7e0848abce`。

## 均衡顺序复测及消息核验

使用上面的 v2 冻结提交和相同开发题单，在 14 上完成 120 对。两个方法各先执行 60 次。普通重排有一次答题 ValueError，共同有效 119 对，普通重排先行 60 次，融合先行 59 次。融合独胜 2 题、独负 4 题，双侧精确 McNemar p = 0.6875。保留普通重排，不据此宣称泛化收益。

| 指标 | 普通重排 | 融合重排 |
| --- | ---: | ---: |
| 正确数 | 110/119 | 108/119 |
| 召回中位数（秒） | 81.51 | 84.44 |
| 交付字符中位数 | 47987 | 47986 |
| 交付消息条数中位数 | 39 | 44 |
| 命中全部标注会话 | 118/119 | 118/119 |
| 完整交付标注消息 | 210/217 | 212/217 |
| 只交付部分标注正文 | 0 | 0 |
| 遗漏标注消息 | 7 | 5 |
| 完整交付本题所有标注消息 | 112/117 | 113/117 |
| 命中所有标注会话但消息交付不完整 | 5 | 4 |
| 完整交付所有标注消息仍答错 | 8 | 11 |

两边各命中 212/213 个标注会话，但同一会话里的其他消息可能替代真正有标注的内容。消息核验只统计 `has_answer=true` 的非空原话。两道有效题没有此类标注，仍计入总成绩。重复 session ID 按会话在历史中的实际出现位置区分，同一会话内保留原消息序号。只有证据区间覆盖完整消息才算完整，部分片段单列。标注消息交付不能证明推理所需上下文齐全。

两侧共 238 份有效上下文均按版本、来源顺序、区间、长度和指纹重建。119 题的交付区间全部不同。有效题中，普通重排错 9 题，其中 8 题有完整标注消息，另 1 题没有正向消息标注。融合重排答错的 11 题均完整交付了标注消息。下一轮[交付筛选对照](omni-protocol.md#交付原文的二次筛选)检查缩短上下文能否提高得分，同时报告标注消息损失。该结果不说明上下文过长是错误的唯一原因。

### 复核方法

v2 回执 SHA-256 为 `f9f517d68569cbe65805d1abc1d17f8ed7a32bb310ebc87be6155ac122f80f48`，运行器 SHA-256 为 `8a733a15a625822e7bd29d29f21e42e336482232d9b19d3466bd72e7e1cb93ee`。旧回执仅支持核验交付及复算保存判分的统计，没有重新调用裁判。下列命令在运行器原检出执行，先导入冻结适配器，再加载 `ef52fbe8167b2078233584a29cec319a5456eb1c` 的消息核验代码。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-fb8e550bfa"
test "$(git rev-parse HEAD)" = fb8e550bfa7f498b1a7816615cc12988a14b29af
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
AUDIT="$B/checkouts/evolution-557e44420e"
R="$B/receipts/omni-longmem-fused-rerank-balanced-dev-v2.json"
P="$B/receipts/omni-longmemeval-s-panels-v1.json"
O="$B/upstream/OmniMemEval-ff13e4a5"
D="$B/data/longmemeval-official/longmemeval_s_cleaned.json"
py="$B/omni-venv/bin/python"
"$py" -P "$AUDIT/benchmarks/replay_omni_contexts.py" --receipt "$R" --panels "$P" --dataset "$D" --omni "$O"
"$py" -P "$AUDIT/benchmarks/paired_round_report.py" "$R" --panels "$P" --baseline hybrid-rerank --candidate hybrid-fused-rerank
AUDIT="$B/checkouts/evolution-ef52fbe816"
"$py" -P -c 'import sys,runpy,omni_dialogue;sys.path.insert(0,sys.argv.pop(1));runpy.run_module("omni_evidence_diagnostics",run_name="__main__")' "$AUDIT/benchmarks" --receipt "$R" --dataset "$D" --message-panels "$P"
```
