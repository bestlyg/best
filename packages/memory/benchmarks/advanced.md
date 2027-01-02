# 统一实验装配的端到端开发对照

## 完整组合候选与首轮配对

首版组合 `b60e566` 用同一 `complete_advanced` 宿主工厂运行对话与行动任务。写入侧启用带引文的显式画像、画像更正与演化、独立事实提取、语义事件、场景整理和修复、场景画像。事实读取沿用显式更正策略。原话、滑窗、事实、事件与场景进入同一个索引。执行经验仍由宿主提供的可靠回执触发。在线使用 BM25 与向量、RRF、画像更正和事实引用链扩展、场景成员扩展、模型重排和证据效用组装。首轮完整候选的同步形成发生在测试历史准备阶段。实时业务若等待这些步骤，需要把等待算入在线开销。

14 的首批原件在 `$B/receipts/complete-advanced-native-q5fI7P72`。LoCoMo 和 ALFWorld 各取三题，按相同冻结轮换分别运行官方 Advanced 和完整候选。LoCoMo 两臂沿用同一发布上下文对照和原生答题、裁判。ALFWorld 从相同初态分别推进完整连续交互，并用官方反馈与判分。已经启动的 101 题 Persona、LongMemEval-S 及其他原生对照沿用各自版本继续结算。

14 对持久化工厂完成单独的依赖和写入预检，完整候选已确认可在一个独立历史目录打开 SQLite 语义库、正文和向量索引。该预检使用不调用外部模型的受控输入。243 项 SDK 和 HTTP 测试、58 项评估契约通过。预检原件 `$B/receipts/complete-advanced-contract-bbEakXJB/smoke.json` 摘要为 `d7f3c684904aaf583450ec1fa66b03e3e8c4cc5d8c56513c08b9d601829c74a7`。

首轮完整组合的 ALFWorld 候选在事实形成阶段终止。通用装配启用了将原始消息时间解释为事实生效时间的严格选项，而原生轨迹可以只提供动作顺序和结果。该轮候选没有可用判分。`f4f6cf0` 去掉这项场景假设，缺少可信生效时间的事实仍可形成并保留精确引用。`6c1d110` 给对话回执增加实际完成的形成处理器、发布条数、交付证据层及在线召回分阶段计时。

修正版在 14 的 `$B/receipts/complete-advanced-timeline-retry-3vvdGyWG` 按原题单和模型从初始状态重跑，并落盘实际运行存储。去掉在线模型重排的首项消融已绑定此次持久化对话回执。它复制同一 SQLite、正文和向量索引，只将 `model.rank` 换成 `budget.rank`，验证其余插件的实际装配相同，并阻止形成和召回阶段的模型请求。只有交付变化的题才重新答题，原生判分在同一官方协议下完成。探针位于 `$B/receipts/complete-dialogue-no-reorder-wMmnTcEO/replay.py`，SHA-256 为 `8f4b02b2cca8d90adae1dc5a10a1f6fa02f0e8a8d2a7e9997a27e3bc8519fd6e`。

LoCoMo 首轮已结算。完整组合、稳定 Advanced 和 Counterparts 发布上下文同模型重答，三道题均答对。固定完整组合的形成存储，移除在线模型重排后，三道题的入模上下文均改变，原生评分依然为 3/3，逐题持平。召回 P50 从 4.53 秒降至 1.78 秒，各测 3 次。两份完整历史分别消耗 1,138 和 962 次形成请求，历史准备分别约 31.65 与 17.67 分钟。形成与在线耗时分别记录，小样继续用于筛选跨任务复验。

稳定 Advanced 的 LoCoMo 三题与 Counterparts 发布上下文同模型重答均为 3/3。ALFWorld 已完成三题配对，修正版完整组合和稳定 Advanced 均成功 2/3，逐题结果一致，原生 SkillNudge 成功 1/3。完整组合首局形成了 5 条事实、1 个语义事件、1 条经验和 1 个执行示例。重排移除预检核对了其余 43 项实际插件绑定一致，并验证空历史召回未发起模型请求。14 上另有 243 项 SDK 和 HTTP 测试、59 项评估契约通过。

ALFWorld 第二局两个 SDK 臂均失败。完整组合实际注入 10,025 字符，包括 18 条原文、5 条事实，以及各 1 条轨迹、技能、执行示例和语义事件。在线召回耗时约 2.61 秒并调用模型 1 次。两局各自的局后形成约耗时 26 和 331 秒，使用 24 和 62 次模型请求。该原生回放在进入下一局前等待形成完成，这两项时间单列为局间等待。真实部署在请求必须等待同样工作时将其计入用户延迟。

在 14 从已关闭的 ALFWorld SQLite 和正文复算了 179 条向量、117 个实际交付版本和三次首轮模型请求指纹。另对形成回放新增输出触顶分支（`f516019`）。新回执保存触顶请求指纹和异常类型，以便恢复时执行同样的拆批，旧回执不补写缺失响应。完整候选的受控回归验证了两条引文记录在拆批前后可复现，60 项评估契约通过。

依赖组消融先在 ALFWorld 按原三题和顺序从初态另跑完整任务链。用同一个 `complete_advanced` 工厂加载下方 TOML，仅停止独立事实提取与其引用链扩展。显式画像、画像演化及其他形成和召回插件照常运行。14 已核对其余 43 项非召回绑定一致，以及召回的唯一变更是该扩展被移除。回执目录为 `$B/receipts/complete-no-fact-group-tWVdFNgG`。后续再分别隔离画像、事件与场景、执行经验和组装策略，逐题比较形成、候选、实际入模和原生结果。

```toml
processors = ["profile", "evolution", "episodes", "skills", "lessons", "examples", "semantic_events", "scene_repair", "scenes", "scene_profile"]
eager_processors = ["profile", "evolution", "semantic_events", "scene_repair", "scenes", "scene_profile"]

[bindings.recall.dependencies]
expanders = ["updates", "related_events"]
```

ALFWorld 依赖组消融已完成。三局逐局结果一致，均由第一局和第三局成功、第二局超限，两个 SDK 配置都是 2/3。同题、任务顺序、原生环境、模型及预算相同，两臂独立运行，动作轨迹有分叉。完整组合共 133 次形成调用、局后形成 397.80 秒，关闭该组后为 22 次、49.93 秒。召回 P50 从 2.61 秒降至 1.78 秒（各 3 次），三局行动阶段的总墙钟约从 92.6 秒增至 138.2 秒。模型等待和后续动作序列均会改变行动用时。三局属于同一连续开发序列，总体成功率、尾部延迟和全局关闭的影响须再验证。

`49c5e72` 给具名事实提取增加 `batch_across_speakers`。14 锁定 LoCoMo 首份开发历史的前 24 条原文，保留原文、版本、发言人和相同模型预算，只改变分组规则。逐发言人分组发起 23 次模型请求，得到 3 条事实、3 个引用来源，耗时 13.93 秒。跨发言人分组发起 3 次请求，得到 14 条事实、13 个引用来源，耗时 9.62 秒，两臂有 2 条完全相同的事实和引文。每个入库事实均能定位到其来源和引文，答题收益待验证。LoCoMo 原完整组合首份历史共有 680 条来源、663 次发言人切换，运行已进入语义事件阶段。这个新选项继续作为实验，原评估保持冻结装配。原件在 `$B/receipts/named-fact-cross-speaker-nrgOLAYA`。244 项 SDK 和 HTTP 测试、60 项评估契约通过。

引用链投影另外在 Persona 原生面板上复核了 8 份后续开发历史。7 个共同有效配对，稳定 Advanced 答对 2/7，投影后 3/7，1 胜 0 负。另 1 个候选因模型触及输出上限且返回空正文而无效。该策略复用已形成的画像，召回阶段没有新增模型请求。原件在 `$B/receipts/persona-lineage-next-eight-SE14Cydf`。这一批历史来自已暴露的开发面板，独立留出仍待验证。

可复用命令如下。两臂使用同一 `--rotation`、资产、官方协议以及模型环境。将面板换为 `alfworld` 时沿用原生执行对照，省略两项发布上下文选项。`c031b9f` 起，选择 `--local-archive` 可为完整组合留下 SQLite、正文、证据版本及实际模型输入。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/complete-advanced-native-XXXXXXXX")
export PYTHONPATH="src:benchmarks:.:$B/omni-deps:$B/product-e5-deps"
common=(--root "$B" --tier l2-3 --panels locomo --rotation 2026-W51-complete-assembly-v1 --jobs 1
        --published-control counterparts-public
        --published-archive "$B/receipts/counterparts-locomo-public-1ewntBa0/counterparts.tar.gz")
"$B/omni-venv/bin/python" benchmarks/evaluate.py "${common[@]}" \
  --candidate-preset advanced --local-archive --output "$D/advanced"
"$B/omni-venv/bin/python" benchmarks/evaluate.py "${common[@]}" \
  --candidate-factory examples.evaluation_candidate:complete_advanced --local-archive --output "$D/complete"
"$B/omni-venv/bin/python" benchmarks/evaluate.py --root "$B" --tier l2-3 --panels alfworld \
  --rotation 2026-W51-complete-assembly-v1 --jobs 1 --local-archive \
  --candidate-factory examples.evaluation_candidate:complete_advanced \
  --candidate-config /path/to/without-fact-group.toml --output "$D/alfworld-without-fact-group"
```

## 历史原生配对

2026 年 12 月 15 日，全部在 14 服务器运行。**原生开发配对没有显示答题增益。** `BestMemory.advanced` 继续作为[显式实验装配](../docs/guides/advanced.md)，`recommended` 不变。两项按实际运行时的不同提交分别归档。不是冻结同版全量验收，不能合并或声称达到 SOTA。

| 公开开发样本 | 对照 | 候选 | 有效配对 | 胜 / 负 / 平 | 说明 |
| --- | ---: | ---: | ---: | ---: | --- |
| PersonaMem-v2 val 前 5 题，3 份历史 | recommended 1 | advanced 1 | 5/5 | 0 / 0 / 5 | 170.757 秒，0 失败 |
| 同一批题，固定形成后只增加分层轮选 | advanced 1 | 轮选 1 | 5/5 | 0 / 0 / 5 | 第 5 题发生 1 次空回答，原预算重试成功。复用前 4 题和原对照，不加分母 |
| AgentMemoryBench ALFWorld 前 3 个连续任务 | recommended 2 | advanced 2 | 3/3 | 0 / 0 / 3 | 198.539 秒，0 失败，1 条在线序列 |

同一台服务器、相同原生交互和判分、同一 `qwen38_27b_junlian_tp4`，温度 0。两侧全文、E5、RRF、48,000 字符、160 条，独立 InMemory，形成端 2,048 token 且关闭思考。实验侧开启画像和优先覆盖不同来源。宿主在能观察到执行轨迹与反馈时才使用行动记录和技能整理。无隐藏答案、题型和标注输入。没有重新抽取或解封留出。用户和序列过少，未估计跨历史置信区间。此处对照是 SDK 自身，不能替代同环境强竞品和各目标至少 100 个有效配对的验收。

## PersonaMem-v2

`97499df` 对冻结的前 5 题使用 249、236、253 条历史消息。选项只在生成原生问题时附加。保持官方 MCQ 构造、参考顺序和判分，回答 8,192 token，开启思考。首轮两侧各调用 5 次答题。高级版 9 次分类用时 22.906 秒，模型选出 113 个标记，其中偏好 55、状态 54、关系 2、目标 2。未标注分类是否正确。两侧形成和索引分别 26.009、32.999 秒，召回 p50 分别 108.0、147.2 毫秒。正文向量命中 1,807 段，新增 529 段，先后运行使索引时间不可直接归因。

高级版每题交付 4、1、2、3、2 条画像事实，12 条均未同时交付对应的原消息。每题已选助手消息的正文为 42,115 到 46,204 字符。为检验原文与派生内容的预算分配，固定 9 份分类响应，改变 `budget.compose` 的 `balance_layers`，按候选中实际出现的语义层轮选。交付量依次变为 32、37、16、32、30 条，5 题总字符从 239,973 变为 239,857，并未改变判分。停止扩大，`34ed72e` 将轮选保留为可选能力。画像是对原话的分类，能追溯但没有验证自动解决不同场景之间的矛盾。

轮选的 `bc40474` 在 47.610 秒时完成第 4 对，第 5 题模型达到回答长度上限，没有正文。约 67 秒后记录错误。`2f07194` 仅改评估恢复，核对相同配置、历史、选材、原生输入和前 4 对，未改 SDK。恢复用时 25.137 秒，其中重新回答第 5 题 17.605 秒。两次进程的间隔不计模型耗时。轮选累计 6 次回答尝试，0 次新增分类。重新取数和重放不访问模型。两轮分别耗时 8.571、9.934 秒。重放从已提取的选项开始复算原生判分，不重现模型生成过程。

以下为 14 上已检出的 SDK 版本和原始回执。首轮 SHA-256 为 `2af933d5a3a2e9353de61c96c7ec31df47b94a1d663756658441875c1abf705e`，中断回执为 `4eefc0f0f627fd3cdf5341bb3b2d2b4c8401aa68de65c91ba5feea2af621d207`，恢复后为 `dcc8d64a128039dc1950409e388b11efb773c5e6088e44d2536822256344d092`。

```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
BASE="$B/receipts/advanced-persona-BnU8reA8/audit.json"
PART="$B/receipts/advanced-groups-sS6iJTKL/audit.json"
FINAL="$B/receipts/advanced-resume-XWolyVvG/audit.json"
cd "$B/checkouts/evolution-97499df3be"
"$V" -P benchmarks/advanced_persona.py --root "$B" --output "$BASE" --replay
cd "$B/checkouts/evolution-2f0719450c"
"$V" -P benchmarks/advanced_persona.py --root "$B" --output "$FINAL" --reuse "$BASE" --resume-from "$PART" --replay
```

新的开发配对在目标提交的仓库根目录运行。沿用上面的 B、V 和 PYTHONPATH。模型地址和授权通过进程环境 MODEL_ENDPOINT 与 BEST_MEMORY_API_KEY 注入，使用新的私有输出目录。仅限这份公开开发清单。显式指定 `--offset` 可轮换开发样本，不能将轮换后的题当成独立留出。

```bash
D=$(mktemp -d "$B/receipts/advanced-dev-XXXXXXXX")
"$V" -P benchmarks/advanced_persona.py --root "$B" --count 5 --offset 0 --output "$D/audit.json"
```

### 仅开启画像演化

对照和候选都用 `BestMemory.advanced`。两臂共用同一份原始分类，候选在索引前额外执行一次 `engine.run_processor(access, space, "evolution")`。分类与整理均在提问前完成。关系类型由模型提议，编号和顺序由 SDK 校验。两轮使用不同提交，各有 3 份历史，用户交集为零。只用于开发。

| 版本与开发题 | 开启前 → 后 | 胜 / 负 / 平 | 形成与实际交付 | 开销 |
| --- | --- | --- | --- | --- |
| `08cd37b`，第 1～5 题 | 1/5 → 1/5 | 0 / 0 / 5 | 113 条自述，2 条变化和 4 条冲突，1 题交付 1 条关联 | 92.700 秒，复用 9 次分类和 5 次对照，新增 4 次整理、5 次答题。召回 p50 为 142.43 / 131.84 毫秒 |
| `7ac3d62`，第 6～10 题 | 2/5 → 1/5 | 0 / 1 / 4 | 59 条自述，3 次整理均无提案，5 个请求指纹全部相同 | 211.440 秒，9 次分类、3 次整理、10 次答题。召回 p50 为 103.42 / 139.49 毫秒 |

首轮 5 个模型输入都改变了，新增记录也会影响候选排序。只在第 3 题看到了关联正文。第 2 轮第 4 对在相同输入下独立调用的判分不同，保留原始负差，不据此推断插件退化或增益。两轮均无答题请求失败，历史过少且版本不同，不汇总也不估计独立样本置信区间。两份回执重放用时 11.437 和 11.141 秒。后续 `0ef2cbb` 对同一题的相同请求复用先行臂答案，复用前核对完整消息，固定同一生成协议。对轮换输入的离线探针中，答题请求从 10 次降至 5 次，重新读取回执为 0 次，合计 14.649 秒。没有修改旧分数。

从 `1ae8703` 启动的首次尝试在第 3 份历史中出现反序编号，未完成的 3 对不计分。故障回执 `advanced-evo-clIVDqg8/audit.json` 的 SHA-256 为 `be8eeb83acc37f3385ed9bc3d0c2c5dfe58d19c9e66c8ecff5fd558375798a19`。更换输出契约后重新开始。首轮完整回执的 SHA-256 为 `eef55f46c8b3844f3cf207a0d73149b646f86681f9173a731f26de27f7728958`，轮换回执为 `ab6b8836c26a80541b1657860f5962ecb4c74556b6774662dd5047d7269b9b04`。

```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
cd "$B/checkouts/evolution-08cd37bab0"
"$V" -P benchmarks/advanced_persona.py --root "$B" --evolution --replay \
    --reuse "$B/receipts/advanced-persona-BnU8reA8/audit.json" \
    --output "$B/receipts/advanced-evo-xaJMsYsU/audit.json"
cd "$B/checkouts/evolution-7ac3d62896"
"$V" -P benchmarks/advanced_persona.py --root "$B" --evolution --replay --offset 5 \
    --output "$B/receipts/advanced-window-w3dpxk7U/audit.json"
```

**逐条写入回归**　合成输入按第 3、1、2 条的顺序到达，每条写入后立即整理。另一个空间插入 120 条消息，同空间另一个会话插入 1 条。使用对每个可见组合都提出例外关系的固定探针。`08cd37b` 发布 0、0、0 条，`7ac3d62` 发布 0、1、2 条。重复执行没有重复修订，空白名单与另一空间读取为空。撤回第 1 条后只剩 2 和 3 的关联。分别耗时 0.446 和 0.451 秒。此项仅验证[跨批次消费](../docs/guides/advanced.md#跨批次关联自述)，不评估模型关系判断。

### 跨会话自述的形成检查

在 14 上用 LongMemEval-S 的 [120 道开发历史复跑回执](lexical-evidence.md#longmemeval-s-全池复跑)核对宿主序号。53 份历史按原始数组顺序存在消息日期倒序，67 份通过本次顺序检查并且交付了多个会话的用户自述。只有宿主确认跨会话的序号可比时才开启 `cross_sessions`。

按照该回执的题序，冻结前三份符合条件的历史。每份保留原召回排名中前 12 条用户消息作为形成输入，再按已有全局序号排列。完整原历史分别为 515、519、522 条消息，选中的自述来自 8、7、4 个会话。所有分类和会话内整理响应在两侧复用；跨会话整理使用同一 Qwen、温度 0、关闭思考、输出上限 2,048 token。问题、答案和判分没有进入整理请求。

| 版本 | 画像事实 | 会话内关联 | 跨会话关联 | 新模型请求 | 回放请求 | 秒 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 会话内对照 | 26 | 7 | 0 | 见两侧共享调用 | 见两侧共享调用 | — |
| `6d6fe5f` 合并整理，两臂合计 | 26 | 3 | 0 | 29 | 19 | 72.366 |
| `70f523b` 独立追加跨会话整理，两臂合计 | 26 | 7 | 1 | 3 | 52 | 1.301 |

新版本保留了原有 7 条会话内关联及其精确来源，并把跨会话结果限定为不同会话的父版本。新增的唯一关联被模型标为 `change`，人工回看两条原话后确认都在表达削减奢侈消费的同一偏好，不能据此确认发生了新的变更。保留显式启用接口，暂不扩大原生答题。该检查只处理冻结的可见证据样本，未调用回答或裁判模型。14 上 167 项 SDK 测试通过。

两次形成回执均已离线重放。最初的独立整理复验对 Python 元组和归档 JSON 数组直接比较而报错，改用规范化摘要后按同一输入重跑。原件保存在 14 的 `receipts/`，命令重放时沿用原检出和既有模型响应。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/profile-cross-session-verified-MPTsZWsU"
cd "$B/checkouts/evolution-70f523b"
export PYTHONPATH="src:benchmarks:$B/product-e5-deps" PYTHONDONTWRITEBYTECODE=1
env -u BEST_MEMORY_API_KEY "$B/omni-venv/bin/python" -P "$R/probe.py" "$B" "$R/result.json" --verify
```

| 回执相对路径 | SHA-256 |
| --- | --- |
| `profile-cross-session-nBZye2ie/result.json` | `01b2de1ef1e76ab890edcc3011d22ce7382105ed2679edf5cb4cbc1754929902` |
| `profile-cross-session-verified-MPTsZWsU/result.json` | `9b67dd21de49ec5f8b66bde3a8d8a6175c61b67fbd2a4ae76c108673b4793c47` |
| `profile-cross-session-verified-MPTsZWsU/probe.py` | `77de5fd88de92f9f703576827bf30c01407728bf55f1ca588edddefa1c3d13a7` |

### 会话重编序号时按可信时间整理

在 14 对同一份 120 题 LongMemEval-S 开发原件做结构回放。`e125607` 使用原始消息的会话内位置和原生日期。每题取原回执已交付的前 12 条用户消息，保留未重排的到达顺序。53 份完整历史有数组日期倒序，选中的消息里仍有 37 份存在日期倒序。探针把这些用户消息当作候选自述，只核对分组和顺序。题面、答案、原生评分和标注未传给形成器。

| 同一批输入 | 按全局序号的旧契约 | 按观察时间 |
| --- | ---: | ---: |
| 会话内分组 | 304 | 304 |
| 有跨会话分组的历史 | 0/120 | 120/120 |
| 跨会话分组 | 0 | 122 |
| 日期不同且先后可判定的候选对 | 0 | 6,413 |
| 日期相同、发布时须排除的候选对 | 0 | 10 |

这里的 0/120 反映输入在各会话内重编序号，无法满足全局唯一序号契约。墙钟 1.600 秒，未调用模型。

按上面的冻结顺序取前四份在所选消息中仍有日期倒序的历史，实际形成时每份使用相同的分类响应与会话内关联响应。旧版在线首次遇到一个编号同时收到两类合法标签，整批失败。随后 `90e39f7` 只跳过该消息的分类，同批继续提交。用同一批归档模型输出离线回放，旧版 3/4 完成，新版 4/4。其余 3 份历史在两版本间保持相同。修正后的两臂都形成 38 条画像事实和 9 条会话内关联。全程 26 次新分类、15 次新整理，两臂 7.571 秒，离线核对 0.430 秒，14 上 169 项 SDK 测试通过。

时间排序臂另形成 3 条跨会话关联，模型均标为冲突。原话中一组是不同航司和出行情境，另一组重复同一批阅读记录，两组均缺乏冲突证据。第三组提到同款描述的鞋及不同累计穿着次数，仍需确认是否指同一件物品。SDK 核验先后和精确来源，关系类别仍需单独复核。保留为显式启用项，未调用回答或判分模型。

14 的原件目录为 `receipts/profile-observation-time-m4y3tdQW`。结构回放对比 `rows`、`totals` 和 `panel`，另记耗时。两次形成复核沿用归档响应，无需模型密钥。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/profile-observation-time-m4y3tdQW"
export PYTHONPATH="src:benchmarks:$R:$B/product-e5-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
(
  cd "$B/checkouts/evolution-e125607"
  "$B/omni-venv/bin/python" -P "$R/chronology.py" "$B"
  "$B/omni-venv/bin/python" -P "$R/formation.py" "$B" "$R" --legacy
)
cd "$B/checkouts/evolution-90e39f7"
"$B/omni-venv/bin/python" -P "$R/formation.py" "$B" "$R" --verify
```

| 原件 | SHA-256 |
| --- | --- |
| `chronology.py` | `a9ef1b3ac6da74682825d627d2cefc82bb1fd2bfb3893b2abd732b9c9def38b0` |
| `chronology.json` | `ab0efe629b61c67c88be0afa7cd65041664461f8eea3ab546a77b5ec4405a5be` |
| `formation.py` | `d9f5ed1113966df01ff03bde7ad50149d4585793572ec527aaebd6fabecfe7ce` |
| `formation.json` | `485a4b0b52f3b75bc95574b0ade02cb617b2556999fa2bff7d87e9ce88128001` |
| `legacy.json` | `587dc8e21fbd5c015fa9817a39a2ef8fe778bbf83cece675a9dde31d4f253d51` |

#### 来源只有会话标识和事件时间

`4e0d862` 在 14 服务器复跑同一冻结开发池。对照和候选均使用 `cross_session_order="occurred_at"`，同一可见输入只省略来源的 `ordinal` 字段。沿用前 12 条可见用户消息的冻结选材，确定性地把它们全部提交为自述候选，比较 SDK 形成和分组。这里的分母是完整历史的来源样本，未调用模型判断关系或进行答题。

| 120 份历史 | 旧 SDK | 新 SDK | 保留序号，两版一致 |
| --- | ---: | ---: | ---: |
| 画像事实候选 | 1,410 | 1,410 | 1,410 |
| 能形成严格先后跨会话候选对的历史 | 0/120 | 120/120 | 120/120 |
| 不同时间的跨会话候选对 | 0 | 6,413 | 6,413 |
| 同一时刻的跨会话候选对，发布前排除 | 0 | 10 | 10 |
| 会话内候选对 | 0 | 0 | 1,157 |

两版有序号时逐历史摘要完全一致。新 SDK 在无序号时的跨会话候选与带序号时完全一致。各臂用时 1.383～1.762 秒。另用同一个回归测试复现旧版漏掉跨会话关系，新版保留不同时间的关系并排除同一时刻的关系，191 项 SDK 测试和五个接入示例通过。回放属于形成和排序检查，候选数不是有效关系数。

```bash
B="$HOME/best-memory-eval"
T="$B/receipts/profile-timestamp-only-bM4RGNze"
R="$B/receipts/profile-observation-time-m4y3tdQW"
export PYTHONPATH="src:benchmarks:$R:$B/product-e5-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
for arm in baseline checkout; do
  cd "$T/$arm"
  for input in without with; do
    "$B/omni-venv/bin/python" -P "$T/replay.py" "$B" "$input" \
      | jq -cS 'del(.seconds)' | cmp - <(jq -cS 'del(.seconds)' "$T/$arm-$input.json")
  done
done
```

`$T/replay.py` 的 SHA-256 为 `c2b33f8cef6572c267c9f3b13c22665fc333af47f5f92609ecb41f9fa77f30ca`，汇总 `$T/summary.json` 为 `f4028e551dcb0e45dd3dcd90dc1d924b3d1a874171042401146af630b1a65c8c`。

同一对 Git 检出还使用 `benchmarks/evaluate.py --tier l3 --rotation 2026-W51 --jobs 2 --evidence-only --panels locomo longmemeval-s` 比较了推荐装配。LoCoMo 和 LongMemEval-S 各 5 题，10/10 对的生效配置、题单、引用和区间、交付顺序及上下文摘要逐项一致。模型答题和裁判请求均为零。两次墙钟用时 49.009 与 28.413 秒，前后缓存状态与并发负载不同。原件位于 14 的 `receipts/profile-timestamp-product-regression-WZanrzSY`，`baseline/summary.json` 和 `checkout/summary.json` 的 SHA-256 分别为 `06a3f9f394fc3ae15749b6f07e5478b8af5a0036a79a7cc3b0e3bf2f346723a5` 和 `80e2344663929dc4716ed7dde4c84d32aa501e0d52bf5b11b8c35790c54a01e8`。

#### 逐对语义复核探针

在同一台 14 服务器，用同一个模型逐对读两条原话。请求提供先后关系，屏蔽原提案类别、题面和参考答案。19 对按固定种子打乱后送入一次结构化调用，耗时 3.857 秒。15 个合成正负例中 13 个分类一致。模型将两组相互矛盾但缺少明确更新的状态判成了变化。四组历史候选中，三组可明确排除的关系均被判为空，包含上一轮重复表达的节省开支偏好。另一个物品身份不明确的候选仍被判为冲突，单独保留，不计入 3/3。

该探针的验证范围是原话关系。历史部分复核少量已知误判，合成例检验基本关系语义。`R` 同上，在 `90e39f7` 的检出目录复核原始响应。

```bash
"$B/omni-venv/bin/python" -P "$R/relation_probe.py" "$B" "$R" --verify
```

| 原件 | SHA-256 |
| --- | --- |
| `relation_probe.py` | `84e3ae98502edc201cf332279f3cfe7be300d6c92fa397d52447d61f7698597d` |
| `relation-probe.json` | `a680da9c203ce2dba806e9c18e1d90741f2a8ba73323dc2fe5c2d5c661d2a24d` |

#### 发布前复核插件的形成对照

`de005df` 在 14 通过 SDK 接入 `profile.relation.review`。同一组候选在处理器内先形成提案，再检查父版本及来源。复核模型只收到原始自述和顺序，关系类别与原提案一致才发布。两臂重放前述四份 LongMemEval-S 开发历史的形成模型响应，38 条画像事实完全相同。按四份历史复用同一模型与 2,048 token 的形成上限，原提案的主题、类别以及参考答案均被屏蔽。

| 回放对象 | 提案数 | 保留 | 拦截 |
| --- | ---: | ---: | ---: |
| 自述原文缺少依据的历史关系 | 11 | 2 | 9 |
| 仍需确认对象身份的历史关系 | 1 | 1 | 0 |
| 合成有效更新 | 3 | 3 | 0 |
| 合成有效例外 | 3 | 2 | 1 |
| 合成有效冲突 | 3 | 2 | 1 |
| 合成无关或重复自述 | 6 | 0 | 6 |

历史部分的 12 条都是已在开发中发现的提案。人工判定只用于比较输出。这组材料缺少明确有效的历史正例，合成对照中的误拒也要计入。本轮通过 12 次历史复核和 1 次合成复核完成，含重建记忆共 4.655 秒。离线重放用时 0.407 秒，逐条复核提案、保留集合、配置摘要和调用输入摘要。14 上 170 项 SDK 测试通过，覆盖真实来源在首次生成与复核间撤回时拒绝外发。该能力显式启用。[Python 接入](../docs/guides/advanced.md#发布前复核关系)

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/profile-observation-time-m4y3tdQW"
S="$B/receipts/profile-selection-live-EDUIXq4C"
cd "$B/checkouts/evolution-de005df"
export PYTHONPATH="src:benchmarks:$R:$B/product-e5-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/omni-venv/bin/python" -P "$S/selection.py" "$B" "$R" "$S/selection.json" --verify
```

| 14 的原件 | SHA-256 |
| --- | --- |
| `selection.py` | `4375b6d51ad5692699bb2b557a7725e8bdb97c1dd0aba0353c6968a6c6292eb3` |
| `selection.json` | `01f145e1d108a5ecbde521f53ffab1f61cae4035ce8a433f28c93e3db936a58f` |

#### PersonaMem-v2 原生答题小样

同一提交在 14 上运行冻结 PersonaMem-v2 val 开发清单第 11～15 题，来自 3 份完整历史，各 271、213、263 条历史消息。两臂均使用高级装配、原生题面和选项顺序、同一模型、相同的 48,000 字符和 160 条预算。实验臂只启用发布前复核，逐次复用 9 次画像分类与 3 次形成提案，新增 2 次盲复核。

复核前共形成 5 条关联，复核后保留 1 条。两侧最终均向同一道题交付 1 条关联。4 道题的完整答题输入发生变化，双方 5 个答案均一致，各答对 1/5，0 胜 0 负 5 平。方向未显示答题收益，继续显式启用。召回 p50 分别为 126.427 和 127.116 毫秒。5 对全部有效，复用同题同请求省去 1 次答题，实际答题调用 9 次，无失败、无重试。墙钟 148.003 秒，按原生选项重放全部判分和 SDK 交付。开发小样的分母单独统计。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/profile-selection-persona-native-625RT7X5"
cd "$B/checkouts/evolution-de005df"
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$B/venv/bin/python" -P "$R/native.py" --root "$B" --output "$R/native.json" \
    --evolution --offset 10 --count 5 --replay
```

| 14 的原件 | SHA-256 |
| --- | --- |
| `native.py` | `b1fa301f45757a066055bad339d42b292879f4146cf3b55111013626bc6b2e27` |
| `native.json` | `547e6863004984936901b580dbd6a19d4e3423780e53f3a394528596da9dfa6e` |

#### 只放弃标签不一致的自述关系

14 在相同的批量形成输入上对照 `5437ca5` 和 `5229228`。第一对自述的依赖版本相同，模型依次给出 `change`、`exception`、`change`。另一对自述只有一个有效的变化提案。旧版报 `Conflicting profile relations`，该批发布 0 条。新版丢弃有争议的一对，发布另 1 条，回读时仍指向两条精确原文，重复消费没有新增修订。

在不修改任何保存的模型响应的情况下，复放前述四份 LongMemEval-S 开发历史。两版的 38 条事实、12 条关系提案及发布前复核留下的 3 条关系完全一致。另核对既有 15 组合成正负例，复核结果全部一致。两版均未请求模型，分别用时 0.702 和 0.654 秒。该轮验证批处理和正常输入的回归，未测答题。14 上 175 个 SDK 测试、36 个评估契约测试、Ruff 和 mypy 通过。

原件位于 `~/best-memory-eval/receipts/profile-isolation-ysmEAL29`。其中 `replay.py` 延用前述复核脚本，只在读取历史协议时单独核对当前与历史的提交。脚本 SHA-256 为 `77839157827ea3c4d9226887480db95d6cde3b67eb02d017c3a28eb302b4f23c`。`old.json` 与 `new.json` 的 SHA-256 分别为 `165dc000d749c831a7b763c9d30d788bdbbd777119b7eb3b03a8c5c43827b213`、`10d0bc7873970306ca20354aa5f4ac1af0af919594d3aa64b4399efff0e12359`。

#### 从同一发言提取多个可回读的画像事实

`f343eee` 新增可选的 `profile.span.review`。一条消息可形成多条事实，每条以精确来源版本及唯一连续引文定位。原文缺失、重复定位或同区间类别冲突时跳过该区间。画像整理器按不同发言的顺序关联，拒绝在同一发言的片段间推断先后。[SDK 接入](../docs/guides/advanced.md#从一句话提取多条自述)

在 14 通过 176 个 SDK 测试、36 个评估契约测试、Ruff 和 mypy。维持旧的整条自述 Reviewer 回放前述四份 LongMemEval-S 历史，确认 38 条事实、12 条关系提案和复核留下的 3 条关系均一致。未调用模型。原件 `~/best-memory-eval/receipts/persona-profile-spans-Z4xlxZqV/legacy-profile-replay.json` SHA-256 为 `381870a80fff2b788f033902faaf13386d2309c5f2c9dbfb06723c8b18e0397c`。

PersonaMem-v2 的开发对照从已登记开发清单固定选第 16～20 题。两侧使用相同高级装配和完整可见历史，候选只切换 Reviewer。保持原生选项、答题模型、记忆预算及判分。第一个任务形成阶段调用超时后保存了 4 次完整响应，未取得有效配对。原回执 SHA-256 为 `5d7fdac3ad718eb7bbd6609cf3e466e2ea896b2564e3f018705a30c888ee4aa2`。`54969cd` 的续跑在独立目录逐次校验已保存输入指纹，沿用原模型和请求，每次形成最多尝试两次，只有连接错误或超时允许重试。14 已完整复用 4 次形成响应并继续原生答题。

```bash
B="$HOME/best-memory-eval"
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
P="$B/receipts/persona-profile-spans-Z4xlxZqV/native.json"
D=$(mktemp -d "$B/receipts/persona-profile-spans-retry-XXXXXXXX")
args=(--root "$B" --profile-spans --offset 15 --count 5 --formation-attempts 2 --resume-from "$P" --output "$D/native.json")
"$B/venv/bin/python" -P benchmarks/advanced_persona.py "${args[@]}"
"$B/venv/bin/python" -P benchmarks/advanced_persona.py "${args[@]}" --replay
```

在线续跑沿用本页开头的模型服务与凭据注入方式。`--replay` 只读已保存的响应，复核所选原文、答题请求指纹和原生评分。首次超时和续跑的回执分别保留。

续跑取得 5/5 对共同有效，覆盖两份完整历史。两侧各答对 4/5，无胜负分歧。五题的实际答题输入均有变化，10 次原生答题无对照复用。形成共使用 12 次结构化响应，其中 4 次来自初次回执，8 次为续跑时实际请求。续跑没有额外的传输重试，耗时 229.105 秒，含形成、索引、召回和答题。另在移除凭据和服务地址后成功复算全部 5 对。

| 指标 | 整条自述 | 逐段自述 |
| --- | ---: | ---: |
| 形成事实 | 47 | 106 |
| 形成多条事实的来源版本 | 0 | 27 |
| 最终上下文交付事实的题数 | 2/5 | 2/5 |
| 交付事实总次数 | 4 | 3 |
| 交付总字符 | 239,932 | 239,880 |
| 原生答对 | 4/5 | 4/5 |

保留为可选 Reviewer。形成更多原文片段后，答题时看到的事实没有增加，现有配对也没有显示答题收益。续跑原件 `~/best-memory-eval/receipts/persona-profile-resume-eTncncWk/native.json` SHA-256 为 `583bc15514a095560caf5de02e15d157e8b392e86adf346495ffc81e7cb1c7b9`，协议指纹 `3d97d18357d984232f36b62dd747fa72adeab9fcd7c61314ed8ee01c9434b4a5`。

独立回放定位了形成与交付之间的差异。五题累计进入组装器的事实从 116 增至 257 条。逐段侧有 84 条未交付事实的原始消息出现在最终选择中，整条自述侧有 7 条。同一事实可能随不同请求计入多次。固定两侧各自的排序候选、预算与计费，仅试算关闭 `budget.compose` 的 `coverage`，整条自述侧的事实交付由 4 变成 7，逐段侧由 3 变成 11。反事实组装未送入答题，不能据此判断覆盖优先策略是否应该更换。原始路径的五题上下文和判分均再次通过离线复算。`placement.py` 和 `placement.json` 位于续跑目录，SHA-256 为 `a6e830273ed05b6274ce8971162d529d472927a302bbfd4bf8a00c772df6ab84` 和 `08c5508f97f72a456331d67f8c2853e2c9ffbf7d94abf476878d00ef8be7509a`。

#### 逐段自述的引文边界复核

14 上用同一条包含 `I moved to Rome.` 的输入对照 `92e8464` 与 [97d50ef](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/97d50ef17f2e2d7b6ffc76d421e614099567f04e)。旧版接收了 `moved to Rom` 和 `oved to Rome.` 两条截断提案，新版拒绝 2/2，完整自述仍可按原文区间读取。形成提示和模型响应保持相同。183 项 SDK 测试、37 项评估契约测试、Ruff 和 mypy 均通过。

另从原回执重放 2 份完整 PersonaMem-v2 开发历史和 12 份真实结构化响应，逐次核对请求摘要。只装配原有 Reviewer 和处理器，关闭模型调用和向量索引。两个版本各保留 47 条整段事实及 106 条逐段事实，逐条核对精确版本、正文和原文区间的摘要。旧版与新版在此形成复验分别用时 0.990 和 0.871 秒。原生整套答题入口发现当前高级装配与旧回执协议不同后拒绝重放，因此这里单独验证形成阶段，没有新增答题结果。

14 上的原件在 `~/best-memory-eval/receipts/profile-quote-boundaries-mqVrVNas`。`formation.py` 的 SHA-256 为 `67b61d4f5c83990eb0607f6ab6d3a3f5c8702e21d0c3f992299f97b8d6650507`，两版输出均为 `8039605417cef35d855a0f064b230c5d40cabd514c9a2b71660aa04eb691de6e`。按下列命令复算已保存的响应。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/profile-quote-boundaries-mqVrVNas"
cd "$D/checkout"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
for arm in before checkout; do
  PYTHONPATH="$D/$arm/src:benchmarks" "$B/venv/bin/python" -P "$D/formation.py" "$B" | sha256sum
done
```

#### 固定形成后按层轮转交付

沿用上述 5 题及双臂的既有形成响应，逐题重建实际交付。再在相同排序候选、来源覆盖策略、48,000 字符和 160 条限制下，仅试算 `budget.compose` 的 `balance_layers=True`。该选项按首次命中的层轮转取证，层内排名保持。没有调用模型或读取参考答案来选材。

| 形成策略 | 原版 → 轮转，事实交付次数 | 原版 → 轮转，不同来源累计 | 新增 / 缺失的来源 | 新增 / 换出的原始消息 |
| --- | ---: | ---: | ---: | ---: |
| 整条自述 | 4 → 116 | 282 → 380 | 114 / 16 | 9 / 23 |
| 逐段自述 | 3 → 138 | 285 → 397 | 119 / 7 | 13 / 36 |

两侧各有 5/5 题换选材，原先首条交付均保留。来源按一次召回去重，同一来源跨请求可多次统计。新增来源可以只通过派生片段出现。选材发生变化，原先的判分不能复用到轮转策略。结构化原件 `~/best-memory-eval/receipts/persona-layer-balance-UedIK195/balance.json` SHA-256 为 `939df25dd279d5ea1f3dbc0bd544eb2850ec52358589d1512734160ee0f32363`，重放脚本 SHA-256 为 `ea3f194ea05a965d819dca09896a61df5484bb24efc1092ed20c45d44f9946e6`。

对换出的原始消息，按新增事实的精确来源区间计算实际保留下来的字面内容。逐段侧 36 条被换出，新增事实覆盖了其中 29 条的部分或全部原文，完整保留 4 条，累计保留 3,084/21,470 字符及 120/710 个请求词出现位置。整条侧 23 条被换出，7 条有原文保留且均为完整保留，累计 1,171/18,054 字符及 31/392 个请求词出现位置。来源数、字面覆盖和任务所需证据是否保留是不同指标。审计复核了旧回执的全部 5 对，未调用模型。上述目录中的 `raw-retention.py` 和 `raw-retention.json` SHA-256 分别为 `1ea7c8b312de3ca08cb34321acda92408626c1fbd970eac94a2d3a921908926f` 和 `d76e67a49931fee91b98a035dc6ae0387179f3710ad52c28aa8fbd299c4858a0`。

另选既定开发清单第 21～25 题执行原生配对。双方使用同一批逐段形成请求和响应，校验形成事实的摘要相等，再比较轮转与原组装器。沿用上节环境，用新目录保存结果。

```bash
args=(--root "$B" --balance-profile-layers --offset 20 --count 5 --formation-attempts 2 --output "$D/native.json")
"$B/venv/bin/python" -P benchmarks/advanced_persona.py "${args[@]}"
"$B/venv/bin/python" -P benchmarks/advanced_persona.py "${args[@]}" --replay
```

`fe99897` 在 14 上取得 5/5 对共同有效，覆盖两份完整历史。两侧各形成 89 条事实，每组的事实摘要一致。6 次实际形成模型请求产生的响应按请求指纹共享，回执为双臂分别记录 12 个响应位置。五对原生答题的上下文均有变化，共 10 次实际模型请求，无失败或重试。在线耗时 170.278 秒，离线复核全部配对通过。

| 指标 | 原组装器 | 按层轮转 |
| --- | ---: | ---: |
| 原生答对 | 2/5 | 4/5 |
| 交付事实次数 | 3 | 124 |
| 交付完整原始消息次数 | 236 | 214 |
| 逐请求不同来源累计 | 239 | 338 |
| 总交付字符 | 239,934 | 239,882 |
| 召回 p50 毫秒 | 138.8 | 115.2 |

按层轮转取得 2 胜、0 负、3 平。此前整条画像的轮转试验判分持平。本轮是逐段画像的两份开发历史，另有上述离线原文损失，轮转维持按需启用。在线回执 `~/best-memory-eval/receipts/persona-native-layer-balance-rDzE0f6U/native.json` SHA-256 为 `c19d31bb1461b3f3aa93850e1ded64d33c33f1f6f57668ff1a015cdb529abdec`，协议指纹 `1518124084355438076da53f852a5f8b83ed73307aeea57a27cba8a4e3097302`。

在[有技能和成功示例的 ALFWorld 开发历史](agentbench-alfworld-examples-dev-report.md#按层轮转的离线交付对照)上实测，120/120 个首轮请求逐字一致。该路径的技能和示例各用独立检索通道，倒数名次融合已实现交替选材。画像实验的收益尚无跨任务复验支持。

##### 换一组开发用户并恢复截断的形成响应

第 26～30 题沿用同一份冻结清单。覆盖 3 份完整历史，与清单前 25 题无用户重合。两侧仍共享逐段事实，只比较轮转和原组装器。答题模型、原生选项、评分和 48,000 字符预算保持一致。

第一次运行已完成 3 对，保存 9 个形成响应位置。在后续历史，结构化形成输出达到 2,048 token 上限而截断。续跑保持 `fe99897` 的形成与召回配置。恢复检出只带入 [85d2465](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/85d2465c47eae1ea56cc9cac78fdf5c70c71a5d0) 的模型适配器文件，以及 [93a9d42](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/93a9d42e488339356583783a97c6090904ce389c) 的评估入口。主请求仍为 2,048 token。达到上限且无法解析时，同一请求最多用 4,096 token 补试一次。两侧复用同一结构化响应，已完成的配对按原生输入指纹复用。直接切换到新的产品 SDK 时，续跑入口在发请求前拒绝了配置差异。

续跑完成全部 5 对并独立复算。原组装器和轮转版均答对 **3/5**，0 胜 0 负。5 对实际交付均改变，事实交付从 4 次变成 93 次，完整原始消息从 199 次降至 175 次。总交付字符分别为 239,837 和 239,910，召回 p50 分别为 131.888 和 141.555 毫秒。两侧形成摘要逐组相同，核对了旧回执的 3 对已完成样本与 9 个形成响应位置。

最初运行用时 210.913 秒。续跑用时 262.361 秒，新增 3 个实际形成响应，通过 4 次服务请求获得，其中 1 次耗尽 2,048 token 后用 4,096 token 恢复。另完成后 2 题的 4 次原生答题请求，无新增答题重试。本次轮换没有复现前一组 2 胜的信号，继续保持可选装配。

```bash
B="$HOME/best-memory-eval"
I="$B/receipts/persona-layer-balanced-offset25-Umbt05rq"
F="$B/receipts/persona-layer-balanced-adapter-resume-qORoGhTh"
cd "$F/checkout"
export PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
args=(--root "$B" --balance-profile-layers --offset 25 --count 5 --formation-attempts 2
      --formation-retry-max-tokens 4096 --resume-from "$I/native.json")
env -u BEST_MEMORY_API_KEY -u MODEL_ENDPOINT "$B/venv/bin/python" -P benchmarks/advanced_persona.py "${args[@]}" \
  --output "$F/native.json" --replay
```

恢复检出的提交为 `5a96d7a7102125acf90fbfc18904f16ce63187a0`，树摘要为 `6269908fec8417fe8c08dd7cb619fe5aaeddeb0e`。中断回执 `$I/native.json` 的 SHA-256 为 `69e858787108a7e3bc132594d5342fca6a90abf053813a9414fa161930082f08`。完成后 `$F/native.json` 的 SHA-256 为 `6d1f548e97a83ba01820f56fb27671ba7946de1c9ce494f3cb7a5341719ab554`，协议摘要为 `539b74ed92d99b858f3b6320f028cd5fdb25e11a50463325bc53f202c46a129e`。

#### 交错写入的会话批处理

`983497a` 在同一消费批按可信会话标识组织画像输入。14 上用两个会话交错写入三条消息，旧版向确定性模型替身发出 3 次请求，新版 2 次。新版从 3 条消息形成相同数量的事实，每条事实仍回指原消息的精确版本。新回归测试在旧版复现了分组差异，在新版与另外 176 项 SDK 测试一同通过。[接入约定](../docs/guides/advanced.md)

用新版复放上节的两份 PersonaMem-v2 历史，共 5/5 对、12 个形成响应位置全部核对一致。原始形成请求指纹、实际交付、答题输入和原生判分均保持一致，没有请求模型。20.907 秒完成复核。14 上的 `~/best-memory-eval/receipts/profile-session-grouping-7nRbrXyV/persona-replay.json` 是离线复核的输入副本，仅改协议中的提交与相应指纹，SHA-256 为 `152c4747f86f2206d6ee8d99862eb84e3ae45ca61099739d6306d8fb2396df92`。在 `983497a` 使用上节的 `--replay` 命令，把 `--output` 指向该副本。原生回执摘要保持 `c19d31bb1461b3f3aa93850e1ded64d33c33f1f6f57668ff1a015cdb529abdec`。

#### 同一会话的多参与者画像

[039fab4](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/039fab46aa9bebed19e5fbcecec33f3ed479fe6e) 允许一个画像 Reviewer 接收多个由宿主声明的发言人。同一会话的发言按参与者分批，模型只返回消息编号及逐字引文。事实沿用精确版本与原发言人。这次改动保留高级装配原先单发言人的默认配置。[配置示例](../docs/guides/advanced.md#为同一会话中的多位参与者形成画像)

在 14 取冻结 LoCoMo 开发清单最早出现的五份不同历史，各取一道题。只对各自已交付的前八条完整消息尝试形成画像。对照按宿主记录中的首位发言人形成，候选纳入同一份可见历史里的两位参与者。两侧仍以同一份 48,000 字符预算内的冻结正文为起点，向原文末尾附加可回读的画像引文。形成没有读取问题、题型和标注，答题与判分沿用 OmniMemEval 和同一 Qwen。两臂相同的形成请求按输入指纹复用。

| 项目 | 单发言人 | 双发言人 |
| --- | ---: | ---: |
| 形成及交付的画像事实 | 19 | 32 |
| 实际交付字符 | 155,850 | 157,209 |
| 原生答对 | 5/5 | 5/5 |

五份历史都交付了两位发言人的画像。单发言人侧的 19 条事实在另一侧逐份保持相同，另增 13 条。58 个形成响应位置复用了 21 个完全相同的请求。剩余 37 个响应由模型实际生成。五题的答题输入均改变，其中 1 题回答正文不同，双方判分一致。10 次答题、10 次裁判，无失败，阶段合计 88.587 秒。该轮验证了真实会话中的归属和出处，并未观察到答题分数变化。

[18fc0c2](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/18fc0c285d36a82ae4f98a4081232ddfe5d32a24) 修正了分组键和输入批次共用变量导致的静态类型检查失败。14 上 197 项 SDK 测试、37 项评估契约测试、Ruff 与 mypy 均通过。另用同一版重放上面的五题、37 个形成响应及 10 份原生答题交换，配置、原文区间和判分均通过核对。两份 PersonaMem-v2 的单发言人完整历史和 12 个既有形成响应继续匹配原始摘要。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/profile-multiple-speakers-2cnaV720"
F="$B/receipts/profile-multiple-speakers-fixed-Ix0yFGo6"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
(cd "$D/checkout" && "$B/omni-venv/bin/python" -P "$D/native.py" "$B" "$D" audit)
(cd "$F/checkout" && "$B/omni-venv/bin/python" -P "$D/native.py" "$B" "$F" audit)
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/native.py` | `397ab393dc37a49ae1e6a16432be2ac9aafdff0fabba1273deab86c8ab5f858a` |
| `$D/native.json` | `9ec35bad0635a8efffd022a8f53e54f431f6403883c0463327f9c702f064c912` |
| `$D/native-audit.json` | `3092e842deba39828db28088ca45e134f15ed43a2ba8651081032257c159b660` |
| `$D/persona-formation.json` | `8039605417cef35d855a0f064b230c5d40cabd514c9a2b71660aa04eb691de6e` |
| `$F/native.json` | `fc1f3cf1224a6b9cd7961587d586091a0cb344f558e9118f736fec5bd85cd58b` |
| `$F/native-audit.json` | `62b0c768b3a0f1b2c65577aef29420618424bddfaf1566db8e02e0d1e29498e5` |
| `$F/tests.log` | `341e96a565324e863f1b91deac7cca81fb51005e8135d7ae3d78faf038764d0c` |

`$F/native.json` 是离线核验副本，只将协议中的 SDK 提交字段改成 `18fc0c2`。实际答题原件仍在 `$D`。

##### LoCoMo 轮换开发历史与稳定参与者 ID

在 14 从同一冻结清单排除首轮的五份历史，另取三份历史各两题。两侧继续使用同一份冻结原文、相同的前八条完整消息上限、OmniMemEval 原生答题和原生判分。六对全部有效，两臂均为 **4/6**，0 胜 0 负。双人侧交付 30 条画像事实，单人侧 19 条，实际交付字符从 175,833 增至 176,905。3 题的答题上下文改变，其中 1 题同时交付了两人的画像。66 个形成位置复用了 28 个相同请求，实际生成 38 份结构化回复。12 次答题和 12 次判分均完成，运行用时 212.898 秒。两轮共覆盖八份不同开发历史，均未观察到原生答题分数增益。

[284e57e](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/284e57e94f7bbde644f8a8cab3352a9175503c62) 允许连接器将显示名和稳定参与者 ID 分开。14 上的回归覆盖同名异人、同人改名、缺少 ID 的消息以及跨改名前后的演化链接。同一 SDK 的 198 项测试、37 项评估契约测试、Ruff 和 mypy 均通过。用六题轮换原件做离线复验，将所有消息显示名替换为同一个字符串，并在定位字段保留可信参与者 ID。画像源版本、区间、分组、两臂上下文和 12 份原生交换均匹配原件，无新增模型请求。两份既有 PersonaMem-v2 历史的 12 个形成响应也保留原有摘要。此处验证的是身份与证据契约，轮换结果仍属于开发评估。[连接器接入](../docs/guides/advanced.md#为同一会话中的多位参与者形成画像)

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/profile-participant-rotation-ZKaEb2n2"
D="$B/receipts/profile-actor-locator-TUjXg36J"
F="$B/receipts/profile-multiple-speakers-fixed-Ix0yFGo6"
P="$B/receipts/profile-quote-boundaries-mqVrVNas"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
(cd "$F/checkout" && env -u BEST_MEMORY_API_KEY -u MODEL_ENDPOINT \
  "$B/omni-venv/bin/python" -P "$R/native.py" "$B" "$R" audit)
(cd "$D/checkout" && env -u BEST_MEMORY_API_KEY -u MODEL_ENDPOINT \
  "$B/omni-venv/bin/python" -P "$D/identity_replay.py" "$B" "$D" audit)
(cd "$D/checkout" && "$B/venv/bin/python" -P "$P/formation.py" "$B")
```

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `$R/native.py` | `3742b8500cf76bba742ce857085c0752cff91ec748e046cdd399ce33a29a6c60` |
| `$R/native.json` | `51ade2d918b43b22d68f95f4b7cfbb37bcfd4f5e339d54ed10e0525c0e4b291f` |
| `$R/native-audit.json` | `61f364aa4c9a268174418f753d4c7c2856f13164853a53612f07bdea05030819` |
| `$D/identity_replay.py` | `958eb4161b66ccbd50a092afc7845d5b90aefdcf3a4dd68490ac5cb04bf0020a` |
| `$D/native.json` | `3991e1cfb3b0e34b78dcca917d6fe64e8188d9719869dde62971d3b31e8f9f89` |
| `$D/identity-audit.json` | `1a7b423bce1ac146d5f37c9add973915e3f1fa639f0b419ff6f284c65b05692f` |
| `$D/persona-formation.json` | `8039605417cef35d855a0f064b230c5d40cabd514c9a2b71660aa04eb691de6e` |
| `$D/verify.log` | `f11c3451084225f405cb48643a7ccec7df51d0e6651ec7d918420c70f89f8a2d` |

`$D/native.json` 为身份复验用回执副本，更新协议内的 SDK 提交和复验脚本摘要，保留原件的模型响应和实际交付摘要。

#### 忙碌空间里的画像历史回看

[4cd2d97](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/4cd2d9716f15b4c735e2eebc8ae49c6ed34a8890) 为 `profile.evolution` 增加可选扫描上限。候选按本批涉及的主体和会话保留旧画像版本。[2b0d603](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/2b0d6035123d9308bc80a5ff898d9dc07027b71b) 验证会话内组和跨会话组使用各自历史名额。14 上用 SDK 的写入、整理和回读入口验证，原始扫描上限不足时不继续扩大，匹配的两条自述可形成关联，重跑不会重复发布。200 项 SDK 测试、37 项评估契约测试、Ruff 与 mypy 均通过。[配置与插件契约](../docs/guides/advanced.md#跨批次关联自述)

用前述已冻结的四份 LongMemEval-S 开发历史复查变化范围。保持原有 38 条已接受画像事实、完整 1,975 条可见消息和相同到达顺序。按原顺序重建事件，在已分类事实的来源写入后执行整理。两臂相同设置跨会话并按来源时间排序。对照回看 100 条原始变更，候选最多扫描 1,000 条变更并为每个匹配组保留至多 100 条旧画像。只捕获本可送给模型比较的输入，返回空提案以单独验证组对，未调用模型。

| 开发历史 | 已归档画像事实 | 对照可比较的证据对 | 候选可比较的证据对 |
| --- | ---: | ---: | ---: |
| 470 条消息 | 10 | 28 | 45 |
| 483 条消息 | 11 | 15 | 55 |
| 516 条消息 | 9 | 15 | 36 |
| 506 条消息 | 8 | 9 | 28 |
| 合计 | 38 | 67 | 164 |

四份历史里的原有证据对全部保留。对应组输入从 34 次增至 51 次。这反映了后续形成的调用机会和处理成本，具体关系仍须分类和答题验证。两次复放合计分别为 5.235 秒和 4.729 秒，逐个比较请求摘要和去重后的父证据对，输出一致。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/profile-scoped-history-U9QcrQCR"
S="$B/receipts/profile-scoped-native-MargT9rO"
P="$B/receipts/profile-observation-time-m4y3tdQW"
cd "$S/checkout"
export PYTHONPATH="src:benchmarks:$P:$B/product-e5-deps"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
"$B/omni-venv/bin/python" -P "$D/history.py" "$B" | cmp - "$S/history.json"
```

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `$P/formation.json` | `485a4b0b52f3b75bc95574b0ade02cb617b2556999fa2bff7d87e9ce88128001` |
| `$D/history.py` | `e4883a0a2f243502ac97f085ef8d5cbbb09d0320d7943dd30138cd0bcec0dabb` |
| `$S/history.json` | `7b9bd04d783b8c69ec413c0f53283dd3a2282309dc1b70f09b7e0e2e27a1a33b` |
| `$S/verify.log` | `f9304d03ee6fcc850b924ba600e5062ff2cb3057aa7c0dbb1ee49bf92c858551` |

##### 同批原生答题

在 `2b0d603` 使用上述四份开发历史各一道原题，真实调用同一 Qwen 整理。两侧使用同一份冻结召回原文。两侧先按原交付顺序保留同样的整段前缀，原文上限 46,000 字符，再在 48,000 字符总预算内加入本侧形成的关联。形成阶段不读取问题、参考答案、题型和标注。答题和评分沿用 OmniMemEval 原生函数，两侧共 8 次答题及 8 次裁判。

| 指标 | 原始日志回看 | 按主体和会话回看 |
| --- | ---: | ---: |
| 形成并发布的画像关联 | 14 | 18 |
| 答题实际交付的画像关联 | 12 | 13 |
| 交付字符合计 | 189,152 | 189,867 |
| 原生答对 / 共同有效 | 3/4 | 3/4 |

4 对的上下文和回答文本都改变，0 胜 0 负。85 个形成调用位置复用了 21 次相同输入，实际生成 64 份结构化响应。形成及重建用时 22.246 秒，总用时 150.690 秒，无失败。另在移除模型凭据和地址后重建交付，核对 8 份原生答题与已有裁判交换。该小样仅覆盖既有开发历史，额外的形成调用和关联未带来答题分数增益，按主体回看的配置继续显式启用。

沿用上方 `B`、`S` 和 `PYTHONPATH`，在 14 的 `$S/checkout` 执行：

```bash
env -u BEST_MEMORY_API_KEY -u MODEL_ENDPOINT \
  "$B/omni-venv/bin/python" -P "$S/live.py" "$B" "$S" audit
```

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `$S/live.py` | `f89f4f236947867e8e83123ddf56077c67e26545170b7ad652dec7049151eda7` |
| `$S/formation.jsonl` | `37477fb865146fdb4730c2419523e00b9d68f48901411cde534bfe878813fb43` |
| `$S/native-pools.json` | `f7e421319ebb6c6be9afa18e417e8d4d51d99e4d22b5415e92efa2f3ac11a069` |
| `$S/native.json` | `78081b109cd2bfbd140bdb4cdd9c51550a5184079203fd45427cf5f0906bb9e8` |
| `$S/audit.log` | `329c38a2212ff9b303b55914bdac234677e46735de65cac3e0f3a8b3361bd857` |

##### 关联中的两段原话时间

[86640c5](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/86640c581cc39de5bbc799f621b0f061ae80c03d) 允许宿主在画像关联中交付两段原话各自的来源时间。14 上复用上轮 LongMemEval-S 四份完整开发历史和按主体、会话回看的形成响应。两侧均离线复放 51 个形成调用位置，得到同样的 18 条关联。对照沿用原关联正文，候选仅多呈现两项原消息时间。原文上限仍为 46,000 字符，先按添加时间后的成本确定放得下的关联，两侧据此使用同样的 12 条关联和顺序。12 条均有两个原消息时间，其中 4 条的两端日期不同。总交付字符由 189,311 增至 190,535，均符合每题 48,000 字符预算。SDK 逐条核对时间来自相应的来源版本。

四题均按同一 OmniMemEval 原生流程重新答题和判分。加入时间前后各答对 **3/4**，0 胜 0 负。四题的实际输入与答复正文均发生变化。8 次答题和 8 次裁判全部有效，答题及判分用时 84.942 秒。离线审计复算全部 8 份原生答题交换。该开发复验使用同一批已接触的历史。时间字段继续按需启用。

14 上 200 项 SDK 测试、37 项评估契约测试、Ruff 和 mypy 通过。新版对 LoCoMo 三份轮换历史复算 38 份形成响应和 12 次原生答题交换，六对的输入与判分均通过核对。两份 PersonaMem-v2 历史的 12 个已录制形成响应继续匹配原摘要。这两项复算未启用时间字段，未调用模型。

沿用上方 `B`、`P` 与 `PYTHONPATH`，使用以下检出复算：

```bash
T="$B/receipts/profile-observation-delivery-k8guI0Ve"
cd "$T/checkout"
env -u BEST_MEMORY_API_KEY -u MODEL_ENDPOINT \
  "$B/omni-venv/bin/python" -P "$T/timestamps.py" "$B" "$T" audit
```

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `$T/timestamps.py` | `169a947f6e58fcfc68589676f57ff2e55c4e8cdda07fd3428159aff34598281d` |
| `$T/pools.json` | `b651c02642b2903ba1094f7a162aff20ff902aba419d51cac7de984406d28982` |
| `$T/native.json` | `5556b06eae55398d2d136a9dc697665850ac2a6603ba65c780a17a561a20b78e` |
| `$T/audit.log` | `3a52c5c33dc291bf7bda24b31016e90da468cd5c17b4dc0bc0ff3e26a0dc34c3` |
| `$T/verify.log` | `54902687762e6649ae57ce7a964d796f00c45fe24aaef2ff3ea38c0b2b53daab` |
| `$T/locomo-replay/audit.json` | `f1ef5a39c2ec57985f2fb1d342c5d45d5d81534b23234e75282b6031e97928fb` |
| `$T/persona-formation.json` | `8039605417cef35d855a0f064b230c5d40cabd514c9a2b71660aa04eb691de6e` |

#### 恢复分组边界外的可比较自述

2026 年 12 月 16 日在 14 服务器对比 `93e2d07` 与 `d9bf7e72beac8285d966f8cf862411121d7907fe`。复用同一批 LongMemEval-S 开发历史及冻结选材，每份历史最多 12 条已交付的用户原话。固定分类探针把这些原话全部提交为候选自述。按宿主提供的观察时间重放，模拟每次只进入一条新自述；此前同一历史的自述作为已核验的回看依据。逐次检查预算内是否至少有一条不同会话、不同时间的在前依据，再核对它是否和本条自述实际进入同一整理输入。题目、答案、标注和判分均未参与候选形成或判断。

| 单组正文预算 | 有在前依据，可比较的新自述 | 原分组实际交给整理器 | 补齐后实际交给整理器 | 恢复涉及的完整历史 |
| --- | ---: | ---: | ---: | ---: |
| 16,000 字符 | 1,177 | 1,174 | 1,177 | 3/120 |
| 4,000 字符 | 1,157 | 1,087 | 1,157 | 53/120 |

120 份历史逐份核对，两侧分母相同，没有失去原本已有跨会话比较机会的历史。回放用时 1.841 与 2.058 秒，没有调用模型。这是整理输入覆盖，不能衡量新增关系的语义正确性或答题收益。改动只在原组无法比较时为新自述补入一条预算内的在前依据，原先可比较的组仍按原有路径执行。[配置与先后契约](../docs/guides/advanced.md#跨批次关联自述)

另用[观察时间形成检查](#会话重编序号时按可信时间整理)中四份历史的已归档模型响应重放真实形成。逐条核对 38 条自述、9 条会话内关系和 3 条跨会话关系的正文与来源，结果与原件一致。原回执的设置指纹属于其原检出，跨版本复核固定形成输入、模型协议和保存响应，逐条核对输出。14 上 208 项 SDK 测试、40 项评估契约测试、Ruff 与 mypy 通过。新增集成用例使用旧版 SDK 时丢失关系，使用新版时发布精确的两段出处，重复消费没有重复发布。推荐配置继续使用原有装配。

同时用 `a107398` 和 `d9bf7e7` 在 14 运行 `benchmarks/evaluate.py --tier l3 --rotation 2026-W51 --jobs 2 --evidence-only --panels locomo longmemeval-s`。LoCoMo 和 LongMemEval-S 各 5 题，生效配置指纹和冻结题单相同，10/10 对最终引用、原文区间、顺序和正文摘要逐项一致。两次墙钟为 52.436 与 43.654 秒，均无答题或裁判调用。原件目录 `profile-groups-product-OEZbpfpz` 下，`before/summary.json` 和 `after/summary.json` 的 SHA-256 分别为 `94d89c654fb318798160dd9218fc399a3983d61da56bce0c43d8c269b2e47c80` 和 `0a01e5dc0d1070d9b72827d5d8d4e021617fecf58633b770ab2bace3affdcbe1`。

在 14 上重新计算，沿用冻结开发回执。原件目录和分组检查如下。

```bash
set -eu
B="$HOME/best-memory-eval"
A="$B/receipts/profile-group-budget-7M5PsWel"
P="$B/receipts/profile-observation-time-m4y3tdQW"
D="$B/receipts/profile-groups-d9bf7e7-oiSQ2lzY"
OLD="$B/receipts/contextual-ranker-93e2d07-TqlEZR2p/checkout"
O=$(mktemp -d "$B/receipts/profile-groups-recheck-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$P:$B/product-e5-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
V="$B/omni-venv/bin/python"
(cd "$OLD" && "$V" -P "$A/audit.py" "$B") > "$O/baseline.json"
cd "$D/checkout"
"$V" -P "$A/audit.py" "$B" > "$O/candidate.json"
env -u BEST_MEMORY_API_KEY "$V" -P "$D/formed.py" "$B" "$P" > "$O/saved-formation-audit.json"
for side in baseline candidate; do
  ref="$D"
  if [ "$side" = baseline ]; then ref="$A"; fi
  jq -cS 'del(.seconds)' "$O/$side.json" | cmp - <(jq -cS 'del(.seconds)' "$ref/$side.json")
done
cmp "$O/saved-formation-audit.json" "$D/saved-formation-audit.json"
```

| 文件 | SHA-256 |
| --- | --- |
| `$A/audit.py` | `d83e38e4910df005007faef6668cab5f3ad7f26cda6c001a1f70e218f3e5ccb8` |
| `$A/baseline.json` | `259cc55465305b98096209c255dda0527fda38e90ee4e3195d7d1e6753440f61` |
| `$D/candidate.json` | `2a6528a4c4c27ec120851e982e14b8b8e48ffeedf2e9590e84661c7d645bbea3` |
| `$D/formed.py` | `2c87f9b6fd2b6813f0051460500f39dab97e2d193d724fc92ff1fa95d7fb9006` |
| `$D/saved-formation-audit.json` | `b05b8c228cee4a16d0d3acdb00cfc50aae3164ace1bed629a900d33e4114c6eb` |

#### 用原话重合选择边界外的在前依据

`6b104f8` 在分组边界的原有补入步骤增加可选的 `bridge_by_lexical_overlap`。候选按两条原始自述的共享词比例选择预算内的在前依据，得分相同沿用时间最近规则。比较组数量、时序限制、精确来源和原模型判断不变。

14 使用上述 120 份 LongMemEval-S 开发历史复算，每份历史仍用相同的已交付用户原话。每个预算下回放 1,290 次增量观察。16,000 字符时两臂均产生 1,796 次整理输入，仅 2 份输入更换了在前自述。4,000 字符时两臂均产生 1,772 次输入，其中 56 份输入发生变化，涉及 46 份历史。组批复算用时 4.360 秒，无模型调用。

按冻结历史顺序取前五份受影响历史在 4,000 字符下的首个变化组，分别用同一模型执行原生结构化整理。两侧都完成 5 次请求，均未形成关系。10 次请求实际用时 4.269 秒，离线重放逐条核对了 10 次输入和模型响应。这个样本只检验更换旧自述后的形成行为。策略保留为显式选项，本轮没有启动下游原生答题。

14 的原件路径为 `$B/receipts/profile-overlap-bridge-vkhF2AaB`。233 项 SDK 与 HTTP 测试通过。`run.sh` 执行分组复算；`run-formation.sh` 保存在线配置和离线复核命令。仅复核已归档形成时执行其 `audit` 子命令。

| 原件 | SHA-256 |
| --- | --- |
| `group-audit.json` | `00911254397f901a4f7cc9462767111139c179e3f6fa40a6798879012972e26a` |
| `native-formation.json` | `c1902e927b682fae1b6beeb476d7bdb827189fe09ecf864fc1aa26dab6f7eff9` |
| `native-formation-audit.json` | `14d10f2f8e7a2942f200f36b851d854da44695074f47d9616f24e1bdb7322641` |
| `formation_pair.py` | `274f87b532d87ffe100457c334c25fb8d76c9875bf10db4c95b90d1796dbb41b` |

#### 在已有可比较组时补入更相关的旧自述

`17fcde7` 扩展可选的 `bridge_by_lexical_overlap`。若新自述已有可比较的组内依据，组外依据必须共享更多相对词汇，才追加比较组。主体、时序和预算规则沿用原整理器。模型仍负责区分更新、例外与冲突。现有 Advanced 默认未启用此策略。[装配参数](../docs/guides/advanced.md#跨批次关联自述)

24 从两批经复核的公开 Persona 开发历史读取 20 份持久化快照，核对 511 条已有画像事实。固定增量重放顺序，每轮只向整理器交付当时已出现的事实。16,000 字符时两臂均为 757 组。4,000 字符时从 757 组增至 846 组，89 个增量输入新增比较，涉及 14 份历史。原比较组全部保留，离线回放 1.69 秒。这里统计模型可比较的输入，原生形成质量和最终答题需另行验证。

按历史固定顺序，在最先受影响的五个不同历史上各执行一个新增组。实际 5/5 次 Qwen 返回并核验，原生 Curator 产出 **0 条关系**。离线重建了全部五份请求和原始声明。当前证据仅支持按需配置，继续考虑能识别同一偏好、适用条件和对象的证据选择。

收件目录为 24 的 `$B/receipts/persona-profile-cross-batch-0NNrvK2y`。`groups.json` SHA-256 为 `8b02f56c4d17c9a2cb0f23b933f5f67e8f537dc1f907e09a07800bd442f2a913`，回放脚本 `audit_groups.py` 为 `f779e6f4ddcb8a787f319be60624ae9d2ceec97997763c0ef1a7845d50b66e55`，原生回执 `native-bridge.json` 为 `b7156d87c3549004f0ef0897f6588d0b483a6558d4c967678fc163434a5a620a`。SDK 运行 248 项，其中 3 项跳过，79 项评估契约通过。

## 批量经历的逐字出处

`48b6428` 在 14 上从 LoCoMo 已冻结的开发清单按首次出现顺序选 5 个不同历史，每份只把第一个完整会话的原始消息交给 Reviewer。模型用同一 Qwen、温度 0、关闭思考、4,096 token 发出 5 次形成调用。未使用问题、答案、判分或出处标注。对照和候选使用同一份已保存的模型提案，共 32 条经历和 44 个直接来源版本引用。候选给所有 44 个引用附上可回读区间，经历的正文和来源版本均与对照一致。

44 个原文范围合计 3,436 字符，对应完整来源合计 5,164 字符，此处是坐标跨度统计。模型形成和两侧验证用时 43.786 秒。独立回放在 0.406 秒内重建全部提案、来源和区间，无模型调用，并检查白名单限制与精确来源撤回。定向回归覆盖同一来源多段引文，以及无法唯一定位引文时淘汰提案。SDK 全套 191 项测试、Ruff 和 MyPy 均在 14 通过。该样本核对形成与来源契约，未测答题。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/batch-episode-source-spans-pCxr9JkP"
cd "$D/checkout"
PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 \
  "$B/omni-venv/bin/python" -P "$D/formation.py" "$B" "$D/formation.json" audit
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/formation.py` | `a46aab9fef8521ab14f1fbf89ff9926d737378491784900739b2d951eeeba1e1` |
| `$D/formation.json` | `10960bc38ab3298cb7b43a200ac8805e5424937e913874139a0a752927c7e1ea` |
| `$D/audit.json` | `972edb696d4b1ab7ce8ba5d8a03e4c4a8ef3bef0aae8d8cb8753c4aa5955f44e` |
| `$D/tests.log` | `49197c2d7bc7c18ec0610b37687d454c1ef262b1b8a2bfdc5d80536a7d9b26fb` |

### 批量经历的时间来自最新原始事件

`c8307c0` 修复了来源乱序写入时，批量经历把最后收到的旧消息当成最新事件的问题。所有直接引用都有时间时，SDK 从最新一条原始事件取得时间和说话人。模型输入、出处顺序、精确版本及原文区间沿用原协议。使用限制单独保留发出请求的实际来源与时间。这一修复用于新形成的经历，已保存的历史经历仍带原时间。

14 上固定 LoCoMo 4 份历史和 LongMemEval-S 5 份历史，复用 53 和 364 个已保存的形成响应。对可核实唯一最新事件的多来源提案，逆序传入同样的原始引用，并核对最晚事件的时间、说话人及完全相同的原文区间。LoCoMo 有 6 个这类提案，旧版逆序读 **0/6** 正确，新版 **6/6**。LongMemEval-S 这 5 份历史没有符合该条件的多来源提案。按原顺序回放时，两份面板各 5 次召回的正文、引用和区间与原回执一致。全部为离线形成和交付验证，模型调用为零。

14 的 SDK 测试 229 项中通过 226 项、跳过 3 项，51 项评估契约、Ruff F 和 mypy 通过。以旧版重跑同一回归时，模型提案仍通过原文核验，但经历落在补录的旧时间上。两版对话回放总用时分别为 38.596 和 34.617 秒。原件在 `$B/receipts/batch-episode-event-time-Ujv6sCFZ`，沿用对话回放的 Python 环境，分别从该目录下的 `before` 和 `repo` 检出执行 `$B/omni-venv/bin/python -P "$D/replay.py" "$B" "$OUT" "$PANEL" audit`。输出目录 `OUT` 预先放入相应的 `*-formation.json` 和 `*-baseline.json`。脚本和汇总 `verified-comparison.json` 的 SHA-256 分别为 `016cae41b454d3b072d3dabe5126d574627d7ff84da43825672ce47da50262d7` 与 `f548504699fe43c5e7014d37a2069416a29a0c7da8517cb91ecabfb292d8ce88`。

### 模型经历的主体按词界核验

`6e6f600` 在单条和批量经历形成时核验主体。接受直接出处的发言人 ID，或原文中两端符合词法边界的完整名称。两种入口的旧版本均能通过截断名称的反例；新版拒绝这类提案，保留完整名称和发言人 ID 的正常路径。

在 14 上对比新旧 SDK，复用 LoCoMo 4 份、LongMemEval-S 5 份完整开发历史，以及 417 份冻结的批量形成响应。两臂分别接受 470 和 1,124 条提案，两份面板共 10 份交付的正文、引用及区间逐项一致。LongMemEval-S 中已有 5 条在两臂均因主体无出处被拒绝。这批响应中没有仅凭词内部分匹配通过的主体。前后回放合计用时分别为 34.827 和 33.840 秒，外部模型请求为零。

14 上 SDK 测试 230 项，通过 227、跳过 3。51 项评估契约、Ruff F 和 mypy 通过。原件位于 `$B/receipts/verified-episode-subject-BJqkV7En`。沿用上节回放命令，把 `D` 指向本次目录，`TREE` 对应 `before` 或 `repo`，`OUT` 对应 `before-replay` 或 `repo-replay`。独立复核文件 `verification.json` 的 SHA-256 为 `dbf5b998e0b27fa3423011206783f929a3785ca055d737085b0dfe0db4fff57d`。

### 二次检查未形成自述的发言

在 24 从三份完整 PersonaMem-v2 公开开发历史复查 **87** 个原生配对及 SQLite 对应的形成与交付归档。原生 MemOS OSS 独胜 **13** 题，其中 **12** 题能唯一定位标注对话片段，含 **22** 次标注用户发言。Advanced 完整交付 **9** 次原话，另外 **13** 次没有直接入模。未交付的 13 次中，12 次在该历史的自述事实库没有对应来源，1 次已有派生事实进入候选但未交付。标注用于事后定位对话，是否存在明确自述仍按原发言判断。离线回执 `persona-profile-stage-hpM47PoC/stages.json` 的 SHA-256 为 `021bb53a75d2e32dae44ea62e4153da79449e696567b042f2175870eb0ed1476`，同目录 `audit.py` 可独立复算，模型调用为零。

`bd744c2` 为画像形成加入 `review_unselected_reports`。选配只追加一次未形成有效自述的发言复查，沿用相同类别、原话、权限与版本核验。复查和首次提案按原消息位置合并，沿用一次性提交的消费契约。24 上 286 项 SDK/HTTP、124 项评估契约通过。[接入配置](../docs/guides/advanced.md#后台检查未形成自述的发言)

端到端验证在 24 使用三份已经接触的完整历史，每份四题。取样由预先固定的完整历史摘要、题目身份及种子决定，排除上一轮整段与逐字形成对照用过的六题。两臂从各自空 SQLite 重建，保持整段画像、统一 Qwen、Conan、alime 和原生评分，只有复查开关不同。题单原件 `$B/receipts/persona-omission-review-9dGsXXSE/plan.json` SHA-256 为 `d4e59d28c2e54517f6323663ad15b29bf4d5ab4f1412fab4fcaa8c3e9f64731f`。本轮计划 **12** 对，待独立复核；已封存用户保持原样。

前缀审计复核了两份完整历史，**8/8** 对有效。首轮形成与追加复查两臂均 **6/8**，逐题一致。复用同题且已独立复核的原生 MemOS OSS 为 **7/8**。两臂各形成 **17** 条事实，形成模型请求 **23 → 46**，各历史形成耗时分别为 **15.49 → 29.41 秒**与 **13.81 → 36.15 秒**。原生答题和辅助服务按角色独立核验 16 个答题交换，形成只要求收到有效向量，实时召回要求向量和重排。`settled-8-audit.json` 的 SHA-256 为 `ff7a64504c330fab8128819d317a269ab40f5cf440fef02484ea2dd4e0e6fe3e`。

独立 SQLite 回放暂停后台第二次画像模型调用。在模型等待期间，实时召回已提交的原话并成功撤回来源；解除暂停后，依赖旧版本的形成结果被拒绝。合成回执 `async-synthetic-proof.json` 的 SHA-256 为 `90a0e294b48251e24b10d3b5d1f5f5272b61699566a735eb12a644e96fbe5954`，用于核验权限和版本时序。

三份历史全部结算，**12/12** 对有效。原形成、追加复查及复用的原生 MemOS OSS 均为 **8/12**，两套 Advanced 逐题一致。共享的 36 个首轮模型请求摘要逐项匹配，候选额外完成 36 次复查请求。两臂各形成 **35** 条事实、累计交付 **62** 次事实，17 次可定位用户发言中与已形成和已交付事实关联的均为 **1** 次。两臂总形成墙钟为 **44.56 → 109.55 秒**，召回 P50 为 **1.77 → 1.76 秒**。首 Token 未采集，均按公开开发试验报告。现场汇总脚本读取了运行回执中仅提供摘要的配置字段而退出，六份原始分臂回执保留，独立审计用实际配置摘要逐项核对并重建全部 **24** 次原生交换，无新增生成。`independent-profile-audit.json` SHA-256 为 `52cb9553c0564d0c9278dd08e323a6a6f8d5bdb97f4f451d0623ee3919bdc810`，`formed-and-delivered.json` 为 `298a57628b15a5d2b5123d51b4ca300f52a9ab46a13d6abd303c3b552e3398e1`。复查保留选配，Advanced 沿用稳定装配。

### Persona 的精确引用重叠与预算复用

24 从 **3** 份已接触的公开开发历史逐字恢复 **87/87** 份冻结原生入模正文。**394** 次画像事实交付里，**353** 次对应的精确原文引语已被同一版本的原始发言完整覆盖，涉及 **84/87** 道题。重复画像的渲染开销中位数为每题 **1,522** 字符，13 道 MemOS OSS 独胜题均有重叠。画像还承载类别和归属，统计相同引文可确定重复占用的正文字符。离线核验 `persona-profile-source-overlap-chVe7Oxk/verified.json` SHA-256 为 `176e2cd137d92f2b78d1c4cfda7cbcfb0008ab1c57ed08c30b0c038a58b91ea0`。

另做固定排名的预算回放。仅删去原话已完整覆盖的画像项，用同预算检查原本因字符上限落选的原文候选，保留其余证据的内容和相对顺序。**84/87** 道题共补入 **354** 个原始来源。应用行为冻结后才核对公开标注。此前漏交的 **55** 次可定位原话中，补回 **4** 次完整原话。MemOS OSS 独胜题的 **13** 次漏交中，补回 **1** 次。该结果支持继续检查排名与配套回应，预算余量本身只能恢复少数标注。两次分析新增模型调用 **0** 次。回执 `persona-exact-overlap-budget-replay-o4L6d24B/` 中，`verified.json` SHA-256 为 `d6d52e690d40cb7aee54a15051f41ad3baadc97dabd0f06283b78dfcd34c3841`，`annotation-recovery.json` 为 `ba95204766331059503ec921a032a85bbdc13fcdf41d15786e10972326b57a47`。

三份历史各取最早的两道实际存在重叠的冻结题。两臂使用同一 Qwen 和原生选择评分器，预算回填没有进入此轮。**6/6** 对有效，原交付 **3/6**、删除重复画像 **1/6**，差 **−33.33 个百分点**，0 胜、2 负。同题原生 MemOS OSS **3/6**，逐题复用已核验的竞品回执。两臂的原始发言保持一致。该消融新增 **12** 次答题、无新增形成，耗时 **215.32 秒**。保留原交付。核验 `persona-exact-overlap-ablation-zdOFAPPA/verified.json` SHA-256 为 `ee6bd8fac61b357ad6b075e7ab5ea2a2da51143c6aa6f263ed91b479cf8c7367`。 同六题的合并呈现将原有类别标签与对应原话一起交付，原话只呈现一次。原生复算 **6/6** 对有效，合并呈现 **1/6**，与仅删除画像逐题一致，较原交付和原生 MemOS OSS 各低 **33.33 个百分点**。相较原交付节省字符中位数为 **2,086.5**，两个退化题均未恢复。 原交付的 **24** 处重叠中，**16** 处原话先于画像出现，画像在原话之前的有 **8** 处。这是位置分布记录，无法单独判断重复呈现与位置对得分的贡献。定位回执 `persona-exact-overlap-ablation-zdOFAPPA/position-diagnostic.json` SHA-256 为 `78203fcb32507d8002ba69a004f1e0a0de78ef8c74d8e710e6efebadff5dda45`。复用前一轮已核验对照，新增 **6** 次候选答题及 **0** 次形成，请求与复算用时 **37.87 秒**。这批结果限制了直接压缩画像交付的适用范围。回执 `persona-exact-overlap-labels-I1BMHmgN/verified.json` SHA-256 为 `2a7ef11983fa526f6fbc2ec85c58ed7f1d9bea3221deba8d7d7cc509bcf03c45`。

### 保留相邻的用户发言与助手回应

24 在三份已接触的 Persona 开发历史中，逐字复现 **87/87** 份原生请求的记忆正文。只从原始交互顺序识别相邻的用户、助手发言。相邻关系仅用于本次回放，没有写入来源元数据。补入的发言必须是相同空间和版本下已经进入排序、仅因字符预算被淘汰的完整候选。替换一条未成组、未被画像引用的原文，其余证据内容与相对顺序不变。沿用 **48,000 字符**和 **160 条**上限，先完成选择，再对照公开标注。

| 固定排名的换入条件 | 发生换入 | 完整相邻发言对 | 标注完整对 | 标注用户原话 | 标注助手原话 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原交付 | — | 1,302 | 54/120 | 65/120 | 73/120 |
| 换出项排在两条发言之后 | 0/87 | 1,302 | 54/120 | 65/120 | 73/120 |
| 换出项排在已入选的发言之后 | 87/87 | 1,389 | 58/120 | 68/120 | 74/120 |

严格条件下，**54/87** 题存在符合排名的可换出条目，尝试的 **500** 次替换均超出字符预算。放宽排名条件后，成对原话增加 **87** 次，标注完整对增加 **4** 次。**73** 题可唯一定位标注，其中 MemOS OSS 独胜 **12** 题，只有 **1** 题补入标注发言。入模正文变化的中位数为 **−577** 字符。两臂共耗时 **11.28 秒**，没有模型请求。回放包括选择脚本和编排依据，位于 24 的 `persona-adjacent-turns-ranks-x9YSkBLI/`。其中 `both/verified.json` SHA-256 为 `9ee4f44502723a565d0980ec514d2d9144ec4ec19fcb51903f7b9e9a657d5db6`，`anchor/verified.json` 为 `42cc6ec0d526561d89d323254b34d022b989ae78a39170bf1d57acbf35a5b517`。

以未经过滤的原始数组复核 **320** 条可用相邻关系和 **87** 次换入，中间均无被过滤的记录。**1** 次换入跨官方接入脚本的提交批次，批次没有会话含义。来源顺序回执 `persona-adjacency-native-audit-mEkrCWL7/source-provenance.json` SHA-256 为 `49d3ebaf34340221c4595d0665394a2d19a1d495c46f13eb1a45ca562c22e23d`。

按每份历史的第 3、4 题冻结首轮原生样本，与公开标注和既往判分无关。只替换交付正文，输入问题、选项、Qwen 模型、原生提示与判分保持一致。两侧重新作答，独立复核 **6/6** 有效，原交付 **1/6**、相邻换入 **3/6**，2 胜、0 负。复用的原生 MemOS OSS 为 **3/6**，相邻换入相对竞品 1 胜、1 负。原交付同样六题的既往答案为 **2/6**。两道新胜题中有 **1** 道补回标注发言。新增 **12** 次答题、**0** 次形成，共 **38.86 秒**。独立复判回执 `persona-adjacency-native-audit-mEkrCWL7/six.json` SHA-256 为 `2bb21a765de7742d8513c4ed7163f2c8e330b78a46afe84390cd1bcdf3da255b`。

在同三份开发历史取第 5 至第 9 题扩大复验，与首轮题目不重合。**15/15** 对有效，原交付 **4/15**、相邻换入 **5/15**，1 胜、0 负，原生 MemOS OSS **8/15**。两轮合集 **21/21** 对有效，原交付 **5/21**、相邻换入 **8/21**、原生 MemOS OSS **11/21**。相邻换入较本轮原交付高 **14.29 个百分点**，较竞品低 **14.29 个百分点**。以归档的原交付 **6/21** 为参照则增加 2 道。扩测新增 30 次答题、0 次形成，耗时 **246.57 秒**。原交付与相邻换入的答题 HTTP P95 分别为 **1.19、1.04 秒**，共享准入等待 P95 分别为 **46.83、73.42 秒**。这是共用网关的重答实测，本批没有运行在线召回。扩测独立复判 `persona-adjacency-native-audit-mEkrCWL7/fifteen.json` SHA-256 为 `59b02098ee41f5ac707f4389613c587504ed08f006f87598996c9e2184f8e0ee`。

在 LongMemEval-S 的 **41** 份既有公开开发历史上使用会话内原始位置做同样的单条换入，逐字核对原 Advanced 和存储来源后再比较。41 题均发生换入，原先漏交的 **9** 条标注原话补回 **0** 条。离线组装 P50 **1.51→8.11 毫秒**，P95 **1.66→11.44 毫秒**，完整回放 **14.16 秒**，无模型请求。标注复核沿用原公开开发诊断中漏交的引用，覆盖该批全部 41 题。24 回执 `longmem-adjacency-swap-QP0y5smT/verified.json` SHA-256 为 `a33ace1c51ba8c660011c82d710ea6f7745e150f1f0f4339d49dde25b8689ca3`，`missing-annotation-audit.json` 为 `7cd42e792416bcc22fe2dc9ec1fa3aaaef15d263f230127a6a66ac3af50f18cb`。该批 41 道用于离线证据核对。

在上述 LongMemEval-S 开发前缀固定取第 4、10、16、22、28、34 份历史，覆盖六份完整历史。用同一 Qwen、日期、问题及原生裁判，按六种顺序平衡执行三臂。三臂为原交付、只移除独立原文、移除同一原文后加入相邻发言。**6/6** 题三臂共同有效，每臂均为 **6/6**，逐题判分相同。实际答题和裁判各 **18** 次，签收 **36/36** 次，耗时 **91.09 秒**。该组基线全对，只能说明所用开发样本没有观测到退化。历史对照中，Maasv 发布上下文同 Qwen 重答为 **6/6**。同题原生 MemOS OSS 历史回执覆盖 **5/6**，其中原 Advanced 和 MemOS OSS 均为 **5/5**。两项历史对照分别报告。保持 Advanced 默认。

`3870979` 的多臂复核只重建一次各臂请求，分别输出共同有效题单与逐对比较。直接读取本轮原件复算 **18** 份原生答题及其裁判收件，与单独逐对复核一致。初始原件位于 24 的 `longmem-adjacency-native-uoeVDXJx/`。新入口的独立复判 `multi-arm-audit-validation-S54XPSIK/verified-native.json` SHA-256 为 `5d8d72466a01641dc2a372149e8a7c1baff839cc15b4feaf43bf827a609b0106`。同提交 24 的 **125** 项评估契约通过，覆盖第三臂超时后各对有效分母不同的情况。

回到同一批 Persona 21 题，保持模型、原生判分和已选证据不变，仅移除相邻换入臂换出的同一条原话。重新生成这一臂，另外三臂复用此前同题且已核验的请求和判分。**21/21** 对有效，原交付 **5/21**、仅移除 **6/21**、相邻换入 **8/21**、原生 MemOS OSS **11/21**。仅移除相对原交付 **+4.76 个百分点**，1 胜、0 负。相邻换入相对仅移除 **+9.52 个百分点**，2 胜、0 负。其中一道补回标注原话，另一道的标注无法在完整历史中唯一定位。仅移除节省字符中位数 **737**，新增答题 **21** 次，耗时 **165.30 秒**。独立复核了所有四臂的 **84** 次答题交换。证据只覆盖三份已经接触的历史，移除臂和此前各臂分批生成。维持 Advanced 默认。

24 回执 `persona-adjacency-drop-control-OKMI66sg/independent-verified.json` SHA-256 为 `653cc1b59a0963b406203926878fee56a8d96d7310424accbeb9b5df93f364fe`，`winning-source-crosscheck.json` 为 `ef1a38dba483ed7fb6513650432f6b4f3e07c819da45ae42a36288f07549221c`。

#### SDK 选配与另一份开发历史

`0459f5f` 将单条相邻替换接入 `adjacent_swap.compose`。只有同一会话内邻接、已经过同一请求可见性校验且被原委托记录为字符预算淘汰的完整原话才能换入。原委托再次验证调整后的交付。它通过现有 Python／TOML 绑定启用。24 的 **302** 项 SDK 与 HTTP 测试及 **125** 项评估契约通过。[接入配置](../docs/guides/retrieval.md#用一条较低排名的原话补齐相邻发言)

在 24 用真实存储及冻结候选重建 **150/150** 份原交付。LongMemEval-S 的 **41/41** 份候选正文逐字复现前一轮离线试验。Persona 原三份开发历史的换入与换出引用有 **80/87** 题与研究脚本相同。其中一个不同结果对应旧试验跨提交批次的邻接，新 SDK 严格限制在已声明会话内。第四份已经接触但未用于选择此策略的完整 Persona 历史有 **22/22** 题发生替换。在 20 道可唯一定位官方标注的题中，用户原话 **15/29**、助手原话 **18/29**，原方案和候选相同。离线组装 P95 **0.32→4.66 毫秒**，本次未测线上召回延迟。24 回执目录 `adjacent-swap-sdk-replay-5YEf3RcS/` 的 `summary.json` SHA-256 为 `1c9f888d71126e72fcbabc670bdae25ad99d0e639dfa590f737a644bc5c9a1a9`，标注复核 `persona-next-history-annotation-audit.json` 为 `4551de53497314e0f1c2608d9210ca993eb207e7ef18deee8c588e0f954aeadc`。

独立重跑 SDK 得到 **150/150** 份相同的证据、原文区间和顺序，`adjacent-swap-sdk-independent-ISZ251kE/determinism.json` SHA-256 为 `e45b6d906ce47a5226cd940ec58d50446acde0a9fab30c4678caaa3a9cb86781`。同一组装器经真实回环 HTTP 的写入和召回选出与 SDK 相同的 4 条来源，无凭据请求被拒绝，另一租户返回空证据。原件 `adjacent-swap-http-EP7ji7Vq/result.json` 为 `0e215b671fdf490bc9e21f3e993c572ed480a59ed100220f8e994833367b59b5`。

第四份历史完成 **22/22** 个有效比较。SDK 候选 **9/22**，复用的原 Advanced **9/22**、原生 MemOS OSS **11/22**。候选相对原 Advanced 逐题持平，相对同一历史的 MemOS OSS 为 1 胜、3 负，差 **−9.09 个百分点**。按固定位置同轮重答原 Advanced 的六题，两臂均 **4/6**，逐题一致。共重新请求 Qwen **28** 次，耗时 **192.13 秒**。独立复核新旧 **72** 个答题交换，`persona-adjacent-swap-sdk-native-Gn57Xm33/independent-verified.json` SHA-256 为 `c73034b6a32cab254bf1973b5c51dcda60e46c45d5e557083c03093504992622`。相邻替换保留为宿主选配，第四份历史未复现早期开发收益。

### 扩大重排范围与尾部预留

沿用三份 Persona 公开开发历史的 87 个已核验配对，对 13 次 MemOS 独胜题漏交的用户原话回查检索通道、组装候选和预算决策。**13/13** 均进入组装，**13/13** 因字符预算落选。11 次同时进入全文与向量通道，2 次仅进入向量通道。初排中，**7/13** 在 160 条重排上限之后，组装前排名中位数为 164。其他题中还有 42 次可定位漏交，同样全部进入候选并因字符预算落选。回执 `persona-raw-candidate-stage-QzMjwSiH/verified.json` SHA-256 为 `be3b851971aaa521aa4d32f9b9541d7ab84523dd075b7d4bd0f4a42e6a97b8fc`。

按完整历史摘要和题号固定选取三份历史各五题。三臂复用同一完整库、正文和向量快照，冻结 SDK 提交 `724b66b`，保留 48,000 字符及 160 条交付上限，只变更交叉编码器的候选选取。15 题的初排归档完全一致，对照交付逐题重建，逐臂核对 Conan、alime 及真实发出的打分条数。标注在完成组装后才参与诊断。

| 重排配置 | 完整标注原话 | 原生答对 | 相对原 Advanced 胜 / 负 | 在线召回 P50 / P95 / P99 |
| --- | ---: | ---: | ---: | --- |
| 160 条 | 10/22 | 7/15 | 参照 | 1.81 / 1.99 / 1.99 秒 |
| 最多 320 条 | 14/22 | 8/15 | 1 / 0 | 2.04 / 2.72 / 2.72 秒 |
| 160 条内留 32 个词法名额 | 11/22 | 7/15 | 0 / 0 | 1.76 / 2.13 / 2.13 秒 |

同题原生 MemOS OSS 为 **8/15**。扩大重排相较原 Advanced 高 **6.67 个百分点**，相较 MemOS 持平，双方各独胜一道。扩大重排新增四条完整标注原话，未丢失原覆盖。唯一答题翻转题补回一条标注原话。实际累计重排条数为 **2,400→3,385**，尾部预留维持 **2,400** 条。复用逐题核验的原 Advanced 和 MemOS 判分，两候选各发 15 次原生作答，全部有效，合计耗时 **42.46 秒**。两种策略保持选配。[重排参数](../docs/guides/retrieval.md#交叉编码器的候选范围)

24 回执为 `persona-rerank-width-E01QHyor/`，`probe.py` 与 `native.py` 分别运行召回和原生重答。离线准备与在线召回核验 `verified.json` 的 SHA-256 为 `239af3a51c89a8c5f228b62ead3f0b111cd92bbed9ae0d80ec6246805d7a641d`，原生独立复核 `native-verified.json` 为 `dbd023a2dfcde0c397069f1f4e5e55470b9c6be4738cafdc039c72d890d8f87c`。

同一规则对三份 LoCoMo 公开开发历史各选五题，15/15 逐字复现原交付，三臂初排一致。完整原话为 **16/24、20/24、16/24**，按 160 条、最多 320 条、160 条内留 32 名额顺序统计。原话齐全的题分别为 **10、12、10**。扩大范围实际打分条数为 **2,400→4,800**，在线召回 P50/P95/P99 从 **0.59/0.73/0.73** 到 **0.88/1.43/1.43 秒**。24 目录为 `locomo-rerank-width-z54AlB0x/`，证据回执 `verified.json` 的 SHA-256 为 `ab10050200113cccc313124e235117ddaad1fd667ecbac39597c673fa48f4c17`。

对原 Advanced 的原生重答已复核 **14/15** 对。原范围 **11/14**、扩大范围 **12/14**，高 **7.14 个百分点**，2 胜、1 负。原范围一题达到输出上限且无可评分正文。核对 29 次原生答题交换，复用 8 份原版判分，其余实际 46 次新答题及裁判调用耗时 **293.95 秒**。回执 `native-configured-verified.json` SHA-256 为 `78a81064ff75b51b1c787fecb5b6b1bdf7dac8ddfacbef64924ef9866e9097f4`。

同题原生 MemOS 配对另有 **14/15** 对共同有效，扩大范围 **12/14**、原生 MemOS OSS **9/14**，差 **+21.43 个百分点**，4 胜、1 负。MemOS 的一题因输出上限无可评分正文。复用 22 份已核验的分臂答题结果，实际只补 18 次 MemOS 原生作答及裁判调用，重新核对全部可用的 29 次答题交换。回执 `native-memos-oss-verified.json` SHA-256 为 `0edf7c8116481a1cc854e12378069ed3cf7d50c08a2954fc738be523a70cd79e`。三份历史的小样保留开发口径。

排除上述三份历史，复用其余三份原生 Counterparts Conan 开发回执的 60 道原题。候选通过 `cross_encoder.rank` 的 TOML 绑定设置上限 320，两侧沿用现有整份历史、Qwen 和判分协议。60/60 原交付逐字复现，扩大范围使完整标注原话 **73/93→82/93**、标注原话齐全的题 **45/60→50/60**。召回 P50/P95/P99 **554/793/1,474→854/1,145/1,841 毫秒**。60 道同题原生重答在 24 的 `locomo-wide-counterparts-rUUxxNtK/` 完成。召回证明 `verified.json` SHA-256 为 `488de19cdc695eeb18d8bb60974a10446a747b91c129856ed6b73efac5ef757c`。

60 题中，与同题原范围 Advanced 的原生对照已复核 **57/60** 对有效。扩大范围 **50/57**、原范围 **48/57**，差 **+3.51 个百分点**，2 胜、0 负。共核验 **118** 次原生答题交换。回执 `native-configured-verified.json` SHA-256 为 `5b9b4b68915ff6d3337a12f8a283ec0d583ad2a4a52802554e076174cde6efa5`。

对原生 Counterparts Conan 的一组也已复核 **57/60** 对有效。扩大范围与 Counterparts Conan 各 **50/57**，3 胜、3 负，119 次原生答题交换已核验。两组各有 3 对无效，分别按各自共同有效分母计分。整个 60 题实验记录 141 个获准的生成请求，生成服务 P50/P95/P99 为 **3.10/74.69/85.57 秒**，在线召回分位数见上。竞品复核 `native-counterparts-conan-verified.json` SHA-256 为 `dec78fc37701a46f24946bfa398680c45fcf9710dd4d86637fd77944486c4cd7`。重排扩宽保留选配。


Persona 和 LoCoMo 各补回四条完整标注原话。这八条原文的初排名次为 **167–244** 和 **161–296**，均未进入原 160 条重排范围。两个开发样本均保留了原有完整标注覆盖。另查同版本的 FactCon 262K 单跳 100 题，每题均只有 67 个组装候选，扩大上限在该轮没有新增评分对象。

#### 四份完整 Persona 开发历史的扩大重排复验

24 在冻结版 `385d231` 上分别重开四份已接触的 32K 历史快照，只改精排上限 **160→320**。实测冻结初排逐题一致，原范围 **109/109** 道逐字重建原交付，扩大范围 **109/109** 道实际入模改变。两臂沿用同一 Conan、alime、48,000 字符、160 条交付上限和原生题面，实际评分条数 **17,440→24,523**。同轮在线召回 P50/P95/P99 为 **2.88/3.37/3.60→3.27/3.80/4.14 秒**。

事后核对 93 道能唯一定位标注的题，完整直接原话 **171/298→181/298**，补回 20 条、换出 10 条。原生 MemOS OSS 独胜题的 50 条标注中，完整直接原话 **19/50→24/50**，补回 7 条、换出 2 条。

原生重答独立复核 **109/109** 对，扩大版 **55/109（50.46%）**，原 Advanced **54/109（49.54%）**，原生 MemOS OSS **59/109（54.13%）**。扩大版相对原 Advanced **+0.92 个百分点**，4 胜、3 负、102 平；相对 MemOS OSS **−3.67 个百分点**，10 胜、14 负、85 平，按四份历史重抽样的 95% 区间 **[−12.24, +3.67]** 个百分点。历史同题同预算 BM25 为 **48/109**，相差 **+6.42 个百分点**。对照复用原同环境已核验的候选与竞品答复，扩大版 109 道全部重新作答，共 110 次网关调用。收益集中在同一份 27 题历史的净增一题。维持官方 Advanced 原上限，最强可比对照及独立留出按统一冻结协议继续验收。

24 回执在 `$B/receipts/persona-wide109-WrnwTlDc`。`verified-recall.json` SHA-256 为 `567db3b2bbf2542aa06efd462e549b7153c7a4ac50d46846d7ed4d85913c98dc`，`marked-source-review.json` 为 `52a10f044dafb34c4495fd01121881b017f69e5b70cd152787490c10585f7a14`，`independent-native.json` 为 `77d70202c8bb3abffd9f62f30f4f016c6c297a8092f818c575adf8ad321b4d60`。在相同冻结检出和数据上以 `native.py` 的 `--verify` 复核，无需网关凭据。

### 同一来源的多段逐字出处

`20ad7a9` 将同一来源的分离引文分别写入存储。此前的单段表示需要包含引文之间的文本，长间隔会占用召回预算。形成时合并相接或重叠的引文。读取时按精确版本回读所有分离区间，保留读取范围及撤回检查，并将分隔符计入交付预算。SQLite 会读取已存在的单区间记录，新写入使用定位数组。已经写成连续范围的记录需重放形成才能恢复原来的边界。

14 用已冻结的 LoCoMo 四份和 LongMemEval-S 五份完整开发历史，复用 53 和 364 次形成响应。统计同一经历内各直接来源引用的原文长度。用新坐标的最小连续覆盖区间重建原有长度口径。一次来源版本可在多个经历中出现，表中按经历与来源的引用关系计数。

| 面板 | 形成记录 | 直接来源引用 | 含分离引用 | 连续覆盖字符 → 按段保存字符 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 470 | 762 | 85 | 65,687 → 62,963 |
| LongMemEval-S | 1,124 | 1,220 | 467 | 327,975 → 188,741 |

形成复算用时 15.553 秒，答题、在线形成和向量请求均为零。SQLite 独立重开验证使用 80 字符预算，旧 504 字符区间放不下，两段独立引文连分隔符共交付 32 字符。旧定位记录可回读，收窄白名单和撤回后仍符合读取契约。14 的 `060dbf1` 已通过 219 项 SDK 测试、46 项评估契约测试、Ruff 及 78 个模块的 mypy 检查。

14 另用 `872def0` 和 `20ad7a9` 按相同完整历史、E5 和预算离线重放 LoCoMo 与 LongMemEval-S 各 5 个开发问题。10/10 请求的选中证据引用和渲染文本完全一致。按单次查询去重后，涉及分离引文的直接来源在 LoCoMo 中有 15 次整条交付、55 次未交付，在 LongMemEval-S 中有 15 次整条交付。两面板均没有以片段交付这些来源的请求。该轮验证了形成定位的变化，答题模型输入不变，未重复调用答题和判分模型。

LoCoMo 对照和候选分别用时 66.646 与 9.680 秒，LongMemEval-S 分别用时 539.971 与 14.630 秒。对照负责填充缓存，候选复用缓存，耗时差不能归因于引文实现。

原件位于 `$B/receipts/disjoint-citations-dialogue-7XGtw884`。在 `verified` 检出中使用 `PYTHONPATH=src:benchmarks` 执行 `"$B/omni-venv/bin/python" -P "$D/formation-replay.py" "$B" "$D" "$OUT"`，其中 `D` 是原件目录，`OUT` 是新的输出文件。`formation-audit.json` 的 SHA-256 为 `bfb3c842228e993fba2ad5161ae1d4e0e42059f4aad158acd61ceba86d5bc1ef`，`sqlite-roundtrip.json` 为 `a117b792757f06766e0a6435a47b5c4111dc18dae934ee0210aadd7a2c6f0842`。

使用 `"$B/omni-venv/bin/python" -P "$D/compare.py" "$D"` 核对固定回执。`comparison.json` 的 SHA-256 为 `8ea1aa907c71848421b7ab402804c813527fe82b571095b940fe376cd56341ae`，`delivered-span-attribution.json` 为 `c99e3e8d89b8f1438ac0234e333944d531201bd7e8127da73e425a2ceec99cb4`。

### 召回经历时按引文交付

在 14 用 `e23f833` 重放上节的冻结形成响应。两侧重建相同的 32 条经历和精确来源，以每条经历的原标题为查询，只让该经历及其直接来源参与本次回读。原文索引、查询、候选规则和预算相同。候选只为 `source.lineage` 启用 `text_connections=["inline"]`，使用原文字符区间交付。这个回放核对派生记忆的出处及预算开销。

| 单请求预算 | 普通展开，来源数 | 按引文展开，来源数 | 交付字符，普通 → 引文 | 经历和全部出处齐全，普通 → 引文 |
| --- | ---: | ---: | ---: | ---: |
| 48,000 字符 | 44 | 44 | 9,620 → 7,892 | 32/32 → 32/32 |
| 384 字符 | 40 | 42 | 8,976 → 7,729 | 28/32 → 30/32 |

宽预算下来源版本逐题完全一致，总交付减少 1,728 字符。紧预算下新增 4 个来源，挤掉 2 个，表中的齐全题数净增 2 道。128 次请求均校验预算、经历正文、来源版本、真实字符区间及回读原文。离线耗时 0.509 秒，没有调用模型或答题。具名构造见[召回接入](../docs/guides/retrieval.md#按引文展开来源)。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/cited-lineage-sdk-xO3yrda4"
F="$B/receipts/batch-episode-source-spans-pCxr9JkP"
cd "$D/checkout"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
"$B/omni-venv/bin/python" -P "$D/replay.py" "$B" "$F/formation.json" \
  | jq -cS 'del(.seconds)' | cmp - <(jq -cS 'del(.seconds)' "$D/replay.json")
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/replay.py` | `aed313cb52e4e55836037a4fafeacbdc5359269d45451f342670ea32f1aea16f` |
| `$D/replay.json` | `c8e9bcd91c476d4a648b21880379450138616ce9e659439d851fa6f162b532f0` |
| `$D/tests.log` | `e89c461485c50374eff366c546f0464830c0d33fc453e04e17085cbd6c7f5f4d` |

同一检出通过 192 项 SDK 测试、Ruff 和 MyPy。测试核对了原检索命中的全文、只有来源引用的旧记录，以及缩小读取范围和来源撤回后的行为。

#### 真实问题下的出处交付

在 14 上重放同一批 32 条经历，使用已冻结的 LoCoMo 开发题中关联这五份历史的 77 道真实问题。每题可见该历史的首个完整会话，通过正常读取范围检索，无逐题引用白名单。两侧的词法召回只选经历，唯一变量是直接来源按全文还是已核验引文展开。表中来源和经历按请求累计，同一条记录可随不同问题重复出现。

| 单请求预算 | 实际交付不同的题 | 出处齐全的经历，全文 → 引文 | 交付的来源版本，全文 → 引文 | 交付字符，全文 → 引文 |
| --- | ---: | ---: | ---: | ---: |
| 1,200 字符 | 63/77 | 143/450 → 216/450 | 264 → 345 | 89,894 → 87,442 |
| 384 字符 | 28/77 | 2/187 → 17/187 | 29 → 41 | 27,431 → 27,995 |

308 次召回耗时 1.786 秒，没有模型调用。此处衡量经历和其直接出处能否同时交付。每题只看到首个会话，因此不报告原生答题准确率。

另用同一个 SDK 检出验证两条经历引用同一版本的不同段。返回的来源合并了两个不相交的原文半开区间 `[0, 14)` 与 `[814, 830)`。仅允许后一条经历与来源时，只交付后一个区间。探针没有调用模型，耗时 0.251 秒。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/cited-lineage-sdk-xO3yrda4"
F="$B/receipts/batch-episode-source-spans-pCxr9JkP"
O="$B/receipts/cited-lineage-natural-jEfIDnxq"
S="$B/receipts/cited-lineage-shared-source-E8xvnqQb"
cd "$D/checkout"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
"$B/omni-venv/bin/python" -P "$O/replay.py" "$B" "$F/formation.json" \
  | jq -cS 'del(.seconds)' | cmp - <(jq -cS 'del(.seconds)' "$O/replay.json")
"$B/omni-venv/bin/python" -P "$S/shared.py" \
  | jq -cS 'del(.seconds)' | cmp - <(jq -cS 'del(.seconds)' "$S/shared.json")
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$O/replay.py` | `ec323026e2aafeff93156116926207ae97d0ec87c6b49f808a143fa871a99276` |
| `$O/replay.json` | `f69e16180df975960aa7a0b36d4166f4e6887c3721c68333bc143c35eca3f12d` |
| `$S/shared.py` | `3c3ca7aec5dbe02b7a8f595eee908a290894141d78ec239f5777e1919cf5d0df` |
| `$S/shared.json` | `9e35352170f8e8972c263eb1a3af25e6be16af96e06ca7d4448498bebf0f058a` |

#### 完整历史上的引文复验

在 14 用原 SDK 和同一 E5 推荐装配，重建 LoCoMo 开发清单前 5 道题可见的全部历史，来自 4 份对话。53 次保存的形成响应由两臂共用，复核时逐次匹配请求摘要。预算为 48,000 字符和 160 条。两臂均交付 355 条经历和 445 个来源版本，其中各有 61 条经历的全部引文齐全。开启引文交付只有 1 道题的正文有变化，五题合计从 159,274 字符降到 159,208 字符。对照与候选均未请求答题模型。回执位于 `cited-lineage-mixed-dialogue-XjL5PUcj/locomo-evidence.json`，SHA-256 为 `a652892116c90059e8beaf2e183d220008c75fe6f72d788ece70d5aad0eab9ed`，原件同目录有 `pair.py` 与形成响应。

LongMemEval-S 按同一规则取开发清单前 5 道题，5 份完整可见历史。两侧共用 364 个不同形成请求的保存响应。共交付 26 条经历、216 个来源版本，其中 25 条经历的全部引文齐全。两侧合计交付均为 239,919 字符，五道题的版本、区间、顺序和正文摘要一致。对保存响应的独立回放用时 11.337 秒，未请求新模型响应。该轮对照使用 48,000 字符预算，和首会话的紧预算回放衡量不同输入条件。

在 14 的原 SDK 检出重放 LongMemEval-S。第一轮旧驱动遇到派生经历引用时退出。修复渲染后沿用已有的形成响应和同一模型。复核模式只读取回执。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/cited-lineage-longmemeval-resumed-7GegvT6d"
cd "$B/receipts/cited-lineage-sdk-xO3yrda4/checkout"
export PYTHONPATH=src:benchmarks PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$B/omni-venv/bin/python" -P "$D/pair.py" "$B" "$D" longmemeval-s audit
```

| 14 原件 | SHA-256 |
| --- | --- |
| `$D/pair.py` | `bbb4cc87602d837b5d59072605ed4ea81a7920d2d2408e34169e08cace99e92d` |
| `$D/longmemeval-s-formation.json` | `c206cecbcc73e151cff034119044ed1957db4cf4b846d422849f23f7c0de8ba7` |
| `$D/longmemeval-s-evidence.json` | `9da7dacc7a4047213af418a4d7a4fd5538dbb7f4f7b88be1f27910fd23ca2ace` |

另用已形成的 4 道 LoCoMo 题做单因素离线探针。引文策略仍使用相同字符定位，只把扩展名额留给能提出未入围来源的锚点，不再为已经入围的来源补分。新增来源提案从 1 个增至 13 个，出处齐全的经历从 43 条降到 32 条。同样试一份 LongMemEval-S 完整历史，两侧交付逐字相同。结合这组结果，沿用现有扩展排序。原件 `citation-anchor-native-replay-QO40CsSf/locomo-evidence.json` 的 SHA-256 为 `e5bb9a6296f8e94107543513568d3d8fd1a1d39c6a0ba484937f98e7f61462c4`，同目录保留探针 `pair.py` 及输入快照。

#### 引文周边设置的对话迁移

在 14 用同一批完整开发历史和已冻结的形成响应复核两种通用装配。两侧使用同一 E5、召回通道、排序、48,000 字符预算与 160 条上限。基线只交付精确引文。候选在已有片段组装前、在同批全文收窄时，各为引文两侧保留 64 个字符。两个任务使用相同参数，原始问题只用于正常召回。

| 开发面板 | 问题 / 完整历史 | 交付发生变化 | 引用及顺序一致 | 交付字符，精确 → 保留周边 | 出处齐全的经历 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 5 / 4 | 5/5 | 5/5 | 144,229 → 154,037 | 61 → 61 |
| LongMemEval-S | 5 / 5 | 5/5 | 5/5 | 233,676 → 236,203 | 25 → 25 |

分别重放 53 和 364 个形成响应位置，耗时 12.339 秒和 18.510 秒，新增模型调用为零。相对于归档 SDK，现版本的形成记录指纹发生变化。用现版本回放归档的交付策略后，十题原始交付正文摘要、证据引用、原文区间和计数均与原件一致。表中的精确与周边两种设置共享现版本的同一形成结果。

离线原件位于 `$B/receipts/dialogue-citation-context64-Ew2GmT0f`。`locomo-comparison.json` 的 SHA-256 为 `3cd71e32eb4f24b5fbbb1e5647682e9afcc81e3fda1bbfaa56c45ebede2c4290`，`longmemeval-s-comparison.json` 为 `d80a3f3ca2e42c49e475f5951628ba0ab58bdeef87bb084ea050fd13af9e812e`。对应的原生答题复验在 `$B/receipts/dialogue-citation-context64-native-0swc17r4`。LoCoMo 已完成五个共同有效配对，两侧各 **3/5**，候选 1 胜 1 负。14 实际发起 10 次答题和 10 次裁判请求并逐份复算，耗时 89.809 秒。`locomo-grades.json` SHA-256 为 `341bbda02dbdf16af929792f5ffc31d59dbfe6748786211aada295bde08fbf03`。LongMemEval-S 也完成五个共同有效配对，从精确引文 **3/5** 到组合保留周边 **4/5**，1 胜、0 负、4 平。发起 10 次答题、11 次裁判请求（含一次重试），耗时 417.173 秒。脚本逐份重放五对官方答题与判分。`longmemeval-s-grades.json` 的 SHA-256 为 `a79973ba88c56524dfe97cc217b1488b09c3640a865521198ed48671625e0027`。这些是已暴露的开发题，用于筛选跨任务的候选。

#### 保留短来源全文

LoCoMo 回放中，组合设置相对归档的引文策略收窄了 85 次完整来源，原文长度都不超过 432 字符。SDK 增加可选项 `cited_source_min_chars`。它在最终交付阶段按完整原文字数决定是否收窄，阈值以下保持全文，原来的证据选择及预算保持有效。该选项默认为 0。按来源长度统一配置，便于将对话与长文档放进同一套装配。[SDK 接入](../docs/guides/retrieval.md#保留已交付事实所引用的原文)

开发回放预先设置 1,024 字符，在组合配置上只增加这一项。先核对新检出完全重现没有阈值时的对话候选正文，再比较两侧证据。没有调用模型。

| 回放面板 | 改变正文 | 保持引用及顺序 | 候选交付字符，无阈值 → 1,024 |
| --- | ---: | ---: | ---: |
| LoCoMo | 5/5 | 5/5 | 154,037 → 159,272 |
| LongMemEval-S | 5/5 | 5/5 | 236,203 → 238,544 |
| FactCon 6K | 0/100 | 100/100 | 214,275 → 214,275 |
| FactCon 32K | 2/100 | 100/100 | 189,245 → 189,295 |

两份对话的出处齐全计数分别保持 61、25。6K 的 100 份正文还与已经答对 80 题的真实 Reader 回执逐份匹配，因而无需重答来确认阈值是否改变了该轮输入。32K 的两个变化仅通过离线版本复核，不能计作答题结果。阈值候选在 LoCoMo 的 **5/5** 个共同有效配对中答对 **4/5**，无阈值为 **3/5**，1 胜、0 负、4 平。五份变化输入重新答题并判分，无阈值一侧复核原答题及裁判请求后沿用旧回执。新增 5 次答题和 5 次裁判请求，耗时 45.411 秒。`dialogue-citation-min1024-zMpDzzBY/locomo-grades.json` 的 SHA-256 为 `ec1d72e6893d140d17f552e5ec12cf49c3631ed62fc4c84966922795328717b5`。LoCoMo 小样来自四份已用开发历史。LongMemEval-S 的同条件复验也已结算，两侧均答对 **4/5**，5 对全部有效且逐题持平。五份候选输入重新答题及判分，无阈值一侧核对后沿用旧回执，新增 5 次答题和 5 次裁判请求，耗时 97.458 秒。这五份历史也已用于开发。阈值继续作为可选配置，32K 原生强对照保持原配置。

| 14 原件 | SHA-256 |
| --- | --- |
| `dialogue-citation-min1024-zMpDzzBY/locomo-comparison.json` | `9c6456e2e539ba0c3b78333d8ecd91165dad3d9a5810696ca12cbbcc0651f4a9` |
| `dialogue-citation-min1024-zMpDzzBY/longmemeval-s-comparison.json` | `5fb9ac19b02a4da7869fae3fe25d2347629413481fd182b4623f7188f667259e` |
| `dialogue-citation-min1024-zMpDzzBY/longmemeval-s-grades.json` | `531e27c9535a9281dd9575361067e52369fad99fa3536ed5b832f4f29422bdee` |
| `factcon-citation-min1024-rj8wuzAZ/shadow.json` | `581864dcd9a7e8f85735af48c895afae68d7057056b8b81a25c2bffea4216254` |
| `cited-source-min-length-c9bJ8rwE/sdk-v2.log` | `618cdaeeeec830abba4a4385b388ca529b4d7d467ea855287538fd3e0229df1c` |

SDK 226 项测试中 223 项通过、3 项跳过，51 项评估契约与改动文件的 Ruff F 检查通过。

## AgentMemoryBench 的 ALFWorld

`c3008d1` 使用原生 train_valid 前三项，种子 `alfworld-online-v1`。AgentMemoryBench 官方任务用 `RewardHistoryItem` 记录环境奖励，官方在线 runner 在每局结束后将最后一项奖励交给记忆。转接层只在任务结束后转交环境奖励，未把评分字段、标准动作或下一题信息传入 SDK。两侧都登记完整可见消息和同一来源格式的本局奖励。高级版通过 `action.trace` 关联版本和结果，再用 `skills` 整理。没有把单个工具返回视为成功。先在旧回执上重放了 48 个动作，3 局均核对原生结果和环境奖励，耗时 30.403 秒。

原生在线重跑使用 256 token、关闭思考、相同工具。两侧各 47 次调用，按题为 8、20、19 次。召回 p50 分别 104.9、112.5 毫秒，形成与索引分别 8.758、12.159 秒。高级版第 2、3 题各交付 1、2 条行动记录。6 次模型形成调用中，3 次分类、3 次技能整理，未生成技能或失败提醒。这里验证了反馈记录和再次交付，没有证据证明技能迁移。未把成功样例设为全局默认。

重新启动原生环境逐条重放 94 次动作，重建两侧注入消息、召回版本、形成输入和结果，核对 6 次环境奖励与官方判分，用时 37.168 秒。回执 SHA-256 见脚本，包含完整交互的文件只保留在 14 上。该任务与 MemoryAgentBench 的 FactCon、EventQA 不同。

### 同一装配替换技能整理器

沿用以上原生任务顺序与协议，先对 `c3008d1` 的 3 条轨迹离线对比。固定输入后只给技能整理器补充工具返回，3 次仍全部没有提案。第 2 次整理的输入从 5,066 字符增至 23,820，停止扩大。改用 `7ecce63` 的 `action.lesson`，保留精简的任务请求、动作和整局结果。3 局中有 2 局产生技能，第 2、3 局各交付 1 条。新旧形成结果重放为 8.967 秒。该阶段没有重新答题。两份形成探针回执分别为 `advanced-probe-47MIBJ05/audit.json` 和 `advanced-lessons-probe-fc462BLW/audit.json`，SHA-256 为 `c1dfaed3ef0afb67dca18e21a840de9a4ce3ab797db07a09fcb2b41081065a5c` 与 `eefc8e3fdf55db978d69f6956769111700cf17d8c0d02c70fb9df0806e4f6db9`。

再以 `7ecce63` 运行前 5 个完整连续任务，两份独立空实例，均用 `BestMemory.advanced`。每局结束后都登记完整来源、独立环境结果及行动记录，只更换整理处理器。每臂调用 5 次分类、5 次整理。5 对全部完成，双方各用 8、20、19、7、20 次动作，**都是 3/5，0 胜 0 负 5 平**。第 2～5 局原生输入发生变化，未见答题收益。共 307.640 秒，略高于 5 分钟预期，主要时间用于原生多步交互。148 个动作和 10 个环境奖励全部原生复核，重放 58.323 秒。一条在线序列不支持外推到其他环境或独立场景。没有将原来的 3 局与这 5 局相加。

| 处理器 | 产生技能 / 失败提醒 | 各局实际交付技能 | 形成及索引秒数 | 召回 p50 毫秒 |
| --- | --- | --- | ---: | ---: |
| `skills` | 3 / 0 | 0、0、0、0、3 | 24.463 | 141.495 |
| `lessons` | 3 / 1 | 0、1、1、2、3 | 26.738 | 152.471 |

### 按动作序号回读原始证据

在 14 用 `62269e5` 与 `353575b` 重建上述 5 对任务的 10 条 ALFWorld 轨迹。两侧的 10 份行动记录正文摘要一致，均保留 148 个带返回的动作。旧版只给出各动作在摘要里的序号。新版通过 `ActionTraceRecorder.read_step` 回读 148/148 个动作的精确调用和工具返回版本，逐条核对原始 JSON。两侧回放分别耗时 0.4603、1.0044 秒，新版时间包含逐动作回读。

旧版和新版都没有重新调用形成或答题模型，原生得分沿用原件。14 上 167 项 SDK 测试通过，另覆盖并行调用、同一调用收到多条返回、显式白名单和任一父来源换版。[Python 接入](../docs/guides/formation.md#没有任务结果时记录行动)

原件为 14 的 `receipts/action-step-provenance-Ggmd2rtX`。使用原检出重放，输出到新的收据目录。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/action-step-provenance-Ggmd2rtX"
OUT=$(mktemp -d "$B/receipts/action-step-replay-XXXXXXXX")
for rev in 62269e5-action 353575b; do
  (
    cd "$B/checkouts/evolution-$rev"
    export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
    "$B/venv/bin/python" -P "$R/replay.py" "$B" > "$OUT/$rev.json"
  )
done
```

| 文件 | SHA-256 |
| --- | --- |
| `replay.py` | `73972fdbf24414b16398ec47f0db3ee0218621a409e3c96244c2d95b3ee0354f` |
| `62269e5-action.json` | `09caddb324b28b6405ea86fe9d7e26c96ca9cd730f94441106f73bf988115cf2` |
| `353575b.json` | `3057fdfd94f23cf03f94d635ec92dd9ecbd122e0e6872978d146d3f33b675f7f` |

### 原生任务复核

失败提醒在末局才形成，没有后续局可验证。协议 SHA-256 为 `bb23f3815944f150e0e7984f958328467df8a1c310a535adc0e75e30d7e12126`。仅把环境实际反馈交给记忆。下面按原提交分别复核两轮，不调用模型。


```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
for REV in c3008d17e4 7ecce63091; do
cd "$B/checkouts/evolution-$REV"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
"$V" -P - "$B" "$REV" <<'PY'
import os,sys,json,time,logging,subprocess,yaml
from pathlib import Path
from dataclasses import asdict
from contextlib import ExitStack,closing
from collections import Counter
from official_alfworld import OfficialWorker, native_worker,order_tasks,evaluate
from replay_alfworld import ReplaySession
from benchmark_env import execution_environment
from benchmark_online import read_checkpoint,messages_digest
from benchmark_order import candidate_first_questions
from smoke import digest
from product_baseline import ProductSession,BUDGET,LIMIT,E5_SHA,MODEL,fingerprint,selection_digest
B=Path(sys.argv[1])
transfer=sys.argv[2]=='7ecce63091'
names=('skills','lessons') if transfer else ('recommended','advanced')
n=5 if transfer else 3
U=B/'upstream/AgentMemoryBench'
W=B/'assets/alfworld-native-python39'
base=B/'receipts/product-v1-alfworld-dev.json'
assert digest(base)=='0f076fdf01194b13a0c6cc26bc946e4e55ab1b1102c68f3f2ed0e5506abd812a'
prev=read_checkpoint(base.read_bytes())
p=prev['protocol']
assert p['model']==MODEL and p['split']=='train_valid' and (p['budget'],p['limit'])==(BUDGET,LIMIT)
command,env=native_worker((W/'venv/bin/python').absolute(),(W/'worker').resolve(),U,p['split'])
assert p['worker_native']==env
tools=yaml.safe_load((U/'configs/tasks/alfworld.yaml').read_text())['default']['parameters']['tools']
indices=[r['index'] for r in p['panel'][:n]]
def replay(worker,index,arm):
 session=ReplaySession(arm['history'])
 outcome=worker.run(index,session)
 assert not list(session.messages) and outcome['result']==arm['native'] and outcome['status']==arm['status']
 assert outcome['result']['result']==int(arm['correct']) and outcome['environment_reward'] in (0.,1.)
 assert len(outcome['result']['log'])==arm['steps']
 return outcome['environment_reward'],session.actions
from best_memory import BestMemory,Source,SourceRef,advanced_config,recommended_config
from best_memory.plugins.feedback import ExecutionFeedback
from best_memory.plugins.action_examples import ActionTraceRecorder
from best_memory.openai_model import OpenAIModel
from best_memory.models import identity
from agentmemorybench_adapter import AgentMemoryBenchMemory,ReplayableFormationModel
from onnx_embedding import LocalE5
from openai import OpenAI,AsyncOpenAI
from product_baseline import PRODUCT
from development_passages import PassageCache
E=B/'models/multilingual-e5-small'
class Trial(AgentMemoryBenchMemory):
    def __init__(self,tag,model):
        self.tag=tag
        self.former=model
        self.delivery=[]
        self.learning=[]
        super().__init__(dict(profile=PRODUCT,embedding_dir=E,budget=BUDGET,limit=LIMIT))
    async def _start(self,**kwargs):
        embedding=LocalE5(E,cache_queries=False)
        assert embedding.manifest_sha256==E5_SHA
        embedding.passage_cache=PassageCache(B/'receipts/development-passages')
        enhanced=self.tag!='recommended'
        app=BestMemory.advanced(embedding,self.former) if enhanced else BestMemory.recommended(embedding)
        assert app.config==(advanced_config() if enhanced else recommended_config())
        self.product_context=app
        e=(await app.__aenter__()).engine
        self.cfg=asdict(app.config)
        self.cfg["bindings"]=[{**asdict(b),"options":asdict(opts),"version":spec.contract_version}
                              for b,spec,_,opts in app.runtime.plan]
        async def recall(*args,**kwargs):
            hits=await e.recall(*args,**kwargs)
            self.delivery.append(dict(selected=selection_digest(hits),layers=dict(Counter(h.layer or 'source' for h in hits))))
            return hits
        async def observe(access,space,records):
            outcome=self.reward
            assert outcome in (0.,1.)
            refs=tuple(s.ref for s in records)
            token=identity('observation',*(r.source_id for r in refs))
            result=Source(SourceRef(space,'inline',token,'1'),{},'environment',None,json.dumps(dict(reward=outcome)))
            observed=await e.observe(access,space,[*records,result])
            formed=[]
            if enhanced:
                feedback=ExecutionFeedback(token,bool(outcome),(result.ref,),outcome)
                receipt=await app.runtime.get("actions",ActionTraceRecorder).record(e,access,refs,feedback=feedback)
                if receipt:
                    formed.append(receipt)
                    formed.extend(await e.run_processor(access,space,self.tag if transfer else "skills"))
            layers=[]
            for receipt in formed:
                hit=await e.read_evidence(access,receipt.ref)
                assert hit and result.ref in hit.sources and set(refs)<=set(hit.sources)
                layers.append(hit.layer)
            self.learning.append(dict(inputs=fingerprint([asdict(r) for r in refs]),reward=outcome,
                profile=len(observed)-len(records)-1,layers=layers,formed=fingerprint([asdict(r.ref) for r in formed])))
            return observed
        return ProductSession(observe,e.sync_index,recall)
    def learn(self,history,reward):
        self.reward=reward
        self.update_memory("alfworld",history,{})
params=p['parameters']
seed=p['seed']
assert params==dict(model=MODEL,temperature=0,max_tokens=256,extra_body={'chat_template_kwargs':{'enable_thinking':False}})
pairs=[(r['case'],r['index']) for r in p['panel'][:n]]
first=candidate_first_questions(pairs,seed)
def task_order(pair):
    return list(reversed(names)) if pair in first else list(names)

import statistics
t=time.perf_counter()
if transfer:
    path=B/'receipts/advanced-transfer-Lo9DRYWB/audit.json'
    assert digest(path)=='d3fcf49d893b9b153ca787cadfa9e248970f3d6d6233c11931d2d19917bcfaa5'
else:
    path=B/'receipts/advanced-alf-dRIxPBiS/audit.json'
    assert digest(path)=='3e0098d55a4979c8c297df84c6d9b10c3c5092563f88159250e4719fd61ccf35'
report=json.loads(path.read_bytes())
pr=report['protocol']
assert report['done'] and fingerprint(pr)==report['protocol_sha'] and pr['source']==digest(base)
assert pr['pairs']==[list(pair) for pair in pairs]
if transfer: assert pr['processors']==list(names)
assert pr['commit']==subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
assert pr['env']==execution_environment() and pr['worker_env']==fingerprint(env)
assert pr['params']==params and pr['seed']==seed and pr['encoder']==E5_SHA
assert (pr['budget'],pr['limit'],pr['formation_tokens'],pr['formation_thinking'])==(BUDGET,LIMIT,2048,False)
assert pr['upstream']==subprocess.check_output(['git','-C',str(U),'rev-parse','HEAD'],text=True).strip()
for name in names:
    arms=[r['arms'][name] for r in report['rows']]
    print(name,'native',[a['correct'] for a in arms],'actions',[a['answer_calls'] for a in arms],
          'formation seconds',round(sum(a['formation_seconds'] for a in arms),3),
          'p50',round(statistics.median(t for a in arms for t in a['recall']),3))
    print([a['delivery']['layers'] for a in arms], [a['formed']['layers'] for a in arms])
print('time',report['seconds'],'protocol',report['protocol_sha'],'calls',len(report['trace']),flush=True)
model=ReplayableFormationModel(None,report['trace'])
with ExitStack() as stack:
    memory={name:Trial(name,model) for name in names}
    for name,m in memory.items():
        stack.callback(m.close)
        assert fingerprint(m.cfg)==fingerprint(pr['config'][name])
    worker=stack.enter_context(closing(OfficialWorker(command)))
    assert order_tasks(worker.indices,seed,n)==indices
    actions=0
    for pair,row in zip(pairs,report['rows'],strict=True):
        assert pair[1]==row['index'] and row['order']==task_order(pair)
        for name in row['order']:
            arm=row['arms'][name]
            reward,count=replay(worker,pair[1],arm)
            assert arm['environment_reward']==reward
            actions+=count
            m=memory[name];hist=arm['history']
            start=next(i for i,x in enumerate(hist) if x['role']=='assistant')
            messages=m.use_memory('alfworld',hist[:start])
            assert messages_digest(messages)==arm['initial_messages_sha'] and m.delivery[-1]==arm['delivery']
            m.learn(hist,reward)
            assert m.learning[-1]==arm['formed']
    model.finish_replay()
print('verified',actions,'seconds',round(time.perf_counter()-t,3))
PY
done
```

## 并行处理独立画像分组

`ee7d4a9` 在 14 复用 LongMemEval-S 开发台账的完整历史。仅改变 `BestMemory.advanced(..., profile_parallelism=3)`，使用同一 Qwen 模型和存储实现，分组、输入、来源范围、事务和输出顺序相同。此实验测量写入到画像发布，未运行答题和判分。分组输入由可见历史生成，题目和参考答案未参加形成。

| 完整开发历史 | 原始消息 | 两边各自模型调用 | 串行时间 | 并发 3 组时间 | 实时形成条数，串行 → 并发 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 开发台账第一份 | 470 | 49 | 42.632 秒 | 27.803 秒 | 112 → 116 |
| 开发台账第二份，先跑并发 | 515 | 53 | 54.272 秒 | 31.938 秒 | 122 → 125 |

两份历史都核对了串行和并发的形成请求指纹。形成用时分别下降 34.8% 和 41.2%，每份两种装配请求数一致。实时分类响应存在差异，表内事实数反映对应运行。用相同的已保存响应分别回放两种配置后，事实版本、原文坐标和发布顺序逐条一致。14 的独立复核重放 204 个响应位置，重现两份历史的 234 条事实，在线模型调用为零。SDK 回归另覆盖并发组失败、禁止部分发布、消费偏移停在原位置及完整重试。

两份在线回执位于以下目录。用下面的命令只读复核。并发是可选的吞吐配置，默认仍为串行。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/profile-parallel-fkRazvX4"
R="$B/receipts/profile-parallel-repeat-NIQqcoPt"
D="$S"
cd "$S/checkout"
export B D PYTHONPATH="src:benchmarks:$PWD:$S:$B/omni-deps:$B/arena-deps:$B/dbbench-skillnudge-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$B/omni-venv/bin/python" -P "$S/replay.py" "$S/comparison.json"
"$B/omni-venv/bin/python" -P "$S/replay.py" "$R/comparison.json"
```

| 14 原件 | SHA-256 |
| --- | --- |
| `profile-parallel-fkRazvX4/comparison.json` | `9a49c2e979d182b04e2b4a962da9890660eb8e0f1b396abc7a9f2446f7146fa5` |
| `profile-parallel-fkRazvX4/independent-replay.json` | `3647db6543e0debfc7cc14c0a42e563d1f8f091518ba4f0b258f973db69f81bc` |
| `profile-parallel-repeat-NIQqcoPt/comparison.json` | `7d7108f7d0c3a333d8356a94de770517cbe7168755441ce1d082c924fc02a95f` |
| `profile-parallel-repeat-NIQqcoPt/independent-replay.json` | `28bdd1cb10121001cffe265eef670df91bc3b151cbf41779d7d9496aaeb06010` |

## 具名参与者的画像形成

默认 Advanced 使用 `user` 作为画像主体。14 上的统一全量启动回执显示，LoCoMo 的首份具名历史没有触发画像调用，LongMemEval-S 的首份角色标注历史触发了 58 次。在 `cb9ccc7` 用同一套[参与者策略](../docs/guides/advanced.md#为同一会话中的多位参与者形成画像)比较两种输入。候选允许具名的参与者和 `user`，排除宿主指定的四个服务角色。工厂只读取 SDK 依赖及固定身份策略。

从各自已登记的开发面板按顺序取不同历史的首个完整会话。此轮只测形成和召回。模型未收到评估问题、答案或判分。召回探针仅使用可见的发言人和画像类别。逐条校验主体、精确源版本、引用字符坐标和请求空间。

| 输入 | 原始消息 | 默认 → 候选形成条数 | 默认 → 候选召回条数 | 候选新增形成请求 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo 具名会话一，2 位发言人 | 18 | 0 → 8 | 0 → 8 | 2 |
| LoCoMo 具名会话二，2 位发言人 | 20 | 0 → 11 | 0 → 11 | 2 |
| LongMemEval-S 角色标注会话 | 8 | 0 → 0 | 0 → 0 | 0，复用 1 次同输入分类 |

具名会话的候选形成及索引分别用时 2.822 和 3.164 秒，默认分别用时 0.535 和 0.540 秒。角色标注会话中，候选复用的分类请求逐字匹配，四条助手原话均可直接回读。整体 6 个形成响应位置在 14 离线复现，用时 9.43 秒，新增模型调用为零。事实条数衡量带出处的形成结果，原生答题贡献单独测量。

14 已在同一提交派发 LoCoMo、LongMemEval-S 各 3 题开发配对。两种 SDK 装配分别对同一发布归档重答，使用完整可见历史和官方评分，原始命令见 `$B/receipts/conversation-participant-native-f2r3OCJR/run.sh`，题单轮换为 `2026-W51-conversation-participants-v1`。LoCoMo 的 3 个共同有效配对来自三份历史，默认与候选均答对 3/3，各自对照 Counterparts 也为 3/3。候选交付在 3/3 题上发生变化，形成请求由 0 次增为 185 次，召回 p50 从 166.02 增至 268.51 毫秒。两份审计复算 12 次官方判分和 6 份 Counterparts 公开上下文，SDK 正文记录保留摘要。原件 `locomo-advanced-audit.json` 和 `locomo-participants-audit.json` 的 SHA-256 分别为 `dff752030c72e463cfb4bde52951a89f48031bc962340e8cd32dd59213fb96da` 与 `dedf02808739198895f4c8f3149544ae7c3e8824eca13a3ed417a3d7f42f161d`。LongMemEval-S 也已完成，三份历史各一题，3 对有效。默认和候选均为 3/3，两轮分别使用同一 Maasv 公开上下文重答，基线均为 1/3。候选改变全部 3 道题的交付，形成请求由 143 次变为 141 次，召回 p50 从 346.11 增至 377.04 毫秒。两份审计共复算 12 次官方判分，并核验 6 份 Maasv 公开上下文。原件 `longmemeval-s-advanced-audit.json` 和 `longmemeval-s-participants-audit.json` 的 SHA-256 分别为 `0be3bb21695a463424405c4bcb15f709571fcf1b559ce6343f3577b2dc3d92ad` 与 `8dbcbb8fff0637fc4ad779f45726b82d8fd7f78802ba43f6b4c85240e9f23b3a`。

两套开发小样的默认装配均已答对全部题，无法测出画像对错误案例的作用。具名画像保留为可选能力，暂不调整 Advanced 默认配置。

在 14 复核形成原件。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/conversation-participants-3oNgYZXb"
D=$(mktemp -d "$B/receipts/conversation-profile-recheck-XXXXXXXX")
cp "$S"/{probe.py,replay.py,formation-probe.json} "$D/"
cd "$S/checkout"
export B D PYTHONPATH="src:benchmarks:$PWD:$D:$B/omni-deps:$B/arena-deps:$B/dbbench-skillnudge-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
"$B/omni-venv/bin/python" -P "$D/replay.py"
```

| `$S` 原件 | SHA-256 |
| --- | --- |
| `formation-probe.json` | `73a5e3021800b82f2ef5827c085f91e2704adf9f312138e80722c3e1b8a46c0d` |
| `formation-replay.json` | `96fdc78f1d26093e575b8344ab14c3082800f94123cb9c583cff0bb01ee0ac87` |

## 画像更正与例外的来源关联召回

`e4933b8` 比较默认 `BestMemory.advanced(embedding, model)` 与同一 SDK 的 `profile_updates=True`。两侧共用三份完整的 32K 原生历史、分类响应、E5 向量及 48,000 字符预算。5 道轮换题均按原生选项和官方规则判分。完整答题输入一致的 2 道题共用首臂响应。

| 指标 | 当前 Advanced | 同步更新候选 |
| --- | ---: | ---: |
| 共同有效题 | 5 | 5 |
| 答对 | 3/5 | 3/5 |
| 形成的画像事实 | 62 | 62 |
| 形成的更正或例外 | 0 | 2 |
| 交付更正或例外的题 | 0 | 2 |

候选在 3 道题改变了答题输入，5 对均持平。形成阶段共发起 21 次模型请求，候选复用对照的画像分类响应。在线墙钟为 204.704 秒。14 已离线复算 3 份历史、21 个形成请求和 10 个原生判分。这个开发轮确认了形成和证据交付，Advanced 默认继续使用现有装配。

在 14 进入 `$B/receipts/profile-updates-sdk-DOAFyp31/checkout`，其中 `B=$HOME/best-memory-eval`，按以下方式核对已有回执。省略 `--replay` 时使用新的输出路径和已配置的模型环境。

```bash
D="$B/receipts/profile-updates-sdk-DOAFyp31"
export PYTHONPATH="src:benchmarks:$PWD:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
"$B/venv/bin/python" -P benchmarks/advanced_persona.py --root "$B" \
  --profile-updates --offset 35 --count 5 --formation-attempts 3 \
  --formation-retry-max-tokens 4096 --output "$D/persona-native.json" --replay
```

原始回执 SHA-256 为 `34067a29b00abe03755002135b209992e3099501692e1f7210edf92c6a667a84`。

### 原始来源触发的画像关系补查

`a4ee145` 让 `profile.updates.expand` 在启用 `profile_source_anchors` 时接受已命中的原始来源版本。14 的 SDK 校验只用原文检索通道，由原话补出对应更正，收窄白名单后只交付指定原文，撤回另一父来源后旧关系失效。默认 Advanced 继续采用现有装配。

先在 14 重放上述已用的 3 份 Persona 历史及 5 道开发题。两套 SDK 消费完全相同的 24 个模型响应位置并核对归档对照的 5 次证据交付。两套各交付 2 次 `profile_evolution`，5 道题的上下文全部相同。用时 10.556 秒，在线模型调用为零。

再按固定轮换 `2026-W51-profile-origin-1`，用统一 SDK 主入口运行另外 3 位用户的原生小样。两侧使用相同的原生题单、模型与 32K 历史协议。

| 装配 | BestMemory | 同轮完整上下文 | 形成 / 召回模型请求 | 墙钟 |
| --- | ---: | ---: | ---: | ---: |
| 画像更新 | 3/3 | 1/3 | 12 / 0 | 220.770 秒 |
| 画像更新 + 原文锚点 8 条 | 3/3 | 0/3 | 12 / 0 | 213.808 秒 |

两套 SDK 对三道题交付的引用、顺序和上下文摘要全部一致。共核对 12 个官方判分。完整上下文对照各自发起了三次答题，同一题在两轮对照中的判分发生一次变化。该样本没有观察到原文锚点带来的交付或答题收益。选项继续按需启用。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/profile-source-updates-bdNnqDo0"
cd "$D/checkout"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$PWD:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
OUT=$(mktemp -d)
for f in profile_updates profile_source_updates; do
  "$V" -P benchmarks/replay_persona.py --root "$B" --run-dir "$D/$f" \
    --output "$OUT/$f-audit.json"
done
```

想重新答题时，在同一检出将 `--output` 换成全新目录，并使用 `benchmarks/evaluate.py --tier l2-3 --panels persona --rotation 2026-W51-profile-origin-1 --jobs 1 --candidate-factory examples.evaluation_candidate:<函数名>`。函数名沿用表中两份回执的子目录名。

| `$D` 原件 | SHA-256 |
| --- | --- |
| `archived-replay.json` | `59123815e649db54cedef00055a8fba4a89a810d24187af474476f7149d6a636` |
| `profile_updates/persona.json` | `6c6ce72b69204b32628d521b3740e2221db26b67c23f0bc0b3df20853e19b02a` |
| `profile_source_updates/persona.json` | `fb5d1f182329e7ef2bd2826391b3d43f755b7273530f789757c027b73a770784` |
| `paired-persona.json` | `ec4ea13c608ba8b1fa29882ee15cd3f0e33e0df900ce21f1f0da8cbd5d8aaa60` |

### 通过 SDK 完成插件接入原生可见回执

`e13f27a` 在 14 上比较普通 Advanced 与 `BestMemory.advanced(embedding, model, execution_lessons=True)`。两轮各自从空记忆开始，使用同样的 3 个连续开发游戏、原生动作和评分协议。ALFWorld 官方 Session 的最后一条环境奖励经独立来源传给完成插件，最终判分只用于评估。两轮的 SkillNudge 对照也收到各自环境实际发出的奖励。

| 指标 | 普通 Advanced | 执行经验候选 |
| --- | ---: | ---: |
| 完成游戏 | 2/3 | 2/3 |
| 同轮 SkillNudge | 1/3 | 1/3 |
| 形成技能 / 失败提醒 | 0 / 0 | 2 / 0 |
| 交付技能的请求数 | 0 | 2 |
| 形成模型调用 / 召回模型调用 | 3 / 0 | 6 / 0 |
| 候选原生动作生成请求 | 48 | 48 |
| 墙钟 | 185.632 秒 | 188.495 秒 |

候选处理器从两次成功产生两条技能，对一次失败返回空提案。后两局实际收到了技能与行动轨迹。逐局胜负持平。3 对来自一条连续开发序列，支持接入和证据交付验收。默认 Advanced 继续使用当前装配。

`8ae65ca` 用 14 的原生 Worker 复放 12 条轨迹、190 次动作以及针对这些轨迹录下的环境奖励和原生判分。再从空 SDK 状态消费每局已保存的原始交互及奖励，逐题重建并核对 6 次实际注入的上下文指纹、具名处理器与 9 个形成响应。复核无需再次调用模型。此 SDK 回放目前要求候选召回阶段没有模型调用。

在 14 使用带上述提交的检出。在线轮次由统一入口分别传 `--candidate-preset advanced` 与 `--candidate-factory examples.evaluation_candidate:execution_lessons`，两轮都用 `--tier l2-3 --panels alfworld --rotation execution-lessons-dev-v1` 及独立输出路径。已有回执的离线复核如下。复核普通 Advanced 时将工厂参数换为 `--candidate-preset advanced`，并将原件目录后缀换为 `base`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/execution-lessons-RhjnIBPp"
W="$B/assets/alfworld-native-python39"
export PYTHONPATH="src:benchmarks:$PWD:$B/dbbench-skillnudge-deps:$B/product-e5-deps:$B/arena-deps"
"$B/venv/bin/python" -P benchmarks/replay_alfworld.py \
  --agentbench "$B/upstream/AgentMemoryBench" \
  --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json" \
  --worker-python "$W/venv/bin/python" --worker-root "$W/worker" \
  --embedding-dir "$B/models/multilingual-e5-small" \
  --candidate-factory examples.evaluation_candidate:execution_lessons \
  --receipt "$D/learned/alfworld.json" --output "$OUT" --workers 2
```

| 14 上的原件，相对于 `$B/receipts` | SHA-256 |
| --- | --- |
| `execution-lessons-RhjnIBPp/base/alfworld.json` | `045a8898e9c1b10c5a798ecb36d662a1cfdc6faa679160c7a74b2dc116d6723c` |
| `execution-lessons-RhjnIBPp/learned/alfworld.json` | `c8405f87f8385f6a3a8d243dab11ce52e24b9f26032bc9f16827a1fccc664012` |
| `execution-lessons-replay-iA2rueIN/base.json` | `ee70e697423a7d1375bb94f7ee1a2d0ff579d810ee99c02ba02c05e7e27918f5` |
| `execution-lessons-replay-iA2rueIN/learned.json` | `e2e1dc16456b03bfce5df3a21e303a50cd6b4a99b98a9b653e038ac69acecc14` |

## 按原文区间比较证据覆盖

`af929c7` 在 14 上重建已登记的 5 道 PersonaMem-v2 开发题、2 份完整历史和 12 个形成响应位置。沿用归档版排序和预算，只在同一候选列表上分别调用原版 `budget.compose` 和 `coverage_by_interval=True`。原版的 5 对判分已复算。更新后的选材没有在这批已用开发题上重新送给答题模型。

| 形成方式 | 累计候选事实 / 可定位引文 | 改变选材的请求 | 完整原文交付，原版 → 区间版 | 事实交付，原版 → 区间版 |
| --- | ---: | ---: | ---: | ---: |
| 整条画像 | 116 / 116 | 0/5 | 278 → 278 | 4 → 4 |
| 逐段画像 | 257 / 257 | 2/5 | 282 → 282 | 3 → 3 |

逐段画像上新增 6 次完整来源交付，同时换出 6 次。计数以请求为单位，同一来源跨请求可能出现多次。这个诊断验证了字面原文的选材变化，无法衡量被换入内容的答题价值。

探针在 14 重新加载两个版本的组装器。复核沿用归档 SDK 与原生判分，只在新目录写入候选选材的统计。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/persona-interval-coverage-rAFsJ6yD"
ARCHIVE="$B/receipts/persona-profile-resume-eTncncWk"
OUT=$(mktemp -d "$B/receipts/interval-legacy-replay-XXXXXXXX")
ln -s "$D/checkout" "$OUT/checkout"
cd "$(cat "$ARCHIVE/checkout.txt")"
export PYTHONPATH="src:benchmarks:$PWD:$B/persona-official-deps:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
"$B/venv/bin/python" -P "$D/legacy-selection.py" "$B" "$OUT" "$ARCHIVE"
```

| `$D` 原件 | SHA-256 |
| --- | --- |
| `legacy-selection.py` | `7260cdb2ad1229da86a0a2b264d4fddeb7bd04752cfc509f85aa77da365c18b1` |
| `legacy-selection.json` | `ff7f8c866ed6b1edd79ea163fde0ffafe3988f35c982373d7e4f234c36f48fde` |

### PersonaMem-v2 同排序原生对照

在同一公开开发清单的第 41～45 题测试，使用 5 份完整历史。两臂用完全相同的逐段画像形成结果，均形成 201 条事实。每道题在进入组装器前核对排序、来源精确版本、区间及正文摘要。仅候选组装器设置 `coverage_by_interval=True`。

| 指标 | 按来源版本 | 按原文区间 |
| --- | ---: | ---: |
| 官方判分 | 3/5 | 3/5 |
| 原始证据交付次数 | 255 | 255 |
| 派生事实交付次数 | 0 | 0 |
| 总交付字符 | 239,934 | 239,934 |
| 召回 p50 | 114.27 毫秒 | 134.71 毫秒 |

五题逐一核对后，证据选材、顺序及实际答题输入均一致，因此每题只发起一次答题请求。这轮共发起 15 次形成模型请求取得 14 个实际形成响应，在线耗时 301.532 秒。开发数据上没有观察到答题收益，区间覆盖继续按需启用。

离线重算验证了 5 份历史、28 个双臂形成响应位置及 10 个判分。201 条事实候选中，57 条排在最后一条实际交付证据之前，其中 23 条的来源全文出现在本次交付中。区间覆盖的改变没有让其余事实进入上下文。后续消融需区分排序、预算竞争和来源重复。

```bash
cd "$D/checkout"
"$B/venv/bin/python" -P benchmarks/advanced_persona.py --root "$B" --interval-coverage \
  --offset 40 --count 5 --formation-attempts 3 --formation-retry-max-tokens 4096 \
  --output "$D/native.json" --replay
```

在线运行使用新输出文件路径、模型环境并省略 `--replay`。原始回执 `native.json` SHA-256 为 `2cf4285818e6bac8fb7c43f21999f85aec4c48e90d45f306ebff16e50d5040eb`。

| `$D` 复核原件 | SHA-256 |
| --- | --- |
| `native-audit.log` | `70b1b9dc4efefbb27a93bd619d6bfab2d94596f3317249a89bbf42d92023301a` |
| `rank-coverage-overlap.py` | `3cba63ca18c976692921acd9b5f5b80b580aa5ac5ebc8b2946b855f1865034cd` |
| `rank-coverage-overlap.json` | `d8286a2f08e335d53f100c6a55920cda167ae03d09e5a9afbfa8b2b3c371f16d` |

### 将成功操作示例迁移到通用 SDK

`6fd3ced` 在 14 上从已原生复核的 120 局 ALFWorld 开发轨迹恢复显式的环境结果。独立读取原始工具调用及返回，复核 SDK 的 `ActionTraceRecorder`、`action.complete`、`action.example.curate` 与按任务标题的示例检索。90 个可见成功结果形成 90 条可回读示例，逐字核对 786 个操作的名称和参数。30 个未成功任务均未形成成功示例。这份原件上的环境结果与原生判分逐条一致。整个复算用时 14.836 秒，模型调用为零。

这个复算验证了真实轨迹到生产 SDK 的接入路径。此前冻结研究配置的 151 局成绩保留在[原配置报告](agentbench-alfworld-sealed-scenes-report.md)，两套装配分别结算。

从 14 的 `$B/receipts/configured-alfworld-reserve-A1QwaZN0/checkout` 使用同目录的探针可重新校验。探针读取固定的旧训练回执及其原生复核结果，并在指定的新目录写入一份统计。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/configured-alfworld-reserve-A1QwaZN0"
OUT=$(mktemp -d "$B/receipts/execution-example-replay-XXXXXXXX")
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$PWD:$B/dbbench-skillnudge-deps:$B/arena-deps:$B/product-e5-deps"
"$B/venv/bin/python" -P "$D/replay-example-bridge.py" "$B" "$OUT"
```

| `$D` 原件 | SHA-256 |
| --- | --- |
| `replay-example-bridge.py` | `5c7666e776bb4788a4078a69494a9652b6150455d0d53363a73b8a0475ccabc0` |
| `replay-example-bridge.json` | `332e29dc28b11e8bec231fc8dd4f131bf9fd44106c2cfee66f7556b25cfbd3f8` |

在 `9bbec15` 上，`execution_lessons` 与 `execution_examples` 工厂使用相同的 ALFWorld 原生模型、种子、题序和 5 局连续开发历史。后者只增加成功示例及其检索通道。两组各自与原生 SkillNudge 配对，使用同一可见环境回执。所有 5 个共同游戏均取得评分。

| 指标 | 技能与失败提醒 | 增加成功示例 |
| --- | ---: | ---: |
| 完成游戏 | 2/5 | 2/5 |
| 同轮 SkillNudge | 1/5 | 1/5 |
| 形成成功示例 / 交付次数 | 0 / 0 | 2 / 6 |
| 形成模型调用 / 召回模型调用 | 10 / 0 | 10 / 0 |
| 候选动作生成请求 | 88 | 89 |
| 墙钟 | 303.887 秒 | 467.180 秒 |

两种 SDK 装配逐局持平。增加示例的候选在四次请求交付了示例。原生复核重放 20 条轨迹和 351 个助手动作，SDK 复核核对 10 次候选注入与 20 个形成响应。单条开发序列的结果不足以升级默认装配。

基于既有封存场景的研究结果及 120 条轨迹的 SDK 接入复算，已用 `6fd3ced` 对同一成功示例工厂启动 120 局公开开发配对。目录为 `$B/receipts/execution-examples-dev-pool-Cg7R6g0s`。第二批封存场景还未派发。正式轮次须先结算开发配对并冻结候选，按[通用 SDK 场景复验协议](agentbench-alfworld-sealed-scenes-report.md#通用-sdk-的第二批场景)执行。

| 14 上的原件，相对于 `$B/receipts/execution-examples-q4cN20oX` | SHA-256 |
| --- | --- |
| `lessons/alfworld.json` | `a13c80b0c30e88dc5a7529b35bee8d288deacb123c345c762239ff70608932c0` |
| `lessons-audit.json` | `73c55a6b360cd194197060ef5c8133ad10848bb9918117ef487f89baffb7158d` |
| `examples/alfworld.json` | `3ba4dd9287176a94b956546a45ce09f44cd51a19a53830c32d5b90d446e7d72c` |
| `examples-audit.json` | `957cf75d6bb504ea39a57c81f3e51b2852e0f9080ac40eab2c01606a85bdc32b` |

## 计量分块的实测索引与召回

在 14 的 [`ca10d7c`](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/ca10d7c) 比较 `BestMemory.advanced(embedding, model)` 与 [注入正文分词计量器的同一构造入口](../docs/guides/advanced.md#按编码器的实际限制分块)。从已暴露的 MemoryArena 数学开发快照取面板中最先完成双臂的两篇论文。按原生动作回执依序重建 17 个请求的完整可见前史，包含每篇各自的初始占位。两侧使用相同版本的 E5、SDK、查询、来源身份及 48,000 字符交付预算。只改变写入向量索引的分块。

| 指标 | Advanced | 同一装配增加计量分块 |
| --- | ---: | ---: |
| 索引来源 | 17 | 17 |
| 实际向量窗口 | 624 | 1,293 |
| E5 截断窗口 | 592 | 0 |
| 受长度截断影响且未被重叠窗口补回的非空白字符 | 53,701 | 0 |
| 实际索引累计用时，秒 | 120.544 | 218.753 |
| SDK 召回累计用时，秒 | 3.431 | 3.862 |

按实际分词器坐标独立核对，原先遗漏的 53,701 个字符全部进入新区间，先前覆盖的位置没有丢失。17 次请求中，2 次交付的来源集合和正文摘要发生变化，均从 3 条整份来源变为 2 条。原文仍可按同一版本回读。此次模型回答、形成和裁判调用均为 0。索引覆盖增加的同时，向量窗口数增至约 2.07 倍，实际交付条数可能下降。计量分块适合作为宿主显式选择，原生问答收益仍待配对验证。

14 上的原件位于 `$B/receipts/advanced-measured-math-ksvBxrP0`。在其 `checkout` 中使用 `run.sh` 声明的 E5 与原生依赖，并运行 `"$B/omni-venv/bin/python" -P "$D/replay.py" "$B" "$OUT"`，其中 `D` 指上述目录，`OUT` 指新回执路径。该脚本逐条核对原生已保存动作和评分，只将当时可见的输入交给 SDK。

| 原件 | SHA-256 |
| --- | --- |
| `replay.py` | `5dce822e1d75c9b5222c3855460b544d3ceaed353250014a6896ff0b91afb346` |
| `replay-result.json` | `93347b05aa03daf11a6c8609ea930a4a141ad26b8d378217b4d5335ef5d6fc28` |
| `position-proof.json` | `4199f1573cc44605ad095d33459290773438d140a01d54e73382617e49227a7d` |

### 原生数学同题对照

原生推理入口可以通过 `--compare-advanced` 将显式配置的 SDK 候选与同次运行的默认 Advanced 配对。两臂分别从该论文的初始观察出发，继续执行各自的原生历史。两侧共用原始题目、动作模型、工具、裁判及预算。输出保留实际装配、模型调用的交付记录和官方动作日志。SDK 交付计数按发生的召回登记，原生动作回执保留各次尝试与可复用请求摘要。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/advanced-measured-native-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$PWD:$B/arena-deps:$B/product-e5-deps:$B/omni-deps"
export TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$B/omni-venv/bin/python" -P benchmarks/official_memoryarena_math.py \\
  --upstream "$B/upstream/MemoryArena" \\
  --dataset "$B/data/memoryarena-da1a37c8/formal_reasoning_math/data.jsonl" \\
  --panel "$B/receipts/memoryarena-math-panels-v1.json" \\
  --embedding-dir "$B/models/multilingual-e5-small" \\
  --base-url "$MODEL_ENDPOINT" --model qwen38_27b_junlian_tp4 \\
  --no-reasoning-thinking --smoke --compare-advanced \\
  --candidate-factory configured_candidate:measured_advanced --output "$D/native.json"
```

凭据通过 `BEST_MEMORY_API_KEY` 注入。冒烟只执行冻结开发顺序中的首篇完整论文。配置候选也可沿用官方长上下文对照，省略 `--compare-advanced` 即可。数学与物理联合入口通过额外传入 `--physics-dataset` 使用原生联合面板。

14 已在 [`8379793`](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/8379793) 启动首篇开发论文，编号 6，共 10 个原生会话。两个回环 HTTP 后端各通过初始化、向量写入及召回，原样读回同一段工具式来源，实际 SDK 装配只有计量分块相关绑定不同。原生对照首个请求已按题目与背景复原，初始观察、SDK 实际交付、原生动作请求摘要和默认 Advanced 装配指纹均一致。两臂按冻结论文的任务顺序继续执行。

运行目录为 `$B/receipts/advanced-measured-native-4T8GoWJD`。预检 `http-preflight.json` 的 SHA-256 为 `fbb1ed05b5aa3f3c5a251b9d354c6ccd24f1b12ada0787e67d5b46ef3e43fdc4`。首项核对 `first-native-input.json` 的 SHA-256 为 `48e9ae8603be51bae985aeecdc674ca2f39fa1b3e71c9e52089762818cc3d99a`。完整对照结束后由 `audit.py` 将各臂的原生动作、交付摘要、裁判记录与官方指标重新核对。用于 SOTA 验收的完整、独立样本另行执行。

14 已结算 **10/10 对原生会话**，均来自论文 6。默认 Advanced 答对 **1/10**，开启计量分块的 Advanced 答对 **0/10**，新增分块一侧 0 胜、1 负。原生平均进度分为 0.10 和 0.00，末会话成功率均为 0。复核重建两臂共 20 份 SDK 上下文、对应的动作输入及官方判分，无额外召回或形成模型调用。实际 SDK 交付字符从 316,007 到 398,934，后九次请求来自已经分叉的各自轨迹。这一轮保留了独立轨迹的真实影响，单篇论文无法将答题差异归因到某条召回证据。计量分块继续由宿主显式启用。

`native.json` 的 SHA-256 为 `23a65bbbb512302aeca91a140ed1dea582116588fef0f91d9f96891a7d70f544`。复核日志 `audit.json` 保留官方评分器的打印原文，机器可读汇总 `audit-summary.json` 的 SHA-256 为 `f90401bf75dfa34a30a1ab4bdf7f40d8f1da617a6da4201f51343e01ad01eae7`，其中绑定原生回执、原始审计日志和 `sdk-deliveries.json`。

## 语义事件与场景的形成筛查

`b69903a` 保留派生来源暂时不可用时的处理进度。24 用实际场景修复处理器复现旧版静默跳过修订。新版本收到外部来源 `ReadStatus.UNAVAILABLE` 时保留原游标和场景版本，在线读取继续略过不可用证据。外部来源恢复后，用同一个撤回事件成功发布只含有效经历的场景，没有补写事件。修复回放以及 **292** 项 SDK/HTTP 测试、**124** 项评估测试均通过，无生成模型调用。目录 `scene-repair-retry-proof-7QNNCl40/` 的 `before.log` SHA-256 为 `4575d9749277dcdb5128a7089daa6ffd83ab2a1887f44e1db915a54ed5fea935`，`after.log` 为 `85e77671ecdd496a755e6e854f349ac8408f361084606d636ae8fc77321018bd`。


事件分段、场景整理与场景补查各自使用已有 SDK 插件端口，设计参考 [EverMemOS 正式论文第 3 节、图 4 和表 3/4](https://aclanthology.org/2026.acl-long.2125.pdf)。BestMemory 首轮实验保留了现有 Advanced 作参照，新增插件默认由宿主启用。配置见[形成指南](../docs/guides/formation.md#从对话形成语义事件与场景)。

2026 年 12 月 17 日在 14 上使用 `74780fe`、`qwen38_27b_junlian_tp4`、multilingual E5-small 和共同的字符预算。LoCoMo、LongMemEval-S 各取已公开开发清单中最靠前的两份不同历史，每份取前两个长度为 4 至 36 条消息的完整会话。合计 4 份历史、8 个会话、113 条消息。形成只读取原始对话。中性读回查询由各历史的第一条消息构造。每臂 4 次，共 12 次形成和回读过程全部完成。该筛查不进行官方答题。

| 装配 | 模型调用 | 形成事件 | 事件包含的原始消息 | 可定位引文 | 可见场景 / 多成员场景 | 形成与查询合计 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 固定会话窗口 | 12 | 8 | 113/113 | 84 | 0 / 0 | 74.012 秒 |
| 按语义分段 | 36 | 19 | 102/113 | 111 | 0 / 0 | 96.238 秒 |
| 语义分段与场景整理、补查 | 43 | 20 | 104/113 | 118 | 18 / 2 | 110.083 秒 |

四份历史的稳定输入摘要均按原文、发言人、会话和观测时间重新核对。语义分段与场景两臂在启用场景步骤前有 36 对相同模型输入，其中 6 对独立响应不同。因此场景一臂多出的 1 个事件和 7 处引文不能归因于场景处理。场景整理调用了 7 次模型，产生 2 个多成员场景。按三臂合计，实际交付的原始消息分别为 104、97、91 条。分段提高了引文数量，部分段落未产生可核实的事件。下一轮保留固定与语义窗口的同输入对照，并单独复用同一批已形成事件检验场景补查。

原件在 14 的 `$B/receipts/semantic-formation-paired-Gon3v9PD`，`check_inputs.py` 重新读取官方开发清单、复核已保存的结构化请求指纹并汇总，0 次模型调用。初始探针回执中的历史散列包含每次生成的本地登记时间，应使用 `audit.json` 中重新计算的稳定历史散列。两次预检因开发清单结构读取错误在发出模型请求前停止，保留了对应日志。最终原件及复算文件如下。

| 文件 | SHA-256 |
| --- | --- |
| `probe.py` | `2ac276dc6c9fe2c84d0e5ba48a051bd00d23fbda3ddd7db74195961e921c6af4` |
| `probe.jsonl` | `22fb7a104e09ceda026f399cbb0adc8c35225d453858b64a36b227cd298d201f` |
| `check_inputs.py` | `5c9ffce9b81bcb07e0c3987944faa22e3f5e91d7c3927dab1e79d02882e2959f` |
| `audit.json` | `a371a8afbc5538d14da59ba311f0d9fd18e895fc87c032aa440ca6acc6056041` |

完整历史的原生配对通过统一入口启动。以下为在 14 检出 `1332ab7` 后的开发轮次命令，`MODEL_ENDPOINT` 与 `BEST_MEMORY_API_KEY` 由进程环境提供。该轮使用 OmniMemEval 官方原生答题和评分，和 Cachly 发布检索上下文在同模型与相同预算下配对。

```bash
B="$HOME/best-memory-eval"
D=$(mktemp -d "$B/receipts/semantic-scenes-locomo-l2-XXXXXXXX")
export PYTHONPATH="src:benchmarks:$PWD:$B/product-e5-deps"
"$B/omni-venv/bin/python" -P benchmarks/evaluate.py --root "$B" --output "$D" \\
  --tier l2-3 --panels locomo --rotation semantic-segment-scene-dev-v1 --jobs 1 \\
  --candidate-factory examples.evaluation_candidate:semantic_scenes --reuse-candidate-passages
```

### 固定事件形成后仅移除场景摘要的交付

在 14 的 `1c03a00` 版本中，重放场景一臂的 43 份结构化响应，分别启用默认交付和仅对 `semantic_scene` 设置交付上限 0。原始历史、场景索引、候选范围、排序和预算固定，同一历史的形成版本指纹在两侧完全一致。场景继续参与版本索引与成员补查。四份历史各执行两次召回，共 27.627 秒，0 次外部模型调用。

| 交付 | 原始消息 | 原始消息字符 | 事件 | 场景摘要 | 总字符 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 默认交付 | 91 | 26,645 | 11 | 9 | 39,158 |
| 场景用于补查 | 98 | 28,459 | 12 | 0 | 35,185 |

四份交付中三份变化，一份完全相同。场景用于补查的一侧还多交付一条显式画像事实。该复验衡量的是实际选材和成本，原生答题配对另行结算。下一轮可在保留已形成版本的条件下比较两种交付，不需要再次调用形成模型。

重放脚本 `replay_scene_delivery.py` 和原件 `scene-delivery-replay.json` 位于同一 14 目录。SHA-256 分别为 `ebec013742c96efc5264df92a61c70004c5343ef4928459906c1ee101913172d` 和 `c4a200f1a606837cbdb6845751aadd957263c90fb3a4b2a3b472a8499420625b`。

### 独立开关场景成员补查

14 复用 `74780fe` 同一批已冻结的 43 个形成响应。两边使用同一个已形成实例，均禁用场景摘要交付，只切换场景成员补查。LoCoMo 和 LongMemEval-S 各两份开发历史，每份两个完整会话。每份历史取三条原始消息作为诊断查询，交替执行两臂。每种条数上限内的预算、召回路径、原始来源和证据版本固定。

| 每请求条数上限 | 配对 | 有补查提案的请求 | 成员提案 | 提案进入最终交付 | 交付集合一致 |
| --- | ---: | ---: | ---: | ---: | ---: |
| SDK 默认 | 12 | 0 | 0 | 0 | 12/12 |
| 3 | 12 | 10 | 35 | 0 | 12/12 |

整轮耗时 32.993 秒，无外部模型调用。原脚本摘要在计算前排序，初次只核对交付集合和原文。下面的三臂复验按实际出参顺序计算摘要，复核了关闭和开启场景补查时的有序交付。默认条数下未观察到补查触发。条数为 3 时，补查提案全部落在最终三条证据之外。此回放衡量真实交付，可用于定位场景补查和最终选材之间的差距。它使用会话片段与诊断查询，未运行原生答题。

14 原件在 `$B/receipts/semantic-scene-expanded-members-kv3ztEaZ`。使用原形成回执目录内的冻结检出运行 `replay.py`，并保留 `results.jsonl` 与 `summary.json`。三者 SHA-256 分别为 `fe62598a83ae4cd398e918901d11c7ca0e82474a16db7286c39d43b49700eaa1`、`c3996ae105dca31304a5836f2032fe289fc0f85158c734212dc665d17cbb4636` 和 `c1b9e17b4af2cd0c7c05fc25deb2039665ed3f7a8be7bcbc079a9989d7436c05`。

### 场景补查直接返回被引用的原话

`0c06e85` 通过 `bindings.related_events.options.target = "source"` 启用引用原话补查。插件只提出已有精确引用，沿场景和成员版本复核可见性、来源政策和撤回，再进入现有排序和预算。14 上 SDK 和 HTTP 回归通过 **239/239**，包括原话可读、白名单限缩和重排期间场景成员撤回。测试日志在 `$B/receipts/scene-cited-source-validation-wFocRSvV`。

固定 43 份形成响应及两个面板的同一批短历史，三臂同实例比较关闭补查、事件补查和原话补查。每种条数上限 12 个三方配对。核对事件、原话两臂收到完全相同的候选正文及分数，按每项实际出参顺序计算交付指纹。

| 条数上限 | 请求数 | 事件 / 原话提案数 | 两臂提案交付数 | 三臂有序交付一致 |
| --- | ---: | ---: | ---: | ---: |
| SDK 默认 | 12 | 0 / 0 | 0 / 0 | 12/12 |
| 3 | 12 | 10 / 24 | 0 / 0 | 12/12 |

整轮回放用时 33.376 秒，无外部模型调用。回执目录为 `$B/receipts/scene-cited-order-KCu7WeMo`。`replay.py`、`results.jsonl` 和 `summary.json` 的 SHA-256 分别为 `5c22c2b46e75c920245ea201ded477fa245aa017b66d9edef08be68287eb7f1b`、`ca74b182bb74b62172a666d0504a29b371515237c594a7d98a66bf2e50398bd3` 和 `852fb0d547c7632c3707a3b26d10cddead2ef0a43f107b5b6d6ac7b609fd9196`。

随后在 LoCoMo 的两份完整历史上按相同三臂回放。分别接入 419、680 条原话，场景仅由前述已有形成响应覆盖的 35、39 条原话建立。每份历史按冻结开发题单选择最前的 12 道题，三臂共用 48,000 字符和 160 条上限。原话模式提出 1 个候选，未进入交付。24 道题在三臂的有序上下文逐题一致，均完整交付 **28/34** 条标注原话，原话齐全的题均为 **20/24**。用时 81.728 秒，未调用外部模型。场景覆盖范围有限，尚需验证完整历史形成后是否产生有用提案。原话模式保留为宿主选项。

完整原文回放在 `$B/receipts/scene-full-history-replay-Ev8uWhx3`。`replay.py`、`results.jsonl` 和 `summary.json` 的 SHA-256 分别为 `18366185ca17f9e0220468f781fa21b6e79d0f1a94fd512f822dd0b8d7b35077`、`962364819275b9b0e62bb76b0ec658100e4aa7ce3eae269b5483d369af59e381` 和 `b3c12425fb808f4a732149ebbc48e1943c356fa07889c67bfd154b14639ed62c`。

### 完整 LoCoMo 历史形成后的首次回放

在 14 使用 `0c06e85` 对开发题单最先出现的一份完整 LoCoMo 历史的 419 条原话形成记忆。使用同一 Qwen 模型和 E5，复用 10 个结构化请求指纹相同的旧响应。事件阶段发布 98 次并新发 114 个模型请求，场景阶段发布 98 次并新发 72 个模型请求。发布次数含版本修订。整轮用时 403.202 秒，召回阶段无模型请求。

取该历史在预先冻结开发题单里的前 12 道题。三臂共用完整形成结果，固定预算 48,000 字符和 160 条，交替运行关闭补查、补查事件和补查原话。逐题核对真实渲染输入和引用顺序，三臂 **12/12 完全一致**。均完整交付 **8/19** 条标注原话，标注齐全的题均为 **5/12**。现有上下文的字符中位数为 47,970.5，条数中位数为 144.5，1 道题触及条数上限。预先登记的原生答题筛选只比较实际输入不同的题，本轮符合条件 0 道，因此未调用答题和裁判。这一轮仅覆盖一份已接触的公开历史。

14 原件在 `$B/receipts/scene-fully-formed-dev-AqzajbHj`。使用对应冻结 SDK、该目录的 `run.sh` 以及获准的模型进程环境复跑。已保存的形成响应可由后续回放按完整请求指纹复用。

| 文件 | SHA-256 |
| --- | --- |
| `run.py` | `3114a6fa0c26f648ef1d872084aadb0ff183345480e9610aff9b401d23d4fe8e` |
| `protocol.json` | `d11d88320be6c807da773e28f33ea51d26ff223b4919144d6e8c156c7ec06cd9` |
| `formation.jsonl` | `6a390ebb033245771bb74e67a9f6c44d9f91d617b612d1c392d5db0d503bb408` |
| `results.jsonl` | `1c03643a246afcb148e2272ab8dc9f64b39fd69341f085ebfb99a6647964ea19` |
| `summary.json` | `63b989417d6d3d11cb84498636b97ef5e92d9ad213a9d74bf1447851ec731653` |

#### 固定形成后只移除事件摘要的原生配对

在 14 的 `51b86eb` 回放同一份 419 条原话的冻结形成响应。取开发题单中该历史的前 5 题，固定原生 OmniMemEval 答题、裁判、模型、题序和 48,000 字符、160 条预算。两臂均关闭场景摘要及成员补查，只在组装阶段切换事件摘要的交付。保留事件摘要的一侧逐题与前一轮冻结的实际交付摘要一致。

| 结果 | 交付事件摘要 | 省略事件摘要 |
| --- | ---: | ---: |
| 原生答对 / 共同有效 | 5/5 | 4/5 |
| 最终交付事件摘要 | 306 | 0 |
| 完整交付的标注原话 | 3 | 2 |
| 上下文字符中位数 | 47,963 | 32,061 |
| 答题 / 裁判请求 | 5 / 5 | 5 / 5 |

事件摘要独胜 1 题，4 题同判。五题实际输入均不同，属于一份已接触的公开对话。实时配对总耗时 203.486 秒，未新发形成请求。独立复核 73.141 秒，从冻结素材重建 10 份上下文，复算 10 个官方原生判分，无新模型请求。两侧实际上下文长度相差约一半，证据不足以区分摘要内容与可用上下文长度的影响。已另派发候选深度同为 640、条数上限同为 320 的小样对照，仍使用相同字符预算和题单。

原件在 14 的 `$B/receipts/scene-episode-native-pair-XqdjEr17`，`protocol.json` 中沿用原形成版本 `0c06e85`，实际召回与答题检出为 `51b86eb`。复核用 `$B/receipts/scene-episode-native-audit-dneZ9Eh7/verified-audit.py`，按原生回执的 `chars` 字段重建上下文，首次误读字段的复核日志保留。

| 文件 | SHA-256 |
| --- | --- |
| `run.py` | `95574b73bf5d7e27702e387112a1c2f59a10fcb49758931d5274b3edfc032e50` |
| `results.jsonl` | `3785f9846f7af249e4a43f1fefcace52297502ad3a0d323fb94933ec91b08c39` |
| `verified-audit.py` | `280d6dbb31b65ab4f1ac481863d1b6b1667dc303433e522c0f8ca7a9e78f051e` |
| `verified-audit.json` | `42e0e8d75ba444735d9fc4fd0b5d98fa0b9b8e11765fe42608d92b040e4656b7` |

##### 给原话侧留出相同的交付容量

仍然冻结同一份历史和题单，在 14 将两臂交付上限同时从 160 提至 320，每通道检索深度均固定为 640，字符预算保持 48,000。两臂重新使用同样的原生答题和评分流程。

| 结果 | 交付事件摘要 | 省略事件摘要 |
| --- | ---: | ---: |
| 原生答对 / 共同有效 | 5/5 | 4/5 |
| 最终交付事件摘要 | 309 | 0 |
| 完整交付的标注原话 | 3 | 3 |
| 上下文字符中位数 | 47,970 | 47,986 |
| 答题 / 裁判请求 | 5 / 5 | 6 / 5 |

逐题胜负与上一轮一致。纯原话侧五题的输入均变动，摘要侧四题的输入与上一轮相同。在线耗时 246.918 秒，复核耗时 65.197 秒，核对 10 份实际输入和 10 个官方判分，未新发形成请求。两侧实际长度接近时仍观察到同一题的差异，样本仍只覆盖同一份开发历史。14 已派发冻结开发题单中第二份完整 LoCoMo 历史的独立运行，使用相同预算与消融条件。

14 原件在 `$B/receipts/scene-episode-capacity-pair-kQ4kSntQ`，复核在 `$B/receipts/scene-episode-capacity-audit-KaEq1gSJ`。`results.jsonl` SHA-256 为 `3c48d67fed097c3f221edb7a2ebf59bb70ff983e2e664d623e21d9741946af35`，`audit.py` 为 `877ed29e3e23dc6867a6e3883c65f8c75155f784c05be0b4e1c7453651f3e882`，`audit.json` 为 `fd999cff2aaaf07c0c21f36f4d6d128d483d28bea21f05dc7226764bdba04e74`。

##### 第二份完整历史复验

14 使用冻结开发清单中第二份完整 LoCoMo 历史，接入 680 条可见原话，新增 239 次形成请求。两臂共享同一已形成状态，保留 48,000 字符、320 条和每通道 640 个候选，将排序与预算规则固定为上轮口径。只切换事件摘要交付。5 道开发题均改变输入并取得有效判分，两侧 **5/5**。交付摘要的一侧中位数为 47,987 字符、交付 409 条事件和 2 条完整标注原话；省略摘要的一侧中位数为 47,989 字符、交付 6 条完整标注原话。两份历史目前只在第一份观察到摘要独胜一题。第二份历史也已经属于公开开发范围。

14 从冻结形成回执重新构建 **10 份**答题输入并复算 **10 个**官方判分，无新增模型调用，耗时 82.387 秒。在线原件为 `$B/receipts/scene-episode-second-history-LEhAqZ8Z`，复核目录为 `$B/receipts/scene-episode-second-history-audit-B6uwwHwZ`，两者均使用 `a4a0d39`。在线 `results.jsonl`、复核 `audit.py`、`audit.json` 的 SHA-256 分别为 `1215245022bee6ad4703ae1955f802ba33e7a8b38f9715dfd55d9cf4e2c683c5`、`a6d3bb9f24c9830a6321cd52794f782fb179bff1bee357f659e1930195146f07`、`d3aff3c212c77468973c9480be8590231ce618635b1c34e8fbe698c539c92912`。

### 由宿主声明场景会话组

`a4a0d39` 允许根据宿主提供的可信会话组组织同一话题的跨发言人经历。原有时间窗口、主题相似度、冲突判断和作用域约束继续生效。事件必须由整段来源一致声明会话组才带组标识，场景更新保留原主体。配置见[形成指南](../docs/guides/formation.md#从对话形成语义事件与场景)。

14 上 **240 项 SDK 和 HTTP 测试通过**。新增回归覆盖同组的不同发言人合并、同一主体的不同组隔离、缺组标识的隔离、以及撤回后重建时保留会话组。完整 LoCoMo 开发历史上，两臂均可交付场景摘要，固定 419 条可见原话、同一批 98 个事件、Qwen/E5 和 48,000 字符 / 160 条预算。参与者归组使用宿主声明的会话标识。主体模式有 73 个当前场景，其中 16 个有多个事件。会话组模式有 72 个当前场景，其中 17 个有多个事件、7 个跨主体。形成阶段分别复用 195 和 157 个已保存响应，会话组模式新发 49 次判定请求。

12 道冻结开发题的实际上下文均发生变化。同组两臂分别交付 398 和 407 条场景摘要、404 和 416 条直接来源，均未完整交付这 12 题的 19 条标注原话。前 5 道原生问题取得 **5/5 个共同有效配对**，两臂均答对 **5/5**，各发起 5 次答题和 5 次裁判。该试验只覆盖一份已接触的公开历史。会话组功能保持按需启用。

14 原件在 `$B/receipts/scene-group-native-screen-Qh4z7huh`，`execution-manifest.json` 记录实际 SDK `a4a0d39`，原协议的 SDK 字段保留用于标识先前冻结形成来源。`run.py`、`results.jsonl` 和 `summary.json` 的 SHA-256 分别为 `41ef0e2528dcfcf4b4c4f9e42e54cf1cf2624fbd08590aec0d69858b6ad51770`、`f7dc3ee8d1fdf4f6cf83f9aa1e5becbfc35845e978514a72ad9c3edcd36b5e6d` 和 `26bc4fad4030f42c8d070b33ba71af851d09cea84f48021fd023c1b1b16cf5bb`。

对分组消融已再独立复放。逐阶段重建场景版本和 **24 份**实际上下文，复算 **10 个**原生判分，无新模型调用，用时 131.293 秒。复核目录为 `$B/receipts/scene-group-native-audit-3PsmIaE6`，`audit.py` 和 `audit.json` 的 SHA-256 分别为 `0ab1c24b2c753438fdbae5a2349786fc634d9d28a02633789696227c87fdab44`、`3834063e9e109428e8cde9db97d5244bfb78d1f6df410e55b05d91e10c409afc`。

### 来源覆盖分别统计原文与派生摘要

`eacdb39` 允许按来源版本组装时配置 `count_derived_as_original_coverage = false`。派生证据仍可先按排名入选，后续派生证据仍按原覆盖规则检查。后续原文只有在同一来源已由原文交付时才延后。14 的 SDK 和 HTTP 测试 **241/241**，验证原话可在相关摘要之后入选、重复派生项仍延后、原文已交付时摘要继续服从覆盖规则。

在同一份已接触的 LoCoMo 完整历史上复用已形成的语义事件与场景，两臂和区间对照共用 12 个开发题、48,000 字符、160 条和同一排序候选。固定 419 条可见原话及其版本。候选的引用、分数、正文和区间摘要逐题一致。旧版上下文逐字对应已独立复核的主体组回执；公开标注仅在选择后统计。

| 组装策略 | 原文条数 | 事件 / 场景条数 | 完整交付的标注原话 | 标注原话齐全的题 |
| --- | ---: | ---: | ---: | ---: |
| 按来源版本，计入派生覆盖 | 404 | 427 / 398 | 0/19 | 0/12 |
| 按原文区间覆盖 | 717 | 448 / 306 | 9/19 | 6/12 |
| 按来源版本，只用已交付原文更新原文覆盖 | 855 | 326 / 335 | 11/19 | 7/12 |

区间和原文分开记账两种策略均改变 12 道题的实际输入。离线回放用时 60.225 秒，未调用模型。原文覆盖测量不作为答题分，所有样本来自同一历史。已固定同一开发清单的最前 5 道题，另跑传统来源版本覆盖与只按原文更新原文覆盖的原生配对。

14 回执在 `$B/receipts/scene-three-coverage-modes-Z9gVwENa`。同版本测试日志在 `$B/receipts/scene-original-coverage-sdk-uVdpzS94`，使用该目录的冻结检出运行 `replay.py`。脚本、`replay.jsonl` 和 `summary.json` 的 SHA-256 分别为 `7f34809f6b23069c04eaea9363d550007c62c9d703e33866c56a38a9f0343b07`、`9ce2a6e6298a1a030300aec0dae63596d2ef430d0a7a63e4687c6f9c159284a1` 和 `dae1647dbbb942e3b94afbebee4f6f145e0224a9d5ce83483702b3979ee247c0`。

#### 原文覆盖策略的原生配对与跨历史轮换

14 保留同一候选池和原生 OmniMemEval 的答题与评分。按事先冻结的顺序执行最前 5 道开发题，派生摘要继续按各自的来源覆盖规则选择。原有组装与原文覆盖分开的候选 **5/5** 对共同有效、两侧均答对 **5/5**。实际上下文逐题变化，完整标注原话由 0/7 增至 2/7，完整交付的原文总数由 162 增至 339。两侧实际字符中位数 47,978 和 47,977。两臂各发起 5 次答题、5 次判分。独立重建 10 份输入，复算 10 个原生判分，无新增模型调用。

14 原件在 `$B/receipts/scene-original-coverage-native-NBczdk1Z`，独立复核在 `$B/receipts/scene-original-coverage-audit-final-6dnuOuRx`。`native.jsonl`、`audit.py` 与复核 `summary.json` 的 SHA-256 分别为 `3ce412d42c222c1f570ad0170e7ad8d6c7c16c2b274d22835f8542edbbdf1209`、`b35d478496c0176d9f2934ce7b0193e86edfe0c0d61ef9b6c7e627a44bd678aa` 与 `36eec0d5c4846a0c019959e263946e79daeef997a2432d13a855676bd04f0243`。

跨历史轮换锁定两份历史各 12 题，排除这条路线以前用过的题，原件位于 `$B/receipts/scene-original-coverage-rotation24-uEEv64Gy`。按官方分组和固定种子选样，组别只用于采样。原生答题和评分仅接收正常可见输入及两臂实际证据，同一份历史的两侧复用一份完整形成快照。

轮换已完成，24 题实际交付均发生变化。两种方式完整交付标注原话分别为 **0/45** 和 **20/45**。原文独立计入的一侧有 2 道回答触发长度上限且正文为空。22 对共同有效，传统来源覆盖答对 **15/22**，候选答对 **14/22**，候选 1 胜 2 负。分历史看，候选在第一份 8/10 对 7/10，在第二份 6/12 对 8/12。两份完整历史来自已接触的公开范围。覆盖诊断与答题结果支持继续保留为可选配置。

实际用时 1,835.497 秒，新增形成请求为零。原件 `native.jsonl` SHA-256 为 `1f0c303801c7918e26547168c2f2ae92594d818799cc6fdf2ba9a24f08ff7769`。14 用 `767dd64` 离线重建了 **48 份实际交付**并复算 **46 个原生判分**，另核对 2 次回答失败，耗时 138.506 秒，未新增模型调用。复核目录 `$B/receipts/scene-coverage-rotation-native-audit-YNGvvIuI` 的 `audit.py` 与 `result.json` SHA-256 分别为 `9bf9e7ca676c17ae0cf11fd3cfdbf7679079510f4e3a022ce94e266f7cb00285` 和 `8eb9b56548e671e394336c923adb607e4f5ebaa7689b413cb1371a342b712f34`。

#### 两种覆盖规则组合的离线复验

`767dd64` 允许同时按字符区间去重，并规定只有已交付的原文才覆盖后续原文。14 用上述轮换清单的 24 道题比较四种组装方式。两份完整历史分别复用对应的形成响应。四臂的候选引用、内容、分数和区间摘要在每题匹配。28 份既有原生输入也与回执逐字对应。

| 覆盖规则 | 完整标注原话 | 标注原话齐全的题 |
| --- | ---: | ---: |
| 来源版本 | 0/45 | 0/24 |
| 来源版本，原文独立计入 | 20/45 | 10/24 |
| 字符区间 | 19/45 | 10/24 |
| 字符区间，原文独立计入 | 19/45 | 10/24 |

两个区间方案的 24 个实际上下文逐题相同。组合模式在合成回归中保留了会被派生引文和同源去重挤掉的两段独立原文。这批公开历史没有观察到组合带来的额外选材变化。离线回放用时 147.433 秒，未新增模型调用。保留按需配置，Advanced 本轮不调整默认。

14 回执为 `$B/receipts/combined-interval-lo-atYtNWVi`。`replay.py` 的 SHA-256 为 `244b07803f3d2d1a07668df2c98c535e3e0d2fb11c49e3a9a1719881fdfbae46`，`result.json` 为 `2062cfc74e2519e822c2bbe7bd577ce666652bf76a249dc1cc9e29448c27feee`。

### 用余量追加场景引文

`51b86eb` 增加 `target = "quote"`。应用可将场景插件挂在 `delivery_expander` 上，先完成现有组装，再从已核验的场景链取原文版本与区间，追加到剩余字符和条数预算。14 上的 **239 项 SDK 和 HTTP 测试全部通过**。集成回归覆盖全文超出预算时仍可补入精确引文、原有交付顺序、白名单和成员撤回。

固定原来的 43 份形成响应、两类历史各两份。每份历史取三个诊断查询，分别比较关闭追加、追加原文全文和追加引文区间。两种预算各有 12 个三方配对，同一预算内三臂均用 12 条交付上限和 1 倍候选池。每项实际交付按原版本、区间、顺序和正文比较，24 组三方配对均保留原交付前缀。

| 字符预算 | 全文 / 引文提案数 | 实际追加条数，全文 / 引文 | 实际追加字符，全文 / 引文 |
| --- | ---: | ---: | ---: |
| 1,200 | 40 / 40 | 2 / 4 | 223 / 380 |
| 12,000 | 11 / 11 | 5 / 5 | 1,133 / 1,131 |

回放用时 32.676 秒，无外部模型调用。窄预算的新增条数只衡量交付机制。本轮使用会话片段与诊断查询，未进行标注覆盖或原生答题评分。完整历史形成及后续回放使用独立回执。

原件在 14 的 `$B/receipts/scene-quote-delivery-replay-uVp90O3V`，使用 `$B/receipts/scene-quote-budget-validation-qzERbsfO/checkout` 的冻结代码运行 `replay.py`。脚本、`results.jsonl`、`summary.json` 的 SHA-256 分别为 `fca7c29d24760dae0a1c201a18bea3b022a2d3033691f73d47c4d97e401c2f5a`、`3bac0e74bf6ef81981a6bc74ab014a41b75aa058529ba97b79cc7035879cac0a` 和 `594dc70acf71a6b7e758ae8efc71628153abcad33a02cd0f2bef298f9a51536a`。同一版本的 `sdk-tests.log` 在验证目录，SHA-256 为 `187b6c48554616f83c123b389e27edb08fd38fcbd7643dadd23cf52c1298b714`。

#### 复用完整历史的形成响应

14 用 `51b86eb` 重放上节完整 LoCoMo 历史的冻结形成响应。逐阶段核对全部修订版本，按原题单重跑 12 题，每题比较关闭追加、追加全文和追加引文。较宽预算下逐题匹配此前关闭补查时保存的真实答题输入摘要。三臂均保留原交付前缀，无外部模型调用，用时 79.427 秒。

| 字符 / 条数预算 | 关闭追加 / 全文 / 引文的实际追加条数 | 完整交付标注原话 | 标注原话齐全的题 |
| --- | ---: | ---: | ---: |
| 48,000 / 160 | 0 / 0 / 0 | 三臂均 8/19 | 三臂均 5/12 |
| 12,000 / 40 | 0 / 0 / 1 | 三臂均 5/19 | 三臂均 4/12 |

48,000 字符下三臂的实际输入逐题一致。12,000 字符下只有引文模式改变 1 道题的输入，增加一条可定位区间，完整标注消息的覆盖持平。原生答题收益尚未验证，继续作为宿主选项。

原件在 14 的 `$B/receipts/scene-quote-full-formation-HPqGriNY`。冻结检出中运行 `replay.py "$B/receipts/scene-fully-formed-dev-AqzajbHj"`，使用新回执目录保存输出。脚本、`results.jsonl` 与 `summary.json` 的 SHA-256 分别为 `cab041dcd01f9521d716da7b7fb9a3d1aa2c1728eed50fa96f57fe8cc3ce06ee`、`abe49f9e616316a02ff573ad529ae47cdda0135a95041912dfa2eecd96b90bcf` 和 `8b90a213167f70b97e51756edc7f2128c4bce54c104e72acb9db49940a2571e9`。

### 场景画像的真实模型冒烟

14 上 `d67fdb9` 的 SDK 和 HTTP 回归为 236/236，通过了窄授权、重排期间原文撤回、跨会话支持、反证与临时状态起止边界等检查。Qwen 另运行三份合成场景，每份一次请求。两次工作坊排期形成一条可追溯的画像假设，真实例外另留一处反证，记录为 `contested`。通勤场景形成一条临时状态和一处逐字引文，端点按请求时间回读。单会话重复陈述没有形成假设。这个验证只检查 SDK 形成和读取行为，原生任务效用待测。

早期可空结构对三份输入均未提议画像。修改结构后检测到两个独立故障，模型有时截断 JSON，也可能把完全相同的引文同时标作支持和反证。最终版限制引文数量，并在校验时丢弃角色冲突的相同引文。临时状态的日期仍是模型提案，核心执行区间和宿主上限。真实模型共完成三份合成场景的最终复验，其中两份形成记录。保留旧诊断回执，未将这次冒烟记为 Benchmark 分数。

最终回执在 `$B/receipts/scene-profile-quotes-GtcpgOpc`。真实模型回执 `model.jsonl` 的 SHA-256 为 `f5d362e250b243c552a03cbbde76d5e42d12fe3164fa67459bb4626cd7161db0`，`sdk-tests.log` 的 SHA-256 为 `fe3e997ab021eb2e11f95fb7d6d86796074807029ab9933aa55a689be903dd2d`。

#### 补录来源的场景画像形成回归

24 使用相同的模型固定输出、四条原话和 100 字符预算，对比 `eb8cef9` 与按观测时间选材的 SDK。场景含两次新观察、一条反证和一条最后补录的旧观察。旧版只交给模型两条原话，跨会话支持不足，形成 0 条。新版交付两次新观察和一条反证，形成 1 条带三个精确来源的 `contested` 假设。两次定向对照分别耗时 0.302 和 0.225 秒。新版的三项场景测试全部通过，用时 0.409 秒，包含原文回读、场景换版和临时状态有效期。这一轮使用合成输入和固定模型输出，只计 SDK 行为。

24 原件位于 `$B/receipts/persona-scene-observation-order-t02dc11n`。在冻结检出内以 `PYTHONPATH=src:tests "$B/venv/bin/python" -m unittest test_configuration.ConfigurationTests -k scene -v` 复跑。前后两侧和场景回归原件分别是 `before.log`、`after.log`、`scene-tests.log`，回归日志的 SHA-256 为 `ab6c79081ead31ff23c52f4296b7447de5ab637ebb7a24076af61d22608115cf`。

PersonaMem-v2 原生适配器向 SDK 传单会话和空观测时间。该面板可继续验证整个候选的任务表现。本项策略的原生效果需用真实可见时间覆盖跨会话和补录场景。

### 两份历史上的形成并发校准

在 14 用 `74780fe` 对上面 LoCoMo、LongMemEval-S 的各一份历史重新执行语义事件 Reviewer，分别把 `review.processor.max_parallel_groups` 设为 1 和 3。每份历史有两个完整会话，交换两臂运行次序。计时仅覆盖写入到形成发布，未包括向量索引、场景整理、答题与判分。

| 历史 | 来源消息 | 并发上限 1 | 并发上限 3 | 两臂各用模型调用 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 35 | 24.108 秒 | 13.040 秒 | 9 |
| LongMemEval-S | 14 | 18.890 秒 | 12.852 秒 | 6 |

两臂 LoCoMo 都形成 7 个事件，覆盖 35 条消息。LongMemEval-S 两次独立生成分别形成 3 和 4 个事件，覆盖 12 和 14 条消息。本轮只校准并发耗时，不把模型独立生成的差异归因于并发。原件在 `$B/receipts/semantic-formation-concurrency-WKRFOJ0L`，`verify.py` 和 `result.jsonl` 的 SHA-256 分别为 `48754ff4f02683eb1a705c6eb7a519eadc26b34114ce8742b4f3232c13ce703c` 和 `3a92c9620d0290259b2a58f15cd392edce1e342592cab10633f1a5edc7e5c683`。

### 逐次写入、修订和撤回的回放

`aa98bd1` 把按序号的事件重算接入正常 SDK 处理器。14 上 237 项 SDK 和 HTTP 测试通过，回归用例覆盖同窗口内追加与更正、跨会话移动及撤回。当前窗口按已允许派生的最新原文重算，事件、撤回和消费进度同事务提交。处理器为选配，已有 Advanced 装配仍可用原先的批次策略。[配置](../docs/guides/formation.md#逐条写入时重新形成受影响的窗口)

在一份已经公开接触的 LoCoMo 开发历史中，选前两个完整会话、共 35 条来源。对同一组写入分别使用一次提交和每六条提交，随后在两侧提交相同的来源修订与撤回。用实际 Qwen 响应形成，逐次侧重用 15 份完整请求指纹相同的响应，新增 4 次模型调用。每个阶段均比较当前事件的成员版本、引文区间、正文摘要以及最终有序交付指纹。

| 阶段 | 当前事件 | 事件内来源 | 可定位引文 | 两臂事件与交付 |
| --- | ---: | ---: | ---: | --- |
| 写入完成 | 7 | 35 | 31 | 一致 |
| 更正后 | 7 | 35 | 31 | 一致 |
| 撤回后 | 7 | 34 | 30 | 一致 |

一次提交侧生成 16 份模型响应，用时 180.398 秒。逐次侧混合冻结响应与新增生成，用时 55.409 秒，耗时不可当作写入模式的同成本对照。LongMemEval-S 的初次试验发生模型网关 504。只复验失败的公开开发历史，重用相同模型请求的已存响应。该历史含两个完整会话、14 条来源；写入、更正、撤回三阶段两臂的事件指纹和有序交付均相同。三个阶段的事件数量为 4、4、3，进入事件的原始消息为 14、14、12。这项试验只复核形成和回读。

原始脚本及执行记录在 `$B/receipts/semantic-window-replay-XJmYRqrY`。`replay.py` 的 SHA-256 为 `6af50aaec2b2f2c82e8438396c8cb09ae3fddc0d9eff0d1b79cfccc00749e64a`，首次 `result.jsonl` 的 SHA-256 为 `6e17fe0d6dcc52185fbb631efcbca4cd58e6d0ed4d67f3736f326dca303cf08c`。LongMemEval-S 复验 `resume-result.jsonl` 的 SHA-256 为 `41a729735bf63071e33d8256f8b01011ad7fd3f6ee6ba84a162ffd09e1cefc00`。

### 会话位置索引与召回对照

`bbba7ce` 在 SQLite 与 InMemory 中为会话位置建立索引，后端只返回当前版本引用和定位字段。14 上用 20,000 条合成来源、四个可读窗口及一个越权窗口交替比较 16 轮，双方返回完全相同的 128 条引用。位置读取中位数从 497.600 毫秒降至 1.826 毫秒，查询数从 127 降至 4。SQLite 查询计划确认使用会话位置索引以及当前版本头。原件位于 `$B/receipts/semantic-source-position-index-cy2j5ugf`，`measure.json` 的 SHA-256 为 `11a65a0585d1ad9248ff4817f7a5a9880524c0419559d3381c01a9b9fd59129e`。这项计时只覆盖存储定位。

`ce84e0b` 复用该接口，在普通召回请求中按已入围来源的会话和序号补查邻居。带白名单的请求继续在读取定位前应用白名单。14 上两臂分别通过正常 SDK 入口回放两个开发面板，保存最终交付的原文版本、区间和顺序，模型调用为 0。

| 开发面板 | 有效回放 / 历史数 | 扩展提案 | 扩展完全相同 | 有序交付完全相同 | 扩展中位数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 100 / 8 | 1,542 | 100/100 | 100/100 | 17.732 → 1.123 ms |
| LongMemEval-S | 100 / 100 | 1,394 | 100/100 | 100/100 | 22.177 → 1.919 ms |

整轮 LoCoMo 和 LongMemEval-S 重放分别用时 12.529、108.148 秒。SDK 和 HTTP 回归共 238 项通过。这一轮核对了行为和延迟，原生答题分开结算。入口和回执在 `$B/receipts/adjacent-range-paired-1ALVLSO1`，`replay.py` 和 `replay.jsonl` 的 SHA-256 分别为 `e3220d3c807a6e13dba003a356a3a40d5d83e2195f06166c1865fe3060281659` 和 `d56856e11ed925d3f922b8185efe450b1f8b87779c42d2eb58b21a2ed7f4440b`。


### 原生 LoCoMo 开发配对与退化边界

使用 `1332ab7` 的早期整套语义事件与场景配置完成 3 道全历史开发题。与 Cachly 的发布上下文同环境重答，**2/3 对共同有效，两臂各正确 1/2，无配对胜负**。三个历史分别包含 509、629 与 681 条原始消息，形成阶段共尝试 584 次模型调用。第三题候选在形成阶段触发模型服务错误，该题未计入有效配对。原生轮次用时 2,615.363 秒。离线重建 Cachly 的 3 份答题上下文并复算 5 个裁判判定，候选的两份派生上下文只留存指纹，正文无法重建。对应的两份裁判判定已复算。未将旧装配升级为 Advanced 默认。

14 原件在 `$B/receipts/semantic-scenes-locomo-l2-meyDGtYS`。使用目录内的 `audit_completed.py` 和冻结检出复验 `run/locomo.json`。`locomo.json` SHA-256 为 `fa42433c1bd593c712165911703e9f58d29c4ddd69bf8f20c9cd120d2e60d872`，`locomo-audit.json` SHA-256 为 `f1bce715e6cef6a76a2336781d9089bbe72e2ff031b06cc87ac86164e4302550`。从 `eb4adbf` 起，候选模型适配器对 502、503、504 在三次总尝试内退避，原生答题及裁判协议保持原样。14 的 52 项评估契约测试已验证网关 504 后继续形成、401 立即失败及实际调用计数。冻结实验仍按各自原始提交结算。

### 修复失效场景与保留有效原文

`0c0ae05` 把 `semantic.scene.repair` 加入可选场景装配。源版本或事件版本修订时，通过版本索引找到旧场景，由仍有效的成员重建场景正文及其索引。成员清空时撤回场景。修复过程只读本次作用域内的有效材料，调用模型次数为 0。场景恢复后可继续补查剩余成员，原有失效版本仍被拒绝。14 上 238 项 SDK 与 HTTP 测试、51 项评估契约测试通过，包含重排期间的撤回、恢复剩余场景成员、全部撤回和无关场景保留。

### 证据选择的词项稀缺度回放

`bc5944f` 给 `EvidenceUtilityComposer` 增加默认关闭的 `query_specificity`。在 14 用相同覆盖优先 SDK、完整历史、向量编码器、排序候选与预算，对比均匀词项权重和候选内逆文档频率。逐题核对两臂候选的原文、版本、顺序及分数。官方标注只在选材结束后核对实际交付。

| 开发面板 | 配对 / 历史数 | 上下文变化 | 完整交付标注原话 | 标注原话齐全的题 | 组装 p50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LoCoMo，48,000 字符 | 100 / 8 | 56 | 116/141 → 116/141 | 80/99 → 80/99 | 30.019 → 47.994 ms |

99 题有可定位标注。没有一道题因加权多交付或少交付标注原话。整轮用时 171.927 秒，模型调用为 0。14 同一提交的 SDK 与 HTTP 测试共 239 项通过。根据目前的 LoCoMo 证据，开关保持默认关闭。LongMemEval-S 回放和原生答题收益尚待验证。

14 原件位于 `$B/receipts/evidence-specificity-replay-PPXuBlTm`。使用同目录冻结检出的 `PYTHONPATH=src:benchmarks:.` 和评估环境运行 `paired-retry.py`，复跑时另建回执目录以保留原始输出。`paired-retry.py` 的 SHA-256 为 `60c767d7c9193e4cbb967728b32e0f3b7876532efcb0faf98b091886ec49aea8`，`locomo-paired-retry.jsonl` 为 `c7cb4047446dcd97b1e7bf6971bda44c06e42372c71c21b0322fda136dff799c`。

### 按引用范围读取 SQLite 向量

`94d1e06` 在调用者提供引用白名单时使用 SQLite 引用索引缩小向量读取，并在同一查询保留有效空间过滤与稳定排序。未设置白名单时，仍在有效空间内检索。14 上 244 项 SDK 和 HTTP 测试通过，覆盖持久化重开、旧格式向量、排序并列、空白名单和跨空间引用。

固定合成库含 10,000 条可读引用、2,000 条其他空间引用和 384 维向量。白名单指定 58 条引用，其中 32 条可读。20 轮交替测量的索引检索 P50 从 414.97 毫秒降至 4.15 毫秒。两版返回的引用、分数、顺序和原文区间完全一致。这组耗时仅覆盖该选择性条件下的索引，不包含向量模型、组装或首 Token。复算脚本、测试日志和查询计划位于 14 的 `$B/receipts/sqlite-vector-allowlist-faNmtUnO`，`result.json` 的 SHA-256 为 `aa3dc7e999826e80adc89f43469ccd4e2e4aa2a93f3d2bc982cb6eea0cec363e`。

追加覆盖率复验沿用同一个快照。每档 20 对交替运行，所有候选和打分相同。P99 在每档 20 次观测下是样本最大值。

| 白名单命中的可读引用数 | P50 前 → 后（毫秒） | P95 前 → 后（毫秒） | P99 前 → 后（毫秒） |
| ---: | ---: | ---: | ---: |
| 32 / 10,000 | 230.79 → 5.74 | 495.23 → 8.58 | 611.00 → 26.86 |
| 1,000 / 10,000 | 319.98 → 160.32 | 574.13 → 199.56 | 586.88 → 215.87 |
| 10,000 / 10,000 | 1,677.94 → 1,742.84 | 1,926.37 → 2,004.42 | 2,061.29 → 2,221.52 |

显式白名单选中全空间时，索引检索 P50 增加 3.87%。本轮各档使用的查询与前一次不一致，跨轮耗时单列。原件位于 14 的 `$B/receipts/sqlite-vector-density-KrQQwRAj`，`result.json` 的 SHA-256 为 `f568926eb1ce295a6e182a3819b041fb2a7aca8bafda564ed5b2616071a5f4fb`。

### 向量排名后再解析入围引用

`8b4fc49` 按向量分数和原有并列次序确定返回的版本，再解析 SQLite 引用和原文区间。仍对每个可读分块执行相同的精确余弦评分。授权范围、可选引用白名单和每版本保留的区间不变。

24 用四份 PersonaMem-v2 的原生开发向量库副本及一个 12,000 分块的合成库交替测量。两臂共 **136/136** 对的引用、分数、顺序及区间完全一致。真实库的 1,792 维全范围检索，每次解析的分块引用数从 361～408 降到 80，四份库的 P50 分别为 90.27 → 86.96、102.98 → 100.25、101.27 → 99.75 和 106.57 → 101.15 毫秒。一个库的范围检索 P95 由 92.71 增至 121.94 毫秒，其余三份下降；小样尾部仍需在受控负载下复验。

| 12,000 分块合成库 | 解析次数 | P50（毫秒） | P95 / P99（毫秒） |
| --- | ---: | ---: | ---: |
| 全授权范围 | 11,428 → 80 | 962.25 → 858.94 | 1,074.57 → 978.48 |
| 引用白名单 | 1,144 → 80 | 100.84 → 88.30 | 118.59 → 96.96 |

合成库两档各 12 对，P95 与 P99 都落在样本最大值。真实库每份每档 14 对。计时仅覆盖向量索引，未重新调用嵌入、重排或答题。24 的 SDK/HTTP 249 项、评估契约 82 项全部通过。原件在 `$B/receipts/vector-topk-materialize-1woydaK7`，`results.json` SHA-256 为 `14333457e316eab8649c5c60ff7007bec4e406d64f1497548a9158f0edcbc9a0`。

## 24 Persona 共享重排的候选条数消融

在 24 选取 12 份互不重叠的 PersonaMem-v2 公开开发历史，分两组六份。第一组使用已完成回执的固定位置，第二组按冻结题单顺序，从已完成、与首组无重叠且原重排实际接收 160 条的历史中取前六份。候选复用同一份 SQLite、正文、检索通道、融合排名、可见性检查和 48,000 字符组装预算。唯一策略变化是 `CrossEncoderRanker.max_candidates` 从 160 改为 80。其余候选继续按既有顺序竞争。两臂用同一 alime 服务实时重排，160 臂 12/12 份最终交付与历史回执逐字一致。

| 公共开发样本 | 有效配对 | 重排 160 | 重排 80 | 80 臂胜 / 负 |
| --- | ---: | ---: | ---: | ---: |
| 首组 | 6/6 | 3/6 | 3/6 | 0 / 0 |
| 轮换组 | 6/6 | 5/6 | 4/6 | 0 / 1 |
| 合计 | 12/12 | 8/12 | 7/12 | 0 / 1 |

重排阶段 P50/P95/P99 从 1.57/1.76/1.76 秒降至 0.83/1.03/1.03 秒，小样的 P95/P99 取该臂最大值。80 臂改变了 12/12 份上下文，逐题累计加入 172 个引用、移除 350 个。两臂在同一 Qwen 网关连续原生重答，采样、思考开关、答题模板和官方判分相同，各先答 6 题。共 24 次实际答题请求，两组独立复核重建 24 份上下文并复算 24 个原生判分。合计差 −8.33 个百分点、精确 McNemar `p = 1.0`。本轮缺少跨任务验证，Persona 共用辅助服务的正式对照继续沿用 160。

24 原件为 `$B/receipts/persona-rerank-budget-replay-r8z7BjjW` 和 `persona-rerank-budget-rotation-V9i4cTtw`。各目录的 `replay.py`、`native.py` 和 `audit-native.py` 分别重放重排、执行原生重答及复算已保存判分，凭据只从运行进程注入。两个 `native-audit.json` 的 SHA-256 分别为 `36e6c10de6f81697426d75c6f1e1e5d0901a5a8a9bd3adeaf6ca8375b8a9df34`、`d02404119a6c3fe4c61d5325d234eaa0708c012e9c999c1242c3241dc14c4e97`；轮换目录的 `combined.json` 为 `57cf2fd0fd22cf2a21d03abb82580f7c1f6dc1a7f9ae35a43b4572612da9a365`。

## 24 在线重排超时与融合回退

`2d7ce20` 在共用召回编排中支持可选的 `rank_timeout_seconds`。用 24 的第 4、8、12、18 份已结算 Persona 开发历史验证。三臂复用同一语义快照、授权、词法和向量通道回执、融合顺序、组装及字符预算。正常臂实时调用 alime 重排 160 条。故障臂注入可被取消的挂起评分请求，使用 4 秒等待上限。融合臂直接走确定性初排，用于独立核对回退交付。第 18 份的原回执记录了 302.14 秒重排，所用 alime 客户端的首次 300 秒读取超时后成功重试。

| 重排阶段 | 有效样本 | P50 | P95/P99 | 交付核验 |
| --- | ---: | ---: | ---: | --- |
| 4 秒上限，实时 alime 正常响应 | 4 | 1.613 秒 | 1.659/1.659 秒 | 4/4 逐字复现冻结的重排交付 |
| 4 秒上限，注入挂起 | 4 | 4.006 秒 | 4.006/4.006 秒 | 4/4 取消请求、标记超时，证据与融合臂一致 |
| 直接融合 | 4 | 0.365 毫秒 | 0.384/0.384 毫秒 | 4/4 供回退校验 |

正常臂与模拟超时回退臂分别在同 Qwen 网关按原生协议重答，交替先后。四对全部有效，正常重排 **1/4**，超时回退 **0/4**，回退 0 胜、1 负，差 −25.00 个百分点，配对精确检验 p = 1.0。两臂的交付在 4/4 题改变，唯一降分来自历史上实际遇到长尾的第 18 题。独立核对重建 8 份实际输入并复算 8 个原生判分。此处测量故障发生条件下的答题取舍，实际故障频率和线上尾部收益仍待更大规模测量。保留为宿主可选策略，冻结的竞品对照继续原协议，Advanced 默认仍沿用当前装配。

24 通过 SDK 和回环 HTTP 共 251 项、评估契约 83 项。另以真实 HTTP 从 TOML 读取 25 毫秒设置，HTTP 200 的交付与同实例 SDK 一致，两次重排都被取消，HTTP 追踪记录 `model_ranker_timed_out`。原件为 `$B/receipts/rank-deadline-sdk-uywMyYKG` 及 `$B/receipts/persona-rank-deadline-replay-ufGSm9cl`。后者的 `replay.py`、`native.py`、`audit-native.py` 对应故障回放、原生重答及零调用复核。回放 `summary.json` SHA-256 为 `bfaa5c591c5da329b914631ed395fe8a6ae08fed188c0b8320428b30fb4baf92`，`native-audit.json` 为 `2d1c5c66c6ee107c0572c5b46d3ed50d9488aac8ad57beac057220f8312bb7ef`。[SDK 与 TOML 接入](../docs/guides/retrieval.md#限制在线模型重排等待)

### 单批超时时保留已返回的分数

`0c78d96c` 增加可选的 `batch_timeout_seconds`。24 复用上面的四份 PersonaMem-v2 公开开发历史和相同授权、原始版本、词法及向量通道与预算。正常回放实时由 alime 对全部 160 条打分，两批回放各发送 80 条。在模拟故障臂，第一批使用真实 alime 分数，第二批注入可取消的挂起，批次期限为 4 秒。4/4 次均在截止时取消挂起，根据实际分数重排已完成的 80 个候选位置。常态两批的引用、顺序和正文 4/4 份逐字复现单批交付。

| 重排行为 | 重排 P50／P95／P99 | 同轮原生答对 |
| --- | ---: | ---: |
| 单个真实批次 | 1.58／1.76／1.76 秒 | 1/4 |
| 两批均收到真实分数 | 1.56／1.75／1.75 秒 | 复用单批的相同交付 |
| 一批挂起，一批真实打分 | 4.01／4.01／4.01 秒 | 1/4 |
| 直接融合 | 0.63／0.70／0.70 毫秒 | 0/4 |

四题中，故障臂的交付均与融合臂不同。三臂同题交替先行，共 **12/12** 次 Qwen 真实收件、原始输入和原生判分通过独立复核。单批和保留部分分数在四题上逐题同分，各相对直接融合 1 胜、3 平、0 负。唯一胜出题是曾发生约 302 秒重排长尾的第 18 份历史。本轮包含人为挂起，测得重排阶段和故障条件下的答题行为。实际故障频率、生产并发和端到端 P99 尚未测量。继续按需启用，官方 Advanced 沿用单批配置。[接入说明](../docs/guides/retrieval.md#保留按时返回的重排分数)

24 的 `cross-encoder-batch-j0GU1NKm/` 保存 SDK 快照、回放与真实 HTTP 验收。TOML 加载后 SDK 与 HTTP 的交付、版本、权限和计数一致，两次调用各取消一个挂起批次。**374** 项 SDK／HTTP、**144** 项评估契约通过。所改文件的全量 Ruff 仍有原有 72 条诊断，前后对比无新增。`review-0A55Z6MB/summary.json` SHA-256 为 `3c779b69eb31d880be6ee5e554794a01509ff56fb360ac4b0c9e4d1d40296d59`，`native-9ttdkJfE/native-audit.json` 为 `90f569212a61a3a843f9b2bba8b3be43f1fbe0d385451c1cd1cf3aacb4289657`。可在 SDK 快照的评估依赖下运行 `python -P "$N/audit-native.py" "$N" "$B" "$B/receipts/persona-baseline-reuse-f5rLVbIM/twenty"` 独立复算，其中 `N` 为本轮原生对照目录的绝对路径。

### ALFWorld 的实际长尾与回退复核

24 的 120 局原生批次继续按 `ce3eb63` 执行。在 47 次已保存的首轮请求中，完整召回 P50/P95/P99 为 **1.831/2.187/302.468 秒**，重排阶段为 **1.588/1.828/302.222 秒**。第 44 局的 alime 调用首次读取超时，重试后收齐 160 项分数。仅这一局超过 3 秒重排等待，P99 落在最大值。其余 46 次重排最多 1.892 秒。

从原持久化存储和冻结词法、向量候选复算长尾局及相邻两局。配置 `rank_timeout_seconds = 4.0` 后，实时 alime 的 **3/3** 份交付与原回执逐字一致，重排耗时 **1.599–1.774 秒**。人为挂起评分的三份请求在 **4.007–4.008 秒**取消重排，均交付与确定性融合相同的内容。三份回退都改变了原有入模正文。在同三局的真实 Qwen 原生配对中，原精排与融合回退均 **3/3**，独立复核 6 条轨迹和 61 个动作，生成失败 0。三局历史原本均成功，结果限于这些公开开发实例。4 秒上限保留为部署选项，主批次沿用冻结协议。

24 原件在 `$B/receipts/phase1-frozen-winners-X21K24gP/`。`alfworld-ranking-tail-zlfvE6ek/latency.json` 的 SHA-256 为 `b7384e1d535cc51905958436cb413d001f8e0dfa55cce5d513ceb75f256ea489`，`alfworld-rerank-deadline-ZaPJBP8t/replay.json` 为 `8af1f5b309801ebac2ce82699bde54b42b1cc51a850278ca843b68cc9c4a1d1f`，`alfworld-rerank-fallback-native-qGAisZel/native-review.json` 为 `22c2dc5b79ea795d21e9cda88a80e63ee3c7e4bbbced8c9678879e54c2b6f89e`。

## 24 画像证据进入重排的反向消融

沿用 [四臂对照](sota-reference.md#24-二十份同题的四臂对照) 冻结的 20 份 Persona 开发历史。逐题复用语义快照、词法与向量通道、融合结果、授权和 48,000 字符组装预算。两臂均用 alime 重排 160 条。候选只在重排前移除由 `profile` 形成的 `fact` 候选，剩余原文仍按融合顺序竞争重排名额。对照 20/20 份交付逐字复现。形成和索引均沿用归档，因此实验不估计停用画像形成可节省的写入时间。

| 画像候选进入重排 | 原生答对 / 共同有效 | 重排 P50/P95/P99 | 交付变化 |
| --- | ---: | ---: | ---: |
| 保留画像，对照 | **12/20** | 1.581/1.763/1.821 秒 | 逐字复现 20/20 |
| 排除画像，按原文补足重排名额 | **11/20** | 1.588/1.945/2.223 秒 | 改变 19/20 |

两组共发 40 次真实 Qwen 原生答题请求，交替答题顺序，独立复核 40 份输入和判分。排除画像后 0 胜、1 负，差 −5.00 个百分点，双侧精确 McNemar p = 1.0。按历史重抽的差值区间为 −15 至 0 个百分点。两臂都重排了 3,200 条，重排 P50 相近。归档通道回放的流程 P50 为 1.621 和 1.621 秒，计时不含真实词法或向量检索，也不测首 Token。

原交付中 11 题包含 29 条画像。移除画像后，这一组的答对数为 7→6。其余 9 题虽未交付画像，仍有 8 题改变交付，答对数均为 5。逐题共新增 117 条直接原文，挤出 41 条原先交付的原文。唯一降分的题原来交付 4 条画像，变体增加 9 条原文且挤出 2 条原文，无法把结果归因给某一条画像。当前保留 Advanced 的画像交付，继续检验它与原话在固定预算内如何互补。

24 原件为 `$B/receipts/persona-profile-delivery-removal-sdxHhUTL`，在已经验收的 `18572bb` 检出运行。目录的 `replay.py`、`native.py`、`audit-native.py` 分别用于重放、原生重答和独立复核。冻结回放 `summary.json` SHA-256 为 `5d3475e57221458814023d2a26a7d15338ea827e2cf8b2b1f6f3132a07cf7f8c`，`native-audit.json` 为 `82d52113d656e4b18579449dbf3fcbf66f6545b0c357b2b1cf6be8e1d43b482a`，`diagnostics.json` 为 `bc785526e54475821ebc1ca0be8dfa81d420c5aebcc41a4765256ad0d34499e9`。

### LoCoMo 与 LongMemEval-S 的事实交付覆盖

使用 24 上已验收的六份冻结回执。保留原重排顺序，仅在组装器的现有选项将 `fact` 层条数设为 0。该诊断测量组装阶段的事实交付，与上面的 Persona 重排前移除发生在不同阶段。两项各 3/3 对复现原版上下文和引用。

| 面板 | 完整标注原话覆盖，保留事实 → 禁用事实交付 | 上下文变化 |
| --- | ---: | ---: |
| LoCoMo，2 份历史 | 4/4 → 4/4 | 0/3 |
| LongMemEval-S，3 份历史 | 5/7 → 5/7 | 3/3 |

LongMemEval-S 在原版中直接交付 1 条完整标注原话，另有 4 条逐字出现在带同版本来源引用的事实中。禁用事实交付后，原文候选占用让出的预算，5 条完整标注原话均由直接来源交付。仍缺 2 条。两项均未新增答题或评分请求。

```toml
[bindings.composer.options.layer_limits]
fact = 0
```

用上述内容保存为 TOML，并传给同一 [冻结候选入口](#用冻结候选检查跨对话任务) 的 `--composer-config`。原件在 `$B/receipts/dialogue-remove-fact-delivery-rstaQh9Q`，`locomo.json` SHA-256 为 `e4599df9bedec0acc58b625ba6126391df598912f453768e0e26f16e311b9fe1`，`longmemeval-s.json` 为 `af96b9a07c49b69b6dbd258129acdd439dd713235cc1d71345e6fce17807a7f1`。

## 24 Advanced 后台画像与首轮可见性

冻结 Persona 开发批次前 3 份历史，在 24 用同一 Qwen 网关、Conan、alime 及独立 SQLite、正文和向量库运行。同一 Advanced 形成插件分别放在同步写入或 `on_change` 调度器。同步臂使用 `WaitFor.INDEXED`，后台臂使用 `WaitFor.ACCEPTED`，为画像和向量分别配置具名任务。两侧先后交替。计时起点是宿主提交一整份可见历史，含 SDK 持久化以及请求实际等待的阶段。

| 同时完成两臂的前 2 份历史 | 同步模式 P50 | 后台模式 P50 |
| --- | ---: | ---: |
| 写入返回 | 15.80 秒 | 1.17 秒 |
| 首次证据交付 | 17.54 秒 | 3.69 秒 |
| 画像任务发布完成 | 10.41 秒 | 8.83 秒 |
| 观测到向量追平 | 15.80 秒 | 9.04 秒 |
| 画像与向量就绪后的证据交付 | 17.54 秒 | 10.86 秒 |

后台模式在 2/2 份历史第一次召回就返回原文，画像交付当时为零。同步、后台首次、后台追平后的同 Qwen 原生答题均为 2/2。模型输入与 6 次判分已从独立 SQLite 和原始历史复算。两臂各 23 次形成请求，逐历史的请求摘要及顺序完全相同。完成后 1/2 份画像内容和最终交付与同步臂逐字相同；另一份的模型输出形成了 16 对 17 条画像，最终交付不同但判分相同。答题在各证据阶段捕获后重放，本轮未测首 Token 或真实用户端到端时间。样本用于部署路径验证，Advanced 默认继续保留现有等待配置。

第三份历史在后台模式下未能在试验的 100 秒等待窗口内完成，留在异常分母。关停排空后，画像消费偏移已到 207，向量停在 202。复制已关闭的三类存储并重启同一个 SDK 调度配置，约 160 毫秒内补完 203～207 五条向量变更，模型形成调用为零。追平后交付与同期同步臂一致。该恢复只比较证据，未把第三题计入原生重答成绩。

`ad469d4` 在真实回环 HTTP 验证了模型形成等待期间原文先可见，来源更正后只发布新版本画像，撤回后原文与派生事实立即退出读取与召回。24 全部 252 项 SDK/HTTP 测试和 83 项评估契约通过。真实模型回执在 `$B/receipts/persona-profile-async-runtime-Z0U0tx5o`，其中 `partial.json` 的 SHA-256 为 `1ee81f80485696db609513582f24cf08f49cebeb342fef6c402a100120bbcfae`，`archive-audit-02.json` 为 `41dd94c4363068565f3cfded2e10fb1f9143b6d044797d288bba5d66c90109d7`。重启回执 `$B/receipts/persona-profile-index-restart-DIPJ0Bed/recovery.json` 为 `71e5782d022bce5d4da78c474bc6e24489812df25775cd18aabcf0a3721f07c2`。[SDK 和 HTTP 装配](../docs/guides/lifecycle.md#advanced-后台画像与索引)

## 24 空向量空间的首次召回和流式首输出

`6afdacb` 让 InMemory 与 SQLite 向量索引先探测本次可读空间是否已有分块。空空间直接返回空向量候选，其他通道继续执行。探测仅使用读范围。外部向量后端可以覆盖 `VectorIndex.has_chunks`，默认继续尝试查询。此变更通过了 24 的 253 项 SDK/HTTP 测试和 83 项评估契约。

24 固定三份公开 Persona 历史，在独立 SQLite 库用两条路径轮换顺序比较。对照保留直接向量查询，候选使用范围内空分块探测。目标空间在冷态已提交原文但未写入分块，同时索引中存在另一个空间的分块。两臂实际使用同一 Conan、alime、组装和预算。冷态的查询嵌入从 3 次减至 0 次，冷态和补齐向量后的 6/6 对最终证据与顺序逐字一致。单次故障注入使编码器抛出超时，对照无法返回，候选仍交付同一批原文。补索引后的 3/3 对均调用向量编码。

| 测量项 | 直接查询向量 P50 / P95 / P99 | 探测空范围 P50 / P95 / P99 |
| --- | ---: | ---: |
| 冷态召回 | 1.94 / 2.73 / 2.73 秒 | 1.65 / 1.65 / 1.65 秒 |
| 分块已就绪的召回 | 1.58 / 1.80 / 1.80 秒 | 1.63 / 1.82 / 1.82 秒 |
| 冷态流请求发出到首个可见分片 | 0.56 / 0.62 / 0.62 秒 | 0.47 / 0.48 / 0.48 秒 |
| 冷态召回开始到首个可见分片 | 6.79 / 22.39 / 22.39 秒 | 9.90 / 11.79 / 11.79 秒 |

每个分位有 3 个历史，P95/P99 取最大样本。六次真实 Qwen 流式请求使用相同的匹配提示和冻结的答题设置，记录首个可见正文分片。端到端包含提示组装和共享 Qwen 准入等待。这两项合计的 P50 分别为 4.53 与 7.86 秒，因此该小样只验证了减少编码调用和降低冷态召回时间，端到端中位数未改善。两臂的请求由同一长批次的准入限制协调，未进行独立负载隔离。本轮没有重新判分。

SQLite 在 12,000 条分块的副本上使用 `vector_space` 覆盖索引探测，已有分块和空空间各测 3,000 次，P50 分别约 0.0078 和 0.0074 毫秒。模型回执在 24 的 `$B/receipts/persona-scoped-empty-vector-live-eKWkUGtX`，独立复核重建 12 份上下文和 6 份流式提示。该目录 `summary.json` SHA-256 为 `4e9bebbe87005ca6401ae8f45a584cc920fa8ad8f0e97dc93620033b9f98c8c7`，`verification.json` 为 `d0333e3ad3ee6be2c5dc4a78ff6fbe642b64618ccf63abd7f0d22d48f526b2b7`。SQLite 核验在 `$B/receipts/empty-vector-sql-plan-YtcmjNcM/plan.json`，SHA-256 为 `e5dcb257c18d82d0b852478e271cc90fc8c444d31535a5b4aaa0ccbd0909237e`。[接口说明](../docs/guides/retrieval.md#向量空间尚未就绪时的召回)

## 24 融合初排与交叉编码器的名次

使用已独立复核的 27 份公开 Persona 开发历史。前 20 份与四臂基础对照相同，另外 7 份来自后续结算的不同历史。预先冻结同一语义快照、全文和向量通道、融合候选、授权、160 条重排及 48,000 字符组装预算。每题只请求一次 alime，缓存按原始查询及模型可见正文的摘要绑定。同一份打分进入两次 SDK 排序，实验臂只将 `CrossEncoderRanker.rrf_k` 设为 60，等权融合初排名次和模型名次。对照 27/27 逐字复现原始交付。

| 同环境开发样本 | 共同有效 | 仅模型重排 | 加初排名次 | 加初排名次胜 / 负 |
| --- | ---: | ---: | ---: | ---: |
| 原 20 份历史 | 20/20 | 12/20 | 11/20 | 1 / 2 |
| 轮换 7 份历史 | 7/7 | 4/7 | 5/7 | 2 / 1 |
| 合计 | 27/27 | 16/27 | 16/27 | 3 / 3 |

两个候选分别用同一 Qwen 和原生设置重答，调用顺序交替。54 次实际答题和判分独立复核通过。合计差 0 个百分点，按完整历史重抽的差值区间为 −18.52 至 +18.52 个百分点，双侧精确 McNemar p = 1.0。 原批次的 27 份同上下文基线为 18/27，本轮重新答题为 16/27，两道判分变化均在轮换组。报告内的消融差值使用本轮同时重答的两臂。候选改变 27/27 份交付。直接原文总数由 1,769 降到 1,578，画像事实由 38 增到 43。在已有 BM25 成绩的 20 题，最终交付与 BM25 的共同引用累计由 515 增至 638。实际共享 alime 评分 P50 为 1.62 秒，复用分数后的本地排序 P50 为 1.98 → 2.08 毫秒。该本地计时不包含在线检索和模型答题。

维持共享 alime 装配的纯模型重排。不同题组的变化方向相反，当前结果不能证明融合对任务质量有稳定收益。此前 [LongMemEval-S 的 E5 + BGE 开发轮](omni-longmem-fused-rerank-dev-v1-report.md#均衡顺序复测及消息核验) 使用不同辅助模型和候选规模，等权融合由 110/119 降到 108/119，两轮分别保留。

24 回执在 `$B/receipts/persona-rerank-initial-rrf-AJWXF9Js`。目录内的 `replay.py`、`native.py`、`audit-native.py` 分别用于单次评分复算、原生重答和离线核验。回放 `summary.json` SHA-256 为 `ae7f7ebff8f56462a32be3110864bec293ae52060b2710526eb00abc89d94c81`，`native-audit.json` 为 `4a85ea26ca5f56ad95fe60b5ed08611abe517030b1267d560e2bd744fb4bc06c`，`cohort-breakdown.json` 为 `a9ee686e4f45bffd61ce778f845eff263a4eafcce16cf7d04e251a252a5a8b0b`。[可选重排配置](../docs/guides/retrieval.md#构造官方流水线)

## 24 固定证据的消息顺序消融

在已复核的 31 份公开 PersonaMem-v2 开发历史中，冻结授权、来源引用与版本、正文区间、分数和 48,000 字符预算。原相关性顺序 31/31 逐字复现归档交付。候选调用现有 `SessionComposer`，逐条核对完整上游历史的消息位置后，把原文按真实历史序号填回原文占用的位置，画像事实保持原位。两臂的证据成员和成本完全一致，变动仅为顺序。

| 同环境开发样本 | 共同有效 | 原相关性顺序 | 整段历史复序 | 复序胜 / 负 |
| --- | ---: | ---: | ---: | ---: |
| 最初 20 份历史 | 20/20 | 12/20 | 9/20 | 0 / 3 |
| 随后 11 份历史 | 11/11 | 6/11 | 5/11 | 1 / 2 |
| 合计 | 31/31 | 18/31 | 14/31 | 1 / 5 |

62 次调用共用 `qwen38_27b_junlian_tp4` 和原生配置，两臂交替先发，已离线重建全部模型输入和原生判分。整段历史复序相差 −12.90 个百分点，按完整历史重抽的 95% 区间为 −29.03 至 0.00 个百分点，双侧精确 McNemar p = 0.21875。原顺序的 31 份请求摘要均与之前归档相同，其中两题本轮重答由正确变为错误。消融使用同轮重答计差，Advanced 默认保持相关性顺序。

归档中的 Persona `locator.session` 源于上游把扁平消息按条数切成提交批次。实际可验证的是原文顺位。按批次槽位复序和按完整历史复序，31/31 份交付的顺序不同。在 67,473 对同历史原文中，原相关性顺序有 32,283 对逆序，批次复序有 29,355 对，完整历史复序为 0 对。组装阶段 P50/P95/P99 分别为 0.309/0.354/0.357、1.474/2.053/2.094、1.108/1.620/2.436 毫秒。计时只覆盖离线组装。批次方案没有发起模型重答。LoCoMo 与 LongMemEval-S 各 3 道开发题用其真实会话定位做离线复序，证据集合一致，完整标注原话覆盖分别维持 4/4 和 5/7，本轮未重答。[会话定位接入](../docs/guides/retrieval.md#先选证据再按会话交付)

另对同一批历史复算 `SessionConfig(group_adjacent=True)`。每段连续原文聚到其最高排名成员的位置，段内按原文顺序交付。相对于原相关性顺序，整段复序改变 1,987/2,066 个位置，相邻分组改变 1,994/2,066 个位置。两者均未减少位置变动，本轮仅对整段复序发起重答。相邻分组回执在 `$B/receipts/persona-adjacent-source-order-419fs62a/summary.json`，SHA-256 为 `888d68a1ee8450a0784adea451995a751712b6c09cd06fd729f38aab276c1595`。

24 的回执在 `$B/receipts/persona-fixed-source-order-laSFXAKA`，`replay.py`、`native.py` 和 `audit-native.py` 分别复算证据、发起原生重答、重建提示和判分。`summary.json` 的 SHA-256 为 `36626e9f8fdb82c8d321646da531396f8da0d8a4456ab0acc0966f2994ba8bf1`，`order-diagnostics.json` 为 `91d014958f231545bcc461d42f6bf51d50c931d1e68ef542a1958c3edd442424`，`native-audit.json` 为 `5fcf4ed982d496eab8f06b1c1a3781daabb0aaf943a3a55b7008361ec5959fbe`。跨任务复算在 `$B/receipts/dialogue-session-slots-iDhNVYSB`，`locomo.json` 为 `3a3eb88155e1f52a16949317234c53c8cb4e019794b1d3f1ebfe95cc52b65d30`，`longmemeval-s.json` 为 `ec06c2d8851c588638e912bc28e79897cc52457afd55d225a97b4392e2bc3a1f`。

`c167492` 在 24 的隔离目录 `$B/receipts/manual-4SoiKV7G` 验证逐面板预检。执行 `uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 --prepare-only --panels locomo longmemeval-s persona db alfworld travel shopping eventqa-full`，Persona、ALFWorld 和 EventQA Full 报 CLI 依赖就绪；其余五个面板均逐项报告缺少解释器，整体返回 1。此次预检不调用模型，不验收原生评分。

### 只复原出参内已有的相邻原话

有序出参中，只有当原话已经占据连续位置且其原文序号逐条倒序相邻时，才原地翻转这段原话。跨会话、派生记忆或中间缺一条原话都会结束该段。该规则只重排已经入模的证据，不改选材、范围、预算和正文。Persona 用同一份已核验扁平历史的消息位置复算；LoCoMo 和 LongMemEval-S 使用原生历史的实际会话标识。

| 24 离线面板 | 历史 / 题数 | 实际改变的上下文 | 移动的交付位置 | 完整交付的标注原话 | 有标注原话相对顺序变化 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 31 / 31 | 6/31 | 14/2,066 | 无此原话标注 | 无此原话标注 |
| LoCoMo | 8 / 120 | 37/120 | 84/19,200 | 152/178，前后一致 | 0/119 可定位题 |
| LongMemEval-S | 119 / 119 | 56/119 | 154/5,303 | 212/217，前后一致 | 0/117 可定位题 |

三份回放逐题检查原交付摘要、相同原话范围和预算。LoCoMo 有一题含无法定位的标注，LongMemEval-S 两题未标注原话。两项历史的已定位标注顺序未受该规则影响。覆盖数字来自已有公开开发交付，不能推断原生答题提升。

24 的 Persona 回执在 `$B/receipts/persona-local-slot-probe-R2dJz3af/summary.json`，SHA-256 为 `7c52d2a50bf067cbf89d050d092d60b36c963c6aa9ce483876493ceef77aa810`。LoCoMo 与 LongMemEval-S 回执在 `$B/receipts/dialogue-local-slot-probe-MyUtxCVm`，`locomo.json` 和 `longmemeval-s.json` 的 SHA-256 分别为 `a6a3aea589516ac4b33093b392c7be78ddd26578b7a21a29062c42910c4f11c4` 和 `f0203204cd6410f9f085140d5e6b40f920187833f27c74b1e1bb692fd37cabab`。

Persona 只重答实际上下文变化的 6 题，选题只看出参摘要，问题、选项、模型和原生评分设置冻结，两臂交替先发。6/6 对有效，相关性原序 2/6，原地复序 3/6，复序 1 胜、0 负、5 平。唯一翻转发生在此前相同原序输入重答曾变判的一题。该题有模型运行波动，另两项完整开发回放没有发现标注顺序变化，当前证据不足以改变 Advanced 或启用新的 SDK 策略。下一轮优先查找原始证据中存在、派生事实或最终交付未保留的限定条件、反证和更正。

原生回执在 `$B/receipts/persona-local-order-native-O2tYyCYD`。独立复核重建 12 个上下文和 12 个原生判分。共 13 次实际网关请求，包括一次传输失败后重试。`answers.json` 的 SHA-256 为 `c320ceefbf46a7417905ffa249a5486cc85f5d4ec1336bb13b8e0ffb1a3f0b3e`，`native-audit.json` 为 `6d20ebf41ab0ccacc27e7d93a58cb295377ebfddcedb4ede558dea828809cacf`。

## 24 冻结 PersonaMem-v2 的单轮补查

对 [24 的首轮原生三题](sota-reference.md#24-首轮-personamem-v2-原生开发配对) 复用已经形成的三份完整历史、SQLite、正文及 E5 向量索引。基线为 `b68a8cc` 的 Advanced。本轮逐题重建基线交付及入模上下文并核对原回执。候选在相同 SDK 上只增加一个 `model.planner`，首轮之后最多补查一次，保留原 RRF、48,000 字符预算和 160 条上限。补查模型只读取原问题和本次获准的首轮证据，选项与标准答案仅在原生答题和评分阶段使用。候选用同一网关及相同 Qwen 答题设置重新实时作答。

| 指标 | 原 Advanced | 单轮补查 |
| --- | ---: | ---: |
| 共同有效题中的正确数 | 1/3 | 1/3 |
| 召回 P50 | 103.62 ms | 566.56 ms |
| 召回 P95/P99 | 124.21 ms | 1,549.00 ms |
| 召回模型调用 | 0 | 3 |

三题都执行了补查，入模内容均发生变化。合计新增 32 次、替换掉 30 次证据引用，3 对全部有效，候选 0 胜、0 负、3 平，相差 0 个百分点。一道共同错题原交付没有相关术语，补查后出现七处相关提及，答题结果仍为错。另一道共同错题两版均已出现相关原话。这些诊断来自开发样本，考虑继续验证来源归属、适用条件及反证是否随交付一起呈现。官方 Advanced 继续使用当前默认策略。

原件在 24 的 `$B/receipts/persona-one-followup-t7I0COFG`。离线 `audit.py` 核对了三份候选请求的正文、原生答题响应、预算和配对指标。 `result.json` 和 `verification.json` 的 SHA-256 分别为 `d73b9c09b5361532e25f50768ef8e0bf1d0a7933a4dea1d3f82b04b70d3bdd8b`、`b5c496e12d57ce6e8472e67a1fd62ded03ef521b98770dfb52a68e86e8f20a71`。

使用 24 上的原始资产和相同 Qwen 授权，在新目录复跑。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/manual-0OkVGIr3"
R="$S/inputs"
D=$(mktemp -d "$B/receipts/persona-one-followup-replay-XXXXXXXX")
cp "$B/receipts/persona-one-followup-t7I0COFG/"{run,audit}.py "$D/"
mkdir "$D/tmp" "$D/cache"
cd "$S/checkout"
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export PYTHONPATH="src:benchmarks:$R/persona-official-deps:$R/arena-deps:$R/product-e5-deps"
export TMPDIR="$D/tmp" XDG_CACHE_HOME="$D/cache" TIKTOKEN_CACHE_DIR="$D/cache/tiktoken"
printf '%s\n' "$BEST_MEMORY_API_KEY" | "$R/venv/bin/python" -P "$D/run.py" "$R" "$S" "$D"
"$R/venv/bin/python" -P "$D/audit.py" "$R" "$S" "$D"
```

## 24 从标注原话追踪画像形成和证据交付

对 `a52c0e8` 同环境长批次的前 36 道已结算开发题复查实际候选。仅当官方 `related_conversation_snippet` 能按角色和正文在完整历史中逐字定位到唯一连续片段时，统计该片段内的用户原话。标注只在答题结算后用于审计。其余六题保留在原生判分分母，证据覆盖另列。

| 冻结开发快照 | 题数 | 逐字定位题 | 用户原话条数 | 已形成整条画像 | 进入最终排序的原话 | 完整入模的原话 | 完整入模的相关画像 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 全部 | 36 | 30 | 42 | 12 | 42 | 32 | 0 |
| Advanced 答错 | 14 | 11 | 15 | 3 | 15 | 11 | 0 |
| 标注为要求停止保留 | 7 | 7 | 14 | 7 | 14 | 14 | 0 |

十条未交付原话逐条核对均为字符预算不足，其中四条各来自一题答错历史。其余七道能定位的答错题，标注片段里的用户原话已经全部交付。七条要求停止保留的发言均被首次分类写成整条画像，原话本身也全部可见。该证据区分画像的错误形成与答题是否能正确处理已交付的指令。

复用同一批 36 题已排序候选和精确呈现费用，只启用已有 `budget.compose` 的 `fit_min_chars=256`。基线上下文 36/36 逐字复现，候选改变 18 份上下文。完整原话覆盖仍为 32/42，另补进一次局部窗口，来自一题原本答对的历史。该策略未补进上述四道错题漏交的原话，本轮没有重答。

24 的回执在 `$B/receipts/persona-preference-stage-Y91GB7le` 和 `$B/receipts/persona-preference-budget-fit-etvRJeYN`。`stages.json` SHA-256 为 `0adfdd0621b43f6ebada5125d97748e01f8c7ceea27136a8b4cc554e697a29f7`，`verification.json` 为 `b35315379c325caa165713495eb31ce428bb5cb9aed95dcf11c0b0ef08865ebb`，`fit.json` 为 `169dc471f7d37a005089b4ca7c381c7cfbcabb1806aa022c9daf58662b967070`。目录内脚本读取冻结回执与只读语义库，诊断输出仅保留覆盖、引用位置和摘要。

固定这七题的排序结果和原话，只将各自的错误画像从已重排候选中排除，7/7 份最终入模引用、顺序和正文逐字一致。该轮定位了单独去掉错误画像的交付影响，保留了复算基线；重新形成后的索引、排序和答题另需原生验证。回执在 `$B/receipts/persona-omit-withdrawal-drafts-PUoJVsmI/replay.json`，SHA-256 为 `c34f4225a61279c6446265b244cd453c191855a8a7fd9716117f440a7e85d853`。

### 区分交付容量和重排深度

在相同的 36 份开发回执上，保留原始正文与候选顺序，比较同一 SDK 的 `rebalance.compose` 默认窗口及开启 `query_specificity` 的 `evidence_utility.compose`。两种方案分别改变 2/36、36/36 份上下文，均完整交付 32/42 条标注用户原话。单独调整普通组装的字符上限，32,000 和 48,000 均完整交付 32/42，64,000 完整交付 36/42。64,000 新增的四条分布于三道题，其中一题在旧回执答错。该假设先用新增覆盖的三份历史及按冻结顺序抽取的三份覆盖持平历史重答，不以原答案或对错筛选。

| PersonaMem-v2 开发原生重答 | 共同有效 | 对照 | 候选 | 候选胜 / 负 |
| --- | ---: | ---: | ---: | ---: |
| 相同排序，字符预算 48,000 → 64,000 | 6/6 | 5/6 | 4/6 | 0 / 1 |
| 相同预算，alime 重排上限 160 → 320 | 6/6 | 3/6 | 3/6 | 0 / 0 |

重排实验固定原融合、授权、正文、48,000 字符和 160 条交付上限。小样包括四份标注原话在第 160 位之后才出现的历史以及两份按冻结顺序选择的对照历史。每题完整 alime 请求只发一次，实际评分 204～276 条。核对输入前 160 条与旧版一致后，用同一批前缀分数复算对照；6/6 份原入模正文逐字复现。候选补回四条尾部漏交原话中的三条，重新答题逐题持平。此处 alime 请求 P50 为 1.96 秒，包含实际扩大后的评分，没有为 160 条另发一次请求测量时延差。两项均保留现有装配。

24 的离线容量回执为 `$B/receipts/persona-budget-capacity-YAaCJ5rx/capacity.json`，SHA-256 为 `97490516e702f19306ade7a5ea6474b5eeda0deb9ba7789235ec11322455eba7`；现有策略复算 `$B/receipts/persona-budget-policies-cTAqTZWp/policies.json` 为 `d332762393d10bb64cab5d8c8df5751e2c51d2df3577c9d5b968eff0314c4300`；重排深度复算 `$B/receipts/persona-rerank-tail-capacity-FALM62uj/summary.json` 为 `c22e7b3f85f69640afbd36e00fd579cfeba3d429dd6e99c921bafe4588b967d5`。两轮真实答题均用同一 Qwen 模型及 Persona 原生评分，独立重建各 12 份上下文并复核判分。容量重答 `$B/receipts/persona-budget-capacity-native-bG3BrIqz/native-audit.json` 的 SHA-256 为 `05b9a748ba40b1c4a9bbe011b73c9a2bec717ed21bd3f713ea75feb8a360c670`；重排重答 `$B/receipts/persona-rerank-tail-native-1Lsrzomv/native-audit.json` 为 `2a4fa68a4293b30f843816456a05fa2f7619ee6a82e47d4b06f32c50e8ba7686`。

### 118 份 Persona 原话与回应的预算消融

24 逐份核验冻结版 `a52c0e8` 与 MemOS OSS 的 118 个共同有效配对及原入模上下文摘要。103 题能按发言角色和正文在完整历史中唯一定位官方片段，包含 153 条用户原话及 153 条助手原话。所有标注用户原话都进入融合和最终排序。原组装完整交付了 91 条标注用户原话，另有 1 条通过画像原话保留，其余 61 条的落选原因均为总字符预算。10 道 Advanced 独负题中，9 道能唯一定位标注。14 条用户原话完整交付 8 条，其余 6 条同样因组装预算未交付。9 道题中有 4 道的标注用户原话已全部交付。

固定候选、原排序、版本、48,000 字符预算和 160 条上限，只为原始 `assistant` 发言设置 50% 正文上限。冻结组装逐题复现。用当前 Advanced 的事实层独立选材设置再做一轮相同消融，沿用冻结的旧形成和排序。官方标注仅用于选材结束后的统计。

| 组装设置 | 完整用户原话 | 完整助手原话 | 交付条数中位数 | 原生重答（对照 → 加上限） | 候选胜 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `a52c0e8` 冻结组装 | 91/153 → 131/153 | 103/153 → 93/153 | 67.5 → 112 | 4/6 → 4/6 | 0 / 0 |
| 当前 Advanced 组装，沿用旧候选 | 95/153 → 125/153 | 102/153 → 93/153 | 68 → 99 | 3/6 → 2/6 | 0 / 1 |

两组均在各自前缀以外按冻结顺序选择三道原话覆盖发生变化和三道覆盖持平的题，12 份历史无交集。两臂交替先发，共用原生提示、Qwen、关闭思考和原生精确判分。每轮各 6 对有效、无无效题。独立重建 24 份实际答题输入和原生评分，核验 24 次网关收件。两轮答题耗时分别为 10.06 和 10.16 秒，只覆盖固定上下文上的答题。当前组装唯一负例的标注用户原话得到恢复，同时丢掉一条原已交付的标注回复。此例提示用户原话和助手回应应分别观察，不能用总覆盖替代答题验证。发言者预算继续选配，Advanced 默认沿用现有设置。

24 原件为 `$B/receipts/persona-final-stage-xQBPTvYY` 与 `$B/receipts/persona-current-composer-GoWjPiJA`。阶段证据 `stages.json` SHA-256 为 `5b0a569f9171798f7ccc6509de11f7cd60c04a833b67cad0baf09c0b22a16c88`。两目录 `speaker-budget.json` 分别为 `3c85e72251f2a455b6f36082c04aa6743982efb8334bb3e0a232b671fc935308` 和 `53fc82688b4a802172d763dd9d4076c353662040852e4af0b31c5bda03d5d862`，`native-check.json` 分别为 `406e3f35c8848d97447790861673f45f7ff4ad701b3352bcad14b89a6d455a45` 和 `b96508716eacf32b08a8eb8dbb2653f7867bf94e50fb465bdbbdc46304b66bb1`。原生首次启动发现旧准入目录缺少限额文件，在真正发请求前退出。复跑使用本轮单并发独立准入，未修改在途批次。

在 24 可从本轮使用的源码快照复算。`D` 指向上述任一原件目录，以下命令只复核已有答题。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts"
D="$R/persona-current-composer-GoWjPiJA"
cd "$R/linked-origin-diversity-yxmYqMTr/source"
PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/arena-deps:$B/product-e5-deps" \
  "$B/omni-venv/bin/python" -P "$D/check-native.py" "$D" "$B" \
  "$R/throughput-1iVYVXR7/persona-frozen-odd-recovery-41tynbyx"
```

### 按明确回复关系补齐执行证据

`b17e86e` 为 `retained_neighbor.compose` 增加 `interaction_only`。只有入围候选提供了可核验的请求与响应关系，才从原交付前缀补齐相关候选。使用同一个组装器重新核算字符、条数和格式费用。必须实际新增至少一组完整交付，原交付前缀和已完整交付的交互全部保住。对 Persona 的 118 个冻结存储共检查 27,540 条定位记录，未发现声明请求与回复关系的字段。该面板仅能核验消息位置，无法用此策略验证上节的漏交例。

24 在 ALFWorld 冻结开发历史的前 24 个请求、21 个场景上，以 `b32f07e` 回放原形成和召回，仅置入新组装器代码。原交付及原生首轮输入 24/24 逐字复现，48 份原形成回执全部消费。23 个请求有可验证的完整候选交互，9 个请求改变最终交付，覆盖 9 个场景。完整交付的工具交互累计 **61 → 134** 次，保住全部原有完整组。交付原文 **605 → 676** 条，58 条示例、247 条行动轨迹、4 条技能和 1 条提醒均保持。追加到原生请求的字符中位数均为 **47,984.5**。候选组装 P50/P95/P99 为 **8.39/15.62/25.69 毫秒**，含批量定位及委托选材，无模型调用。整个离线回放耗时 83.11 秒。

取冻结顺序中最先出现的三个交付变更场景（342、1321、1760），每局从相同初态和冻结局前记忆独立开始。两臂交替先发，使用同一 Qwen 27B、关闭思考、原生工具及终局判分。**3/3 对共同有效，两臂均为 2/3，0 胜、0 负。** 两臂的实际交互中位数为 11.71 秒和 20.60 秒，各三局，含网关和环境等待。并行批次 90.02 秒。独立重建了 70 份成功模型请求，在新官方环境逐步重放 70 个动作，六个终局结果全部复现。另有一次网关失败后重试成功。此轮比较组装策略与原生任务结果，独立留出和同环境强竞品待验证。

DBBench 共享模型的五题开发回执使用实际候选、库副本和同一格式计费复算，五份原交付均逐字复现。27 组已入围的完整交互原先均已交付，候选交付逐条一致。该复算不调用模型或执行新数据库动作。策略继续提供显式选配，Advanced 默认沿用原组装。

24 原件为 `$B/receipts/trusted-reply-delivery-I335KPuR`。`delivery/delivery.json` SHA-256 为 `85a1e578ecccc7941f728ea3dff223a11cb21a7c7ea44f51b6a267999a9faa55`，`db-replay.json` 为 `b617842b76653c2b158da2f83055db89ff871ab26f728de6fba37e94cea4d831`，Persona 定位核验 `persona-metadata-audit.json` 为 `e64ae0291619bf28d3fd407957b2cafd07d1d1df6f80afe1920cad90723e90f2`。真实输入审计 `native-input-review.json` 为 `528a18eda8fd20fed80d4ed7d78655f0ce76e834390eb39183bb122c5cd6d541`，原生复判 `native-review.json` 为 `75637e001433598d34a9ce1d94106a0921e38b62bbb83606b83dcbfde4f5cf9c`。主线代码通过 272 项 SDK/HTTP 和 110 项评估契约。[配置与接入](../docs/guides/retrieval.md#保留前排证据再补邻句)

### 按发言角色补齐相邻原话

`0bdf346` 为 `retained_neighbor.compose` 增加 `adjacent_speakers`。仅用本次获准的候选及宿主提供的发言者、会话和原始序号，保留原交付前缀。在同一会话内，两条正文均完整且序号连续时，才按配置的角色顺序一起考虑。会话位置有歧义或另一端不可见时沿用原选材。使用原组装器和同一预算，已有完整组保留。策略不写入新的来源关系。

在 24 对 Persona 的 118 个公开开发请求复现全部历史原交付，再固定当前 Advanced 的原候选、排序、48,000 字符和 160 条上限，只增加该组装选项。按官方标注做事后统计，25 份入模正文变化。完整用户原话 **95/153 → 98/153**（补回 4 条、丢失 1 条），完整助手原话 **102/153 → 104/153**（补回 2 条）。条数中位数 **68 → 70.5**，组装 P50/P95/P99 为 **0.31/0.37/0.38 → 4.24/5.17/5.90 毫秒**。这些时延仅覆盖离线组装。

LongMemEval-S 用 41 份原生公开开发历史的归档配置复现原交付，17 份正文变化，完整标注原话均为 **67/76**，全覆盖题均为 **36/41**。组装 P50/P95/P99 为 **1.54/1.75/1.94 → 11.05/12.98/31.19 毫秒**。两项回放均为零模型调用。Advanced 默认保持原装配。

Persona 原生重答按冻结顺序取入模正文变化的六份历史，排除此前两轮消融用过的样本，不按正确答案或标注筛选。同一 Qwen、思考设置、提示、48,000 字符预算和官方判分下，**6/6** 对共同有效，两臂均 **5/6**，0 胜、0 负。逐字重建 12 份入模输入并复算原生判分，核对 13 次网关尝试，其中一次重试。串行配对约 **680 秒**，包含等待共享准入及重试。未出现下游答题增益，继续提供显式选配。 `native-check.json` SHA-256 为 `fc5f87543e55875e8a2f7372459a824ec3ae816880304eb3cfe31d0c76c39b3e`。

24 的原件目录为 `$B/receipts/phase1-frozen-winners-X21K24gP/adjacent-speakers-LIlDfcrc`，包含 Persona 回放脚本、标注全文检查与 LongMemEval-S 的归档配置和正常 SDK TOML。 `role-pairs.json`、`full-coverage-check.json`、`longmem-contexts.json` 的 SHA-256 分别为 `adea3002f36496bae672567f3295e1697c00080d1e03b0e9c3c43593c3296ca1`、`8a93ffb47e9df7dbc1bb6c26a7c4194c53d943e0be4c47652185efbfe2d58646`、`ddef2db634f8d7759a4388280c1139a9ce3a86d2f533905da38301df88b0865e`。276 项 SDK/HTTP 和 118 项评估测试通过。[接入示例](../docs/guides/retrieval.md#保留前排证据再补邻句)

### 首次分类区分遗忘请求和独立自述

`4abef43` 修改默认画像 Reviewer 的首次分类，一组仍调用一次模型。整条原话模式要求跳过含遗忘请求的发言，精确引文模式允许从混合发言中保留独立自述。两种模式均由宿主处理存量事实的撤回。24 用相同原生分组、真实 Qwen 阶段配置和正常 SDK 落库流程复核 11 个批次。旧提示的请求摘要与历史调用 11/11 匹配，调整仅发生在系统消息。保留六组已核验的同请求对照，另发 16 次模型请求。

| 目标发言 | 原首次分类写入 | 新首次分类写入 |
| --- | ---: | ---: |
| 要求遗忘或停止使用 | 7/7 | 0/7 |
| 普通自述对照 | 4/4 | 4/4 |

同组的其他发言提案由 29 条变为 26 条，12 个位置移除、9 个位置新增，另有 2 个位置改变分类。普通对照的保持只覆盖四条预先登记的目标自述。同一合成输入中，早期共用指令使整句模式把遗忘内容连同另一个偏好写成画像。最终版整句模式跳过混合发言，片段模式只写独立偏好。两种模式均保留普通条件偏好与明确偏好变更，均跳过只要求遗忘的发言。

24 原生形成回执在 `$B/receipts/persona-first-pass-verified-5Vbwpvll`，`formation.json` SHA-256 为 `45a4f48ad46d5fcdb037f8c98d417a249437c03daa8d0c97a7cf712bbfe08a3a`，`verification.json` 为 `f65a42db0783528f00cec4547e4f47a7bdd5882fa11e23444c0690d6c4739675`。混合发言在 `$B/receipts/profile-mixed-mode-final-swrGwMH1/mixed.json`，SHA-256 为 `49c6ead34fbcff1a8965e3259d6fbff5c7ff0b99374eac8f6777f7baf00287ba`。最终版在 24 通过 253 项 SDK/HTTP 和 82 项评估契约测试，日志在 `$B/receipts/profile-final-contract-MVfOici5`。[画像接入](../docs/guides/advanced.md#发布前独立复核画像提案)

从上述遗忘请求样本按冻定位次取最前的三份历史，在 24 用 `4abef43` 从原始输入重新形成、建索引、召回和答题。复用同环境冻结 `a52c0e8` 和 MemOS OSS 回执，核对相同 Qwen、Conan、alime、题目、预算和判分。三对全部有效，新旧 Advanced 均为 2/3，MemOS OSS 为 3/3。三个相关请求仍可通过各自来源版本追溯，新语义库均无错误画像引用。两题入模上下文变化，逐题判分与旧版一致。真实运行有 39 次形成调用、3 次答题调用，复核重建三个新版上下文及六次原生判分，无额外请求。形成 P50 从 16.66 秒至 12.98 秒，在线召回从 1.82 秒至 1.91 秒。该三题使用历史对照，时延差同时受共享服务负载影响，完整 SDK 版本间也包含其他改动。回执为 `$B/receipts/persona-withdrawal-full-pilot-x21zwcXb`，`results.json` SHA-256 为 `1990dd840039e7f93d031c3b2dd3049aa0342161d6daf4bb4c0341809fc81e02`，`verification.json` 为 `17b8ce06fd5d201fc0562ef2d85cd9f377e3e958aa00dfc773a5a149aa3fc9d3`。

## 24 画像复核区分自述与停止保留请求

`profile.review` 和 `profile.span.review` 支持按配置对有效提案进行一次独立确认。首轮沿用现有归类和精确引文验证。复核以原发言对照提案，允许保留原提案的子集。处理器在第二次外发前再次校验来源版本和用途。24 的 19 项画像测试通过，覆盖保留合法区间和复核前来源换版时拒绝外发及提交。[SDK 配置](../docs/guides/advanced.md#发布前独立复核画像提案)

在 24 固定三份已有 PersonaMem-v2 开发历史和 77 条原始画像提案，复用首轮提案，只有复核用 Qwen 真实运行。审核时单列 42 条明确要求停止保留的提案。第一版复核保留 48 条，其中 15 条仍是这类请求。将允许生成画像的条件写清后，第二版保留 33 条，其余 44 条被拒，其中包括全部 42 条停止保留请求。另有六条合成提案覆盖提问、转述、假设、显式条件和请求中夹带的明确自述，第二版结果为 6/6。历史复核每份一次请求，耗时 1.40、0.78、0.29 秒，按形成路径统计。

下游对照在冻结快照的隔离副本应用筛选结果。移除被拒绝的派生画像并同步索引，保留原始消息、其余派生证据和 48,000 字符预算。三份基线交付均逐字复现。候选三题的上下文全部变化，使用同一 Qwen 和官方选项重答。三对共同有效，Advanced 与候选各答对 1/3，0 胜、0 负、3 平，召回 P50 分别为 103.62 和 115.84 毫秒。本轮使用既有开发历史，复核保留为显式选项。

两轮分别在 24 的 `$B/receipts/persona-self-report-confirmation-QuYFwocy` 和 `$B/receipts/persona-profile-reuse-intent-QwWz97Iw` 归档。第二轮的 `formation-screen.py` 固定首轮提案，`answer-screen.py` 复算基线并执行原生配对，`audit.py` 重建候选请求并从原始模型回复复算答案。第二轮 `verification.json` 的 SHA-256 为 `90d4489c979697a6009e84cbc2642e68f42959093971c67188223ca4fa7c11c5`。

### 在其他历史上验证画像复核

开发复测从 Persona 原生验证池排除上一轮的用户及完整历史摘要，再按既有分层规则选题，每份完整历史最多一题。两臂使用同一个首轮模型响应形成画像。候选仅增加确认步骤。逐题保存原生选项和请求指纹，完整答题输入相同时复用先行侧的响应。

```bash
PYTHONPATH="src:benchmarks:$B/persona-official-deps:$B/arena-deps:$B/product-e5-deps" \
  "$B/venv/bin/python" -P benchmarks/advanced_persona.py --root "$B" \
  --profile-confirmation-from "$PREVIOUS/persona.json" --count 5 --output "$RUN/paired.json"
```

使用相同源码、资产和参数，加 `--replay` 可从归档的模型输出重建两个装配的形成、交付和判分。此开发轮的隔离范围以传入回执为准。正式留出仍需核对全部历史使用记录。

24 使用 `cb1b058` 在五份其他历史上运行。与调整复核规则时使用的三份历史按用户和完整原文摘要核对，交集均为零。该批为原生 val 开发轮，旧实验资产迁移后还需做跨批使用记录核对。

| 指标 | Advanced | Advanced + 画像复核 |
| --- | ---: | ---: |
| 正确数（5/5 对有效） | 3/5 | 3/5 |
| 形成的画像 | 148 | 39 |
| 在线召回 P50 | 107.55 ms | 90.64 ms |

逐题 0 胜、0 负、5 平，五份入模上下文均有变化。15 次首轮模型判断供两臂共享，额外 12 次复核共 5.16 秒，计入形成开销。筛出的 109 条提案中，83 条原话明确要求停止保留，另 26 条含一般问题、他人转述及以问题表述的个人经历，需要进一步核对后者是否应保留。整轮 485.31 秒。独立的离线复算核对了全部 10 次原生判分和两个装配的实际交付。当前保留可选配置。

24 的 `$B/receipts/persona-profile-disjoint-9eERo2pe/` 包含 `paired.json` 和 `verification.json`，SHA-256 分别为 `9396602821927de2b8702122de8f5be897eeeb2337dd03ccc60c229570f0e84f` 和 `f9203cfafe10070ace8e0c40bbf4cc2ed81ab0fd72295fc6815f2a53e089f098`。用于排除的回执为 `$B/receipts/manual-0OkVGIr3/run/persona.json`。


## 24 对冻结交付做同序截尾诊断

沿用 PersonaMem-v2 接入题和后续三份开发历史。按冻结回执还原 Advanced 实际交付，保持检索、来源版本、证据区间和既有顺序。候选仅保留在 12,000 字符内完整放得下的最长证据前缀。使用相同 Qwen 网关、原生答题模板及评分，两侧答题思考均关闭。旧的有效长上下文答题回执逐题复核后复用。先对接入题和前两份开发历史真实重答，补齐第三份时逐字核对并复用已完成的三条短上下文回执。

| 指标 | 原 Advanced 交付 | 同序短前缀 |
| --- | ---: | ---: |
| 共同有效中的正确数 | 0/4 | 0/4 |
| 送入答题模板的上下文字符合计 | 191,951 | 45,910 |

四个输入全部改变，共四次新的 Qwen 答题并经原生评分复算。按字符缩短 76.08%，逐题四平。接入题中带主体归属的原话仍在短前缀。这批样本支持继续检查模型如何使用已交付证据，Advanced 默认策略保持当前配置。样本为四份开发历史，尚待跨任务及独立留出验证。

24 原件位于 `$B/receipts/persona-context-prefix-DYOz0lQQ`。完整 `complete.json` 的 SHA-256 为 `e53d36545f1d15feb36fb2d05bf7af026a8d2adf8f73e58a3d030d9b031d0c84`，`complete.plan.json` 为 `1c7f17a6c89b502e7df81a1054edcb0c55332c4aa54e0a4fbe09558487e54d0e`。原始首次重答在 `diagnosis.json`。同目录的 `verify-complete.py --output review.json --reuse complete.json` 可离线重建四份前缀及原生评分。已完成的 `review.json` SHA-256 为 `4b1f17d53b54c97cf5bb37756614468daee9622c1cd3f57a3ce6292b268aebc1`。


## 24 固定证据的摘录选择与位置诊断

取三历史开发批及逐次审计批的前两份历史，共五份公开开发历史。先逐题核对原 Advanced 的实际交付，再给两组保留相同的正文前缀、副标题和 1,600 字符的摘录预算。对照使用原排序的前几条完整证据；候选复用 SDK 的模型重排器，只用问题和已获准证据挑选摘录。只交付原文，评分沿用同一原生模板、Qwen 网关及关闭答题思考的设置。每题择录阶段执行一次模型调用。原始完整正文的判分也已复核。

| 对照 | 共同有效 | 原排序或原交付 | 模型选摘录 | 配对胜负平 |
| --- | ---: | ---: | ---: | ---: |
| 原排序摘录 | 5/5 | 1/5 | 2/5 | 1 / 0 / 4 |
| 原 Advanced 完整交付 | 5/5 | 1/5 | 2/5 | 1 / 0 / 4 |
| 对齐实际摘录条数 | 4/5 | 2/4 | 2/4 | 0 / 0 / 4 |

每题选摘录的新增调用在本轮 P50 为 0.93 秒，P95/P99 为 1.43 秒。样本规模为五份历史。对齐实验复用模型选出的证据及原生判分，对照按相同条数取原排序证据。三题重新答题，一题复用相同上下文的判分，另有一题在同一字符预算内无法对齐条数。原先独赢的题在对齐后两侧都答对。摘录选择收益尚待其他开发历史复验。

24 原件位于 `$B/receipts/persona-selected-excerpts-PPqqZZXz`。`selected_excerpts.py` 运行实验，`review_excerpts.py` 无需模型即可复现十份原生答题输入及评分。`selected.json` SHA-256 为 `f7c6d2c0cbc58d06bad79aa6c784dba6018e882d284fe58ed646dc1930c8b837`，`offline-verification.json` 为 `6aa52f5333d467552f61f0964429a04a6e3bb366ddd80dbcf78edd6a8a95000f`，`matched-count.json` 为 `aa96aefc1a688bb7b7b1a3b4c9b68fb2d6b6be25d4044a8a51a482d531f3dfee`。独立的证据位置诊断预先锁定逐次审计批的第 3～7 份历史，只把原交付首条移到末尾，逐题核对证据集合与字符数。清单为同目录 `position-plan.json`，SHA-256 为 `3c27c04c86fc1b5175008210f36eea29cb4bab55cfe35fb5c0c2bd8dd5e64c61`。

位置诊断已完成 5/5，原序与首条移到末尾均为 **3/5**，0 胜、0 负、5 平。五题的实际交付顺序均有变化，证据集合和上下文字符数逐题相同。回执为同目录的 `position-summary.json` 及 `position-cases`。该结果支持保留当前顺序。

## 24 冻结 Advanced 交付的答题思考消融

固定[同环境八历史开发批](sota-reference.md#24-八份冻结历史结算及基础参照)的前四份原始 Advanced 入模上下文，四题的上下文摘要、原生模板、Qwen 模型、输出上限 8,192 和评分一致，仅在答题阶段启用思考。4/4 对有效，答对由 **2/4 到 3/4**，+25 个百分点，1 胜、0 负、3 平。它衡量答题设置的影响。复用的交付无变化。

启用思考后请求中位耗时 11.93 秒，本轮最慢约 93.49 秒，样本 P95/P99 均为该值。一题首轮耗尽上限且未返回可见正文，原生回答流程重试后才获得有效回复。结果保留为已暴露开发样本上的答题诊断。原件同摘录诊断目录，`thinking.plan.json` SHA-256 为 `1c7a3e2366f0316db969ccef94d65444a2049737f63dd401d6b8624d9d46a57a`，`thinking.json` 为 `7acc37e9dc91f95dd7950dad1168f925d6357840c8e0678c165ab31c2a6ccc45`。独立复核重建四份提示和评分，检查了五次网关响应，回执 `thinking-verify.json` 的 SHA-256 为 `b1358d41334adc05a17292a96e70c28609e0fb03c38a1ba0cdb01e2e2bf791e8`。

## 24 按原排名补入原文窗口

同环境八历史的唯一 MemOS OSS 独赢题里，Advanced 的两路检索均召回了关键原文。它在 alime 后排名第 58，整条交付含格式需 884 字符，当时剩余 824 字符。随后只交付了排名更低的短项。可选的 `budget.compose` 参数 `fit_min_chars` 允许在这种情况下保留原文窗口，成本沿用当前序号和格式，由核心复核来源版本及绝对字符坐标。实验配置要求至少 256 字符和一半原文，不增加模型调用。分歧题新增来源 `10:0` 的区间为 `[60, 876)`，占用原剩余预算，避免整条落选。 [SDK 接入](../docs/guides/retrieval.md#在原排名位置尝试交付片段)

固定八份历史、原候选及顺序，逐字重建了 Advanced 原交付。候选在 5/8 改变交付，各增加一个原文窗口并挤掉 2～4 个较低排名的引用。重答两个版本，共 16 次 Qwen 请求，原生有效 **8/8 对**。Advanced 预算对照 **4/8**，窗口候选 **5/8**，+12.50 个百分点，1 胜、0 负、7 平，双侧精确检验 p = 1.0。胜题为发现预算问题的同一道开发题。独立复核重建两侧 16 份正文并重放已保存的网关与原生评分记录。离线回放的组装 P50 为 0.51 → 0.70 毫秒，最大值为 0.78 → 1.13 毫秒。整条在线召回和首 Token 未在此次消融重新计时。接下来用无历史重叠的开发批保留固定规则复验，在其他任务验证被挤掉证据的风险，再决定 Advanced 默认。

在 24 的 `$B/receipts/persona-ranked-excerpt-aLWNn8uX`，`native/answers.json` SHA-256 为 `d04dc3b581361f9e2d77657d2bb7051330152d4620942ed024864085877b6a55`，`native/plan.json` 为 `5ec45c48dc5a97d5c123f59aacb935d750b3443e2bb8b3abb0abd298d0a04c76`，`native-verify.log` 为 `933f4133285d6ccd549c06556a7dba3a25d6e7ba4f270f2f16ccd813d447dd0d`。以冻结原始批次的各题存档复跑。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/persona-memos-dependencies-fOvmK0gD/native-inputs"
D="$B/receipts/persona-audited-recovery-NXoUygKe/attempt-55tfrg2w/batch"
R=$(mktemp -d "$B/receipts/persona-ranked-excerpt-replay-XXXXXXXX")
PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks:$S/omni-deps:$B/product-e5-deps" \
  "$B/venv/bin/python" -B benchmarks/replay_persona_composition.py \
    --root "$S" --contract "$D/tasks/006/paired.json" --candidate ranked-excerpt --fit-min-chars 256 \
    --output "$R/replay" "$D"/tasks/*/tasks/paired/history-*/questions/*.json
```

实际重答加 `--answer`，通过进程环境提供本轮授权的模型网关和凭据。模型及原生评分独立复核可用原输出目录加 `--answer --resume`。

下一批十二份开发历史在原生竞品配对结算后运行同一配置的离线复验，再运行原生重答。脚本 `replay-next-cohort.sh` 先核对冻结清单摘要、两批历史交集、原生评分及模型收件，再仅对共同有效历史复算。调度状态写入 `cohort-12.queue.log`，有效分母和排除项写入 `cohort-12.input-summary.json`。`answer-next-cohort.sh` 只在离线回放成功后启动，原生结果归到 `cohort-12-native`。这一批仍属于公开开发复验。

第二批原生重答 **12/12** 对有效，原版与补窗均答对 **7/12**，0 胜、0 负、12 平。有 7 份历史的实际交付变化，组装离线 P50 为 0.29 → 0.55 毫秒。25 次实际 Qwen 请求，其中一次传输超时后重试。24 的 `cohort-12-native/answers.json` SHA-256 为 `8fdf4440371dc524b16b777189d9395b31cdf1b65bf6c3aa6680c3b409b47be8`，独立验证回执 `cohort-12.native-verify.log` 为 `1143eb29ef4808d22b4bb48dacb59eb60f64b2f1c71c6395f959e8ddde49332b`。第一批独赢来自问题发现题，这一批未见答题收益，补窗继续作为可选配置。

### 用冻结候选检查跨对话任务

LoCoMo 和 LongMemEval-S 通过同一回放核心比较原排名补窗。入口读取已归档的 SDK 预算组装选项，从数据库副本重开精确版本，按原顺序、分数、字符区间和含时间戳的实际格式费用分别组装。原版必须逐字复现已保存的答题上下文、引用顺序和交付摘要才计入。两臂完成组装后才对照官方标注，统计全原话、部分片段和缺失，另外逐题记录新增与被挤出的引用。此入口不发模型请求，可以先冒烟验证候选再按同一原生评分协议重答。

```bash
PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks" python -B benchmarks/replay_dialogue_composition.py \
  --receipt "$RUN/locomo.json" --dataset "$LOCOMO_JSON" \
  --fit-min-chars 256 --output "$RUN/locomo-composition-replay.json"
```

输入要来自带本地持久化存档的开发答题轮，须保留主回执与 `tasks/` 的原有相对位置。LongMemEval-S 同样使用其原生回执和原版数据文件。结果单列上轮失败和因留存限制无法回放的题目。

24 从已迁移的公开开发回执复制持久化库和官方数据到隔离目录，校验副本摘要后回放。LoCoMo 复算 3 题、2 份历史，LongMemEval-S 复算 3 题、3 份历史。6/6 的原版上下文、引用顺序与交付摘要完全一致。固定 256 字符的原排名补窗没有改变任何一题。

`3884d52` 同时检查实际交付的派生正文。引用同一来源和版本且逐字包含完整原话，才计入「派生证据包含原话」。两种途径按标注消息去重，在组装完成后才评分。

| 面板 | 直接交付的完整原话 | 另由派生事实提供的完整原话 | 实际可见的完整原话 |
| --- | ---: | ---: | ---: |
| LoCoMo | 4/4 | 0 | 4/4 |
| LongMemEval-S | 1/7 | 4 | 5/7 |

LongMemEval-S 两条确实没有交付的原话出自同一道历史错题，重排位次为 216、233，分别和已交付的第 21、30 位原话相隔一个会话位置，正文长 421、264 字符。LoCoMo 的一条历史错题已交付全部标注原文。两项历史答题回执均为 Advanced 2/3、公开竞品上下文重答 3/3，LoCoMo 的对照为 cachly，LongMemEval-S 为 Maasv。该轮复算只核对证据交付，未新增答题或判分请求。

`2013bd8` 支持将 Advanced 的预算组装器传给 `retained_neighbor.compose`。同一回执通过 `--candidate retained_neighbor --retain-percent 90` 切换候选，沿用原有覆盖策略和上下文预算。两项各 3/3 题的组装发生变化，完整原话覆盖仍为 4/4、5/7。单独计量的组装 P50 分别为 0.54 → 8.15 毫秒和 1.80 → 13.29 毫秒。此前 [Recommended 的 120 题开发结果](dialogue-delivery-limit.md#longmemeval-s-扩大原生配对)来自另一装配。这次没有新增覆盖，插件继续按需启用，Advanced 默认保持现状。

24 原件在 `$B/receipts/frozen-dialogue-composer-ydLMUB17`、`frozen-derived-attribution-RpEePzaL` 和 `frozen-retained-neighbor-XR5W6dMW`。最后一个目录保存两项回放和测试日志，SDK 共运行 249 项、跳过 3 项，81 项评估契约通过。新一轮原生答题及判分等待正式运行依赖发布。

### 区分候选原名次和重新分配名次

`6d1e188` 为逐条判断增加 `input_rank` 和 `attempt`。前者对应外层组装器收到的原排名，后者区分一次请求内预算组装器的各次调用。`rank` 保留当前尝试实际使用的名次，`delivered` 表示核心最终交付状态。24 复核两项共 6 对冻结交付，两臂各自的上下文摘要与原件逐题相同。11,655 条决策中有 2,997 条进入委托重组后名次不同。

LongMemEval-S 同一漏交题的原预算为 60,000 字符。加入邻句优先后，两条原话的名次从 216、233 升到 94、110。原版在轮到它们时剩 49 字符，邻句版剩 23 字符，仍低于各自完整交付费用 454、297 字符。两项均在首轮因字符预算落选。区间覆盖在 6 题上保持原交付。独立统计原文覆盖使 LongMemEval-S 的直接原话由 1/7 升到 5/7，实际可见完整原话仍为 5/7，因为替换的是已经由事实逐字提供的原话。

按既有默认尝试缩短最长已选原文，单独或与邻句组装组合都保持 LoCoMo 4/4、LongMemEval-S 5/7 的可见完整原话覆盖。两项的纯缩短策略分别改动 0/3、1/3 题的实际交付。LongMemEval-S 的组装 P50 为原版 1.60 毫秒、纯缩短 4.19 毫秒、组合 12.91 毫秒。此轮为离线开发诊断，保持两套正式预设。下一轮优先验证更早选入高价值互补证据的策略，并加上证据齐全但作答失败的样本。

24 回执目录为 `$B/receipts/dialogue-coverage-trace-6xYtfiXF`、`dialogue-rebalance-pair-aapJLaQH` 和 `dialogue-trace-ranks-dtldh70E`。最后一个目录的 `behavior.json` SHA-256 为 `a03a3859d4e80f9bf755825bfeebf9a99f8da924434afb80b0ed64206cd4427e`。该目录的 `sdk-http.log` 和 `tiers-http.log` 分别记录 249 项 SDK 与 HTTP、81 项评估契约全部通过。

### 用 SDK 配置回放组装与交付顺序

`5983adc` 支持用 `--composer-config` 将标准 SDK TOML 补丁应用到冻结回执的 SDK 配置。运行时只装配召回绑定的组装器及其离线依赖，使用本轮语义库副本、已核验的候选列表及原生格式费用。回执记录插件名、依赖、选项和 TOML 摘要。形成、向量检索、外部重排和作答均沿用原回执作为实验条件。

例如，将已有选材之后的证据按时间排列。

```toml
[bindings.timeline]
plugin_id = "session.compose"

[bindings.timeline.options]
order_by_time = true

[bindings.timeline.dependencies]
store = "store"
delegate = "composer"

[bindings.recall.dependencies]
composer = "timeline"
```

```bash
PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks" python -B benchmarks/replay_dialogue_composition.py \
  --receipt "$RUN/locomo.json" --dataset "$LOCOMO_JSON" \
  --composer-config timeline.toml --output "$RUN/locomo-chronology.json"
```

24 的 LoCoMo 和 LongMemEval-S 开发小样各有 3/3 有效。普通邻接融合、互补词邻接和证据效用组装均改变两项各 3/3 份交付，原话完整覆盖分别仍为 4/4、5/7。以 TOML 启用互补词邻接后，6/6 的上下文摘要与直接构造插件的候选一致。时间排序改变了 6/6 题的顺序，证据集合逐题一致，组装 P50 分别为 3.33、2.69 毫秒。SDK 和 HTTP 249 项、评估契约 81 项通过。原件为 `$B/receipts/dialogue-complementarity-IwvOTr82` 及 `dialogue-configured-composer-nZh6fWjo`，后者的 `reproduction.json` SHA-256 为 `a3c76f8a7c3f81725467bd516604ea1e1c5b90440f1c6dfed8e51ae015281f94`。

对两道历史错题的回执检查发现，LoCoMo 的标注原话已全部交付，作答仍选错了时间范围。LongMemEval-S 的答案把一个命名实体和它可能指代的角色分别计数，且缺少两条相关原话。当前只有归档证据与回答，无法从中确定时间排序或合并指代能否修正作答。下一轮优先用固定证据做时间排序原生配对，并在其他开发历史检查同一实体的多种表述。

### 事实的原文时间与业务有效期

`0bb24c8` 将 `MemoryAtom.occurred_at` 和业务有效期分别写入事实。模型提取、画像提取和表行映射保留来源时间。模型提取只有显式启用 `use_occurred_at` 时才把它同时映射为生效时间，表行映射继续从业务列取有效期。因而按日期展示或排列事实时可以使用原文时间，按日期查询生效事实时仍遵循业务区间。

24 从两份历史完整组合的 LoCoMo 语义库快照，按精确来源版本及已发布的引文重建 122 条具名事实提案，覆盖 76 条来源。比较 `bf9a460` 与 `0bb24c8` 时，两边使用同样的来源、提案和默认有效期配置。保留原文时间的事实由 0/122 增至 122/122；两个版本的事实 ID、正文及原文坐标逐条相同，均没有推断业务有效期。这是已发布提案的复算，新模型请求为零。24 的 249 项 SDK 与 HTTP 测试、81 项评估契约全部通过。复算原件在 `$B/receipts/fact-clock-arrival-iGxTTsgE`，`before.json` 和 `checkout.json` 的 SHA-256 分别为 `b31d14f13c503c85d01ed8b2bd564953a0a8c02253bb834e09b8e363c8665d1f`、`95490a485d94e18436311cc2f765f8d3a5a7434067d8d56e7443269064486837`。

### 公开开发面板的时间复序预检

24 另用已归档并通过历史原生判分复算的两份公开开发面板，逐字重建 LoCoMo 120 份和 LongMemEval-S 119 份原始入模上下文。随后把同一批证据交给 `session.compose(order_by_time=True)`。239/239 份的顺序变化，可见引用、原文区间与实际字符数逐题一致。选材只读取当前证据、时间与会话位置。官方标注在选材后使用，预先冻结答题顺序与候选上下文摘要。

| 公开开发面板 | 历史共同有效 | 历史邻句版 / 公开上下文重答 | 邻句版错题中原话齐全 | 齐全错题中标注相对顺序变化 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 114/120 | 101 / 104，cachly | 10/13 | 1/10 |
| LongMemEval-S | 119/119 | 109 / 112，Maasv | 8/10 | 7/8 |

这是历史邻句装配的固定交付复验。原话齐全只表示官方标注消息已交付。两项的标注顺序受影响比例不同，优先用 LongMemEval-S 同证据重答检验是否改变原生评分，再用整段对话和行动任务核对迁移。两份计划及结果位于 `$B/receipts/chronology-wide-frozen-FNwAbUTZ`。LoCoMo、LongMemEval-S 计划 SHA-256 分别为 `469a329cc337831d790438ffcc37ee78435748bfea1d8b793fb9e2e92270902f`、`7b9788113ebc5d31af7bad2f86a98be3dadc72ab04a5018c3bd8a050e703ec03`。

`4a89b5a` 将冻结顺序接入原生重答入口。预检复核上一轮实际交付的原话、区间、预算、计划哈希、两臂先后和历史模型协议。在线模式在同一题连续执行两臂，保存回答、判分、网关调用次数和交换指纹。历史答案只用于核对历史协议，两个新臂各自原生作答。24 用真实归档通过了 LoCoMo 120 对和 LongMemEval-S 119 对预检；SDK 与 HTTP 249 项、评估契约 82 项通过，其中 LongMemEval-S 用受控模型响应验证了原生入口的日期转发、两臂执行顺序及回执复核。

```bash
B="$HOME/best-memory-eval"
P="$B/receipts/chronology-wide-frozen-FNwAbUTZ"
R="$B/receipts/chronology-native-contract-DSBBUbS4"
DATA="$B/receipts/frozen-dialogue-composer-ydLMUB17/longmemeval-s/longmemeval_s_cleaned.json"
args=(
  --plan "$P/longmemeval-s-plan.json"
  --plan-sha256 7b9788113ebc5d31af7bad2f86a98be3dadc72ab04a5018c3bd8a050e703ec03
  --frozen "$R/longmemeval-s-frozen.json"
  --native "$R/longmemeval-s.json"
  --dataset "$DATA" --count 5
)
PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks" python -B benchmarks/answer_dialogue_chronology.py "${args[@]}" --preflight
```

以原生依赖环境运行同一命令可将 `--preflight` 改为 `--run --omni "$OMNI" --receipt "$OUTPUT"`，从运行进程传入已授权的模型网关及凭据。`a8ddaaa` 支持同时传入 `--generation-gate "$GATE"`，与既有竞品任务共用已初始化的在途上限。答案和裁判的每次实际调用各自占用名额，测试确认原生单题双臂的四次调用各记一条准入记录。独立复核改用 `--audit-only`，沿用生成时的参数并复算原生评分，无网关调用。24 的 `dialogue-gate-contract-1bO3anbW` 保存了冻结前缀的真实预检，82 项评估契约通过。

正式目录迁移前，可将 `OMNI` 指向 24 已验收 Persona 资产内的固定上游 `native-inputs/upstream/OmniMemEval-ff13e4a5`，将独立目录 `$B/receipts/dialogue-isolated-native-deps-wWZzwud9/deps` 加入 `PYTHONPATH`。该目录补齐了官方模块导入所需依赖，LoCoMo 和 LongMemEval-S 的原生答题及准确率判分函数均通过加载。依赖版本记录在同目录 `install.log`，SHA-256 为 `d04431e8a8eb9c1275c2ced8037921f3eb6859f4411b0dd019e0d2c5816fd393`。这条路径使用已有冻结候选和独立安装目录，正式根目录的全量运行资产仍按迁移流程验收。

24 的原生前缀试验只更改证据顺序。两臂保持冻结原话、版本、区间、48,000 字符、160 条上限，以及相同 Qwen 答题与裁判设置。该试验复用公开开发题的旧候选，分数用于衡量时间顺序本身。

| 原生开发前缀 | 共同有效 | 原顺序 | 时间复序 | 真实答题与判分调用 | 耗时 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LongMemEval-S | 5/5 | 4/5 | 4/5 | 20 | 253.20 秒 |
| LoCoMo | 3/3 | 3/3 | 3/3 | 12 | 61.73 秒 |

两项均为 0 胜、0 负。八题的候选答题均有文本变化，32 次真实请求全部返回指定模型。独立审核重建 16 个官方答题交换并重放判分。仍沿用默认相关性顺序。回执在 `$B/receipts/dialogue-native-order-prefix-wpI4l9Rd`，`longmemeval-s-audit.json` 和 `locomo-audit.json` 的 SHA-256 分别为 `645a841796e973af619724cf6b46c425574404941a6ec22bf3f72f9b165ca387` 和 `21ca890c4b2e8fa99f63fd13de752a66dcf7680ea927fed28827be2ad83c6600`。

## 24 对话共享模型的端到端开发验证

24 在 `decc052` 上分别从 LoCoMo 和 LongMemEval-S 的完整可见历史建库。候选使用正式 SDK 的 Advanced，宿主注入 Conan-embedding-v1 和 alime-reranker-large-zh。两臂用同一 Qwen 网关和各面板的原生答题、裁判，共享运行中的生成准入。预算为 48,000 字符、最多 160 条，两个面板均按冻结开发轮换选取 3 道题、3 份不同历史。LongMemEval-S 三份可见历史两两没有完整会话重复，仍按公开开发样本报告。此次对照为同环境、同题的 BM25 词法基线。最强同环境竞品仍待验证。

| 面板 | 共同有效 | Advanced | BM25 | 差值 | 候选胜负 |
| --- | --- | --- | --- | --- | --- |
| LoCoMo | 3/3 | 2/3 | 1/3 | +33.33 个百分点 | 1 胜、0 负 |
| LongMemEval-S | 3/3 | 3/3 | 3/3 | 0.00 个百分点 | 0 胜、0 负 |

两轮各离线重建 6 份实际上下文并复算 6 次判分，其中各有 3 份候选上下文从 SQLite 和正文文件回读。LoCoMo 核验 78 次向量、3 次重排及 12/12 次在线生成收件，画像处理器运行 3 次并发布 0 条事实。LongMemEval-S 核验 118 次向量、3 次重排和 12/12 次在线生成，形成请求 149 次，其中 148 次有已核验的模型回复，1 次为传输超时。两轮均无辅助服务终止失败。`3677589` 已把同一复核接回统一入口。用 LongMemEval-S 的归档验证了自动复核和中文报告，82 项评估契约通过。

| 面板 | 候选历史准备 P50 | 候选在线召回 P50/P95/P99 | BM25 在线召回 P50 | 候选从召回开始到答复完成 P50 |
| --- | --- | --- | --- | --- |
| LoCoMo | 11.54 秒 | 0.70 / 0.75 / 0.75 秒 | 0.045 秒 | 32.20 秒 |
| LongMemEval-S | 85.01 秒 | 2.22 / 2.67 / 2.67 秒 | 0.051 秒 | 15.54 秒 |

历史准备包含形成与索引。LongMemEval-S 统一调度整轮 538.21 秒，含准备、生成准入和原生判分。两轮原生答题均为非流式，小样尾部取自三次实际测量。

LongMemEval-S 发布的 327 条画像事实全部进入组装候选，最终交付 21 条。其余 306 条的最终理由是字符预算。逐题实测交付为 0、1、20 条，六条可定位标注原话均在最终上下文逐字出现。LoCoMo 的七条可定位标注原话交付五条，双方都答错的一题仍缺一条。两轮使用不同历史验证接入，尚无证据将这些答题结果归因于某个插件。维持 Advanced 默认。另在同一冻结 LoCoMo 题单启动完整组合，独立执行形成、索引和作答，并沿用同网关与预算。

- LoCoMo 原件位于 24 的 `$B/receipts/locomo-shared-runtime-P0spseMh/run/`，`verification.json` 的 SHA-256 为 `6a05b7ef885d74cb0c2dae8b403c8f3f0119a881516389b1d31fac91020b8258`。
- LongMemEval-S 原件位于 `$B/receipts/dialogue-shared-runtime-2A6cltTV/run/`，`verification.json` 的 SHA-256 为 `22505a54927d3a636e6faa13b9f939a8a1ab5ce4509b50d26e59ffd622f40c89`。逐条取舍诊断位于该回执上一级的 `delivery-analysis.json`。
- 完整组合运行目录为 `$B/receipts/locomo-complete-shared-runtime-iz0eqzXy`。两版 LoCoMo 的完整冻结题单 SHA-256 均为 `151cff6c7b9703c4275b2d06ce96baad9d0651a61b9ef6caf5b3fdd248ab3f03`。[运行与归档复核](README.md#对话评估使用共享辅助模型)

### 固定重排的画像事实交付消融

`ac8a909` 用官方共享 Advanced 的工厂和实际装配摘要核验配置后，回放两项各三份原始候选。只把组装时的 `fact` 层上限设为 0，原版 6/6 对上下文和引用逐字复现。LoCoMo 三题均未改变，完整标注原话仍为 5/7。LongMemEval-S 2/3 题改变上下文，直接交付的完整标注原话从 4/6 增至 6/6。原先的两条由带相同版本来源的事实承载，因此合计完整覆盖仍为 6/6。该轮零模型调用，比较的是同预算的证据承载和组装，尚无答题收益结论。

原件在 `$B/receipts/shared-dialogue-fact-delivery-EhvmowTw`。LongMemEval-S 回执 SHA-256 为 `1294ac431257f2b266885471227bab07032396a8a5b41e19234c84955a0a36dd`，LoCoMo 为 `36a714ccbc47e5f2aa698d8563476b499e383c8c1d28440bd526f1ec749b4d5f`。

### 原文已覆盖逐字事实时补入其他原文

从 24 的统一预设公开开发回执重建 LongMemEval-S **120** 份完整历史和 LoCoMo **8** 份完整历史，共 **240** 道题。原 `coverage_by_interval` 在该装配中 **0/240** 改变交付。另逐份检查 LongMemEval-S 的 **2,022** 条入模事实，**1,455** 条逐字内容已经出现在同题交付的同版本原文，涉及 **118/120** 道题。这个统计按请求计数。原词法基线 **106/120**，统一预设 **104/120**，4 胜、110 平、6 负。外部最强可比对照待验证。

`b3fb5aac` 增加预算组装包装器 `verbatim_coverage.compose`，在原文已选且唯一逐字覆盖同主体、同时间的事实时，才尝试用释放的预算补入后续原文。带条件、有效期、非逐字值及原子组沿用原交付。两臂共用候选排序、原文版本、授权及 **48,000 字符／160 条**上限，无额外在线模型调用。最初实现试图从选材候选获取只在最终输出附加的来源定位，冻结回放未触发。交付版在已授权全文里核对唯一逐字命中，继续遵守这个阶段的证据契约。[SDK 和 HTTP 装配](../docs/guides/retrieval.md#用已覆盖的逐字事实腾出原文预算)

| 公开开发任务 | 原交付复现 | 最终输入改变 | 完整标注原话 | 组装阶段 P95 |
| --- | ---: | ---: | ---: | ---: |
| LongMemEval-S | 120/120 | 118/120 | 197/218 → 199/218 | 1.85 → 4.07 毫秒 |
| LoCoMo | 120/120 | 0/120 | 148/178 → 148/178 | 0.63 → 0.72 毫秒 |

LongMemEval-S 补入 **708** 次原文，移除 **1,455** 次已覆盖事实。原交付漏掉的 **21** 条标注原话均已到达组装，但受字符预算淘汰。新组装在 **2** 道题补回完整标注，其中 **1** 道是原词法基线独胜。LoCoMo 本批没有派生事实参与供给。以上为离线计时，未计在线检索、重排和生成。24 上通过 **410** 项 SDK／HTTP 和 **154** 项评估测试。真实 HTTP 和 SDK 核对补入、预算不足、引用名单及空名单 **4/4** 一致，`http-parity.json` SHA-256 为 `b388efe761f27bc99b6fe3e7cab33a9340a36056b8a939565a0118cd18330be4`。最终留出保持封存。

档案目录为 `$HOME/best-memory-eval/receipts/verbatim-quote-coverage-WTBZRh1I`。LongMemEval-S 的 `longmemeval-s.json` SHA-256 为 `c293330d6ef45a6a901db6a857ce446f177af7424f9d997aa361fa2fd708f4aa`，LoCoMo 的 `locomo.json` 为 `5e593bfb7c80ceac98b24366743c73c3e968937837c4164e581a43957b2a17ca`。原交付的覆盖审计在 `dialogue-interval-release-5qcnMa0D/verbatim-support-overlap.json`，SHA-256 为 `8de55e210d3946ebb43334ab2888320dedee42b316672853400d747cd6187267`。

按变更的上下文和历史轮取 **5** 题，两臂共用原生提示、裁判和 Qwen 网关。**5/5** 对有效，原组装和补入均为 **4/5**，逐题同分。核验 **10** 次真实回答和 **10** 次裁判回包，合计墙钟 **368.66 秒**，包含共享准入等待。该选配继续关闭，最终任务收益需在更多独立历史验证。原生文件 `native.json` SHA-256 为 `0d19cca234cea5e50d326ea8bd9b2fe177d98945ee5b75c81b6261855314ea24`。

原生 MemOS 对照沿用 `cc376fc3` 的归档适配器。原运行中 **120/120** 个候选上下文通过写入和交付核验，完整计划包括 **120** 份开发历史。预检回执位于 `longmem-native-120-preflight-pZR9Dk1w/verification.json`，SHA-256 为 `c6a5306bd5047a73e88e4bf3b8669963529290e4effc7ac4e5562680e9df5b02`。同目录的 `pilot-worker-contract.json` 记录首次启动的隔离 MemOS worker；首五份历史使用相同 Qwen、辅助模型、预算和裁判进入原生配对。该批与先前 60,000 字符的历史竞品成绩分开。

### 按最终候选排名分配完整证据预算

上轮 LongMemEval-S 剩下的 **19** 条标注原话全部进入组装候选。名次最小／中位／最大为 **43／115／328**，每条正文及格式开销为 **185／338／594** 字符。19 条均与查询有词面重合，只有 **2** 条包含本次入模尚未覆盖的查询词。按既有分数估算密度在两个对话面板 **240/240** 题均保持原交付。启用既有的查询词特异性组装后，原文覆盖也维持 LongMemEval-S **197/218** 和 LoCoMo **148/178**。标注用于事后归因。

`6b4b9f02` 让 `density.compose` 支持用最终输入顺位估算每条证据的预算价值。已排好的候选评分可以来自不同阶段。此选配用同一个 `rank_k = 60` 试验，只改变预算选材，保留原分数、首条有效证据、实际选中项的相对顺序和费用约束，额外模型调用为零。[SDK 及 HTTP 配置](../docs/guides/retrieval.md#按单位预算得分选择完整证据)

| 24 公开开发回放 | 独立重建原交付 | 最终输入改变 | 完整标注原话或参考字面 |
| --- | ---: | ---: | ---: |
| LongMemEval-S | 120/120 | 120/120 | 完整原话 **197/218 → 214/218** |
| LoCoMo | 120/120 | 0/120 | 完整原话 **148/178 → 148/178** |
| EventQA | 20/20 | 4/20 | 只比较已核验上下文 |
| FactCon 32K 单跳 | 20/20 | 0/20 | 参考字面 **15/20 → 15/20** |

LongMemEval-S 固定候选的组装 P95 **2.06→6.19 毫秒**。120 题中 **12** 道增加完整标注原话，**2** 道减少。EventQA 和 FactCon 复放使用实际 `question.raw`，已逐题核对原候选和原生答题上下文，样本按历史轮取。24 上 **410** 项 SDK／HTTP 和 **154** 项评估测试通过。

LongMemEval-S 排除上一轮逐字去重的五份历史后，按历史轮取 **20** 道公开开发题原生重答。**20/20** 对有效，两臂各 **19/20**，逐题判分一致，完整标注原话 **29→31**，20 份实际输入均变化。作答与裁判合计 **80** 次真实收件，原生运行墙钟 **391.05 秒**。本轮未测首 Token。原生 `native.json` SHA-256 为 `6f96cd80d872d1a36f8a434f435bdcf4288674ea8fe3f43f89c4977df52822f2`。正式预设使用原预算组装，最终留出继续封存。

EventQA 的四道输入变化题来自同一份公开开发历史。逐题按实际 `raw` 检索字段和原生答题模板复建请求，并用相同 Qwen 重答。原组装、名次密度和同题归档 BM25 均 **4/4**，两臂新增八个已验证模型回包。另 16 道回放输入相同。这个小样只覆盖冻结题单中发生变化的开发题。原件 `eventqa-rank-density-native.json` SHA-256 为 `79fb751c54c3e022e0652fb9958ed555936286ac71b0090008c35a0a388f220f`。

24 原件目录为 `$HOME/best-memory-eval/receipts/recall-rank-density-YWb76oAR`，两份对话报告的 SHA-256 为 `12d0527fedbd017c8c79be639a3a1c20f9eab651d625b35c1be54293afb1b751` 和 `cf25358d2d8a31e3e72e5f14e59524689be666897e7cb57b56731b721923fa63`。EventQA 和 FactCon 分别为 `0dfae4d3defdfa50dbe664a2e580f2b72d38cd318c8819288f4e7ea0dda9653b` 和 `b6e56bd89c28c0caa30f10362676f59495ca9a9cbb8f6cc1d844050636443a38`。19 条未交原话的事后归因为 `longmem-coverage-gap-6gYJe5IS/diagnosis.json`，SHA-256 为 `4cae2d299319ecb6202ecd1e037dee178b751df19c6663e31139cdfa8d297df5`。

TypeScript 的 `density.compose` 已支持同一个 `rank_k` 选项。使用上述已冻结公开开发归档，24 按当时的授权范围、来源版本与格式费用重建候选，先核对历史 Python 组装的原文摘要及选中引用，再导出候选名次与逐条费用。Node 24 用仓库实际插件复放 LongMemEval-S **120/120**、LoCoMo **120/120**，两端选材和交付顺序逐项一致。双端回归另覆盖位置费用变化、首个超预算候选和原子组。离线复放新增模型调用 **0**，结果作为现有选配的双端验证。回执目录 `ts-ranked-density-frozen-replay.qEQ6jlKN` 中，`verified-export.json` SHA-256 为 `ed0889b23d3f510514ab75fec3df48b5cd4d657727a01d5a833814edd6dda808`，Node 复放 `local-proof.json` 为 `bff57c5216b438cfab813d3e6cce090794f52dbca769d52612a9c3cf4475912b`。

### 事实交付消融的同环境原生重答

`48c346d` 直接从上述持久化回执与组装 TOML 重建两臂。选题只依据最终上下文摘要是否变化。三份 LongMemEval-S 开发历史完整复现原交付，其中两题改变上下文，两臂各先答一题。使用原生 OmniMemEval 提示、相同 Qwen 网关与采样、统一生成准入。保留画像事实和禁用事实交付均为 **2/2**，0 胜、0 负。一个回答正文发生变化，原生判分一致。四份答题提示及判分已离线复算，8/8 次生成响应通过核验，在线重答耗时 32.99 秒。

LoCoMo 的三份候选交付没有变化，本轮未为其重复作答。LongMemEval-S 的事实交付保持现有默认配置。这一小样只隔离组装选择，形成、索引和重排都复用原件。

原件为 24 的 `$B/receipts/shared-dialogue-fact-native-HIH2iJgO`。原生 `native.json` SHA-256 为 `b62462269bf7496101e4e30791b74f4d7e9cb2a380f3672cd3007dc909d93985`，独立 `native-verify.log` 为 `c2d019aa044ef34bdacbc845e917e12519a25b9531ad7d441479bf7155f06caf`。82 项评估契约通过。

## 24 在线向量查询等待上限与原生回退验证

同 Qwen 重答 Counterparts 公开归档的五题轮全部有效。Advanced 与对照均为 5/5，跨三份可见历史。Advanced 在线召回 P50 为 0.70 秒，P95/P99 为 301.40 秒。这一长尾集中在一次线上向量编码请求及其重试。原生非流式协议没有首 Token 指标。[发布对照的原生回执](sota-reference.md#omnimemeval-对话)

`112b127` 为 `vector.search` 增加可选 `query_timeout_seconds`。在上述长尾题目的原始 SQLite、正文和索引副本上注入挂起编码，4 秒到期取消请求。整次召回耗时 **4.39 秒**，词法通道加同一重排及组装的参考交付与回退臂逐字一致。归档原交付和回退交付用同 Qwen、同原生协议重新答题，双方均为 **1/1**，4/4 次生成收件均通过核验。原现场 301.40 秒和注入回放 4.39 秒分别反映观测和受控测试。单题结果用于验证故障回退，等待上限继续由宿主按需配置。

24 通过 254 项 SDK/HTTP 测试和 83 项评估契约。原件在 `$B/receipts/dialogue-vector-deadline-native-DGuSVUYH`，`recall.json` SHA-256 为 `126a6af8206679edc06cfd3643e45eb4bbb8b3ae886c105962014acef7fc1845`。原生 `native.json` SHA-256 为 `a3ef298fa889ea1b4672e676f8e5f8019a91779cb30dc1ca778ba255c06b78d4`。另一进程从快照重新构造两臂上下文并复核原生判分，`$B/receipts/dialogue-vector-deadline-recheck-JDRX42gl/verification.json` 的 SHA-256 为 `79400c8c2c95a30228372db4214e40f06ad4c786fbe2a9365f48fcbf298ff5ef`。[SDK 与 TOML 配置](../docs/guides/retrieval.md#限制在线查询编码等待)

### ALFWorld 向量查询长尾的回退复验

24 的 105 局公开开发快照有两次超过 4 秒的召回。场景 163 的 alime 重排耗时 **302.222 秒**，场景 2307 的 Conan 查询编码耗时 **300.721 秒**，该局重排为 **1.582 秒**。104 次向量编码与 105 次重排各有 1 次超过 4 秒，剩余请求的两阶段最大耗时分别为 **1.117 秒**和 **2.740 秒**。两阶段等待独立，单独限制重排只覆盖前一次长尾。

对 2307 及连续前后两局，固定归档时点、可见范围、原文版本、词法与向量候选、alime 和组装预算。混合对照 **3/3** 逐字复现原交付。使用正式 `VectorRetriever` 注入可取消编码，4 秒到期后均保留词法候选。回退 **3/3** 逐字复现独立全文参考的交付，总召回 **6.68–7.45 秒**，含 **2.61–3.38 秒**的真实 alime 调用。三份回退均改变了混合召回的入模证据。该耗时来自受控故障注入，线上原始耗时见上段。`$B/receipts/phase1-frozen-winners-X21K24gP/alfworld-vector-tail-dCtkaM9C/fallback.json` 的 SHA-256 为 `1bd9e4e589414b74bc7998aff1d5665f39b1977b10c78081da3a299b7413c9d3`。

同 Qwen 原生独立交互中，全文回退 **2/3**、混合对照 **1/3**，1 胜、0 负。实际长尾局 2307 两侧均成功，回退第 5 步、混合第 6 步。新增成功发生在邻近局 2602。独立复核 6 条轨迹、86 个动作和全部 86 次生成收件。原生交互墙钟 **89.00 秒**，生成 HTTP P50/P95/P99 **1.12/1.92/2.21 秒**。冻结入模回放与上述受控在线召回分开计时。`alfworld-vector-fallback-native-f0fRZkO6/native-review.json` 的 SHA-256 为 `fedc92d8b26819b910af4c18abb3ee06ea4864b8260330a9ab7adbb31da7e1c4`。该开发结果支持宿主按需配置查询编码等待上限，继续扩大原生验证。

### 将查询编码等待上限纳入 Advanced

24 的独立公开连续任务 ALFWorld 第 178 局原生召回耗时 **301.81 秒**。阶段归因为向量编码 **300.74 秒**，Conan 首次读超时后成功重试。此轮已提交的 **21** 个 ALFWorld 查询向量请求只有这一次超过 4 秒，其余 20 次的 P50／P95／P99 为 **129／383／515 毫秒**。DBBench 已完成的 **38/38** 次查询向量请求均小于 4 秒，P50／P95／P99 为 **120／372／805 毫秒**。现场原件为 `sdk-confirmed-example-native-pair-X2CtaKYW/alfworld-control`。以上已冻结批次继续使用原配置。

`d8004516` 将 **4 秒**查询编码上限纳入模型版 `advanced_config()` 和 `BestMemory.advanced()`。先前 LoCoMo 和 ALFWorld 的原生回退配对分别 **1/1 对 1/1**、**2/3 对 1/3**。在 24 另用正常 Conan 和 alime 对照无截止的 Advanced，12 条不同查询均逐字交付相同证据。注入挂起编码，各有 1 次真实 SDK 和回环 HTTP 请求在 **4.06**、**4.11 秒**取消挂起编码，返回完全相同的 **3** 条授权证据，没有读取另一个空间。核验 **28** 个向量和 **26** 个真实 alime 收件，**353** 项 SDK／HTTP 测试及 Ruff 通过。该配置只约束在线查询编码的等待，后台编码和重排各用自己的配置，受控测量没有真实模型首 Token 样本。

原件 `vector-default-0cXjOnP2/verification.json` SHA-256 为 `a73d237cff2cdafc9bf35f700c7d0934efde8a7de1ba34fd726f6b99f458cfe4`。[Advanced 默认及宿主覆盖](../docs/guides/advanced.md#每次请求如何选择)

### 当前官方配置的同预算原生小样

24 按主干 `33b580ae` 冻结模型版 Advanced。两项使用同一份 `--candidate-freeze`、Qwen 27B、Conan、alime、本地持久化、48,000 字符和 160 条证据。实际装配摘要为 `39fe85bd8e402504cef75fc84813681e9877baa92f333908496a63904662a3b0`，清单 SHA-256 为 `f37929d9d335f7d5f0602ecdae7b63f71121273e72e818bb41e25236f7d9eedd`。本次只选公开开发资料，先固定 `l2-5` 档和轮换名，再运行原生对照。

在 `$B/receipts/advanced-4s-unified-gDuzVx0K/` 并行启动 DBBench 对 SkillNudge + streamICL、FactCon 32K 单跳对原生 agentmemory。各自从空库使用完整可见历史，保留辅助服务收件及原生评分。DBBench 原生回执读回已经核对同一清单指纹。旧的成功示例实验按各自冻结配置自然执行，最终留出继续封存。

**当前官方 Advanced 的 DBBench 结算。** 独立复判 **5/5** 对，Advanced **3/5**、原生 SkillNudge + streamICL **5/5**，差 **−40 个百分点**，**0 胜、3 平、2 负**。共复核 **10** 条交互轨迹和 **39** 个实际动作。Advanced 的召回 P50／P95／P99 为 **339／478／478 毫秒**，交互 P95 **12.24 秒**，交互后更新 P95 **3.31 秒**。4 次查询使用向量，全部在截止前完成。新清单只覆盖当前公开开发前缀，FactCon 32K 的独立结果另计。原件 `db/independent.json` SHA-256 为 `fa0059cb39c6444d69cb73266fee704f2df0d601bf5d2bf19d728a4016c0ab3c`。

同一题序的可选执行记忆装配均为 **4/5**，多答对的是第 181 题，首轮入模摘要已改变。该比较涉及执行绑定、轨迹形成和召回配置，作用无法单独归因于某一层。第 138 题在当前官方和两种选配上均未通过。后续的独立尝试按原生可见状态和形成配置验证，避免按单题调参数。

**同一官方配置的 FactCon 32K 结算。** 24 用同一清单取得 **5/5** 个共同有效配对，独立复判 **10** 个原生判分。Advanced **1/5**、原生 agentmemory **4/5**，差 **−60 个百分点**，**0 胜、2 平、3 负**。召回 P50／P95／P99 为 **372／699／699 毫秒**，无向量编码截止。Advanced 核验 **12** 次 Conan 请求和 **5** 次 alime 请求，原生竞品核验 **2,310** 次形成向量及 **5** 次召回向量。五道题属于一份公开开发历史。独立复核 `factcon-sh32k/independent.json` SHA-256 为 `627996662f3265e14f51f991eab2dbbcd768d39f052a08628f151357cf02baa1`。

两个原生臂保持同一 10 Token 答题上限、模型和判分。Advanced 的四个错误响应均在上限处终止，截断后的答复摘要完全相同，三题的参考字面已经位于实际入模证据中。候选交付 **33,406–34,758** 字符，原生竞品为 **5,915–7,495** 字符。该诊断同时发现交付缺口和作答截断。以同一题单及核验过的原生竞品回执，复跑预先存在的 [片段精排与会话复序配置](../examples/advanced_ranked_shortlist_ordered.toml)，保持官方答题上限。该套配置在过往 FactCon 有收益、长篇摘要有退化，现作为公开开发对照，分别记录案头覆盖及实际原生得分。

**精排加复序复验。** 仍使用相同五题、官方 10 Token 上限、预算、Qwen 及原生评分，候选 **5/5**，官方 Advanced **1/5**，**4 胜、1 平、0 负**。复用同环境且逐题核验过的 agentmemory **4/5**，候选高 **1** 题。入模字符中位数 **33,518→1,084**，参考字面命中 **4/5→5/5**，触及答题上限 **4/5→0/5**。候选在线召回 P50／P95／P99 为 **301／729／729 毫秒**。10 个原生判分全部独立复核。对照没有新增向量或生成调用。原件 `factcon-shortlist/independent.json` SHA-256 为 `0d1be13545e91e7a869a1ada189f6bac013a43f8ed74f50ff4ef100f25000705`。

现有证据覆盖同一份公开 FactCon 开发历史。保留配置为选配，已在相同 Advanced 装配及共享模型上启动 InfBench 五份公开摘要历史的宽证据与片段精排复序配对，沿用官方答题和判分、同一题单及同类资源预算。用摘要任务检查压缩后遗漏原文覆盖的风险。两项结果分开结算，最终留出继续封存。

**InfBench 原生交叉验证。** 24 两轮各用同一套共享模型、原生裁判和共同题单，从五份公开开发历史取得 **5/5** 对。官方 Advanced F1 **9.78%**，片段精排加复序 **4.80%**，差 **−4.98 个百分点**，**2 胜、0 平、3 负**。两轮同期原生 BM25 分别为 **12.05%**、**13.05%**，5/5 份 BM25 入模正文一致，答题及裁判仍会波动。两套 SDK 的入模正文中位数 **42,285→4,519** 字符，在线召回 P95 **3.39→1.70 秒**。官方 Advanced 中有 **1/5** 次触及答题上限，紧凑臂全部正常结束。保留宽证据作为摘要请求的候选方案，紧凑交付由宿主按需启用。独立复判 `infbench-wide/independent.json` SHA-256 为 `64f7eae6855477427902c6ad3ee4502c887f0b752dff8358d47ee4981d6d4c87`，紧凑臂为 `89759803c0a3ee8e61ff6aa3f9f27ae4530bc409b648f99a14ceba1d4921dfe6`。

### 宿主声明精确覆盖时只做片段精排

`b27f7693` 给覆盖策略增加 `skip_source_rerank`。宿主明确选择 `focused` 时，如果投影后仍有合格长来源、策略配置了模型片段筛选且整篇重排允许沿用初排，SDK 采用融合次序进入精确路径。宽覆盖、未声明覆盖、短来源和要求执行的重排器保留原路径。现成配置 `969c907e` 已在[覆盖示例](../docs/guides/retrieval.md#按请求选择证据覆盖范围)启用。该设置不影响标准 Advanced 的默认装配。

在 24 复制已完成的持久化历史，使用真实 Conan 和 alime，以同一个 SDK 装配分别验证精确与宽证据，按题交替执行新旧配置。实际精确输入逐字匹配先前已经原生判分的单次精排回执。每题模型重排请求由 **2→1**，宽路径在改动前后的证据逐项相同，同样的请求经真实回环 HTTP 与 SDK 逐项一致。无新增 Qwen 作答或裁判调用。

| 公开开发面板 | 精确交付 / 宽证据 / HTTP 验证 | 精确召回 P50，毫秒 | 精确召回 P95，毫秒 |
| --- | ---: | ---: | ---: |
| FactCon 32K | 5/5 · 5/5 · 5/5 | 476→210 | 553→430 |
| EventQA | 4/4 · 4/4 · 4/4 | 4,116→2,179 | 4,289→2,838 |

24 通过 **353** 项 SDK／HTTP 测试及 Ruff。FactCon 原件为 `$B/receipts/focus-passage-rank-RIgzykCv/verified/verification.json`，SHA-256 为 `4ccb2fbb7d869ae2bdf63631841335daa6f2a3d1264ad1f94fc91a94fd332192`。EventQA 原件 `eventqa/verification.json` 为 `439a2036b15205bc7dc775389c8ecdfa26d7378605a668cfc6ade1c75d77f113`。宽证据和精确证据的选择由真实宿主调用表达，最终留出保持封存。

**宽证据的后台形成补测。** 对当前五份 InfBench 公共开发历史与此前已验收的 15 份树摘要逐题核对，仅 1 份重合。按当前冻结题单的顺序选择首份缺少旧树摘要的历史。选择阶段只读取题单和既有归档的单位标识。输入模型为与原生配对相同的 Qwen 27B，后台形成从空 SQLite 及正文目录运行，原生答题与裁判继续沿用当前冻结协议。首份历史包含 **58** 个精确来源版本。形成完成后重开持久化库核对全文出处、空范围及空白名单，再执行原生作答和独立复算。收件、形成耗时和在线读取分开记录。计划在 `focus-passage-rank-RIgzykCv/summary-fresh/plan.json`，SHA-256 为 `125c6e5235c89eb0c8fbaba01cf114b300699916804cf0fe1dc97d40d2ecc4aa`。历史树摘要与本次已固定评估的同题原件分别记录。

**后台形成与原生复判。** 第一份缺少旧树摘要的 InfBench 公开开发历史已完成。服务器接收 58 个原文版本用时 **0.96 秒**，后台形成用时 **467.66 秒**，**26/26** 次 Qwen 形成响应通过核验。持久化重开后，由 **3** 条摘要完整覆盖 58 个精确来源版本，实际入模 **31,822** 字符。启用代际复核的 SDK 召回逐字复现原生评分使用的正文，单次 **8.66 毫秒**，无新生成或向量调用。回环 HTTP 使用同一存储副本和目录，返回的三条证据逐项一致，单次 **187.84 毫秒**，含本机连接、鉴权与序列化。空范围返回空，未授权空间返回 403，晚到的代际变更省略整组。用同一原生模板和评分规则独立复算 **1** 次回答和 **3** 次裁判。

| InfBench 同一开发历史 | 共同有效 / 计划 | 原生摘要 F1 | 树摘要相对差值 |
| --- | ---: | ---: | ---: |
| 已发布树摘要 | 1 / 1 | 46.67% | — |
| 当前官方 Advanced | 1 / 1 | 14.59% | +32.08 个百分点 |
| 原生 BM25 | 1 / 1 | 3.60% | +43.06 个百分点 |

树摘要对两份基线各 **1 胜、0 平、0 负**。三臂要点命中分别为 **35／8／2**，共 35 个参考要点。树摘要回答触及统一的 **1,200** Token 输出上限，基线均正常结束。基线复用冻结的同模型、同题、同协议、同预算原生回执。首份形成与复判位于 `focus-passage-rank-RIgzykCv/summary-fresh/`，`verified-fresh.json` 为 `da0c7869f2df19316ae56b0b8a3ef83e9801fa859486aff8643d2380ff240456`，`native/native-tree-verified.json` 为 `17edcdc45605169fdcea5fe7b8a3f848558a44c17ced56924f50e2821b726158`。

**五份冻结历史结算。** 四份缺少旧摘要的历史已完成新形成和原生复判。第五份精确匹配题目、历史、实际模型参数和原生协议后复用旧树摘要的原生回执。四份新形成覆盖 **161** 个精确原文版本，完成轮次核验 **85/85** 个形成响应及 **4** 次作答、**12** 次裁判。后台形成在完成轮次用时 **367.18–610.21 秒**。其中一份首次遇到网关超时，保留原始 **4** 次请求记录，使用相同预算和 SQLite、正文副本，从已提交节点继续处理。该次恢复前的等待单列，不计入上述完成轮次的耗时。

| InfBench 同一冻结开发面板 | 共同有效 / 计划 | 原生摘要 F1 | 树摘要相对差值 | 树摘要胜／平／负 |
| --- | ---: | ---: | ---: | ---: |
| 已发布树摘要 | 5 / 5 | 27.28% | — | — |
| 当前官方 Advanced | 5 / 5 | 9.78% | +17.50 个百分点 | 4／0／1 |
| 原生 BM25 | 5 / 5 | 12.05% | +15.24 个百分点 | 3／0／2 |

**同题全原文补对照。** 沿用既定 **128,000** Token 全原文探针上限及 **1,200** Token 答题上限，预检按冻结题单和输入长度执行。五份中三份合格。两个新模型请求已按原生协议复判，另一个复用逐字同请求的原生回执，全原文与树摘要共同有效 **3/3**。这三份同题 F1 为 **全原文 16.39%、树摘要 14.47%、官方 Advanced 7.08%、BM25 15.40%**。树摘要相对全原文 **−1.92 个百分点**，**1 胜、0 平、2 负**。两个新请求实际输入为 **87,205** 和 **125,195** Token。全原文预算和覆盖范围单列。所有结果属于已接触的公开开发历史，延续宿主选择已发布摘要的配置。最强外部同环境对照和独立留出待验证。

24 的 `infbench-tree-frozen-extension-AMtcAowg/` 含 `report.md`、冻结题单、逐份形成和原生判分。无模型调用的复跑流程在该目录运行以下命令。

```bash
"$HOME/best-memory-eval/venv/bin/python" review.py "$PWD"
"$HOME/best-memory-eval/venv/bin/python" report.py "$PWD"
```

`plan.json` SHA-256 为 `ac1c9f7d7fc77682c0f59681f6ba1f0de5e867e5cd3b7787d3a4c143b7da7c9e`，`verified-panel.json` 为 `1509d14fea39198346f8a537655cd5a75be54ee60762eb46e6c51a50eb59b499`。`full-context/verified.json` 为 `7e578cbb69f3c9ceafe0796e860e263f2fd37992f4bb8cc8d15126c36a554c6b`，共同样本 `full-context-paired.json` 为 `59c9a988a546056cdd7cdb2fdc10748cff28c387d265e09f921743300459117c`。

### 已发布摘要的文档代际复核

`710a0b07` 给 `OrderedEvidenceAlternatives` 增加可选的异步 `is_current`。宿主可在最终交付阶段复核其发布目录的文档代际，防止文档追加或重排后旧摘要覆盖不到新增内容。检查计入目录查询的剩余时限。复核失效或超时时省略整组。真实回环 HTTP 验证进行中的追加和目录挂起，旧原文仍能精确读取，后续请求可以取得新发布。

24 在三项已接触公开历史上，用真实 SQLite 正文快照和本地目录交替回放每臂五次。稳定的发布使用复核后全部逐字重现，目录在交付前变化时各组全部省略。下表的重复请求用于计时，共同质量单位按历史计。

| 面板 | 原入模复现 / 历史 | 晚到的代际更新拒绝 / 历史 | 加复核后的召回 P50 / P95 / P99 | 目录复核 P95 |
| --- | ---: | ---: | ---: | ---: |
| InfBench | 15 / 15 | 15 / 15 | 4.12 / 12.35 / 16.45 毫秒 | 0.10 毫秒 |
| LoCoMo | 3 / 3 | 3 / 3 | 19.46 / 29.43 / 29.43 毫秒 | 0.09 毫秒 |
| LongMemEval-S | 3 / 3 | 3 / 3 | 19.56 / 23.47 / 23.47 毫秒 | 0.08 毫秒 |

本地快照计时不含外部目录网络、在线答题、裁判或首 Token，复验无新增模型调用。24 通过 **353** 项 SDK／HTTP 测试、**139** 项评估测试和 `src`、`tests` 的 Ruff。工作目录 `summary-publication-JN3zme12/` 下的 `publication-replay.json` SHA-256 为 `cba8755bc97c70ad02ca085cf1e834e9e36b2cced5e2dfb8db3c0cad8d4e2bf5`。首份新摘要的 SDK 回执 `publication-fresh.json` 和 HTTP 回执 `publication-fresh-http.json` 分别为 `0dfeb18c7a1783c2e7bf11a89b538052e65149cb6ce550b51cc552ea0896b467` 和 `27e85372a5a369a1031a359c501911c8c007a61a975d6ae0a84045d61fa4b7a4`。[宿主接入](../docs/guides/retrieval.md#在普通召回中优先读取已形成的摘要)

## 24 完整组合的冻结组装消融

`49c2e66` 从配置指纹重建原始组装器，支持保持历史、候选排序、形成和索引相同，只替换组装策略。完整组合首份 LoCoMo 历史来自三题冻结开发计划。读取已完成的第一题后独立复制 SQLite 与正文，核对实际交付的上下文和证据引用完全一致。保留正式 Advanced 对照的三份 LongMemEval-S 历史回归，三份原始上下文均复现，关闭事实交付仍改变两题，最终标注原话覆盖仍为 6/6。

| 同一道 LoCoMo 开发题 | 经历 / 场景 / 原文 / 事实 / 画像演化 | 完整标注原话 | 同 Qwen 重答 | 本地组装耗时 |
| --- | --- | --- | --- | --- |
| 原证据效用组装 | 31 / 30 / 33 / 4 / 0 | 3/3 | 1/1 | 约 91–95 毫秒 |
| 按候选排序装填 | 31 / 30 / 33 / 4 / 0 | 3/3 | 1/1 | 约 6 毫秒 |
| 关闭经历交付 | 0 / 36 / 85 / 5 / 1 | 3/3 | 1/1 | 约 92 毫秒 |

两个变体各改变一份实际交付的上下文。按排序装填与原组装的引用及重复次数一致，证据排列发生变化。每组同 Qwen 重答与判分四次，8/8 次生成收件通过，耗时分别为 5.86 秒和 11.07 秒。两组复用同一问题和同一历史，因此共同有效样本仍为一个。经历关闭只影响交付，保留了经历形成、索引以及在组装前的检索。单次本地计时用于定位在线组装成本，仍需不同历史的延迟与答题分布。Advanced 默认继续沿用原配置。

在 24 的 `$B/receipts/complete-dialogue-composer-AdCjlKF2` 中，`snapshot/locomo.json` 的 SHA-256 为 `2466ddadfa40552fe494d33ff874f18b55b41b0326eb3764ad8da084251c34a6`。在线重答 `rank-order-native.json` 和 `no-episode-native.json` 的 SHA-256 分别为 `3a9641a035a25074078bf7b8e373bb193453f8cfaece97e9986e1ebe0f50bb12`、`d4a722187b5755e83b4e6467f2b043be6213372a2af8f33c5958e42a38ca8a3d`。同目录保存两个 TOML、逐条交付与独立评分复核。254 项 SDK/HTTP 测试及 83 项评估契约通过。

```bash
python benchmarks/replay_dialogue_composition.py \
  --receipt "$RUN/snapshot/locomo.json" --dataset "$LOCOMO_DATASET" \
  --composer-config "$RUN/rank-order.toml" --prefix 1 \
  --output "$RUN/rank-order-replay.json"
```

`RUN` 指向上述快照目录。已结算回执可省略 `--prefix`，默认要求完整计划。离线重放只读历史回执，在线原生重答可共用评估准入及裁判。

### 缩短证据效用组装时间

`07b6428` 把正文字符费用、出处权重和正文词数移到候选进入窗口时计算，重选窗口仍实时计算未覆盖的查询词与正文重合。24 的相同 LoCoMo 两份开发历史，前后各交替重复五次。证据引用、顺序和上下文全文在 10 次配对中完全一致。组装中位耗时在两份历史分别从 **97.19 降至 81.70 毫秒**、从 **23.84 降至 19.57 毫秒**。计时只含组装，样本覆盖两份历史。254 项 SDK/HTTP 测试及 83 项评估契约通过。原件位于 `$B/receipts/complete-utility-performance-v9fVhZ3u`，`verification.json` 的 SHA-256 为 `7839a98f8d01ac7a51d5cf44c707f7dcf5690e722d43daabc3769bf6fbfd7b75`。

### 两份历史的组装原生重答

同一轮把完整组合的证据效用组装与普通按排序装填配对。两份历史的上下文排列均有变化，标注原话均为 5/6，两臂答对均为 **1/2**，0 胜、0 负。生成响应 8/8 通过核验，重答与判分耗时 40.76 秒。第二题两臂都答错，遗漏的一条原文已经进入组装候选，原始候选排名第 385，最终原因是达到 160 条上限，记录时仍剩 9,833 个字符。关闭经历交付的离线变体同样遗漏这一条。原生 `rank-order-native.json` 的 SHA-256 为 `49af058c005e6b8f0d848a8482ecafaf74c93c3e3afd30d9a42b40b1d4ee05d8`。此轮优先支持继续验证有限条数下的相关证据选择，单次错题仍不足以调整默认预算或移除组件。

### 候选深度与来源投影

`a168101` 把冻结回放里未完整交付的原话逐条关联到同一版本的候选排名和实际组装决策。24 的两份 LoCoMo 完整组合历史复现了原交付。第二题唯一未覆盖原话的候选名次为 385，实际记录为 `item_limit`，剩余 9,833 字符。回执位于 `$B/receipts/dialogue-item-cap-eJgwEB89/diagnosis.json`，SHA-256 为 `bbd76ed97adaa5e111f8fe13a6b6745367357a408c83e42b89fc8c1cffd22ede`。83 项评估契约通过。

扩大组装重选窗口、启用查询词稀有度以及只按原文计算已覆盖区间，都维持 5/6 完整原话。在相同候选正文上用 alime 给 812、709 条候选打分，共 11 批，逐题校验实际收件。用相同分数只重排前 160 条时，两份原始交付都逐字复现。全量重排将漏交原话从第 385 提到第 321，完整原话仍为 5/6。全量重排与组装两份分别为 3.13、2.55 秒，含评估请求等待。原件为 `$B/receipts/dialogue-wide-rank-7zLCcc3f/result.json`，SHA-256 为 `5d4b6d525649f159784a63cc74f66a52188da1b6d1e3585fa515eb807a05ad70`。

保留相同的上游排名、模型和 48,000 字符与 160 条预算，用 `source_projection.compose` 将派生证据的来源关系用于原文排序，实际交付原文。两份完整组合 LoCoMo 历史的完整原话从 **5/6 到 6/6**，同 Qwen 原生重答从 **1/2 到 2/2**，1 胜、0 负。独立复核 4 份答题提示、8 次生成响应，重答与判分耗时 78.29 秒。胜题是最初用于定位漏交的题，仍需不同历史复验。原生 `source-projection-native.json` SHA-256 为 `ff31a9396429492a776e63503dab4e498c151e1c8d12c9ded6c2f6a33100454a`。

在稳定 Advanced 的五题 LoCoMo 中，来源投影未改变交付。另一组三份 LongMemEval-S 历史均改变交付，两条原话由派生证据中的引文改为直接交付。同 Qwen 原生重答均为 **3/3**，全部原话均覆盖 6/6。独立复核 6 份答题提示和 12 次生成响应，原生耗时 124.57 秒，回执 `$B/receipts/dialogue-projection-longmem-Bcf17S8p/native.json` SHA-256 为 `f6703ff646b1d7e28f6caece4acb845d8f42ec0fa64581fec76a473ad0e4e19d`。来源投影保持可选。

`c6ea442` 将 Persona 原生组装重放纳入共享 Qwen 准入。`replay_persona_composition.py` 支持 `--generation-gate "$GATE"`，冻结其指纹，单独记录请求耗时与成功状态。24 长批次前 44 份回执中最后 12 份已核验的配对为开发样本，逐份复现原来的候选和交付。原组装答对 **6/12**，来源投影答对 **5/12**，0 胜、1 负，相差 −8.33 个百分点。24/24 次真实生成请求均通过模型收件核验，24 份答题上下文和判分随后独立复核。获得调用名额后的纯生成时间 P50 为 0.83 秒。离线组装 P50 为 0.45→1.21 毫秒。唯一退化题中原组装交付 89 条原文和 5 条画像，来源投影交付 107 条原文。五条画像的精确原话仍全部可见，画像表达和原文选择同时变化，当前回执无法将退化归因于单一因素。

原件位于 `$B/receipts/persona-projection-12-YretgGKu`。`native/answers.json` SHA-256 为 `69389a48bec8d9ba805960ed48c46e18b1a3e5f54031a28b4826889c64a8145c`，`native/plan.json` 为 `8148db79984759d5d86438c3da2ae79f77f2bd054b46c9e2eca110ce149a2c7f`。保持 Advanced 默认。下一项对照保留派生证据的候选位置，只在原话之间融合同源关系。

### 来源投影保留派生候选

`7e67417` 为 `source_projection.compose` 增加可选的 `retain_derived`。原话在原有原话位置之间按引用关系重排，派生摘要、事实等继续交由原组装器选材。显式交付组照常整组传递。SDK 和独立回放在 24 的 LoCoMo 两份历史、LongMemEval-S 三份历史上逐条复现了新策略的正文和引用。完整原话覆盖分别为 **5/6→6/6** 和 **6/6→6/6**。255 项 SDK/HTTP 测试及 83 项评估契约通过。原件位于 `$B/receipts/dialogue-hybrid-projection-3dnvqc5I`。[SDK 配置](../docs/guides/retrieval.md#具名配置)

LoCoMo 同题原生重答两臂均为 **1/2**，0 胜、0 负。四份答题提示与 8 次生成响应通过独立复核，耗时 79.21 秒。`hybrid-native.json` 的 SHA-256 为 `0d14eed7c415572b3f011e495226e3d0cea9afc8ebae34226eb0c6c9715bb84c`。在同一 Persona 十二题中，原组装 **6/12**，保留派生候选的来源投影 **5/12**，0 胜、1 负，24/24 次生成响应及原生判分通过复核。回执为 `$B/receipts/persona-hybrid-projection-naa4Wmbd/native/answers.json`，SHA-256 为 `c20790cae851b07281a9ce74f77e93aee21014517b6e5c29e382ce0b6be39533`。

Persona 退化题中，原交付的五条画像均进入新策略的候选，先触发 `source_deferred`，后因 `character_budget` 未入模。诊断 `persona-regret-decisions.json` 的 SHA-256 为 `e94c4757150e1ae2295bca31bc14931eb4702852b992b97e35db9dee4f499bcb`。这一现象定位到预算分配，单题证据仍不足以归因答题退化。Advanced 默认继续使用现有组装。

### 事实层独立参与选材

`a19c3a2` 增加可选配置 `coverage_exempt_layers`。配置中的证据层不受其他证据的同源覆盖影响，也不提前把对应来源计入覆盖。候选仍按当前顺序竞争相同的字符、条数和分层预算。实验只调整事实层，分别比较原组装与保留派生候选的来源投影。

| 冻结开发回放 | 原组装 | 仅事实层独立选材 | 来源投影且事实层独立选材 |
| --- | ---: | ---: | ---: |
| PersonaMem-v2 十二份历史，入模画像 | 22 | 41 | 55 |
| LoCoMo 完整组合两份历史，完整标注原话 | 5/6 | 5/6 | 6/6 |
| LongMemEval-S 三份历史，完整标注原话 | 6/6 | 6/6 | 6/6 |

Persona 原先退化的样本在两个候选中都恢复同样的五条画像，另各入选一条，分别使用 47,992 和 47,968 字符。两份 Persona 原生回执分别位于 `$B/receipts/persona-exempt-native-DZZR85w2` 与 `$B/receipts/persona-hybrid-exempt-native-jxGadanu`。LoCoMo 组合重答和离线回放位于 `$B/receipts/coverage-exempt-layer-tofFf4Ey`。该目录的另外 16 份公开开发历史与本轮十二份没有重复，两个候选在 16/16 份历史改变了实际交付，画像数分别为原组装 31、事实层独立选材 71、组合策略 88。抽样计划 `followup16.plan.json` 的 SHA-256 为 `fe6fc73aea8edb0dc1ad91b1621de4acad869e9c6d35fe8016d6429b341de30c`。这项复核测量交付变化，原生收益按实际答题另行结算。

原生 Persona 重答中，仅将事实层独立选材的候选为 **7/12**，原组装为 **6/12**，1 胜、0 负。唯一翻转题的原组装有 40 条原文，候选仍有 40 条原文并多交付 3 条画像，翻转题与最初用于观察漏交的题不同。组合策略为 **6/12 对 6/12**，各胜一题。组合策略的 LoCoMo 重答为 **1/2 对 1/2**，0 胜、0 负，四份实际答题提示、八份最终生成响应通过复核。收到网络响应前有两次可恢复传输失败，重答与判分墙钟耗时 433.79 秒。三组原生回执的 SHA-256 分别为 `6518472d8d3b10813b9ff8a7e3e69d591b4485b051ba6f7ea71b32bc3301469d`、`3e442c82650967a0bd3521c40fb097c56f557da1793de08e979c035872810c7d` 和 `d099cd5d98ee2fde22a8e8f999ca0e368f197fb95f8fc5b9d8a2e5818278a858`。16 份 Persona 后续历史已启动仅事实层独立选材的原生配对，目录为 `$B/receipts/persona-exempt-followup16-native-GtD57KDm`。Advanced 默认沿用现有组装。

第二批 Persona 原生重答已完成，原组装 **9/16**，事实层独立选材 **10/16**，1 胜、0 负，16 对共同有效，完成后通过独立复核。两个开发批次的历史无交集，合计 **15/28 → 17/28**，+7.14 个百分点，2 胜、0 负，双侧精确 McNemar (p=0.50)。第二批 `native/answers.json` SHA-256 为 `f3f60451a0ce13ad66f0a9c4ed45011351d17a057d2e294e9a6b6ccb36e14644`。在稳定 Advanced 三份 LoCoMo 和三份 LongMemEval-S 历史上已经启动同配置对照，路径为 `$B/receipts/stable-advanced-exempt-replay-Jszvk6Lt`。

`44fa95c` 允许冻结 Persona 重答复用同题、同原生协议的已完成基线。入口固定参考计划与答题回执指纹，逐题重建上下文和交付区间，并校验实际交付摘要、网关收件和原生判分。24 复核同一题单的 12 份基线回答，离线运输探针复现完整摘要，只请求 12 次候选响应，基线请求为零。恢复核验不请求任何模型。复核使用已保存的模型响应，未新增线上调用。`0d84cf1` 修正计划中的元组写入 JSON 后变为数组所导致的错误拒绝。使用修正版在零新增模型调用下独立核对两份原生 Persona 回执各 12 题，原件没有改写。255 项 SDK/HTTP 测试及 84 项评估契约通过。[复跑入口](README.md#在同一批已排序证据上消融组装器)

24 的完整组合三历史批次已结算。固定同组题，稳定 Advanced 与完整组合均为 **2/3**，逐题结果一致；BM25 为 **1/3**。完整组合独立复核了六份上下文和判分、152 次向量请求、3 次重排及 12/12 次在线生成收件。后台实际发起 3,093 次生成请求，其中 3,087 次收到已核验的模型响应。回执 `$B/receipts/locomo-complete-three-audit-jDLfjQsB/native-context-audit.json` SHA-256 为 `1701b019ebc000add0e462550e764d2db1029d35489aa5fb794dc3ebfdce3e46`。同目录按已结算的三份历史回放事实层独立选材与来源投影组合，完整原话从 **6/7 到 7/7**，第三份历史留作交付验证，原生重答结果仍按前述两题报告。

### Advanced 默认启用事实层独立选材

`0ecccb2` 将单独启用事实层独立选材的配置纳入 `BestMemory.advanced()` 和 `advanced_config()`，继续使用原预算组装器。两批 Persona 原生开发对照合计 **15/28 → 17/28**，2 胜、0 负。两批离线组装 P50 分别为 0.313→0.293 毫秒和 0.362→0.314 毫秒。该配置只改变候选选材，无需追加模型调用。

跨任务复验使用稳定 Advanced 的原始候选。LoCoMo 三份历史的入模内容及引用全部相同，沿用已复核的原判分。LongMemEval-S 三份历史的交付均改变，原生重答两臂均为 **3/3**，0 胜、0 负，独立复核六份答题提示及 12 次生成响应。该回执在 `$B/receipts/stable-advanced-exempt-replay-Jszvk6Lt`，`longmemeval-s.native.json` 的 SHA-256 为 `56822d899f8e0857e0fef19291f9cf031c89f06bcbb23db69cdbadcd328b9ebc`。

24 用新 SDK 的实际默认参数重放六份跨任务历史，候选与已验证开发配置的入模内容和引用逐份一致，旧基线也逐份复现。原件为 `$B/receipts/advanced-default-fact-coverage-w1DWUYCr`。256 项 SDK/HTTP 测试及 84 项评估契约通过。新默认版的 15 题 LongMemEval-S 开发对照已从完整历史启动，目录 `$B/receipts/longmem-fact-default-quick-NpEEWTOo`，与 Maasv 发布上下文使用同一答题和裁判协议。原在途 120 题 LoCoMo 及等待配对的 MemOS 任务沿用各自冻结的配置。可设置 `coverage_exempt_layers=()` 回退来源覆盖策略。[SDK 选项](../docs/guides/advanced.md)


### 对话配对复用和预算重分配

`ba2a7f0` 增加了 `--reuse-advanced-answer`。它仅用于开发轮，绑定原始 Advanced 回执、真实持久化交付、官方答题和裁判请求、实际网关请求收件及响应模型。原生 MemOS 仍从同一可见历史写入、检索和作答。原先作答无效且检索可复查的题仍在本轮重答。逐题记录复用来源，汇总分列历史和本轮请求。

24 用既有 LoCoMo 五题原生记录和真实 MemOS 模型响应做运输回放。两臂均为 **5/5**，共同有效题来自三份历史。发往回放客户端的答题与判分请求只剩 MemOS 的 10 次，Advanced 的 10 次已核验请求直接复用。回放未访问网关。篡改原始请求摘要或删除复用标记均被拒绝，前者在任何请求发出前失败。验收目录为 `$B/receipts/locomo-native-answer-reuse-iOr4jzz7`，`verification.json` SHA-256 为 `e13eade56266986347794817774ba1df53d1e38b05d962db01e7922d6fe508b9`。24 通过 85 项评估契约。[原生开发配对命令](README.md#原生-memos-对话配对)

新版 Advanced 的 LongMemEval-S 首九题原生开发快照中，Advanced **8/9**，Maasv 发布上下文在同 Qwen 重答 **9/9**，Advanced 0 胜 1 负。两侧皆有有效评分。八题有消息级标注，Advanced 完整交付 15/16 条原文；唯一独负题的一条标注原话位于组装候选第 58 名，选中此前证据后预算已耗尽。三项同候选、同预算的离线对照中，按排序截窗和证据效用组装均为 15/16。已有的预算重分配插件只截短一条已选长来源且保留原选引用，覆盖 **16/16**，九题中三题改变交付。原生重答面板包含三道全部变化题。离线回执目录为 `$B/receipts/longmem-default-quick-diagnosis-pZbiwokI`，`rebalance.json` SHA-256 为 `90c4ad23d39e4d0de2ae23d0316b8cadb2a23c533ed8bc71d7f4dbd55828a07e`，同目录的 `rebalance-native` 中，三道全部变化题使用同 Qwen、原生答题和裁判重答。Advanced **2/3**、预算重分配 **3/3**，1 胜、0 负，54.68 秒，复核六份原生答题输入及 12 次生成收件。答题原件 SHA-256 为 `cdfc30cb85c5059eba6b3f691d5ae1830ac96bd2b255f61971978b2a722e9e24`。回执落盘把 SDK 的元组选项编码为数组，首轮在评分结束后的协议复核被拒。修正 `1685b60` 以实际 JSON 指纹比较，在零新增调用下复核原件，保留原始失败日志。修正版的 85 项评估契约通过。

同一配置在前版 Advanced 的 LoCoMo 五道原生开发题上复算，五份交付逐字一致，标注原文均为 6/6。回执 `rebalance-locomo.json` SHA-256 为 `d0af07b4cbd4fc716c67848e4be5760588c62141ce67331fcb86ff619eae7ae0`。预算重分配保留为可选策略，继续检验不同历史上的答题收益。

24 扩大离线复验。LongMemEval-S 固定两臂的候选、排序和字符预算，15 份完整历史的原交付逐字复现，4 份交付变化。完整标注原话由 **27/29 到 28/29**，标注原话齐全的题由 **12/14 到 13/14**。组装 P50 由 1.45 到 3.85 毫秒。LoCoMo 的 120 题冻结开发批有 118 题可复算，交付逐题相同，完整标注原话均为 **145/173**。两项离线复算均无模型调用。`$B/receipts/manual-4uRG9VSc` 下的 `rebalance-longmem-15.json` 与 `rebalance-locomo-120.json` 分别为 `ee1aa421eb223273f8e89690994acaefea7ff3f3451a3d2e9f812ae80b9257a7` 和 `def70d5a2e984be24649fc339707490359275a34924813a6e9fdca72a1d22ed0`。

排除首轮九整份历史后，新增唯一一道交付变化题使用同一 Qwen、官方答题和原生裁判重答，两臂均为 **1/1**。独立审计核对两份答题输入及五次生成收件。运行 291.25 秒，原组装和重分配的答题请求累计准入等待分别为 73.71 和 39.68 秒。这个小样支持继续保留预算重分配为按需选项。原件为 `$B/receipts/manual-4uRG9VSc/rebalance-longmem-unseen-native/native.json`，SHA-256 为 `f14941dc718c780529a623b64bc431e105d98987eab1f5feb3e3eeddaa1230b9`。

同目录的 `archived-rank-pair-overlap.json` 从上述两项已归档的 135 份候选重建精排前缀，21,600 组打分输入中未出现完全相同的文本。该数据支持保留现有逐对打分。回执 SHA-256 为 `1a2264dbef0bbbee201cf72ab6258881b427ce23d81edd7dfef3868b9be5ae35`。


### 固定候选的交付条数复验

24 在同一 120 题开发批的前 118 题上扩大离线复验。116 个请求可逐字重建原交付，115 个请求可解析消息标注，来自 8 份历史。保持候选、排序及原字符预算，将上限由 160 提到 320 后完整标注原文 **143/171 → 156/171**，标注原文齐全的请求 **94/115 → 102/115**。116 个上下文均改变，交付字符中位数由 31,371.5 到 47,988，组装 P50 从 0.53 到 1.78 毫秒。完整离线回放 24.23 秒、零模型调用。原件为 `$B/receipts/manual-iDW0o7s4/locomo-frozen-item-count.json`，SHA-256 为 `703d56bbba0111a4dabdfba4bc6fb860c55f72d0beb533aff06ac7befa6a7393`。[原生对照及漏交原因](sota-reference.md#omnimemeval-对话)

排除前次六题重答涉及的两份历史，从五份其他公开开发历史各轮取一道交付改变的题，沿用同一 Qwen、原生答题和裁判。四对共同有效，两臂均为 **4/4**，0 胜、0 负。另有一对的 160 条臂耗尽输出长度而无可见正文，320 条臂原生判错。批次用时 495.50 秒，含共享网关排队及一次 180 秒调用超时。离线审计重建九份有效答题交换，核对 21 次生成收件。样本仍属于公开开发集，保留 Advanced 的现有上限。回执为 `$B/receipts/manual-iDW0o7s4/item-count-two-arm-native.json`，SHA-256 为 `2bb503e8d59e27a344b09ba0ac499500a7a2fe7c67d09410bc7aa59b07b748cf`。

在 LoCoMo 扩量前缀排除首轮复验涉及的完整历史后，另外两份公开开发历史有 15 道题，14 道可从冻结索引复算，一道原生答题失败。预算重分配在这 14 道题的交付逐字一致，完整标注原文为 17/22。五条漏交原文均已进入排序，实际原因是达到了条数上限，名次 170–339。LongMemEval-S 在九题发现批次之外新增的一道题，两臂均完整交付 1/1 条标注原文。回执为 `$B/receipts/rebalance-second-development-cohort-kw5IjlJr`。

`0390c80` 只将交付上限从 160 提到 320，保持候选、组装器和 48,000 字符预算。LoCoMo 的完整冻结前缀中 29/30 道可复算，标注原文由 **35/41 到 38/41**。排除首轮历史后，14 道的独立开发对比由 **17/22 到 19/22**，保留全部原引用，按题合计新增 1,015 次引用。交付条数中位数为 160→232，字符中位数为 33,226.5→47,988.5。只测离线组装，完整前缀的 P50/P95/P99 为 0.50/0.52/0.54→1.70/1.75/1.76 毫秒。已有 LongMemEval-S 十题的完整内容及引用逐一一致，覆盖维持 16/17。Persona 前版的 41 份原生共同有效回执中，41 份均有字符预算淘汰记录，0 份有条数上限淘汰记录。

`1de375a` 在可复算且交付发生变化的 14 道 LoCoMo 题中，按两份额外历史轮取六道原生重答。冻结问题顺序和摘要，选题规则不读取作答、题型或标注。 原生重答 **5/6 对 5/6**，0 胜、0 负，全部有效，两组历史。六题中一题恢复一条标注原文，双方都答对。共同错题两臂仍未完整交付标注原文。在线批次耗时 161.04 秒，独立复核 12 份入模请求和 24 次真实生成收件。答案回执 SHA-256 为 `c93ac4fcdec8c45af2217baa661fd55603ac2a1d64e14331f2ec2f00bebb921b`。现有证据支持增加原文覆盖，尚无答题收益，Advanced 保留默认条数。主回执为 `$B/receipts/dialogue-item-limit-lvwdxZn5`。LoCoMo 离线回执 SHA-256 为 `11c1fdf95eedf958ddb2cd595384d4238bd2522ac662b33457dfe4ad31184fdd`，LongMemEval-S 为 `f691909fb28d064683d1033ff5fc7887ac43d39247fcc147b48924308d483d08`。24 的 85 项评估契约通过。[复跑参数](README.md#在冻结对话候选上复验交付)

用当前 Advanced 的事实层独立选材配置替换原组装器选项，同一 LoCoMo 前缀的 29 道可复算题逐题保留交付全文和原引用，标注覆盖维持 35/41。这里比较的是冻结候选上的默认组装变更，两臂沿用原先召回与重排。回执 `locomo-current-default-facts.json` 的 SHA-256 为 `2e5bf654b91e0ccf0e29e8852c60055b7be13ca900dd13ea32c72dcc2f4a4b25`。


### 固定证据前缀后补入相邻原话

LoCoMo 30 道开发题的前缀中有 29 道可复算。基线未完整交付的六条标注原话中，五条紧邻已经入模的同会话原话。保持排序入口、48,000 字符预算和 160 条上限，分别验证三个已有 SDK 组装插件。首轮复验用过的历史整组排除后，两份额外公开开发历史有 14 道可复算题。

| 策略 | 额外开发历史的完整原话 | 新增 / 移除引用次数 | 整个可复算前缀的组装 P50 |
| --- | ---: | ---: | ---: |
| 原 Advanced | 17/22 | 0 / 0 | 0.49 ms |
| 邻句重排 | 18/22 | 245 / 245 | 8.25 ms |
| 固定前 90% 证据后补邻句 | 19/22 | 207 / 207 | 7.34 ms |
| 保护连续段的首尾 | 17/22 | 12 / 12 | 7.46 ms |

固定前缀方案在整个 LoCoMo 前缀的完整原话覆盖为 **35/41→37/41**。额外历史的交付正文中位变动为 −566.5 字符，交付条数中位数维持 160 条。按已冻结顺序在两份额外历史中轮取六道变化题，使用同一 Qwen 与原生评分，双方 **5/6**，0 胜、0 负。独立复核 12 份真实答题输入及 24 次模型响应。原件 `$B/receipts/dialogue-neighbor-ranking-kCdJd72Z/native/answers.json` SHA-256 为 `f18420202288b5e34b5c87932b5c3fa68ebef9885f150ae9d155255efc0d0005`。

对 LongMemEval-S 已冻结的十题复算，三个替代组装都维持 16/17 的完整原话覆盖。在新版 LongMemEval-S 的 14 道已落盘题中排除发现批次的九份历史，按冻结顺序轮取三个实际发生交付变化的不同历史。固定前缀方案与原 Advanced 均为 **2/3**，0 胜、0 负。独立复核六份实际答题输入和 12 次真实收件。两类任务均未观察到答题增益，继续保留原 Advanced 默认。

`f67f435` 为共享网关的原生对话重答增加按答题、裁判分开的请求统计。逐请求记录实际准入等待、HTTP 完整响应时间，以及网关实际返回的输入与输出 Token。汇总报告保留分位数、有效样本数和返回用量的次数，历史复用不计作本轮请求。原生协议为非流式，首 Token 不可测。24 的 85 项评估契约通过。


LongMemEval-S 三题均取得实际用量。答题 HTTP P50/P95/P99 从 8.46/59.96/59.96 秒变为 10.08/20.53/20.53 秒。答题侧请求输入 Token 为 44,118→44,175，输出 Token 为 8,813→3,758。裁判请求另计，原生配对墙钟 130.82 秒。每个角色每臂三个请求，尾分位等于该组最大值。这组时延只描述该轮网关请求。回执位于 `$B/receipts/longmem-neighbor-cross-task-fzTlxi8g/native/`，`answers.json` SHA-256 为 `59bc41fd2f6e5614c40f411a3bff1ab8ce23b402b7b1ab7904071c57ac474393`，独立复核记录为 `6a29e269cf7a48851ea2f1f5ae65b9aec8c18605594dcbc368547ae4c0bd1995`。

当前 Advanced `0ecccb2` 的 15 题 LongMemEval-S 开发轮也已结算。14 对有效，Advanced **13/14**、Maasv 发布上下文同 Qwen 重答 **14/14**，0 胜、1 负，差 −7.14 个百分点。另有一题 Maasv 重答用尽输出上限且正文为空。已复核 30 份上下文、29 个原生判分、581 次向量及 15 次重排收件，原件在 `$B/receipts/longmem-fact-default-quick-NpEEWTOo/run`，`longmemeval-s.native-review.json` SHA-256 为 `74980faeab34bf2b1d3f00c5c79c8ef143b315c99a2ed21eca44962756c21f77`。这轮证据来自公开开发题及发布上下文，Maasv 后端复现与正式验收继续。


### 精排预算内的后排词法候选

24 从已落盘的 LongMemEval-S 15 题与 LoCoMo 42 题前缀逐题重开实际答题上下文。LongMemEval-S 独负题漏了一条名次 58 的原话，实际原因为字符预算。LoCoMo 一道独负题四条标注原话中交付三条，漏交的一条名次 188，实际原因为条数上限。LoCoMo 两道共同错题的三个标注原话已全部入模。诊断归档在 `$B/receipts/dialogue-loss-stage-4YbyisGG/diagnostics.json`，SHA-256 为 `5faf41f8a65a2266433d938370035b185143815efe64c7de7482dc54d246f078`。

`1222353` 为交叉编码器新增可选的 `lexical_tail_slots`。候选保留最高 144 项，用可见候选上的查询词逆频率匹配选另 16 项，保持精排最多 160 项及原字符和条数预算。未参与精排的候选仍进入预算组装。该实验没有调整生成、判分或默认 Advanced。

在发现阶段之外按完整历史复算 14 道 LoCoMo 和 5 道 LongMemEval-S 开发题，19 道均改变精排候选集合，累计增加 184 个新的候选进入精排名单，新增项中无官方标注原文。按历史轮取每个面板三道实际候选变化题，在共享 alime 分别对两臂 160 条候选进行评分，完整复现六份基线交付；六道候选的交付均变化，标注原文覆盖在 LoCoMo 均为 3/5，LongMemEval-S 均为 5/6。按候选正文变化送同一 Qwen 原生重答，LoCoMo 双方 **3/3**，LongMemEval-S 双方 **2/3**，0 胜、0 负。独立复核 12 份答题输入和 24 次模型收件。85 项评估契约和 256 项 SDK/HTTP 测试通过。

原件位于 `$B/receipts/lexical-shortlist-dev-5pzc8vtM`。LoCoMo 和 LongMemEval-S 的 `*-native.json` SHA-256 分别为 `769c7085e76a29b0110a71f8cc5bf28ef917296fe9de4ca4e6f8e0fcce15bb0a` 和 `2a082b6c04f468fc9fdf6af83df2bfc21d710edc3428fe1ea66621979991122c`。保留选配能力，本轮证据不足以调整默认精排。

### 在固定精排名额中补充会话覆盖

`9d43abdd` 增加 `session_cross_encoder.rank`。固定保留初排前 144 项，余下 16 项按本次可见证据在各会话的已有席位数选择，同席位数按初排名次。整个试验沿用 160 项模型评分和 48,000 字符交付预算。分组仅使用存储中精确来源版本的会话标识，候选形成、模型请求结构和后续交付沿用原流程。[插件接入](../docs/guides/retrieval.md#交叉编码器的候选范围)

24 用固定规则复原原批次精排集合，逐题验证排序与原录制结果一致后比较两个短名单。LoCoMo 的 117 道健康题由 **148→151** 条标注进入精排，加入 4 条、换出 1 条。LongMemEval-S 的 120 道由 **215→214**，换出 1 条。标注只在短名单固定后用于统计。超时回退的 3 道 LoCoMo 题单列。两份数据均为已接触公开开发集。

在每个面板按原冻结顺序取前三道健康题，独立重开 SQLite、正文和向量索引，两臂使用真实 Conan 与 alime。原版 **6/6** 道逐字复现，选配版 **5/6** 道改变实际交付。LoCoMo 完整标注原话 **4/5→5/5**，LongMemEval-S **7/8→7/8**。LoCoMo 补回的那条原话实际由短名单之外进入精排，并按原文版本和完整范围交付。新增会话查找耗时 **4.009–6.102 毫秒**，每臂每题各一次向量编码和一次重排，SDK 与实际回环 HTTP 的同插件交付 **2/2** 一致。24 的 **406** 项 SDK／HTTP 测试和 **152** 项评估测试通过。原生答题另按同一 Qwen、思考设置和官方裁判配对派发。选配保留，统一预设保持原装配。

离线筛选 `$B/receipts/session-aware-shortlist-sorted-yh8vL4tB/summary.json` SHA-256 为 `5722b9d375b8bdfd605ee53d0c98a9fb4ed4071028c76fb1ee69ecea6cec15c1`。真实 SDK 与 HTTP 回执 `$B/receipts/session-shortlist-live-6KKv8b07/live.json` 为 `b793372e358b66cc715858321f66864f4a28b7852c52bf7da5fdd9bf93930d7f`。两份目录均保留运行脚本，六题原生配对沿用第二份目录及共享生成准入。

两项各 **3/3** 对共同有效。LoCoMo 选配 **3/3**、原版 **2/3**，**1 胜、2 平、0 负**，翻转题补回了一条完整标注原话。LongMemEval-S 两臂各 **2/3**，逐题同分。分别耗时 **73.71** 和 **242.54 秒**，包含生成准入、原生答题和裁判。离线独立复判 **12** 份原生答题请求及 **24** 次实际 Qwen 收件，结果与运行中的判分一致。`native-verified.json` SHA-256 为 `11d6023b1a07794bb216a6410a95b2bf71fbfc8a9713c1d617fbb7ac473cbb19`。保留选配，下次用独立开发历史区分泛化收益和退化。

#### 跨开发历史复验与 PersonaMem-v2 接入

继续使用同一 **144+16** 名额配置，按固定身份散列选择与前次六题小样历史不重合的一个 LoCoMo 历史和四个 LongMemEval-S 历史，保留完整历史输入。LoCoMo 选中的历史覆盖该冻结开发池的 **15/15** 道题，另有 **4** 道 LongMemEval-S 题。按原 SQLite、正文和向量索引用同一 Conan 和 alime 实际重放，**19/19** 道基线正文逐字匹配归档，候选改变 **19/19** 道入模，回环 HTTP 与 SDK **2/2** 一致。LoCoMo 的完整可定位标注仍为 **16/18**，另一个原生标注无法定位到官方可见历史。LongMemEval-S 仍为 **7/8**，保持原生题单。首次临时脚本因缺失标注终止，修正后重新调用两臂，并在标注统计前先落盘实际交付。

PersonaMem-v2 从 24 当时签发的 **27** 份公开开发回执按绑定的读取范围审计。**27** 份均有多个会话和超过 **160** 个合格候选。按固定散列挑选六个历史，不以原判分挑题。实际两臂共用原索引、Conan 和 alime，各对 160 个候选打分。基线 **6/6** 逐字复现，选配 **5/6** 改变入模。六题原生答题在原共享准入内先行派发，后续接续上面的 19 道对话题。原冻结统一预设和正式留出沿用原安排。

召回 P50／P95／P99 以毫秒计，PersonaMem-v2 为 **1,715/1,896/1,896→1,708/1,718/1,718**，LoCoMo 为 **501/741/741→527/2,011/2,011**，LongMemEval-S 为 **1,821/1,895/1,895→1,828/2,022/2,022**。新增会话选择阶段的 P95 分别为 **2.98、6.49、4.77 毫秒**。整路长尾包含向量和重排服务耗时，小样暂不足以归因。复验仍属公开开发，历史间隔离针对前次选配小样。

LoCoMo 最慢的候选请求中，排序阶段为 **1,824.5 毫秒**，其中会话选择 **5.7 毫秒**。保持同一题、索引和模型交替重放四轮，两侧实际每次均评分 160 条，评分正文 **29,354／29,360** 字符。选配版排序阶段 **304.8–306.5 毫秒**，原长尾未复现。此次已知慢题的受控复放仅用于归因。回执 `$B/receipts/session-shortlist-tail-replay-ouBwWOxJ/live.json` SHA-256 为 `d23b16a819291bfe93c8f2051860371faaf753d91b6819d54fc4684b8ef5b850`。

24 对话复验 `$B/receipts/session-shortlist-rotation-verified-F5nJMfdl/` 的 `plan.json` SHA-256 为 `a169603be79b8cf86ada628e122514c83f3ddd099e77bd9d99d7d7f59d706029`，`live.json` 为 `4c5aae904f8d8e8726332ac5dd91efa12c514f023d2c91a4337ac54a798c101a`。PersonaMem-v2 `$B/receipts/persona-session-shortlist-ready-UNuxB4ab/` 的两份摘要分别为 `d78812b9a4b5b37e775b5667e4d5f85b53dec72e8f8d14c3c1571a3989bedd83` 和 `0ee72d8906d55696e95912c019aa1b15edf08f86a569d81e7d05f7ec6923511d`。各目录包含对应复放、评分脚本和原生回执。

PersonaMem-v2 原生配对 **6/6** 共同有效，原版与选配各 **3/6**，逐题判分一致。与同环境原生 MemOS OSS 的三侧共同有效数为 **5**，原版与选配各 **2/5**，MemOS OSS **3/5**。另一道原 MemOS 对照未通过共享环境收件核验，该题仅计入两臂统计。独立回放 **12** 次原生答题和确定性评分，复判文件 `native-proof.json` SHA-256 为 `3354f404c1fbd1019b02aab22f5c83fb5e9274fb26aa626bf3ce302039392750`。接续的对话原生配对已复算。LoCoMo **15/15** 对有效，两臂均 **13/15**，15 题逐题持平。LongMemEval-S **4/4** 对有效，两臂均 **4/4**。共独立核验 **38** 次原生答题交换，未复现此前 LoCoMo 的三题增益。预设维持原策略，轮选保留为选配。上述对话目录 `native-verified.json` 的 SHA-256 为 `13443b05ccc694f61eebdb9333c05292bf9e80f3b851099638f7443d9048d880`。

### 同一字符预算下限制单个发言者的原文

24 逐字重建当前 Advanced 的 41 份 LongMemEval-S 开发请求和证据引用。官方可定位原话共 76 条，其中 67 条完整交付，9 条均已进入组装候选且因字符预算落选。单条重分配使 6 题的入模上下文改变，同时缩短至多四条长来源使 9 题改变，两种候选的原话覆盖均为 67/76。多条重分配使用 `7119268` 的 `max_sources = 4`，组装 P50 从约 1.59 毫秒升至 6.11 毫秒。两组均为离线消融。

两道独负题分别有 57,681 和 49,574 个字符来自历史助手原文。其余预算承载可用于判断的用户自述、派生事实和格式开销。用原召回、原排序和总预算验证发言者独立正文预算，只限制归档中明确标记为 `assistant` 的来源。

```toml
[bindings.composer.options]
source_speaker_budget_percent = { assistant = 50 }
```

`7db919a` 在原 Advanced 的 `budget.compose` 中提供这一选项。角色取自来源元数据，预算根据实际请求字符上限计算。候选改变 39/41 份实际交付，原话由 **67/76 到 72/76**，四题补回 5 条原话，原话齐全的题由 **36/41 到 39/41**。组装 P50/P95/P99 从 **1.74/3.68/4.22** 到 **1.18/1.88/2.06 毫秒**，均为仅组装的离线测量。同一配置在已归档的 LoCoMo 120 次尝试上有 118 份可逐字复算，118 份交付和引用全部一致，原话覆盖维持 145/173。两轮离线回放均未调用模型。

24 回执目录为 `$B/receipts/source-speaker-budget-OK8N3a8U`。用冻结装配的 `26cd1c8` 检出和该目录 `archive/` 中的组装补丁重放，工厂及历史配置指纹保持可核验。复用[冻结对话配对入口](README.md#在冻结对话候选上复验交付)，传入 `speaker.toml`，对 LongMemEval-S 使用 `--prefix 41`。另以 `--answer-native --native-count 5` 在共享网关重答，按完整历史轮取实际入模已改变的请求，抽样不读取正确答案和判分。原组装和候选均为 **4/5**，0 胜、0 负。答错的一题在候选交付了全部标注原话后仍答错。这轮用时 197.96 秒，答题请求的 HTTP P50 为 18.80 秒对 20.59 秒，P95 为 26.39 秒对 23.04 秒，各侧 5 次。独立重算核对 10 份实际输入和 20 次生成收件。原件 `longmem-native.json` SHA-256 为 `a4e60372bf430afa93280bffc053dc5574588c0012c4b146e9484c3576603afa`，独立复核见同目录的 `longmem-native-audit.log`。发言者预算保留为可选。24 的 256 项 SDK/HTTP 测试通过、4 项跳过，93 项评估契约和修改文件的 Ruff 通过。

| 24 回执 | SHA-256 |
| --- | --- |
| `longmem-expanded-failure-audit-Es0w1lGx/coverage.json` | `1ca29ff04fb13edc26eb69ca1b33808b835e640f063b15132a8833101e6e07ee` |
| `multi-rebalance-OPiWos8O/multiple.json` | `cb96ceced3e516fe7a0051f80093ebc98b4e455f8dbd5c848653dbe73eafa651` |
| `source-speaker-budget-OK8N3a8U/longmem.json` | `c79322549516b751153203aef28d68e9b8a269684f3e9edc29c48904c1d7526a` |
| `source-speaker-budget-OK8N3a8U/locomo.json` | `ff89a63a2f675b893b71ae6ecbf0ee9998e95fb371cd4acc61533d81b798279f` |

### 并发追加时的索引等待边界

`800dbcd` 将 `observe(wait_for=INDEXED)` 的同步边界限定在本次原始写入及其派生提交的最后一个序号。显式 `sync_index()` 仍追平当前变更。24 用实际 Recommended SDK 和每次请求固定等待 40 毫秒的嵌入替身复算两种实现。先写入一条需等待索引的来源，首轮索引读取后再并发提交 64 条 `ACCEPTED` 来源。

| 实现 | 单次写入的等待中位数，5 次 | 返回时已索引的后到来源 |
| --- | ---: | ---: |
| 改动前 | 148.55 毫秒 | 64/64 |
| `800dbcd` | 62.92 毫秒 | 0/64 |

两边均在返回前完成本次索引，后到的 64 条均可直接读取，随后显式同步可完整索引。这是受控场景的中位数。实际网关负载下的尾延迟和端到端响应仍待复测。

24 的目录为 `$B/receipts/index-write-watermark-BikLqJyT`，内含 `burst_replay.py` 和两边的代码检出。原结果 `checkout.json` 的 SHA-256 为 `a0b4e3148e8fefbe5c69a11a47866e5fbe396ef1fa3d0b3855a0dd73a1b8b6cc`，改动后 `fixed.json` 为 `fea155f393b981389c834719ba0fffb6cd04f570aee9ac31ce9cabbf484506c5`。

### 画像形成的输出截断恢复

PersonaMem-v2 冻结配置 `a52c0e8` 的第 89 份开发历史有 211 条可见来源。两次冻结运行均在相同摘要的画像形成请求上报 `TruncatedJSONError`。24 用当前 `1705567`、相同可见历史和 Qwen 网关单独复验，除常规 SDK 版本变化外，在 `ProfileConfig` 设置 `truncation_split_depth = 2`。按实际收件摘要逐一重建 16 个不同的形成请求，确认 10 条发言拆成两个 5 条组，其中一组再拆成 2 条和 3 条。另有一次传输重试，共 17 次形成请求。

新版形成 17 条带精确原文引用的画像，随后原生答对。原先已核验的 MemOS OSS 同题也答对。候选侧写入阶段含形成及索引共 251.63 秒，在线召回 1.82 秒。该单题衡量形成成功与可追溯性，旧版冻结批次中的失效项独立保留。暂将拆分保留为可选项，尤其关注请求同步等待形成时的尾部耗时。

另在隔离的 `a52c0e8` 检出只移入画像拆分补丁，沿用冻结提示词。对原始 10 条输入按收件摘要匹配并重放已记录的截断状态，只将拆出的两个 5 条子组发给同一 Qwen，各使用原 2,048 Token 上限。两个子请求均完整返回，共形成三条可追溯画像。本次只重放形成阶段，没有重答或变更冻结计分。脚本 `verify-frozen.py` 的结果 `archived-length-live-split.json` 的 SHA-256 为 `8de2a3e9dc8c0693e5c5049200692fe0ad70ab206ea583c0f454abb2efceb15c`。

24 的 `$B/receipts/profile-output-split-pCZBFQT6` 包含原生重答脚本 `profile_split_probe.py` 和离线摘要复算 `verify-current.py`。回执 `real-replay/paired.json` 的 SHA-256 为 `aca34e5755655546624e61f0a55df030628781c7126c2904702a61335e270dcf`，`current-assembly-replay.json` 为 `4a23202fb4901acc5d6502e990cc2c8177f585f84dfc32ec9193dc69847ad720`。24 上 SDK 和 HTTP 258 项通过、4 项跳过，94 项评估契约及修改文件的 Ruff 通过。

### 长来源的并行事实形成

Travel 完整组合的七人组 96 在第二次写入遇到原生 MemoryClient 的 300 秒读取超时。24 的 `$B/receipts/manual-Bl1X5O8E/run` 保留首次召回、已经写入的 **152,254** 字符来源及当时处理器偏移。该来源已保存，事实处理器和向量索引仍停在本次变更之前。两臂没有共同有效配对，Hy-Memory 的完整计划在 `travel-native-logs/hy-memory/`。已独立复核该对照的七人原生判分，SPS、PS、SR 均为 0，核对 210 次 Agent 生成、8 次记忆生成及全部写入和召回次序。对照臂单列在 `$B/receipts/travel-hy-surviving-control-DRk4J287/recovered-control.json`，SHA-256 为 `605e7ade0cbe04bc9a5296c72a3154a28752af9e2e30a6a642b0a684956126e5`。

`2389148` 增加 `ModelFactConfig.max_parallel_windows`。默认串行，显式开启后仍对每个子请求复核来源并保留原文顺序的首条去重引用。24 以该来源、1,600 字符窗口及固定 40 毫秒模型替身执行同一 SDK 形成阶段。两侧各三次，各发送 **97** 次请求，输入摘要多重集合一致。串行的中位数为 **4.02 秒**，并发四窗为 **1.10 秒**。这是受控形成耗时。真实 Qwen 四窗并行的同源单层回放用时 **537.33 秒**，112 次调用尝试中 111 次核验返回，产生 247 条记录。未测真实串行耗时。该路径仍超过 Travel 的 300 秒客户端期限。回执 `live-fact-window.json` SHA-256 为 `674f7e00b84a130629b3b407919f97399dac183da35e016208ae5b19df07a0e7`。

原件目录为 24 的 `$B/receipts/fact-window-parallel-av3fzWGt`。`stub-1.json` SHA-256 为 `04ab1fd1279be3070033c3d189c1777b9d6bdbf7a1ffddce3aef509a1bffba25`，`stub-4.json` 为 `c60cb91ec0af0b6dd09f78e22cbe416ca406131cf8722be44188f5abbc69dd5c`。测试验证先完成的后窗也不能覆盖原文靠前的引文。24 上带服务依赖的 SDK 和 HTTP 共 263 项通过，94 项评估契约及修改文件的 Ruff 通过。

同一来源以 `WaitFor.ACCEPTED` 写入 SQLite，从 SDK 直接读取可逐字还原。禁用后台模型和向量调用后，两次词面检索各找到一条全文候选，均因超出 48,000 字符预算而落选。无词面命中的第三个查询无候选。只开启现有 `excerpt_fallback.compose` 时，两个命中各交付一个含查询词的 1,600 字符原文区间，逐字与相同版本及区间一致。无词面命中、空授权及显式空引用名单均返回空。该回放记录的两次召回为 28.43 和 28.45 毫秒，样本不足以估计尾延迟。原件为同目录的 `accepted-source-excerpt-fallback.json`，SHA-256 为 `293fa75e2880557f4e23713fca260227604c60c72e5461e41ac11c2aae1013c2`。已有词法通道 `span_chars = 1600` 的对照也交付 2/2 条精确片段，SHA-256 为 `705fb943d9f52c22369078d72574ce4f00c482686691095928b488e233ddf689`。摘录回退保留已有交付，适合与不等待形成的写入继续配对。两项证据均来自单来源回放，尚待真实任务验证。

同一配置还经 24 上的真实回环 HTTP 验证。以 `accepted` 提交这一版本用时约 93 毫秒，词法命中交付 `[1600, 3200)` 的 1,600 字符原文。另一授权租户和显式空引用名单均得到空结果。写入撤回版本后，原租户的同一查询也立即返回空。模型和 embedding 调用均为 0。回执 `accepted-source-http.json` SHA-256 为 `dc39983a473eb7836adacef79587a65af9901279a673dfaa00d4acf8dbd7d032`。

### 60,000 字符前缀的用户原话漏交复验

同一冻结开发轮最终尝试 120 题，119 对共同有效。Advanced **105/119**，Maasv 发布上下文同 Qwen 重答 **109/119**，3 胜、7 负、109 平，差 −3.36 个百分点。另有一题对照答题失败。冻结原件为 24 的 `$B/receipts/longmem-advanced-shared-devpool-yDGVm8N4/run`，`longmemeval-s.json` 与 `longmemeval-s.native-review.json` 的 SHA-256 分别为 `bf6b2ef0964827751ebbbf54cbafc352ebc106fd19126b80beab6081977b12f4`、`9426cba664fa348c4a4926e76b795b606457454d970d82ff025acea7c3600e67`。独立复核 240 份上下文、239 个判分、4,653 次 embedding 及 120 次重排收件。当前比较覆盖相同模型的答题和裁判，Maasv 原生写入、索引与实时召回仍待验证。

24 从 `26cd1c8` 在跑的 LongMemEval-S 冻结开发轮取首批已落盘的 111 题，保持同一题单、排名、60,000 字符和 160 条预算。110 对共同有效，Advanced **97/110**，Maasv 发布上下文同 Qwen 重答 **100/110**，3 胜、6 负，差 −2.73 个百分点，另有一个对照空答。按 SQLite 正文和原文坐标重开的六道独负中，四道漏交八条标注用户原话，八条均在组装候选中，名次 58 至 312，实际被字符预算淘汰。另两道更新题的新旧原文都已交付。一道答复把旧的个人最佳成绩当成当前值；另一道对新位置是否已实现有歧义，仍沿用官方结算。

在全部 111 份持久化历史上只启用既有的 `source_speaker_budget_percent = { assistant = 50 }`。基线实际交付逐字复现。两臂完整标注原话为 **188/202 → 198/202**，标注齐全的问题为 **99/109 → 107/109**，107 份入模上下文变化。实际入模字符中位数为 59,986 对 59,985，离线组装 P50 为 1.54 对 1.04 毫秒。本轮未扩大可用字符或条数。

原生重答排除此前的 41 份开发前缀和本轮逐题诊断涉及的整份历史，从余下历史按同一顺序取两道覆盖增加及三道覆盖持平但交付改变的题。两侧 **5/5**，0 胜、0 负，全部有效。10 份答题请求和 20 次正常生成均重新核对。答题基线出现一次超时后复试成功，完整重答和评分约 299 秒。样本是独立于本次定位的公开开发历史；尚无任务得分改善，发言者预算保留选配，Advanced 默认沿用原组装。

读取诊断 `$B/receipts/longmem-error-prefix-QeFSSgbk/diagnostics.json` 的 SHA-256 为 `07c45530e50fc795c043bfa6ee71d4bdd3dc729a625450f4d6eabb6ce8a00209`。复算在 `$B/receipts/longmem-speaker-prefix-plwcuvpO`，其中 `coverage.json`、`speaker-native.json`、`speaker-native-review.json` 的 SHA-256 分别为 `719bec7cd56d234a0888576343e3159340c923ca43bac9121b273511ad7ee579`、`c7789f27f983dacedae468e20cf5f73f77c8c2a00c30bc5612b2dc5e52568ddf`、`0297a2e349c193eaa6cbe231200d9c0249dfd633091530eef521de542752fd46`。从原组合 `26cd1c8` 的检出覆盖同版组装补丁，按[冻结回放入口](README.md#在冻结对话候选上复验交付)传 `speaker.toml`。`native_strata.py` 保存取样和同协议答题复算。

24 的扩大开发复验在 `$B/receipts/longmem-speaker-expanded-7t75RvEC` 完成。预先排除前缀、逐题定位和五题重答使用的 54 份历史；选题只读取公开开发题的顺序及已核验的上下文变化。该运行基于 `26cd1c8` 加入 `f36d265` 和 `7db919a` 的组装变更，保留原共享工厂摘要。第一次启动使用原提交时，组装器没有该配置项。补入组装变更后，预检逐字复现三份原始基线上下文，`preflight.json` 的 SHA-256 为 `d4a8b645a0756d3ad03ad8e92551d5332791b0e23ecb1722b14d8e01163b574f`。

全 120 题离线复现基线，共有 116 份上下文变化，完整标注原话 **200 → 214** 条。剩余历史中有 64 份发生变化，其中 2 份的标注覆盖增加。按历史顺序抽取的 20 题中，两臂均 **20/20**，0 胜、0 负、20 平、0 无效，每臂均完整交付这 20 题的 **30/30** 条原话。原生重答和判分耗时 **469.20 秒**，80 次生成成功，另有一次 180 秒超时并重试。已用只读重放独立核对。此轮比较的是上下文有变化且标注覆盖原已齐全的题。发言者预算继续提供显式选配。

同目录 `answers.json`、`coverage.json` 和 `independent-review.json` 的 SHA-256 依次为 `1a2faf385394d1db4d2782534ea32aa49df1f6749108dab13351d4ef252cc9b5`、`6ceedc6d3b781053ab0551f91f9ec5b5957e9f5ce7e64ac3d72495ff61b7c8e3` 和 `4ce9b949e1db7bedd92b0a0d243eae3141586ef72f67173f6f827511d6be3ae1`。


#### 发言者预算在 PersonaMem-v2 的同预算复验

24 重开 `83aa9be` 同一冻结配置的两份公开 32K 历史和六道题。逐字匹配定位 **18/18** 条标注原话，全部已进入组装候选。冻结 Advanced 完整交付 **7/18** 条，其余 **11** 条因总字符预算落选。两道原生 MemOS OSS 独胜题来自同一份历史，合计 **1/8** 条完整交付，落选的七条组装排名为 **87–245**。标注仅用于事后核对。

复用 LongMemEval-S 已验证的 `source_speaker_budget_percent = { assistant = 50 }`。冻结原候选、顺序、**48,000 字符**和 **160 条**上限，原组装 **6/6** 逐字复现。六份上下文都有变化。完整标注原话由 **7/18** 增至 **9/18**，其中用户原话 **2→7** 条、助手原话 **5→2** 条。两道竞品独胜题合计 **1/8→2/8** 条。

两臂以同一 Qwen 和原生 Persona 提示重答，独立复算 **12/12** 次模型收件及判分。**6/6** 对有效，原组装 **2/6**，发言者上限 **2/6**，双方逐题一致，重答墙钟 **7.30 秒**。冻结轮的原生 MemOS OSS 为 **4/6**，差距仍为 **−33.33 个百分点**。离线组装 P95 **0.66→0.30 毫秒**，非流式答题 HTTP P95 **0.85→0.74 秒**。本轮未重新运行召回或测首 Token。发言者上限继续选配。

补跑同题 BM25 和完整历史参照，均为 **2/6**，再核验 **12/12** 次模型响应及原生判分，用时 **12.47 秒**。同预算 BM25 召回 P95 **31.14 毫秒**，与冻结 Advanced 各胜 1 题、4 平。完整历史逐字交付每条可见消息，最多 **163,863 字符**，单列为放宽预算的诊断。六题判分均与 Advanced 一致，包括两道 MemOS OSS 独胜题。下一轮优先隔离对模型有帮助的语义表示与适用条件，对更多原话的交付收益单独计量。

目录为 24 上的 `$B/receipts/persona-option-relevance-BnRU6128`。可在该机用 `bash "$D/speaker.sh" "$D" prepare` 复现冻结组装，`speaker-review.py` 从只读原件复算原生答案，`bash "$D/foundation.sh" "$D" verify` 复算基础参照。保留 `evidence-coverage.json`、`speaker-replay.json` 和 `native-independent.json`，分别登记阶段诊断、实际交付和答题。复核摘要 `speaker-review.json` 与 `baseline-review.json` 的 SHA-256 分别为 `4ff6445a02e371cdc7fac568e1551e673b83e50d7466119d917915869ed73462`、`3552253f42d727dd9a03843b2374257202d4727c98b2bf4c802aa24accc02442`。


#### 冻结 Persona 原话的形成出处

24 只读重开同一批两份公开历史的 SQLite，核对原始版本、派生来源、组装排名及实际入模。两份历史共有 **452** 条原始发言，形成 **29** 条事实，全部是用户画像。六题的 **18** 次标注发言中，用户、助手各 **9** 次，只有 **1** 次用户原话对应已形成事实。这条事实进入组装并最终交付。原生 MemOS OSS 独胜的两题涉及 **8** 次标注发言，其中 **4** 次是用户发言，**0** 次对应派生事实。无新模型调用。该检查只证明来源链和各阶段可见范围。标注属于离线归因，未交给形成或召回。

原件为 `$B/receipts/persona-formation-coverage-z0ZquH04/profile-lineage.json`，SHA-256 为 `0cc21879056ec1b956900c3e3b81b042930794b13d38d65e425a3e58f9b54cda`。同目录 `trace.py` 从冻结回执和只读数据库重建该检查。

从两道原生 MemOS OSS 独胜题的实际入模提取六个用于归因的关键词锚点。五个锚点能定位到原始历史，**5/5** 已出现在冻结 Advanced 的实际入模正文，最靠前的对应原话组装排名为 **2、3、5、5、15**。另一词组无法逐字定位，只保留表述差异；这不能判断竞品记忆是否有来源依据。由于存在入模的相关证据，单凭标注发言未形成或落选无法解释两道失分。记录在同目录 `native-topic-alignment.json`，SHA-256 为 `2aefb6bbd06616319c6bac749adec9e1d1e92a2bc45055ffe7bcdbfcbc35a749`。

##### 从完整可见历史形成有出处的摘要

以正式 `BestMemory.advanced(..., summary=...)` 后台构造器和已持久化的两份公开开发历史运行。摘要阶段只读取有序原始版本，不接收题面、选项或标注。三臂分别使用原冻结交付、为摘要让出预算的相同原话，以及摘要加上这批相同原话，后两臂保持原话内容与相对顺序一致。总体预算沿用 **48,000 字符、160 条**。首批复试后仍超过单节点长度上限，保留已发布的 **6** 个节点和失败回执。另冻一轮，将摘要交付限制为 **24,000 字符、24 条**。最终留出保持封存。

第一份历史耗时 **275.78 秒**，核验 **44/44** 次 Qwen 形成响应，交付 **4** 条摘要。第二份历史最后一次合并所需的最小输入为 **17,861 字符**，超过初始 **16,000** 字符上限。备份原件后重开数据库，未调用模型即重现同一个停点，恢复 **3** 个有序版本。在 **48,000** 字符后台输入上限下从这些版本继续，新增 **2/2** 个已核验响应及 **26.50 秒**恢复耗时，交付 **2** 条摘要。摘要共覆盖 **452/452** 个精确原始版本。两份库的撤回副本分别去除一条依赖摘要，其余 3 条和 1 条照常读取，未调用模型。

**6/6** 道原生题全部有效。原交付、固定原话、固定原话加摘要均为 **2/6**，逐题同分。归档原生 MemOS OSS 为 **4/6**，差 **−33.33 个百分点**。核验 **18/18** 次原生答题交换。三臂的非流式答题 HTTP P95 为 **0.525／0.462／0.729 秒**。本轮在固定召回原件上隔离交付表示，未重跑线上召回。摘要继续选配，Advanced 默认沿用现有装配。

原件在同目录 `aggregate-budget/`。保留原冻结清单 `tree-plan.json`（SHA-256 `4bd842e499b4805e8400f56cb7256d433e3b3a82e422063765dae4eb08af5ab9`）和第一次形成失败回执。`input-recovery/tree-independent.json`、`input-recovery/descriptive-full.json`、`input-recovery/withdrawal-review.json` 的 SHA-256 依次为 `05b480a8d3d9927985b1b3d01ad38a75386005cc8c6ac0337b5e9225fbdce60f`、`03c0b28a200be121a8414c2b62d0affae3e0364c5f97e13d7763986cf9538d01`、`e7cd80a54d1bdadeb4931ebdc12eed4e5c1f705d065f2ccdfc1fa6f02b79ecc7`。从该目录用 `bash "$D/overview.sh" "$D" verify` 重建全部原生交付并复算评分。


##### 在同一组原话后交付独立短记忆

`6182183` 为 `batch.model.review` 接入可选的 `truncation_split_depth`，复用语义事件的消息边界拆分、外发前版本复核和原子消费提交。24 上 **338** 项 SDK 与 HTTP 测试通过。新增回归经正常插件装配验证子批失败时不发布半批，重试后可以完整回读两个精确引文区间，再运行时无重复发布。[配置方式](../docs/guides/formation.md#从编号原文段形成语义事件)

仍在这两份公开开发历史的 **452** 条原始发言上盲形成，不向 Reviewer 提供问题、选项和标注。SDK 发布 **134** 条普通笔记和 **32** 条使用限制，核验 **55/55** 次后台模型响应，其中 **5** 次触及输出上限后在完整发言边界拆分并继续。两份历史后台形成耗时 **192.65／132.22 秒**，含共享准入。

每道题的三臂共用一次 SDK 使用限制检查。分别使用合规的完整归档交付、腾出笔记预算后的相同原话，以及同一组原话加短记忆。只交付所有出处都已在这组原话中完整出现、且通过本次使用限制检查的笔记。每题给笔记预留最多 **4,096 字符、8 条**，继续遵守总量 **48,000 字符、160 条**。全轮有 **68** 次同源候选机会，最终交付 **7** 次，影响 **4/6** 道题。两道竞品独胜题的五个已定位相关词组中，只有一个的对应来源版本形成普通笔记，该笔记未入模。词组和判分均用于事后归因。

原生重答 **6/6** 题有效，三臂均为 **2/6**，逐题同分。核验 **10** 次新模型作答，另 **8** 次按逐题相同入模正文复用对应响应。归档原生 MemOS OSS **4/6**，相差 **−33.33 个百分点**。共 **21** 次资格判定，批量回读与资格判定 P50/P95/P99 为 **2.47／3.33／3.33 秒**。本次按归档候选做交付对照，未重跑原生检索或测首 Token。批量形成的截断恢复保留选配，短记忆交付未进入 Advanced 默认。

原件在 24 的 `$B/receipts/standalone-evidence-notes-AiMddGJn/`。冻结 `frozen-notes.json` SHA-256 为 `202400495170df1123b90dc8a52b4523684198a9ded105e3a00b2e8aafe9fe96`，原生复算 `independent-summary.json` 为 `45a5fe063100d7760116a23ad428341f7ae267a2f286f34a490ab13e3cd61141`。逐字回读及出处复核 `note-lineage-verified.json` 为 `58caf95d0d275975624667657b963499e94f937896bfde0d4c7b6a7fdc6c5951`。


#### 只收窄长助手原文

24 在同一份冻结公开开发归档中分别核对原生 MemOS OSS 和 Maasv 发布上下文同模型重答。原生 MemOS OSS 的 30 份历史有 **29** 对共同有效，Advanced 和 MemOS OSS 均 **24/29**，各胜 2 题。Advanced 的两道独负中，一道完整交付了两条用户原话但答复选择了旧值，另一道的五条用户原话都进入了组装排名、因字符预算落选。

在 Maasv 公开上下文配对的 **119** 个有效样本中，Advanced **105/119**，Maasv 同 Qwen 重答 **109/119**。Maasv 独胜的七题中，Advanced 完整交付 **11/22** 条标注原话。漏掉的 **11** 条均为用户发言，均因字符预算落选。SQLite 版本关系显示，其中 **10/11** 条已形成派生证据并进入同一组装候选，没有一条派生证据实际入模。全 120 题的 **18** 条漏交原话中，有 **15** 条的派生证据也已进入组装候选。该检查只验证原文和派生依据的来源关系。

保持已归档的候选和顺序、60,000 字符预算及 160 条上限。只对发言人为 `assistant`、长度至少 1,200 字符并有词面命中的完整消息，交付至多 800 字符的原文窗口。用户消息继续使用完整原文，实际入选仍由原预算组装器负责。120 份基线上下文逐字复现，`c95b167` 的 SDK 具名配置也逐字复现验收前冻结的候选请求。

| 120 份冻结历史 | 原交付 | 只收窄长助手来源 |
| --- | ---: | ---: |
| 完整标注用户原话 | 182/200 | 190/200 |
| 完整标注助手原话 | 18/18 | 8/18 |
| 全部标注原话 | 200/218 | 198/218 |
| 本地组装 P50 / P95 / P99，毫秒 | 1.88 / 2.13 / 3.46 | 59.72 / 74.09 / 136.18 |

原生重答固定两道原生 MemOS OSS 独胜题、另外两道补回用户原话的公开诊断题，以及按固定摘要轮换的两份公开历史。诊断题用于定位机制。两侧共用原生题面、Qwen 生成与裁判参数及共享准入。**6/6** 对有效，原交付 **2/6**，候选 **4/6**，2 胜、0 负。两道翻转都补回了用户原话。原生 MemOS 独胜的两题在本轮两臂仍均失分，轮换两题两臂均答对。原生竞品使用已有的同环境 29 对回执，Maasv 继续按公开上下文重答单列。本次核验 12 份答题交换与 24 次模型响应，答题和判分用时 142.06 秒。非流式答题 HTTP P50/P95/P99 分别为 **17.93/46.37/46.37 秒**和 **20.80/31.96/31.96 秒**。首 Token 与实际线上召回未测。

同一套 SDK 配置换到 LoCoMo 八份公开开发历史。**118/120** 道可复现题交付逐字一致，标注原话保持 **145/173**，没有触发新的原生重答。其余两题沿用原回执的异常分母。24 的 **315** 项 SDK 与真实回环 HTTP 测试通过。由于助手完整原话有损失、同环境独负没有改善，保持 Advanced 默认，按业务输入显式启用。[接入代码和 TOML](../docs/guides/retrieval.md#在分配预算前收窄已排序的长来源)

24 原件位于 `$B/receipts/longmem-native-losses-8L6lS7zH/`。`formed-lineage.json` SHA-256 为 `18f200e43dffd19e97ca78a439c169ee8df3ec9c96d28732d248380bcbccb05e`，`role-crosswalk.json` 为 `ed2fdffd97916de58371ac5d39602b8084a1dd12b461d99896b1753677e63c1d`，`production-longmem.json` 为 `33ded806703910401117ea77e0bbb6be5ff70e232ff5f388a7a9162559849278`，`production-locomo.json` 为 `67ceb287c3ae94db7d94b99814ad9f5e297854dd4b957513e8b804c1384d9abc`，`native-review.json` 为 `8761a10754389e46855bb5d7a68c4ab869aea36e072832291555d78af1d71c41`。新代码与冻结旧配置的回放由同目录 `sdk-parity.py` 和 `source-speakers.toml` 重建。初次原生入口缺少官方依赖，在未发出模型请求时退出。切换至 24 的原生 Omni 解释器后沿用同一答题计划。


#### 保留事实原话时回收重复来源的预算

24 在同一 120 份 LongMemEval-S 公开开发历史上复现原交付。只考虑同时入选的原始消息与单一来源事实，要求派生事实中的整段引语逐字等于这个精确来源、发言人一致、没有独立业务生效区间。候选保留原事实全文、原始消息的发言人和时间、至多 160 字符的原文前缀及两项原先的相对位置。回填臂沿旧候选顺序，在原有 60,000 字符、160 条预算内追加能完整放入的原始来源。选材不读取题型、参考答案或裁判结论。这里只是冻结回放，生产原文和事实均不改写。

**107/120** 份交付改变。独立开库重建这 107 份完整新请求，共收窄 **490** 条满足条件的来源，省出 **128,550** 字符，每请求中位数 **930** 字符，回填 **351** 条完整来源。在 218 条标注中，完整文字可在入模内容里定位的由 **200 到 201**。其中 **51** 条从完整原始消息交付转成原始消息前缀加同源事实全文。完整原始消息的指标由 200 降至 150，两种口径分别报告。新增完整文字仅出现在一道原先已答对的题。重放组装 P50/P95/P99 为 **1.86/2.15/2.67 → 4.61/6.73/8.12 毫秒**。

同一四道公开题的三臂原生重答全部共同有效。完整原交付、只压缩重复原话、压缩后回填均 **3/4**，逐题同分。已复核 **12** 个答题交换及 **24** 次生成收件。原生交互含评分耗时 **93.54 秒**，答题 HTTP P50 分别为 **11.50、12.90、10.60 秒**。本轮保持相同历史和预算，没有在线 SDK 召回、首 Token 或正式留出的观测。同一规则用于 LoCoMo 八份公开历史，**118/120** 道可复现题逐字保持原交付。当前没有发现答题收益，保留现行 Advanced。

24 原件在 `$B/receipts/longmem-retain-facts-sRU25a2w/`。`coverage.json` SHA-256 为 `e628a27320bad5ed8a455f56911d92ffefec9ac7da167ae5f767078735169cc4`，`projection-audit.json` 为 `a7f03fb907d2f2224a9abd458869258b517a4d5b32f6cd26e2e7a8499f06d996`，`native-review.json` 为 `47ffcf30f81b174f2394ad94e0e4662ae6f3206b1ba723bdf75f7d553bc64ce0`，`locomo/coverage.json` 为 `02cc2dd6e332a478acde4fc43f9415af5fecb3c538d615c773af80f1343ee8a4`。同目录保留原生重答、投影和文字核对脚本。

#### 用派生出处提高原话排序

在同一批 LongMemEval-S 冻结候选中，单独将既有 `source_projection.compose` 接在原预算组装器前，设置 `k = 60`、`retain_derived = true`。原话使用原名次和最靠前的直接派生证据名次合成排序分，只在原话位置之间换序，派生候选保留各自位置。继续使用同样的候选、版本、上游排序和 60,000 字符、160 条预算，不调用形成或重排模型。[SDK 配置](../docs/guides/retrieval.md#具名配置)

原组装 **120/120** 题逐字复现，切换插件后 120 题的上下文有变化。完整标注原话 **200/218 → 215/218**，原先覆盖的完整文字均保留，有标注且全部覆盖的题 **106/118 → 115/118**。在同一个原生 MemOS OSS 独胜题中恢复全部五条漏掉的标注原话。LoCoMo 八份公开开发历史中，**118/120** 道可复现题交付逐字一致，覆盖保持 **145/173**，其余两题沿用历史回执的异常分母。LongMemEval-S 离线组装 P50/P95/P99 为 **1.86/2.13/2.57 → 3.55/4.05/5.34 毫秒**。

| 公开开发探针 | 原交付 | 来源投影 | 胜 / 负 |
| --- | ---: | ---: | ---: |
| 原生 MemOS OSS 独胜诊断 | 0/2 | 1/2 | 1 / 0 |
| 原先失分且补回完整原话的诊断 | 0/2 | 1/2 | 1 / 0 |
| 轮换历史 | 2/2 | 2/2 | 0 / 0 |
| 合计 | **2/6** | **4/6** | **2 / 0** |

两道翻转均恢复了完整标注原话，包括上述补回五条原话的题。每题来自不同历史，固定题面、预算、Qwen 27B 与原生裁判，共同有效 **6/6**，复核 **12** 个答题交换与 **26** 次模型响应，含原交付侧两次答题重试。跑批 **196.73 秒**。两侧答题 HTTP P50/P95/P99 为 **23.09/66.70/66.70 秒**（8 次）和 **13.11/23.70/23.70 秒**（6 次），分母和生成长度不同，首 Token 及实际线上召回未测。六题的历史级配对差的 bootstrap 95% 区间为 **0.0 到 66.7 个百分点**。现有原生 MemOS 同环境回执保持 Advanced **24/29** 对 MemOS OSS **24/29**。本轮包含按缺失证据挑选的开发诊断，保留选配与现行 Advanced，扩大冻结配对并核验跨任务贡献后再决定是否晋升。

24 回执在 `$B/receipts/longmem-retain-facts-sRU25a2w/source-projection/`。`source-projection.toml`、`replay.py`、`literal-check.py` 和 `native.py` 保留重建配置与核验步骤。`coverage.json` SHA-256 为 `3ef252c8f9093f30a48235dd9fe7a24b006c9553d219d40ccd1cb1a70ac9f8f7`，`literal-check.json` 为 `7cde63bfc08f5e48026d81d879074210b94a8cba0a12a757799787c6bcf9f794`，`native-review.json` 为 `d9759eb65b01be9a54dc20fdb60d342e96fdcafc02b29d0676379e2697245643`，`locomo.json` 为 `557594b7b50069ed4ba69f6bda25f867cc71d89b97fac5a4342f96e71702466e`。复算原生回执得到相同摘要。

##### 轮换历史与跨任务复验

**LongMemEval-S。** 冻结同一份 `source_projection.toml`，排除前 30 道原生对照题及前几轮专项探针用过的历史。余下 80 份已接触的公开开发历史按基线上下文长度分四组，各用固定摘要取 5 道。20 道题各来自不同历史，选题未读取原答、判分或标注。保持两侧的 Qwen 27B、配对题面、输出上限和原生裁判一致，交替题内执行顺序，使用 24 的共享生成准入。

| 20 道轮换题 | 原组装 | 来源投影 |
| --- | ---: | ---: |
| 19 道共同有效的原生答对 | 17/19 | 18/19 |
| 20 道发起请求实际返回正确答案 | 17/20 | 18/20 |
| 作答 HTTP P50 / P95 / P99 | 6.07 / 12.46 / 21.52 秒（20 次） | 9.37 / 63.90 / 66.80 秒（22 次） |

共同有效集 **1 胜、0 负**，差 **+5.26 个百分点**，历史级配对差的 bootstrap 95% 区间为 **0.0 至 15.8 个百分点**。唯一翻转题未提供可定位标注，无法把翻转归因于补回原话。另有 1 道候选用完协议内三次答题尝试，均收到网关响应但最终报 `EmptyLengthLimitError`。该题原组装也答错，保留失败回执。独立复算 **39** 个答题交换及 **81** 次生成响应，墙钟 **356.24 秒**。输出失败与答题长尾纳入取舍。此处的 HTTP 分位数为非流式答题调用，原生线上召回和首 Token 未测。24 回执 `rotation-YfcYFxyi/`，`answer-plan.json` SHA-256 为 `3db7b6127b2b1b9226da7f14a7a59a46152e668d5ed279bb1a894a30e98266f7`，独立复算一致的 `native-review.json` 为 `29f205107b5eea8dfbbe57cd0de238bbb1bb5fa8f5022cdf50a86689682fa884`。

**PersonaMem-v2。** 同一份 TOML 在 24 的四份完整公开开发历史回放 **109/109** 道题。每题用原冻结 SDK 配置逐字重建基线，并重新核验交付引用和原文区间。候选保持预算和排序输入，109 道上下文发生变化，其中 107 道改变选材，新增 844 条逐题证据引用并移除 420 条。93 道题的标注片段可以唯一定位，按原回放规则折叠空白及大小写后，完整用户原话 **80/149 → 87/149**，完整助手原话 **92/149 → 89/149**。分历史的离线组装 P50 由 **0.26–0.33** 增至 **0.74–0.92 毫秒**，未发出生成请求，尚无 PersonaMem-v2 原生答题收益结论。原件 `persona-hMeMrEMU/history-{87,22}/`，两份 `verified.json` 的 SHA-256 分别为 `98159dfee4c13b5c7cf53d919c9ebd4c14f6e5e0c72380d23a12547ca9f21c4f`、`f92144df28fbc42e6b02a2ecc3845d9fd1900db2bd7369cca423c4d2da91f80e`。

**原话齐全时仍失分。** 在原 LongMemEval-S 120 道公开开发题的 Advanced 回执中，14 道失分里有 6 道已交付完整标注原话、7 道覆盖不全、1 道没有可定位的标注原话。首轮来源投影的两道残余失分均已交付所有标注，其中一道的来源时钟与事件排列相冲突，模型按来源时钟使用较旧的累计值。另一道恢复了第三条标注，前两条相关偏好已出现在上下文前 300 字符内，模型仍按地理位置推荐活动。后者应分开验证条件偏好的形成与使用。前者继续按已知的数据时间冲突处理，缺少可信业务生效时间时保留两条可追溯原话。诊断回执 `rotation-YfcYFxyi/literal-vs-outcome.json` SHA-256 为 `84c51c9623011ade0c72463b41851912229f627fb87204d012852211dba3f6ef`。保留官方 Advanced，来源投影继续选配。

##### 固定证据后将偏好和目标放到开头

在 24 上重建冻结 SDK 实际交付，只将按原排序最靠前且已经入选的至多 8 条 `fact` 层 `preference` 或 `goal` 记录移到开头。两组分别保持原有相对次序，输入证据引用、正文、原文区间和精确预算完全一致。只用原来事实自带的语义类别，策略不使用题型、标注、原答或裁判。该消融测量现有画像的呈现位置，不重新形成事实，也不请求额外的排序模型。

| 公开开发回放 | 对照逐字复现 | 改变顺序 | 证据集合变化 |
| --- | ---: | ---: | ---: |
| LongMemEval-S（120 份历史） | 120/120 | 115/120 | 0 |
| PersonaMem-v2（4 份完整历史） | 109/109 | 69/109 | 0 |
| LoCoMo（8 份历史） | 120/120 | 0/120 | 0 |

LoCoMo 仅核对交付，包含两道原模型未能完成答题但交付可重建的旧回执。PersonaMem-v2 的 69 道重排共前置 129 条偏好和 51 条目标，排序本身的 P50/P95/P99 为 **0.033/0.044/0.048 毫秒**，只计本地移动证据所需的时间。两项未新增答题请求。

在推荐活动的诊断题里，三条标注原话此前已形成可追溯的 `fact`，原版交付含其中两条及其派生事实。相关 `goal` 从第 6 项移至第 1 项，对应原话仍在交付内。另一道累计穿着次数诊断中，旧累计值所在的混合陈述被分类为 `preference`，新累计值是 `state`。据类别前置时，旧值所在条目从第 3 项升至第 1 项。类别只能用于识别证据类型，无法单独判断哪一条事实适用于当前任务。

原生重答 **8/8** 对有效，两臂均 **4/8**，逐题同分。两道已知诊断两臂均失分，另外六道未用于此前两轮来源投影试验的轮换历史均 **4/6**。轮换题只从交付顺序改变的历史按固定摘要选取，两侧使用相同 Qwen 27B、输出参数、上下文预算和原生评分。独立复核 **16** 个答题交换与 **34** 次网关响应，含原组装侧两次重试，跑批墙钟 **316.46 秒**。非流式答题 HTTP P50/P95/P99 为 **32.94/66.51/66.51 秒**（10 次）和 **19.20/44.33/44.33 秒**（8 次）。首 Token 与实际在线召回未测，小样和重试分布不足以证明速度改善。停止把按粗类别前置作为默认候选，下一轮验证已入选事实的适用条件与当前任务能否在精确出处约束下匹配。

24 回执为 `$B/receipts/selected-profile-order-L7cwgoOS/`。`plan.json` SHA-256 为 `45a45d1a2ef4e2fb3b5ad9de448b2cdd993b266d429002a6310fa697e2410dbc`，独立复算一致的 `verified.json` 为 `ea8508323dce193d86ba7a369bfbf7d1d91f5053c8c95bcba1421ff0960aa015`，`transfer.json` 为 `8fe1bdce24c0e4c37e958946b13a82e3c839adfda806b48c76a54ed8ae3a424c`，`diagnostic-ranks.json` 为 `bf83c15e389affe33d8eac11c5d9e2988ded864e24f5ffcb4541bb51f410edaa`。同目录可用冻结的 `native.py` 验证原生回答回执，`transfer.py` 重建跨面板证据。

##### 将自述原话绑定到显式适用条件

`219021a` 允许宿主为 `ProfileConfig` 声明 `condition_keys`。`BestMemory.advanced()` 在显式启用时使用逐字画像形成和事实条件组装。条件值由定位到的同一原话支持，保留引文区间、身份和来源版本。宿主提供 `attributes` 或 `FactReader.query(context=...)`，按相同的条件和证据规则读取。模型可独立复核报告的范围，不符合的提案不进入语义库。省略配置时保留原有画像行为。[Python、TOML 和 HTTP 接入](../docs/guides/advanced.md#按业务条件形成和使用画像)

在 24 固定了班次、文档状态和中文区域三份合成业务历史。两侧都用逐字画像和真实 Qwen 27B 独立做提取、复核与答题，每份历史各有两道匹配条件题。对照保留原文中的条件文字，候选额外提取结构化条件并使用同一份宿主属性筛选画像事实。两侧使用相同正文和请求预算，固定嵌入仅用于隔离地验证 SDK 组件。以下目标项在发出请求前冻结。

| 合成回环验证 | 无结构化条件 | 带结构化条件 |
| --- | ---: | ---: |
| 匹配属性时仅交付正确条件的画像 | 0/6，每题 2 条 | 6/6，每题 1 条 |
| 不匹配属性时交付空画像 | 0/3 | 3/3 |
| 显式空属性时交付空画像 | 0/3 | 3/3 |
| 原任务精确答对 | 6/6 | 6/6 |

6 条条件全部被真实模型提取，SDK 与真实 HTTP 的 30 次读取逐项一致。每臂发送 6 次后台形成与复核、6 次答题，共核验 24 份模型响应。一次条件提取请求在 90.00 秒时发生网关超时，保留失败原件。恢复批次复用已核验的班次对照，用相同模型、输入、目标和预算完成其余请求。重新打开 SQLite 并从原始模型响应独立重建，原版本 `219021a` 和带动态路由的 `57b9af1` 得到相同结果。正常完成历史的后台 HTTP 形成分别为 **1.02–1.64** 和 **1.53–1.74 秒**，另列已发生的超时。15 次每臂的 SQLite 回环召回 P50/P95/P99 为 **4.26/6.86/6.86 → 4.67/5.97/5.97 毫秒**，不含形成或答题，只反映合成场景的本机传输和召回。首 Token 未测。此轮证明作用域交付准确，答题得分持平，真实公开基准仍需同配置验证。

24 回执 `$B/receipts/profile-condition-sdk-wJ0z9BJ1/`。恢复轮 `live-recovery-fxOnMxWF/live-plan.json` SHA-256 为 `1946dcbc034fe151d325ff8a9a68dcf42053dbf717e9399679bc6fbb44e99343`，`live.json` 为 `66baf849df8d25844305597a8659af8cdebea807acb8f400e38e2aa1e1c779a0`。两次独立重放的 `replay-verified.json` 均为 `c914439b1bb029534c021d7f828d65baa06022015671698f78b2166932afa516`，其中新版位于 `routing-replay-4A7qxgzN/`。首次网络超时回执保留在 `live-validation-6n876LSU/`。

`7e71942` 接入的动态路由拥有独立版本。随后 `57b9af1` 修正了引号查询的词界匹配。对应回归在原版本复现把 `Atlas projectors` 当成 `"Atlas project"` 的充分证据并跳过向量，新版恢复向量检索，对真正的完整短语仍可跳过。在 24 的当前路由版本上 **318** 项 SDK/HTTP 测试与 **126** 项评估契约通过。模型版 InMemory `advanced_config()` 的配置摘要为 `1c486a6db2246b20ceffc048cdc95388deb02fbf9cc4523c4b48f8680c1f2c7f`，启用宿主重排端口时为 `aa91471f55243f32d2b0616f189fd652ca0f63626b0372d1a6845a7acc98e3b2`。配置摘要在词界修正后相同，代码版本、实际模型与持久化装配另冻。旧版 LongMemEval-S 与原生 MemOS OSS **24/29 对 24/29** 的成绩保留原配置归属。新默认等待原生跨任务对照。[路由及追踪计数](../docs/guides/advanced.md#每次请求如何选择)

##### 动态路由在公开开发历史中的触发和交付

用 `13508c1` 的同一模型版 Advanced 对照开启与移除动态路由。两臂从同一组已形成的 SQLite、正文及向量库快照重开，沿用 Conan embedding、alime 重排、原问题、原格式费用和相同题内预算，按冻结题序交替执行顺序。LongMemEval-S 按固定摘要取 12 份历史，排除首批 30 道原生对照和已登记的近期探针。LoCoMo 从四份完整公开开发历史里各取 3 道题，排除旧 120 道开发样本中的题。两项按公开开发复验记录。核对的是召回路径，后台沿用历史形成原件。

| 任务 | 共同交付 | 动态路由触发 | 完整标注原话 | 召回 P50 / P95 / P99，毫秒，静态 → 动态 |
| --- | ---: | ---: | ---: | --- |
| LongMemEval-S | 12/12 逐字一致 | 0/12 | 17/19，两臂一致 | 1,876 / 2,244 / 2,244 → 1,917 / 2,333 / 2,333 |
| LoCoMo | 12/12 逐字一致 | 0/12 | 13/15，两臂一致 | 510 / 685 / 685 → 526 / 762 / 762 |

静态臂 **24/24** 逐字重建旧交付。两任务分别每臂核验 12 次查询向量请求、12 次重排请求，均无跳过向量、恢复向量、跳过重排或超长窗口。召回计时包含本地 SDK 与远端辅助模型。该样本量下的差值不能解释为路由自身的开销。全部引用和选材摘要也逐题一致。

冻结题序分别取前 4 道做双臂原生重答。LongMemEval-S **4/4 对有效**，两臂均 **4/4**。LoCoMo **3/4 对有效**，两臂均 **2/3**。余下一道的两侧收到网关响应，但均在三次答题尝试后达到输出上限而没有答案，保留 `EmptyLengthLimitError` 回执。共同有效的 7 道逐题同分，轮次各耗 **47.75 秒**、**387.80 秒**。独立复核 14 个答题交换和 34 次 Qwen 生成响应。此轮测量的是路由开关对照，原生 MemOS OSS 等外部对照仍属各自冻结版本；LongMemEval-S **24/29 对 24/29**、LoCoMo **89/107 对 80/107** 均未转记为新默认成绩。首 Token 未测。

`ea341e6` 单独修复了全文首条命中引号短语却无法在本次预算中完整交付时，仍跳过向量的情况。`RoutingPolicy.sufficient` 改为接收 `RecallRequest`，把首条证据的格式开销纳入预算判断。24 用相同 Conan 和真实 SDK 对照三个受控文档请求。完整短语能交付时两版均省略向量，只有词前缀命中时两版均恢复向量。为首条证据保留一个字符格式开销后，旧版仍省略向量，新版恢复并核验了向量收件，两版最终交付的原文区间相同。三种场景两版均有一条预算内证据。这项验证定位通道选择，未衡量答题收益。旧版在新增回归断言下失败，新版 **318** 项 SDK/HTTP 与 **126** 项评估契约通过。标准远端入口在新提交上预检 PersonaMem-v2、LongMemEval-S 和 LoCoMo 均就绪。

24 回执为 `$B/receipts/adaptive-routing-dialogue-YZ9Bhzqc/`。静态与动态模型装配摘要分别为 `05b212786ad752862631656528b326cd35daabf3a071f0d1b1fa3e64c40afbb2`、`aa91471f55243f32d2b0616f189fd652ca0f63626b0372d1a6845a7acc98e3b2`。冻结的 `plan.json` SHA-256 为 `b88ad78e379914432042cd18d19b9cdc96e00add74fd427edd72a1f48d9a8d7c`，`recall-summary.json` 为 `7dbb1ce23f50253d8cd1a3179fe8d18b5e1e49c51e8f5ffe1a3274f2ae591f6e`。两份 `native-review.json` 按 LongMemEval-S、LoCoMo 顺序为 `c5921e608d0ab248a9e0a775058ea88ba25eab0586b4581d2ef63984dce1cc5f`、`c1bdb66cd76ddafff830028f608d88fdbb383f882e59329c2f75b2831dc1fc2e`。受控预算探针 `quote-probe-UMlt2xil/budget.json` 为 `b382b2d1eef1c71f82a3f17e9d60a4d3a0021657fc87c2c46d74e164776bcee2`，SDK 回归目录为 `quoted-budget-guard-Ej8IERB1/`。

##### 当前 Advanced 与原生 MemOS OSS 的 PersonaMem-v2 复验

24 用 `385d231` 和正式宿主装配 `examples.evaluation_candidate:advanced_with_shared_reranker` 从空的本轮 SQLite、正文和向量存储重建四份已接触的 32K 公开开发历史。候选运行时装配摘要为 `b9bc2e3e9d9e3497cd152b7b10aff11260fa2dafbdc0e4c6e9b624ed135a791e`，动态路由已绑定。对照复用同一台服务器上原生 MemOS OSS 的可核验回执，检查实际模型、Conan/alime 收件及原生检索前后的 Qdrant 状态。完整输入、题序、选项、Qwen 27B 答题参数与原生选择题判分一致。候选与对照采用冻结的 48,000 字符和 160 条预算上限，各自组装上下文。基础组及其他外部竞品没有这 109 题同协议的回执。

| 公开历史 | 共同有效 | 当前 Advanced | 同题原生 MemOS OSS | 冻结前版 Advanced |
| --- | ---: | ---: | ---: | ---: |
| 第一份 | 22/22 | 9 | 11 | 9 |
| 第二份 | 27/27 | 10 | 15 | 11 |
| 第三份 | 31/31 | 16 | 16 | 16 |
| 第四份 | 29/29 | 19 | 17 | 18 |
| 合计 | **109/109** | **54（49.54%）** | **59（54.13%）** | **54（49.54%）** |

当前版相对原生 MemOS OSS **−4.59 个百分点**，10 胜、15 负、84 平。按四份完整历史重抽样的 95% 区间为 **−14.29 到 +3.67 个百分点**，历史组数有限。当前版对前版三题转对、三题转错。原生答题重算 218 份，当前 Advanced 核验 109 次作答响应、109 次查询向量、109 次精排。逐题追踪中，跳过或恢复向量、跳过精排及退化至超长原文窗口均为 **0/109**。后台形成核验 **47/48** 次模型请求，4 份历史均完成形成。

当前 Advanced 在线召回 P50/P95/P99 为 **1.79/2.78/3.12 秒**。原生 MemOS OSS 同题历史回执为 **2.19/4.74/9.29 秒**。两轮按相同服务配置分别采集。网关负载可能不同。首 Token 未测。

独立读回两版 SQLite 和实际入模上下文。相同原始来源形成的事实合计 **91→42**，107 题的交付不同。完整标注用户原话覆盖 **77/149→80/149**，助手原话均 **92/149**。在当前 Advanced 独负的 15 道中，完整标注用户原话交付 **7/25**，助手 **12/25**。该核查只比较完整原话，MemOS OSS 可以用转述回答。整轮同时改变形成与召回版本，不能把分数和交付差异归因于路由。下一轮优先固定形成快照，逐题检查错误是缺少证据、适用条件丢失，还是已交付但作答未采用。

将 15 道 MemOS OSS 独胜题继续追踪到组装输入。1 道的标注无法唯一定位，其余 14 道中有 1 道完整交付标注段、7 道部分交付、6 道没有完整交付任何标注单条原话。可定位的 **50** 条原话共交付 **19** 条，其余 **31** 条完整进入组装候选，均因字符预算落选。落选项的组装输入排名中位数 **163**（45–244），落选时剩余字符中位数 **36**，该条成本中位数 **300**。这一组没有观察到标注来源在组装前丢失。后续优先在同一预算下改进选材，同时单列已经完整交付仍答错的情况。标注只用于离线开发诊断。24 回执 `$B/receipts/persona-current-loss-stage-CSyseoFz/verified.json` 的 SHA-256 为 `8a754975ad3e34d81810f37c7b5db17aae4c0789d55b9a501dd08c438d069698`。

24 回执位于 `$B/receipts/persona-current-native-2rfIYKvW/`。`plan.json` SHA-256 为 `fd880d9f8a91d6e0656a3fb74e13cd7bec0eb1ba9f779b9538830629592cb854`，逐字一致的 `verified.json` 和 `independent-verified.json` 为 `39dfcaff8d99d250cf6905211708e26f4b09250fe329ea86377ad5bc709e7256`，诊断 `evidence-diag.json` 为 `fb09b63c8fef4b9f2737439d23769b0e845aa8369a922fb13b5f36a7f8ca8201`。正式留出未使用。

在评估机复核原生判分与证据，使用本轮快照和已归档的对照，无需调用模型。

```bash
B="$HOME/best-memory-eval"
P="$B/receipts/phase1-frozen-winners-X21K24gP"
O="$B/receipts/persona-current-native-2rfIYKvW"
L="$B/receipts/longmem-advanced-shared-devpool-yDGVm8N4/run/longmemeval-s.json"
cd "$O/sdk"
export PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks:$B/omni-deps"
"$B/omni-venv/bin/python" -P "$O/run.py" "$O" "$B" "$P" "$PWD" "$L" verify
cmp "$O/verified.json" "$O/independent-verified.json"
"$B/omni-venv/bin/python" -P "$O/diagnostic.py" "$O" "$B" "$P"
```

##### 固定预算复验派生出处的排序收益

在当前 Advanced `385d231` 的四份 PersonaMem-v2 持久化开发历史上，固定形成结果、候选引用、上游排名、48,000 字符和 160 条上限。用 [来源投影配置](../examples/advanced_source_projection.toml)改变组装中的原话优先级，派生证据保留原位置。回放逐题重建真实基线。按同发言人、同来源时间和逐字相同计，可去重正文只有 **275/5,229,388 字符**，直接去重释放的空间有限。

**109/109** 个基线上下文可精确重建。候选 109 道改变入模正文，107 道改变引用集合。完整标注用户原话 **80/149→87/149**，助手 **92/149→89/149**。预先按四组历史的题目摘要取 16 道，同环境重新作答 **16/16** 对有效，原 Advanced **5/16**、来源投影 **6/16**、原生 MemOS OSS **8/16**。后续在相同协议下补齐 93 道候选作答，复用已核验的 16 道候选和 109 道冻结 Advanced、MemOS OSS 的原生对照。

全 109 道共同有效，当前 Advanced **54/109**、来源投影 **50/109**、原生 MemOS OSS **59/109**。投影相对 Advanced **−3.67 个百分点**，3 胜、7 负、99 平，历史级重抽样 95% 区间 **−11.40 到 +4.17 个百分点**。相对 MemOS OSS **−8.26 个百分点**，7 胜、16 负。候选的 109 次实际 Qwen 作答响应独立复核。10 道翻转题中，6 道的可定位标注完整覆盖相同，2 道的覆盖改变，2 道无法唯一定位标注。唯一补回标注用户原话的翻转题转对，唯一失去标注助手原话的翻转题转错。这些结果仍不足以归因其余翻转。离线组装中位数 **0.31→0.90 毫秒**，首 Token 未测。

用相同 TOML 在同版本的两套独立回放库验证跨任务。LongMemEval-S 的 **12/12** 道上游通道候选、分数和融合结果摘要一致，完整标注原话 **17/19→19/19**，独立历史数 12，在线召回 P95 **2.51→2.17 秒**。LoCoMo 四份历史 **12/12** 道上游和最终正文逐字不变，完整原话均 **13/15**，召回 P95 **0.70→0.75 秒**。这两组的分位数只描述小样，调用共享远端服务。LongMemEval-S 按冻结题序选此前未在路由消融中原生重答的五道，**5/5** 对有效，两臂均 **5/5**。10 个答题交换独立复核，22 次生成尝试中有 21 次网关收件，候选一次约 180 秒的答题传输超时后恢复。非流式答题 P50/P95 为原 Advanced **6.69/65.06 秒**、投影 **4.84/180.13 秒**，各 6 次，不能以这组长尾估计稳定差异。LoCoMo 的交付一致，未发起额外答题。当前默认保持，来源投影继续按需选配。所有题都来自已接触的公开历史，正式留出未使用。

24 回执 `$B/receipts/persona-current-projection-UgOo1Lba/` 的 `offline.json` SHA-256 为 `f23cc5bc77ebc86fe6d7d1d456a8db6d49e24e2982230454e7e137ea5f5c2dd9`，`independent-native.json` 为 `11719d3eb7af4c8c49deebda80fbe456ab9fb3d3311b19285fb6edda661f7a5e`。全量开发扩测 `persona-current-projection-all-hk7A5SFV/independent.json` 与原 `verified.json` 逐字一致，SHA-256 为 `bb52704b910e0939eb670e1facb26425a9a3aa20c9ed4bce1f875d420f7bbbaf`，翻转检查 `flips.json` 为 `8dbac12c4e44821183d1d1522f640c573e0ea533a91e0ec7ff409df8d33d3a7e`。跨任务回放 `projection-current-transfer-7unmYZgC/recall-summary.json` 为 `50acc1989b39df18b08cc5d282adfbe347ae4932b8331cd846193e04b4e8b794`，同目录 `longmemeval-s/native-review.json` 及独立复核均为 `6f41ea11a9e4bb5baffb849d9a499abf48ea4ebc79fadf1c3bb9e1743bde0360`。同一 TOML 也通过 24 上正式评估入口的 LoCoMo 和 LongMemEval-S 资源预检。

##### 同题同预算的 BM25 基础线

在 24 对相同四份公开历史和同一题序补齐 BM25。使用 SDK 标准全文检索，完整可见输入、48,000 字符、160 条限制、Qwen 模型、选项和原生判分保持一致。BM25 直接召回原文，无形成模型、向量和重排。Advanced、来源投影和 MemOS OSS 复用已独立核验的原生回执。四臂 **109/109** 道共同有效。

| 装配 | 答对 | 相对 BM25 |
| --- | ---: | ---: |
| BM25 | 48/109 | 参照 |
| 当前 Advanced | 54/109 | +5.50 个百分点，12 胜、6 负 |
| 来源投影选配 | 50/109 | +1.83 个百分点，10 胜、8 负 |
| 原生 MemOS OSS | 59/109 | +10.09 个百分点，19 胜、8 负 |

BM25 在线召回 P50/P95/P99 为 **30.33/388.28/643.86 毫秒**，计时从全文索引完成后开始。110 次答题尝试，109 次响应通过核验，1 次传输重试已恢复。同题宽预算 Full History 与空记忆对照见下节。24 原件 `$B/receipts/persona-current-bm25-k7XVo6P3/`，冻结 `plan.json` 的 SHA-256 为 `b4cec5b4ccf2a000676dbc361b45e9939851654408691f684b5e9d57a6e828c1`，`verified.json` 为 `2756507acab5ab27fdacba057861b0752ee243b2e35b2d722d8f6035c342fef4`。

##### 补齐同题全历史与空记忆参照

在 24 为同一 **109** 道题补齐全历史及空记忆参照。附加复验为随后独立登记的两份公开开发历史和 **6** 道原生题，题目、用户及完整历史版本与 109 题组不重合，分开统计。全历史沿基线的原生格式依次交付全部可见原文，无形成或检索；空记忆保持相同问法、选项与原生模板。四份主样本历史长 **133,156–176,267 字符**，全历史特意放宽了原检索上限 **48,000 字符、160 条**，单列为诊断。两种新参照均调用原同题 Qwen 27B 网关，沿用采样、思考开关、输出上限和原生判分。归档 Advanced、MemOS OSS 与主组 BM25 分数只在题目、历史和原回执匹配时复用。

| PersonaMem-v2 公开开发对照 | 四份历史，109/109 有效 | 另外两份历史，6/6 有效 |
| --- | ---: | ---: |
| 空记忆 | 29/109 | 2/6 |
| Full History，宽预算 | 52/109 | 2/6 |
| 同预算 BM25 | 48/109 | — |
| 冻结 Advanced | 54/109 | 2/6 |
| 同题原生 MemOS OSS | 59/109 | 4/6 |

主组的全历史相对 Advanced **8 胜、91 平、10 负，−1.83 个百分点**，相对原生 MemOS OSS **7 胜、88 平、14 负，−6.42 个百分点**；相对空记忆 **28 胜、76 平、5 负，+21.10 个百分点**。四份历史按历史重抽，全历史相对 Advanced 的描述性 95% 区间为 **−6.96 至 +4.08 个百分点**。主组 Advanced 相对原生对手 **10 胜、84 平、15 负，−4.59 个百分点**。另外六题里，两条新参照与归档 Advanced 逐题一致，相对原生对手 **0 胜、4 平、2 负，−33.33 个百分点**。该六题仍属于公开复验。最终留出封存。

主组 Advanced 错题中，有 **35** 题能唯一定位标注且至少一条标注原话未完整入模。交付全部历史后，**7/35** 题转对，**28/35** 题仍错。原先完整交付全部可定位标注却答错的 **11** 题里，**1** 题在全历史下转对。**15** 道原生 MemOS OSS 独胜题中，全历史答对 **6** 道，空记忆答对 **5** 道。覆盖结果不能单独证明充分性或归因到某条原话。当前线索应分别用于后台建设准确的条件和证据关联，以及核对入模后是否真的支撑模型选择；单独扩大交付量在本组未显示净收益。

在主组重新核对原文、派生引用、组装候选和实际交付。**298** 次唯一定位的标注原话均作为原文进入候选；完整交付的用户及助手原话分别为 **80/149、92/149**。同期共形成 **42** 条不同画像事实。**149** 次用户标注原话仅 **24** 次有对应事实，**24** 次都出现在实际组装候选，**16** 次对应事实最终入模。竞品独胜题中的 **25** 次标注用户原话只有 **3** 次形成对应事实，均未作为事实入模。标注仅用于历史归因，未进入候选逻辑或模型输入。按重复出现的题源次数计数，与独立事实条数分开。

**230/230** 次新增生成获核验收件。主组全历史与空记忆输入 Token P50 为 **32,834／560**，完整作答 P95 分别 **6.98／9.42 秒**，含共享准入和传输。两条参照无需召回，未测首 Token；这是固定题单的生成耗时。从启动至答题结算约 **146 秒**。原件在 24 的 `$HOME/best-memory-eval/receipts/persona-full-history-controls-u0SZ3RBG/`，可执行同目录的 `bash run.sh verify` 离线重建全历史、空输入和判分。冻结清单 `plan.json` SHA-256 为 `b63cd948f6d994a8435f0c21a8ea0f738fb0b2c8fb83a3d320505ea75cd60a91`，`independent.json` 为 `6e46c89625d83a9221ffe73ff11a7321592649520da9c1019eb6e32dbd0405b1`，形成至交付核对 `lineage.json` 为 `fea290ee17ddef9801265f065856ead02949fc2ed29ea7c34c3fc1d4254d373f`。

##### 交付固定时诊断选项位置对作答的影响

从上述四份已接触的公开 PersonaMem-v2 开发历史各按固定题目摘要取四题。选样只读取历史及行号。逐题复核冻结 Advanced 与原生 MemOS OSS 的各自实际交付、同一 Qwen 27B 网关、原生问句、答案交换及判分。两种新作答都使用同一侧的原始上下文及上游模板。一组沿用选项原序，另一组预先按位置等量轮换一位或三位，选项正文完整保留，按同一原生解析器及映射后的标签复判。选项从未进入 SDK 召回或形成。换位数据用于诊断，正式成绩仍以冻结原生题序为准。

| 公开开发题，四臂 16/16 共同有效 | 冻结 Advanced 交付 | 原生 MemOS OSS 交付 | Advanced 差值 |
| --- | ---: | ---: | ---: |
| 归档及同序重新作答 | 5/16 | 9/16 | −25.00 个百分点 |
| 保留选项正文，仅轮换位置 | 7/16 | 7/16 | 0 个百分点 |

同序重答与两侧归档逐题复现所选的选项内容与判分。Advanced 换位后 **3 胜、12 平、1 负**，实际选择内容变化 **6/16**，原生 MemOS OSS **1 胜、12 平、3 负**，选择内容变化 **5/16**。按 Advanced 原话覆盖做事后归因，14 道有标注原话漏交的题中，换位使 Advanced **3** 道判分翻转。另两道完整覆盖的题中 **1** 道翻转。样本覆盖四份开发历史，结果说明相同证据交付下的原生决策仍受选项位置影响。该实验不估算模型可达到的长期正确率。

**65** 次实际生成尝试，**64** 次已核验收件，含一次传输失败后的重试。答题总耗时 **164.77 秒**。原序 Advanced／MemOS OSS 作答 P50 为 **3.97／3.95 秒**，P95 为 **123.71／123.92 秒**，包含共享准入、传输及题内重试等待。召回和首 Token 不在该计时内。24 的 `persona-native-choice-invariance-Gjx7h3wb/` 保存固定计划和逐题回执，`plan.json` SHA-256 为 `ea3d9a514ed4986153943bc56806f61a590c93a3c439796063d181ea65436e58`，独立复判 `independent.json` 与 `verified.json` 逐字一致，均为 `c3d1e19e49ae954ec9d825ba394879030d4f8a8b14d894478fb3e2c054e03b2c`。

##### 在已定位的引文上复核事实断言

`92d48e51` 在既有事实形成器中提供可选的 `confirm_grounding`。原抽取器仍校验精确引用区间、主体、谓词、值与条件的字面依据。选项启用后，后台模型只收到逐字引文及对应的原始断言字段，独立判断引文是否确实断言该关系。每批最多 16 项，调用前按精确来源版本重新校验处理范围。确认不会生成新事实或改变已接受事实的 ID、版本及出处。[SDK 配置](../docs/guides/formation.md#发布前复核引文是否支持断言)

24 用标准 SDK 处理器及 SQLite 投入 **8** 条固定合成提案。两侧复用同一个固定抽取输出，控制侧只执行原有字面校验，候选侧另以共享 Qwen 27B 请求一次复核。字面校验接受 **8/8** 条，其中 **5** 条来自否定、假设、问句、举例或同段另一主体。候选排除这 **5/5** 条，保留 **3/3** 条有效关系。两侧保留下来的对应 ID、引用区间和版本一致，关闭重开 SQLite 后也能读回。候选形成时间 **21.59→1,094.04 毫秒**，主要增加一次后台调用，本轮没有召回重排或任务答题。该测试用固定提案控制输入差异，测量复核环节对所列反例的影响。

24 的 `grounded-fact-confirmation-ehcL0aCT/` 保存合成计划、SQLite、真实网关收件及测试日志。`plan.json` SHA-256 为 `3998c9c9f1536e12012a294bf464f0390dda0a6f91c8a5140f6a4b55931c7149`，`canary.json` 为 `9bea08f68e64d656f384668666f4222a2d091f60d907d3fb83b00c4782dcae7e`。初次探针因端点摘要采用了另一种序列化形式而在模型调用前退出，修正后重新冻结同一合成输入。**368** 项 SDK／HTTP、**144** 项评估测试及 Ruff 通过。真实开发任务中的有效提案保留率及答题影响待验证，Advanced 默认沿用既有形成装配。

###### 复核引文被裁掉的语义界限

`8779bb0b` 让可选事实复核同时读取引文前后各最多 240 个字符，范围仍是已授权的同一来源版本。邻近原文用于识别否定、转述和条件截断，作为事实依据的仍是原引文。没有增加召回阶段的模型调用。

24 用 **6** 条固定合成提案对照两个 SDK 提交。四条不受支持的提案均抽出了字面上肯定的子句，裁掉了否定、假设、转述或适用范围。仅看引文的复核接受 **6/6**，加邻近原文后排除这 **4/4** 条错误提案，保留 **2/2** 条有效事实的原版本、坐标及可回读正文。两臂分别获得一次真实的共享 Qwen 收件。原件在 `persona-grounding-transfer-1UtAAsr4/{quote-only,contextual}/`，两份 `canary.json` SHA-256 分别为 `7ed5935d610570a6c7ad14b64e00349c92742af07397260690fa1b4cd1aeafe1`、`499fe2616c9c63a43d0a164633767dcb9cdd94987dcfbf48fae1cd45a05280d0`。**368** 项 SDK／HTTP、**144** 项评估测试及改动文件 Ruff 通过。

同样比较四份已接触公开 PersonaMem-v2 开发历史的全部 **88** 条已发布事实。由语义库和精确引文重构结构化提案，使用引文内相符的第一人称词，逐一复现原事实 ID、正文、版本和定位。原始提取响应未在这个回放中重跑。固定旧召回候选、组装器、**48,000 字符、160 条**预算以及原题面、选项和评分。每臂 **11** 次真实 Qwen 后台复核按当前接收模型验证。题面、选项、答案及判分结果没有发送给形成模型。22 次后台调用用来复核事实，本轮复核没有触发新增答题请求。

| 阶段 | 仅字面校验 | 仅引文语义复核 | 引文加邻近原文 |
| --- | ---: | ---: | ---: |
| 形成后保留 | 88/88 | 87/88 | 88/88 |
| PersonaMem-v2 答对，26/26 共同有效 | 11/26 | 11/26 | 11/26 |
| 四份历史的形成耗时 P50 | 22–39 毫秒 | 1.63 秒 | 1.56 秒 |

仅引文被略过的一条事实没有进入这 26 道题的原交付，加入邻近原文后该提案获复核通过。两臂 **26/26** 道入模正文都与已审计的原生回执逐字相同，因此按同一问题及评分复用原生回答。冻结 Advanced **11/26**、原生 MemOS OSS **15/26**。加入邻近原文相对原生竞品 **2 胜、18 平、6 负**，差 **−15.38 个百分点**。本轮验证后台形成以及固定候选下的交付，现场召回与首 Token 待测。保持 Advanced 原默认及正式留出。

24 原件在 `persona-grounding-transfer-1UtAAsr4/` 与 `persona-grounding-context-transfer-2ai1iSdu/`，两次独立复算均与各自的结算回执逐字一致。`independent.json` SHA-256 分别为 `e59b874e0b7b910f9dda1e16fb11a37f6e2d0b315e17afe76c450d739186184b`、`826de4bfbf763a5f900cae2c500c04c019d598a044ca85083a49bf99603f6d94`。首次旧版回放在模型请求前因测试脚本按 JSON 字段顺序检查坐标而退出，原件随目录保留，重跑用固定字段名核对原文位置。

##### 验证条件事实形成和宿主留存边界

复用另两份 PersonaMem-v2 公开开发历史和六道原生题，保持最终留出封存。形成只见 **452** 条题前历史，未读问题、选项和标注。先测相邻发言中的承接自述。两份历史筛出 **200** 对符合处理长度的助手发言与用户回复。第一种只找必须结合前文才成立的明确选择，第二种允许前文补足明确承诺的对象或适用范围。两种各 **36/36** 次 Qwen 回包核验，均形成 **0** 条，没有触发原生重答。相邻问答在该历史上未提供可用的形成增量。

另做单条用户原话形成。模型允许从写作、翻译等请求中保留独立且明确的自述，要求逐字引文和适用条件。**42/42** 次形成及独立复核回包核验，提出并通过复核的共有 **8** 条。人工检查发现其中 **1** 条其实是要求忘记某信息的原话，形成与复核两层均误准入。该试验批次已标为无效，不参加候选结论。原件仅在 24 的隔离开发目录存档；该派生事实没有被选入这批六题的答题上下文。启动后首次复核曾因网关不支持结构化 Schema 的 `uniqueItems` 返回 400，修正为由调用方校验唯一性后在独立目录重跑。

再把留存判断作为独立后台步骤，只给模型原始消息全文，不给拟形成事实、问题或分数。八个真实提案对应的来源中，唯一明确要求忘记的消息被判断为限制，其他七条都被判不确定。四条合成对照里，两条真实限制均正确识别，另外两条普通遗忘叙述及引用例子也被拒答为不确定。按此门控没有一条可自动准入。该诊断不发布记录。

原生复验改用宿主提供的精确版本名单，在这份开发夹具中标出相关的 **6** 个被限制来源版本。隔离 SDK 库在写入前排除版本，原归档交付中同一版本及其派生项也在实验臂移除。留下 **6** 条可逐字核对的事实。关闭后重开库，六个被排除的版本在本轮数据库均不存在，精确引用与 **18** 份实际入模上下文也逐一通过复核。此步骤验证宿主已经提供可信范围时的执行路径。

| PersonaMem-v2 公开开发，6/6 共同有效 | 答对 |
| --- | ---: |
| 同题归档 Advanced | 2/6 |
| 相同辅助模型的原生 MemOS OSS | 4/6 |
| 同预算裁减对照 | 2/6 |
| 裁减后交付精确原话 | 2/6 |
| 同原话加带条件的事实正文 | 2/6 |

三条新臂与归档 Advanced 逐题同分，候选相对原生竞品 **0 胜、4 平、2 负，−33.33 个百分点**。共享 alime 对通过范围核验的候选排序，六题 P95 **0.283 秒**。三臂非流式 Qwen 作答的 P95 分别 **1.24／0.80／0.79 秒**，各六题；端到端 SDK 召回和首 Token 未测。这个实验未带来答题增益，Advanced 默认维持现状。

24 原件均在 `$HOME/best-memory-eval/receipts/`。对应目录依次为 `persona-response-facts-dev-JpJ0DKG7/`、`persona-response-scope-dev-T0qJjLRC/`、`persona-explicit-scope-retry-kmFt3h2r/`、`persona-retention-scoped-dev-uMD1h2PS/`、`persona-host-retention-recheck-x134ecal/`。最后一个目录的独立原生复判 `native-audit.json` SHA-256 为 `4b477e87a15afa8b9d4290a089adf23e9177176087be07d9b6817ca912a36072`，存储及实际入模复核 `host-audit.json` 为 `59b0544b0e56fa875a1bbfde2d83da5fef678ae1feaf294af377f722a237a73b`。

##### 重新登记后维持历史撤回

`21d16e60` 修复同一来源重新登记、或同一记忆重新发布后，历史读取可能重新交付撤回前的版本。SQLite 对来源依据变更日志顺序定位撤回边界，对记忆依据版本序号。SDK 点查、召回、事实回读与 HTTP 复用同一历史版本规则，依赖旧版本的派生证据继续失效。

24 用旧版 SQLite 写入 **400** 条变更并用新版原地重开。对 **320** 个来源引用，旧版历史读取返回 **320** 个，新版返回 **240** 个，排除 **80** 个撤回前的版本。两版均保留 **160** 个当前版本。每种读取重复 25 次，SQLite 本地批量校验 P50 为当前 **1.363→1.225 毫秒**、历史 **1.728→1.669 毫秒**。这组计时只覆盖合成库的版本校验，无外部模型调用。查询计划确认旧版本检查和撤回事件读取均使用来源索引。

用修复后的回归在旧版代码重现三处失败，涉及排序期间先撤回后重新登记、分批历史版本解析和真实 HTTP 点查。修复后的 **361** 项 SDK／HTTP、**142** 项评估测试与 Ruff 通过。该轮没有发起原生答题，Advanced 默认及正式成绩沿用各自冻结配置。

24 原件为 `$HOME/best-memory-eval/receipts/withdraw-history-fence-CD2Xp9Ps/`。重开复核 `reopen-new.json` SHA-256 为 `dd4cd195635234e2139ae4d93b631061249e4b61ada35db8ac7c28cb26414f7f`，旧版回归 `final-before.log` 为 `fddbf8296f30ebc0ea4541f8328cab1d40069c0b17eae3a13649f6880e470f22`。[自定义存储的历史版本契约](../docs/guides/storage-sources.md#自定义存储迁移)

##### 异步来源写入校验前一版本

`4f17c36d` 在 SDK 和 HTTP 的来源观察入口接通前一版本条件。存储在提交正文、版本头、索引和事件的同一事务内检查条件。恢复已撤回的来源必须明确指定当前撤回版本，迟到的无条件写入会收到版本冲突。成功请求的重试继续返回原回执，已推进的版本头及历史撤回边界保持原状态。

在 24 复现了旧实现接受撤回之后延迟到达的新版本。新版使用两个独立 SQLite 写入进程，各自基于同一前一版本竞争 **12** 次。每轮恰有 **1** 次提交与 **1** 次冲突。撤回后 **12/12** 个迟到写入被拒绝，**24/24** 次原请求重试返回相同回执，按当前撤回版本提交的 **12/12** 个恢复请求成功。总变更事件 **48** 条，冲突、迟到写入和重试均未追加事件。真实 HTTP 也验证了版本冲突、显式恢复以及撤回前证据仍无法交付。

**362** 项 SDK／HTTP、**142** 项评估测试和 Ruff 通过。该轮验证写入顺序及撤回，未重新评估答题。24 原件位于 `$HOME/best-memory-eval/receipts/source-write-expectations-tsRMpcRt/`，`writers.json` 的 SHA-256 为 `133f29243f0365a552511cc197f4dca47ff3ec489d10e7aaa28c59556e90952f`，旧版复现 `before.json` 为 `228a55dee7ea929aff0d6a08e2c722bb27bf1e9c25e3aaa87ef381021f6339ac`。[SDK 和第三方存储接入](../docs/guides/storage-sources.md#为异步来源写入声明前一版本) · [HTTP 写入](../docs/guides/server.md#观察写入与处理阶段)

##### 隔离来源投影的选材与原话顺序

从同一四份 PersonaMem-v2 完整公开开发历史的冻结候选中，各取五道此前未用于 16 题筛选的题，按题目摘要冻结。对已入模的两种证据集合分别调序。只在原话的位置之间移动原话，派生证据保持在原位置。对照逐题复现原始交付。每个顺序配对的引用、版本、原文区间、条数和格式字符数完全一致。20 道的四臂皆真实调用同一 Qwen 27B，使用原生选项和判分。80 次响应通过独立复核，另有一次传输重试后恢复。

| 20 道共同有效 | 原装配的顺序 | 换用另一种原话顺序 | 调序胜 / 负 |
| --- | ---: | ---: | ---: |
| 固定 Advanced 的证据集合 | 13/20 | 13/20 | 0 / 0 |
| 固定来源投影的证据集合 | 12/20 | 13/20 | 1 / 0 |

同题原生 MemOS OSS 为 **13/20**。将固定投影证据、恢复原排名顺序这一臂扩至同批 **109/109** 道。复用前述 20 道核验回执，新增 89 道原生作答，仍逐题保留全部原话和派生证据。恢复顺序 **52/109**，原投影顺序 **50/109**，3 胜、1 负。现行 Advanced **54/109**，原生 MemOS OSS **59/109**，同预算 BM25 **48/109**。恢复顺序相对现行 Advanced **−1.83 个百分点**，3 胜、5 负，按四份完整历史重抽样的 95% 区间 **−4.21 到 +1.67 个百分点**。这批公开开发复验有轻微顺序收益，仍未超过原 Advanced。继续保留原默认，正式留出保持封存。

24 的小样目录为 `$B/receipts/persona-source-order-isolation-wVjwFxKe/`，`evidence.json` SHA-256 为 `84cf130cc256663aba2ac02dc1fd1f93a3430b930c7db402689516be6ce44c29`，逐字独立复核 `independent-native.json` 为 `c17ca5ed01820d7947159d47a63d2fbe7464605ee6a6a0f1f63da77faa33cbce`。109 道扩测在 `$B/receipts/persona-restored-source-order-all-mZd2NC3F/`，`evidence.json` SHA-256 为 `40d7316fc01308f9cc66bb86da8e54f6d927dc8a786fcd33506d497d6e240667`，字节一致的 `verified.json` 与 `independent.json` 为 `482408fab705d07353493107e93c3528ad747b4819c1e29bb2695c92c3737a3c`。

`a3bf6d7` 为现有 `source_projection.compose` 提供 `restore_source_rank` 选配。投影仍决定入选证据，入选原话按投影前的相对名次放回原话位置。派生证据、完整交付组和引用区间沿用原有契约。若复序使实际格式开销超预算，保留投影后的原交付。24 以正式 SDK 插件重开实际 SQLite，**109/109** 道的入模正文、版本和原文区间逐项复现上述扩测。319 项 SDK／HTTP、126 项评估契约和 Ruff 通过。该选项继续默认关闭。[接入配置](../docs/guides/retrieval.md#具名配置)

原件 `$B/receipts/source-projection-order-sdk-Hp5sTY8I/persona/parity.json` SHA-256 为 `b7450e891f199acad43722cf2a4dcc6acdd336cc90baf23f5bcff0add2dddcc5`。排序的得分仍归属已复现的原生扩测。

##### 只给覆盖引文的原文窗口投影加分

`5625d77` 修正可选来源投影。组装前由核心判断候选窗口是否包含其关联派生记录的完整引文，传递覆盖关系，精确定位仍由核心持有。完全不相交或只含部分引文时，保留原话的直接检索排序。没有明确字符引文的来源版本关联沿用原值。真实 SQLite 召回回归从数据库重新打开并复核精确区间。旧版的四种请求均提升长来源。新版只在完整引文窗口和全文两种请求提升该来源，同时通过限定引用过滤。319 项 SDK／HTTP、126 项评估契约、修改模块 Ruff 和 mypy 均通过。

同一 109 道 PersonaMem-v2 冻结回放中，修复前后的投影上下文逐字一致。使用真实 Conan 与 alime 重放 LoCoMo 和 LongMemEval-S 各 12 道，修复前后的上游候选、当前默认交付和投影交付均逐题一致。该改动有受控召回正确性证据，产品原生得分仍按此前版本冻结。[接入文档](../docs/guides/retrieval.md#具名配置)。24 回执 `$B/receipts/source-projection-sdk-VtYu5gBe/`，`runtime-before.json` SHA-256 为 `b5f5f251cd1e695dbfff52b323a34633303eb147a1ae83a7074f2aef7e8fe825`，`runtime-after.json` 为 `b7ab92aa447ed0b665c53aba8fc903641f95d80bd60877c654b860636cebec1e`；同目录 `cross-dialogue/before-after.json` 为 `f7296f36cc2433f52397a686c8e49c7131f714514660d93314759d21f93c0d8d`。

### 形成未完成时对混合长度来源的重排

24 使用 Travel 开发组 96 的真实前两条原文，分别为 2,407 和 152,254 字符。写入均在已接受状态进行，禁用外部形成与向量调用。以同一个确定性打分替身重放第二位旅客的原生查询及三个词面探针。空交付才尝试窗口的旧配置下，短来源四次均会入选，长来源三次命中检索但都因整体超预算落选。对应三次仍把 152,292 字符送给重排适配器，包含宿主的附加文本。来源没有命中的第四个请求只有短来源。

只把现有 `overflow.excerpt` 接到重排前，对已命中的超预算来源落地精确原文窗口。三个有长来源命中的请求均同时交付原短来源和长来源中的 1,600 字符区间。长来源对应的打分输入为 1,638 字符，第四个请求的交付一致。回执已逐字检查当前版本与原文坐标。使用固定阈值的词法筛选得到相同交付，本轮保留按请求预算判断的配置。该对照衡量交付和送往打分器的字符量，原生任务分数与真实重排时延另验。

24 原件为 `$B/receipts/travel-background-dev-2r6vHHUb/two-source-overflow-only.json`，SHA-256 为 `265eee085c9e42ea88cdc3f76119d3a9cd0316f968a9afa6ec8cb4bd38cf73f1`。早于这次诊断启动的原生轮 `$B/receipts/travel-background-native-OAVVxa41/run` 冻结 `b9def17` 的空交付回退。当前[后台候选配置](../examples/complete_background.toml)提供下一轮重排前摘录，两者保留各自装配指纹。

同一真实第二轮请求进一步使用共享 alime 重排。两臂各有一次两条正文的成功收件。旧配置交付 2,407 字符的短来源，新配置同时交付该来源和超长来源的 `[0, 1600)` 精确原文。完整 SDK 召回从 317.29 毫秒到 99.11 毫秒。单个配对仅说明这次请求的实际差异。辅助服务清单与本轮 Travel 原生对照一致。辅助服务未在响应中返回重排模型名，收件按请求模型和已核验的服务清单登记。原件 `two-source-alime.json` 的 SHA-256 为 `0f79324d116988113eaea264ee2edc01118d6e4a011154f0343b6811ce0fafa2`。

24 使用 `ecfbb2f` 对已归档的两条真实观察，通过原生 `/memory/add` 与 `/memory/wrap_user_prompt`、共享 Qwen/Conan/alime 做回环验证。152,254 字符来源写入等待 79.52 毫秒，随后的第二次原生查询耗时 251.77 毫秒并交付可定位的片段。召回后索引及画像处理器的偏移仍为 1，低于第二次写入的序号 2。可在形成和建索引完成前读取证据。结束截面记录 2 次后台生成尝试、1 次校验收件，停止调度后释放本轮实例。原件 `$B/receipts/travel-background-dev-6iduBita/native-prefix.json` 的 SHA-256 为 `3d33d7ba033d8f65c49292b2cc7f52f851c7364057eee02c6932f31d2ef93ca6`。这轮只重放原生前缀和记忆请求，完整双臂新运行在 `$B/receipts/travel-isolated-native-JzanJKZw/run`。

旧 `b9def17` 原生七人组在 Hy-Memory 第三位旅客之后形成输出截断，原生写入返回 502，本轮候选未运行。外部臂原件 `$B/receipts/travel-background-native-OAVVxa41/hy-state/receipt.json` 的 SHA-256 为 `79fa99b08008bf6520e7558d872818b36411837855dff246b7a9120ae5a8adca`。对照端已核验到 90 次 Agent 调用事件和最后一次 2,048 Token 上限的形成返回，原生 SDK 日志将该返回标为 `OUTPUT_TRUNCATED`。新运行在一臂传输中断后继续另一臂，失败运行的独立交付用于排障。

#### 独立原生运行的前三轮归档

新一轮 Hy-Memory 已完成其 Agent 轨迹，首个检查点有 210 条网关事件。完整组合从空状态独立执行，前三轮的已落盘上下文从本轮 SQLite、正文文件和原文坐标逐字重建，复核实际入模请求、引用版本及历史摘要。第二和第三次查询都在其最新来源进入事实、画像和向量消费者之前交付该来源的 `[0, 1600)`，同时保留已完成形成的事实等内容。

| 轮次 | 最新来源字符 | 提交等待（毫秒） | 在线召回（毫秒） | 本轮累计后台生成尝试 / 收件 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 2,407 | 80.96 | 101.71 | 1 / 0 |
| 2 | 153,240 | 84.02 | 543.62 | 5 / 4 |
| 3 | 152,792 | 36.71 | 459.35 | 10 / 9 |

检查点是同一旅行组的三个连续请求，原生 SPS、PS、SR 等待双方结算。记忆包装为非流式，未采集首 Token。回执 `$B/receipts/travel-isolated-native-JzanJKZw/native-prefix-archive-audit.json` 的 SHA-256 为 `7206df45605a7145b33dda4d8107bd36b63c3acc8931df679af493a379a2fc64`。逐题正文、模型实际请求和各层证据在同目录 `run/tasks/travel/` 下。

同一旅行组的七轮记忆请求已全部归档并从持久化库独立逐字重建。六条分别为 50,275 至 209,607 字符的新来源，在索引消费之前均交付本版本的 `[0, 1600)` 精确原文。各轮入模正文、引用、字符预算、实际请求和逐条历史摘要均一致。提交等待 P50/P95/P99 为 75.87/182.61/182.61 毫秒，在线召回为 685.93/1,077.86/1,077.86 毫秒，各七次同组连续请求，近秩尾分位为样本最大值。最后一次召回前后台生成累计 85 次尝试、84 次收件。原件 `native-seven-deliveries-audit.json` 的 SHA-256 为 `d0e81282f4621a237234ca5a0880aaf561c95a7a58f78dbe3cac095678d2e751`。

#### 组 96 七人原生对照结算

24 冻结版 `ecfbb2f` 的完整组合与 Hy-Memory **7/7 对共同有效，1 个独立组**。两侧 **SPS、PS、SR 均为 0.00%**，均为 0/7 通过，0 胜、0 负、7 平。总耗时 2,098.76 秒。双方共 420 次已核验的 Agent 响应，完整组合另有两次失败后的同请求重试。两侧都收到共享 Conan/alime 的实际响应。每位旅客均达到官方 30 步上限且没有生成可提交的最终行程。按同一旅客、工具名和全部参数计算，完整组合 512 次工具调用中有 449 次重复，Hy-Memory 1,112 次中有 17 次重复。下一轮优先区分 Agent 终止与取得行程后仍被判错的情况，并保持两臂同一官方协议。

`a177688` 修复失败重试缺少结束原因时的审计序列化，并把候选的后台形成收件与同步工作分开显示。用完成的真实回执验证后复算 **14 个原生判分**，分别记录完整组合和 Hy-Memory 的 Agent 收件为 **210/212** 和 **210/210**。报告复读显示候选写入同步处理器为空、最后一次召回前后台收件 84/85。原始运行保留在 `$B/receipts/travel-isolated-native-JzanJKZw/run`，独立 `native-final-audit.json` 与 `tool-termination.json` 在 `$B/receipts/travel-audit-retry-TL5f0GEL`，SHA-256 分别为 `671bd02d2faf48e1a5d53b082a7531d16d9b90baa1874bf84df47667e258fefb` 和 `d6cd68c9eced0677dda8201f59e3a6029dcc7dcb37ce0b6153af747fc083cae3`。

#### 末步禁用工具和明确收尾的冻结消融

以组 96 的冻结回执重新拼接原生模板、记忆和每步工具响应，完整组合 210 次、Hy-Memory 60 次请求摘要逐条一致。Hy-Memory 第 3 至 7 轮的日志只保留记忆正文前 2,000 字符，无法复原请求。实际比较双方第 1 和第 2 轮，并额外复验完整组合第 4 和第 7 轮。每个回放点都冻结在最后一次原生请求之前，后续工具结果和公开参考行程不进入模型。

| 最后一步处理 | 样本 | 可解析行程 | 完整通过 |
| --- | ---: | ---: | ---: |
| 原 `tool_choice=auto` | 6 | 0 | 0 |
| 保留定义并设 `tool_choice=none` | 6 | 0 | 0 |
| 不提供工具定义 | 6 | 0 | 0 |
| 不提供工具定义，追加明确收尾指令 | 6 | 6 | 0 |

前三种输出分别为六次工具调用、六次空正文、六次空正文，均核验同一 Qwen 的实际收件。收尾分支六次均正常结束，网关 HTTP P50 约 6.03 秒，范围约 3.83 至 8.20 秒。首两轮共 17 个变更约束，完整组合的输出命中 10 个，Hy-Memory 命中 0 个。完整组合独有的两轮共 9 个，命中 4 个。这些是官方槽位检查的原始计数，样本来自同一份已接触历史。后续旅客仍使用先前原生轨迹，反馈链没有被重跑，七人原生 SPS、PS、SR 保持原判。

24 回执在 `$B/receipts/travel-finalization-checked-IrDN1Q7W` 和 `$B/receipts/travel-final-instruction-Fd1Wv85G`。`finalization-offline.json`、`finalization-live.json`、`finalization-cue.json` 的 SHA-256 分别为 `7b95130f0cedc6d3430152a4fa7a65eacecfe09b82a709c30799c6da395dc742`、`e292b3de1d42a87f64024922a31f6f47470ceec36da38092fd6836385c6e5c55`、`3a3b18176b620d23451d999c2d2488dd45828edc4bb3cea4be73e102392f3508`。新本地归档会保存原生 Hy-Memory 完整返回及问题摘要，便于以后对称地复核全部轮次。下一次行动消融先独立跑完整组，报告原生协议和收尾介入的差异，评估对后续记忆的影响。 [运行入口](README.md#重放-travel-最后一步)

#### 连续组收尾与前次产物投影

24 已从空状态启动组 96 的七人双臂连续运行，提交 `716143f`，完整组合和 Hy-Memory 都启用末步收尾。前 29 步保持原生工具交互，第 30 步切到作答。最终计划及本轮实际工具观察交给原生记忆客户端，由后续旅客继续读取。首轮 Hy-Memory 第 30 步收到 957 字符的五日行程，网关 2.97 秒，产生该动作的工具调用数为 0。原生 runner 随后写入实际 145 条消息的工作轨迹，第二位旅客的召回从两条已提交来源取到一条起始行程记忆和一条工作记忆，完整返回已归档。第一轮中有一次网关超时，原请求重试后续行。运行记录为 `$B/receipts/travel-continuous-final-step-RFwEvdHc/run`，首轮交接审计 `first-reference-handoff.json` 的 SHA-256 为 `e2d107fed0944c85d1246872c0768b92370986a122572e187c842e28fe946839`，SPS、PS、SR 等待七人结算。24 上 266 项 SDK/HTTP 测试及 98 项评估契约通过，并从最新实现重新复现原生的 270 次请求。[连续运行参数](README.md#连续重跑-travel-收尾消融)

#### 末步收尾的完整七人组结果

24 的共享 Qwen、Conan 和 alime 对照已结算。七位旅客的两侧都提交了可解析的五日计划，7/7 对共同有效，来自一个连续组。完整组合的 **SPS 37.91%**、Hy-Memory 的 **SPS 0.00%**，差 +37.91 个百分点。两侧 **PS 和 SR 均为 0%**。完整组合逐位命中 6/11、3/6、3/5、1/3、2/9、2/7、1/6 项变更约束，共 18/47，Hy-Memory 为 0/47。18/47 是汇总槽位计数，官方 SPS 以原生评估器输出为准。此轮的两侧都启用同一个最后一步作答规则，轨迹独立发展。历史自然终止轮两侧均未交付行程，SPS、PS、SR 均为 0%。正式验证仍需额外独立组，以及足以区分规划协议与记忆收益的对照。

独立复判 14 个原生结果。完整组合与 Hy-Memory 的 213 和 212 次 Agent 请求尝试，各得到 210 次核验收件，包含各七次无工具终答。候选在线召回 P50/P95/P99 为 **0.96/2.12/2.12 秒**，共七次。该原生报告未采集首 Token 和完整交互延迟。发布的 `2879376` 回放修复按原生终答记录重建请求，复核了本轮 **420 份**实际请求摘要及工具数量。同一版本还复现旧回执中正文完整的 270 份请求，24 的 100 项评估契约通过。

主回执仍在 `$B/receipts/travel-continuous-final-step-RFwEvdHc/run`，`travel.json` 的 SHA-256 为 `8678f494beab534239c7995ef7ef8bf18247c4a11ee91edabe65d0454f618f78`。独立原生复评 `$B/receipts/travel-final-step-audit-vRLgVq9a/native-review.json` 的 SHA-256 为 `cc5ed48dcb24d26cb28c50748c7f05e2debe2bf52ac1f3f322e07c3d1a123ff5`。请求复核 `$B/receipts/travel-final-step-replay-fixed-9ryp5Tdi/input-review.json` 为 `b53c748081dbc6af5038ebcea10d991fb67d2880fb9f855981924e439377f367`，逐位槽位复核 `$B/receipts/travel-final-step-slot-audit-9QgMcHLf/slot-audit.json` 为 `125d0273b355abf5a37f6da15a2cdf20e9d860c3c6f77a243627d1ea4d6e75cc`。

另用三个冻结开发前缀评估 SDK 已有的 `json.fields` 与 `all.spans`。把此前单步收尾回放实际生成的上一位旅客行程填入原轨迹的顶层 `final_plan`，其余原文和下一位旅客的查询保持一致。这一步构造了有限的反事实历史。两臂共用完整组合、SQLite、48,000 字符预算和 alime，并在形成、建索引尚未运行时读取。原溢出摘录 0/3 完整交付此前的行程。启用字段组投影 3/3，原文区间逐条核验，空授权和显式空引用名单仍为空。两侧各有 3 次重排收件，召回为 103/135/214 毫秒对 91/100/165 毫秒。

固定下一位旅客末步之前的工具轨迹，只替换实际 SDK 记忆正文，使用同一 Qwen 和收尾指令。三个请求均来自组 96，关注变更约束的命中计数。摘录侧分别为 **5/6、2/5、5/9**，字段组投影为 **3/6、2/5、4/9**，0 胜、2 负、1 平，两侧完整通过均为 0/3。投影确实交付完整的前人行程，但同时缩掉了轨迹，多交付前人行程未转化为此回放的答题增益。继续保持完整组合现有装配。下一次候选优先评估保留完整产物和必要的工具依据，先核对两者是否同时送入模型。

补做仅追加前人原文行程的消融。固定基线中每条已选证据、顺序和工具轨迹，给同一来源追加经过 SQLite 坐标核验的 `final_plan` 区间，仍在 48,000 字符内。同三题变更约束命中 **3/6、3/5、4/9**，合计 10/20，相对原摘录 12/20 为 1 胜、2 负，无完整通过。`additive_outcome.py` 保留同次请求摘要，`additive-outcome.json` 的 SHA-256 为 `72270a64ccfe05472174d18a679d5937fe9679114f9477e9495921958c068838`。单独追加和字段替换都没有改善这次任务结果。后续配对需要验证何时前一位旅客的行程与当前约束相容。

原件 `$B/receipts/travel-outcome-projection-d4o47J3G` 包含 `replay-sdk.py`、`frozen_answers.py`、装配、隔离的 SQLite 和逐题回执。`sdk-projection.json`、`structured-trajectory.toml`、`frozen-answer-pairs.json` 的 SHA-256 分别为 `a2f2bf5466bbc6bf31be0117c685d4c06856423d0eef6568adca69e34db61a68`、`33471c3a876510c29b31b249cd63fe4d5065c61c65e965c2e1ca57036bfb8507`、`f989960c98e32e310684ac196a9e01c3bfb1feca42ed6f824e698e81845c3bf4`。

#### 终答前的完全重复工具返回消融

在已接触的组 96 重建两臂末步请求。仅移除由同批只读工具名、参数、返回和顺序共同确定的完全重复轮次。保留每批的第一次出现、不同返回、带正文的模型消息，以及未知或写工具构成的完整批次。原始来源及授权记忆正文均未改变。完整组合七份请求共去掉 268 条调用及其返回，消息正文序列化字符合计 **1,076,763 → 342,324**。Hy-Memory 只在第六份请求去掉 27 条。字符变化记录的是发送给末步模型的内容长度。

对预先选定的第 1、2、3、6 位旅客在两臂重答。完整组合四份输入都改变，命中变更约束 **14/29 → 13/29**，0 胜、1 负、3 平。Hy-Memory 唯一改变的第六份请求两侧均为 **0/7**，另三份上下文逐字相同且同分。16 份回答均为可解析的五日计划，完整通过数均为 0。完整组合四份请求的网关耗时中位数 **5.23 → 5.38 秒**。所有请求都使用同一 Qwen、末步指令和原生评分器。结果支持压缩重复正文，尚无答题质量或在线速度收益，保留为离线实验。

对组 96 完成的原生回执另做失分归因。以官方变更槽位为分母，只检查可识别的原文实体，交通使用航班号。完整组合 47 项的目标实体都能在各自请求的真实工具返回里逐字定位，其中 9 项也出现在记忆正文，最终命中 18 项。Hy-Memory 工具返回中逐字定位到 2/47，最终命中 0 项。名称或编号出现只证明该实体进入了模型上下文，无法单独证明候选满足时间、行程或其他约束。后续优先验证把已取得的证据与当前约束逐项对齐的能力，再复验是否需要扩大检索。

24 的原件位于 `$B/receipts/travel-exact-tool-replay-UAE3pHUd`。 `offline.json`、`live.json`、`live-review.json` 和 `literal-slot-evidence.json` 的 SHA-256 分别为 `832aaefc17db24f4382bb0286ff0a45341ced4a4a5b9051bc28625638fb2748b`、`221ac94c71184684b70667c9a7a8e557ff65606ea2c4e2559f25a4327548d9f3`、`b794561f10555221d8064024d70743de76dc3fda8aeccf226c166a2392d8b59c` 和 `312dca5cd4d81cf7766c228f4905f5dad2cc26ad5ed3dc2bf30d7a26fa394245`。复核重新核对 16 个入模摘要、收件、结果长度和原生槽位判分。`fad99b6` 在 24 通过 102 项评估契约。

#### 原生草稿复核与行程字段失分

`f975df8` 增加冻结草稿复核。以已接触的组 96 第 2、4、5、7 轮为固定样本。两臂各做一次原终答重跑和一次草稿复核。复核请求保留相同问题、记忆、工具观察及关闭工具的末步规则，只追加已提交的实际草稿与通用约束检查指令。原生评分及参考行程只用于结果复核。真实复核入口仅接受已接触的开发轨迹。

完整组合的已提交草稿、重跑和复核均命中 **7/24** 个变更槽位，逐轮为 3/6、1/3、2/9、1/6。Hy-Memory 三组均为 **0/24**。同一连续组抽取的四个样本中，两臂完整通过均为 0/4。全部 16 个新答复都能解析，已独立重建入模请求并复判。完整组合重跑与复核网关 P50 为 4.60 和 4.67 秒，Hy-Memory 为 3.64 和 3.39 秒。这组结果没有提供默认引入草稿复核的依据。

对组 96 原生回执的 29 个目标实体已进入工具结果、最终仍未命中的槽位，按官方相似度规则核对实际值和底稿值。11 项保留底稿值，9 项填了其他值，7 项留空，2 项把目标值放到了其他日期。Hy-Memory 的两项此类可定位错误均为填入其他值。后续先测试将当前明确变更绑定到日期和字段，再验证如何保留未变更的历史内容。

24 原件位于 `$B/receipts/travel-frozen-constraint-review-9AbLxvY0`。`live.json`、`live-review.json` 与 `visible-slot-outcomes.json` 的 SHA-256 分别为 `ab7d8094984b0ffa0c2181c6671fdfa8539625948800ba7d49ef1637eed2da3e`、`211079c9e902993e248468219277c737f79b50c2a22e5f206eb284bcf1e4af79` 和 `bf8eda25ca597ed4cee7f47e38297624508a5db0696562fd227962ed05c0af7a`。24 的 103 项评估契约通过。

#### 把终答变更绑定到日期和字段

`198cff4` 在已接触的 Travel 组 96 接回原提交草稿，要求两臂各生成七份 JSON 变更提案，每条绑定现有日期、字段、新值及原文引文。代码先核对引用，然后只改对应字段。无可用补丁时保留草稿，并留存校验状态。基线复用此前已核验的相同末步请求重答，重复覆盖的第 2 轮优先取最早一份。共复核 14 份新模型收件、14 份原请求重答和正式评分器的槽位判分。完整组合与其重答基线均 **18/47**，Hy-Memory 两侧均 **0/47**，全部无完整通过。

初次校验拒绝了六条提案。五条引用能核验为原工具表格行，行内有替换值的实体名以及价格或评分，格式上无法整段出现在替换值里。`6f8caf5` 继续校验整段引文出自原文，并允许替换值中的完整实体名与工具行匹配。用同一批提案做离线复算，六条中接受五条。四条仅重述同日期同字段的草稿值，唯一改动是完整组合的一个正确槽位被替换，结果为 **17/47**，0 胜、1 负、6 平。Hy-Memory 仍为 **0/47**。余下一条把第三天的晚餐要求当成午餐替换的证据，未通过字面校验。证据校验能验证实体名称出现在可见来源，后续还需独立核对实体是否满足当前日期和条件。SDK 默认与正式榜分沿用原有配置。

24 的 `$B/receipts/travel-evidence-slot-replay-PLTMBjCo` 保存实时提案 `live.json` 和配对复核 `paired-review.json`，SHA-256 分别为 `bd99ac5e685b6b9f337bccf1c083582a8d69173bb7a683a34fa9dc69e716e899`、`3ac7383d0f04503da5d8c14962322873793f32580cc5c22e94f7e985f1c2021a`。新规则离线复算 `$B/receipts/travel-verify-frozen-rows-xjX7weiD/frozen-patch-review.json` 为 `7e1693b195c1ebd5dfef157173ec51fafa19c8f97382340ce67205cd9f41f336`，无新增模型调用。24 的 106 项评估契约在两个提交均通过。

#### 从当前请求提取约束索引

`fa4416f`、`5c13ed6`、`5d9f869` 在 Travel 组 96 的冻结回放增加一次共享的约束提取。Qwen 只读取当前旅客的原始请求，把明确要求绑定到日期和字段。程序校验条件能在请求中逐字定位，保留整段原话供终答引用。记忆、工具结果、终答格式和评分器保持相同，参考行程仅在生成结束后参与复核。索引追加在终答请求，工具调用和返回沿用原轨迹。

初轮七次调用全部把 JSON 包在 Markdown 代码块中。严格校验回退到原请求，14 份终答请求摘要均与原件一致。切到同一网关的 JSON Schema 输出后，程序验证七次提取的 **53/53** 个显式日期与字段绑定，其中覆盖原生评分所含的 **47/47** 个变更槽位。提取网关 P50 为 3.12 秒，七次调用在两侧间共享。实时运行时如果让用户等待提取，这段时间属于在线开销。

| 记忆装配 | 同请求重答 | 追加约束索引 | 约束命中差 | 逐轮胜/负/平 | 整轮通过 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BestMemory 完整组合 | 18/47 | 23/47 | +10.64 个百分点 | 5/2/0 | 0/7 → 0/7 |
| Hy-Memory | 0/47 | 0/47 | 0.00 个百分点 | 0/0/7 | 0/7 → 0/7 |

七轮来自一个已接触的连续组，按轮次比较实际命中的变更槽位。两臂合计 14 份新终答与 14 份复用对照均经独立复核。SDK 默认沿用现有装配。此结果归入专项诊断。后续优先核查原生对照的初始行程交付，以及跨任务通用的派生证据保真。

24 的原件在 `$B/receipts/travel-constraint-schema-replay-xHZFSMht`。实时 `live.json` 和 `paired-review.json` 的 SHA-256 分别为 `6fe3739fb451e2594cdbb8d8138d21b561cff5573b60d9844a2e597a8263ccc3`、`f63c2a7af46c08b13ddf7b700c90700357052df3f3f8a0063c87b4489742a6da`。首轮原件在 `$B/receipts/travel-constraint-index-replay-czQExhHI`。24 的 107 项评估契约通过。[复跑入口](README.md#重放-travel-最后一步)

#### Travel 底稿交付核验

组 96 的冻结原生执行器在启用记忆时，以同一份 2,407 字符起始记录写入各臂。记录内的五日原始计划为 2,033 字符。首位旅客的非记忆提示只有原生规则和当轮请求，执行器关闭前序计划的额外注入。Hy-Memory 固定开源版工作器以 `pro`、LegacyReadPipeline、关闭图谱运行。起始写入走 Chat，日志按顺序记录 L1、提取、向量持久化与写入完成；随后发起的首轮召回成功，Chat 交付一条居住地信息，Working 与 Coding 各交付零条。首轮 98 字符中有 **0/30** 个底稿非空字段值的逐字或 JSON 转义匹配；完整组合 2,442 字符中为 **30/30**。两臂首轮各 30 份请求都能逐字重建并匹配网关摘要。长度本身不参与判定。该结果确认底稿在此 Hy-Memory 接入路径上未交付，开源工作器与公开榜单配置仍需另行对齐。

只读核对原 Chroma 文件的八条 L1_RAW。含底稿的那条原文合计 779 字符，仍含五日计划的 **8/30** 个字段值，其余七条为 0/30。适配器把计划作为历史 assistant 消息交给 Chat，固定 SDK 在保存原文副本时保留 assistant 正文的前 500 字符，写入提取器仍接收完整消息。普通 pro 搜索默认只公开派生层，L1_RAW 可通过公开原文接口显式读取。仅开启原文回读无法恢复这次写入时被裁去的 22 项字段。[Hy-Memory SDK 用法](https://github.com/Tencent-Hunyuan/Hy-Memory/blob/main/docs/usage.md)

独立底稿 188 在 `64e9b4d` 完成同一个原生 Agent 及双臂末步规则的全轨迹专项复验。5/5 位旅客、1 个连续组，完整组合 SPS **12.33%**，Hy-Memory **14.00%**，差 **−1.67 个百分点**；PS 和 SR 均为 **0.00%**。两侧各 150 次模型收件均根据实际入模重建，原生 10 个判分复算。完整组合在线召回 P50/P95/P99 为 **0.92/2.05/2.05 秒**，5 次。该底稿已登记进入已接触验证。两组方向相反，通用原生成绩和最强可比对照仍待验证。

24 的组 96 起始底稿交付审计位于 `$B/receipts/travel-full-context-control-SZflFBb0/seed-audit.json`，SHA-256 为 `2f4750a67659a91ee39b3a0bf9341b68f6a9e81d7eeaf7432ddc8b0505951583`。组 188 原件位于 `$B/receipts/travel-intact-new-itinerary-El8NGZ2f`，`native-review.json` 与 `input-review.json` 的 SHA-256 分别为 `4513f411b512d0973d4ed7d599d27d926e432b960def0924de15810f4149fc21`、`3a08d06e8b219de80377647c826567f7211ff738572d2047745fb7f23b0de226`。

同目录的 `hy-raw-field-audit.json` 只保存原文匹配计数和摘要，SHA-256 为 `43498025ae855041957351133c28870e6cbf21c52bd3db41f9e7c650bc2fbc09`。公开参照的 Travel SPS 为 59.04%，覆盖 270 个任务。这一公开分数与上述单组、同 Qwen 的专项诊断分别归档。[混元发布数据](https://memory.hunyuan.tencent.com/en/#engine)

探针结束后按整份底稿复核接触范围。验证分区的 7 份底稿中，组 188 对应的一份底稿及其 6 个变体组、39 位旅客全部计入已接触。最终测试的 8 份底稿、48 组、330 位旅客无接触。覆盖报告 `post-probe-exposure-audit.json` 的 SHA-256 为 `c9294b97aee0107c7db33ef7bba49b7e94125722aacdfa153b7d5e93d7e80902`。

组 96 使用同一原生执行器、Qwen 27B、关闭思考、冻结题序和双臂原有末步规则补跑 Full Context。原生基础线容量为 120,000 Token，独立从空状态运行，首轮 2,464 字符中含完整底稿。七位旅客全部结算。Full Context SPS **63.42%**，完整组合 **37.91%**，Hy-Memory **0.00%**。完整组合较 Full Context **低 25.51 个百分点**，较该 Hy-Memory 接入 **高 37.91 个百分点**。三臂 PS、SR 均为 0.00%。两次 300 秒网关超时均按原请求重试恢复，基线 182 次有效收件全部重建，7 个判分重新核验，运行用时 1,090.64 秒。长上下文使用原生容量，差值保留各臂预算属性。

Full Context 的审计原件在同目录的 `native/control.json` 与 `full-context-independent-review.json`，SHA-256 分别为 `ebc717baef032824a173e5c049517f00a8934368e14d4d2e369ee7a99210efe8`、`02037ebd75f9f1abe3d0b4c31173b360da252c4aac010db0339ee8a09b643932`。见[复跑说明](README.md#连续重跑-travel-收尾消融)。

#### 同一高级装配的跨任务验收

24 在 `0f75db6` 完成 LoCoMo 和 DBBench 各三道开发配对。两轮原生回执及调度器中的候选契约完全相同，配置 SHA-256 为 `edf15fe75e71c426e3c7ff39d0bae22c77220f76ef4e0c1a96880e6d033669a2`。共用 Qwen、Conan、alime、48,000 字符和 160 条候选上限。回执显示候选均由官方 Advanced 的同一共享模型工厂构建；DBBench 保留原生 SkillNudge + streamICL 的 FAISS 排名，LoCoMo 对照仅重答发布上下文。

| 面板 | Advanced | 对照 | 差值 | 同题范围 | 实测 |
| --- | ---: | --- | ---: | --- | ---: |
| LoCoMo | 3/3 | Cachly 发布上下文同 Qwen 重答 2/3 | +33.33 个百分点 | 3/3 对，0 无效 | 140.23 秒 |
| DBBench | 2/3 | 原生 SkillNudge + streamICL 3/3 | −33.33 个百分点 | 3/3 对，0 无效 | 57.01 秒 |

LoCoMo 复核 6 个模型输入、6 个判分及 12 次在线模型收件。DBBench 两侧各核验 11 次 Agent 生成，另核验 Advanced 3 次形成请求；独立 MySQL 复算六个判分和 22 个动作。此轮用于核对构造一致性和原生协议，不作组件收益晋升或最强竞品验收。24 原件在 `$B/receipts/travel-full-context-control-SZflFBb0/{unified-locomo,unified-db-native}/run`，交叉核验 `unified-advanced-audit.json` 的 SHA-256 为 `5409da7b5975e55e5e6f053ab63be658d307bca34f6687a3437f58dbd57e48da`，`db-native-replay.json` 为 `79b75e24cb104e5b66e65e649b635cd15d3b0bab2f166650af821a0f4caee2f5`。

`b8d5f80` 把官方共享模型工厂源码与 SDK 配置摘要写入冻结契约，结算时拒绝实际装配偏离。24 以新检查复算两份历史回执，实际 SDK 设置摘要同为 `6b25ff801d4db3a8f620f29b7dba00f916761b4e4f7b38844d7c0b7f3f7b63f5`，检查记录 `verified-advanced-settings.json` 的 SHA-256 为 `3c7728cc1b7f8c5e25b31355b04f39fd5590d0a083ac09bf73b711397e6b07f7`。108 项评估契约通过，历史成绩使用原执行提交。

两轮各三次在线召回。LoCoMo 的 P50/P95/P99 为 **0.86/1.30/1.30 秒**，从召回到完整答复为 **8.78/48.09/48.09 秒**。DBBench 的在线召回为 **0.16/0.17/0.17 秒**，端到端交互为 **5.49/9.20/9.20 秒**，任务后的形成或更新为 **0.68/1.06/1.06 秒**。各面板 `latency.json` 保留毫秒值和样本数。原生非流式调用没有首 Token 样本，高分位仅反映三次运行。

DBBench 唯一的分歧来自一条新增记录。两侧查看同一组表样例，Advanced 根据场馆推断应为客场，在对手名上添加了题面未给出的标记。竞品写入题面给出的对手名。两臂都读回了各自写入值，原生最终数据库状态只有竞品通过。三次画像处理均无新产物，第三题 Advanced 交付 14 条原始证据。该条差异定位到写入值的推断，现有证据不足以把差异归给记忆排序或记忆层。

#### 在预算压力下缩短已投影的原文

`8cda1dc` 扩展 `budget.compose` 的 `fit_min_chars`。来源的候选正文已由上游筛选时，组装器可以在单个获准区间中定位更短的窗口。核心根据原文重新截取并核对窗口坐标。回归用例验证带缺口的来源可以保留命中词，也验证组装器提议跨越缺口时会被拒绝。24 的 269 项 SDK/HTTP 测试与 108 项评估契约通过。[装配说明](../docs/guides/retrieval.md#在原排名位置尝试交付片段)

在 24 的已接触开发原件上比较旧版与新版截取。固定已排序候选、选材配置和来源版本，各试 48,000、12,000、6,000 字符。同一问题的两臂分配相同预算，两侧均启用 256 字符最小截取长度。FactCon 多跳前 12 个请求在三档均逐字一致。Travel 组 188 的 5 个请求在前两档逐字一致，6,000 字符档变化 1/5。该请求保留了之前因预算丢失的一个已核验来源区间，交付 **13 → 14** 条，字符 **4,526 → 6,000**，查询原词覆盖 **57 → 63**。全套共 51 对离线组装输入，原始预算下 17/17 对交付一致。压力探针只核对原文与计费，无新的原生答题分数。Advanced 默认仍使用现有选材。

24 的 `$B/receipts/projected-span-fit-49u865ay/pressure-replay.json` SHA-256 为 `1c82a21ce1d41b17d495ca5937f95f86f18ff5bc431ba2123aedb18753e09620`。同目录保留 `pressure_replay.py`、SDK 测试和评估测试原件。原 LongMemEval-S 与 LoCoMo 的两个 120 题 Advanced 回执没有投影来源候选，不能用来衡量这项区间变更。

#### 在真实查询和归档向量上复核 SQLite 批量计算

24 用 `ca077aa` 对合入的 `068afc5` 做独立组件复核。取 LoCoMo 3、DBBench 3、LongMemEval-S 6 个已接触的开发请求，DBBench 首次冷启动无候选，其余 **11/12** 个请求有可比向量。使用同一组 Conan 1792 维查询向量，对原始双精度 SQLite 副本和以相同内容重建的单精度副本计算余弦排序。允许范围由已归档候选引用冻结，候选数量 8 至 160，数据库原分块数 22 至 1,123。逐条核对来源引用排列及各自的原文分块区间。标量双精度和批量双精度、批量单精度在前 10 与前 160 的顺序及区间均为 **11/11** 一致。共有候选的最大绝对分数误差约 **1.55×10⁻¹⁵**。

每次预热后测三次 SQLite 检索，11 个请求各自中位数的中位数依次为 **269.43、51.08、34.54 毫秒**。该结果覆盖当前 Conan 归档的已授权候选与本机向量计算。完整召回、模型首 Token 和最终答题另行验证。24 的 `$B/receipts/projected-span-fit-49u865ay/real-vector-parity.json` SHA-256 为 `b5b0f207b7d741c5c7eb52093998ce24693571a10269f6ac9fdbbdd0a02f904e`，同目录保存只读原件上的复算工具。合入后在 24 又运行 **270 项 SDK/HTTP** 和 **108 项评估契约**。

同一合入版本在 24 复算 LongMemEval-S 的 119 个共同有效开发配对，其中 117 题有 216 条原话标注。固定初排和原 alime 相对顺序，重排深度为 20、40、80、160 时，前 10 项的标注命中依次为 **169、170、175、175**，前 50 项为 **198、198、200、197**。四档前 160 项均为 **213/216**。该诊断只比较排序前缀，真实小批重排的分差、组装、延迟和下游任务成绩需另验。既有 Persona 真正重排并原生重答的 80 条候选由 8/12 降为 7/12，官方共享配置继续使用 160。[原生重排消融](#24-persona-共享重排的候选条数消融)

24 的 `$B/receipts/projected-span-fit-49u865ay/longmem-rerank-depth.json` SHA-256 为 `83225e730395d0bd094cf4e60987ddd7bec7a4d240bb045763c3582e7cd9234d`。[离线复跑入口](README.md#分析向量耗时与重排深度)

### 先保留主要字段再补充完整操作记录

在 24 用 Travel 组 40 和组 70 的已接触公开轨迹回放，共 12 个原生请求。固定原排序、可见输入、48,000 字符预算及格式费用，独立重建原装配的 **12/12** 份入模正文及证据指纹。逐旅客去掉每次新生成的调用 ID 后，组 70 的 Advanced 262 次工具调用中有 **186** 次与同一旅客先前的请求参数和返回完全相同，Hy-Memory 的 898 次无此类重复。两侧均用完 210 个动作步骤，均未交付最终行程。直接去重只能解释其中一侧的重复行为。

`json.records.compose` 先保留宿主配置的主要 JSON 字段，再在剩余预算中加入查询相关的完整数组元素，保留原文绝对区间、来源顺序及权限校验。与分阶段样机逐条比对 **12/12** 份交付指纹一致。单阶段把头字段和若干步骤作为一整项计费时，组 40 会挤掉一份原先可见的底稿。先保留主要字段的配法保住了两组全部 12 份底稿。

| 公开开发组 | 完整入模的历史请求次数 | 去重后的完整工具调用与返回对数 | 回放累计正文字符 | 组装 P50/P95/P99 |
| --- | ---: | ---: | ---: | ---: |
| 40，5 个请求 | 5 → 15 | 0 → 24 | 13,395 → 180,940 | 0.01/0.02/0.02 → 29.66/58.14/58.14 毫秒 |
| 70，7 个请求 | 13 → 28 | 65 → 64 | 262,211 → 270,783 | 0.01/0.01/0.01 → 11.89/23.55/23.55 毫秒 |

完整配对按每次请求内的参数和结果去重，再对组内请求求和。两组均保持原判分，回放没有调用生成模型。组 40 交付显著增加，组 70 以更高的来源覆盖保留了相近的不同工具证据。需以原生下游任务验证这些额外记录是否带来决策收益，以及组装耗时对线上等待的影响。插件保留为显式配置，冻结的 Advanced 继续按原版本验证。

24 的原件位于 `phase1-frozen-winners-X21K24gP/json-record-composer-sdk-IaXd2bnU/`，`verified.json` SHA-256 为 `017106cd5561e1d73e4f5d72b02d988e9c39ff9e66818c498ad22c5f85fd7809`。使用同一目录的 `replay.py` 与当前 SDK，传入该轮冻结批次根及新输出目录即可复算。[插件接入与配置](../docs/guides/retrieval.md#用剩余预算交付完整记录)

### SQLite 批量复核版本与撤回

在线复核只在同一读快照中查询候选的精确版本、当前头和撤回状态。分批查完后按原候选顺序返回，保留重复引用。历史读仍检查当前头是否已经撤回。外部实时来源只有在当前快照仍未登记时才能使用本次临时引用。正文、声明及证据关系在引擎需要使用时再读。

24 从已接触的公开开发归档取出每份历史首个可用的融合候选列表，在 SQLite 副本上与 `9664261` 的原实现配对回放。当前版本模式和历史版本模式各 **14/14** 逐项一致。每个条件交替测量七次，表中的 SQL 条数含事务语句。耗时为这一项状态复核的 P50/P95/P99，单位毫秒。

| 开发归档 | 历史数／每臂计时 | 每请求候选 | SQL 条数 | 修改前 P50/P95/P99 | 修改后 P50/P95/P99 |
| --- | ---: | ---: | ---: | ---: | ---: |
| LongMemEval-S | 6／42 | 549–626 | 1,480–1,688 → 7–8 | 17.30/18.26/18.33 | 2.73/2.90/3.23 |
| LoCoMo | 6／42 | 509–667 | 1,020–1,336 → 6–8 | 12.89/13.52/13.61 | 3.08/3.32/5.37 |
| PersonaMem-v2 | 2／14 | 196–248 | 434–606 → 5 | 4.66/6.56/6.56 | 0.93/1.14/1.14 |

单引用复核的 P50 也分别从 0.080、0.034、0.035 毫秒降至 0.027、0.027、0.027 毫秒。两个 SQLite 连接的 WAL 检查将读取端的锁等待设为零。写入端撤回尚未提交时，读取仍拿到提交前的有效引用，提交后下一次读取返回空。回放覆盖原文与派生记忆引用，另用 SDK 回归覆盖跨批顺序、不同类型引用交错、授权、临时来源首次登记和撤回后拒绝旧版。整轮通过 274 项 SDK/HTTP 测试和 116 项评估契约。召回端到端、首 Token 和原生答题在各冻结在线轮次单独计量。

24 回执在 `$HOME/best-memory-eval/receipts/sqlite-version-batch-kLskxu79/`，`replay.json` 的 SHA-256 为 `48c14332cabe44806e0589e76f948c761dcf7b5343640673020adcdf30600568`。在该目录中执行 `cd sdk`，再用评估虚拟环境执行 `PYTHONPATH=src python ../replay.py` 即可复算。

### 对话入模正文的逐字重复审计

在 24 从冻结开发归档按路径顺序抽取 LoCoMo 8 份历史 40 个请求、LongMemEval-S 32 份历史 32 个请求和 PersonaMem-v2 2 份历史 32 个请求。用实际 SQLite、正文和区间重建交付，只检查来源正文中同发言者、逐字相同且至少 12 字符的条目。正文重复与否只用已交付内容判断，零模型调用。LongMemEval-S 的 3 个请求有 4 条重复，累计 4,078 字符，占该组交付来源正文的 **0.24%**。PersonaMem-v2 的 3 个请求有 3 条重复，累计 165 字符，占 **0.01%**。LoCoMo 样本没有符合条件的重复。七条重复均共享同一个时间戳。

这批回放未显示逐字去重能明显释放对话预算。继续保留有不同来源依据的事实和原话，优先复核低排名互补证据及已交付但判断错误的状态更新。结构化轨迹中的重复另按工具、参数及结果核查。回执在 `$B/receipts/dialogue-verbatim-repeat-q5Ez20fa/`，`audit.json` 的 SHA-256 为 `cad498405093df90ba444e17fdd94eddac963ca91ed8647b5499ebd9d26974ca`。

### 从原生独负题定位证据落选环节

24 从 LoCoMo 原生 MemOS OSS 对照和 LongMemEval-S 的 Maasv 发布上下文重答中，逐题重建 Advanced 的真实入模正文、出处和排序。只统计同轮对手答对且 Advanced 答错的题。标注原话仅在交付和评分完成后用于诊断。

| 开发对照 | 共同有效 | Advanced / 对照 | 对照独胜题 / 历史数 | 独胜题中标注原话已全量交付 | 标注原话未完整交付的环节 |
| --- | ---: | ---: | ---: | ---: | --- |
| LoCoMo，原生 MemOS OSS | 107/120 | 89 / 80 | 9 / 5 | 5/9 | 4 条已排序，在交付条数上限落选 |
| LongMemEval-S，Maasv 发布上下文同 Qwen 重答 | 119/120 | 105 / 109 | 7 / 7 | 2/7 | 11 条已排序，在字符预算落选 |

原话完整只说明标注部分已交付。状态判断、指代、时间和未标注证据仍可能影响作答。因此不能用检索覆盖代替原生任务得分。离线原件 `$B/receipts/dialogue-native-loss-audit-AkCfOhiW/audit.json` 的 SHA-256 为 `ecb40e224a584218524f5ae5e8c659ae32ea5beefcae094f1aa589f926104c68`，同目录的 `audit.py` 从实际版本和决策追踪复算。

固定候选、排名、原字符预算和 160 条上限，复算同一套 `rebalance.compose`。最多截短两条长来源，每条保留 1,024 字符。LoCoMo 可复现的 **118/120** 题逐字不变，完整原话保持 **145/173**。LongMemEval-S **120/120** 可复现，23 题交付改变，完整原话保持 **200/218**，其中独负题的唯一一处改动没有补回标注。组装 P50/P95/P99 从 **1.53/1.76/3.43** 增至 **4.46/6.17/10.07** 毫秒。两项均无模型调用。这一组截窗参数停止扩大验证，现有默认配置沿用。

截窗回执在 `$B/receipts/dialogue-wide-rebalance-0B05674y/`。目录包含固定的 `rebalance.toml`、与归档匹配的工厂及各轮日志。`locomo.json` 和 `longmemeval-s.json` 的 SHA-256 分别为 `4dcaa460c5b0c257c8ab05ed50e6c09443ca6fdc7f3cf2008aededccace528ea`、`a0a7b08b8a12a2542fc01d5329cf2b4eb640f31652c6b91053c2930cd644a8c3`。

在同一批可复现交付中对 `evidence_utility.compose` 做额外单因素消融。两臂均启用词项特异度。在实验臂中，若一个相邻词对恰有一个词命中查询，且此前入选的证据没有覆盖这个词对，就按本条候选中新词对的比例增加选材分。候选来自同一个固定排序池，字符预算、条数和其他参数均一致。与常规效用相比，LoCoMo 完整原话 **145 → 145**，组装 P50 **20.17 → 25.04** 毫秒。LongMemEval-S 完整原话 **202 → 201**，一题覆盖增加、两题覆盖下降，组装 P50 **128.42 → 173.17** 毫秒。LongMemEval-S 官方原组装的原话覆盖为 200，P50 约 1.67 毫秒。新增词对奖励关闭，未进入 SDK 或原生重答。

相邻词对样机与四份离线回执在 `$B/receipts/dialogue-query-adjacency-iW5ohPR7/`。同目录 `setup.py`、`ordinary.toml` 和 `adjacent.toml` 可在匹配工厂的隔离 SDK 重建这项实验。这里比较的是开发归档中的证据覆盖与组装耗时。

### 按原文中的查询词近邻重选证据

沿用带查询词特异度的组装器和冻结候选。实验臂仅对含有两个不同查询词且词距在 12 个词以内的原始证据作有界加分。词越少见、两词越近，分值越高。派生事实的评分、预算和条数上限沿用对照。策略只读取查询和可交付证据。两组均使用各自原生字符预算，本轮也保持各自的归档 SDK 和完整历史。

| 已接触的公开开发任务 | 可精确重放 / 计划 | 引用集合改变 | 独立原话条目覆盖 | 原话可读总覆盖（计入派生里的逐字引文） |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 118/120，8 份历史 | 5/118 | 145/173 → 145/173 | 145/173 → 145/173 |
| LongMemEval-S | 120/120，120 份历史 | 36/120 | 174/218 → 188/218 | 202/218 → 202/218 |

LoCoMo 的 118 题和 LongMemEval-S 的 117 题出现入模变化，其中大量只变了排列。LongMemEval-S 多交付了 14 条独立原话，均可在普通组装的派生证据里逐字读到。两项逐题核验，原话可读总覆盖上升和下降均为零。记录的样机组装 P95 分别为 376 和 539 毫秒，归档普通组装为 24 和 145 毫秒。这些耗时取自不同运行时段，包含当时的资源负载。模型生成和用户端在线延迟不在离线回放内。

按交付引用集合有变化的题逐历史轮取四道，两项均取得 **4/4** 个共同有效配对。24 用同一 Qwen 网关和原生评分，离线复核 **16** 个答题交换和 **34** 个生成响应。各面板两臂使用相同预算，LoCoMo 为 48,000 字符，LongMemEval-S 为 60,000 字符，均为 160 条。筛选仅使用引用集合是否改变和归档题序。

| 原生开发小样 | 普通效用组装 | 加查询词近邻 | 新方案胜 / 负 | 墙钟 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 2/4 | 3/4 | 1 / 0 | 280.50 秒 |
| LongMemEval-S | 3/4 | 3/4 | 0 / 0 | 128.25 秒 |

LoCoMo 的归档 Advanced 在这四题同样为 3/4。原生 MemOS OSS 缺少一题的有效判分，在其余三题上三种组装和 MemOS OSS 均为 2/3。LongMemEval-S 的归档 Advanced 和 Maasv 发布上下文重答均为 3/4。这次只观察到 LoCoMo 相对普通效用组装的局部收益。Advanced 默认沿用冻结装配，独立留出未使用。

24 的原件在 `$B/receipts/dialogue-query-locality-ep5qm4Jm/`。运行 `bash "$D/run.sh"` 以同一 SDK 样机重放，再运行 `"$HOME/best-memory-eval/venv/bin/python" "$D/verify.py" "$D"` 核对两侧的冻结候选和覆盖统计。设置 `D` 为该原件目录。独立核对文件 `verified.json` 的 SHA-256 为 `de96c1804547dab2c04bbd375f7be2fd5af3ad92fe19a300210ed1e3ff382446`。

原生本轮题单为同目录的 `*.selection.json`。LoCoMo 与 LongMemEval-S 的 `*.native-verification.json` SHA-256 分别为 `e13d48c619130512e8852b1d003dc048edd999febcca4b785cb79e9755fefcc0` 和 `312d142b179ec6d17c817d07b73b8e44bced9b38748662f9b5c37302cd663994`。

### 沿已选关系补交父事实的原话

`source.lineage` 增加可选的 `quotes_only`。在交付补查阶段启用后，只用剩余的字符和条数预算补交带精确区间的引用。对于画像变更及例外等派生关系，核心沿已核验的父版本取原话，按当前读或历史读的规则复核权限、来源和撤回。[接入配置](../docs/guides/retrieval.md#从已选关系补交父事实的引文)

24 在三份已接触 LoCoMo 历史的 SQLite 副本上，以每条已形成的关系作为唯一检索锚点。122 条关系均可回读，补齐两个原始来源的关系为 **122/122**，全部 **244** 条引文逐字与父事实登记的区间一致。用有无该补查插件交替计时，SQLite 回放的召回 P50/P95/P99 由 **0.77/0.80/0.89** 增至 **1.16/1.22/1.63** 毫秒。回放未调用生成、向量或重排服务。

原生三题的冻结交付全部逐字复现，补查没有改变任何一题。没有关系入选的请求已用到只剩 11 字符，另外两题合计入选 13 条关系，但都达到了 160 条交付上限。该插件可满足需要显式引用原话且有交付余量的请求，Advanced 默认及冻结的在线对照仍使用原装配。这组回放尚无原生答题收益。24 上通过 275 项 SDK/HTTP 测试和 116 项评估契约。

在达到条数上限的两题上离线预留两个引文位置，保持原字符预算和 160 条总上限。两题均用两个逐字引用替换原交付尾部两条证据。四条引文中有一条的原话已在原上下文中，完整标注覆盖分别保持 2 条和 1 条。没有发起原生重答，也没有把预留位置纳入 SDK 的默认排序。`reserve-probe.json` SHA-256 为 `a53b33bc8b67f2c5cd68c4460e974d8db33577b847290f3a7cd74d2c21c9d0bb`。

复算位于 `$HOME/best-memory-eval/receipts/parent-quote-delivery-dSFI6JFl/`。其中 `replay-final.json` 的 SHA-256 为 `6a5755c68bed6bf0b58ab68b333666f91cbcb91537ac0ba4de127037455293e0`。使用目录中的 `sdk/` 和现有评估虚拟环境执行 `PYTHONPATH=src:benchmarks python ../replay.py` 可复算，脚本读取原始归档的数据库副本并将统计输出到终端。

### 让画像变更的另一端事实独立参与选材

`profile.updates.expand` 可选启用 `include_counterpart`。命中变更或例外的任一端时，除关系本身，还把另一端的精确事实版本送入重排及预算组装。通过本次检索独立命中的事实仍使用自身的检索依据。仅靠关联补查入围的事实以该关系作为依赖，在排序后继续核对授权、版本和撤回。测试同时覆盖来源锚点、事实锚点、白名单和排序中发生的关系修订。[接入配置](../docs/guides/advanced.md#由原话补查变化和例外)

在 24 的三份已接触 LoCoMo 历史中，85 条变更和例外关系共验证 170 个双向关系端点。以事实和原文作为锚点各独立回放一次，各 **170/170** 提出正确的另一端版本。另有 37 条未判定为变更或例外的冲突关系，按原规则留存。两臂各执行 340 次扩展，无模型调用。扩展耗时 P50/P95/P99 由 **0.49/0.68/0.97** 增至 **0.66/0.86/1.26** 毫秒。

对原生三题的冻结组装池回查发现，入选的 13 条画像关系中，10 条至少有一端事实未独立入模。这 10 条关系的两端事实均已经在原候选池。启用补查只在另一道题新增一个候选，本轮测量不包含新重排和判分。这一结果优先指向选材和证据呈现，插件保留选配。24 通过 275 项 SDK/HTTP 和 116 项评估契约。回执在 `$HOME/best-memory-eval/receipts/profile-counterpart-8Ua9s7Ms/`，`replay.json` 的 SHA-256 为 `8bda4589e7a70d71047946d002619db0399f21d31fc7a207c7cb96bf06c8fa6f`。

两道已选画像关系的 LoCoMo 开发题做原生重答。保留原证据集合、顺序和预算，用规范的关系正文格式增加两个父事实的原文观测时间。两题分别涉及 10 条和 3 条关系，实际交付增加 1,020 和 306 字符，两臂的引用完全相同。Advanced 原交付和日期候选均答对 **1/2**，**2/2** 对有效，0 胜、0 负，来自两份已接触历史。两题的答案文本都变化，四个答题交换及八次实际生成收件独立复核通过。双臂重答和判分耗时 84.25 秒。观测时间与业务有效期保持独立；该小样未显示答题收益，继续作为宿主选配。

24 回执在 `$HOME/best-memory-eval/receipts/profile-relationship-time-native-gXnLrIOz/`。计划、答题和独立复算的 SHA-256 分别为 `0c7c482f8d8f816ee5f0053c71636fa10fa03ca56e91d5ce3bec6594bb09ff7c`、`29389aa27222744e6de79efd58075c494b31f6e5f249574a019d4c66dc300c7a` 和 `8a4ced9258737d94418f82244f437c640e14b6cbae92ddf3dacf94c10de2f562`。同目录 `replay.py --verify-only` 可使用冻结的 SQLite 快照和原生评分器复算，无需模型凭据。

### 允许补查未解决的自述冲突

`d47f269` 在同一 `profile.updates.expand` 插件增加 `relations` 配置。显式选择 `conflict` 时，冲突记录和两侧自述可通过原有父版本索引参与召回。插件保持形成时标注的冲突语义。实际交付继续核对来源、父版本、授权和撤回。24 通过 278 项 SDK/HTTP 和 119 项评估测试。[宿主配置](../docs/guides/advanced.md#由原话补查变化和例外)

在相同三份公开开发历史复算 37 条已有冲突。事实和原话两种锚点各验证 **74/74** 个方向，均提出正确关系及另一端精确版本。原有变更与例外的 **340/340** 个方向也保持一致。然后按现有开发清单固定 15 个实际请求，两种装配共用旧库、预算、候选流程和真实 Conan/alime。两次召回回放中，各臂的 15 份最终上下文摘要均与自身上一次一致。启用冲突后的 2 条另一端事实进入组装，均未交付，新增冲突关系 **0/15**。两份最终上下文发生变化，其中一份更换了引用，另一份保留引用集合。此时的变化只能归于候选集改变后的重排与组装。

在同一 15 个请求，另把冲突扩展放到交付后，仅使用剩余预算。原选材和上下文全部逐字复现，新增证据 **0/15**。两种扩展均保留按需使用，官方 Advanced 默认沿用现有装配。前置扩展回执 `profile-conflict-measurement-7GOn1Wl8/replay.json` SHA-256 为 `1e01fb7ea75ac9b0afd6f086dd843f646092fec73872a940ef8a8f50080a8bcd`，带组装追踪的 `profile-conflict-assembly-audit-AYYYy0iO/replay.json` 为 `fef08116709c61cc0fbb942fc1d55b0ac243951d181f27d64d4bf5befa9a9a01`，余量扩展的 `profile-conflict-residual-budget-PEgReBWA/replay.json` 为 `819e689fb471da5e0e4738c93028d048d893101484cd29fbcb30800731b9884b`。

对两份稳定改变的上下文做原生配对，两臂沿用原始 Qwen、提示、输出上限和裁判。变更及例外组 **2/2**，增加冲突组 **1/2**，0 胜、1 负。唯一退化发生在更换了引用的那份上下文。另一份只变更上下文呈现，两侧均答对。未使用答案选择重答样本。四个答题交换和八次生成收件已独立复核，原生运行墙钟 **36.90 秒**。结果只说明这两个发生交付变化的公开样本，保持官方 Advanced 装配。回执 `profile-conflict-native-mLXWVsza/verification.json` SHA-256 为 `cd1f8b0b32a5a09f82ee0681df5bbd29aaf2f1b0411e036924c601d94a570cda`，`score.py --verify-only` 使用同一回放目录离线复核。

### 用相邻原话辅助重排

在 24 从三份 LoCoMo 历史和六份 LongMemEval-S 历史重开原 Advanced 的持久化副本，冻结各六道公开开发题。两臂共用 Conan、alime、检索池和预算，逐题核对融合前后的候选摘要。候选的重排输入增加同会话、序号连续且已经通过权限与版本复核的相邻原话，每侧至多 256 字符。交付仍使用原始证据与同一组装规则。[配置方式](../docs/guides/retrieval.md#用上下文重排已通过复核的证据)

| 面板 | 完整交付的标注原话 | 原生答对 | 在线召回 P50 | 有效配对 |
| --- | --- | --- | --- | --- |
| LoCoMo | 7/9 → 7/9 | 6/6 → 6/6 | 1.41 → 1.60 秒 | 6/6 |
| LongMemEval-S | 13/14 → 14/14 | 5/6 → 5/6 | 3.37 → 4.47 秒 | 6/6 |

普通重排逐一复现全部 **12/12** 份原归档上下文。LongMemEval-S 补齐原先因字符预算遗漏的第 100 名用户原话后，该题仍未把语言交流偏好用在推荐里。两臂所有 **24** 次原生答题交换已按同一题面、模型和裁判复核。沿用 Advanced 默认重排。回放 `contextual-reranking-compare-LW5PJtY5/replay.json` 的 SHA-256 为 `5b0604dc9173cbad9967f11383bc260e139da872e29bd5c60863708c21dc3f9b`。原生回执 `contextual-reranking-native-D9d4cgo2/` 下 LoCoMo 与 LongMemEval-S 的 `verification.json` 分别为 `574d875a63dde01159773f9fbf30078188bbd54d5e1c65a6592fdc41cb573c57`、`a35b9f8fe3edb8ab29c0fee0e6be39582b170b49f7362bf4d5be727a2f708ad2`。

### 在三份完整对话上复验交付条数

从 LoCoMo 三份已完成候选归档复算 **453** 道冻结公开开发题，**435** 道可精确重建旧交付。保持已排序候选和 48,000 字符预算，将条数上限由 160 提到 320，完整标注原话从 **517/625** 增至 **545/625**，完整覆盖题数从 **352** 增至 **369**，组装 P50 由 **0.50** 增至 **1.71 毫秒**。同一变量对 LongMemEval-S **120/120** 道开发题的上下文不变，完整标注原话均为 **200/218**。此轮复算未调用模型。原版 SDK 工厂摘要校验通过。

回执 `dialogue-item-limit-verified-zoECiIkj/`。LoCoMo `locomo.json` SHA-256 为 `82b3b156b754827d40ef07bb13887d49aa5a3ca74ce60ae85fd78c00df06e518`，LongMemEval-S `longmemeval-s.json` 为 `da3bacb42c55f81fe131e21b9157679483b1a3cf9b84a3f5faaa477300f4f21e`。

按同一题序从每份 LoCoMo 历史取后续两题，排除前一轮重排消融的六题。六个原生配对均有效，两臂均 **5/6**，逐题一致。12 个原生答题交换及原裁判结果已复核，原生墙钟 **134.22 秒**。入模原话增加与原生答题收益分开记录，当前正式装配继续用冻结预算。回执 `locomo-item-limit-native-verified-CthBbmfg/verification.json` SHA-256 为 `f4151c05b53967cc63b246e273fa9ee4f7a29490aab79a30c79e2c94fe92c4cb`。

### 将已选原话与派生证据相邻交付

`6706f5a` 增加可选的 `lineage_order.compose`。现有选材器先确定入模证据，再将一条派生证据与已入选、未被其他派生证据引用的全部精确原文版本相邻交付。只使用已通过复核的完整原文，保留组内相对顺序、已声明的交付组和位置相关预算。24 通过 279 项 SDK/HTTP 测试和 119 项评估测试。真实回环用 HTTP 观察并撤回合成原文，启用插件后的 SDK 和 HTTP 入模证据逐项相同。撤回后两侧均只留下无关来源。[插件接入](../docs/guides/retrieval.md#将已选的派生证据和出处相邻交付)

| 面板 | 可复算题数 | 顺序变化 | 完整标注原话 | 组装耗时 P50 / P95 / P99 |
| --- | ---: | ---: | --- | --- |
| LoCoMo | 435/453 | 0/435 | 517/625，两侧一致 | 0.531 / 0.553 / 0.580 → 0.617 / 0.641 / 0.698 毫秒 |
| LongMemEval-S | 120/120 | 114/120 | 200/218，两侧一致 | 1.556 / 1.821 / 3.918 → 1.822 / 2.228 / 3.581 毫秒 |
| PersonaMem-v2 | 109/109 | 101/109 | 用户原话 80 条，助手原话 92 条，两侧一致 | 分历史见回执 |

LoCoMo 和 LongMemEval-S 用同一冻结候选和组装配置复现原 Advanced 的交付，对齐引用、正文区间和字符数。PersonaMem-v2 的对照使用当前 Advanced 的组装配置和四份已接触历史中的冻结候选，两侧保留相同引用和正文区间。以上回放均无生成请求。

在发生顺序变动的 LongMemEval-S 样本中，按冻结顺序从 6 份已接触历史各取 1 题做原生配对，避开此前重排小样。相同 Qwen、题面、预算和原生评分下，两侧均 **5/6**，有效 **6/6**，0 胜、0 负，答题和判分墙钟 **45.33 秒**。12 次实际答题交换和 24 份生成收件可离线复核。此轮没有观察到答题收益，插件保留选配。

24 根目录为 `$HOME/best-memory-eval/receipts/phase1-frozen-winners-X21K24gP/`。回放位于 `lineage-order-screen-wYwEio3y/`，`locomo.json` 的 SHA-256 为 `9828346eb3e5864379b082e6eabb8aaec3181d336cb93f252cfe753428ee1972`，`longmemeval-s.json` 为 `cd6be6f5320feded115786e3993e2f1008069c7d1fa7b5e63b2e9f78c34de258`，`http.json` 为 `d4c98da795b12bc939e77c597a15e7456e6ba6513e219a7489800e5e2e7f40c9`。Persona 的 `lineage-order-persona-5H1DdDib/evidence.json` 为 `d72e895353ba1c716eea0e90a6147efc123f4570d55412d141cd37910663ca47`。原生回执 `lineage-order-native-NssSZHi4/longmemeval-s/verification.json` 为 `c3c4bb36d037693136d4b991e673f3e93e676d751e511c35a0a0163694398b6b`。可在原生目录执行 `score.py longmemeval-s --verify-only`，按回放目录中的 SDK 版本配置 `PYTHONPATH`，无需模型凭据。

### 按本次业务条件交付适用事实

`2288c94` 将显式业务属性接入普通召回的 `fact.resolve.compose`。组装前先排除条件未满足的单断言事实，再用已有冲突策略选择适用版本。按班次、表版本或使用场景区分例外时，宿主可启用 `fact.latest` 的 `prefer_specific`。组装追踪同时区分 `fact_condition` 和 `fact_version`。现有 Advanced 默认保留。[配置和调用方式](../docs/guides/evolution.md#在召回组装时解析已入选候选的事实冲突)

24 用真实 HTTP 和 SQLite 核验了省略属性、显式空对象、日班和夜班四种请求。SDK 与 HTTP 的证据逐项一致，视图中按召回命中触发的注入规则选出了同样的适用值。限制到单个不适用引用返回空，越权空间返回 403，非字符串属性返回 422。本次没有调用模型。279 项 SDK/HTTP 及 119 项评估测试通过。回执 `recall-business-conditions-aU10KMA8/http.json` 的 SHA-256 为 `77c2ef6c8f296438a19fb964df78320320880851b167e82bb9ad0d8efc5f986d`，位于同一 24 批次根目录。

同一合成语义库中，开放召回和带夜班属性的召回交替测量，各 100 次。SDK 的 P50/P95/P99 为 **1.072/1.101/1.114 → 1.078/1.102/1.124 毫秒**，HTTP 回环为 **3.457/3.581/3.628 → 3.412/3.613/3.642 毫秒**。仅计入 SQLite、本地检索、组装与 HTTP 传输，场景不包含模型生成。回执 `performance/performance.json` SHA-256 为 `ca346a9e26929764475c89c205339071f9627076e62bb7101d1a49cd17f4624b`。

LongMemEval-S 的一条已接触原生独负题中，Advanced 完整交付了两条标注原话，但回答选用了带较晚来源时间戳的旧计数。该题的会话列表顺序和来源时间方向相反。对冻结开发面板的 120 道题只读核对发现，76 道有多个标注来源会话，其中 12 道存在这种顺序倒置。21 道知识更新题都标出了多个来源会话，其中 1 道倒置。该审计只度量数据排列与记录时间的差异，业务生效时间仍需由来源或宿主明确提供。普通条件召回的接入证明来自合成的业务场景，效果尚需真实业务属性及下游作答验证。回执 `recall-business-conditions-aU10KMA8/temporal-audit.json` 的 SHA-256 为 `e2b4c9b3aaba0c2f376d5ced869c9cf1867752b61b232238d4d1094d0bb05ea0`。

### 从原文形成业务有效期

`132dbab` 给已有文本事实提取插件增加可选的 `extract_validity`。SDK 核对半开区间的两端是否出现在同一精确引文，再保存业务有效期、来源观测时间及版本。支持带时区的 ISO 时间戳和配置时区后的 ISO 日期。同值的两个不连续有效期保留为独立事实。24 通过 280 项 SDK/HTTP 测试及 119 项评估测试。[形成配置](../docs/guides/formation.md#从同一引文提取业务有效期)

24 用同一 Qwen 及相同的三份合成业务来源，分别用来源时钟和正文生效区间形成事实。两侧各有三次模型调用和三份有效收件。比对六个独立查询时点覆盖了延迟补录、两个边界和带偏移的起点，同一事实在多个时点被查验。按冻结短值逐字比对为 **0/6→1/6**，模型保留了 PDF 和 JSON 后面的名词，逐字分数因此较低。另以明确应交付的来源逐项复核，显式更正策略为 **1/6→5/6**。唯一剩余差异发生在临时覆盖窗，模型提取的旧值为 `PDF`，旧记录值为 `PDF report format`，两条依据都被保留。用同一份持久化内容切换为声明单值的 `fact.latest`，来源匹配为 **2/6→6/6**。重开右臂 SQLite 后，六个时点的真实 HTTP 召回与 SDK 证据完全一致，复核与重开均未调用模型。

形成墙钟为 **3.06 秒**和 **142.12 秒**，后者含约 **138.60 秒**共享准入等待。实际网关用时分别为 **0.68–0.89 秒**和 **0.99–1.21 秒**，每侧三次，未估算稳定分位数。原始结算 `quoted-business-validity-Tae3qScT/live-skNDlvn8/summary.json` 的 SHA-256 为 `11591d7b6d1d8aec6d1e1f106ed0710631574c9fe01b689cdcb347a49191d751`，`verified.json` 为 `781ad7fd95ca30831b60a6877c4e314fb9d371aa4a1ddcfec43252c9fe96a493`，`http.json` 为 `17b83f472d02e292c6c4d7934c6899fd1b895f28d87073f47ae1a2eecfa273eb`。

冻结的 LongMemEval-S 120 道公开开发题中，218 条标注原话没有匹配当前支持的日期字面量。知识更新子集为 21 题、42 条原话，匹配数也是 0。该项是标注原话覆盖检查，合成查询收益尚无原生答题验证。产品保持选配。回执 `quoted-business-validity-Tae3qScT/literal-coverage.json` 的 SHA-256 为 `bd52149b57c557de0755bc4fd9c6668bef0465b50268ce95ed48e925b9e120e4`。

### 依据业务词表匹配更正值

`95264d6` 在模型事实提取中支持按谓词配置值别名。SDK 先按精确原话核对提案中的现值、旧值和坐标，然后才映射到规范值。未声明等价关系的另一种写法仍以原值交付。这一配置与事实采用的业务有效期相互独立，不改变默认 Advanced。[词表配置](../docs/guides/formation.md#用业务词表归并同一事实值)

24 对同一组三份合成业务文档请求 Qwen 三次，冻结三份经过网关校验的模型提案。第二臂只改词表，逐一校验提案的原请求摘要，零新增生成。六个时点的显式更正策略按应交付的原文来源从 **5/6 到 6/6**，短值逐字匹配 **1/6 到 5/6**。临时覆盖时点移除了已被更正的 PDF 事实，覆盖结束后旧值恢复。未登记别名的 `JSON report format` 保留原文。重开 SQLite 后，SDK 与真实 HTTP 的六次召回逐项一致。280 项 SDK/HTTP 及 119 项评估测试通过。

运行在 24 的 `phase1-frozen-winners-X21K24gP/quoted-value-aliases-n9jjGE1S/live-sBvObUsJ/`。原始摘要 `summary.json` SHA-256 为 `3deaf960570adbf60c03dc49a065b4ce2c7d9a40d18e682d7f5a448bcb334fdf`，`frozen-proposals.json` 为 `b5b4d205b857756ccd3c3dc206c05529da9b1c76d7c7b2def28e557115000200`，`http.json` 为 `17b83f472d02e292c6c4d7934c6899fd1b895f28d87073f47ae1a2eecfa273eb`。该试验只检查可配置业务词表的形成与读取。

同一 LongMemEval-S 公开开发题单另做相对日期的表层扫描。218 条标注原话中有 28 条、涉及 17/120 题，含当天、昨天或明天一类表达。另有 5 条、涉及 4 题，含相对星期表达。21 道知识更新题分别命中 2 题和 3 题。扫描未命中把这些表达直接写成事实生效边界的模板。这个统计只检测字面形式，无法据此确定业务时间或有效期。结果保存在 `relative-date-support-audit-HmzJk39T/relative-audit.json`，SHA-256 为 `74f8da5d39cef4996d960b06829a3e5f5692655de9d0cee883c6b17c1d7f117b`。

### 对照原生两侧入模证据

`897caab` 扩展原生开发回执审计。MemOS 文本从评分摘要所绑定的检索原件取回，逐题比对实际入模摘要和预算。Advanced 的原文仍从存储和交付坐标复原。按相同词界、空白及大小写规则比对两个已入模上下文。用同一原件运行原有参数，新旧结果字节相同；换成修改后的 MemOS 检索文件时，摘要校验拒绝继续。24 通过 280 项 SDK/HTTP 与 120 项评估测试。

| 开发范围 | 共同有效 | 标注原话字面命中，Advanced / MemOS | 参考答案原样出现，双方 / 仅 Advanced / 仅 MemOS / 均无 |
| --- | ---: | ---: | ---: |
| LoCoMo 三份历史 | 385/453 | 445/521 / 0/521 | 95 / 51 / 37 / 202 |
| LongMemEval-S 十二份历史 | 12/12 | 23/24 / 0/24 | 5 / 1 / 1 / 5 |

LoCoMo 的 22 道 MemOS 独胜题中，9 道已向 Advanced 完整交付所有标注原话。其余题中，审计记录的 13 条漏交原话都在条数上限处落选。双方均错的 32 道题有 20 道完整交付标注原话，其中独立的字面统计有 4 道两侧上下文都包含参考答案文字。LongMemEval-S 唯一由 MemOS 独胜的题，两侧都包含答案字面，Advanced 仍选择了另一个有来源时钟支持的旧状态。逐字出现只度量文字覆盖，无法判断压缩内容是否语义等价或最终回答是否采用了它。

24 回执目录为 `paired-native-evidence-WUHMbjDH/`。其中 `locomo.json` SHA-256 为 `f414d14bc2153a3421b4e02b7f5fd906ac13fb29efe35fb25059e097098f3d81`，`longmemeval-s.json` 为 `b1982290dd024f2582445b77f55092c1b4e8359aa38b22d64a418ff7c1ce68eb`，`locomo-outcomes.json` 为 `ce134cbf72e46803ba606917b87270c8975ea0c437c0577a157cc7efa44517a3`。这些统计不发生成请求。[复跑入口](README.md#原生-memos-对话配对)

### 发言人参与 LoCoMo 初排的单因素筛选

通过记录中真实发言人的姓名是否出现在题面选取开发问题。同一 SQLite 库、全文、可见范围和语义派生记录保持一致，只比较正文 BM25 与 `speaker.bm25`。24 道题含发言人姓名，7 道题未出现此类姓名。姓名组的前 20、40、160、640 条标注原话分别为 **15/35→17/35**、**18/35→22/35**、**23/35→25/35**、**32/35→35/35**，样本中各档均未观察到漏掉原有标注的题。无姓名组的候选次序逐题一致。姓名组词法查询 P50 **48.69→51.97 毫秒**。这里仅比较单通道，向量、重排、组装和原生答题需要另测。

词法回执 `locomo-speaker-channel-zpkc4xkl/results.json` SHA-256 为 `c6bcb766f1b40184e7bc1a8acff3de0592d774412be0ed84de83fa7bd1979dde`，`plan.json` 为 `6157d4b0f9fcfdbe90773ee85d0569728f0af9fb27661d61fc4605283c5ec119`。[通道配置](../docs/guides/retrieval.md#让发言人参与全文检索)

三份历史各按冻结顺序选 3 道姓名题和 1 道无姓名题，用原索引、Conan、alime 及原字符和条数预算运行混合 SDK 召回。对照组逐字复现 **12/12** 份原生交付，开启发言人词法通道后有 **9/12** 份上下文改变。两臂完整交付均为 **13/16** 条标注原话，逐题覆盖一致。在线召回 P50/P95 为 **682/897 → 727/1006 毫秒**。这轮只调用共享辅助服务，生成次数为零。回执 `locomo-speaker-sdk-replay-JmiY6jbp/replay.json` SHA-256 为 `f2196cca84f162e92377fd27b856584f4630e833cea8239b278e47f3294df941`。对九份改变输入的题已启动原生答题，逐题校验并复用已独立复判的原 Advanced 回执，按原模板和同一 Qwen 发出候选答题和裁判请求。计划在 `locomo-speaker-native-Z6xliScf/locomo/plan.json`，SHA-256 为 `2df695dd349e98f943029a8f26e7a20cbc3f3b0b76ab6ab9824ff48a5b2be3ff`。这轮属于公开开发消融，当前 Advanced 默认保留。

九道交付发生变化的题已完成复核，**9/9** 对有效，正文通道 **8/9**，发言人通道 **7/9**，0 胜、1 负，差 **−11.11 个百分点**。重新核对两侧 18 份答题交付和 36 份模型收件，其中对照侧 18 份为原归档收件，候选侧 18 份为本次新请求。运行墙钟 **505.64 秒**，含共享准入等待。发言人通道继续按需使用。原生回执 `locomo-speaker-native-Z6xliScf/locomo/native.json` SHA-256 为 `ec3429752e14633be6df61b3f895c29f26665ef525c51adec6083e894e5f8be5`，同目录 `verification.json` 为 `954d9308423d12397ded7f576cd844cf46351fd2b25beed43e36102327f1ea64`。

### 精排短名单与原话交付

沿用上述 12 道 LoCoMo 开发题，观测真实共享交叉编码器收到的短名单。两臂分别逐字复现此前各自的 SDK 输出。16 条标注原话中，词法命中 **15→16**，向量和融合均为 **16→16**，进入精排均为 **13→13**，完整交付均为 **13→13**。三条漏交原话的融合位置分别由 **290→259、260→271、251→315**，始终在前 160 项之外。三份历史的 **385** 道原生有效题也从归档独立重建了精排输入及尾部相对顺序。**76** 条漏交原话均在前 160 名外，其中 **42** 条在第 161–320 位。除原话坐标外，统计还逐题核验了候选引用和已归档的入模摘要。组装日志报告条数耗尽时，融合到精排的排序位置也可能决定哪些证据排在交付线之前。

在 24 上从已形成的存储重开 SDK，用同一 Conan/alime、同一融合、同一字符和条数预算，将注入的 `CrossEncoderRanker` 从 `max_candidates=160` 改为 `320`。18/18 份对照上下文逐字复现原生交付，18/18 份候选上下文改变。两臂均无生成请求。

| 公开开发样本 | 完整交付原话（160 → 320） | 完整覆盖题（160 → 320） | 在线召回 P50 / P95（160 → 320，毫秒） |
| --- | ---: | ---: | ---: |
| LoCoMo，12 题、3 份历史 | 13/16 → 15/16 | 10/12 → 11/12 | 680.67 / 1315.80 → 994.92 / 2115.53 |
| LongMemEval-S，6 题、6 份历史 | 10/10 → 10/10 | 6/6 → 6/6 | 1972.77 / 2553.16 → 3521.47 / 4210.11 |

LoCoMo 有 3 条原话新增进入精排并交付，同时失去 1 条原已交付原话。两个任务的在线等待都增长，范围只有已接触的开发历史。Advanced 保持默认。原生重答从冻结题单取 LoCoMo 每历史两题及 LongMemEval-S 每历史一题，复用原对照的原生答题和判分。候选使用同一 Qwen 与原评分器。两个任务各 **6/6** 对有效，各自两臂均为 **5/6**，0 胜、0 负。两任务墙钟分别为 **89.71 秒**与 **35.95 秒**，均含共享准入。两项合计新增 24 次生成，独立验证两侧 48 份模型收件。核验 `dialogue-rerank-native-QKnr7W92/locomo/verification.json` SHA-256 为 `e66215750f46df9ff519dd4f2969742443329f752442f77232c412e7d5938cad`，`longmemeval-s/verification.json` 为 `23fc731be7f265384fc183af9171f7c9dc7588bde84702683e41c800add36584`。

24 批次根目录下，`locomo-speaker-stages-sresMoZ0/stages.json` SHA-256 为 `d311bb1c61e6cb8e9ff49269ec3888cd819a62d61c112a2be179734b5c2106cf`，`three-history-shortlists.json` 为 `d3dfa1b76162a2b8663ffb92a299653d7fc903a6314e87b729838feb3695a665`。`dialogue-rerank-capacity-AlgDjvJU/replay.json` 为 `9a945f6fef0a553a0a656f15daa0efcaf6e3af518ac586d1cc0de44f038c0356`，同目录 `plan.json` 为 `d631cbe83921bd9c8a0b86ce57613c62d2a16f9dd57ee469fcec2b0a70512a3e`，逐阶段数据 `stages.json` 为 `79e948baa1b6a172ae3a08e53e7a615dfa3681751210caa9ccaf87dc09733a46`。原生重答保存在 `dialogue-rerank-native-QKnr7W92/`，两项预检分别为 `d936128e9a5f8e9f640c5a472f6ed632857b847c3118794810e5b24815e6551d` 与 `42ef970ab88a4ac9c13771b7978624d8c29b0071e48e63e6758d0b57e7b53b44`。

### 在普通证据中交付业务有效期

`a11c081` 在 SDK `Evidence` 和 HTTP 的召回、精确读取及上下文证据响应中提供 `valid_from`、`valid_until`。专用事实查询使用同一证据字段。引擎从已核验的精确记忆版本取有效期，来源时间继续由 `occurred_at` 表示。起点包含、终点排除，撤回源数据后历史读取也会拒绝交付。该变更让宿主能分别解释业务生效时间和原话发生时间，并可在现有正文预算内自行选择何时渲染两个时间。[SDK 接入](../docs/guides/evolution.md) · [HTTP 接入](../docs/guides/server.md)

24 打开先前用真实 Qwen 形成的 SQLite 快照副本，对照六个业务时点的召回、精确读取及已保存记录。SDK 和实际回环 HTTP 逐条一致，共核对 **9** 个记忆版本输出，三次有限终点的精确历史读取都返回 404。九条的业务起点均与原始来源时间不同。重放无新增模型调用。280 项 SDK/HTTP 测试、119 项评估契约通过。回执 `evidence-business-validity-cWXEmFFQ/http.json` SHA-256 为 `76e2049691fe2aac5f052cfe6010e1369869fbcacb0a264f6e95741faaa105c3`，测试日志 `sdk.log` 为 `eb29d3563931acca1c0dd7debe0ddedfe9375762a0e852efad83623a2801ac67`，`eval.log` 为 `823458a4d464eb5d7bb3860a0d12a12bc1f53a4623adeb39fce24c94d9a00ea0`。本轮验证证据契约，原生答题的正文渲染与评分仍沿用冻结协议。

同一 385 对 LoCoMo 已接触历史中，另把 **54** 道 Advanced 错题逐题重建到原生入模摘要。**29** 题已经完整交付全部标注原话。逐条正文按空白、大小写和词界做精确短语比较后，54 题中 **8** 题出现参考答案字面，其中 **7** 题的标注原话全部齐全。另有 **11** 题出现模型作答字面，参考与作答字面同时出现的题只有 **3** 道。参考字面的首次出现位置中位数为第 **3** 条。字面匹配可以确认文本可见，对同义改写、跨证据合成以及实体关系仍须单独核验。结果只用于错误诊断，没有将标注或作答回执送入候选策略。24 回执 `locomo-answer-literal-audit-BxIatImE/audit.json` SHA-256 为 `5dfebbaae3071653d8c0a1ed2b33a238c2f7e77cd3a74436d82164be0e0bf8d5`，同目录 `audit.py` 为 `bc186c37016cf673f5bd0feabbd5529a32be8b8603bfc545ebe65c51591e51ef`。

### 从已交付证据中筛选回答所需材料

复核上述 **8** 道参考字面已入模的错题中承载该短语的句子。**3** 道直接支持所问关系，**2** 道由另一位发言者明确作出对应表述，**1** 道描述另一活动，**2** 道中的表述是学习意向或合作意向等较弱断言。范围只覆盖这八道已观察错题，沿用原生评分。逐题引用摘要和判断依据保存在 24 的 `locomo-literal-relation-review-RPkmMjdi/review.json`，SHA-256 为 `687786a1466462c0aaff1cd9a99c36ce358a2a14d3f202482c44553e630468da`。

LoCoMo 从前三份历史各按冻结种子取两题，排除此前扩大精排名单消融使用的 12 题。LongMemEval-S 使用第 13–15 份已经独立复核的公开开发历史。两个任务都从 SQLite 复原原生实际交付，逐题核验上下文摘要，复用对照侧原生答题和判分。候选用现有 `ModelEvidenceRanker` 在同一份已交付证据中提名最多 24 条，按原顺序交付，保持正文和原生模板。筛选器只接收问题、已交付的证据及其发言人、主体和观测时间。原生判分和模型协议保持原值。

| 公开开发任务 | 共同有效 | 原交付 → 模型筛选正确数 | 入模正文字符中位数 | 增加筛选的墙钟 P50 / P95 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 6/6 | 6/6 → 6/6 | 33,830 → 3,874 | 30.61 / 56.03 秒 |
| LongMemEval-S | 3/3 | 2/3 → 2/3 | 59,976 → 7,033 | 15.91 / 16.20 秒 |

两项逐题均持平。筛选耗时含共享生成准入。模型 HTTP 请求的 P50 分别为 **1.90** 与 **2.21 秒**。两个任务共 9 次筛选调用，另有 18 次新增答题与判分调用，复核时重建实际模型筛选输入并重新核对两臂全部 36 次答题和裁判收件。LoCoMo 的这组六题对照已全对，只能检验压缩后是否掉分。

按同一筛选配置重答三道原话直接支持所问关系的历史错题，**3/3** 对有效，原交付 **0/3**，模型筛选 **1/3**。唯一改正题把参考图像描述与其他图像并列，原生裁判接受。三题来自同一份已接触历史，筛选墙钟 P50 **30.52 秒**，模型 HTTP 请求 P50 **2.26 秒**。保留 Advanced 默认。第四份 LoCoMo 公开开发历史的原生对照全量结算后，自动按同一种子抽取 8 个有效配对复验同一设置。该轮不会按原得分挑题，也不会读取正式留出。

原件为 24 同批次根目录的 `dialogue-focused-delivery-Z0YUkmwK/`。LoCoMo 的 `verification.json` SHA-256 为 `10bec691f50d9b55ccc723518e9a953ef84bf8e973d5447d2f71e7e276446acc`，LongMemEval-S 为 `c4633bf65024f4afd17e61388199e5552abb391a846988bfe6456186630c158d`。三道已知错误的诊断题单在 `locomo-focused-error-recheck-i2NCEvRj/locomo/plan.json`，SHA-256 为 `c0fd5f09f8bb4f5e07bdc0d7be06804d6745b68d27c13746182da009db27d3b9`，同目录 `verification.json` 为 `4d2b46feacc83ae866e33ca36280de9fc1537a4aa9474d64079c3d217193a05b`。第四份历史的筛选回放在 `locomo-focused-fourth-history-8yUrzziR/`。

第四份已接触历史的八道预注册开发题已完成复验，**8/8** 对有效。原交付 **8/8**，模型筛选 **7/8**，0 胜、1 负。筛选任务的墙钟 P50/P95/P99 为 **2.33/3.83/3.83 秒**，完整配对和裁判共 **56.18 秒**。独立复核 16 个原生答题交换。回执 `locomo-focused-fourth-history-8yUrzziR/locomo/verification.json` SHA-256 为 `a4c9425038c0081d5fc44b195cdc6bbe6768dc7c7f6680890b450a79fa85c49d`。本轮观察到筛选压缩后的单题退化，继续将它作为研究选项。

### 固定候选规模并缩短最终交付

用同一证据条数对比模型筛选和直接保留原排名前缀，保留两侧各自的实际正文和原生协议。LoCoMo 六道开发题两侧均 **6/6**，LongMemEval-S 三道两侧均 **2/3**。另外三道已知 LoCoMo 错题中，模型筛选恢复 **1/3**，等长排名前缀恢复 **2/3**，1 胜、0 负。等长对照沿用本轮模型臂实际返回的条数，仅用于区分选材和压缩的贡献。前缀臂的证据准备没有新模型调用。24 回执 `dialogue-focus-prefix-control-vlliIikr/` 内的三份 `verification.json` SHA-256 依次为 `4e620606637e532a1c0c836b90d30ee507e2c39233a69af2bb06077d4df1439a`、`ca3b74598e624141f267ed07b408b2504465f5a083bb0ea58cc004c60d573960`、`6b5e68294117cec0a9b441c465ff4ebcb7c64d8f9185c157c8cab1d3a3bc60a1`。

从原生已复核回执重建实际交付，并离线统计固定条数。LoCoMo 的 385 道公开开发题，完整标注原话由 **445/521** 降到前 24 条的 **409/521** 或前 48 条的 **426/521**。LongMemEval-S 的 18 道开发题三臂均 **32/34**。24 的零模型回执 `dialogue-fixed-prefix-coverage-2bLqxS3A/` 中，`locomo.json` SHA-256 为 `911262e610af5fb608b395672a2ea258395ab762d045324523c743ac5e0b62d6`，`longmemeval-s.json` 为 `345c45b3d7a75dab8ea773f9d1065b3ae215a8867ae2fcd96e5e062b27fb8911`。

`410ebc3` 给 `recall.pipeline` 增加独立的 `candidate_limit`。同一组 24 服务器的真实 Conan 与 alime 回放中，LoCoMo 12 题和 LongMemEval-S 6 题均逐字复现归档的 160 条上限对照。固定每路 640 项后将交付上限降到 24，**18/18** 题保留原检索、精排名单及最终交付前缀。只降交付上限、让候选数随默认乘数缩到 96 时，**18/18** 题的精排名单改变。固定候选数的 24 条方案在线召回 P50 分别为 **646** 与 **2,115 毫秒**，原对照为 **792** 与 **2,306 毫秒**。本轮召回计时不含答题。两任务各取六题按原生协议重答，原交付和固定候选的短交付各自均为 **5/6**，逐题一致。当前 Advanced 保留原值，宿主可按场景控制。[接入](../docs/guides/retrieval.md#具名配置)

回放 `independent-candidate-limit-Y1SZc5VT/replay.json` SHA-256 为 `e5674f27f9a0c2ce21df9f3c11229a8cd7c2d4627aef22fc90ec0943b65e85d4`，同目录包含 24 上的 281 项 SDK/HTTP、119 项评估契约通过日志。两项原生核验位于 `dialogue-fixed24-native-G1D4L4F5/`，LoCoMo 和 LongMemEval-S 的 `verification.json` SHA-256 分别为 `dbc748a1de5ea135741030f4c22b274ce0a1339529ae60c7134d6f590b33477a` 与 `f23dd4d5baea22c60a89e40c2f7bd4e12846501d8835e6117f8b5d0d88bcb451`。

### 保留长来源中相距较远的查询命中

`da3885f` 为 `rebalance.compose` 增加可选的 `max_windows`。单个窗口装不下全部查询命中时，可保留多个精确原文区间。保留原入选引用的相对顺序和已声明交付组。只有能追加完整证据的重组才接受，核心再次核验范围、原文区间和预算。24 的 SDK/HTTP 和评估契约分别通过 281、120 项测试。端到端回归验证两个相距较远的命中都保留，追加证据保持原文，请求收窄范围后相同追加证据不会进入交付。[SDK 配置](../docs/guides/retrieval.md#用长来源的原文窗口换取更多完整证据)

在相同排序、正文版本和全请求预算下，比较最多一个或两个窗口。两臂使用相同的每来源字数上限，另逐字复现原装配的基线交付。回放涵盖三份 Persona 公开历史 87 题、八份 LoCoMo 公开历史各三题、十份 LongMemEval-S 公开历史各一题。121/121 份基线实际交付复现，零次模型调用。

| 面板 | 保持每来源 2,048 字符时的变化 | 保持每来源 512 字符时的变化 |
| --- | --- | --- |
| PersonaMem-v2 | 7/87 题改变，净增加 25 个已交付引用 | 9/87 题改变，净增加 23 个已交付引用 |
| LoCoMo | 24/24 题逐字一致 | 24/24 题逐字一致 |
| LongMemEval-S | 10/10 题逐字一致 | 10/10 题逐字一致 |

2,048 字符档的 Persona 组装 P50/P95/P99，单窗口为 **1.49/1.73/3.24 毫秒**，多窗口为 **1.69/2.77/4.64 毫秒**。两臂均保留全部原入选引用，发生截取的来源均保留原有完整查询词。此计时只覆盖离线组装。按 2,048 字符档的实际交付差异冻结全部七道 Persona 题，在同 Qwen 和原生判分下完成 **7/7** 有效配对，单窗口与多窗口均为 **4/7**，逐题一致。14/14 次生成均核验收件，墙钟 **209.45 秒**，含共享准入。零次形成及召回生成。两臂分别交付 494 和 519 个引用，标注的完整用户原话均为 **6/12**，助手回应均为 **9/12**。新增交付在本次公开开发试验没有提升答题准确率。

24 回执目录 `distributed-source-rebalance-JUEID4VI/` 的 `replay-summary.json` SHA-256 为 `94ea9e73869c9fea5e5a7895ce5c40c970180ab2ca6af3e9ab28fb02e099bc65`，`native-plan.json` SHA-256 为 `2723e313256e168a9cd614b4c8f89f2263f1989f044019edcebb675bbb62d8cc`。原生评分回执 `native-verified.json` 的 SHA-256 为 `a07d8f29bcc58a1b6fd519dc28cc00a04e9132de7d5bf216ca0fcf4135e0f7cb`，标注交付复核 `marked-evidence.json` 为 `58d2ea01acb36b21ede05716094431f00f51c3d6b926d9178bd879c7538fe5c9`。LongMemEval-S 初次回放遇到历史工厂源码摘要不同。复验从历史提交读取并核验原工厂摘要及完整 SDK 装配，随后逐字复现全部十份交付。

### 长背景与原生输出上限的消融

在 24 用已复核的 FactCon 262K 公开开发回执定位实际答题结束原因。冻结统一 Advanced 的 **99** 个有效配对中，原生 10 Token 上限触发 **72/99** 次，72 次均判错。原生 agentmemory 为 **9/99**，9 次均判错。Advanced 答错的 81 道题中，**49** 道实际交付含参考字面，其中 **45** 道触及输出上限。另 **32** 道缺少参考字面，其中 **27** 道触及上限。历史短证据装配的独立 100 个有效配对只触及上限 **2** 次，一对一错。字面可见性只在答题后统计，无法证明原话的适用性。

`58d5ead` 将结束原因和达到上限后的误判计入 MemoryAgentBench 开发报告。统计限定在共同有效配对，并展示每臂实际有结束原因的分母。24 的 **125** 项评估契约通过。真实回执复算 `answer-cap-report-confirm-aYd50XFA/frozen-report-proof.json` 的 SHA-256 为 `095b29dbf57562eb8dc6802faa4387f6cdf3a2a8cddf3c2c6efa17def8e70a44`。参考字面交叉核对 `mab-context-length-controls-9TThn04g/frozen-cap-literal-intersection.json` 为 `24ef7858537fc2017bf656ab3e72a1a127e3753b8e58f67c954a594e37951414`。

在已接触的开发题单，FactCon 262K 与 EventQA 各按固定题目指纹选 **6** 题。每题从真实存储重建历史短证据和统一版宽证据。保留短证据的来源版本、区间与相对顺序，只加入统一版已交付且未见于短证据的来源。分别在短证据前、后放同一批补入来源。四臂同轮使用 Qwen、原生提示、输出上限和判分。

| 面板 | 短证据 | 背景在前 | 背景在后 | 统一版宽证据 | 既有同题原生对照 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 262K | 5/6 | 5/6 | 4/6 | 0/6 | agentmemory 4/6 |
| EventQA | 6/6 | 6/6 | 6/6 | 5/6 | BM25 4/6 |

两项四臂各有 **6/6** 共同有效。FactCon 短证据与背景在前同为 5 题，逐题 **1 胜、1 负**。短证据和拼接正文中位数分别为 **849.5** 和 **25,686.5** 字符，宽证据为 **41,531.5** 字符。事后重开实际证据，FactCon 宽证据 **5/6** 题含参考字面，全部仍错。宽证据只逐字覆盖短证据的 **3/60** 个片段。EventQA 覆盖 **5/64** 个短证据片段，问答不以参考答案字面是否出现判定证据充分。两项在当前样本中均支持先保留具体片段。背景位置在 FactCon 有一题净差，在 EventQA 逐题持平。

另做 FactCon 非原生输出上限诊断。保持宽证据、提示和评分不动，将输出上限从 **10** 提至 **40** Token，触及上限由 **5/6→3/6**，判分仍为 **0/6**。该臂只用于定位截断的作用。两项共核验 **54** 份有效答题，发送 **55** 次请求，含一次同请求重试恢复，耗时 **264.59 秒**。第一次离线审计只接受单次收件，修正后逐题核对重试请求、原生输入及判分，复核没有发起新模型调用。24 主回执 `mab-context-length-controls-9TThn04g/independent-verified.json` SHA-256 为 `129e3485a8de99aea938ae161a71bbca01e5c45c7c82eaa36060d30da0c264ad`，逐字覆盖回执 `factual-coverage-audit.json` 为 `1513d76dc06c7340ec3271b332a893dc54c9aa365c2f77ebf28783f2174e7adf`。

### 按来源在分配预算前取查询窗口

24 重开 FactCon 32K 开发批的 100 份归档，18 道漏交的参考字面均已进入组装候选。首次相关候选排第 **3–8** 名，全部记录为字符预算淘汰。事后使用参考字面检查覆盖，策略输入仅包含本次查询与已获准的候选正文。

`82a7233` 提供选配 [advanced_ranked_source_windows.toml](../examples/advanced_ranked_source_windows.toml)。每份至少 **4,096** 字符的原始来源最多保留四个 **768** 字符的词法窗口。使用已有 `long_source.passages` 与 `lexical_window.passages`，保留重排顺序并沿用 **48,000** 字符、**160** 条的预算。用 `scripts/eval.py --candidate-factory examples.evaluation_candidate:shared_advanced_from_config --candidate-config examples/advanced_ranked_source_windows.toml` 接入对应原生开发面板。

首轮离线诊断使用了作答模板中的问题字符串，两项各 12 道在同模板和原生生成上限下重答，FactCon **5/12→9/12**、EventQA **9/12→10/12**，归档同题原生对照分别为 agentmemory **8/12**、BM25 **11/12**。48 次收件和判分独立复核。这一探针的筛选输入与在线入口不同。正式 SDK 使用原始查询，修正后的回放对 FactCon 的 **100/100** 份实际交付逐字复现。

**FactCon 32K 完整 SDK 扩测。** 24 的 **100/100** 对均有共同有效判分。冻结 Advanced **38/100**，窗口候选 **52/100**，差 **+14.00 个百分点**，**31 胜、52 平、17 负**。复用核验的原生 agentmemory **83/100**，候选落后 **31.00 个百分点**，**5 胜、59 平、36 负**。参考字面交付由 **82/100 到 88/100**，15 道补回、9 道丢失。触及官方 10 Token 输出上限由 **45/100 到 22/100**，原生对照为 **5/100**。实际入模字符中位数 **34,462→24,950**。Advanced 与候选在线召回 P50/P95/P99 分别为 **0.38/0.59/0.62** 与 **0.55/0.89/1.81 秒**。agentmemory 的原始召回 P95 **1.14 秒**，本轮模型与向量回执复用，未重新测量。候选以空状态构建，138.50 秒完成。共同对照的 100 份入模逐字一致。全批来自同一已接触历史。

`16614cb` 减少未命中查询词的原文坐标生成。在原始查询的 FactCon **100/100** 和 EventQA **20/20** 道回放中，两个版本实际交付正文、引用和区间逐题一致。EventQA 一条慢请求的 **131** 份长来源、**2,305,522** 个字符交替运行，单臂五次的窗口定位 CPU 中位数 **0.643→0.603 秒**。这是局部 CPU 测量。两个面板的回放耗时受同机任务影响，FactCon P95 **38.86→49.56 毫秒**，EventQA P95 **2,398.66→1,238.89 毫秒**。24 的 **324** 项 SDK／HTTP 测试通过。

24 的回执入口为 `$B/receipts/factcon32k-delivery-stage-1SgbZlrz/report.md`。阶段归因 `miss-stages.json` SHA-256 为 `24449d3b2cbdd54bf7e046537986fcb54df3abd2dfdcb8932527fccf45ae8450`，首轮探针 `native-independent.json` 为 `576dee1871b4dc327165f1d0efb642a9566515d86aa0042f37bdd16662c329db`，FactCon 完整 SDK 独立复核 `production-factcon/independent.json` 为 `24054984996c0e9ae4f8a18d278a775148538acf614e21c14667951c1f8569b4`。EventQA 的完整 SDK 扩测同样已独立复核。该配置显式启用，正式留出保持封存。

**EventQA 完整 SDK 扩测。** 五份公开开发历史共 **20/20** 对有效，归档 Advanced 与窗口候选均为 **15/20**，逐题 **1 胜、18 平、1 负**。同轮原生 BM25 **16/20**，候选相差 **−5.00 个百分点**，**2 胜、15 平、3 负**。20 份候选入模与原始查询回放逐字一致。两代 Advanced 的召回 P95 分别为 **3.86／5.82 秒**，同轮 BM25 **0.07 秒**。本轮 492.68 秒，`production-eventqa/independent.json` SHA-256 为 `7da945c9f5de51a362c5900095daeb98212dd1507ab50bf147d10659cb71d7ec`。窗口在 FactCon 32K 的收益尚未在 EventQA 扩测复现，当前 Advanced 默认沿用原装配。

同一配置进一步固定排名离线回放 FactCon 262K **100/100** 题和 InfBench **5/5** 份公开开发历史。FactCon 262K 参考字面 **68/100→76/100**，13 道补回，5 道丢失。两项入模字符中位数分别为 **41,555→46,400**、**41,612→46,400**。两项只复算交付，不产生新的原生答题成绩。两项完整 SDK 结算汇总 `production-verified.json` SHA-256 为 `11aabd5612ddfbd9f965c66e7829bf27778a5167fb4695009913e94ffa3bf30b`。

#### 长历史和摘要原生重答

复用原始查询回放的两个配置，按稳定题目摘要固定 FactCon 262K 的 20 道开发题，InfBench 使用五份完整公开开发历史。两臂重新提交各自的实际入模正文，保持原生模板、Qwen 网关、输出额度和原生评分。FactCon 的 agentmemory 与 InfBench 的 BM25 对照复用同题已归档原生结果。此轮只测交付变化的答题收益。

| 公开开发面板 | 共同有效 | 原 Advanced 交付 | 组装前取窗 | 归档对照 | 取窗对 Advanced 胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 单跳 262K | 20/20 | 2/20 | 7/20 | agentmemory 15/20 | 6／13／1 |
| InfBench，原生摘要 F1 | 5/5 | 8.53% | 9.95% | BM25 8.27% | 2／1／2 |

FactCon 与 Advanced、agentmemory 分别相差 **+25.00**、**−40.00 个百分点**，原生输出触顶 **18→10**。FactCon 的 20 道题来自同一完整历史。InfBench 相对 Advanced 增加 **1.42 个百分点**，按五份历史重抽的 95% 区间为 **−4.53 至 +8.57 个百分点**。InfBench 首次汇总把归档对照一并送入双臂验证，错误返回 0 个有效对。按每组比较臂重新归档分母后，从原回答和原裁判响应复算全部 **5/5** 对，未新发模型请求。原汇总另行保留。

两项重答共计 **51** 次答题尝试、**30** 次裁判调用，其中 **1** 次答题传输重试。独立核验重建所有有效请求、网关响应、裁判输入和原生判分。重答含共享准入耗时 **188.85 秒**。原件位于 24 的 `$B/receipts/ranked-windows-native-transfer-JXevcz6V/`，`independent.json` SHA-256 为 `01d6c60bb52e145854a6be04d2209d35cb4bc654fcb901f320fa6bee922846f1`。InfBench 的净变化尚不足以支持晋升，保留当前 Advanced 默认。

#### 有上限的长来源筛选

`3b8f89a` 为 `long_source.passages` 加入 `max_sources`。例如对上述窗口配置加 `max_sources = 32`，只对排名靠前的 32 份符合条件的来源取窗，其余来源的当前授权区间继续参与组装。省略配置时保留原筛选范围。离线按相同候选和排序比较无上限、32、64 三臂。

| 公开开发回放 | 样本 | 32 条上限的交付变化 | 64 条上限的交付变化 | 无上限／32／64 的筛选及组装 P95 |
| --- | ---: | ---: | ---: | ---: |
| FactCon 单跳 32K | 100 | 0 | 0 | 32／31／33 毫秒 |
| EventQA | 20 | 0 | 0 | 958／211／411 毫秒 |
| FactCon 单跳 262K | 100 | 1 | 0 | 219／106／206 毫秒 |
| InfBench | 5 | 0 | 0 | 373／228／386 毫秒 |

EventQA 从五份已归档历史各抽两题。SDK 在隔离副本中分别重开原 SQLite 和向量库，交替运行无上限及 32 条上限，使用真实 Conan 和 alime 收件。**10/10** 对入模正文和证据引用与原始运行逐字一致。召回 P50 **2.91→2.50 秒**、P95 **3.75→3.10 秒**。组装前筛选 P95 **838→156 毫秒**，零生成调用。未测首 Token。24 的 **324** 项 SDK／HTTP 和 **130** 项评估契约通过。实时回执 `live-reopen-result.json` SHA-256 为 `bdda14199fb799e96e9a1a9eab83d8ae062d6b680ddb7b48a9574a05dac81aad`。32 条上限保留为按需配置，适合长来源候选量较大的请求。

### 在词法预算内完整交付命中原句

在 24 从已接触的公开开发归档复核 **470** 份实际入模正文。FactCon 单跳与多跳 120 份、LoCoMo 两份历史的 330 份均没有发现至少 120 字符的跨来源逐字重复段落、单行或句段。EventQA 的 20 份中有两份各出现一个 120 字符的逐字重复句段。LoCoMo 以归档渲染行做上界估计。只计已交付正文的完全相同片段。结果未支持用跨来源精确去重解决这一组预算问题。回执 `$B/receipts/public-evidence-overlap-HU3lmHxO/observed.json` SHA-256 为 `5867a007c737ae96b0ead52e87a1dc1defa164d52f29931aa92feb01a5ee3345`。

`2b2d59a9` 新增可选 [`sentence.window`](../docs/guides/retrieval.md#在词法窗口中保留完整原句)。定位器先用 `term.window` 确定区间，再提取能容纳原先全部完整词法命中的连续原句，沿用原句坐标、同一窗口宽度和重叠上限。完整原句放不下时继续用原区间。实际回放按同一来源、查询、授权、排序、**48,000 字符／160 条**和至多四个 **768** 字符窗口执行。只改变定位插件。**140/140** 份无窗口对照与原生 Advanced 归档逐字一致。24 的 **377** 项 SDK／HTTP、**144** 项评估契约和定向静态检查通过。

| 公开开发回放 | 份数 | 词窗→句窗参考字面覆盖 | 词窗→句窗交付变化 | 组装 P95，词窗→句窗 |
| --- | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 100 | 88→92 | 100 | 29.58→49.15 毫秒 |
| FactCon 262K 多跳 | 20 | 10→10 | 20 | 237.88→392.43 毫秒 |
| EventQA Full | 20 | | 18 | 813.56→1,072.52 毫秒 |

参考字面只用于冻结交付后的定位。EventQA 的问题本身常提供参考文字，不按此口径比较证据质量。P95 是归档候选上的本地筛选和组装，在线端到端召回与首 Token 未测。原生答题预先冻结每个任务八题，轮换 EventQA 五份历史，排除前一次同类对照已用的 12 道题。三臂用相同 Qwen 27B、预算、任务模板和原生判分，逐题轮换顺序。同题原生 agentmemory 与 BM25 沿用各自归档收件。

| 公开开发原生 | 共同有效 | 冻结 Advanced | 词窗 | 句窗 | 同题对照 | 句窗相对词窗胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| FactCon 32K 单跳 | 8/8 | 3/8 | 2/8 | 3/8 | agentmemory 7/8 | 1／7／0 |
| EventQA Full | 8/8 | 6/8 | 5/8 | 5/8 | BM25 5/8 | 0／8／0 |

FactCon 句窗与 Advanced 各 **3/8**，逐题 **2 胜、4 平、2 负**，相对原生 agentmemory **−50.00 个百分点**。EventQA 句窗相对 Advanced **0 胜、7 平、1 负**，差 **−12.50 个百分点**，与 BM25 各 5 题但逐题 **1 胜、6 平、1 负**。48 次实际 Qwen 收件、输入摘要和原生判分均独立复算。作答批次墙钟 **24.47 秒**，实际生成请求 P50/P95/P99 **0.92／1.30／1.54 秒**，形成与召回生成新增 0 次。多跳只做离线取窗，未测原生效果。完整原句保留为选配，跨任务开发证据仍不支持更换 Advanced 默认。最终留出继续封存。

24 目录 `$B/receipts/sentence-window-native-dY6Y4NTS/` 保存 `run.sh`、精确区间、实际入模和原生回执。`native-plan.json` SHA-256 为 `2bd9d8ff1bf4a4d07021e40b9077ab6374e91f5a6ac090ffe24fb32bac1f13ce`，`native-independent.json` 为 `8038ca3d25cbb97c2b06d818bcccfcc7bced72dd403fbb32ea14290d05dd7537`。三份回放 `factcon-sh32k-replay.json`、`factcon-mh262k-replay.json`、`eventqa-full-replay.json` 分别为 `a82a3b6109066212fcbcb4f75014dde94231addc30b833c5ba5a092c6cca2623`、`f216cb44ec13bd82a0013f98f56b29a8dd10a421a0fa8ae48c6027d92bb2703f`、`6cc8e210d37311131180db8a67230bff9078de65dc5560af0398548ad58c8729`。

### 固定选材后的长原文多窗口

`6241398` 将 `lexical_window.passages` 的窗口数开放为可选配置。使用 `long_source.passages` 将压缩限制在原文至少 4,096 字符的来源，保持已选引用和顺序。离线回放在同一候选、排名、格式费用和预算下重建原交付，再分别交付一个或四个 768 字符的窗口。24 上 281 项 SDK/HTTP 测试与 121 项评估契约通过。[接入](../docs/guides/retrieval.md#在已选长来源中交付查询窗口)

| 公开开发回放 | 原交付 | 一个窗口 | 四个窗口 |
| --- | ---: | ---: | ---: |
| FactCon 262K 单跳入模字符中位数，41 题 | 41,535 | 2,339 | 9,278 |
| FactCon 262K 单跳参考字面出现数 | 29/41 | 13/41 | 22/41 |
| FactCon 组装及交付 P50 | 0.11 ms | 10.60 ms | 10.95 ms |
| LoCoMo 入模正文变化数 | — | 0/24 | 0/24 |

FactCon 对照中两种窗口各自缩短全部 41 份交付。四窗口相对单窗口保留更多参考字面，相对原交付少保留 7 处。这一阶段没有新增模型调用。按预先固定的题目身份规则取 12 题，原交付和四窗口使用同一上游答题模板、Qwen、输出预算与官方原生评分，双臂均重新作答。**12/12** 对有效，原交付 **1/12**，四窗口 **2/12**，1 胜、0 负。独立复核 24 次生成及原生判分，用时 **30.61 秒**。两臂没有形成或召回生成调用。样本均来自同一已接触历史，四窗口保留选配。

24 的 `lexical-window-delivery-GH9pwzvR/` 下，`factcon-replay.json` SHA-256 为 `d86e67fad8bd539da2df730a9d7b0b49b0ebf093c861a6da66cf219b4ef856d5`，`locomo-replay.json` 为 `f6c4e5a5fab7cbae5b440fd163897b3bc3677bb7085d6b9d5747e66ba131e061`，`native-plan.json` 为 `be6495a459fe01683e0dd3d0554253f8384c73da66972ddb330a5d4c0d7b7dd0`。

原生独立复核回执 `native-independent-verified.json` 的 SHA-256 为 `5464280910e9761d540bafbbe158acc6bf85b73bfd8306ea2afdc4d10c7fb1c1`。

### 组装前的长来源关联片段

在 24 上重新检查了 FactCon 262K 单跳全部 100 道公开开发题的 SQLite 来源版本、已排序候选、组装决定与实际入模正文。历史与统一 Advanced 都在组装前有 **100/100** 题的候选区间包含参考字面。统一版最终漏交的 **32/100** 题都出现了包含参考字面的候选因字符不足被淘汰。原重复验显示当前还有 **50** 道参考字面已交付的错题。参考字面只用于事后归因，不能判定证据正确或充分。

用现有的 `linked.passages` 在组装前收窄已排序的长来源，保持查询、来源版本、候选顺序、48,000 字符预算和费用计算固定。直接片段臂与关联臂均取 16 个直接命中，关联臂额外保留至多 48 个关联片段、最多两跳。只处理至少 4,096 字符且在本次合法范围内的原始来源。该回放固定历史重排，筛选导致可用来源、证据长度和后续组装结果变化。没有形成、重排或答题模型调用。

| 公开开发回放 | 原交付 | 直接片段 | 关联片段 |
| --- | ---: | ---: | ---: |
| FactCon 262K 单跳参考字面入模 | 68/100 | 85/100 | 89/100 |
| FactCon 262K 单跳入模字符中位数 | 41,555 | 1,189 | 4,533.5 |
| FactCon 筛选和组装 P50/P95/P99，毫秒 | 0.10/0.11/0.17 | 346.75/377.93/387.76 | 416.57/446.75/452.61 |
| LoCoMo 入模正文变化数 | — | 0/24 | 0/24 |

直接片段臂补回 27 题、丢掉 10 题既有字面。关联片段臂补回 28 题、丢掉 7 题既有字面。位于 `linked-passage-precompose-s6AxxTUW/` 的 `evidence-stages.json` SHA-256 为 `1f8999e88d59880e68cfc528baafba4fe952cfdbd70312678de587a61770fa53`，`factcon-replay.json` 为 `7cdfce385af27d78b818a8389dfbd3e57d09884d447f53b6e76f193ca20d7bee`，`locomo-replay.json` 为 `51d76ef0533a2e9fa0bfac576f86057b4e99b816594e6a9b0d82d0d320fa7cbd`。

原生重答另按稳定题目身份选取 12 题，排除前一次四窗口消融用过的题。同一原生问题、模型、提示模板和评分下，对照原交付与关联片段。**12/12** 对有效，原交付 **2/12**、关联片段 **8/12**，7 胜、1 负。共 24 次答题，含共享准入用时 **274.71 秒**，无形成或召回生成调用。独立重建全部 24 次请求并原生复判。原交付的重答在 12 题逐题复现冻结轮判分。agentmemory 在该子集的冻结轮答对 **9/12**，本次消融沿用其已核验的历史成绩。`native-plan.json` SHA-256 为 `69b34fb8eb0ea9a6056049c22d90b52d9d59d1430f1d76b62cae1095514eda24`。

`native-independent-verified.json` SHA-256 为 `b330f8ba73a001b5737c5c3443cb7e93cb451afb9bf93104340538096e0bbef2`。生产流水线可通过 `composition_filters` 配置同一策略。开发样本均来自已接触的一份历史，Advanced 默认保持冻结。

SDK 提交 `38da573` 在 24 通过 **282** 项 SDK/HTTP 测试和 **122** 项评估契约。用 SDK 实现复跑三臂，FactCon **100/100** 与 LoCoMo **24/24** 题在各臂的交付摘要、字数、引用数和区间计数均与离线探针一致。SDK 回放的 FactCon 关联片段筛选及组装 P50/P95/P99 为 **418.97/480.69/502.77 毫秒**。该测量只覆盖筛选和组装。回执 `sdk-composition-filter-Eez0DRXT/production-replay-verified.json` SHA-256 为 `d404e698ec5318d07b996b5020a448b7fc29d5168b63c017ef3e309cf664dfbb`。[Python 配置](../docs/guides/retrieval.md#在分配预算前收窄已排序的长来源)

#### 跨长度、跨任务与在线开销

`15acc88` 提供共享模型的 Advanced 配置工厂，`dad6ef9` 允许从冻结 32K 池运行五题档。基线和候选使用同一个宿主工厂，候选通过 `examples/advanced_ranked_passages.toml` 只增加组装前筛选。24 用共用 Qwen、Conan、alime 开启两组开发配对，FactCon 32K 用原生 agentmemory，EventQA 用官方 BM25。两侧各自从空历史状态运行，采用同一固定轮换、预算、原生评分和共享限流。[运行入口](README.md#factcon-32k-公开跨长度复验)

**32K 单跳已复核。** 本轮两套 Advanced 均答对 **3/5**，关联片段 2 胜、2 负，**5/5** 对有效。两轮原生 agentmemory 都答对 **4/5**，入模上下文和逐题判分一致。候选在五题都运行了筛选，入模正文中位数 **34,462→4,291 字符**，参考字面均为 **5/5**。两轮各 5 次候选答题，均没有后台形成或召回的生成式模型调用。在线召回 P50/P95/P99 从 **369.55/384.35/384.35** 毫秒变为 **498.75/804.00/804.00** 毫秒。候选答题请求耗时 P50 由 **717.35 降至 268.74 毫秒**，两轮受共享网关负载影响并可能交错，首 Token 未采集。五题与 262K 没有归一化题面重合，源历史有部分文本片段重合。回执 `advanced-ranked-passages-transfer-98wK4IzQ/comparability.json` 的 SHA-256 为 `a9f1818f5a6a4b9d24450f7679115b4ebe437202095d47c142e3b3aa86b27870`，独立复算两轮 20 个原生判分。262K 小样的答题增益在本轮未复现。

`7ef2518` 跳过无词项命中的直接打分和关联求和。24 在固定原文和排名上交替执行旧版与新版，FactCon 262K 24 题和 LoCoMo 24 题的交付摘要、来源数量和字面覆盖逐项一致。282 项 SDK/HTTP 与 122 项评估契约通过。FactCon 筛选和组装的 P50/P95/P99 为 **458.76/549.23/792.42 → 449.57/590.10/661.47 毫秒**，配对中位差约 **9.16 毫秒**。本次受控回放的 P95 上升，样本量 24，暂时无法证明稳定的尾延迟收益。LoCoMo 的 P50 为 **7.77 → 7.78 毫秒**。回执位于 `linked-passage-sparse-scores-rAFEqueD/replay-retry-8XwwNsKZ/`，FactCon 与 LoCoMo 摘要分别为 `af5034ca5807eed82ae356dd8a1457572f2ed09efbca5f72eb4cd1e7acfffc6e`、`d838ba82592fad90d7d624e7f5793fd8a21bb8b96628c95f8809346e21222743`。

32K 的补充字面诊断与答案选择分开记录。候选的两道错误中，有一道生成的错误答复逐字出现在候选上下文中，原版两道错误均未逐字出现。两组五题都已交付参考字面。这组检查仅描述答复与原文的关系，无法仅凭字面判断模型为何选错。回执 `advanced-ranked-passages-transfer-98wK4IzQ/posthoc-answer-locations.json` 的 SHA-256 为 `7dbae79a5f92d12f081b44a2931f0bf7b2daad356fe271d3964c4c3911a63829`。

24 共享生成目录在上海时间 04:52:36 起的 30.02 秒内，六次限额采样均为 16，完成 25 次生成、0 次传输失败。该窗吞吐为 **49.96 次/分钟**，成功生成 P95 为 **92.21 秒**。这是所有共用该目录的任务的联合观测。回执 `advanced-ranked-passages-eventqa-53DByEzx/shared-gate-observation.json`。

**EventQA 已复核。** 同一套筛选配置在不同的公开任务上取得 **3/5**，原 Advanced **4/5**，0 胜、1 负，**5/5** 对有效。官方 BM25 两轮均为 **3/5**，入模正文和逐题判分一致。候选五题都运行了筛选，入模正文中位数 **35,551→10,842 字符**。在线召回 P50/P95/P99 从 **2.97/3.98/3.98** 秒变为 **4.43/5.04/5.04** 秒，其中候选筛选阶段为 **1.45/1.72/1.72** 秒。两组均无后台形成或召回的生成式模型调用，作答请求分别为 6 和 5 次。两轮候选请求中位延迟为 **1.12 与 0.71 秒**，原 Advanced 有一次重试，首 Token 未采集。五题来自三份公开开发历史，共复核 20 个原生判分。24 的 `advanced-ranked-passages-eventqa-53DByEzx/comparability.json` SHA-256 为 `50d55091ef44463670fe7f85b4d9946eafd8ff29d7152ae11ad4f2b16ab5dfbe`。32K 和 EventQA 均使用 `dad6ef9`，关联片段保留选配。

### 完整会话召回装配迁移到 Advanced

`21db872` 将历史装配的整篇 BM25、合并命中区间、上下文分块、排序前长来源筛选及会话组装同时叠加到 Advanced，形成处理器保持原样。24 上 287 项 SDK/HTTP 和 124 项评估测试通过。持久化合成回放中实际重排 28 段，长来源交付 12 段，短正文逐字保留。重开后结果一致，范围收窄和撤回及时生效。使用新配置时重建向量索引。[SDK 接入与运行命令](../docs/guides/retrieval.md#会话和长来源的联合召回装配)

同一配置在 24 用冻结公开开发题、Qwen、Conan、alime、相同预算和原生判分执行。两个面板各有 **5/5** 个共同有效配对，无后台形成或召回生成请求。每个面板的候选分别发出 5 次 alime 片段重排，原 Advanced 分别发出 5 次来源重排。对照均已按归档复核。

| 面板 | 官方 Advanced | 会话召回装配 | 主对照或基础线 | 候选相对 Advanced 胜负 | 在线召回 P50/P95/P99，毫秒 |
| --- | ---: | ---: | --- | --- | --- |
| FactCon 32K 单跳，1 份历史 | 3/5 | 5/5 | 原生 agentmemory 4/5 | 2 胜 0 负 | 370/384/384 → 285/494/494 |
| EventQA，3 份历史 | 4/5 | 2/5 | 原生 BM25 3/5 | 0 胜 2 负 | 2,972/3,983/3,983 → 1,913/2,628/2,628 |
| LoCoMo 短来源，4 份历史 | 4/5 | 4/5 | 两套 SDK 同题消融 | 0 胜 0 负 | 1,023/1,282/1,282 → 680/865/865 |

32K 与 EventQA 的入模字符中位数分别为 **34,462→1,017** 和 **35,551→2,244**。EventQA 两道退化题的双臂上下文均未包含参考答案字面，现有证据只能确认交付变化和答题退化。P95 与 P99 各为五题描述值，首 Token 未采集。配置继续作为选配。32K 的 `check-20` 扩测单列为同一公开历史的开发筛选，262K 原生在途短名单批次继续使用此前的 `b4bf162`。

LoCoMo 的五对上下文从本轮持久库独立复原，候选历史全为低于门槛的短来源。两臂各核验 93 次 embedding，原 Advanced 有 5 次来源重排，候选未触发片段精排。入模字符中位数 **33,514→29,938**，核对两臂 10 个原生答题交换和判分。该轮是两套 SDK 的短来源开发消融，MemOS OSS 的 1,307 题冻结批次另行统计。原有严格原生竞品评分入口要求重排收件，短来源消融单独保留其角色核验。`locomo-short-context-verified.json` SHA-256 为 `1ef15ab4bb9eb31ff5c72ac3fda5ea641adf5e28f1d81bc6011b3a8ef38e8013`。

`cef7893` 按 SDK 候选实际触发的服务核验收件，允许明示策略跳过重排，并记录与排除召回失败和超时回退。原生 MemOS OSS 的写入向量、检索重排和存储证明仍独立复核。24 重建了旧批次 **1,307/1,307** 份双方入模上下文，顺序和散列均相同。另从同一份已核验的 MemOS 检索原件对齐五份短来源开发题，两臂重新答题和判分。**4/5** 对共同有效，候选 **3/4**，MemOS OSS **2/4**，1 胜 0 负。MemOS 的一题作答触及输出上限并返回空正文，共独立复判 9 个原生答题交换。候选这五题只实际触发共享 embedding，候选和竞品使用同一 Qwen 作答与评分。小样只作接线和开发验证。`conditional-auxiliary-audit-PZiAx2Eq/legacy-verified.json` 与 `native-verified.json` 的 SHA-256 分别为 `c7498346a15b6f10183f0bc1290bf68ef46adfff3b88fe30f4773b982a2e42bd` 和 `251744caba4c6aeae7003e3131dc740f14435f669b5696c2238fdc721bbd284d`。

32K 的 `check-20` 已独立复核 **20/20** 对。会话装配 **18/20**，官方 Advanced **8/20**，原生 agentmemory **17/20**。候选相对 Advanced 提高 **50.00 个百分点**（11 胜、1 负），相对原生竞品提高 **5.00 个百分点**（3 胜、2 负）。去除小样重复的两题后分别为 **16/18、7/18、15/18**，仍来自同一份公开历史。两套 SDK 各重新作答 20 次、各调用 20 次 alime，原生竞品沿用自身的向量召回，无 alime 调用。第二轮先独立复核原生对照，再重跑官方 Advanced，复用的竞品上下文、答案和判分逐题一致。官方 Advanced、会话装配、原生 agentmemory 的召回 P50/P95/P99 分别为 **351/540/700、244/440/441、428/1,122/1,231 毫秒**。在 24 的 `advanced-session-evidence-check20-yPpBTdBa/comparison.json` 中记录，SHA-256 为 `d4936a3e5e6f32dd52324f269e03c7190dac9a356663d8f115b551a7dc66cd18`。

同一候选的 262K 单跳 **100/100** 对已在 24 结算。SDK `21db872` 使用 `advanced_session_evidence.toml`，候选从空库建立历史，原生 agentmemory 沿用同题、同模型和同预算的已核验回执。会话装配 **93/100**、原生 agentmemory **71/100**，差 **+22.00 个百分点**，26 胜、4 负。相对只恢复原文摘录顺序的候选 **92/100**，会话装配 1 胜、0 负，**53/100** 道题的入模正文逐字一致。新运行与历史会话装配的 100 份入模正文、答题交换摘要和逐题判分全部一致。候选在线召回 P50/P95/P99 为 **1.10/1.85/3.53 秒**。候选核验 156 次向量收件与 100 次重排收件。EventQA 同配置已有开发退化，Advanced 默认继续使用冻结装配。

原件目录 `advanced-session-evidence-SMwuNszy/factcon-262k-session-evidence-7sCKkth8/`。原生配对 `run/factcon-sh262k.verified.json` SHA-256 为 `8e3f13085567050fd007c55475036150614d3d3a5dd38ac412e7e8505ab126e7`。独立核验 200 次原生答题、100 次两轮共享的对照交换，`independent-order-comparison-1T2a5evv/verification.json` SHA-256 为 `07ed47c25100d2749c6303922b2c8d10bf148235b9e6af442eee9158a08727f3`。

24 回执目录为 `advanced-session-evidence-SMwuNszy/`。`factcon-sh32k-three-way.json` SHA-256 为 `a53906e38801ba8d121fcf12078a0d9ce5c1b90cac972e16aa8ce4d6aca18463`，`eventqa-full-three-way.json` 为 `075eca71cf5c0b4284e2e25da5b194d8290532d90646a1ab396d5066121bab91`，`eventqa-session-evidence-loss.json` 为 `c0b85f574c31af739b7dc38ab040da57b9d73d50ad21612e818b96eb0ceec8d4`。扩测目录为 `advanced-session-evidence-check20-yPpBTdBa/`。两项结果都属于开发诊断。

#### 短名单宽度与未覆盖来源

用 `21db872` 从原持久库逐字重建 EventQA 三份公开开发历史的五道题，以及 FactCon 32K 一份公开历史的五道题。只将 `cross_encoder.passages` 的 `max_passages` 从 12 改为 24，`max_pairs=64`、检索、组装、Qwen 和 48,000 字符预算保持固定。两臂实际收到的 alime 输入摘要与逐项分数在 **10/10** 题上完全一致。加宽在 **10/10** 题保留原有区间。EventQA 的入模正文中位数从 **2,244 到 5,172** 字符，FactCon 32K 从 **1,017 到 1,771** 字符。两项在线召回 P50/P95 分别为 **1,924/2,387→1,923/2,355** 和 **231/389→250/425** 毫秒。

随后用另一组固定选材回放，只从原 Advanced 已交付的全文证据中补入短名单完全未覆盖的来源，原有证据正文、版本、区间及顺序保持不变。追加使用原预算和条数上限，复核正文可以从同轮已归档的证据和原始库恢复。EventQA 五题都新增来源，入模正文中位数增至 **35,844** 字符。FactCon 32K 两题新增来源，其余三题逐字沿用本轮答题回执。两项共同有效分母均为五题。

| 面板 | 12 段 | 24 段 | 12 段加未覆盖的全文来源 | 原生对照 |
| --- | ---: | ---: | ---: | ---: |
| EventQA 三份历史 | 2/5 | 2/5 | 4/5，2 胜 0 负 | BM25 3/5 |
| FactCon 32K 一份历史 | 5/5 | 5/5 | 4/5，0 胜 1 负 | agentmemory 4/5 |

24 段试验共发 **20** 次新 Qwen 请求，全文补充回放发 **7** 次，统一模型并逐题复核回包模型、原生判分和响应摘要。 两批新答题各自的生成服务 P95 为 **921、1,155 毫秒**，与在线召回耗时分开统计。结果显示这一批 EventQA 错误可以通过扩大**来源覆盖**恢复，单纯增加同一短名单的片段没有效果。FactCon 32K 的反例保留，全文补充回放使用了第二路已归档的候选来源，生产查询时多一路召回的开销尚未验证。两项改动均未进入 Advanced 默认。

24 上的宽度回执在 `session-passage-width-pair-tMcR4Uul/`，`recall-verified.json` SHA-256 为 `cfa1dd17064a273ff703f22dfbbfd32db5bd8b80eae58df3b9551c5efaee7737`，`native-verified.json` 为 `d08d267a893aa5905be232481ff1d4fb7f49f8a82feec8680af32ed677c9f3a2`。全文补充在 `session-unrepresented-source-pair-PpPspVsV/`，`composition-verified.json` 为 `e41f179ffb1127b8df62556ba0fc45d00ed52da388dba430b3f5a8708b01953c`，`native-verified.json` 为 `4233e36a996ee3598a33d4c2f9d8d853abc68be2a19e5e29a1d09d9ddad43a10`。


EventQA `check-20` 已复核 **20/20** 对共同有效，覆盖五份公开开发历史，与初轮重叠 **1 题、3 份历史**。会话短名单 **18/20**，官方 Advanced **15/20**，原生 BM25 **16/20**。会话短名单相对 Advanced **+15.00 个百分点**（4 胜、1 负），相对 BM25 **+10.00 个百分点**（3 胜、1 负）。两次原生 BM25 的上下文及原生判分 **20/20** 相同。官方 Advanced 与会话短名单在线召回 P50/P95/P99 分别是 **2,521/3,861/5,189** 毫秒和 **2,081/3,437/3,773** 毫秒。以固定短名单追加未覆盖全文来源时，20 题均增加证据，共增加 36 次来源交付。补充后仍为 **18/20**，相对短名单 1 胜、1 负，20 次实际重答核验返回模型及原生评分。该运行来自五份已接触的公开开发历史。

目录为 `eventqa-source-coverage-check20-SxzhKdHW/source-coverage-audited-replay-9nVXghDs/`。两套原生评分分别独立复算 40 条，配对回执 `assembled-pair-verified.json` SHA-256 为 `6dff21b67838c9e100dc29566c481819c2b8bc556bee8d87ad84b0be3144df42`。补充阶段 `composition-verified.json` 为 `1aaa51959aa0850afdfa372adb2a6ced1a97a43486feb1d2f9c8b632ea0dd130`，`native-verified.json` 为 `ccd454cefa79ce058059c96f7cbe06533f8a6d0d1b1e14c92d4169ce5d7c5c14`。第一次复放假设主入口会生成独立核验文件，因文件缺失退出。第二次分别重建两套原生会话、核验评分及冻结输入后运行，没有重启两套 SDK。

`fe74e87` 将实际返回的模型名保存到全部 MemoryAgentBench 的原生答案回执。24 上 SDK/HTTP **291** 项及评估契约 **124** 项通过，从真实 EventQA 回执独立复算旧格式 10 个判分及含返回模型的 10 个判分。隔离副本中只修改候选或 BM25 的返回模型名，两侧均被复核拒绝。核验 `mab-response-model-receipt-krCVlJJB/offline-guard-verified.json` SHA-256 为 `4ec9ead9ac37ed3b51e418037e11fdaf75dee0e1a7f5cf1e1c37fd1070356898`。 新版本真实 EventQA **3/3** 对完成，Advanced 与原生 BM25 均为 **3/3**。独立核验 **6 条**新回包均来自冻结模型，原生评分复算一致。`response-model-verified.json` SHA-256 为 `737485d0d30f3e9a3dae9033ef0be2c15e0719614aa968ed3f81756be512f200`。

#### 来源遗漏阶段与末位名额消融

从独立库回读初轮十道题，逐字复现短名单交付。EventQA 被全文回放补到的 **8 次**来源交付中，**4** 次在关联片段筛选时已被移除、**4** 次进入 alime 后未被短名单保留。FactCon 32K 的 **2 次**缺口均发生在 alime 后。核验同一获准版本和实际收件，不读取参考答案作筛选。回执 `session-missing-source-stage-audit-nMXKaq4a/stage-verified.json` SHA-256 为 `a6b7927e9fd58f502e2c0b7af807caa859f77b4ad1978342370c2c6dc07b9e01`。

SDK 实验 `b8f37ac` 只让最后一个片段名额在已打分候选中优先保留尚未出现的原始来源。分数、原始区间、其余名额和预算相同，**16/16** 题的两臂实际 alime 请求摘要与分数完全一致。EventQA 五题中一题增加一个来源，FactCon 32K 五题中两题增加，FactCon 262K 六题中两题增加。五道改动题均重新作答，未改动的 11 题沿用已核验原件。所有配对有效，EventQA 两侧均 **2/5**，FactCon 32K 均 **5/5**，262K 均 **6/6**。逐题判分保持一致。本轮各原生对照为 BM25 **3/5**、agentmemory **4/5**、agentmemory **4/6**。运行目录 `session-source-reserve-pair-dSwMvr6H/` 保留实验提交的 Git bundle、292 项 SDK/HTTP 和 124 项评估测试及原生回执。召回复核 SHA-256 为 `134bdc3460e05523e11773d6c09824c2c7d11661cd260801a67407427468beb1`，原生复核为 `6df55b7bfd953a3283054f0fea8ed096d608af985b2e6d39e941c46d3bc6a9b6`。实验保留在研究分支。

粗粒度证据可能补回完整关系，也可能干扰精确问答。同一会话装配的 ReDial 和 InfBench 任务迁移已在 24 完成，结果见下节。后续可用请求内各粒度排序的可靠度来判断何时保留较大范围，须单独验证是否能跨任务选对证据。[多粒度置信融合 UMG-RAG](https://aclanthology.org/2026.emnlp-main.2104/)

#### ReDial 推荐与 InfBench 摘要的原生迁移复验

24 上两套 SDK 用同一 Qwen、共享 Conan/alime、预算、官方摘要裁判与五道公开开发题，从空库分别准备历史。独立复核 **5/5** 对和两次运行的 20 个原生评分。会话短名单摘要 F1 **3.44%**、官方 Advanced **7.53%**，差 **−4.09 个百分点**，1 胜、3 负、1 平。召回 P50/P95/P99 分别为短名单 **1,722/5,082/5,082 毫秒**、官方 Advanced **1,659/4,067/4,067 毫秒**，入模正文中位数 **41,612→4,578** 字符。

原生 BM25 的五对请求正文、请求参数及返回模型逐一相同，重答的五份正文均变化，三题的裁判分数变化。与短名单同轮的 BM25 摘要 F1 为 **3.90%**，与官方 Advanced 同轮的 BM25 为 **8.27%**。两套独立对照分别保留。这个小样定位了跨任务退化，摘要随机性须在更大冻结面板上继续复验。Advanced 默认保持现有装配。

对照原生裁判识别的参考要点，官方 Advanced 每题平均命中 **6.4** 个，短名单命中 **1.2** 个，平均召回率从 **25.35% 到 4.82%**。这解释了该轮摘要评分差异的构成，具体漏交的要点来源仍需验证。

ReDial 的原生 Recall@5 在 **5/5** 对有效样本中，官方 Advanced 与会话短名单均为 **40%**，原生 BM25 **20%**。会话装配相对官方 Advanced **1 胜、1 负**。BM25 的五份入模上下文各自一致，两次运行有三题的答复不同，五题的判分一致。两套 Advanced 的召回 P50/P95 分别为 **4,069/7,282** 和 **5,422/7,891 毫秒**。

原件位于 `session-evidence-redial-infbench-transfer-DmfUZwSd/`。独立核验所用 NLTK 对共享可写目录拒绝加载。使用仅本次复核的私有资源副本后，按原协议核验 tokenizer 字节指纹，原始评分回执和共享目录均未变更，也未重复发起模型请求。`independent-native-audit-xucLZxWG/infbench-paired-verified.json` SHA-256 为 `984926ab8c3c92661fd541e90ea78b96be9d15b3cd8cb9091ddb4bf42ef99f2e`，`infbench-control-variance-verified.json` 为 `7c4d49d41e41fc0d0d74671e4fcd964f755b40a5dbda9182e59ff72a18a8fb71`。 ReDial 使用原生运行的 NLTK **3.9.1**、冻结电影实体字典和 `PYTHONHASHSEED=0` 复算。两项联合回执在 `independent-native-audit-xucLZxWG/native-runtime-redial-tDNEgY5j/`，`paired-verified.json` SHA-256 为 `82d7f0a23cb4629ad10f5843cccf65e75be7fc8aa099f6e25b12a74c084b3b2e`，`score-diagnostics.json` 为 `b92e29f2eeaa87e47df2a390ca449300b0c169461446c2c8b979df66e8401d88`。

#### 从原始版本直接形成树形摘要

`91f0b79` 让现有 `tree.summary` 从同一主体、同一空间的原始来源版本和已有记忆直接构建树。宿主可在后台提交一组有序 `SourceRef`，摘要保留直接来源的精确版本和中间节点的父版本。无需先复制原文发布经历。条数和正文预算都已满足的原文仍可按原引用交付。生成前的权限、来源留存、版本和撤回核验继续生效。[SDK 装配及接入](../docs/guides/evolution.md#按交付预算保留多段摘要)

24 在当前冻结开发题单与历史树形摘要回执的 **5** 份重合公开历史上，用直接原始版本复算 **181** 个原文块、**46** 份冻结形成响应。实际请求指纹逐条匹配历史模型响应，发布 **46** 条摘要，额外发布的原文经历为 **0**。重启 SQLite 后批量回读，**5/5** 份入模正文和各节点覆盖范围与历史回执吻合。按已选引用批量回读并组装的 P50/P95/P99 为 **7.67/11.42/11.42 毫秒**。回放不发模型请求，这组耗时不包含在线候选检索或重新形成。24 上 **293** 项 SDK/HTTP 及 **124** 项评估测试通过。

同一五题使用当前 Qwen、原生摘要答题模板和裁判重新作答，**5/5** 对有效。直接来源树形摘要 F1 **17.12%**，同题已核验的官方 Advanced **7.53%**、会话短名单 **3.44%**。树形摘要相对 Advanced **+9.59 个百分点**，3 胜、1 负、1 平。原生 BM25 的两份旧回执分别为 **8.27%、3.90%**。三种方案使用 **48,000** 字符上限，树形策略最多交付 **10** 项，入模正文中位数 **40,861** 字符。本轮只为树形上下文发出 **5** 次答案、**15** 次裁判请求，重新核验当前返回模型及原生评分。由于复用了历史形成响应，得分验证覆盖本轮已形成的树及下游输入。

目录 `infbench-source-tree-proof-iDAb44BP/source-compact-replay-TBYaz3ZX/` 的 `tree-replay-verified.json` SHA-256 为 `105fc1ba5d7807100b588561e8b35efbaa4849c0890e8e53b8242a27e6b9cf18`，`native-tree-verified.json` 为 `c9960a56db795bb16bc0ca9900526f536063725bca05fe0c1166d2004877f34a`。另在 `infbench-source-tree-proof-iDAb44BP/live-formation-Na2NmOel/` 启动同五份开发历史的重新形成，使用当前 Qwen 和独立节点缓存，记录真实停止原因、后台形成、可回读证据及各阶段耗时。活跃任务保留共享并发控制和冻结题单。形成后的原生复核已排队。

24 的第 4 份开发历史在网关传输超时前保留 **11** 份成功摘要生成及相应持久化库。已核对 SQLite 和形成代际，从这份库的独立副本续跑同一历史，保留原失败、模型参数、顺序、证据预算和第五份历史的原作业。恢复及其单独原生判分在 `recover-formation-timeout-shnS9ExA/`。验证脚本只在两份原生回执都结算后核对题目不重叠、已提交摘要响应未改变，再合并共同有效结果，目录为 `current-native-merged-gcJWNN4e/`。当前开发复验没有访问独立留出。

**重新形成结算。** 24 在原先五份公开开发历史中完成 **4/5**，四道原生题均取得有效配对。真实新形成的树形摘要 F1 **42.77%**、官方 Advanced **7.36%**，差 **+35.41 个百分点**，4 胜、0 负。同四题的历史树形上下文重答为 **15.20%**，会话短名单为 **4.31%**，原生 BM25 两次重答分别为 **7.76%、4.88%**。真实形成与历史形成使用不同的生成设置，成绩保留各自回执。4 次答题及 12 次原生裁判调用均独立复核，墙钟 **57.61 秒**。后台正常结束的四份历史分别耗时 **127.88、431.34、243.04、297.35 秒**，已选证据在重开 SQLite 后回读和组装的 P50/P95/P99 为 **6.52/19.11/19.11 毫秒**，范围只包含本地回读与组装。

缺失的那份历史在独立库中复用全部 **11** 份已提交摘要，新增 **4** 份完整摘要。其余合并收到 **4,096** Token 的长度截断结果，未发布该节点，也没有生成答案或裁判分。首次形成共收到 **73** 份网关响应，单历史续跑收到 **10** 份，截断响应都保留原件。原生复核 `live-formation-Na2NmOel/native-on-fresh-fJaf687r/native-tree-verified.json` SHA-256 为 `09fe66f1ed9810402f87063c271f09368b9ab324be6a9849ac06541f28e212e4`，恢复回执 `recover-formation-timeout-shnS9ExA/fresh-formation-verified.json` 为 `ca439bdbf053dff5e09716e7c44bff92ed990c96dfe15e667167214a54c7b45f`。这一轮来自相同的公开开发题，旁路选配保持，留出集仍封存。

**截断恢复及第五题结算。** `b1ee4df` 给树形摘要增加可选的 `retry_target_chars`。只在模型报告输出截断后采用更短的写作目标，重试仍核验并使用同一组完整依据。第一次按 4,000 字符目标重试时，真实 Qwen 的 4,096 Token 请求正常结束，返回 **12,402 字符**。之前把写作目标当作硬上限，阻止了发布。现用这份经收件核验的完整响应从独立数据库恢复，保留 **15** 个已提交版本，新增 **1** 个节点。重开后从 **4** 个交付项回读全部 **20** 个原始版本，入模 **47,795** 字符，符合 48,000 字符的实际交付预算。恢复过程中复用了两次已核验的截断信号以及完整响应，新增形成请求 **0** 次。恢复验证 `summary-target-recovery-rZ2Av5cW/real-recovery/recovery-correctness.json` SHA-256 为 `d161e94afe9789be56c5604ab69e2fe9de759d77cc0ecd8d43f10df1827c494e`。

第五题按原生协议重新答题，F1 为树形摘要 **12.07%**、官方 Advanced **8.25%**、原生 BM25 **10.34%**，原生复算用时 **17.22 秒**，包含一次答题和三次评分。与先前四题分开验证后合并 **5/5** 个有效开发配对，树形摘要 **36.63%**、Advanced **7.53%**、BM25 **8.27%**，树形摘要对 Advanced 高 **29.09 个百分点**，5 胜、0 负。四份历史沿用原形成流程，一份采用上述定向恢复。分阶段计分回执 `summary-target-recovery-rZ2Av5cW/real-recovery/staged-native-development.json` SHA-256 为 `aaf7deb34dadad3e5a6946ee93e9d4d97977c37a33b6de038c149435d7f8d4d2`。24 的 **296** 项 SDK/HTTP 和 **125** 项评估测试通过。继续用公开开发样本验证规模和跨任务效果，独立留出保持封存。

**公开开发扩测。** 在 24 以轮换种子 `infbench-source-tree-expansion-2026-W51-v1` 调用官方 `check-20` 分层抽样。从同一已登记公开开发池取得 20 个对照单位，按完整历史指纹排除此前五份，并冻结首 15 份不同历史供树形候选使用。候选与此前五份的完整历史重叠数为 **0**。原生 Advanced 和原生 BM25 的 20 题对照已启动，树形形成也在三个独立历史槽内开始。每份历史写入独立 SQLite 和正文目录，保持同一 Qwen、48,000 字符交付预算及 4,000 字符截断重试目标。原生重答会核对同一题序与实际对照回执，只在三方均有判分时计入共同有效数。该公开面板曾有历史评估，扩测属于分组不重叠的开发复验。计划和执行记录在 `infbench-expanded-development-Zl09KYCG/`，`frozen-plan.json` SHA-256 为 `c8210e8d07911ecf1ba9a946e32e2898f9c927466af6d9c75286d962003d8ad3`。

**逐题原生复核。** 树形形成和两侧控制继续并行。24 的评分进程在每题形成、Advanced 和 BM25 判分均就绪后，核验冻结题序、同一原生评分协议、请求与返回模型，再登记该题的有效配对。对照的历史判分用归档回执复核。已发布 **3/15** 对，树形摘要 F1 **33.93%**、官方 Advanced **10.62%**、原生 BM25 **4.30%**，树形三题均高于两侧。三题共新增 **3** 次答题、**9** 次裁判调用。进程在全批控制结束后还会复核对照的一致性。各题回执与进度分别在 `infbench-expanded-development-Zl09KYCG/native/native-rows/` 和 `native/progressive-status.json`。三份配对回执 SHA-256 为 `08cc9ecf1a35bd4c7658f49a8f98c31542a443e7ceea36d6558ed7619b83e1f7`、`e83852ffeed0db4b737596e47410a4f13ce9d76a036beddb63e37a41e0d7cefc`、`b63a3994f2209990cb15551d7aaa84004730bbfa01ee72cb4359332a84ecd39c`。

**公开扩测结算。** 15 份完整历史全部完成，与前五份无历史重叠。24 上独立复核 **15/15** 个有效配对和三侧 **135** 次原生裁判响应。树形摘要 F1 **35.90%**，同环境官方 Advanced **9.16%**，原生 BM25 **9.55%**，分别领先 **26.75** 和 **26.35** 个百分点。相对两侧均 **13 胜、0 负、2 平**。树形摘要覆盖了平均 **78.03%** 的参考要点，原生精确率 **24.76%**。后台为这 15 份历史发起 **249** 次形成请求。原生扩测属于公开开发范围，外部最强可比对照待验证。最终评分 `infbench-expanded-development-Zl09KYCG/native/native-tree-verified.json` SHA-256 为 `340e02d5e64e43058618e6952e06aef6d9263342466c03f344c582bf62ea8f70`。独立复算 `infbench-native-metrics-audit-9NzmXb1B/final-audit.json` 为 `b145023df1dbfb7f667ff35130fca15ade5021edad03fd511c5d3ee5aef64c67`。

**按问题补充摘要来源。** `8b3d886` 允许给 `source.lineage` 注入检索器，只按查询对已选摘要的可见精确来源排序。在交付阶段通过原有原文区间策略和预算控制追加出处。24 用相同的 15 份持久化公开历史及正常 SDK 召回复放，原始上下文 **15/15** 逐字保持，**12/15** 份追加了合计 **29** 个原文片段，每段都按 SQLite 回读版本核验坐标并计入同一字符预算。将白名单缩到原交付版本后，15 份都只返回原交付。本地召回 P50 **9.30→165.25 毫秒**，P95/P99 **22.56→465.26 毫秒**。离线回放无新模型调用，300 项 SDK/HTTP、125 项评估测试通过。官方配置仍保持当前默认。回放 `ranked-summary-lineage-SNvVJY3z/public-replay-GeRFVTbp/verified.json` SHA-256 为 `72353b1e6594ac21eb5f6b5e7deb6eaced4b7ba71d89c6968c6056646a1b8dce`。[装配示例](../docs/guides/retrieval.md#从已选摘要中按问题补充原文)

**补原文后的原生重答。** 按原冻结顺序取前三个 SDK 交付实际变化的公开题。使用相同 Qwen、预算、答题模板及原生裁判，两侧均重新作答。**3/3** 对有效，多节点原交付 F1 **36.47%**，追加原文 **22.36%**，相差 **−14.11 个百分点**，三题均退化。要点召回率 **68.97%→86.67%**，原生精确率 **24.85%→13.81%**。同题原归档 F1 为树形摘要 **32.93%**、Advanced **7.80%**、BM25 **0%**。旧树形侧两次重答达到输出上限，追加原文侧零次；本轮未观察到精确率改善。墙钟 **83.67 秒**，新增形成调用 **0** 次。补原文继续选配。已核验原生回执 `ranked-summary-lineage-SNvVJY3z/native-live-V42FQDtd/verified.json` SHA-256 为 `ee21e37c5428b2ec567b13aa834ce7bdd33902855c5b78f101745f297b39fb2c`。

**限定版本的 BM25 分词复用。** 先测量 SQLite 回放中来源排序、区间定位和最终复核各阶段。直接注入 SQLite FTS 时，只有 **8/15** 份交付与作用域内 BM25 完全一致。采用 `ad69107` 后，文档级 BM25 在限定具体版本时复用原文写入时已持久化的分词，仍在限定候选内计算分数。无索引的来源保持逐字回读和原分词。24 上两臂用相同 15 份 SQLite 历史，各重复执行 **45** 次，交替测试先后顺序。两臂的原文坐标、引用及最终交付 **15/15** 逐字相同。完整召回 P50 **81.82→60.82**、P95 **245.29→138.85**、P99 **259.12→156.41 毫秒**。原文排序 P95 **204.10→93.24 毫秒**。此处耗时是本地 SQLite 召回，涉及当前候选的权限、版本和预算复核，无新模型调用。24 上 **301** 项 SDK/HTTP 与 **125** 项评估契约通过。阶段剖析 `ranked-summary-lineage-SNvVJY3z/local-latency-profile-1RupNzmn/verified.json` SHA-256 为 `fe9f20928b2bc321fb491809077f6a5c7cf57dcd71e1890f6c106d085ea7a406`。配对回执 `scoped-source-terms-QKBYvKOw/paired-performance-vkua6vgp/verified.json` 为 `a24eae7e611fd100f43376dc52df5fa9075405899b6d98fe6599a87030a3f806`。

**输出长度与原生精确率。** 对扩测中的 **13/15** 个共同有效配对独立复算。逐题按原输入和回答摘要校验答题回执，用官方裁判原件重算三侧 **117** 次有效裁判响应，新增模型调用 **0** 次。树形摘要的 F1、要点召回率和原生精确率为 **37.79%、76.80%、26.43%**。同题 Advanced 为 **8.35%、39.11%、5.41%**，原生 BM25 为 **8.83%、29.47%、9.11%**。输出截断数分别为 **5、2、0**。树形摘要截断组平均 F1 **50.83%**，正常结束组 **29.64%**。两组源历史不同，不能由此估算扩充输出预算的收益。原生精确率衡量回答与专家摘要的吻合程度，已有回执未逐句对照全部原文。复核位于 `infbench-native-metrics-audit-9NzmXb1B/audit.json`，SHA-256 为 `d2f42456d1e670336ecbee45153a6e7a8f7cf4ae6018f8f81e3f164164eda7cb`。

基于同一公开开发题单的前 **3** 份历史，已启动同题末层合并消融。两臂共用冻结原文、初次形成回执、SDK、任务提示、答题上限及原生裁判。候选仅将原来交付的摘要节点通过 SDK 再合成一个可回读的有版本根节点，保持来源与顺序。形成阶段不接收问题和参考答案。原树形上下文和新根都用相同模型重新作答，控制重复生成带来的波动。一份历史在额外合并阶段触及输出上限，未发布根节点。另两份发布成功，沿来源链覆盖 **220** 个原始版本。两题的根节点正文缩短至 **8,400** 与 **9,099** 字符。独立评分从已形成的 SQLite 副本恢复，保持原条件并且不新增形成调用。形成和评分分别位于 `infbench-final-consolidation-nmBMH0ES/` 与 `infbench-final-consolidation-score-QfUIDGjv/`。

末层合并的 **2/3** 个有效配对已按原生评分复算。两道均退化，树形重答的 F1 **27.58%**，根节点 **20.51%**，相差 **−7.06 个百分点**。要点召回率 **88.31%→48.00%**，精确率 **18.28%→13.04%**。两臂都保持原 1,200 Token 回答上限，树形两题中一题截断，根节点两题均截断。原 Advanced 和 BM25 的同题归档 F1 分别为 **4.11%**、**0%**，与两臂重答单列。本次用时 **124.49 秒**，完成 **4** 次答题及 **12** 次原生判分验证，从已形成库恢复后新增形成请求 **0** 次。保持树形的多节点交付。评分回执 `verified.json` SHA-256 为 `b53244a78093c7fd67b4c9247db2f0a495ae0e74cf58816f9d78241ade58239b`。

**后台并行形成。** `1a29119` 让 `tree.summary` 在同一层并行处理条数预算已确定必须合并的相邻组。每组外发前独立复核来源版本及数据策略。达到条数边界后，从已发布正文决定是否继续，交付顺序与缓存键沿用串行方案。若某组失败，已发布的同批节点可在重试中复用。24 的 **299** 项 SDK/HTTP 测试和 **125** 项评估测试通过。

用 InfBench 扩测最先冻结的五份已完成历史与归档 Qwen 响应，分别从原文重建串行和四组并行装配。两侧在五份中均保存 **301** 个原始版本，交付 **25** 项，重放 **73** 次已归档摘要结果及 **3** 次可由归档请求复核的短摘要重试。逐题对照交付引用、每条引用的来源数组、完整入模正文及原始运行正文全部相同。回放峰值从 1 变为 4，无新增模型请求。这是形成行为和并发准入验证，真实 Qwen 小样在同一原始版本前缀上比较串行与两组并行，共用现有生成准入。两侧各完成 **2** 次形成请求，模型和请求参数已核验，发布的节点 ID 及来源版本一致。串行 **24.77 秒**，两组并行 **36.17 秒**。并行臂两次准入等待分别为 **13.85、23.78 秒**，两臂实际网关在途峰值均为 **1**。本轮未观察到加速，默认保持串行。真实回执 `parallel-summary-sdk-MDq6wxR0/live-canary-a2U9XwOb/verified-live.json` SHA-256 为 `8d41fa6e79d452a245a53430424c762ef38052e966d01c3581c154a93b060e80`。独立回执 `parallel-summary-sdk-MDq6wxR0/replay-lineage-bDZBqrfQ/verified-replay.json` SHA-256 为 `f4b802f8b3d92253ea412953dd72a35e676eeab8078a45370d11a2112bdeae8d`。[SDK 接入](../docs/guides/evolution.md#按交付预算保留多段摘要)

**多人来源。** `09aba2c` 支持宿主显式传入摘要主体，把同一可读写空间的不同发言人原文整理到同一棵树。模型收到真实发言人与已有时间，已有记忆须属于指定主体。生成的摘要保留精确源版本和父节点，按主体隔离复用。24 上 **294** 项 SDK/HTTP 与 **125** 项评估测试通过。真实 Qwen 用一次生成分别保留 Alice 的蓝色设备与周一、Bob 的银色设备与周四；重开 SQLite 后精确回读两份源版本，重复整理没有生成请求。验证 `shared-subject-summary-HqtMzhDG/live-proof-liy829pT/synthetic-verified.json` SHA-256 为 `e6f5a450d77fd3d4c73a0dac01188cf7fa5a02e96d736bc1c8be2c83302fe0b6`。LoCoMo 已另用一份完整公开历史、冻结前五题和原生 Counterparts Conan 回执启动验证。形成调用只读原始发言，统一 SDK 配置保留原装配。[Python 接入](../docs/guides/evolution.md#按交付预算保留多段摘要)

**多人摘要的输入预算恢复。** LoCoMo 这一份共有 **675** 条原始发言。后台形成停在 **8** 个已提交节点，合计正文 **85,024** 字符；最短的相邻合并实际需要 **16,269** 字符，超过原配置 **16,000** 字符。24 用 `e67bb8c` 离线重开 SQLite，稳定返回 `SummaryInputBudgetError` 的八个精确有序引用，覆盖全部原始版本，新增模型请求 **0** 次。测试验证可以用异常中的引用从这一层继续，**297** 项 SDK/HTTP 和 **125** 项评估测试通过。真实复核 `summary-input-budget-proof-ZfuW4P5M/sdk-stall-verified.json` SHA-256 为 `02d3115183f46e384ba89f516f86eef4a29688ac2bcb2e1e47f54005daf1b055`。

在独立库中将模型输入上限调至 **48,000** 字符，从这八个节点续跑。随后收到两次因 2,048 和 4,096 Token 上限导致的输出截断。从已核对的 **49** 个持久化节点恢复并启用短输出目标，沿用 48,000 字符交付预算、公开历史、模型和原生五题。最后一段恢复历时 **140.80 秒**，收到 **6** 次新的 Qwen 形成响应，复用 **2** 条截断回执。重开 SQLite 后从 **5** 条摘要精确回读全部 **675** 个原始版本，保留两位发言人。入模正文合计 **46,179** 字符。

**多人摘要的原生对照。** 五道公开开发题中 **3/5** 对有三方原生判分，其余两题缺少冻结对照判分。在共同有效题上，纯摘要 **2/3**、官方 Advanced **3/3**、原生 Counterparts Conan **3/3**，纯摘要对两侧各少答对一题（**−33.33 个百分点**）。原生重答与判分历时 **58.54 秒**。独立重开 SQLite，逐字核对了摘要交付。同三题的五条标注原话均可沿摘要溯源，完整入模的原话为纯摘要 **0/5**、Advanced **4/5**。唯一退化题的正确对象和错误对象都出现在两侧入模上下文，现有证据无法归因到信息缺失。继续测试少量摘要对原文的增量价值，纯摘要保持选配。

运行位于 `shared-subject-summary-HqtMzhDG/live-proof-liy829pT/resume-input-budget-Sm011DSt/recover-output-snapshot-JAS9eKDX/`。`dialogue-formation-verified.json` SHA-256 为 `5802998096ee961c2eb398fef1f742eeeb8fba53088a628abcfb3121cc4206bb`，`dialogue-native-verified.json` 为 `a753693523e5bc1a61bbc50b209d22cf3080a6179231dcdd25c4159bd50635d1`，`delivery-diagnostics.json` 为 `fcea27a7637aea1babcc9b29fad125a4057282378b234dd1afec65a98ebd4bef`。

**在原文后补一条摘要。** 同一公开历史的三道有效题用同一网关和原生裁判重答。两臂保留归档排名的前 **159** 条原文及顺序，候选在第 160 个位置添加一条已持久化、在字符预算内的词法命中摘要。原归档 Advanced 使用的是 160 条原文。原文前缀与前缀加摘要均答对 **3/3**，逐题同分。新增摘要使入模字符中位数由 **34,502** 增至 **47,611**，未观察到答题收益。整轮答题与复核用时 **84.32 秒**，含 6 次答题、6 次原生判分、0 次新形成调用。同一历史的高分基线限制了本轮可观测收益。先观察其他开发历史，再决定是否扩大此候选。回执在纯摘要运行的 `raw-prefix-overview-retry-RY04Twtg/`，`frozen-plan.json` SHA-256 为 `6867a21886ca62cc2b1dc79474d65f1c3f62baaf3883bf7640ef12de8216d9df`，`pilot-verified.json` 为 `afb31f3a6e86df3cdd4c112b6f058f48b42d2f240f3a6012d103f6593047a6df`。

#### 短名单补充关联片段的原生消融

在 `session.passages` 内把原短名单作为 `support.passages` 的 `anchor_filter`。保留已选区间，从本轮已获准的候选补充与起点共享新词项的片段，共用每个起点一条的总名额。两臂各复核五题，每臂每个面板均有 5 次 alime 请求及 5 次答题请求，形成和召回的生成式调用均为零。BM25 和 agentmemory 的逐题对照交付保持一致。使用同一组合运行两项公开开发面板，原始 Advanced 分数沿用同题上一轮。

| 面板 | Advanced | 原短名单 | 补充关联 | 同题对照 | 对原短名单胜负 | 入模字符中位数 |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| EventQA | 4/5 | 2/5 | 2/5 | BM25 3/5 | 0 胜、0 负 | 2,244 → 6,818 |
| FactCon 32K 单跳 | 3/5 | 5/5 | 4/5 | agentmemory 4/5 | 0 胜、1 负 | 1,017 → 1,810 |

EventQA 召回 P50/P95/P99 为 **1,913/2,628/2,628 → 1,933/2,666/2,666 毫秒**，FactCon 32K 为 **285/494/494 → 406/557/557 毫秒**。两项五题的上下文均改变。新增片段未恢复 EventQA 的答题分数，32K 少答对一题。本次组合保留为实验回执，官方装配采用原策略。

24 回执在 `session-shortlist-support-VS6OYVWj/`。`eventqa-full-comparison.json` SHA-256 为 `415459e940f05bbdb225ee51fe1c51c5b0e08f168790dccf8d875955693bcdbd`，`factcon-sh32k-comparison.json` 为 `cdd13816649bbcb27c8f530a4daf9da89b3429c987e6cb643e4a09d6ba27671d`。下一轮保持官方 Advanced 的检索和组装，只加入可回溯原文的事实形成，同一配置送往两个面板，独立记录写入模型、派生事实及实际交付。24 的预备回执为 `advanced-background-facts-PMpye1w2/`，配置 SHA-256 为 `5972ebfd9f35acf3c93e8b6d90045de53be7cb8a2f9542689381092a3791b054`。

#### 给已选片段补同一原文的前后文

从持久化归档逐字重建原交付。只在同一来源版本已被检索通道按全文提供时，在选中区间的两侧各增加最多 160 字符。每次加入前用原格式核算预算，保留全部原有引用、区间和顺序。FactCon 32K 的 20 题和 EventQA 的 5 题均改变了上下文，参考字面覆盖分别保持 **20/20** 和 **0/5**。这项检查只统计文本匹配。两项入模字符中位数分别 **999→4,774** 和 **2,244→6,084**，本地扩窗与试装 P50 分别为 **0.18** 和 **0.46 毫秒**，未计读取、排序及模型时间。

同 Qwen、原题和原生评分重新回答两臂。EventQA **5/5** 对有效，两臂均 **2/5**，同题官方 Advanced **4/5**、BM25 **3/5**。FactCon 32K 从已经完成的 20 道开发题中按固定散列选取 5 道，排除旧初试的两道重复题，**5/5** 对有效，两臂均 **5/5**，五道同题的官方 Advanced **2/5**、原生 agentmemory **5/5** 沿用已核验原件。两个面板逐题均为 0 胜、0 负，各核验 10 个原生答题交换。测试范围均为已接触的公开历史，未打开留出。局部前后文扩窗保留为实验。

24 回执在 `shortlist-neighborhood-replay-4J0KsJy3/`。`offline-verified.json`、`eventqa-full-native-verified.json` 与 `factcon-sh32k-native-verified.json` 的 SHA-256 分别为 `585e4eaf4ff4fe51bc7d4826a7cfc343d439fe01eac4ba2d9345c84d35d67cbf`、`ca0e772e13cbeee6d6c40ca654b9bd3e84abd65cafa5d889ffddd8aeb1c46511` 和 `961c20ec4184c07015ff2162face50ecb5721db186491d8d6ff3a4cf5c462f6b`。

#### 完整历史的事实形成与分层交付

对两份 EventQA 和一份 FactCon 32K 公开开发历史重新打开逐题回执所绑定的 SQLite。共 **300** 道题的统一预设仅交付 `source`，三个库的当前派生记忆、声明及引用关系均为零。EventQA 两份历史分别有 **128/131** 和 **181/182** 份原文超过语义事件 Reviewer 的默认 **16,000 字符**分批界限，FactCon 32K 有 **8/9** 份。超长原文当时会独占一批。这些历史可检验文档形成及证据交付的改进，已有原文入模成绩单列。

##### 单份原文的输出截断恢复

`bde34486` 补齐已启用截断拆分时的单源路径。多条来源仍按消息边界拆分。只有一份原文时，复用现有句界切分规则区分两个连续范围。每次请求重新核验原始来源版本及权限；主体、引文和限制只能取自该次实际提供的文字。两段完成后统一提交，同一版本任一段识别到使用限制时，只发布限制。默认拆分深度仍为 **0**。[形成指南](../docs/guides/formation.md#从编号原文段形成语义事件)

24 用统一 Qwen 对一份合成原文做受控测试。两臂给同一完整请求设置 **1 Token** 的输出上限，实际均收到 `length`。关闭拆分时发布 **0** 条，启用深度 1 后两个子请求分别获得 `stop`，发布 **1** 条完整语义事件。真实收件共 **4** 次。关闭并重开 SQLite 和正文本地文件后，确认事件版本可召回，原始区间为 **[0, 109)**、**[110, 222)**，分别支持有条件的计划与随后改期。工程复验覆盖真实模型截断、原子写入和原文回读，公开任务得分继续按各自冻结批次计算。

24 的 **401** 项 SDK／HTTP 测试和 **151** 项评估契约通过。回执目录 `$HOME/best-memory-eval/receipts/semantic-single-document-QCG5SJAx` 下，`actual-qwen-recovery.json` SHA-256 为 `30cf5be4378eda6369cdcfbe3e8f274dd16dc76a7d32a98232dfa3c3b1ecf8be`，`reopened-evidence.json` 为 `05d963827d38f89cb3f3b4f3b012ade16c5d3a6614f791c71dbc38829308bd35`，三个公开历史的 `public-history-formation-inventory.json` 为 `bb408589d464c2e4eb227f886dd3f37a1407cd5aaab96c9bc23fdce4ee7c5e0a`。

##### 分层交付的原生配对

在 EventQA 的真实后台形成批次运行期间，先从已完成的第一份历史冻结一题做离线复验。131 条原始来源形成 **3,525 条**事实，形成用了 **948** 次模型调用，准备耗时 **7,946 秒**。该题在线召回 **4.59 秒**，召回阶段生成调用为零。原排名有 **862** 条事实候选，实际交付 **115** 条事实和 **2** 条原始来源。按层分配仍交付相同数量，正文顺序有变化，当时未重答。关闭事实交付后，入模正文从 **47,983** 字符到 **34,573** 字符，与此前官方 Advanced 同题的入模全文逐字相同。带事实和已有纯原文回执均答对，原生 BM25 答错。复核四次原生交换，本次补充检查新增模型请求为零。该结果只说明首个已完成问题的证据交付与答题。

回执目录 `eventqa-formed-facts-prefix-QMqdkJgz/verified-prefix-pNDB9Bil/`。离线回放 `offline-verified.json` SHA-256 为 `c370144bdbd2785e033f8b973018f36d4c1edb4ec5c62d2e983f301483611d9a`，原生复核 `first-native-verified.json` 为 `b6412f108e4f4b843817b8b394aefd4c7efbd155e507207ce1d84ff10eff22d0`。只读取原件，后台形成和最终复验沿用原批次。


FactCon 32K 的五道公开开发题，固定 Advanced 的检索和组装，只加入逐字引文事实形成。独立复核 **5/5** 对，两套 SDK 均 **3/5**，1 胜、1 负，原生 agentmemory **4/5**，对照交付逐题一致。一份完整历史发出 **151 次**形成请求，写入 **2,240 条**事实，五次召回共有 **4,756 次**事实候选和 **788 次**事实交付，原文交付 **12 次**。后台准备为 **1,492.23 秒**，在线召回 P50/P95/P99 从 **370/384/384** 到 **2,145/2,720/2,720 毫秒**。两臂均无召回生成请求。回执 `advanced-background-facts-PMpye1w2/factcon-sh32k-formation-comparison.json` 的 SHA-256 为 `75c1184e6d3f72609edb51e9f8d826d62709ac70c887240d792e04cd19bddab1`。

五次召回的阶段中位数中，排序 **260→1,255 毫秒**，存储检索 **106→584 毫秒**，证据解析 **1→270 毫秒**，组装 **0.5→22.4 毫秒**。各阶段分别取中位数。对照与形成候选的原生输出已复核，阶段值来自逐题召回追踪。

沿用同一事实库、排序和预算，开启 `budget.compose` 的 `balance_layers`。原交付 **5/5** 逐字重建，原文交付 **12→15** 次，事实交付 **788→785** 次。参考字面均为 **5/5**。本地组装 P50 **0.23→0.70 毫秒**，未计读取和排序。原生同题重答 **3/5→4/5**，1 胜、0 负，与已复核的原生 agentmemory **4/5** 持平。核验十次真实 Qwen 作答，耗时 164.88 秒。该结果来自一份已接触的公开开发历史，分层组装维持可选。24 回执 `formed-facts-layer-delivery-dILgAWbB/factcon-sh32k-native-verified.json` 的 SHA-256 为 `31326f27503e0101b578f57446c56b251dc32e029cb2c2a803aeab3e93adc946`，离线核验 SHA-256 为 `bc9e8afb4cfd5d2b9a05c30aa324534e729f34640e5f6f746ec6ba75dfc477da`。EventQA 的完整历史形成继续沿用既有运行配置。

从已登记的 20 题开发对照剔除与首轮重合的 2 题，扩测同一历史的 18 道不同问题。复用完整的 SQLite、正文和向量快照，无需重做形成。18/18 对的组装前候选、分数和区间一致，逐臂核对 Conan 和 alime 收件。原文交付 **42→47** 次，事实交付 **2,838→2,833** 次。在线召回 P50/P95/P99 为 **1,740/2,320/2,320→1,711/2,342/2,342 毫秒**。原生重答 **11/18→12/18**，1 胜、0 负，候选比同题历史原生 agentmemory **15/18** 低 **16.67 个百分点**。同题官方 Advanced 的历史回执为 **7/18**。两轮分层组装证据均来自同一公开历史，继续作为选配。

扩测共核验 36 次原生作答和全部判分，耗时 **279.51 秒**。对照臂一次网关超时，重试后 18 对均有效。36 次成功调用取得共享准入后的模型服务 P95 为 **1.40 秒**。24 回执位于 `formed-facts-layer-check20-Ola6XC7K/`，`offline-verified.json` 与 `factcon-sh32k-native-verified.json` 的 SHA-256 分别为 `968ca9a271faa40e3bdaf69c1dcc31c1c58ab1c64c816d6204361fb4669542b1` 和 `8fc5c561d3c9dc0026efc8bae60f72177c9c7d9526e7ad11d39471da0c84fb13`。

EventQA 的事实分层开发批次完成后，旧评分进程在准备模型连接时因先前进程已退出而停止，五题的冻结入模仍完整。24 沿用同一题单、旧 `cef7893d` 形成配置、来源可见范围、两份已归档入模、预算和原生评分。用当前授权入口与归档原生依赖重新运行，**5/5** 对有效。只在组装打开 `balance_layers`，五套入模均改变。基线与选配各 **4/5**，**0 胜、5 平、0 负**。旧原生 BM25 为 **3/5**，原判分已复算。旧收件未能核验返回模型身份，新轮的两个事实层臂全部重答，验证实际返回身份和 **10/10** 个原生交换。作答阶段耗时 **51.24 秒**，没有新增形成、向量召回或重排调用。此前该回放的组装 P50 为 **0.883→1.145 毫秒**，未测新一轮完整召回和首 Token。

三份形成库共有 **11,496** 条当前事实，**11,496** 条单来源引文均有合法原文坐标。没有事实直接引用多份原文，也无事件层记录。该检查衡量版本和坐标完整性。后续针对跨原文的事件关系，需要核对两端是否都形成、是否伴随入模，先保持分层配额选配。24 回执目录 `$HOME/best-memory-eval/receipts/semantic-single-document-QCG5SJAx` 下，`stored-facts-provenance.verified.json` SHA-256 为 `c5067bd069c38d6ebcf1179a2b28f1fe79e58ff09b05c779fe1d92ba18ee5706`，`formed-facts-native-recovery-03/eventqa-full-native-verified.json` 为 `f1101fa2c88896925fb4a8a65e693651b31b01612f385468dc0e4e8802d40f9a`。

### 长来源关联片段的全局短名单

FactCon 262K 的 100 道冻结公开开发题已在 24 完成候选及原生 agentmemory 的新一轮端到端运行。独立复算 **100/100** 对，短名单 **63/100**、原生 agentmemory **71/100**，差 **−8.00 个百分点**，16 胜、24 负。仅对齐同题口径的历史 Advanced **18/100**、历史会话装配 **93/100** 单列。候选在线召回 P50/P95/P99 为 **2.02/3.60/3.92 秒**，核对候选 200 次重排及双方原生判分。该面板来自一份已接触的公开历史。短名单保持选配，同题会话装配迁移已结算并沿用这份对照。

24 的新一轮原件在 `advanced-long-shortlist-eLZCuusd/factcon-sh262k-fresh/`，重要对照摘要在 `shortlist-262k-independent-UpuX0aCI/fresh-comparison.json`，SHA-256 为 `86563e79b002d675cfd09404e9ce61846b69085121d4330389615764e5a6c470`。早期自动复核在原生任务结算前达到观察上限，最终成功后在独立目录用原评分器复算，保留早期观察回执。

#### 固定短名单和历史会话装配的呈现顺序

在同 100 道开发题中，历史会话装配独胜的 **31** 题，两臂的入模正文均有参考答案字面。**17/31** 题的来源版本、原文区间及逐条正文完全相同，差别在呈现顺序。其余 14 题的选择亦有变化。回执 `factcon-262k-shortlist-gap-bvcUwsHa/verified.json` SHA-256 为 `0b3273e8a187d17cc79ef972e769c997e921448d805230567285392a7c4e191e`，逐条正文与顺序的核对 `order-attribution.json` SHA-256 为 `b7fc3d894bb8446c1b48bcc66dd5f44eeb76fe487016659c9fcc10a51fa76a76`。

按题目身份固定抽取 24 道开发题，不按成绩筛选。短名单通过 SDK `SessionComposer` 恢复原会话顺序，历史装配按其归档的组装前相关度顺序反向消融。两套原交付各 **24/24** 逐字复现，两侧调序各改变 **24/24** 道题，原文、范围、证据数和总字符数均一致。两侧各从同一 Qwen 和原生评分重答，复用已核验的原始分臂成绩。24 的独立运行目录为 `factcon-262k-order-only-oRmu11pD/`，`offline-verified.json` SHA-256 为 `f34ce8e048c24c4ebf88c0182d5566dbab67131de06f81fcbd2af3c91efd3cf4`。

按同一规则离线复放完整的 100 题，短名单仅恢复会话顺序就重建了历史装配 **53/100** 份逐字相同的原生模型输入。其中包括历史独胜的全部 17 份同证据异序输入，另外 34 题双方原先均答对、2 题双方原先均答错。该回放没有新增答题请求。独立回执 `factcon-262k-order-recovery-OWwDIVF5/recovery-verified.json` SHA-256 为 `6d8811bf24d66cf9e5882693bfc2698bb7870702c75a5fe064aaf16ef7623a86`。

双向原生重答两轮各 **24/24** 对共同有效。固定短名单证据，只恢复会话顺序，答对 **14/24 → 20/24**（+25.00 个百分点，7 胜、1 负）。固定历史装配证据，改用相关度顺序，答对 **20/24 → 15/24**（−20.83 个百分点，1 胜、6 负）。49 次新 Qwen 请求含一次重试，共约 22 分钟，包含共享限流排队。两轮来自同一份已接触的公开历史。原生复核 `factcon-262k-order-only-oRmu11pD/native-verified.json` 的 SHA-256 为 `09a7142cd1526c231faeb470b2196888c3fc8d827c9b1f1842575f72443ef03a`。

#### 仅恢复原文摘录的会话顺序

`dbac72c` 和 `23f9d44` 给 `session.compose` 增加 `projected_sources_only`。它只重排已有定位区间、且未声明为交付组的单条原文摘录，完整消息、派生事实及已声明的组留在原位。保留选材、来源版本、正文区间、有效范围及预算。配置继续通过 SDK 与 HTTP 共用的插件装配生效。[接入配置](../docs/guides/retrieval.md#先选证据再按会话交付)

24 用实际归档独立复放 **176** 道公开开发题。FactCon 262K 的 **100/100** 份交付逐字复现全量复序结果。EventQA 的 **5/5** 份片段交付已按会话排列。LoCoMo **32**、LongMemEval-S **24**、Persona **15** 份完整对话交付全部保持原样。全过程保持每条证据的版本、区间及正文，零生成调用。

同一份 FactCon 历史上，24 另用独立 SQLite 库和真实 Conan、alime 重跑 **6/6** 道 SDK 召回。每臂核验 6 次向量、12 次重排收件，零生成调用。选材 **6/6** 一致，候选的最终交付与此前离线复放 **6/6** 逐字相同。在线召回 P50 为 **1,721 → 1,632 毫秒**，P95/P99 为 **1,864 → 1,840 毫秒**，小样计时仅用于检查额外开销。真实 HTTP 验证包括同配置与 SDK 交付一致、重开本地库、有效范围和撤回。24 的 **291** 项 SDK/HTTP 测试及 **124** 项评估契约通过。

验收目录为 `projected-session-order-fixed-slots-z34aljYe/`。跨任务回放 `cross-panel-verified.json` 的 SHA-256 为 `e625c750f7d1052243cd1635b02a28a557d7e6c8b64d2b5aa94419ca5a40cb2f`。在线回执 `live-recall-verified.json` 为 `002b743789ab839aff5db74f1dffc26a9ebed62c6145990116a3fea4850da5ed`，HTTP 回执 `http-verified.json` 为 `3de7be24033b0b92200a64fa2f31f32cfd845ffbf4a3fb92832a1553e9d92c74`。Advanced 默认继续沿用冻结装配。

同一份 262K 公开开发历史的冻结 100 题已按原生协议结算。摘录复序候选使用固定短名单的选材，候选和对照共 **100/100** 对有效。两侧答题使用同 Qwen，逐题复核实际请求、返回模型与确定性评分。

| 对照 | 摘录复序 | 对照答对 | 差值 | 胜 / 负 |
| --- | ---: | ---: | ---: | ---: |
| 固定短名单原排名 | 92/100 | 63/100 | +29.00 个百分点 | 30 / 1 |
| 原生 agentmemory | 92/100 | 71/100 | +21.00 个百分点 | 26 / 5 |
| 历史会话装配 | 92/100 | 93/100 | −1.00 个百分点 | 0 / 1 |

其中 **36** 题重新答题，原短名单 **23/36**、候选 **32/36**，9 胜、0 负。其余 **24** 题复用同一候选回执，**40** 题复用入模请求逐字一致的历史装配回执。新发 **37** 个 Qwen 请求含一次重试，扩测约 **216 秒**，包括评估准入等待。归档 `factcon-262k-projected-session-full-jmRoMsJc/native-verified.json` SHA-256 为 `869794e04d052ea889c6b8042aa9babd83366d279b5a981c905b8a71167af9f8`。这次比较支持该配置在这一已接触历史的原生领先，跨历史和独立留出继续验证。

在另一长度的公开开发历史上，用同一 SDK 选项复放 FactCon 32K。原短名单的 **5/5** 道题交付改序，历史会话装配的 **20/20** 道题交付原本已有序，内容保持不变。五道改序题原生重答 **5/5** 对有效，原短名单 **3/5**、候选 **4/5**、原生 agentmemory **4/5**。五道题的来源版本、区间、正文及预算保持一致，候选五次实际答题均核验返回与判分。该 32K 历史与 262K 有部分来源重叠，归于跨长度开发复验。回执 `factcon-32k-projected-session-transfer-fiJk3wGf/`，离线 SHA-256 为 `be309c0289f9062b5dd8011bce1242f4c05824ece1558513282e6ad819cde26e`，原生重答 `native-retry-tHN9PtRv/native-verified.json` 为 `acb90e0bcb27e71e09d45451c059d3c26904f8285b03e0bf55db3431805b8b7d`。

#### 初始全局短名单装配

历史 `49ee37d` 的 FactCon 262K 胜出装配先筛选长来源的关联原句，再用 alime 做全局片段精排。它还采用整篇 BM25、多路合并区间、上下文分块和会话组装。`b4bf162` 先将二次精排接入同一套共享 Advanced 的长来源组装前筛选，用独立 TOML 表达。主召回顺序、已有派生证据、短来源和全请求预算由原 Advanced 主路径管理。24 的 SQLite 合成回放验证长来源第二次精排实际收到 28 段并交付 12 段，短来源逐字保留，重开后交付一致，作用域及撤回复核通过。回执 `synthetic-proof-sZu0sVSs/synthetic.json` SHA-256 为 `de7677755a7e4bdeef560c7980ca406007cbdfd9621ef624d844757010f632b8`。[SDK 配置](../docs/guides/retrieval.md#在分配预算前收窄已排序的长来源)

24 使用同一宿主工厂及同一份 `advanced_ranked_shortlist.toml` 在两个公开开发面板复验。三臂保留相同冻结题单、Qwen、Conan、alime、预算及原生评分。按每臂实际版本核验收件及评分，候选的评估入口版本更新了对照复用能力。每项 **5/5** 个共同有效配对，两项均确认额外五次 alime 片段重排及零生成式召回。

| 任务 | Advanced | 关联片段 | 关联加短名单 | 原生对照 | 对关联片段胜 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 3/5 | 3/5 | 3/5 | agentmemory 4/5 | 0 / 0 |
| EventQA Full | 4/5 | 3/5 | 2/5 | BM25 3/5 | 0 / 1 |

32K 的最终交付正文字符中位数从 **4,291 到 981**，在线召回 P50 从 **498.75 到 807.10 毫秒**。EventQA 从 **10,842 到 2,244** 字符，在线召回 P50 为 **4.43 和 3.87 秒**，两轮采集时间不同。EventQA 新增退化题的实际来源数从 **48 到 13**，原生模型正常结束，两臂的最终上下文都没有逐字参考答案。当前影响定位到证据与答题变化，具体缺失关系仍需验证。三方回执 `factcon-sh32k-three-way.json` 与 `eventqa-full-three-way.json` SHA-256 分别为 `aaebaecce0e57c0423650fd6308156a9c32f81485a4ecd3738aa9695468e9c15`、`68c6f248a7c6ba11d301f16d072ddd7335abea3208f1c8a619187ce0c1e3873d`。

262K 的 12 道预先按题目身份选取的公开题，固定原排名离线复现 **12/12** 道原交付，排除此前两轮比较用过的 24 道题。关联片段与新增短名单均有 **10/12** 题交付参考答案字面，新增短名单使正文中位数 **4,643 → 916** 字符，多做 **12** 次已核验的 alime 重排。复算含选材与组装的 P50 为 **421.58 → 650.95 毫秒**。这批回放没有产生新答案。正式原生开发 100 题已另起批次；旧原生对照因 Omni 适配器和抽样器指纹不同被拒绝复用，已在同一当前协议下从空库重新运行两侧。回执根 `$B/receipts/phase1-frozen-winners-X21K24gP/advanced-long-shortlist-eLZCuusd/`，`stage-replay.json` SHA-256 为 `2b1422b3bbd028275fc85ac33cebc91e9b7c14e121466a96f86b062d1bb822cd`。24 的 287 项 SDK/HTTP 与 124 项评估契约通过。Advanced 默认维持冻结装配。

### 关联片段保留同一行的限定语

`b67a3ee` 允许 `linked.passages` 在选材完成后保留入选句所在行的可见部分。实验最多保留 256 字符的原文行，仍由同一个预算组装器核算，两个试验臂都只处理至少 4,096 字符的来源。固定候选排名、关联关系、名额、查询和渲染，从实际持久化归档复现原 Advanced 的 134 道交付，再比较逐句交付和同一行交付。24 上 285 项 SDK/HTTP 测试及 124 项评估契约通过。[接入配置](../docs/guides/retrieval.md#在分配预算前收窄已排序的长来源)

| 公开开发范围 | 同一行交付改变 | 逐句 → 同行的正文字符中位数 | 在线筛选与组装回放 P50 |
| --- | ---: | ---: | ---: |
| EventQA | 5/5 | 10,925 → 11,558 | 938.47 → 946.11 毫秒 |
| FactCon 32K 单跳 | 0/5 | 4,626 → 4,626 | 43.53 → 43.11 毫秒 |
| FactCon 262K 单跳 | 0/100 | 4,533.5 → 4,533.5 | 405.68 → 405.33 毫秒 |
| LoCoMo | 0/24 | 31,987.5 → 31,987.5 | 7.70 → 7.55 毫秒 |

FactCon 参考字面在两臂分别保持 32K **5/5**、262K **89/100**。离线不调用模型，计时覆盖选材和组装，包含当前并发负载。回执目录 `$B/receipts/linked-line-context-ZfWn4QYX/`。同目录 `replay.py` 与 `replay-frozen-factory.py` 将产物绑定到原候选归档，后者从历史提交独立核验宿主工厂和实际配置。`eventqa.json` SHA-256 为 `5fddb501bc32f36db28aeec43f892f3583e3db21234935c2d3af7128d6f3cdba`。

同样五道 EventQA 公开开发题使用同一 Qwen、题序、上下文预算和原生确定性评分，对两个交付臂重新作答。**5/5** 对有效，逐句 **3/5**、同行 **3/5**，逐题一致。独立复核十次实际模型响应和原生评分，答题共十次请求，无形成或召回生成调用。包括共享准入的总墙钟 **78.68 秒**，在线筛选与组装 P50 为 **1,012.88 → 1,025.47 毫秒**。同题上一轮冻结 Advanced **4/5** 和官方 BM25 **3/5** 是独立批次，本轮未重跑。此次重答使用非流式接口，未采集首 Token。`eventqa-native-verified.json` SHA-256 为 `9fa6c1d1cc53dedc84b0d1d5def95cc5c18d20d6e702e6ee0cebe1824a0d1f75`。该配置保留选配，Advanced 沿用稳定版本。

### 保留原交付并使用余量补窗

`54dacd1` 在 `budget.compose` 增加可选的 `remainder_window_chars` 和 `remainder_limit`。普通分配完成后，只从实际因字符预算落选的完整来源补窗，保留已选证据正文、顺序和已有配额。实验使用 768 字符窗口，每次最多补两份来源。24 上 283 项 SDK/HTTP 测试及 122 项评估契约通过。[SDK 配置](../docs/guides/retrieval.md#按既有来源配额补入预算落选证据)

用同一冻结排名、完整历史、格式费用和 48,000 字符预算复现原交付。EventQA 前一轮的唯一退化题中，普通 Advanced 交付两份完整来源，全面关联筛选后两份都没有交付。本方案完整保留这两份来源。离线回放跨 EventQA 的五题、FactCon 262K 的一百题和八份 LoCoMo 历史的二十四题，全部保留原有交付前缀。

| 公开开发回放 | 保留完整原交付 | 新增来源 | 组装 P50，毫秒 |
| --- | ---: | ---: | ---: |
| EventQA | 5/5 | 10 | 0.27 → 10.02 |
| FactCon 262K 单跳 | 100/100 | 200 | 0.11 → 8.61 |
| LoCoMo | 24/24 | 0 | 0.56 → 0.56 |

FactCon 参考字面覆盖两臂均为 **68/100**。原版漏交的 32 题里，首次包含参考字面的候选名次中位数为 11。只有 5 道漏交题的新增来源在原文里含有参考字面，实际交付窗口均未带入该字面。该检查仅用于事后归因。回执目录 `budget-rejected-windows-CaaQnAOd/` 下，`eventqa-full-remainder.json`、`factcon-sh262k-remainder.json`、`locomo-remainder.json` 的 SHA-256 分别为 `71d11644093df9137d0ef238828b8c1992479e111dfcc9da1e63a681de18c0e9`、`d1965817c91f1b15b76add437f9d317f437410ebfb8dbce93665e2db99bf5ed7`、`8ea3e8ccc52113a5b239bb54559613a25c3063a989df6a5cde3ea2a87437bb2f`。排名归因位于 `factcon-rank-diagnosis-RV0oe1T4/diagnosis.json`，SHA-256 为 `9b78275110232466e7e90a00a6be15ed0cd7d2d82bf2260f79f15121e92f2da6`。

EventQA 的原生重答已结算。原交付与余量补窗均为 **4/5**，**5/5** 对有效，逐题一致。前一轮全面筛选退化的那道题，本轮两个配置均答对。上一轮官方 BM25 为 **3/5**，沿用此前独立复核分数，本次只重答两套 SDK 同题交付。两臂共发 11 次生成请求，独立复算 10 个原生判分，含共享准入用时 **362.90 秒**。本次直接复用冻结排名和上下文，没有生成形成或召回请求；该墙钟耗时包含网关等待和传输重试。首 Token 未采集。回执 `native-independent-verified.json` SHA-256 为 `e484c6aa03f648a4d228a7c15a269568e476e42e85b8f885ebe26e18102eb3fe`。余量补窗保留选配。

同一 TOML 的持久化 SDK 冒烟在运行中由 2 条证据增加至 3 条，旧交付逐条相同。关闭实例后重开 SQLite 语义库和向量索引，仍可召回同一窗口，按原引用直读保持原始全文。外部生成次数为零。回执 `configured-runtime-IFuiARVW/verified.json` SHA-256 为 `0d137e568321f1b45c45f8a4010fd071e4bfc4d8f739908d1515809ce538d4ca`。

### 仅筛选预算落选来源与复用 FactCon 对照

24 固定实际淘汰决定、已选原文、排序和 48,000 字符预算，只在因字符预算落选的来源中选择最多两个 768 字符窗口。实验复用已有的关联筛选，选出的窗口交给原召回会话复核来源范围。FactCon 262K 的 **100/100** 题和 EventQA 的 **5/5** 题保留完整原交付，各新增 200 和 10 份正文区间；LoCoMo **24/24** 题没有变动。FactCon 参考字面交付从 **68/100** 增至 **72/100**，入模正文字符中位数从 **41,555** 增至 **41,769.5**。组装 P50 约从 **0.11** 增至 **403.29 毫秒**，EventQA 为 **903.45 毫秒**，LoCoMo 为 **1.99 毫秒**。本轮仅离线检查，未调用模型或测端到端延迟。回执位于 `linked-budget-rejected-probe-MogGX2n8/`，FactCon、EventQA 和 LoCoMo 的 SHA-256 分别为 `eabae7eb5af9ed75f4fbed9e7767a9efc07be87fb8e84ec2d0aa101585c1c5cc`、`7dac5b4c06436f726cd8cc9181b006f29b56d1d725db4ea5206b4421f44428da` 和 `f1ca70029f4f266393848d8b8e3eb79b75d764bc46e06987864693a0211b29c7`。关联筛选余量方案目前仅作离线原型。

同一份 FactCon 32K 公开历史的五题用 SDK 选配的普通余量补窗完成原生配对。两轮均有 **5/5** 共同有效，原 Advanced **3/5**，余量补窗 **2/5**，配对 **0 胜、1 负**。同题的原生 agentmemory **4/5**，对照逐题入模正文、答案和判分一致。该结果和 EventQA **4/5 对 4/5** 一起保留，Advanced 默认保持冻结。该小样没有使用上述关联筛选原型。

`52689f3` 与 `1b0cf44` 接入同环境公开开发轮的可选 `--factcon-control-from`。逐题验证冻结范围、环境、实际答题请求与返回、确定性判分及竞品向量收件。候选重新完成五题，原生对照复用 **2,310** 个形成向量请求和 **5** 个召回向量请求的收件，竞品新写入、召回、作答均为零。24 两次真实评估端到端用时约 **517.58 → 48.62 秒**，候选配置与执行批次不同。该时间记作本次评估提速，在线请求性能另行实测。真实回执 `factcon-shared-control-vXDFJjAG/independent-native-review.json` SHA-256 为 `f10a47e28120610e9c9f4480e6fa1e86dbbc5c95b1f8a53bf4fb236ab69b30f7`。24 通过 **123** 项评估测试；修改模型标识或实际向量收件的隔离副本均拒绝复用，核验 `factcon-control-verification-oyR805cK/guard-proof.json` SHA-256 为 `b29edfe796ceaa6c061631d537737ab6e02eef83416ea90debead14fad1f7309`。[运行命令](README.md#factcon-32k-公开跨长度复验)

### 重排窗口中保留查询命中

`df23c9f` 为 `windowed.scorer` 增加可选的 `focus_query`。长文窗口超过预算时，用已有的词项定位器为一个查询窗口腾出位置，保留首尾窗口和总评分次数。该位置变化只供重排模型读取，最终交付的正文、引用、作用域和预算仍由现有流程决定。[SDK 配置](../docs/guides/retrieval.md#长候选的查询窗口重排)

24 的两个合成主题各比较一份相关长文与无关对照。相关事实被放在等距窗口之间。两臂每次均打分 **6** 个窗口，等距分窗对相关与无关正文都给约 **0.000065**。查询聚焦将两份相关文档的分数提升到 **0.959** 与 **0.881**，无关分数保持原值。每个主题均使用实际共享 alime；这组仅验证重排输入。回执 `advanced-query-focus-SGvwPALO/verified-alime-focus.json` SHA-256 为 `fd3b54724d4eb8b17cafc16edb8cbb04babb39b89d39a50f1ee5ccdfbf1c007d`。24 上 **284** 项 SDK/HTTP 测试及 **123** 项评估测试通过。

在已接触的 FactCon 32K 公开历史上，等距三窗与查询聚焦三窗分别使用相同的 Advanced 宿主工厂、候选池上限、Conan、alime、证据预算和 Qwen。两臂独立写入并回答相同五题，复用原生 agentmemory 归档。**5/5** 个配对有效，等距三窗 **0/5**、查询聚焦 **1/5**、agentmemory **4/5**。查询聚焦相对等距三窗 **1 胜、0 负**，五题中四题实际入模上下文发生变化。该五题的历史常规共享重排成绩为 **3/5**，继续按原运行单列。每题两臂各打分 **25** 个窗口，均为一次 alime 请求。

| 在线计时，5 题（毫秒） | 等距三窗 | 查询聚焦三窗 |
| --- | ---: | ---: |
| 召回 P50/P95/P99 | 295.54/310.02/310.02 | 450.60/501.86/501.86 |
| 重排 P50/P95 | 163.41/166.80 | 193.67/382.56 |

原生答题使用非流式接口，首 Token 未测。复核回执 `advanced-query-focus-SGvwPALO/native-comparability.json` SHA-256 为 `b053c844547b0980e2baf0581582aa3f99478c4b09ecc0b1df4df814a93e47cf`。首尾保留和查询中段命中通过验证，三窗配置的样本表现仍低于历史常规重排。查询聚焦保留为通用选项，Advanced 默认保持冻结。

### 固定证据的首尾交替呈现

从持久化版本复原已进入原生提示的证据。交替把相关性靠前的条目放在上下文两端，原顺序臂和变体保留完全相同的正文、引用、区间、字符预算和生成参数。LoCoMo 选取六份已接触的公开历史，各取两道冻结开发题，与 120 题 Counterparts 原生开发批次没有同历史同题面重合。LongMemEval-S 取四份公开开发历史。两轮在 24 由同一 Qwen 网关原生重答和判分，无新形成、检索或重排。

| 公开开发消融 | 共同有效 | 原顺序 | 首尾交替 | 变体胜负 | 入模字符中位数 |
| --- | ---: | ---: | ---: | --- | ---: |
| LoCoMo | 11/12 | 10/11 | 10/11 | 1 胜、1 负 | 30,505 |
| LongMemEval-S | 4/4 | 3/4 | 3/4 | 0 胜、0 负 | 59,985 |

LoCoMo 一次变体作答达到原生输出上限后正文为空。独立复核验证 LoCoMo 的 23 个原生答题交换和 51 次成功生成响应，LongMemEval-S 为 8 个答题交换和 16 次成功生成响应。生成及判分墙钟分别为 **520.37** 和 **168.81** 秒，包含共享网关并发、等待和重试。无在线首 Token 样本。两侧保留各自的原始原生判分，Advanced 继续使用原交付顺序。LoCoMo 回执 `advanced-evidence-edge-order-jUjhlx0I/verification.json` SHA-256 为 `4e5c626dbbe264aac227176c66eb0be83a5c1f0e4d4eb5f7702f65f26ca5fa66`，LongMemEval-S 回执 `longmem-evidence-edge-order-AsTr7kZ/verification.json` 为 `a1321bce693928c1c95fc9a14efea9b13709598002250821ea343736530512b7`。

### 关联短证据恢复会话顺序

`7dac9f5` 让归档回放从 SDK 配置载入组装前的筛选插件。24 在同一冻结排序上分别重建原宽证据、以关联片段收窄长来源后的交付，以及在收窄后恢复片段的会话顺序。两组短证据逐条核对相同的引用、原文版本、区间、字面内容和分数，字符预算沿用原请求。原宽证据全部逐字复现，回放阶段零模型调用。用原生可见历史回读来源，生产配置无需基准信息。

| 公开开发题 | 收窄与复序均改变最终交付 | 入模参考字面，宽／短／短复序 | 回放组装 P95，宽／短／短复序 |
| --- | ---: | --- | --- |
| FactCon 262K 单跳 | 100/100 | 68/100、89/100、89/100 | 0.11／428.56／431.43 毫秒 |
| EventQA Full | 20/20 | 采用原生任务指标 | 0.26／1,326.20／1,330.44 毫秒 |
| FactCon 32K 单跳 | 5/5 | 5/5、5/5、5/5 | 0.04／46.07／73.19 毫秒 |
| LoCoMo | 0/24 | 入模正文全部一致 | 0.54／7.82／9.17 毫秒 |

24 回执 `linked-ordered-advanced-knUmUlkV/summary.json` SHA-256 为 `0337a2046844de036d36d053c4d9d3e6e004c489338af1d278145236ab9cbb11`。这组耗时覆盖组装前筛选和组装，召回、作答和首 Token 另测。`frozen-precomposition-sdk-EExZRK5F/sdk` 通过 **125** 项评估测试。

排除先前背景位置消融题，使用同一 Qwen、历史、字符预算和官方输出上限，三个交付臂各自生成答题并执行原生确定性判分。原生外部对照复用同题的冻结判分。

| 公开开发任务 | 三臂共同有效 | 原宽证据 | 关联短证据 | 同一短证据复序 | 原生外部对照 | 复序对原宽证据 |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| FactCon 262K 单跳 | 6/6 | 2/6 | 3/6 | 5/6 | agentmemory 3/6 | 3 胜、0 负 |
| EventQA Full | 6/6 | 6/6 | 6/6 | 6/6 | BM25 5/6 | 0 胜、0 负 |
| FactCon 32K 单跳 | 5/5 | 3/5 | 2/5 | 4/5 | agentmemory 4/5 | 2 胜、1 负 |

仅复序相对短证据在 262K 和 32K 各有 **2 胜、0 负**，EventQA 逐题持平。262K 入模字符中位数 **41,798.5 → 4,640**，32K **34,462 → 4,626**，EventQA **35,663 → 14,902.5**。原生开发重答与判分合计 **361.43 秒**，51 次生成交换完整核验，无失败。非流式协议无首 Token 样本。24 的 `linked-ordered-advanced-native-nxoBTNP1/independent-verified.json` 复算与原报告一致，SHA-256 为 `77daabe46f91ddb0cab066c131e42418b82d54f4ac63fcf53438d5783009f3ca`。两个 FactCon 长度各只有一份历史，且来源存在部分重叠。EventQA 覆盖五份公开历史。扩测排除首轮和此前背景位置诊断用过的题，继续在开发范围观察 EventQA 和同历史复现，Advanced 默认仍沿用冻结策略。

**新增 28 道开发题。** FactCon 262K 的 **20/20** 对为 **3/20、9/20、12/20**，同题原生 agentmemory **15/20**。复序相对宽证据 **10 胜、1 负**，相对未复序短证据 **4 胜、1 负**，相对原生 agentmemory **3 胜、6 负**。EventQA 的 **8/8** 对为 **5/8、7/8、6/8**，同题 BM25 **7/8**，复序相对未复序和 BM25 各净减一题。批次耗时 **193.86 秒**，核验 84 次成功生成交换，另一次网关失败后重试成功，共同有效范围不变。共享限流回执的成功请求 P95 为 **1.83 秒**，端到端延迟与首 Token 另测。`linked-ordered-development-expansion-MqY88Ypb/independent-verified.json` SHA-256 为 `11266abdd173f3abc2e6fcd042ff7b189aef1bc5925492c83dcb56497623002a`。262K 尚余 74 道未使用此候选重答的题已在 24 以双臂启动，覆盖原冻结公开历史的其余范围。`linked-ordered-factcon-coverage-3lL51jxh/plan.json` SHA-256 为 `dd1f87f0a2a2ff2556e607f5bc02c3efd1d75ec723b010b422a41547c114090c`。

**FactCon 262K 全 100 题。** 按冻结题序独立合并 **6、20、74** 道互不重叠的题。复序 **68/100**，原宽证据 **18/100**，**56 胜、6 负**，差 **+50.00 个百分点**。与原生 agentmemory 的 **99** 个共同有效配对上，复序 **67/99**、原宽证据 **18/99**、原生 agentmemory **69/99**。复序相对 agentmemory **18 胜、20 负**，差 **−2.02 个百分点**。最后 74 道两臂的 **148** 次新生成全部核验，作答和判分共 **448.53 秒**。原生外部对照复用已核验的同题回执。全量属于一份已接触历史的公开开发复验。继续保留 Advanced 默认。`linked-ordered-factcon-coverage-3lL51jxh/combined-native-verification.json` SHA-256 为 `e3e0c4de222fa30efdc56e3d2bc5848cb68515e11351e14380db5afeb228719e`。

**与历史会话装配的选材差异。** 从 FactCon 和 EventQA 的实际 SQLite 归档重建原有交付，交叉核对同一版本的完整正文。两项各检查 100 和 20 道题，历史会话装配逐题分别为 **93/100** 和 **18/20**。FactCon 中，复序候选交付了历史装配的 **800/1,085** 次来源出现，其余 **285** 次均通过融合和重排进入组装候选。历史装配覆盖参考字面 **100/100**、复序候选 **89/100**。11 次漏交中，10 次漏在已经交付的同一来源区间里，一次在组装时遗漏该来源。同题答题交叉复核中，历史会话装配独胜 26 道、复序独胜 1 道。前者 26 道中有 16 道候选仍含参考字面，字面覆盖不足以解释退化。EventQA 复序保留历史装配的 **208/214** 次来源出现，余下 6 次也都到达组装。回执 `source-interval-stage-crosswalk-snwmtrKx/verified.json` SHA-256 为 `0b7c961e189947673ff9babb9d384a51e686d48366a2264f2f833f36a8a399b8`，原生失分对齐 `native-loss-crosswalk.json` 为 `371a0ed27d0eb7532d3bd5f26108c51103fbd742c3358ae917091364a82abfec`。

**补齐已选片段之间的短间隔。** 24 只允许在同一个核验过的原文窗口内，合并相距至多 256 字符的两个已选区间。保持源版本、排名和既有预算。离线 **149** 道题的入模引用集合全部保持一致。FactCon 262K 的 **53/100** 道上下文发生变化，参考字面仍为 **89/100**，正文字符中位数 **4,533.5→4,667**。EventQA 有 **17/20** 道改变，正文中位数 **14,617→14,875**。32K 仍为 **5/5** 参考字面覆盖，LoCoMo **24/24** 道逐字一致。整个回放没有新模型请求。短间隔原型暂留研究目录，继续优先验证区间精排和复序的组合。`linked-selected-gap-development-p92MR9Dc/verified.json` SHA-256 为 `f9b0507ccb7aa9f4c42ed82fb06bddb900ca681940d5c00a5502481234cfe347`。

**在线筛选开销。** 24 在 EventQA 四题上剖析短证据两臂，组装前筛选累计约 **10.06** 秒，其中关联筛选约 **9.90** 秒。`8b41b2c` 把每轮关联词转成集合后再与候选交集。使用相同归档重跑两版本，**149/149** 道题的三臂证据选择指纹、正文和引用顺序完全一致。仅比较本地筛选和组装，关联短证据臂的 P95 为 FactCon 262K **437.77 → 404.77 毫秒**、EventQA **1,341.59 → 1,040.96 毫秒**、FactCon 32K **45.40 → 41.63 毫秒**、LoCoMo **7.88 → 7.83 毫秒**。该轮顺序执行于共享负载下，结果保留实测范围。24 的 `linked-postings-check-nGoEyI0T/verified.json` SHA-256 为 `eb1f0f9a56dae67bcc3f489e7424da17e32fc41c3aead386be36ae0bdb639053`。启用 HTTP 依赖后，**302** 项 SDK/HTTP 测试和 **125** 项评估测试全部通过。[接入配置](../docs/guides/retrieval.md#在分配预算前收窄已排序的长来源)

### 区间精排加摘录复序的跨任务复验

`578e783` 提供 [独立的 SDK TOML 配置](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/8d3bb50/examples/advanced_ranked_shortlist_ordered.toml)。从两个冻结公开开发面板重放原 Advanced 的候选排名，分别运行同样的关联片段精排，并让 `session.compose` 仅在第二臂恢复原会话顺序。逐题核验两臂真实 alime 请求摘要和返回分数一致，入模引用、正文区间及预算一致。40 道题的呈现顺序均有变化。普通 SDK 路径的独立冒烟运行使用真实 Conan 与 alime，精排前每臂 40 个片段，重开 SQLite 后精确回读 4 个交付来源并验证 `allowed_refs` 收窄。回执 `ordered-shortlist-sdk-distinct-Zuv49KwR/verified.json` SHA-256 为 `4c9954334a377701a9d0b68825baad1edcc3c490f44e6ce1eab82500bb7d0730`。

| 公开开发任务 | 有效配对 | 原 Advanced | 原生对照 | 精排短名单 | 同短名单复序 | 复序对原短名单 |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| EventQA Full，5 份历史 | 20/20 | 15/20 | BM25 16/20 | 17/20 | 17/20 | 0 胜、0 负 |
| FactCon 32K，1 份历史 | 20/20 | 8/20 | agentmemory 17/20 | 11/20 | 18/20 | 8 胜、1 负 |

两臂用同一 Qwen、官方答题模板与原生评分分别重答。两组原 Advanced 和原生对照复用逐题核验过的同环境回执。EventQA 正文中位数 **36,327→2,552.5** 字符，FactCon 32K **34,462→1,120.5** 字符。精排加复序的筛选与组装 P95 分别是 **1,658.37** 和 **458.41** 毫秒。80 次新答题交换均通过复核，含共享准入的墙钟为 **10.85 秒**。该时间只对应这批非流式答题，首 Token 未测。24 复算 `shortlist-order-transfer-native-c2jdxBTK/independent-verified.json` SHA-256 为 `add4d076053c4b1c47f286118b5c5a3feeb3ed5c765adace585736390f5358a2`。实际 alime 日志位于 `shortlist-restored-order-transfer-ElqE0hKw/`，EventQA 和 FactCon 32K 的回执 SHA-256 分别为 `b389f97f20ddf96752616d5416b7db3a2e52b5a556271b8d396e007310305cba`、`98718da95b0e9cfc0b67ab0b0a53ce23ea19390604a1c655c5166bdefa825629`。

**长篇摘要迁移。** InfBench 的五份冻结公开开发历史均完成宽证据、精排原序和同短名单复序的原生重答。三臂收到相同的官方答题模板、模型参数与裁判，**5/5** 对有效。F1 分别为 **7.60%、4.28%、4.78%**。复序相对本轮宽证据下降 **2.82 个百分点**，1 胜、2 负、2 平。相比精排原序提升 **0.50 个百分点**，2 胜、1 负、2 平。同题已核验的原 Advanced 与原生 BM25 归档为 **7.53%** 和 **8.27%**。短名单两臂的正文字符中位数由 **41,612** 压缩到 **4,732**。答题与原生裁判各 15 和 45 次请求，全部收到并独立复算，共用时 **54.25 秒**。`ordered-shortlist-summary-canary-Es0OBhNO/independent-verified.json` SHA-256 为 `626a083b62b53861d2ad6c338361911f97e672a908a1edc4ca39bd415c2997e7`。根据该退化，配置继续选配。后续验证使用生产请求可见的证据覆盖需求和来源结构分别控制细粒度取证与摘要组装。

### 长历史原文全量交付的顺序与选材消融

24 从版本化持久存储逐字复原 **243** 道公开开发题的真实入模正文。使用现有 `SessionComposer` 按获准来源的会话坐标复序，**119/243** 道改变交付顺序。证据集合、精确版本、区间、原话和 **48,000 字符、160 条**上限逐题一致。固定散列抽取 **22** 道实际发生顺序变化的题，覆盖 **7** 份不同原始历史。EventQA 每份完整历史最多抽一题。单跳与多跳 FactCon 262K 各自成绩独立，两者共享原始历史。

三臂共用同一 Qwen 27B、原生问题、输出上限和判分。先对原宽证据与换序宽证据各自真实重答，再对同题的紧凑选材恢复会话顺序并真实重答。候选的正文范围和条数只在第三臂改变。第三臂使用已归档的同题可追溯片段，在 **5/22** 题继续调整过原紧凑交付的顺序。本轮作为开发消融，竞品分数来自同任务同题已核验的原生回执。

| 公开开发样本 | 有效 / 计划 | 原宽证据 | 宽证据复序 | 紧凑复序 | 同题原生对照 | 紧凑相对宽复序胜／平／负 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 当前 Qwen 1.0.0 的 32K 单跳 | 2/2 | 2/2 | 2/2 | 1/2 | agentmemory 2/2 | 0／1／1 |
| 归档 Advanced 的 32K 单跳 | 5/5 | 2/5 | 2/5 | 5/5 | agentmemory 5/5 | 3／2／0 |
| 归档 Advanced 的 262K 单跳 | 5/5 | 1/5 | 1/5 | 5/5 | agentmemory 2/5 | 4／1／0 |
| 归档 Advanced 的 EventQA Full | 5/5 | 2/5 | 2/5 | 5/5 | BM25 4/5 | 3／2／0 |
| 归档 Advanced 的 262K 多跳 | 5/5 | 0/5 | 0/5 | 0/5 | BM25 0/5 | 0／5／0 |

宽证据只复序的两臂 **22/22** 逐题持平。所有原宽证据重答也逐题复现归档判分。真实模型收件 **66/66**，无无效样本，原生评分及输入摘要完成独立复算。宽证据两臂的重答与确定性判分墙钟 **25.64 秒**，紧凑复序 **4.60 秒**，包含共享准入。多跳五道各臂均触及原生输出上限。复用冻结召回，不把这里的回包时间当作在线召回或首 Token。

**当前 SDK 实跑。** 以 `21eada99` 的统一预设对应 FactCon 32K 三题为对照，用同一生产 SDK 装配 [单次片段精排和摘录复序](../examples/advanced_ranked_shortlist_ordered.toml) 重新写入、索引、召回及答题。两臂 **3/3** 有效，分别 **2/3** 与 **2/3**，**1 胜、1 平、1 负**。经同题核验后复用的原生 agentmemory **2/3**。正文中位数 **34,590→996** 字符，候选召回 P95 **0.548→0.414 秒**，两侧均有实际 Conan/alime 收件。在两道结果分歧题上，紧凑 SDK 均交付两个互相冲突的原文值。原生参考在一题匹配早序号、另一题匹配晚序号。原文序号可以用于还原证据呈现，事实生效顺序仍需依据明确更正或可信时间。继续保留选配的准确取证能力，按具有可核验适用范围的通用证据检验下一版。正式留出封存。

**EventQA 当前 SDK 预设。** 24 在三份公开开发历史保留全部原始分块并执行原生问答。中断后独立复核已完成的两题，仅续跑第三题，核对执行协议和原两题回执保持一致。统一 `qwen38-27b@1.0.0` 与官方 BM25 各 **2/3**，**3/3** 对共同有效且逐题持平。候选在线召回 P50/P95 为 **3.49／4.25 秒**。三份历史形成与索引分别为 **197.34、366.25、113.15 秒**，收到 **369** 个向量批次及 **11,724** 个向量，记忆形成没有生成模型调用。首 Token 未测。原件 `$HOME/best-memory-eval/receipts/eventqa-recover-HifBD5pp/report.md`，其中 `qwen-independent.json` SHA-256 为 `0dac1705537030033bbec4841774764e29ef49ee2bd2a6f607eb215b76df7e2a`。本轮为开发阶段验证，外部竞品和正式留出另计。

同题紧凑精排复序选配 **3/3**，相对预设和 BM25 均 **1 胜、2 平、0 负**（**+33.33 个百分点**）。两次 BM25 逐题上下文和判分一致，12 份原生判分全部独立复核。实际入模字符中位数 **37,005→2,920**，在线召回 P95 **4.25→2.75 秒**。唯一胜题的有效原文在两侧首轮融合均排第 5；默认链的完整正文候选升到第 3，但未入模。该来源全文 16,832 字符，超出本次组装剩余约 11,000 字符。选配交付原文区间 `[821, 902)`，实际请求包含支持正确答案的 81 字符原话。配对回执 `compared.json` SHA-256 为 `b5866a32e5aa035377292aa4e0467b664debfc27a55e707408ac6a91e757b701`，出处复核 `winning-evidence-stage.json` 为 `87d7ee29a0a3bfedfd64d93a38b6a4eaa34244c28827669f4f04803877d4d03e`。结合 FactCon 32K 的持平和摘要退化，紧凑策略继续选配。紧凑复序由多项策略共同构成，下面单独检验预算落选原文补窗。

**只补预算余量。** 固定上述 EventQA 和 FactCon 32K 各三道公开开发题的完整历史、候选排名、原交付和预算。仅开启现有组装器的 768 字符余量补窗，每题新增两段原文，六题的原入模正文和顺序全部保留。EventQA 关键原话的 `[821, 902)` 完整落入追加区间 `[167, 935)`。在原 Qwen 模型和原生判分下，EventQA **2→3/3**（1 胜、2 平、0 负），FactCon 32K **2→1/3**（0 胜、2 平、1 负）。FactCon 退化题的原上下文仍完整入模，追加区间没有带入参考字面，新增回答达到原生输出上限。六份新响应各一次请求，逐题独立复算。这六题均属已接触的公开开发集。补窗维持选配，后续优先检验新增证据的适用性。24 同目录 `remainder-native/verification.json` SHA-256 为 `9df2f1c182fb73598168499365d14c9c8df774e7b0946cf7a8470b9fc7e2336c`。

**补窗定位器的原句边界。** 唯一退化的 FactCon 题，原正文包含完整的参考值，第二段追加窗只交付了另一条冲突断言的半个值。完整原文同时支持两个不同取值，两条记录均未提供业务生效时间，第几个块不能决定哪个值生效。SDK 已有 `sentence.window`，但原组装器会拒绝它返回的较短合法区间。`c9602d2f` 按定位器实际提供的原文坐标计费，继续检查字符上限及来源约束。新 SDK 回归在旧实现复现 `Invalid remainder window`，在新实现通过，24 通过 **397** 项 SDK／HTTP 和 **147** 项评估契约。[接入配置](../docs/guides/retrieval.md#按既有来源配额补入预算落选证据)

24 在原有六题冻结排名上复算。整句定位保留所有原交付。EventQA 三题追加文字与固定窗逐字相同，复用三份带相同请求摘要的实际回应，仍为 **3/3**（无补窗 **2/3**，原生 BM25 **2/3**）。FactCon 32K 三题的追加文字均变化，整句窗 **2/3**，固定窗 **1/3**，无补窗和同题原生 agentmemory 均 **2/3**。原退化题的候选恢复正确，完整交付了两条互相冲突的断言。三份新回答逐题独立复算。原件在 `$HOME/best-memory-eval/receipts/remainder-sentence-UD10hK48/report.md`，`sentence-native/verification.json` SHA-256 为 `7b53f36e08e62250409dec654d44ac035157fb3a6ca28c1b40a8f767e35ccee3`。

**轮换 20 道历史开发题。** 在旧版 `8d3bb50` Advanced 的已核验完整归档中固定候选、原交付和 48,000 字符上限，按散列各取 10 道，与首轮六题无同历史同题号或规范化题面重合。EventQA 选中四份历史，其中两份与首轮重合。FactCon 仍来自一份已接触的历史。20 份新入模及原生判分全量复核，21 次答题尝试。官方 BM25、原生 agentmemory 同题回执分别复用。

| 轮换开发样本 | 共同有效 | 归档原版 | 整句补窗 | 相对原版胜／平／负 | 同题原生对照 | 整句补窗与对照差 |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| EventQA | 10/10 | 8/10 | 8/10 | 0／10／0 | BM25 8/10 | 0.00 个百分点 |
| FactCon 32K | 10/10 | 4/10 | 4/10 | 1／8／1 | agentmemory 9/10 | −50.00 个百分点 |

20 题都增加新正文。无净答题收益，保持选配。扩大验证使用历史 Advanced，成绩不转移给当前 Qwen 预设。整句补窗与词法补窗在原归档 40 题中分别改变 EventQA 3/20 和 FactCon 15/20 的交付。在固定宽度下，真正两端为句界的区间为 **3/38、23/40**。复核 `expansion/sentence-native/verification.json` SHA-256 为 `02b4f85ad8abb6d1752cea384202fbd286ce13524a018eb14c1290a530c19f97`，同题对照 `expansion/controls-compared.json` 为 `d64be29a0f46f10c79544e2b510bcda633f748f8c10375b562ccbef6fe2af17d`。回环 HTTP 与 SDK 各自从持久库读到同一 16 字符区间，引用白名单收窄后该区间消失，`http-verified.json` SHA-256 为 `1e0605ead200fa13f2b53100f780919e674ab9cecd22d821c5acbb0a0252b859`。

**完整原句放不下时保留词界。** `f62962f3` 让 `sentence.window` 先固定所有能交付的完整句，再复用词界定位修整余下窗口。不能兼顾既有完整命中、宽度、词界和相邻窗口约束时沿用原窗。24 对 3,000 个合成输入核验 7,715 个窗口，1,873 个完整句窗口逐一保留，2,370 个其他窗口移动到词界。现有 `word.window` 输出逐项一致。用这 40 道公开开发档案固定原交付复算，EventQA **17/20 题、23 段**以及 FactCon **7/20 题、11 段**调整坐标，来源、原有正文、单窗宽度和总字符账一致。SDK／HTTP 397 项和评估契约 147 项通过。24 原件 `$HOME/best-memory-eval/receipts/sentence-word-fallback-EqXOhGWZ/report.md`，`real-archive-verified.json` SHA-256 为 `53e0a7e850dca5e22f94318bcd641504de673c695fee277df513527bbd8a9288`。 在上一轮冻结散列顺序各取前三题，词界版与整句版逐题同分。EventQA 均 **3/3**，FactCon 32K 均 **1/3**，同题无追加归档分别为 **3/3、2/3**。6/6 对有效，重答四次、逐字复用两次，全部原生判分独立复核。词界修整已验证，补窗策略继续选配。小样复核 `word-native/verification.json` SHA-256 为 `8240fa616e0c74659f77995eccbea1118478a7629f5f86f1a8315c57e3daaae2`。

24 原件 `$B/receipts/long-original-session-order-Ogizw3LE/report.md` 链接逐题请求及复盘入口。冻结宽证据、独立宽证据复算及独立紧凑复算的 SHA-256 分别为 `4becb36f8fa371267fe32348626d4ce63e64655e5287e79fcb9e991fd04b4f8b`、`ee69b939ce3b7e0227210742abe79acd27b5200fc393fe5bbf5e4a3ea4c31432` 及 `87e913bc7513d173a7991ce09ef03876946adcb8a23d3b9621f05bb60f67092b`。

### 当前冻结前缀中固定来源后缩短正文

在 24 从运行中的公开开发原件冻结 FactCon 32K 单跳前 **33/100** 对与 EventQA Full 前 **24/500** 对。原生评分器独立复算全部 **114** 个实际回答的请求签名、原生判分和候选正文。FactCon 竞品还逐题核对原生 Conan 召回收件。FactCon 用 `2385ea95` 的更新冻结装配，EventQA 沿用 `cc376fc3` 的原冻结装配，两项预设版本均为 `qwen38-27b@1.0.0`，结果分开归属。

| 公开开发前缀 | 已复判有效／计划 | 当前预设 | 同题对照 | 预设的胜／平／负 |
| --- | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 33/100 | 11/33 | 原生 agentmemory 27/33 | 1／15／17 |
| EventQA Full | 24/500 | 16/24 | 原生 BM25 20/24 | 0／20／4 |

FactCon 有 **27/33** 道的预设入模正文能匹配参考字面，竞品 **33/33**。17 道竞品独胜中，候选原文已出现参考字面的有 **11** 道，候选回答触及原生长度上限的有 **14** 道。两侧候选／竞品的长度停止为 **17／3** 次，原生输出上限一致。字面覆盖仅用于离线定位，对答案是否有适用依据或为何触及上限仍需逐题核查。前缀成绩沿用原生完整运行，不增加样本量。

冻结候选时排除此前宽证据顺序探针的同题，在实际正文有改变的先验开发范围按固定散列选 **5** 道 FactCon 和 **1** 道 EventQA。该 EventQA 前缀当时只有一份历史已写出成对回执，预登记每份历史至多取一题。候选只对已交付、未成组的完整长来源使用已有 `sentence.window`，以可见查询词找一个最多 **768** 字符的原文窗。其他已选证据保持原样。来源、精确版本、条数和先后顺序逐题相同。请求不接收基准、题目标注和参考答案，评分使用原生协议及相同 Qwen、温度、思考和输出限制。

| 同题原生复判 | 共同有效 | 宽证据 | 原引用缩句 | 同题对照 | 缩句相对宽证据胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 5/5 | 1/5 | 1/5 | 原生 agentmemory 4/5 | 1／3／1 |
| EventQA Full | 1/1 | 1/1 | 0/1 | 原生 BM25 1/1 | 0／0／1 |

实际入模中位数 **34,462→1,758** 字符及 **35,971→1,554** 字符。FactCon 两臂各 **4/5** 次触及原生输出上限，6 次真实新答题全部收到正确模型身份。两份结果独立复算逐字一致。本消融只改变已经入模正文，没有测在线完整召回、首 Token，也没有验证独立留出。单独按词定位后缩句的候选继续停在诊断。

24 原件为 `$HOME/best-memory-eval/receipts/observation-existing-source-uNAqfmwk/`。冻结题单 `clip-plan.json` SHA-256 为 `b73492b22c74ef47862172fd7b73e4c07f57b934adbe204c363907648905dbf4`，已读到的原生前缀独立复算 `clip-input-diagnosis.json` 为 `10d7d732cbd888ec50f9d9b07d76d4fd48e6703b76fec8ebbc70652b40200722`，正规复判 `clip-independent.json` 为 `80bc0eebc750d8e34ce1a2cd542c0a1b48cf1e1dcda1181e929f8fcd9430ccfb`。完整运行继续沿用各自的冻结协议。

#### 使用正式 SDK 重新检索同六题

在 24 仅为上述六题备份原有 SQLite 语义库、正文和向量索引，并用正式 `BestMemory(preset="qwen38-27b", ...)` 加载现有 [片段精排复序 TOML](../examples/advanced_ranked_shortlist_ordered.toml)。无需重新形成。两项都使用相同候选策略，实际执行共享 Conan 检索和 alime 片段打分，每题各一份已核验收件。入模仍受原来的 **48,000 字符、160 条**上限。原生作答和独立复判沿用同一请求及评分协议。

| 同题原生复判 | 有效 | 宽证据 | 原引用缩句 | SDK 片段精排复序 | 同题对照 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 5/5 | 1/5 | 1/5 | 5/5 | 原生 agentmemory 4/5 |
| EventQA Full | 1/1 | 1/1 | 0/1 | 1/1 | 原生 BM25 1/1 |

FactCon 片段精排相对宽证据 **4 胜、1 平、0 负**，相对归档原生竞品 **1 胜、4 平、0 负**。五道题各保留原三份来源版本，另外加入 **3–6** 份来源的精确摘录，触及原生输出上限的题数由四道降至零道。EventQA 保留原两份来源中的一份，并加入十份其他来源的摘录。此装配一起改变片段筛选、入模来源和顺序，不能单独归因为缩句。FactCon 召回 P50／P95 **0.543／2.429 秒**，EventQA 单题 **1.923 秒**，各由完整 SDK 路径从持久索引读出。首 Token 未测。6 次原生作答全部完成，独立复判逐字一致。

冻结 SDK 入模 `shortlist-plan.json` SHA-256 为 `dc22d698e528be15b6784ef45c00c665b15838bcd10767d9f98afeda1971c9e3`，原生复判 `shortlist-independent.json` 为 `25d56c854fc01f6e293acb2d1e86b577ffcfa13438e143a982204b3ac2d896a2`。继续在两项各 **20** 道公开开发题上运行完全相同的 SDK 候选。题单从本次已冻结的两个原生前缀散列选取，排除前六道和相关旧探针，不按结果筛题，每项各一份历史。扩测目录 `expanded-20/`，`clip-plan.json` SHA-256 为 `37eda7d07bfbe8b5f9340bcc7be77dce8ab94cb9ace1abea1991b02b9aeb604e`。正式留出继续封存，候选默认晋升待跨历史复验。

**FactCon 轮换 20 题已结算。** 20/20 对独立复判有效，片段精排 **20/20**，原预设 **4/20**，同题原生 agentmemory **16/20**。候选相对原预设 **16 胜、4 平、0 负**，领先 **80.00 个百分点**。相对原生竞品 **4 胜、16 平、0 负**，领先 **20.00 个百分点**。候选输入的参考字面覆盖 **14/20→20/20**，原生长度停止 **12/20→0/20**。真实新作答 **20/21** 次收到 Qwen 回包，一次未成功的交换后重试完成。候选在本轮的在线 SDK 召回 P50／P95 **0.637／0.914 秒**，原预设从原批归档读出的对应时延 **3.991／7.743 秒**。候选中位入模 **1,029** 字符，原预设 **34,138** 字符。两侧不在同一时段发起召回，该时延差包含服务争用。完整端到端和首 Token 未测。轮换题仍来自同一份公开历史。

**EventQA 轮换 20 题已结算。** 20/20 对独立复判有效，片段精排 **15/20**，原预设 **13/20**，同题 BM25 **17/20**。候选相对原预设 **3 胜、16 平、1 负**，领先 **10.00 个百分点**。相对 BM25 **1 胜、16 平、3 负**，差 **−10.00 个百分点**。实际输出 **20/20** 次收件均有效，无长度停止。候选召回 P50／P95 **2.129／3.025 秒**，原批归档 **60.890／80.835 秒**，同样包含不同时段的服务等待差异。

两项的联合入模清单 `expanded-20/shortlist-plan.json` SHA-256 为 `92b0445612ebdf122a40c64c9da3960c2eb3d1737eeb33bca6b26ff73a5a6863`，合并复判 `shortlist-independent.json` 为 `b05f7c263525ac11b56312edc02af7531ffc6a7a3c27bbb58ce35e70bef21343`。启动脚本在答题完成后于复判前又执行了一次召回，遇到已经存在的冻结清单退出。已纠正启动脚本，并从原冻结请求独立复算全部 **40** 个新增回答。原生结果与复判逐字一致，保留原始退出和纠正记录。

另用相同六题重开索引，经现有 [请求级覆盖 TOML](../examples/advanced_coverage_routing.toml) 设置 `evidence_coverage="focused"`。实际 Conan、alime 收件正常，**6/6** 次版本、区间与原生入模完整请求逐项相同。这样宿主可以对已知需要精确原话的请求显式开启，其他请求沿用原来的来源重排。本次未把细粒度模式自动用于所有在线请求。[SDK 和 HTTP 接入](../docs/guides/retrieval.md#按请求选择证据覆盖范围)

#### 在五份不同公开历史复验片段精排

24 在 `feeee66a` 先散列冻结 **8** 道 FactCon 262K 单跳和 **12** 道 EventQA Full。FactCon 使用一份与上一轮 32K 不同的公开历史，并排除此前探针的问题重合。EventQA 每份取三题，来自不同于此前单份历史的四份公开历史。历史曾参与其他开发研究，本轮用于迁移检查。

两臂分别运行正式 `qwen38-27b@1.0.0` 与相同预设的显式 `evidence_coverage="focused"`。对每题重开同一来源版本、SQLite 语义库、正文和向量索引，沿用 **48,000 字符、160 条**上限和共享 Conan、alime。按原题和原生评分运行同一 Qwen。原生 agentmemory 和 BM25 对照复核归档的原生请求与评分，实际答题请求完全相同才允许复用旧回包。题单和参考答案只留在评估器。

| 原生同题配对 | 共同有效／计划 | 统一预设 | 片段精排 | 原生对照 | 精排相对统一预设胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 262K 单跳 | 8/8 | 3/8 | 8/8 | agentmemory 4/8 | 5／3／0 |
| EventQA Full | 12/12 | 10/12 | 11/12 | BM25 11/12 | 2／9／1 |

FactCon 精排比原生竞品高 **50.00 个百分点**，**4 胜、4 平、0 负**。EventQA 与 BM25 同分，**1 胜、10 平、1 负**。两臂完成 **40/40** 次实际 SDK 召回，显式精排 **20/20** 次实际触发。FactCon 四次原生长度停止全部出现在统一预设。EventQA 没有长度停止。两臂作答中 **18** 个请求完全相同后复用旧收件，其中 FactCon 精排 **6** 个、EventQA 统一预设 **12** 个。新请求 **22** 个，实际尝试 **24** 次。原生竞品各题用归档收件独立复算。

FactCon 入模中位数为 **41,533→898** 字符，在线召回 P50／P95 **33.67／40.20→1.06／1.44 秒**。EventQA 入模中位数 **36,707→3,093** 字符，召回 P50／P95 **61.02／80.61→2.39／4.55 秒**。两侧请求发起时刻有别，时延包含共享服务等待。首 Token 未测。片段精排保持显式选配，留出封存。

复跑资料在 `$HOME/best-memory-eval/receipts/shortlist-cross-history-JegR56Hp`，冻结题单 `cross-frozen.json` SHA-256 为 `7a061fc61ff849ba5e04cb4ffde320a12e5d4ab4980c68e18088fcae45ee2af9`，实际 SDK 收件索引 `cross-recall-index.json` 为 `ad8273ba97653cbc151b2a1ffce75b15c7372566140c4cf6965bcb7efe39ce64`。独立复判 `cross-independent.json` 与首轮逐字一致，SHA-256 为 `c04a6cd3c23174fd88f0c2883b6af18c417458d4f0b65071816b36ac4a322a3e`。

#### 混合来源中的精确覆盖

精确覆盖启用了 `skip_source_rerank` 时，如果候选包含仅限本次请求的动态正文，模型片段筛选会遵守来源策略跳过该批。原实现也跳过了已经按子集授权的整篇重排，实际两种模型评分均为零。`040e4aeb` 保留这部分合规整篇排序，受限依据继续在当前请求原有位置参与组装。

24 用同一正式 alime 和包含两份持久正文、一份合成动态来源的请求验证。更改前混合请求无重排收件，更改后整篇评分 **1** 次、只收到两份合规文本，模型片段评分仍为零。动态证据各交付一条。两份合规来源的对照请求仍各执行一次片段评分。另用已冻结的 FactCon 32K 前五题真实重开索引，**5/5** 原生请求、引用、区间与实际辅助模型收件一致。**397** 项 SDK／HTTP 测试通过。

原件为 `$HOME/best-memory-eval/receipts/focused-mixed-sources-N8DOuwaS`。`baseline.json` SHA-256 为 `01bcbb6acf2a08a6ea2c4d115cee9807f57df9be8d0953031e1fd82dab8b57a7`，`fixed.json` 为 `23729d5bacc41933488fefa871e200f465d19522b62af8373d41e062543f6784`，`public-parity-5p3vOgCt/parity.json` 为 `eab08aed373b4a51e287a906752d7c632780c195d5d1155cb31447d9441e72cf`。

#### FactCon 32K 整份公开题单的片段精排

在 24 扩至冻结的全部 **100** 道公开开发题，覆盖一份历史。以 `feeee66a` 的 `qwen38-27b@1.0.0` 从原 SQLite、正文、向量索引的隔离副本实际执行召回。此次离线脚本同时使用了格式化答题问题 `text` 和宿主字段 `evidence_coverage="focused"`。原预设及原生 agentmemory 使用原始查询 `raw`，**100/100** 道召回查询有别。答题模型、原生提示、温度、评分、**48,000 字符／160 条**记忆预算和 **10 Token** 输出上限一致。原预设及原生 agentmemory 的 200 份实际收件和判分均从原件独立重建。组合候选完成 100 个新回答，101 次出站尝试。两次独立评分的汇总逐字一致。本节归入联合消融。

| 冻结公开开发样本 | 共同有效 | 统一预设 | 格式化查询＋片段精排 | 原生 agentmemory |
| --- | ---: | ---: | ---: | ---: |
| 全部单跳 32K | 100/100 | 37/100 | 91/100 | 83/100 |
| 此前做过片段消融的题 | 25/25 | 5/25 | 22/25 | 20/25 |
| 同历史其余题 | 75/75 | 32/75 | 69/75 | 63/75 |

联合候选相对统一预设 **58 胜、38 平、4 负**，相对使用原查询的竞品 **15 胜、78 平、7 负**。差值 **+8.00 个百分点** 仅描述这组不同查询的历史开发回执。同历史其余 75 道题相对竞品 **10 胜、61 平、4 负**。统一预设、精排、原生竞品分别有 **46／4／5** 次原生长度停止。精排相对统一预设的入模正文中位数 **34,462→1,117** 字符。从同一来源版本和授权区间重建 100 对正文后，连续参考字面覆盖 **82→96**，**17** 题补到，**3** 题失去。精排答错的 9 道题中 5 道已有参考字面。相对竞品的 7 道独负中 4 道缺少参考字面。字面覆盖仅供诊断。

实际在线召回 P50／P95／P99 为 **0.483／0.872／2.150 秒**，原预设归档为 **3.45／7.22／14.85 秒**。查询和共享服务运行时段均有差异。100 次召回阶段用 **60.55 秒**，候选原生答题和独立复判约 **11.36 分钟**。首 Token 未测。本节的分差归属联合消融，原查询的单因素结果见复验。保持宿主显式启用，正式留出封存。

24 的原件为 `$HOME/best-memory-eval/receipts/focused-factcon-100-WToovZ8Y`。`cross-frozen.json` SHA-256 为 `a1c3ae6728a5d2acba679d6dee45073b65fcfe360f9949dd0a8df1fe187e7bbb`，`cross-recall-index.json` 为 `69a6f630cfe5ea64fcb9846a4595f63ae358f2fada21c131a787b5e346a63ccd`。`independent.json` 为 `432e6888c4d2f15e1fb3c331dda57cbbb89dc6c50ee72876fb6d6f80142abb80`，`literal-evidence.json` 为 `0c07bc6db5510daf010033cd9900127fdf91e68aa28f783ce8af0c99dc5ad3d5`，`paired-diagnostics.json` 为 `912206597b9431b546e735c2c9a71cec1a492fabdba69de642b7559b8cd031d7`。

#### EventQA 统一预设的首 100 对

24 的 `cc376fc3` 公开 Full 开发面板按冻结顺序独立复核首 **100/100** 对。统一 `qwen38-27b@1.0.0` 为 **69/100**，原生 BM25 基础线为 **79/100**，**5 胜、80 平、15 负**，差 **−10.00 个百分点**。双方使用统一 Qwen 和原生判分，均无长度停止。首 100 题来自一份完整历史，作为 500 题运行的已完成前缀保留。

候选召回 P50／P95／P99 为 **3.79／75.48／82.43 秒**，其中整篇重排 P50／P95 为 **2.74／74.97 秒**。BM25 在线召回 P50／P95／P99 为 **0.013／0.035／0.093 秒**。候选与 BM25 作答阶段 P95 分别为 **87.95／57.01 秒**，首 Token 未测。两臂实际答题模型身份和 200 个原生判分已复核。原件 `$HOME/best-memory-eval/receipts/eventqa-release-prefix100-f7wAHhvv/clip-input-diagnosis.json` 的 SHA-256 为 `5931c2818dabb471f32279c61abcee760f31aabb81dfba4aaa0c6778699de146`。

另用相同 `cc376fc3` 检出版本、原索引隔离副本及上述冻结首 100 题运行片段精排。此次离线脚本把格式化答题问题 `text` 用于召回，原预设及 BM25 使用原始查询 `raw`，**100/100** 道查询有别。原生答题提示、预算和判分保持一致。**100/100** 次在线 SDK 召回实际触发精排，**99** 个回答实际重新发出，**1** 个请求逐字一致后复用。三臂共 **300** 个原生答案及收件已复判。本节后续分差归属查询与精排的联合消融。

| 同一公开历史的冻结题单 | 格式化查询＋片段精排 | 统一预设 | BM25 |
| --- | ---: | ---: | ---: |
| 原生判分正确数（召回查询不同） | 80/100 | 69/100 | 79/100 |

联合候选相对统一预设 **20 胜、71 平、9 负**，相对使用原查询的 BM25 **12 胜、77 平、11 负**。差值 **+11** 和 **+1** 个百分点仅描述这组不同查询的历史开发回执。精排每次交给 alime **62–64** 个片段，原预设每次评分 **131** 份整篇候选。精排入模中位数 **1,993** 字符，原预设 **35,907** 字符。实际召回 P50／P95／P99 为 **1.626／1.827／2.016 秒**。较早归档的统一预设 P95 为 **75.48 秒**，包含共享服务长尾。同期的 12 道健康服务复跑中，同题精排 P95 **1.827 秒**，新发起的单批整篇重排为 **2.890 秒**。候选答题及离线复判约 **13.02 分钟**。首 Token 未测。维持宿主显式选择，最终留出封存。

24 原件 `$HOME/best-memory-eval/receipts/focused-eventqa-100-vbkgLBQF`。冻结清单 `cross-frozen.json` SHA-256 为 `d4458bcdd8a78e476d878f48f880d0f867350bbdeba90f00e749e6077a1aa3d5`，SDK 收件 `cross-recall-index.json` 为 `5e8bdef0feb2898574e33d63e20996f91c6959432d7527af64af50b9fb96830c`，`independent.json` 为 `e944a67984c747bc4b1000cf41a289324a0e724e3a8b5ca871ddd5eccf1bd6bc`。

#### MemoryAgentBench 原生召回查询复验

原生运行器把 `question.raw` 传给 SDK 与对照召回，并用 `question.text` 构造答题提示。两者承担不同接口。EventQA 与 FactCon 32K 此前各 100 题的片段精排复验使用了 `text`，沿用原生 `raw` 对照时无法把收益归给片段精排。五份其他公开历史的 20 题跨历史复验已核对均使用 `raw`。EventQA 的长尾、受控挂起和纯融合三份重排诊断均为 **12/12** 使用 `text`、**0/12** 匹配原生 `raw`，三份复用同一题单。只保留同查询下的工程诊断与各臂耗时。历史归档的 BM25 使用 `raw`，与三份旧诊断的分差和耗时差均不得作为原生比较。[同题原查询重跑](#eventqa-双批重排的长尾复验)

24 从冻结源回执恢复 `raw`，保持同一 SDK 版本、原史料隔离副本、答题模板、Qwen 和共享辅助服务。原题单分别为 EventQA 第一个 100 题历史、第二个完整 100 题历史及 FactCon 32K 100 题。第二个 EventQA 历史先前错误派发的探索已保留收件并停止答题，无已写答案。以新的回执目录 `$HOME/best-memory-eval/receipts/mab-native-query-correction-gS2JVUwV/` 结算，三个子目录为 `eventqa-history1`、`eventqa-history2` 和 `factcon-sh32k`。原生五百题评估继续运行，正式留出封存。

`e17b7be3` 添加原生召回查询导出。新版评分复核从官方输入重建 `raw` 与 `text`，逐字段检查已归档问题。24 通过 **398** 项 SDK／HTTP 与 **151** 项评估测试，独立复判原 FactCon 对照的 **100 对／200** 个原生判分。受控把原始查询换成格式化问题时，复判在首条回执拒绝。三个修正批次各 **100/100** 次实际召回均和原生导出逐题对齐。逐题摘要与收件索引的绑定见 `$HOME/best-memory-eval/receipts/mab-recall-archive-contract-vY2e4I4u/verified-query-provenance.json`，SHA-256 为 `133eb89e1701bdaceef7454a050c54345f25d03764c1d10127c7d66a33a75cb7`。拒绝探针 SHA-256 为 `cce99eb9dcd9ec3bee420fed362c9d5efbacfab1564de3ddb40857d2fee87c67`。

新旧精排入模字节的逐题比较，EventQA 第一份 **1/100**、第二份 **2/100** 一致，FactCon 32K **0/100** 一致。使用原查词的 FactCon 已核对 **100** 对实际证据区间，参考字面覆盖由统一预设 **82/100** 到精排 **99/100**；对照词面命中只作离线诊断。输入差异回执 `query-input-comparison.json` SHA-256 为 `80576a07a89d6c1e603572a3a85c8e2e35e055e74537737ae16dce166b81897c`，FactCon 的 `factcon-sh32k/literal-evidence.json` 为 `9ee9d718f47330490dc1d044d6929e9fffc3bfa2c5b9a37d9c906dd9e0c8af6d`。

复核 EventQA 第二份历史时，混用对话评估环境的 NLTK **3.10.4** 和 tiktoken **0.14.0** 会改变官方分块，即使分句资源摘要一致。复现的 182 块只有 **2** 块在原位置逐字相同。恢复原生 NLTK **3.9.1** 和 tiktoken **0.12.0** 后，两份 EventQA 原历史各复算 **200** 个判分，统一预设和 BM25 分别为 **69/100／79/100**、**75/100／82/100**。`2e1d3507` 在重建分块前验证回执记录的依赖版本。24 的 **151** 项评估测试通过，错误环境在重建前被拒绝。两份基线复核 `$HOME/best-memory-eval/receipts/mab-native-dependency-contract-yzhViRWH/eventqa-native-baselines.json` 的 SHA-256 为 `d4dc3e965e93e6b92134be461609cf247c890a969c6a3eee879ada526ee3b3d5`。

FactCon 32K 的 **100/100** 对原始查询结算为精排 **95/100**、统一预设 **37/100**、原生 agentmemory **83/100**。相对统一预设 **59 胜、40 平、1 负**，相对原生竞品 **15 胜、82 平、3 负**。精排从原 SDK 持久索引得到 **100** 次实际召回，**75** 个新答复，另外 **25** 个完整请求逐字一致后复用。三臂的 **300** 个答案均在原运行环境复核，独立判分文件与首次复算逐字一致。精排召回 P50／P95／P99 为 **0.336／0.890／1.250 秒**，入模正文中位数 **1,015** 字符，只有 **1** 次触及原生输出上限。结果覆盖这一份公开开发历史。原生环境的 `mab-native-dependency-contract-yzhViRWH/factcon-sh32k/independent.json` SHA-256 为 `a582a4bdec3d57cebaf595dda4aacee90d4755a0d431bd585064326e44180a77`。

EventQA 两份完整公开开发历史共 **200/200** 对有效，三个实验臂的 **600** 个判分已在原生环境独立复算。独立判分回执与首次复算逐字一致。精排 **179** 个新答复，首历史另有 **21** 个完整请求逐字一致后复用。两份历史分别由 `cc376fc3` 的同一 SDK 选配执行，维持两份原索引各自的版本及输入。

| EventQA 原始查询 | 片段精排 | 统一预设 | 原生 BM25 | 精排相对预设胜／平／负 | 精排相对 BM25 胜／平／负 | 精排召回 P50／P95／P99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 第一份历史 | 72/100 | 69/100 | 79/100 | 18／67／15 | 9／75／16 | 2.001／2.903／4.138 秒 |
| 第二份历史 | 76/100 | 75/100 | 82/100 | 13／75／12 | 6／82／12 | 2.186／3.424／4.265 秒 |
| 合计 | 148/200 | 144/200 | 161/200 | 31／142／27 | 15／157／28 | 分历史计量 |

精排的入模正文中位数为 **1,913.5／2,424** 字符，统一预设为 **35,907／35,420.5** 字符。两份历史均较统一预设略有提升，仍低于原生 BM25 **7／6 个百分点**。与 FactCon 32K 的对照收益分开报告，片段精排保留显式选配。结果只覆盖已接触的公开开发历史。原生环境的 `mab-native-dependency-contract-yzhViRWH/eventqa-history1/independent.json` 和 `eventqa-history2/independent.json` SHA-256 依次为 `51608a6b07e04e952fb845e8a62c3623504721d58735dd27ce63be99bb2c9b62`、`51a163bebb19a3889e2af8c21e62b8c8658b3a8fd6ddc38782fcc24258f12aa3`。

24 再次从原生导出、召回索引和逐题回执重算三组 **300/300** 个原查询匹配，核对独立原生复判文件的 **900** 个判分与首次归档一致。三个重放脚本都先校验冻结查询逐字等于原生 `raw`，再将同一个值直接传给 SDK，并把成功的召回回执绑定到冻结清单的摘要。这三批旧重放的摘要来自 `raw`、冻结清单和召回收件的绑定。自 `65513b6f` 起的新原生公开开发轮在 SDK 流水线入口直接记录逐题查询摘要，复判要求该摘要与原生 `raw` 一致。同时用逐题归档重新确认三份旧诊断各 **12/12** 匹配格式化查询、**0/12** 匹配原始查询。复核脚本与汇总为 `$HOME/best-memory-eval/receipts/relative-fact-completeness-28MlQmae/eventqa-protocol-audit.py` 和 `eventqa-protocol-audit.json`，汇总 SHA-256 为 `1c84bc3ff903b70d8ca8be45500a8c8449d468fb3c21895082ddf28bc2913d31`。

#### 给紧凑精排补入另一份已授权原文

从两份 EventQA 公开开发历史的 SQLite 原文版本和精确引用逐字重建 **200/200** 道三臂实际入模。BM25 独胜的 **28** 道中，**18** 道精排已交付 BM25 所选来源的片段，重合来源入模正文中位数 **90.5** 字符。另外 **10** 道没有共同来源。两臂均答对的 **133** 道中，**39** 道也没有共同来源。来源重合衡量的是选材路径，证据能否支持具体事件或关系要另行检查。该统计不把正确选项传给召回。

按事先固定的散列从两份 EventQA 和一份 FactCon 32K 公开开发历史各取 8 道。完全保留紧凑精排的顺序和区间，从同题官方统一预设的实际已交付原文中，取第一份尚未入选且能放入剩余预算的版本，追加至同一原生答题提示。原文范围按已归档版本核对，使用统一的 **48,000 字符／160 条**上限。同样的模型、题目和原生判分。回放复用现有两臂的 SDK 召回收件，测试的是组装；没有新增向量、重排或形成调用。

| 历史 | 共同有效 | 片段精排 → 补入原文 | 同题统一预设 | 同题原生对照 | 实际补入 | 入模字符中位数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EventQA 1 | 8/8 | 6/8 → 6/8 | 5/8 | BM25 7/8 | 8/8 | 2,239.5 → 20,350.5 |
| EventQA 2 | 8/8 | 7/8 → 7/8 | 7/8 | BM25 8/8 | 8/8 | 2,464 → 19,715 |
| FactCon 32K | 8/8 | 8/8 → 8/8 | 5/8 | agentmemory 4/8 | 4/8 | 926 → 9,269.5 |

共 **24/24** 对有效，全部逐题同分。候选发起 **21** 次 Qwen 请求，含一次重试，获得 **20** 份新答复。**4** 份按完整请求逐字一致后复用。三组独立复判与首次结算逐字一致。回放中比较版本与组装的 P95 分别为 **0.029／0.039／0.022 毫秒**，不含 SQLite 读取、在线召回和模型等待。本批作答等待 P95 为 **123.14／25.07／15.60 秒**，包含共享队列和重试；首 Token 未测。整份原文补入增大输入，本轮未提升答题，保持为研究结果。

24 的原件目录为 `$HOME/best-memory-eval/receipts/compact-native-source-attribution-Ut99Hnnq`。重合统计 `source-overlap.json` SHA-256 为 `066d0571d038697d66675f0bc3ef2ab51e918283c3d90b9b1edbec80abc6c954`，冻结计划 `composition-plan.json` 为 `7f60f3b89600ba6c6c6e3daa83e5dace9a0fe20dbd05f3a2ca715a6bc4a84bb9`，独立复判 `composition-audit.json` 为 `7f506f7d60cb88aef49b6a70f8274257dd1bf608b65857ae76a3b3d39889ec89`。目录中的 `diagnose.py` 与 `compose_probe.py` 绑定原历史和答题收件，独立复判使用原生依赖，零外部调用。

`65513b6f` 将原查询检查推进到 SDK 召回入口。新公开开发轮同时保留逐题归档和原生臂中的实际查询摘要。24 通过 **151** 项评估契约，包括冷启动与快照复跑核验、格式化查询导出拒绝，以及禁存候选出现时清除摘要。[评估入口](README.md#从-memoryagentbench-归档重跑召回)

#### 短片段带上后句再参与匹配

在已复判的两份 EventQA 公开开发历史中，有一条孤立短句在第二份历史的 **98/100** 道最终上下文中出现。同样的交付偶尔只含说话引子，后文所指对象缺失。只用参考答案区分事后诊断组。运行时对所有原文使用相同的长度和相邻区间规则，查询及答题模板维持原生输入。

`35085482` 在现有 `linked.passages` 提供了可选的短句处理。从同一获准区间连续读取短片段和后一句，将两者一起用于关联词计算和后续打分。短片段在 32 字符以内，合并后最多 256 字符，超限或遇到授权间隙时按已有区间交付。单次只配对后一句。常规 SDK 和 HTTP 配置可选，默认关闭。24 的 **399** 项 SDK／HTTP 测试通过，包括相邻文本合并、两个离散已授权区间及长度上限。[SDK 与 HTTP 配置](../docs/guides/retrieval.md#用相邻词组匹配关联证据)

从两份 EventQA 和一份 FactCon 32K 已接触的公开历史各冻结 **6** 道原题，排除上一轮宽证据探针的题号，保持整份可见历史。两臂以同一新 SDK 检出版本、原 SQLite 与向量索引副本、Conan、alime 和原始 `raw` 运行召回。关闭配置的 **18/18** 份实际入模逐字复现已有回执。实验臂只改变短片段处理，**36/36** 份实际入模从对应的原文引用、版本和坐标重新拼接，两模型角色收件逐题通过。

| 历史 | 入模改变 | 不超过 32 字符的入模片段 | 入模中位字符 | 端到端召回 P50 | 端到端召回 P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| EventQA 第一份 | 6/6 | 15 → 0 | 1,998.5 → 2,310.5 | 1.814 → 1.857 秒 | 2.505 → 3.680 秒 |
| EventQA 第二份 | 6/6 | 24 → 5 | 2,395.5 → 2,803.5 | 2.306 → 2.479 秒 | 2.700 → 3.225 秒 |
| FactCon 32K | 1/6 | 2 → 0 | 979.5 → 1,023.5 | 0.245 → 0.338 秒 | 2.476 → 2.453 秒 |

两份 EventQA 的常见孤立短句各从 **6 次降到 0 次**，每份历史的入模片段总数均为 **72**。这些数字反映入模变化，小样的召回分位值用于记录实际等待。24 回执目录为 `$HOME/best-memory-eval/receipts/short-passage-context-eyFCzEO6`，冻结题单 `sample-selection.json` SHA-256 为 `c21f72790be669ce645abcf3d60d0c266ed7436a7e04e222ceb70265242aca71`。

真实回环 HTTP 的默认组交付 `[0, 10)`，选配组交付同版本 `[0, 50)`。两组均与直接 SDK 逐字逐区间一致，跨租户与显式空范围均为空。验证文件 `http-context-ablation.json` SHA-256 为 `b28d1f387a1e45600a02563ff6b86099efab1b17d9f15fd7199634f3e2a54ac7`。评估契约 **151** 项通过。实际装配复核 `assembly-verification.json` SHA-256 为 `1dcbd6c4e33de9594001bd941ed37cccb3eade21a6ea3cb23c3d3cf6c740b521`。

| 原生同题复判 | 有效 | 原片段精排 → 带后句 | 统一预设 | 同题原生对照 | 相对原精排胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| EventQA 第一份 | 6/6 | 5/6 → 3/6 | 4/6 | BM25 5/6 | 0／4／2 |
| EventQA 第二份 | 6/6 | 4/6 → 3/6 | 4/6 | BM25 5/6 | 0／5／1 |
| FactCon 32K | 6/6 | 4/6 → 4/6 | 2/6 | agentmemory 6/6 | 0／6／0 |

两臂保留同一原生问法、Qwen 模型、输出上限与确定性判分。选配的 **13** 份变化入模全部真实重答，另有 **5** 题按完整请求逐字一致后复用。原片段精排的 **18** 题也逐题核对可复用的完整请求。两臂均在原依赖环境独立复判，零无效对。新答题等待 P95 分别 **71.48／109.89／7.04 秒**，包含共享生成准入，最后一组只有一次实际调用。首 Token 未测。

EventQA 的三道由对转错题，原 12 条区间中分别有 **4／4／5** 条与新入模区间没有重合，分别失去 **2／3／4** 份原文来源。短片段合并改变了候选词频和后续排序，不能只把得分变化归给正文变长。该选配保持默认关闭。该轮为已接触历史的公开开发消融，正式留出封存。汇总 `verified-result.json` SHA-256 为 `7163a353f852dd32c992b6c05e658040b9df1e7382061beb0407e7fc2916988b`，区间核验 `interval-changes.json` 为 `afc6f7ce7eee2e24ab8cf818b6e77774e414243e0883ae2e55b92d3dffdadf5f`。

#### EventQA 双批重排的长尾复验

以下三份原始工程回执均以 `question.text` 召回，长尾、受控超时和纯融合各 **12/12** 道，匹配原生 `raw` 各 **0/12**。同查询的 SDK 臂可诊断分批与故障。BM25 是采用 `raw` 的独立归档分数。可按原生协议解释的健康复跑见本节末；受控故障和纯融合仍属于格式化查询诊断。

在 EventQA 首 100 对的同一公开历史中，按归档的整篇重排延迟取快、中、慢三个区间，各按固定散列选 4 道，题和答案未用于选样排序。归档最快 10 道的重排为 **1.88–2.04 秒**，最慢 10 道为 **72.24–82.68 秒**，各道实际打分条数均为 **131**。用原 SDK、原索引、原生作答协议和同一 alime 做新一轮复跑。一侧为原单批，另一侧用现成 `batch_timeout_seconds=4.0` 分两批。每题两臂提交的证据条数与正文总字符完全一致。

| 同条件实际复跑 | 原生同题结果 | 召回 P50 | 召回 P95 |
| --- | ---: | ---: | ---: |
| 单批整篇重排 | 5/12 | 2.620 秒 | 2.890 秒 |
| 双批，每批 4 秒 | 5/12 | 2.356 秒 | 3.688 秒 |
| BM25 归档，使用原始查询 | 10/12 | 单列 | 单列 |

新一轮 **24/24** 个双批收件均有效，两臂各 **1,572** 条模型分数。**12/12** 次入模逐字一致，新发起 **9** 个作答请求，其余按相同请求摘要复用。原归档的长尾未在本次实跑复现，维持原默认。三份旧诊断的 SDK 召回逐题均匹配 `text`（各 **12/12**），与原生 `raw` 各 **0/12**。旧表的 BM25 行是另一查询协议的历史参照，同查询的故障臂比较有效。24 原件 `$HOME/best-memory-eval/receipts/eventqa-rerank-tail-k94pU6AM`，冻结题单 SHA-256 为 `4d6dce12c50a3603cf321a0377182351a2cf1691f63fb6925cc41b10845bf920`，独立复判 `cross-independent.json` 为 `b904d80900b5575541c00a4f06c17e21e47f5bb1a1d9a91b267e63220797c6f9`。另用同题单受控挂起一个批次，另一个批次使用真实 alime。该轮与正常实跑分开计量。

受控挂起轮 **12/12** 对有效。实际可用半批累计 **788** 个 alime 分数，12 次重排均达到另一路的客户端上限，重排 P95 **4.023 秒**、全召回 P95 **4.824 秒**。部分评分 **10/12**，完整单批 **5/12**，相对完整单批 **5 胜、7 平、0 负**。部分评分的每个入模都发生变化，12 个候选逐题重答，完整单批按相同请求复用实际收件。这是一次受控停滞故障，样本来自一份公开历史。原件 `$HOME/best-memory-eval/receipts/eventqa-rerank-fault-xxepTzNk` 的独立复判 SHA-256 为 `b28c4e67f0ea503a409f49ddea675ecaee104abc2d3a52995a9e6c4e2a97b424`。

同题纯融合 **9/12**，召回 P50／P95 **0.341／0.546 秒**，向量模型收件正常，重排调用为零。其 12 个入模均不同于部分评分及完整评分的对应请求。部分评分相对纯融合 **1 胜、11 平、0 负**，同一公开历史上的小样保留为开发结果。纯融合独立复判 `$HOME/best-memory-eval/receipts/eventqa-rerank-fusion-control-NvIVIpNI/cross-independent.json` SHA-256 为 `bc584fee69f24f477e2273da6d59420da4e24e377463f0620a2eecd755489745`。

同一 12 题再用原生 `raw` 实际重跑。单批和双批均 **12/12** 逐字复现原生答题请求，实际 alime 收件分别 **12/12、24/24**，保留相同条件的 24 个原生答案并独立复判。两臂 **5/12**、原生 BM25 **10/12**。当次真实 SDK 召回 P95，原预设单批 **3.359 秒**、双批 **2.411 秒**、精排 **2.955 秒**。这轮双批没有到期，保留单批作为预设默认。回执 `$HOME/best-memory-eval/receipts/eventqa-rerank-tail-native-query-ftaujmR5/verification.json` SHA-256 为 `03d1961411a8169addd57da446383e79564f566aa73219894578bed1ae7a90c5`。

`2521b574` 修复并行评分一批已返回错误、调用方仍等待另一批到期的问题。单批达到期限时继续保留已返回分数，服务主动报错时取消同轮未完成的其他批次并保留原异常。24 的相同受控探针从 **1,502.46→0.55 毫秒**，同一个异常对象得到保留。**398** 项 SDK／HTTP 和 **150** 项评估测试通过。原件 `$HOME/best-memory-eval/receipts/rerank-fail-fast-vL7F1T4f`，`before.json` SHA-256 为 `d93e6d0ec69aea073ee8846fe474e42bffb3683f9dd64e4f3eed0d296eed94ca`，`after.json` 为 `1c428ad6aa249db50b62472a01dda10443c0a3af5e2d18ac248986fc93e1c5d4`。

#### 按候选负载给在线精排分批

在同一冻结预设的 **422** 道 EventQA 公开题回执中，**45** 道在线召回耗时至少 30 秒，**43** 道的整篇重排本身达到 30 秒。这 45 道全部收到成功的 alime 评分，未记录精排重试。两次已记录的客户端读取重试属于向量编码。现有收件能定位慢阶段，无法定位评分服务内部成因。

`3963f416` 在 SDK 和 HTTP 共用的交叉编码重排插件中加入按字符数分批和整轮截止时间。24 上按归档延迟和固定散列冻结 **6** 道 EventQA 公开开发题，避开此前 12 道精排工程题。同历史提供 3 道慢题，另 3 道来自 3 份不同历史。另对 3 份 LongMemEval-S 历史做跨任务健康验证。两臂共用本地持久化索引、48,000 字符和 160 候选预算、归档原生查询与相同 alime。新臂目标每批 **524,288** 字符，最多并发 **2** 批，整轮上限 **8 秒**。

| 健康实测 | 有效回放 | 精排 P50 | 精排 P95 | 全召回 P95 | 实际入模一致 |
| --- | ---: | ---: | ---: | ---: | ---: |
| EventQA 单批 | 6/6 | 2.110 秒 | 2.238 秒 | 2.583 秒 | 6/6 |
| EventQA 按负载分批 | 6/6 | 2.191 秒 | 2.533 秒 | 3.025 秒 | 6/6 |
| LongMemEval-S 单批／按负载分批 | 3/3 | 单列 | 1.581／1.585 秒 | 单列 | 3/3 |

EventQA 两臂各取回 **832** 个分数，逐条评分和最终答题请求完全一致。评分调用 **6→32**，单次最大实测字符数 **2,805,561→523,812**。LongMemEval-S 三道题均可在单批完成。EventQA 三道慢题归档精排耗时 **60.67–82.68 秒**，本轮健康复跑未复现。按负载分批维持显式选配，当前小样显示健康请求的评分调用与精排耗时增加，未证实自然长尾有改善。

另在相同 6 道 EventQA 题上人为挂起初排最高的首批，设置 **200 毫秒**的受控评分期限，其余批次按文本摘要回放完全匹配的、实际收到的 alime 分数。到期取消 **6** 次挂起调用，保留 **26/32** 批的 **656/832** 个分数，精排 P95 **208.69 毫秒**，全召回 P95 **866.82 毫秒**。六个变化的入模均由同一真实 Qwen 重新作答并经原生判分独立复算。

| EventQA 原查询、原生判分 | 有效配对 | 正确 |
| --- | ---: | ---: |
| 归档单批 | 6/6 | 3/6 |
| 健康分批，复用逐字相同的作答请求 | 6/6 | 3/6 |
| 受控挂起后保留已收到分数 | 6/6 | 5/6 |
| 同题原生 BM25 归档 | 6/6 | 4/6 |

受控挂起相对单批 **2 胜、4 平、0 负**。该开发小样验证故障时能分批保留证据，正常请求的质量与速度另计。真实回环 HTTP 复核同样的取消、证据、空间范围及显式空引用集，SDK／HTTP **405** 项和评估契约 **151** 项通过。未测首 Token，正式留出继续封存。

24 回执为 `$HOME/best-memory-eval/receipts/rerank-payload-deadline-VWPBmTjr/`。可从 `frozen.json` 查看题单，SHA-256 为 `bc152e0dcb9309fb1a7b5ab23908061460444a6529aa3a98ae08d49567b5f5cd`。健康跨任务回放 `cross-validated-recall.json` 为 `c2cbcfa3671bf43745f6d7464e3ddd98a8644a06ff5fa25e27af225923bda8eb`，原生复判 `native-independent.json` 为 `eaf49e3aca724d7a7376ec0ce357f6a6e6c30cff8e3b309fa28e29c6a9bd39d3`，HTTP `http-deadline.json` 为 `87e4654af36ece10b8487bd70165d198bfa73c0a153f8abd72f314b92d4f22a5`。[TOML 与 Python 接入](../docs/guides/retrieval.md#大请求按候选字符数分批)

#### LongMemEval-S 冻结公开配对独立复算

冻结主批次 `cc376fc3` 的 LongMemEval-S 公开开发题 **120/120** 对完成。统一预设 **104/120**，同环境词法基线 **106/120**，**4 胜、110 平、6 负**，相差 **−1.67 个百分点**。24 的独立复算从持久化正文、引用和 48,000 字符预算重建各题候选入模，按原生 OmniMemEval 请求复核两侧 **240 次答题和 240 次判分**，全部沿用原始真实收件，新增模型调用为零。两臂的有效结果不受三次已经恢复的连接超时影响。本轮暂无同环境最强外部对照，正式留出封存。

24 原件为 `$HOME/best-memory-eval/receipts/qwen38-release-dev-PdQ7P2qT/longmemeval-s/`，独立复算和 `audit_longmem.py` 保存在 `$HOME/best-memory-eval/receipts/rerank-payload-deadline-VWPBmTjr/`。`longmemeval-completed-audit.json` SHA-256 为 `52aa2dea3e9a5d23beaaa6c5bd4bf0043153d41f43b8129cdfd19939ae3c46c5`。

使用同一候选归档与 **48,000 字符／160 条**限制，在 24 独立原生配对 MemOS OSS。第 1 至 5 份完整历史为统一预设 **4/5** 对 MemOS OSS **3/5**，第 6 至 10 份为 **4/5** 对 **5/5**。共同有效 **10/10**，两侧各 **8/10**，**1 胜、8 平、1 负**。10 份历史无重复，逐题核对了题序、实际入模、模型收件和原生判分。两批统一预设与 MemOS 的召回 P95 分别为 **10.97／16.23 秒**和 **7.55／15.54 秒**，每批各 5 份历史。统一预设使用原归档时间，MemOS 使用独立复跑时间。最强外部方案仍待原生复跑，Maasv 公开上下文的历史重答单列，最终留出仍封存。

10 题中，统一预设完整交付了 **20/21** 条标注原话。唯一竞品独胜题的两条标注原话均已交付，两侧正文也都包含参考字面。同一天 17:45 的用户发言说穿了六次，并说明新增一次穿着。22:16 的用户发言说四次。统一预设据较晚发言回答四次，原生参考值和 MemOS OSS 答案为六次。本题的发言时间与基准预期的计数顺序冲突。两臂均失分的那题漏交了一条原话。诊断只读已完成原生配对，`longmem-native-first10-evidence-YJgQqH4F/coverage.json` SHA-256 为 `d3e7a2734dce05f195419a87e7803440c352d9842cc9395d821862f2539798b8`。

24 两批回执目录为 `longmem-native-120-preflight-pZR9Dk1w/pilot/` 和 `longmem-native-shard06-rerun-Codk2SIw/pilot/`。`verification.json` 的 SHA-256 依次为 `15fa6565f4eed263ded9f074897ef2e6569967c0bf0c32db564b276894cb270f`、`0f49bbe942cc90834e29bc97d96d777e9105a771dca9008b9c39cd51db3513ba`。`95c05e68` 增加了实际 MemOS HTTP 查询摘要和冻结查询一致性校验。24 的 **155** 项评估测试和 **411** 项 SDK／HTTP 测试通过，覆盖实际请求被替换时的拒绝及历史回执的兼容读取。第 11 至 15 份首次因评估脚本路径错误退出，第二次在归档预检拒绝了不匹配的回放依赖，两次模型收件均为零。保留两份失败回执。将新评估入口与原冻结回放依赖组合后，在 `longmem-native-history-11-15-frozen-4g8VX8po/` 完成 **5/5** 份候选上下文的无模型预检，再从空 worker 启动。[对照入口](README.md#原生-memos-对话配对)

`5862df10` 核对各分片的作答、裁判、模型入口、辅助配置和候选装配再汇总。`1591c770` 在可留存证据中单独保存业务有效期，并从同一 SQLite 版本复核。发言时间独立读取，模型实际看到的文本仍以归档请求为准。24 的 **156** 项评估和 **411** 项 SDK／HTTP 测试通过，覆盖跨片裁判设置变化和误把发言时间写成生效时间的拒绝。`native-dialogue-slice-rollup-7f6Tuqwy/rollup.json` 与加入有效期检查后的 `archived-business-validity-wsmHboS1/longmem-old-replay.json` 逐字一致，SHA-256 为 `4a5bb6c4ac23b7c964cb68bcd4c97649520592bb73afdc5c40bd4cda2ec1e7d8`。原始时间相撞的诊断只用于公开开发归因。

`624e89cb` 汇总时从冻结官方问题重算 MemOS 新版出站查询的摘要，`memos_recall_queries` 分列可核验与旧版记录。24 复算旧批次 **10/10** 对，两侧均 **8/10**，胜平负仍是 **1／8／1**，十对全部标为旧版。用五份真实旧回执的隔离副本构造新版字段，正确查询全部通过。即使重新绑定检索和评分文件摘要，错误或缺失的查询摘要仍被拒绝。第三批首次在途快照的 **1/5** 份实际检索已按新版约定复核，当前没有可汇总的新原生评分。

24 的 **156** 项评估测试通过。原件目录 `native-query-aggregate-Gs8UKjqi/` 中，`legacy.json` SHA-256 为 `64eba22f6daf2d14d5fde0910f02485848b1c7ef0b58f978c50450df3e4211a4`，在途 `current-prefix/verification.json` 为 `aa8fea9e5ae60efa5c2f3763dfb2107ce9aaacd29dbafbb5a348814b9ec4114b`。[回执复核命令](README.md#原生-memos-对话配对)

第三批独立复判 **5/5** 对有效，统一预设和原生 MemOS OSS 各 **4/5**，逐题同分。与前两批合计 **15/15** 份不同公开开发历史，两侧各 **12/15**，**1 胜、13 平、1 负**。汇总重新从原始出处重建实际入模，旧回执十份与逐题检查出站查询摘要的五份分别计数。第三批 `pilot/native.json` SHA-256 为 `c3d7c0d68c981881ba49dede59165fa28b5365208809c1138f96ce1b429e12a5`，合计 `public-pair-rollup-ZYXGDgVz/longmemeval.json` 为 `b36708262528b1f5261ddc4c751578ef4b7961e478dc3c6c34bfecbfdee667d1`。

24 已按原冻结顺序启动第 **16–25** 份历史的原生对照。预检重建 **10/10** 份候选实际入模，新历史与已结算的十五份交集为 **0**。沿用第三批的原始 SDK、共享 Qwen/Conan/alime、48,000 字符和 160 条限制，以及逐题核验 MemOS 出站查询的评估器。目录 `longmem-native-history-16-25-frozen-EAGJxAq7/` 下 `launch-proof.json` SHA-256 为 `b1c48dd5988a90d1f5e719481dc0a57b812b0d923e818569c63ff8e79e89bd85`。

#### 按实际入模位置复核证据与截断

`2385ea95` 用相同载荷传输重试重新冻结 FactCon 三项，各 **100/100** 个公开开发配对。32K 首轮和原提交重试各有 2 次 Embedding 断连，保留为失败回执。新版本 32K 的一次原生召回传输异常原样补发成功。24 独立核验 **600** 个原生判分和两臂实际入模。下表的参考位置以交付正文归一化字符为分母。按原文连续区间核对，参考答案只供事后归因。

| 任务 | 共同有效 | 统一预设／原生 agentmemory | 胜／平／负 | 交付含参考字面 | 参考字面首次出现在正文首四分之一 | 首四分之一含参考字面仍答错且达输出上限 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FactCon 单跳 32K | 100/100 | 37／83 | 6／42／52 | 82／100 | 50／99 | 19／5 |
| FactCon 单跳 262K | 100/100 | 18／69 | 5／39／56 | 68／98 | 52／98 | 34／9 |
| FactCon 多跳 262K | 100/100 | 1／2 | 1／97／2 | 41／37 | 23／18 | 22／13 |

候选达到原生输出上限分别为 **46／71／94** 次，竞品 **5／10／88** 次。参考字面已经很早出现仍有大量截断，后续重点验证更紧凑的证据与所需的事实关联。参考字面出现只测到表面覆盖，多跳任务还需完整的条件链。候选召回 P95 **7.216／3.639／2.212 秒**，竞品 **2.309／1.726／1.630 秒**，每项各 100 次。三项独立样本仍按各自完整历史计算，正式留出封存。

同轮原冻结配置 `cc376fc3` 的 EventQA 已完成 **500/500**，统一预设 **375/500**，BM25 **413/500**，**25 胜、412 平、63 负**，差 **−7.60 个百分点**。独立复算全部 **1,000** 个原生判分，其中候选 **500** 份入模从存储重建。候选／BM25 召回 P95 **58.596／0.029 秒**。500 题的参考字面均已出现在问题中（包括选项），位置指标在这批题无有效分母。

两个冻结版本分别归档。24 新诊断在 `$B/receipts/factcon-transport-evidence-v48hkIHR/`，`factcon-sh32k.position.json` 为 `351e4f4c033436731c904bb7ad114670cf70d9fee7c9f6ed9cd95b4eda5a8fcc`，`factcon-sh262k.position.json` 为 `8d074e699b1d30ef836ac0b2ae427f506cfbe0ddf596dfc85becb2d738815156`，`factcon-mh262k.position.json` 为 `5d53e03908e7f2ec644b2ec24c62753248d4e0b133dba83804f504f8c1bb9b79`，`eventqa-full.position.json` 为 `fc3eeee3d36ec79e66817ebfe0dffd986ef43860ad7386efa50c924855b8a03b`。[复算命令](README.md#核对原生失分与实际交付)

#### 固定普通交付后筛出关联区间

在 FactCon 单跳 32K、多跳 262K 各一份公开开发历史固定散列取 3 题，在 EventQA 最近一轮 500 题的后三份历史各取 2 题。冻结前未按分数、参考答案、分词结果和截断挑题。按归档的源版本、已交付集合与顺序逐字重建 **12/12** 份原始入模。仅在现有 `delivery_filters` 启用 `linked.passages`。策略读取原始查询及已获准的原文，按直接命中和关联词取证，原顺序、同一模型、题面、生成上限与原生判分保持一致。默认装配保持现有输出。

两次候选共用 `anchors=8, links=16, hops=2`，启用直接命中、关联词及起源多样性。仅比较选定片段恢复所在原文行的 `line_context_chars=400` 与 `1200`。关联选材没有额外生成、向量或重排。增加字符上限的版本 **8/12** 个输入发生变化，四个逐字相同的请求复用原生回答。

| 已接触公开开发任务 | 共同有效 | 原预设 | 原文行 400 | 原文行 1,200 | 同题归档对照 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 单跳 32K | 3/3 | 2/3 | 2/3 | 2/3 | agentmemory 3/3 |
| FactCon 多跳 262K | 3/3 | 0/3 | 0/3 | 0/3 | agentmemory 0/3 |
| EventQA | 6/6 | 6/6 | 5/6 | 5/6 | BM25 5/6 |

两种筛选的最终判分逐题相同，相对未筛选 **0 胜、11 平、1 负**。EventQA 退化题保留原来的三个来源版本。较宽版本把实际入模从 **5,809** 字符增至 **8,316** 字符，仍选择同一个错误选项。FactCon 多跳中，原预设、400、1,200 的输出上限命中为 **3／2／3** 次，均未改变正确数。

原预设的入模字符中位数为 **37,371**，两种筛选为 **2,724／3,397**。合计正文分别减少 **91.83%／89.42%**。单独计时的离线关联筛选 P95 **16.04／14.41 毫秒**，首 Token 和完整在线召回未重测。源文重放的真实 SDK 与回环 HTTP 各版本各抽 3 题，**6/6** 次坐标和最终正文一致，跨租户与显式空空间均为空。两轮新增收件 **12／8** 均一次成功，两个原生独立评分与各自结果逐字一致。该路径继续选配。本轮开发小样表明保留原来源集合、扩大同一原文行的截取宽度，仍可能失去可区分的关系。正式留出封存。

24 回执分别为 `$B/receipts/linked-delivery-fixed-dD5AGIcl/` 与 `$B/receipts/linked-delivery-lines-bRog1gHg/`。`frozen.json` 锁定题单、原件及唯一配置差异。`native-independent.json` SHA-256 分别为 `6c109449f481ae5307c0a40fb1e5dd7ce2835f442ddead6a8f2325b5ad0e0017` 和 `401f267f707ebf962a4fc55c20767b6588b1d9a3698378c1ae71c74b74431288`。[按阶段绑定片段筛选](../docs/guides/retrieval.md#组装后再筛选证据)

### 请求级证据覆盖选择

先在 24 对上两轮的 **45** 道公开开发题做查询分类。分类器只接收原问题，每道在宽证据与区间精排复序的两个冻结交付之间二选一，选定后关联已独立核验的原生分数，没有重新答题或评分。只凭查询，EventQA 判为细粒度 **1/20**，得 **15/20**，固定精排复序为 **17/20**。FactCon 32K 判为细粒度 **13/20**、宽证据 **7/20**，宽证据中 4 次因分类无法解析而回退。最终得 **14/20**，固定精排复序为 **18/20**。InfBench 判为细粒度 **2/5**，F1 **5.62%**，固定宽证据 **7.60%**。45 次分类的网关服务 P50/P95 为 **205.88/412.94 毫秒**，共享队列等待单列。第一次使用严格逐字输出格式时提前结束，保留 24 条已发请求的原日志。正式回放使用允许大小写和句点的解析，缺少明确分类时选宽证据。该自动分类保持研究记录。复核 `request-coverage-routing-fixed-2olHvE8B/independent-verified.json` SHA-256 为 `58768bff60c9cbf37e44ca4c78f211af37705e4a6f21ca14ccc6b91d5a1646b6`。

`d7d5623` 提供宿主显式覆盖选项和 `CompositionPolicy` 扩展点。配置仍使用一套持久索引和同一核心回读规则。24 用真实 Conan、alime、SQLite 和回环 HTTP 验证。同一请求宽证据与省略属性都返回 **4** 份证据、**23,146** 字符，细粒度返回同样 **4** 份来源的 **918** 字符。三种请求的 SDK 与 HTTP 交付逐项相同。重开 SQLite 后保留细粒度结果，未授权空间返回 **403**，不受支持的取值返回 **400**。本次显式路由新增生成调用 **0**，三次路由阶段实测 **0.009–0.028 毫秒**。24 的 **303** 项 SDK/HTTP 和 **125** 项评估测试通过。回执 `coverage-explicit-sdk-proof-IcjgXVYz/verified.json` SHA-256 为 `3cc4cf562c3df0aea7b75e59ebc7fc192b72610e14c983db0d96121890c2978e`。[接入](../docs/guides/retrieval.md#按请求选择证据覆盖范围)

#### 使用实际短证据判定覆盖范围

沿用同一批 45 道公开开发题与两套已独立评分的冻结交付。新版分类指令要求检查原生问题的覆盖范围，并用此前原生作答用过的整份精排复序正文判断是否有足够依据。正文 SHA-256 与原生答题输入逐题一致，输入不携带基准名、题型、答案、标签或得分。发出请求前冻结问题和证据摘要。该次比较同时改变了可见输入和充分性指令，差异无法单独归因到其中一项。

| 已接触公开开发集 | 有效 / 计划 | 固定宽证据 | 固定短证据 | 仅按问题路由 | 问题及短证据路由 | 同题原生外部对照 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| EventQA Full，5 份历史 | 20 / 20 | 15/20 | 17/20 | 15/20 | 16/20 | BM25 16/20 |
| FactCon 单跳 32K，1 份历史 | 20 / 20 | 8/20 | 18/20 | 14/20 | 13/20 | agentmemory 17/20 |
| InfBench 摘要，5 份历史 | 5 / 5 | F1 7.60% | F1 4.78% | F1 5.62% | F1 7.60% | 本轮关联同题宽证据回执 |

新版较仅按问题路由，EventQA **3 胜、2 负、15 平**，FactCon **3 胜、4 负、13 平**，InfBench **1 胜、0 负、4 平**。FactCon 有 12 道只有短证据答对，新版将其中 **6** 道切到宽证据，同时在两道只有宽证据答对的题中正确回退一道，最终比固定短证据少 **5** 道。InfBench 五道全部选择宽证据，恢复该组已有的宽证据分数。两套固定交付的事后逐题上界分别为 **19/20、20/20、F1 7.96%**。上界仅用于定位路由损失。当前策略留在研究记录，Advanced 默认沿用原配置。

24 共 **49** 次路由尝试，**45** 次真实 Qwen 响应通过核验，4 次失败均耗时约 60 秒，重试后恢复。成功调用网关持有时间 P50/P95/P99 **214.45/442.64/1,130.72 毫秒**；排队、候选构建和答题延迟另计。无新形成、外部检索或原生答题，最终留出未使用。原件在 `$B/receipts/phase1-frozen-winners-X21K24gP/evidence-aware-routing-XJRF89Ef`。在 24 执行 `bash "$D/run.sh" "$D" --audit` 和 `python3 "$D/paired-effects.py" "$D"` 可独立复算。两份复核回执 SHA-256 为 `8606d0d77c021ed6b8f08125a0eca6707dddaf2d9f9ce56233c88b64cd6c3833`、`1c09269edb17997f76bf575b719c169ec65939c87e3a1f031efed542914d3232`。

#### 同时比较两份实际证据

在同一组 **45** 道公开开发题上，选择器同时接收原始问题、已独立判分的宽证据和紧凑摘录。两份证据与各自的原生入模逐字一致。选择器只看到 A/B 标识，顺序由事先冻结的题目摘要打散。流程不重新形成、检索、答题或判分。按选择结果读取已有原生分数。

| 公开开发任务 | 共同有效 | 宽证据 | 紧凑复序 | 题面加紧凑证据选路 | 比较两份证据 | 同题基础线或原生竞品 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| EventQA | 20/20 | 15/20 | 17/20 | 16/20 | 18/20 | BM25 16/20 |
| FactCon 单跳 32K | 20/20 | 8/20 | 18/20 | 13/20 | 17/20 | agentmemory 17/20 |
| InfBench 摘要 F1 | 5/5 | 7.60% | 4.78% | 7.60% | 7.60% | 同题归档 BM25 8.27% |

两份证据相对紧凑复序在 EventQA 为 **2 胜、17 平、1 负**，FactCon 为 **0 胜、19 平、1 负**，InfBench 为 **2 胜、2 平、1 负**。**45/45** 次选择取得核验收件，网关持有时间 P50/P95 为 **0.65／0.92 秒**。单并发跑批的末题耗时含前序等待，不能用于估计普通请求尾延迟。实验输入的两份候选已经形成，未测生成两份交付的检索开销。首轮比较存在位置偏好线索，已冻结同题反序复验及要求引用宽证据新增原话的实验。Advanced 仍使用现行装配。

24 原件 `$B/receipts/phase1-frozen-winners-X21K24gP/coverage-pairwise-evidence-heXtDuVg/`，`independent-verified.json` SHA-256 为 `07f31294414d861461226f975004f517f1b3236bf983aee4f864c5dbc83a68a2`，`pair-effects.json` 为 `67c348cc7bc79c2cdebe5efa8cedc326a4fc3d495fbec5885867ce00b30bf686`。重建计划及逐题判分时可执行 `bash "$D/run.sh" "$D" --audit` 和 `python "$D/pair_stats.py" "$D"`。

反序复验逐题保留问题、两份证据、系统提示与模型参数，仅互换 A/B 内容。**45/45** 对取得有效选择，**26/45** 对在交换后切换到另一份证据，均为连续两次选择第一项。其余 **19/45** 对选择同一份证据。首轮 **33/45** 和反序 **38/45** 选第一项。反序对应 EventQA **16/20**、FactCon **18/20**、InfBench F1 **5.99%**。分数复用两个原生答题臂，说明排序足以改变该选路方案的结论。成功选择的网关 P95 **0.87 秒**。回执 `coverage-pairwise-position-reversal-2ZlH9ynC/position-effect.json` SHA-256 为 `80bdd0ed862f54f7bac34ce7cb33f5c46029650ce7a0c04f5f33b94d81424a48`，同目录 `compare_order.py` 逐题校验交换前后的两份正文摘要及请求映射。

另要求模型为选择宽证据提供紧凑证据中缺少的原话。先记录模型选择，再用确定性代码核对引文在宽证据中存在且未逐字出现在紧凑证据中。未通过时沿用紧凑证据。这次使用同一题单和实际证据，分别复算同一批模型选择在应用与省略引文校验时的结果。三项 **45/45** 个模型选择均有效。

| 公开开发任务 | 模型原选择 | 要求新增引文通过核验 | 宽证据选择被拒绝 |
| --- | ---: | ---: | ---: |
| EventQA | 17/20 | 17/20 | 1/4 |
| FactCon 单跳 32K | 18/20 | 18/20 | 1/1 |
| InfBench 摘要 F1 | 7.60% | 4.78% | 3/5 |

新增引文能检验文字是否存在，摘要需要的整体覆盖无法用单段引文确定。两种实验均不启用为默认；继续沿用可信业务入口传入覆盖需求的契约。此轮成功选择网关 P95 **1.60 秒**，无新答题或裁判，封存留出未用。`coverage-pairwise-grounding-thIYcupr/independent-verified.json` SHA-256 为 `3b82619540ff79079daa33cf3298a93a4a1060ce60a892196ab0ac75f7518ebf`。

#### 混合交付短证据和宽背景

24 在上一轮 45 道公开开发题中按固定摘要和完整历史轮换取 15 道，EventQA、FactCon 32K 和 InfBench 各 5 道。沿用两份冻结的原生请求、模型、答题上限、判分协议、48,000 字符和 160 条预算。原宽、原短两臂复用已独立核验的原生得分。两种候选均只使用原入模正文，不重新形成、召回或重排。

- **保留短证据加背景窗口。** 短证据正文及顺序保持，按原宽证据来源内的不同位置取窗口，记录其可回读区间。新增背景至多占总字符预算的四分之一，完整重复窗口略过。三个面板的新增字符中位数分别为 **11,747、7,825、11,762**。
- **保留宽证据加精确摘录。** 宽证据正文及顺序保持，在剩余的原字符和条数预算内，追加同一来源版中尚未逐字交付的完整短片段。新增字符中位数分别为 **2,053、855、3,703**。同一批 15 道题均有新增证据。

| 已接触公开开发任务 | 共同有效 | 短证据 | 宽证据 | 短证据加背景窗口 | 宽证据加精确摘录 | 同题原生对照 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| EventQA，5 份历史 | 5/5 | 4/5 | 3/5 | 4/5 | 4/5 | BM25 4/5 |
| FactCon 32K，1 份历史 | 5/5 | 5/5 | 4/5 | 5/5 | 4/5 | agentmemory 5/5 |
| InfBench，5 份历史 | 5/5 | F1 4.78% | F1 7.60% | F1 6.70% | F1 4.51% | BM25 F1 8.27% |

短证据加背景窗口在两项问答逐题保留短证据得分，在 InfBench 较短证据 **2 胜、1 负、2 平**，较宽证据 **1 胜、2 负、2 平**。宽证据加精确摘录在 FactCon 比短证据少答对一题，在 InfBench 也低于宽证据。结论限于已经用过的公开开发题，保留现有 Advanced 默认。两臂各新增 **15** 次原生答题和 **15** 次摘要裁判，全部收件通过核验，独立复算与各自原回执逐字一致。并行跑批中问答和摘要的墙钟分别为 **55.46／53.57 秒**、**37.53／35.63 秒**，覆盖模型准入和评分。

24 回执位于 `$B/receipts/phase1-frozen-winners-X21K24gP/`。短证据加背景窗口的 `focused-background-windows-k0atj2da/{independent-verified.json,summary/independent-verified.json}` SHA-256 依次为 `ff195cf349a1585ea76b3f861ff67f16a3f7bbd782fa0e0fe8763e46eac5e0b0`、`2233570b5ea02388a17eb2abe6269bdf190aec6b000453feeff30c28f486a075`。宽证据加精确摘录的 `wide-with-precise-addition-OBDVG0du/{independent-verified.json,summary/independent-verified.json}` SHA-256 依次为 `937aebde792d8a1b7915f5c0434b3ddfa3cb779d7d2ab0298b7ad4deabd346a8`、`d6d8afa75b5e281cacd8683feb3f5e2b93ec0fa6017044b704940983cdccf623`。各自可用 `bash "$D/run.sh" "$D" --audit` 复算。

#### 在另外 30 道公开开发题上扩测背景窗口

24 在两份冻结的公开开发题单中排除前次消融的各 5 道，从剩余题目各取 15 道。EventQA 涉及 5 份历史，FactCon 32K 来自 1 份历史。保留精排复序的全部短证据，只切换是否追加至多四分之一字符预算的背景。两臂均重新按原生协议作答，轮换先行顺序，使用同一 Qwen 27B、48,000 字符和 160 条上限。原生答题上限分别为 EventQA 40 Token、FactCon 10 Token，且在各自的配对内固定。同题归档 Advanced 和原生外部对照沿用原先核验的答题。

| 面板 | 共同有效 | 短证据 | 短证据加背景 | 背景相对短证据 | 同题归档 Advanced | 原生外部对照 |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| EventQA | 15/15 | 13/15 | 15/15 | +13.33 个百分点，2 胜、13 平 | 12/15 | BM25 12/15 |
| FactCon 单跳 32K | 15/15 | 13/15 | 10/15 | −20.00 个百分点，1 胜、10 平、4 负 | 4/15 | agentmemory 12/15 |

EventQA 两道改善来自同一份历史。FactCon 的参考字面在两侧均 **15/15** 已入模，输出触顶从 **0 增至 4**。该统计用于事后归因，证明不了模型怎样用证据。短证据重答的正文及逐题判分 **30/30** 与原短证据回执一致。两侧入模字符中位数在 EventQA 从 **2,530 到 13,912**，在 FactCon 从 **1,123 到 8,963**。

独立重开原 SQLite 并回读所有 **192** 个背景窗口的精确版本及绝对坐标，逐字重建 **30/30** 份最终上下文。**60/61** 次生成取得核验收件，一次传输失败重试后完成，整批模型执行 **223.03 秒**。其中 EventQA 成功请求取得准入后的 HTTP P95 为 **526／587 毫秒**，FactCon 为 **317／328 毫秒**。本次复用冻结候选，未测在线形成、召回或首 Token。两项走向不同，固定补入宽背景继续作为公开开发实验。

24 原件目录为 `$HOME/best-memory-eval/receipts/phase1-frozen-winners-X21K24gP/focused-background-transfer-2Ljg0Mkr/`。预登记清单、原生独立复核、背景出处核验、配对归因分别为 `plan.json`、`independent-verified.json`、`verified-background-provenance.json`、`paired-effects.json`，SHA-256 依次为 `f368f9024dacf3190f7cf779b91c55bf74a625b63d5d4eadb5bebf4d094e4efb`、`ad5be51fde7ce6a6263ec6a4549d6005c6bfee8ef8465a229ca1d1e65ad009c2`、`70030df4fe7332acc19733381f9ba82ce863617dedce9ca22daab8f1f737b04b`、`c136b1aaed036cdf2296009b2df0cb64899a14dbed5104fd3fb0a5058dba783a`。执行 `bash "$D/run.sh" audit` 可复算原生结果。最终留出保持封存。

**按缺失查询词筛选背景。** 在同一 30 题开发集合中，从短证据已覆盖的词项出发。每个背景窗口须包含至少一个尚未覆盖的问题词项，选中后更新覆盖集合。两项分别从 102 个和 90 个背景窗口保留 80 个及 50 个。选材只使用问题和冻结原文，沿用相同上游预算。EventQA 中三题的入模与完整背景一致，复用已经核验的回答，其余 27 道重新原生作答并逐题复盘，实际生成收件 **27/27**，执行 **11.58 秒**。

| 面板 | 共同有效 | 短证据 | 完整背景 | 按缺失词补背景 | 窄背景相对短证据 |
| --- | ---: | ---: | ---: | ---: | --- |
| EventQA | 15/15 | 13/15 | 15/15 | 14/15 | +6.67 个百分点，1 胜、14 平 |
| FactCon 单跳 32K | 15/15 | 13/15 | 10/15 | 12/15 | −6.67 个百分点，1 胜、12 平、2 负 |

窄背景在 FactCon 恢复完整背景下两道失分，输出触顶 **4→2**，输入长度中位数 **8,963→5,120** 字符。EventQA 输入长度中位数 **13,912→10,326**，完整背景的两道净改善中保留了一道。相对短证据，两项答题仍一升一降。保持按缺失词补背景为开发诊断，继续用完整 SDK 核验紧凑复序证据的实际收益。窄背景预检 `coverage-guard-preflight.json` SHA-256 为 `5d76a3ea756981847a4cd386a6c5623cf0fcc8b3620bfad6cff47b52455f6468`，在同目录的 `coverage-guard/run.sh` 加 `audit` 可复算。其冻结清单和独立核验 SHA-256 分别为 `e0ff90b8316e1686ee12959e1ae3e26ca7e00301e6b9b9b627b9805f012eb5f3`、`ce8deb6a7da96d6bde24ee4ecfbc5b28bcd13d0d2186861f197b52ced6b583b0`。

**标准 SDK 复验。** 24 的 `$HOME/best-memory-eval/receipts/sdk-ordered-shortlist-transfer-cICB2yib/` 已发起 EventQA 和 FactCon 32K 各 20 题的公开开发复验。代码锁定 `8d3bb50`，用 `scripts/eval.py` 读取 [精排复序配置](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/8d3bb50/examples/advanced_ranked_shortlist_ordered.toml)，各臂保留正式 SDK 接入、48,000 字符、160 条及共用模型。EventQA 同时运行官方 BM25。FactCon 的旧 agentmemory 回执在适配器和采样器摘要两项校验失败，原件保留。独立目录 `factcon-fresh-native/run/` 从空库重跑原生 agentmemory。这一批验证真实形成、索引、召回与判分，和上文固定上下文消融分别结算。

### 标准 SDK 的紧凑复序配对

在 24 从完整可见历史执行形成、索引、召回、组装及原生评分。候选使用 `8d3bb50`、[紧凑复序配置](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/8d3bb50/examples/advanced_ranked_shortlist_ordered.toml)、Qwen 27B、Conan 和 alime；两面板实际配置摘要同为 `cf11eb95ae0d7faa5f5827617d638e92fcbfd3628069dc6320eba4f70decf59c`，交付上限 48,000 字符及 160 条。FactCon 从空库执行原生 agentmemory。旧对照的适配器和采样器摘要不匹配，已保留拒绝回执。

| 面板 | 历史数 | 共同有效／计划 | 候选 | 同环境对照 | 差值与候选胜／平／负 | 召回 P95（候选／对照） | 实际运行耗时 |
| --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| EventQA | 5 | 20/20 | 18/20 | 官方 BM25 16/20 | +10 个百分点，3／16／1 | 4.98 秒／32.07 毫秒 | 434.16 秒 |
| FactCon 单跳 32K | 1 | 20/20 | 19/20 | 原生 agentmemory 17/20 | +10 个百分点，3／16／1 | 763.34／653.61 毫秒 | 714.26 秒 |

两项 McNemar 精确检验均为 p=0.625。逐题复算全部 80 个原生判分，从 6 份独立持久化目录回建 40 份候选入模上下文，并核对 364 条交付版本、来源边和对应向量库。两项分别使用 5 份和 1 份公开历史，含先前接触的开发历史。EventQA 对照属于基础线。与官方 Advanced 的同题比较使用独立目录和一份 48,000 字符、160 条的清单。晋升需依据同题结果和跨历史验证。

24 原件在 `$HOME/best-memory-eval/receipts/sdk-ordered-shortlist-transfer-cICB2yib/`。入口 `report.md` 链接两面板回执、实际配置和存储。独立复核 `eventqa-verified.json`、`factcon-verified.json` 的 SHA-256 分别为 `32ccb83f4f549d95af4cab27d5b0b265d0588ab35d75fea08933dcb46867c977`、`241000fd22aa5096a0d96143bca3e33ca84c9394575053a38f4cae86d43d1955`。官方 Advanced 补跑目录为 `sdk-ordered-shortlist-official-RffTuQo6/`，`frozen-advanced.json` 的 SHA-256 为 `f8582649c245916955de3f2f96bd43eda72023d85e48fd113fdd780a3101c4a0`。两轮最终留出均封存。

**同题官方 Advanced 复算。** FactCon 32K 的候选为 **19/20**，冻结官方 Advanced 为 **8/20**，差 **+55.00 个百分点**，候选 **12 胜、7 平、1 负**。原生 agentmemory **17/20**，两轮对照的交付摘要、答案和原生判分 **20/20** 一致。官方 Advanced 交付正文中位数 **34,462** 字符，候选 **998.5** 字符，原生输出触顶 **10→0**。官方 Advanced 召回 P95 **733.80 毫秒**，候选 **763.34 毫秒**。两侧均有 **20/20** 份召回追踪，均未触发省略延迟通道、恢复延迟通道和省略模型重排。同轮官方 Advanced 的装配 SHA-256 为 `936bb4cffcefe4dcffc5bb8879cc52daa06a1983c8ffc78a5e893033848e09d7`。独立比较回执 `factcon-sh32k-paired-sdk.json` SHA-256 为 `ed9c1f0176396f4673eb32cec509383996540f05321fe5535a914678e215d67a`。这 20 题属于同一份已接触的公开历史。既有同配置摘要回放出现退化，默认配置仍需跨任务验证。

EventQA 也完成同题复算，候选 **18/20**、同一冻结官方 Advanced **15/20**、官方 BM25 **16/20**。候选相对 Advanced **+15.00 个百分点**，**4 胜、15 平、1 负**。两轮 BM25 的交付、答案和判分均 **20/20** 一致。官方 Advanced 和候选正文中位数分别为 **36,327**、**2,980** 字符，召回 P95 分别为 **3.04**、**4.98** 秒。候选排序和组装前筛选 P95 分别为 **2.58**、**1.92** 秒，单阶段分位数各自计算。官方与候选均有 **20/20** 份召回追踪，三项动态路由均未触发。两面板使用同一份官方清单，关联候选沿用同一份示例 TOML。独立回执 `eventqa-full-paired-sdk.json` SHA-256 为 `a2dd14f8868e6cd9dbe56cadd2a729bfa7a5c5cc8773d6b1e0f021e6875dcfbc`，从该轮根目录 `report.md` 可打开两个面板和逐题原件。两项正向来自公开开发数据，当前继续保留宽上下文默认，先验证摘要退化及独立历史上的效果。

**场景提案排查。** 从三份 LoCoMo 持久库回读三题的冻结融合候选，在原请求时间和空间内通过 SDK 回读有效引用。场景事件新增候选均为零，按来源或引文扩展各得到 1、4、4 个提案。默认上限 8 未触发。另两条档案缺少组装时点，排除。当前优先看哪些场景在现有融合候选之外能提供新证据。回放见 24 的 `locomo-scene-proposal-replay-6I8eqd37/replay.json`，SHA-256 `c807a9477a0d6263cd85757f8a2ecb0fac9b3ba7aa231bbc48517ed98e06ccc7`。

### 长候选评分的有界分窗

`fb1d4cd` 对可选的 `windowed.scorer` 先计算等距取样的原文坐标，再切入选窗口。保留首尾、原窗口顺序及按查询聚焦时的内部窗口替换。24 从 20 份已接触的 InfBench 公开历史各回读最长的当前来源，共检查 **20/20** 份正文，最长 **63,633 字符**。普通与查询聚焦两种配置的新旧评分输入和结果均逐字一致，聚焦实际替换了其中两份的窗口。另有 **2,358** 个边界输入复现完整分块和上限取样，包含空串、单字符、Unicode、接近块边界和高重叠。相同打分替身下每臂 **300** 次测量，本地中位数 **0.0516→0.0129 毫秒**，最长输入的 Python 临时分配峰值 **100,521→29,929 字节**。这项计量不含网关、召回流水线或判分。332 项 SDK／HTTP 测试及 `src` 和 `tests` 的 Ruff 检查通过。回执 `sliding-score-materialization-9bKA6XQP/verification.json` SHA-256 为 `b91333c384b4fd6f57bd23b7de7d484c8f198e8b17cf0512f20b5d063af66760`。

同一紧凑复序选配的 FactCon 单跳 32K **100** 题完整公开开发池在 24 结算。沿用 `8d3bb50`、官方原生评分、Qwen 27B、Conan 和 alime，先从空库运行原生 agentmemory，再由冻结官方 Advanced 复用经核验的同轮竞品回执。候选仍使用前次 20 题的配置，官方冻结清单 SHA-256 为 `f8582649c245916955de3f2f96bd43eda72023d85e48fd113fdd780a3101c4a0`。运行根目录为 `$HOME/best-memory-eval/receipts/factcon-sh32k-native-shortlist-devpool-MjPNQvWr/`。同题两种 SDK 配置的证据预算均为 **48,000 字符、160 条**。一份已接触的公开开发历史贡献全部配对，最终留出继续封存。

| 方法 | 原生准确率 | 召回 P50／P95／P99，毫秒 | 最终入模字符中位数 | 原生输出触顶 |
| --- | ---: | ---: | ---: | ---: |
| 紧凑复序候选 | 95/100 | 543.16／832.80／1,783.08 | 1,013.5 | 0/100 |
| 冻结官方 Advanced | 38/100 | 354.08／562.77／666.62 | 34,462 | 45/100 |
| 原生 agentmemory | 83/100 | 423.80／1,151.53／1,254.78 | 6,239.5 | 5/100 |

三臂 **100/100** 共同有效，候选比 Advanced 高 **57.00 个百分点**，**59 胜、39 平、2 负**；比 agentmemory 高 **12.00 个百分点**，**14 胜、84 平、2 负**。两轮各复判 200 个原生分数，重复计入的竞品分数全部关联同一组真实作答。独立核验 2,310 次原生索引向量收件、100 次查询向量收件、竞品上下文和两轮 SDK 实际入模。两种 SDK 各 100 份追踪中三项动态路由均未触发。事后字符核对的参考文字可见度分别为 **99/100、82/100、100/100**；此指标不代表关系证据充分性。联结回执 `independent-three-way.json` SHA-256 为 `3bfe134cbc7c994bde433fdfef7051191c12d9205c90a685ab9c01d613734f72`，报告由 `report.md` 进入。

该结果支持紧凑复序用于需要精确原文的场景。同配摘要面板 InfBench 的 **20/20** 对分数从官方 Advanced **7.45%** 降至 **3.09%**，继续保留通用 Advanced 的现有默认，等独立历史及更多任务验证。

### 紧凑复序跨长度的原生复验

24 以 **32K 相同的 SDK 提交 `8d3bb50`、完全相同的候选装配及配置摘要**运行 FactCon 单跳 262K。共用 Qwen 27B、Conan/alime 和 **48,000 字符、160 条**预算。在同题、同环境的角色配置、原生格式、10 Token 输出上限和判分规则下，复用检查通过的原生 agentmemory 收件。100 个原生对照的实际证据、答案和判分与原归档逐题一致，独立复算 **200** 个本轮原生判分。复用核验 **18,332** 个形成向量和 **100** 个查询向量。完整开发面板来自一份已接触公开历史。

| 262K 同题方法 | 正确数 | 召回 P50／P95／P99，毫秒 | 入模字符中位数 | 输出触顶 |
| --- | ---: | ---: | ---: | ---: |
| 紧凑复序候选 | **92/100** | 1,818／2,379／2,606 | 838.5 | 2/100 |
| 冻结官方 Advanced `09842e6` | 18/100 | 1,195／1,411／1,498 | 41,555 | 70/100 |
| 原生 agentmemory | 69/100 | 891／1,624／1,743 | 6,282 | 10/100 |
| 同题旧会话选配 | 93/100 | 885／1,537／1,886 | 836.5 | 2/100 |

候选相对冻结 Advanced 为 **76 胜、22 平、2 负**，相对 agentmemory 为 **28 胜、67 平、5 负**，相对旧会话选配为 **0 胜、99 平、1 负**。候选 **100/100** 份交付可定位事后复核的参考字面，所有候选实际追踪的三项动态路由均未触发。P95 分阶段为主重排 **1,189 毫秒**，组装筛选 **976 毫秒**。随后的两个固定公开开发试验分别检查多跳任务迁移及仅移除主重排后的质量与召回延迟。当前结论覆盖单跳的两个长度，正式留出继续封存。

原件位于 `$HOME/best-memory-eval/receipts/ordered-shortlist-native-262k-transfer-I2eYon46/`。配置摘要与 32K 均为 `cf11eb95ae0d7faa5f5827617d638e92fcbfd3628069dc6320eba4f70decf59c`。比较回执 `same-candidate-32k-262k-verified.json` 的 SHA-256 为 `af2f11fba18b86425cc0c6d11c3fb67c720a4e5d91a90965bd95de6c08ba4df3`，原生复核 `candidate/independent-native.json` 为 `09b3788bc94dc53414f8fbec67ab38a19a2101701f54547bc62031d3df1ea016`。

### 同装配的 262K 多跳复验

冻结同一份紧凑复序配置及 `8d3bb50` 的官方 Advanced 清单，在一份已接触的公开开发历史上各自执行原生多跳答题与 BM25。双方共同有效 **20/20**，独立复算 **80** 个原生判分。紧凑复序 **1/20**，官方 Advanced **0/20**，两轮原生 BM25 均 **1/20**。BM25 的实际入模 **20/20** 一致，逐题判分一致。候选相对 Advanced **1 胜、19 平、0 负**，相对本轮 BM25 逐题持平。

两套 SDK 的参考字面入模 **5/20 对 9/20**，原生 10 Token 输出触顶 **15/20 对 19/20**。两套 SDK 各 20 份追踪的三项动态路由均未触发。召回 P95 **1.98 对 1.44 秒**。单跳收益在此轮多跳面板未复现为稳定优势。旧 agentmemory 回执的原生文件清单和共享生成准入指纹不同，另行启动同题、同环境的原生对照。正式留出未派发。

原件 `$HOME/best-memory-eval/receipts/ordered-shortlist-native-multihop-g7CtJt9c/report.md`，复算 `verified-transfer.json` SHA-256 为 `406b56f0d85bb6d4e8538dd92a74e17872898931c2bb1a63423d34229e25d8c7`。原生 agentmemory 新批次目录为 `ordered-shortlist-multihop-agentmemory-a6ZklpJF/`。

**同条件原生竞品已复核。** 24 重新写入全部 **18,332** 条原生事实并核验向量收件。20 个原生检索请求和 **40** 个判分均独立复核，**20/20** 对有效。冻结紧凑复序 **1/20**、原生 agentmemory **0/20**，差 **+5 个百分点**，**1 胜、19 平、0 负**。两侧召回 P50／P95／P99 分别为 **1.71／1.94／1.95 秒**和 **0.87／1.03／1.05 秒**；两侧触及原生 10 Token 上限分别 **15/20** 和 **17/20**。新轮的紧凑复序与先前使用 BM25 的轮次，**20/20** 份实际上下文、原生回复及判分一致。原生 BM25 仍 **1/20**，冻结官方 Advanced 为 **0/20**。此前被排除的旧 agentmemory 回执保持历史标签。

新轮独立复核 `ordered-shortlist-multihop-agentmemory-a6ZklpJF/run/independent-native.json` 的 SHA-256 为 `deb1e1b372a331ab549391363a2a4cbe5d9406fec0e4a2bcc22171fea74f219d`。联合同题回执 `fact-question-plan-17e79b0-FXkEwwmc/native-controls-joined.json` 为 `e79e9943911391f3e66f8bef12bcd69bb69bd0b80aaea48a5e0d4bb8d9054ff1`。本结果归属该冻结选配和一份已接触的公开历史，官方 Advanced 及正式留出无新结论。

### 紧凑复序仅移除主模型重排

`c26ad4d` 为 [交叉编码片段精排](../docs/guides/retrieval.md#交叉编码器的候选范围) 提供可选等待上限，达到上限后交付精排之前的已核验区间，沿用原预算及权限。24 用真实 alime 完成 **3** 次调用，核对正常精排及 SDK／回环 HTTP 结果一致。另用受控 80 毫秒打分延迟和 20 毫秒截止上限交替复验 **12** 对。截止后的 **12/12** 个交付与移除精排后的完整候选结果逐项相同，挂起调用全部取消。回环端到端 P95 **96.88→38.95 毫秒**。打分器自身抛出的超时继续作为错误传播。**350** 项 SDK／HTTP、**138** 项评估测试及 Ruff 通过。受控延迟结果独立于远端模型延迟和答题评分。 `$B/receipts/passage-scorer-deadline-jbBRjib2/http-check.json` SHA-256 为 `ee1af65db88001feb4ff421eedc4c5c24ec0d50d3c5ee608035515130583d2f5`。

沿用同一紧凑复序配置，只把 `ranker` 从宿主 `CrossEncoderRanker` 切换为 `BudgetRanker`。组装前的片段精排、原文顺序复原和预算保持一致。冻结回执核对实际装配仅此绑定及其配置摘要改变。24 的 32K 原生复算 **100/100** 对有效。两套 SDK 各 **95/100**，**1 胜、98 平、1 负**，相同原生 agentmemory **83/100**。两套 SDK 的 **80/100** 份实际入模发生变化，均已独立复核。召回 P50/P95/P99 **543／833／1,783→232／510／594 毫秒**，主排序 P95 从 **457.45** 降至 **0.23 毫秒**。

同一改动在 262K 和 EventQA 完成复验，共 **220/220** 个共同有效开发配对。两份 FactCon 公开历史各 100 题，EventQA 的 20 题来自五份公开历史。

| 任务 | 两次模型重排 | 单次片段精排 | 原生对照 | 逐题胜、平、负 | 召回 P95 |
| --- | ---: | ---: | ---: | --- | --- |
| FactCon 单跳 32K | 95/100 | 95/100 | agentmemory 83/100 | 1、98、1 | 0.83→0.51 秒 |
| FactCon 单跳 262K | 92/100 | 93/100 | agentmemory 69/100 | 1、99、0 | 2.38→1.17 秒 |
| EventQA | 18/20 | 18/20 | 原生 BM25 16/20 | 0、20、0 | 4.98→2.34 秒 |

262K 主排序 P95 **1,188.56→0.75 毫秒**；EventQA 只有 3 道题改变入模，逐题评分相同。原生 agentmemory 对照使用同题、同预算核验过的已有回执，两项分别复用 2,310 和 18,332 个形成向量。EventQA 的原生 BM25 逐题上下文一致。当前 [SDK 紧凑复序选配](../examples/advanced_ranked_shortlist_ordered.toml) 使用单次片段模型精排，保留 [两次模型重排的冻结装配](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/8d3bb50/examples/advanced_ranked_shortlist_ordered.toml) 用于复现。摘要和多跳的既有正式缺口仍需独立验证。

原件 `$HOME/best-memory-eval/receipts/ordered-shortlist-one-rerank-vN7OYRJt/report.md`。两项 FactCon 的 `comparison.json` SHA-256 为 `302986178bf37a7d68755c9c02d5fff225f88196c0ad6dc6945b5affb9a5ca07`，EventQA 的 `eventqa-comparison.json` 为 `f4571c1651a10db3ce4f62283f7ce60defeaa71d03f1cfa4563e450a30236c97`。

### 关联片段精排保留上游原句

在 262K 多跳开发历史的四道诊断题中，人工记录了 11 个所需关联。第一次关联筛选后剩 8 个，最终交付 6 个。另有原文依据已交付仍答错的题目。本轮处理片段选材，答题提示词及原生输出协议沿用同题设置。

`66447a7` 给 [关联片段筛选插件](../docs/guides/retrieval.md#精排时保留关联路径) 增加显式选配。每条关联片段保留至上游原句的词面路径，挑选时把缺少的片段一并算入固定名额；共享的上游片段只计一次。24 的受控回归中，下游相关片段得分最高、中间桥接句得分最低，三条全部进入同一个三片段名单。该名单随后仍受整次请求的条数和字符预算约束。24 已通过 334 项 SDK／HTTP 测试及 Ruff。

原生开发复验根目录为 `$HOME/best-memory-eval/receipts/passage-path-shortlist-0JTQOArC/`。EventQA 和 FactCon 多跳 262K 各使用同一公开开发题单上的 20 题，分别覆盖五份及一份完整历史。两项候选同用一份 `path-candidate.toml`、同一 Qwen 27B／Conan／alime 和 **48,000 字符、160 条**预算，保留上游主模型重排。对照是各自归档的双重排紧凑复序、冻结官方 Advanced，以及原生 BM25。串联精排从投影后的区间取评分输入，合并到关联筛选后直接对原句打分，区间预合并和输入顺序也可能改变。这是整套选配的开发对照。正式盲测继续封存。

EventQA **20/20** 对有效，无无效样本，独立复算本轮 **40** 个原生判分。路径选配 **18/20**，双重排紧凑复序 **18/20**，冻结官方 Advanced **15/20**，原生 BM25 **16/20**。相对三方逐题胜、平、负分别是 **1、18、1**、**4、15、1** 和 **3、16、1**，正确率差分别为 **0、+15、+10 个百分点**。三轮 BM25 的上下文、回答和判分全部一致。四方召回 P95 分别为路径选配 **4.70 秒**、双重排紧凑复序 **4.98 秒**、冻结 Advanced **3.04 秒**、本轮原生 BM25 **14.82 毫秒**。前一轮去掉主重排的紧凑复序同题也是 **18/20**，P95 为 **2.34 秒**。路径选配和双重排的实际融合同为 **20/20** 逐题一致，组装输入的原文区间和最终入模有所变化，入模 **20/20** 改变。组装决策中两侧已选证据分别为 **210** 和 **214** 条，均完整交付各自选材，三项动态路由均为 **0/20**。EventQA 参考字面在 **20/20** 道题被题面提供，覆盖统计无需用于选材优劣判定。

EventQA 的 `eventqa-full-comparison.json` SHA-256 为 `ccfb0eb79f17bbf0ab17c89da5cdf877d5a9f5b668f7dc7c4c850d33c57ccc63`，区间复核 `eventqa-full-stages.json` 为 `1c268a82df0d4529fd72f57dc878b7d31d4c67fddd9473925ce7a497e470fb66`。候选有效装配摘要为 `a83ddc01f659c794b800094867e6389774e58db5c1f822c810bdd78154fbf4c9`。

FactCon 多跳 **20/20** 对有效，无无效样本，独立复算本轮 **40** 个原生判分。路径选配及原双重排紧凑复序均 **1/20**，逐题同分。冻结官方 Advanced **0/20**，路径选配高 **5 个百分点**，**1 胜、19 平、0 负**。本轮原生 BM25 为 **1/20**，与路径选配逐题同分。四方召回 P95 分别为 **2.00 秒、1.98 秒、1.44 秒、1.49 毫秒**。BM25 三轮的上下文与判分全部一致，**18/20** 个回答逐字一致。

两种紧凑复序的实际融合追踪 **20/20** 逐题一致，三项动态路由均为 **0/20**，**17/20** 道题的组装选材和实际入模同时改变。每条组装候选均保留完整区间，未观察到随后预算丢失。路径选配与原双重排的参考文字入模均为 **5/20**，原生 10 Token 输出触顶由 **15/20** 到 **14/20**。官方 Advanced 的参考字面覆盖 **9/20**、原生 BM25 为 **8/20**。从精排到组装的审计和原生答题均支持保持官方默认，路径保留继续可选。下一轮重点区分关联候选缺失和证据已足但作答失败，原生输出上限仍用于正式评分。同条件原生 agentmemory 对照已复核为 **0/20**，路径选配在这批题目 **1 胜、19 平、0 负**。

FactCon 的 `factcon-mh262k-comparison.json` SHA-256 为 `9aac075be2dab87a19b64adfc81f3d4d7f9b0be49a3336a0a03e8c53f869c11e`，区间复核 `factcon-mh262k-stages.json` 为 `a07d08756e1e365cab190bcebcc706e14a4855a643c6ee1dceb1e054b68860e7`。两项候选有效装配摘要一致。原生 agentmemory 回执目录为 `$HOME/best-memory-eval/receipts/ordered-shortlist-multihop-agentmemory-a6ZklpJF/`。

在 24 进入该目录后执行 `bash run.sh "$PWD"` 可用同一已验证提交、题单及候选配置生成两项结果。运行前通过现有安全方式把 `BEST_MEMORY_API_KEY` 注入进程环境，并为新一轮使用独立目录。各子任务目录中的 `independent-native.json` 复核实际入模及原生判分。根目录的 `compare.py` 对齐题单、原生设置和对照上下文，`stages.py` 从问题归档复算候选和交付区间变化。

### 并行查询动态来源和持久索引

`faf0b55` 将官方召回流水线首轮的动态来源查询与持久索引检索重叠。候选就绪后按固定通道顺序融合，补查复用首轮的动态候选。持久检索失败时取消仍在执行的动态查询，并保留原异常。24 以同一个持久索引和请求级来源执行 30 个受控配对，分别在两路模拟 75、120 毫秒的等待。**30/30** 对交付的精确引用、正文、顺序、分数和临时标记一致。白名单排除动态引用时无外部查询，临时命中无持久化登记。

SDK 端到端召回 P50／P95／P99 分别为 **197.16／197.52／198.53** 和 **122.07／122.38／123.76 毫秒**。两路自身耗时接近，下降来自等待重叠。此结果来自受控等待，实际线上收益取决于数据源与检索服务延迟。333 项 SDK／HTTP 测试及 `src` 和 `tests` 的 Ruff 检查通过。回执 `live-stored-retrieval-overlap-5RmY4CAK/verification.json` SHA-256 为 `17a696c32d99f89649a34e7d95f1f3aa83cb18c03f53a3f9f766a9aa7a599d57`。

用同一受控等待在 24 复跑真实 HTTP 回环。**15/15** 对的持久交付和临时正文、区间、标记与顺序一致，P50／P95 **202.98／204.25→127.19／128.29 毫秒**。服务对临时引用的后续精确回读返回 404，收窄白名单后仅交付持久来源。回执 `http-verification.json` SHA-256 为 `4aa0d092d8cc267dd6b84b46ab7e6553cd1265f2958c5d3a8ba5fc2fff5e2e5c`。

### 树形摘要的有序交付与普通召回

在 24 重开 InfBench 扩测的 15 个公开开发 SQLite 库。从原始与摘要的当前版本、父边及原文序号重建有序摘要集合，保留未被摘要覆盖的原始条目。**15/15** 份正文与归档实际交付逐字相同，覆盖全部 **625** 个精确原始版本，覆盖边无重复。相同版本和字符预算下，本地离线 Advanced 的普通召回覆盖 **369/625** 个版本，仅召回原文覆盖 **40/625**，限定有序摘要引用后再按相关度召回覆盖 **625/625**。三种召回的 P95 分别为 **243.50、101.35、17.14 毫秒**。这组采样只衡量本地 SDK 召回和来源图覆盖，原文经过摘要的概括质量仍由原生答题验证。

在预先固定的 07、08、09 三份已接触公开历史上，用同一 Qwen 27B、官方答题模板、1,200 Token 输出上限、48,000 字符证据预算与三阶段原生裁判，交替重答普通召回和完整有序摘要。两臂 **3/3** 对有效，独立复算六次回答和十八次裁判交换。完整摘要的来源覆盖 **87/142→142/142**，F1 **23.18%→19.35%**，要点召回 **86.92%→79.23%**、精确率 **14.81%→13.01%**，完整摘要 **1 胜、1 平、1 负**。入模字符中位数 **45,925→47,252**。完整摘要三题均触及原生输出上限，普通召回三题均正常结束。此次比较同时改变了交付内容和顺序。

另取 10、11、12 三份与上述诊断不重合的公开历史，选定时只检查有序与相关度两臂的交付引用、精确正文相同且顺序确实不同。逐题都保留同一组节点，正文字符数分别为 **47,764、44,827、39,406**，两臂相等。相关度排序原生 F1 **37.26%**、原文顺序 **33.44%**，差 **+3.82 个百分点**，**1 胜、2 平、0 负**。要点精确率 **24.44%→29.06%**，要点召回 **53.33%→52.00%**。官方输出触顶由 **1/3** 到 **2/3**，其中一题两臂均为零分。六次真实作答和十八次裁判交换独立复核，墙钟 **135.68 秒**。收益集中在一份历史，排序继续作为开发候选。回执 `summary-order-verified.json` SHA-256 为 `4c91bf7285a989f98f9bcfbc6796b28d25dc86a93f1fcacab72fdf8b18727807`。

`c3403f6` 增加 [HTTP 批量精确回读](../docs/guides/server.md)，复用 SDK 的 `read_evidence_batch`。宿主排好摘要和原文引用后，可在一个请求中复核当前来源及版本并按原序交付。真实回环验证精确来源撤回、白名单和有序去重，24 上 **331** 项 SDK／HTTP 测试及 Ruff 通过。随后从三份真实持久化库经 HTTP 回读 **23** 条原文与摘要，**3/3** 份实际归档上下文逐字复现，空引用许可及越界空间均按同一策略处理。回环 P50/P95 为 **12.36／73.21 毫秒**。回执 `http-ordered-archive-verified.json` SHA-256 为 `3ff4ad9f11da484282ead3b035ef78c1e83aafeb955143981470680e12a8db9c`。

`567fd49` 将同一摘要形成插件开放给 [HTTP 后台调用方](../docs/guides/server.md#通过-http-在后台生成摘要)。24 复制一份真实 Qwen InfBench 开发历史的持久化库，用相同的原文版本顺序、插件配置和预算请求摘要。服务重开后复现原归档的 **6 条**有序摘要、**20 个**精确原文版本、**47,781 字符**实际交付。缓存路径无新模型调用，首次 HTTP 请求 **65.71 毫秒**。只读凭据发起形成请求返回 403；回归另验证混合空间和输入来源撤回。333 项 SDK／HTTP 测试及 `src`、`tests` 的 Ruff 检查通过。回执 `http-summary-compaction-xpYNpjhC/cached/verified.json` SHA-256 为 `2eaa6150022c38264435eddc433daa71f910ed5cf32adb8c38276d4cf10d9cd1`。

同份公开开发历史另从空库经真实 HTTP 写入并形成。原文接收 **234.85 毫秒**，HTTP 后台形成 **179.60 秒**，同一 Qwen **14/14** 个响应已核验。在后台形成尚未完成时发起一次普通精确证据读取，该请求 **7.12 毫秒**返回。关闭并重开服务后按序回读 **8 条**摘要，覆盖 **20** 个精确原文版本；同配置再次请求命中缓存，期间模型连接不可用。用实际入模的 **47,398** 字符重答原生 InfBench 并独立复核 **1** 次作答及 **3** 次裁判收件。**1/1** 对有效，形成后的 F1 **61.61%**，同题历史 Advanced **8.51%**、原生 BM25 **13.22%**。该分数仅验证这份已接触公开历史的 HTTP 形成至原生判分链路。回执 `fresh/verified.json` SHA-256 为 `66176a59601d1a207f685729da34abb1e99334991c661549661a1d50972133ee`，`fresh/native/native-tree-verified.json` 为 `aa36793f11cb50a0dc6b1a4f8221b8a69f02ea00e200a506e34f2cf84f4c07ef`。

24 的原件位于 `$HOME/best-memory-eval/receipts/sdk-summary-shortlist-pair-SYd1NrhY/`。覆盖回执 `summary-frontier.json` SHA-256 为 `3464b06c990627b51f556da449bab23027849346a3be326b2c7b93b976389203`。原生复核 `scoped-summary-verified.json` 为 `276e95b996bbeda16e09c07c879db9161d16eb81ee0e548d9abd3fc94129ae6e`。现有官方 Advanced 与相同标准 SDK 紧凑复序装配在同一个 20 题公开开发面板运行，独立目录各自从空库准备历史，沿用已冻结的官方装配清单及同环境模型。最终留出继续封存。

### 摘要排序跨任务复验与限定版本的词法查找

24 从已形成且可追溯的公开开发快照读回限长摘要。LoCoMo 两份历史三题，LongMemEval-S 三份历史各一题。两臂均交付同一组摘要的相同精确版本和正文，只有原文顺序与限定候选内 BM25 相关度顺序不同。题目仅进入本次排序与官方答题，形成回执、选材、预算及原生评分协议一致。两项的六份上下文都改变顺序，引用集合、原文摘要及字符数逐题一致。LoCoMo **3/3** 对，两臂均 **2/3**，逐题同分。LongMemEval-S **3/3** 对，原文顺序 **1/3**、相关度顺序 **0/3**，候选 **0 胜、2 平、1 负**。本地词法排序 P95 分别 **5.88** 和 **8.37** 毫秒，两项答题与判分墙钟分别 **153.30** 和 **353.31** 秒。两项均为已接触的公开任务，结果支持保留摘要顺序的宿主选择，跨任务默认沿用现有策略。回执根目录 `dialogue-summary-order-transfer-pluHJ2Wl/` 的 `report.md` 链接两项冻结计划和原生评分。LoCoMo 与 LongMemEval-S 的 `*-verified.json` SHA-256 分别为 `ac43a6141da4f018bfffecbf0ac6d8532695fce6ef17ced7b45e94e029c47207` 和 `649c2a6e63b47b1aba2c1d555931b9491c52bbd8be5c3008efef8f1f54c5205a`。

标准 SDK 的 InfBench 20 题仍在运行。已独立重开首批 **8/20** 份共同完整历史的两侧 SQLite，核验 **16** 份实际入模上下文及 **32** 个原生判分。冻结官方 Advanced F1 **7.48%**、紧凑复序 **3.17%**，候选 **1 胜、2 平、5 负**，差 **−4.32 个百分点**。两轮原生 BM25 回答 F1 分别 **4.73%** 与 **3.05%**，尽管八个入模正文逐字一样，八个输出均有变化。两侧 BM25 评分独立保留。前缀用于检查运行和定位摘要退化，完整题单已结算。前缀回执 `sdk-summary-shortlist-pair-SYd1NrhY/prefix-audit-pxMozLc0/verified.json` SHA-256 为 `052b4f7f6e9e2b114d6803c8fe8d057631233f1245e68e14f74250a05e1e0178`。

**InfBench 标准 SDK 结算。** 同一冻结题单的 20 份公开开发历史全部有效，40 份实际入模上下文可从运行库复原，80 个原生判分均独立复算。冻结官方 Advanced F1 **7.45%**、紧凑复序 **3.09%**，差 **−4.36 个百分点**，候选 **3 胜、7 平、10 负**。两轮 BM25 的 F1 分别 **6.77%** 和 **6.33%**。BM25 的入模上下文 **20/20** 逐字相同，原生重答正文 **0/20** 逐字相同，各轮评分原样保留。候选入模字符中位数 **40,571→6,045.5**，1,200 Token 输出触顶 **3/20→8/20**，在线召回 P95 **3.19→4.67 秒**。两侧墙钟 **1,487.67** 和 **1,134.84** 秒，包含各自的后台准备及作答判分。该轮确认标准 SDK 紧凑复序在同环境摘要任务中的退化，继续作为问答选配。根目录 `sdk-summary-shortlist-pair-SYd1NrhY/report.md` 已汇总原件。独立回执 `sdk-summary-pair-verified.json` SHA-256 为 `a8ca16a4b2a68ad0c1ff3337c41c5ac417519ab34a9923ea3840d963bb1d4eea`。

`40170a2` 让词法检索在已有精确引用集合时通过 [语义库当前版本查询](../docs/guides/storage-sources.md) 获取候选。SQLite 使用指定版本关联当前头，再按全空间枚举顺序排列；已撤回、旧版本和越界条目不进词法统计。上述两项合计 **6/6** 份的查询排序、引用和实际交付逐字一致。24 的 **332** 项 SDK／HTTP、**137** 项评估测试及 Ruff 通过。

用 8 个空间的 **14,400** 份合成当前头测量许可名单仅 **64** 条的查询，交替重复 **30** 次。引用、BM25 分数和同分顺序完全一致。本地词法检索 P50 **67.09→12.09 毫秒**，P95 **75.43→12.42 毫秒**，P99 **77.94→12.58 毫秒**。在 16 个空间、**28,800** 份当前头的完整夹具上，仍限定 **64** 条，另有 **30/30** 组引用、分数与顺序一致，本地 P50 **128.44→17.99 毫秒**，P95 **143.75→18.26 毫秒**，P99 **149.06→18.26 毫秒**。该测量覆盖引用枚举、受限统计与词法排序，不含向量、重排或生成。完整夹具回执 `latency-verified.json` SHA-256 为 `d0bb7bd42baa7dce5bb5d668e8df15cf7a8b7473597a079317e8acab3003a28b`。回执 `scoped-bm25-exact-heads-5ehy5vuB/latency-prefix-verified.json` SHA-256 为 `e8a910fd4ac757a791c06c4b523b0f817eaeae215010b8440514c5b67acf1c9c`。

### 同一实例显式切换宽证据与紧凑摘录

`b27f9b0` 让 [覆盖策略](../docs/guides/retrieval.md#按请求选择证据覆盖范围) 可为 `broad` 绑定独立组装器及筛选链。以紧凑摘录为流水线默认时，宿主仍可显式请求宽证据。SDK 和 HTTP 共用入口。24 从两套公开开发题单各等距取四份完整历史，使用归档 SQLite 和向量索引的事务副本。在同一实例、同一请求范围上两种模式各运行一次，交替保持调用顺序。两侧共用核验收件的 Conan、alime 和 Qwen 27B，固定 48,000 字符及 160 条证据限制，使用各自的原生模型输出上限和评分。评估逐题运行两种模式，覆盖请求由宿主属性驱动。

| 开发任务 | 共同有效 | 紧凑摘录 | 宽证据 | 同题归档 Advanced／BM25 | 宽证据胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| InfBench 摘要 F1 | 4/4 | 5.39% | 9.90% | 10.01%／4.86% | 3／1／0 |
| EventQA 准确率 | 4/4 | 4/4 | 3/4 | 3/4／2/4 | 0／3／1 |

InfBench 宽证据的原生要点召回 **32.81%→44.08%**、精确率 **3.35%→6.26%**。InfBench 的入模字符中位数 **5,491.5→41,461**，原文来源中位数 **10.5→3**。EventQA 分别为 **3,649→37,193** 字符和 **11.5→3** 个来源。宽证据保留较长的原文区间，以较少来源占用更多正文预算。四题描述性召回 P95 分别为 InfBench **4.690→3.562 秒**、EventQA **5.305→3.434 秒**。复核 **16** 次真实作答及 **24** 个摘要原生裁判交换。首 Token 未测。

24 上通过 **335** 项核心测试，单独使用服务依赖通过 **6** 项真实 HTTP 测试，改动文件 Ruff 通过。额外的回环应用用正式插件注册验证两侧与 SDK 逐项一致，授权范围外的空间返回 403，空引用范围和撤回后返回空结果。保持 Advanced 的默认装配。本轮属于公开开发小样，最强外部摘要竞品与独立留出仍待验证。

回执位于 `$HOME/best-memory-eval/receipts/coverage-route-pair-bgEdcxhS/`。同目录 `coverage.toml` 是实际生效的组装覆盖。重跑可复制 SDK 和实验脚本到新的同级目录，再执行 `bash "$D/launch-prepare.sh" "$D" <infbench 或 eventqa>`。两项 `*.verified.json` 的 SHA-256 为 `acf3d2d8e8ae8c3b4684796e2cd50ada7838f5844952c0a65b00a9cece354009`、`675025a97acedb7005cd2ea6792743d2ba58abf598b16db5ef152905a86e14e1`，HTTP 回环 `http-check.json` 为 `bec4c034a1f226b19eeb7b4c8dd98a2a3a6d084baaa5cd8b457d5bf6160fe706`。

#### 扩到冻结的完整开发题单

24 保持 `b27f9b0` 的同一 SDK 实例、覆盖配置、模型和预算，在各项补跑其余 16 题，合计 **40/40** 对共同有效。InfBench 来自 20 份完整历史，EventQA 来自 5 份完整历史。全部逐题双跑，一侧显式使用宽证据，一侧启用紧凑摘录。实测使用同一 Qwen 27B、Conan 和 alime，预算是 48,000 字符和 160 条。覆盖配置 SHA-256 为 `9f0eef626afab9343cd81909aefbcd3375ccb0e64dc3424c879c3e87e9e43321`。两项基础线和官方 Advanced 均来自原生协议同题归档，最强外部同环境对照待验证。

| 开发任务 | 共同有效 | 紧凑摘录 | 宽证据 | 同题归档 Advanced | 同题 BM25 | 宽证据胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| InfBench 摘要 F1 | 20/20 | 3.41% | 6.80% | 7.45% | 6.77% | 10／8／2 |
| EventQA 准确率 | 20/20 | 18/20 | 15/20 | 15/20 | 16/20 | 1／15／4 |

InfBench 宽证据相对紧凑摘录 **+3.38 个百分点**，距归档 Advanced **−0.66 个百分点**，相对 BM25 **+0.03 个百分点**。原生要点召回从 **19.57%→32.43%**，精确率从 **2.74%→4.44%**。EventQA 紧凑摘录相对宽证据及归档 Advanced 均 **+15 个百分点**，相对 BM25 **+10 个百分点**。

| 在线召回 | 紧凑摘录 P50／P95／P99 | 宽证据 P50／P95／P99 | 入模字符中位数，紧凑／宽 | 原文来源中位数，紧凑／宽 |
| --- | ---: | ---: | ---: | ---: |
| InfBench | 3.331／4.724／7.470 秒 | 1.840／3.653／3.806 秒 | 6,045.5／40,571 | 9.5／3 |
| EventQA | 4.545／5.687／6.782 秒 | 2.565／3.500／4.024 秒 | 2,980／36,327 | 11／3 |

按 SQLite 有效原文版本与区间复算，InfBench 原文字符覆盖中位数 **0.83%→7.50%**，不同来源覆盖中位数 **27.86%→8.71%**。EventQA 分别为 **0.11%→1.56%**、**7.63%→1.65%**。这些比例以可见有效原文为分母。补跑的每项 16 题追踪到紧凑摘录的分配前筛选 P50 分别为 **1.265 秒**和 **1.616 秒**，宽证据均未调用这一步。全轮核验 **80** 次作答和 **120** 个原生摘要裁判交换。首 Token 和后台形成时间本轮未测，两臂从已形成的同一历史副本开始。保留当前 Advanced 默认，宽证据由宿主按实际覆盖需求选择，封存数据未派发。

24 的 `coverage-route-expanded-qB7wLaUj/` 含冻结题单、配置、实际入模、判分与阶段追踪。用该目录的 SDK，设置 `PYTHONPATH=src:benchmarks`，运行 `python "$D/combine.py" "$D" <infbench 或 eventqa>` 可合并并校验试跑和扩测原件。合并回执 SHA-256 为 InfBench `5b644b95769f48d267a1dd1f989bafc1898f5c417a1591f74c3269f9e80c1847`、EventQA `d55a6e307219c858f7e901fb0aa94e5ad1826a79820394a04339899edc18c09f`。两项扩测原生复核分别为 `7bb3da264c9f05b10c02c05daffe0b9a176fa11daf41574f5edb1353bd365e93` 和 `5440fad66856940630c1826eb726f8013e0b755ab2c8b3dbaf4639f9dc9c375c`。

#### 对齐已形成的树形摘要与在线覆盖实验

按完整历史和题目精确匹配，当前 InfBench 20 题与既有树形摘要扩测重合 **15/20**。逐题校验 15 个历史原生评分回执摘要、实际树形入模正文和 48,000 字符预算。两轮的 Qwen 27B 答题采样、1,200 Token 上限、思考开关、裁判运行时、固定官方代码及数据一致。记忆实现及题单采样批次不同。以下是独立批次的开发回执交集，复核新增模型调用为零。

| 同题 InfBench F1，15 份独立开发历史 | 树形摘要 | 宽证据 | 紧凑摘录 | 归档 Advanced | 同题 BM25 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原生已判分 | 35.90% | 9.06% | 3.93% | 8.93% | 9.03% |

树形摘要相对宽证据 **+26.84 个百分点**，描述性历史重采样 95% 区间 **[+18.47，+34.75]** 个百分点。相对归档 Advanced **+26.98 个百分点**，相对 BM25 **+26.88 个百分点**。相对四臂均 **13 胜、2 平、0 负**。树形摘要入模字符中位数 **44,827**。已形成节点的本地精确回读和渲染 P50/P95 **8.02/13.95 毫秒**，后台形成 P50/P95 **434.21/1,196.65 秒**、合计 **249** 次历史已归档调用。树形回读计时从宿主已持有节点引用开始，在线确定文档或节点的时间仍待测。效果支持优先验证宿主给定文档范围时的后台摘要，保留即时原文路径供摘要尚未形成时使用。仍需跨任务和冻结留出复验。

复算入口为 `coverage-route-expanded-qB7wLaUj/compare-archived-tree.py`，在同目录 SDK 以 `PYTHONPATH=src:benchmarks` 运行并传入回执根目录。输出 `infbench-archived-tree-overlap.json` SHA-256 为 `f595c91ec53920a7062a892d79bab06d6ec2b89ea3979a51edc6400fd255dc7f`。

#### 普通召回读取宿主已发布的完整摘要

`9e33ede` 新增 [有序证据召回](../docs/guides/retrieval.md#在普通召回中优先读取已形成的摘要)。宿主按可信文档范围和代际查找已发布的精确版本，SDK 和 HTTP 通过同一个召回入口保留后台交付顺序。缺项、版本失效、白名单收窄后无法全量读取、超预算或定位超时，都会调用原召回。最后一次校验前发生更正时，整组旧摘要均未交付，下一请求已读取当前版本。真实 HTTP 测试覆盖形成、普通召回与更正后的回退。24 的 341 项 SDK／HTTP 测试和 Ruff 通过。

24 用独立的宿主 SQLite 摘要目录和历史库事务副本，按每项真实格式开销复核 **21/21** 份原生开发上下文。各份在已知引用批量回读和正常召回间交替各运行 10 次。**210/210** 次正常召回的顺序、正文、出处和归档入模指纹一致。已发布目录查找、读取、预算及权限验证计入在线召回，启动前登记目录和形成节点未计入。本批无新答题及裁判调用。

| 开发面板 | 归档输入复现 | 正常召回 P50／P95／P99 | 已知引用批量回读 P95 | 宿主 SQLite 目录查询 P95 |
| --- | ---: | ---: | ---: | ---: |
| InfBench | 15/15 | 5.95／15.96／19.62 毫秒 | 16.14 毫秒 | 0.21 毫秒 |
| LoCoMo | 3/3 | 34.70／49.14／54.36 毫秒 | 45.37 毫秒 | 0.34 毫秒 |
| LongMemEval-S | 3/3 | 25.98／37.59／37.97 毫秒 | 37.14 毫秒 | 0.22 毫秒 |

这批测量从业务请求已指定文档开始，包括目录定位，但还未测量从问题推断业务文档的命中和耗时。没有扩大先前完成原生判分的题单。额外的超时复验在约 **511 毫秒**结束查找，回退结果与同请求直接执行普通召回一致。配置默认上限为 **500 毫秒**，本次实测包含取消与调度。后台摘要仍是选配。由宿主确定当前文档代际，最终留出继续封存。

回执 `ordered-summary-budget-YsCO2tOr/verification.json` SHA-256 为 `3da53737713690aa1a64cc3b2327e6a34afb52e3e7531e80b020ccad8da198de`。同目录 `verify.py` 使用 [已有公开归档](#树形摘要的有序交付与普通召回) 和 `ordered-summary-recall-YSLDRCzE/sdk` 快照复跑。超时回执 SHA-256 为 `4fdd736e8660716f4931447faacd7ccf6a8d1db411edb26f345260fef06094ec`，并发更正回执 `ordered-summary-recall-YSLDRCzE/race.json` 为 `a8e26de7561ee81f157e9600bba67bcd29943ccee8e5d2b92f502b1f331ba168`。

##### 同一实例保留宽摘要与精确取证

`4ebf416` 让 `ordered_evidence.recall` 遵守宿主指定的覆盖需求。明确传入 `evidence_coverage=focused` 时直接进入原召回及其覆盖策略，文档目录无需查询。`broad` 及未声明覆盖字段的请求沿用有序证据查找。宿主仍从可信业务上下文确定文档或会话，授权、版本、撤回和预算由 SDK 原有流程核验。[同一 SDK／HTTP 的配置和请求](../docs/guides/retrieval.md#在普通召回中优先读取已形成的摘要)

`b3eb6d5` 统一有序证据和组装策略对覆盖字段的校验。24 将同一回环测试带到父版本，已有摘要时传错取值会返回 HTTP 200。修正后 HTTP 返回 400，SDK 抛出 `ValueError`，两种调用都不会查询摘要目录。24 的 **343** 项 SDK／HTTP 测试、**138** 项评估契约通过。原样复现及验证保存在 `sdk-coverage-validation-1797793348-112203/{parent-repro,sdk,bench}.log`。

24 用真实 HTTP 回归确认旧代码在精确聚焦请求中仍访问一次目录，修正后检查通过。修正提交还通过 **343** 项 SDK／HTTP 以及 **138** 项评估测试。失败定位及例行验证日志位于 `sdk-focused-before-summary-X2Z8g9tt/`。

MemoryAgentBench 的归档 `question.raw` 是原始检索问题，`question.text` 含原生答题提示。第一次 EventQA 诊断误用后者，16 份查询各多 96 字符，导致精确交付与历史归档不一致。该诊断保存在 `eventqa-summary-focused-parity-OlL2jHSN/`。改用 `question.raw` 后，EventQA **16/16** 份精确入模逐字复现。向量及精排使用实际收件，独立调用被包装的原召回时复用同一批辅助响应，**16/16** 份证据、区间、顺序和候选调用相同。带宽覆盖请求的 **16/16** 份已发布原文也逐字复现，期间没有向量或重排调用。复核 `eventqa-native-query-focused-GFyVNcOW/verification.json` SHA-256 为 `910fcad39cd846249413d41c200e6cd16df38d9ded7290e9ea1cfacd80179272`。同一公开子集归档原生分数为精确 **14/16**、宽证据 **12/16**、官方 Advanced **12/16**、BM25 **14/16**。

用与 EventQA 相同的模型版 SDK 绑定、覆盖方案和外层目录，在宿主已选文档范围内打开 InfBench 的树形摘要快照。**15/15** 份按发布顺序交付，真实入模与已原生判分的摘要逐字一致，在线目录、证据与权限复核 P95 **11.13 毫秒**，无向量、重排或生成调用。同题归档摘要 F1 **35.90%**、官方 Advanced **8.93%**、BM25 **9.03%**。EventQA 的精确召回 P95 **5.02 秒**，宽证据 P95 **2.12 毫秒**，各 16 次。两项共享同一可选装配，实际由请求中的覆盖需求和宿主文档范围决定路径，本轮未重新作答。InfBench 回执 `infbench-shared-summary-routing-09GoIFl8/verification.json` SHA-256 为 `bee00ec8876f1a68767e6d8404b6010e9e1d1d63b2fcd14f7981308c0b1b8c2b`。

另用无模型的同实例装配覆盖 InfBench、LoCoMo 和 LongMemEval-S。宽证据 **21/21** 份与摘要归档一致，精确请求的 **105/105** 次交付与移除文档属性后逐项一致，目录调用为零。LoCoMo 与 LongMemEval-S 各三题，触发长来源摘录分别为 **0** 和 **1** 题，余下沿用原召回。回执 `summary-native-question-routing-1TYB3XE7/verification.json` SHA-256 为 `3df46c0926c50ca9f8b068168f6be741d3438e47a9f714f7741875c8832284e5`。多任务质量数据沿用公开开发原生回执，最强外部摘要对照与正式留出仍待验证。

##### 同 Qwen 的 InfBench 全原文对照

在 24 按固定的上游 ConversationCreator、分块顺序和 Long Context Agent 的原文拼接模板重建上述 **15** 份公开历史。墙钟字段固定为一个共同时间，问题及原生裁判保持不变。用本地 Qwen3 tokenizer 估算整份请求，冻结 **96,000** Token 的探针预算并预留原生的 **1,200** Token 输出。**3/15** 份符合本轮预算，三份全部运行。其余 12 份未派发，96,000 是本轮探针约束。模型实际报告全原文输入 **81,912–94,028** Token，树摘要 **10,518–14,426** Token。候选使用已发布的完整树摘要，评估复用上一轮 SDK 回读已逐字核过的输入。两侧用相同网关、Qwen、生成参数及原生裁判，输入窗口分别由全原文对照和已发布摘要决定。

| 三份共同有效公开历史 | 原生 F1 | 取得分数的来源 |
| --- | ---: | --- |
| Qwen 全原文 | 22.84% | 本轮三次原生作答 |
| BestMemory 已发布树摘要 | 16.51% | 本轮三次原生重答 |
| 同一树摘要 | 32.76% | 同题归档 |
| 官方 Advanced | 4.83% | 同题归档 |
| 原生 BM25 | 12.44% | 同题归档 |

树摘要与全原文 **1 胜、1 平、1 负**，F1 差 **−6.33** 个百分点。本轮独立复算 **6** 次答题、**18** 次原生裁判交换。三份树摘要的归档与当前轮请求精确一致，三份输出都变化。独负题在两轮树摘要答题均触及相同的 1,200 Token 上限，F1 从 **57.64%** 变为 **5.68%**。全原文三题均正常结束。答题网关 HTTP 中位数为全原文 **12.22 秒**、树摘要 **9.89 秒**。形成在上一轮完成，本轮未测首 Token。树摘要仍为选配，正式留出和最强外部同环境竞品待验证。论文另报 GPT-5-mini 长上下文 **56.3%**，模型及评估范围与本轮不同。[MemoryAgentBench 论文表 3](https://arxiv.org/html/2507.05257v4#S4.T3)

24 的 `infbench-qwen-full-context-45W2wx1W/report.md` 链接冻结题单、实际请求指纹、逐题作答和复核。`plan.json` SHA-256 `b7055c07386e1db2f6df1e47c126a041148c62ba51cc3dbe8cefbebbda3e8d29`，`paired.json` SHA-256 `26536a087d5889da834760354c750bec7df95ae84348774d95e89bc7fce1be17`。在原目录执行 `"$HOME/best-memory-eval/omni-venv/bin/python" verify-pair.py "$PWD"` 可重建配对汇总，无需模型密钥。

固定三份全原文回答、三份同轮树摘要回答及三份归档树摘要回答，每份使用完全相同的原生精确率请求重判两次，流畅度和要点召回沿用原始判分。**18/18** 次都能通过原生公式复算，裁判命中的句子数 **18/18** 复现，句数分母 **12/18** 复现。两轮重判的 F1 相同。全原文 **22.84%**，同轮树摘要 **16.56%**，归档树摘要 **30.70%**。此前独负题全原文为 **12/36**，树摘要为 **1/34**，重判依次为 **12/36** 和 **1/33**，两侧均命中 **21/25** 个要点。此次固定回复的精确率重判保留了原方向，记录为诊断。**0** 次新增回答，重判墙钟 **8.80 秒**。24 回执 `infbench-precision-repeat-kAGPl8RU/verified.json` SHA-256 为 `6059a46ac786305b8e80f21e46229cdd0f305adbc16b71e45bd55b4ab6aace96`。

将全原文探针预算扩大到 **128,000** Token，仍预留 **1,200** Token 原生输出，在同一 15 份公开开发历史中事先冻结全部 4 份新增合格历史。两侧 **4/4** 对有效，树摘要 F1 **40.01%**、Qwen 全原文 **46.99%**，**0 胜、1 平、3 负**。独立复算 **8** 次答题、**24** 次原生裁判。四份树摘要在网关报出 **11,340–15,680** 个输入 Token，均触及输出上限。全原文 **95,587–123,450** 个输入 Token，全部正常结束。

两轮共有 **7/7** 个有效配对，覆盖上述公开历史 **7/15**。树摘要新作答 F1 **29.94%**，全原文 **36.64%**，相差 **−6.70** 个百分点，**1 胜、2 平、4 负**。同题归档树摘要 **36.57%**、官方 Advanced **9.78%**、BM25 **10.62%**。七份树摘要的新答题请求与归档一致，七份输出均变化。在线答题 HTTP 中位数树摘要 **10.53 秒**、全原文 **13.01 秒**，新增长度组内则为 **15.14 秒**、**13.75 秒**。两轮树摘要有 **5/7** 份、全原文有 **0/7** 份触及输出上限，共用原生评分。形成耗时和首 Token 本轮未测，树摘要继续选配。最强外部同环境对照和正式留出待验证。

新增回执位于 24 的 `infbench-qwen-context-128k-nDUdARSn/report.md`。`plan.json` SHA-256 `fa0b3af3888045973c950f1c5609f2a62a3c992079302b3d9636e86c3e6d2ffa`，`paired.json` SHA-256 `eae4f741f078cdd7860179d095ad4fdd5449b4ff62e2db9d9e020f145f6ed9c4`。在原目录执行 `"$HOME/best-memory-eval/omni-venv/bin/python" verify-pair.py "$PWD"` 可对照两轮并验证题单互异。

#### 只给问题文本时的文档定位

24 将已有摘要的公开开发历史放入同一任务内的授权候选范围。输入保持原始问题，查找阶段看不到原题对应的文档、标准答案或标注证据。按整份摘要或整份原文建 SQLite FTS5，使用同一 BM25 方法，比较直接选首位、首位得分超过次位 **1.25** 倍才选择、再要求至少两个只在首位文档出现的查询词。该批是多文档定位诊断，沿用独立原生评估记录，无新作答和裁判。

| 开发任务 | 公开题／候选文档 | 摘要首位 正确／错选／放弃 | 原文首位 正确／错选／放弃 | 摘要加分差及独有词 正确／错选／放弃 | 原文加分差及独有词 正确／错选／放弃 |
| --- | ---: | ---: | ---: | ---: | ---: |
| InfBench | 15／15 | 0／15／0 | 1／14／0 | 0／11／4 | 1／3／11 |
| LoCoMo | 3／2 | 2／1／0 | 3／0／0 | 1／0／2 | 1／0／2 |
| LongMemEval-S | 3／3 | 2／1／0 | 1／2／0 | 1／1／1 | 0／0／3 |

InfBench 的 15 道题归一化后只有 3 个不同问题，每个问题对应多份目标文档。在候选范围相同且只输入归一化问题时，固定返回一个文档的确定性策略在这批题上最多答对 **3/15** 个文档定位。分差和独有词均未解决该歧义。只比较分差的摘要策略三项分别为 **0／11／4、1／0／2、2／1／0**。在这批题上，按实际授权的文档或会话标识接入已发布的摘要仍是可验证的路径。没有可信定位时继续使用普通召回。

两次独立重建的逐题定位一致。在每个请求交替采 20 轮的测量里，InfBench 摘要 FTS 查找 P95 **81.85 毫秒**，原文 FTS **1,010.05 毫秒**。这里仅测离线查询候选，未包含 SDK 证据复核或生成；3 个归一化问题的重复计时不增加质量样本数。两份回执分别位于 `summary-query-routing-87v3N86O/routing-audit.json` 和 `summary-query-single-rCxe4y6v/routing-audit.json`，SHA-256 为 `bea2d6db9715a91927f75089e66d9c88496390a2dfadef18428bd0f32325c5c2` 和 `5aed2ea09a8e051c7dec98443982e7d3d181cdf9db03e5c173e7e2f6ede5d919`。同目录 `route.py` 读取公开开发归档复算。

#### 当前来源正文与版本头在同一快照回读

`06f40bd` 使 SQLite 与 InMemory 按当前头直接回读精确来源，合并原先的版本头点查与正文点查。历史读取仍保留已撤回对象的拦截，外部连接仍按其策略实时核权和复核。第三方存储须同步接受 `source(..., current_only=True)`。[存储接口](../docs/guides/storage-sources.md#自定义存储迁移)

24 在相同目录、业务请求、SQLite 副本及预算下交替调用新旧读取。三项共 **336/336** 个配对的引用、正文、排序、出处和原生入模摘要完全相同。用一次额外追踪测量点查数，21 份上下文的当前来源版本和正文相关点查从 **7,192→3,596** 次。这一数字不含最终批量复核与摘要记录读取。

| 开发面板 | 有效配对 | 正常召回 P50 旧→新 | 正常召回 P95 旧→新 | 正常召回 P99 旧→新 | 来源校验阶段 P95 旧→新 |
| --- | ---: | ---: | ---: | ---: | ---: |
| InfBench | 240/240 | 4.68→4.37 | 12.11→11.44 | 16.37→14.42 | 10.48→9.85 |
| LoCoMo | 48/48 | 25.08→21.51 | 30.98→26.30 | 34.55→115.63 | 24.73→20.52 |
| LongMemEval-S | 48/48 | 24.10→20.29 | 33.84→24.52 | 201.90→29.01 | 23.09→18.81 |

耗时单位为毫秒，覆盖已知业务文档的目录查询、证据读取及最终复核。LoCoMo 的 48 个样本中，端到端 P99 本轮变高，来源校验阶段 P99 **26.71→22.06 毫秒**。未复现该端到端尾部的稳定变化。24 的 341 项 SDK／HTTP 测试和 Ruff 通过，无新作答或裁判调用。复算入口 `current-source-lookup-MpenbrGN/compare.py`，`paired-lookup.json` SHA-256 为 `402e45291c01ae7a88f85db90c994d8ee7b1b998abd6fa1d88e9cb5e09521c5e`。

#### 限定引用时收窄有序概览

`9b131c2` 将精确引用约束交给 `SemanticStore.candidates`，再按原顺序和原文区间采样。24 交替运行 30 次真实概览检索。合成夹具含 16 个空间和 14,400 份来源，许可集合含 64 条当前授权引用、3 条跨租户或失效引用。改动前后均返回同样的 16 条候选，其顺序、分数及区间一致；空集合与全部无效的集合均返回空结果。

| 夹具 | 来源数／许可引用数 | 旧 P50／P95／P99 | 新 P50／P95／P99 |
| --- | ---: | ---: | ---: |
| 合成 SQLite | 14,400／67 | 66.95／139.48／259.37 毫秒 | 2.48／10.43／13.50 毫秒 |
| EventQA 一份历史 | 131／44 | 2.44／2.51／2.58 毫秒 | 2.22／2.30／2.33 毫秒 |
| InfBench 一份历史 | 23／8 | 0.42／0.68／1.68 毫秒 | 0.39／0.82／0.84 毫秒 |

两个真实历史的候选和区间也逐次一致。小库的收益有限。这里测的是概览通道，未包含重排、作答和 HTTP。24 通过 341 项 SDK／HTTP 测试及 Ruff。脚本与回执在 `scoped-overview-VxjIVPRl/`，`verification.json` SHA-256 为 `3be369d38829403dc133fc509953e92e19817d323969873677e432b11ac6e71d`。 [有序来源概览配置](../docs/guides/retrieval.md#有序来源概览)

### 固定重排后的长原文窗口

24 在统一冻结 Advanced 的 PersonaMem-v2 公开开发轮中逐题核对 87 份已签收的答题上下文。73 题的官方标注可在会话中唯一定位。原生 MemOS OSS 独胜 13 题，其中 12 题可定位。Advanced 完整入模 2 题，其余 10 题至少缺一条标注。合计完整覆盖 **20/44** 条标注原话。漏交候选已到达重排，最终受字符预算限制。MemOS OSS 在这 12 题没有逐字复现标注原话。逐字匹配只衡量原文保留，不能判定摘要是否传达了对应事实。

消融在冻结重排后、组装前处理至少 1,200 字符的完整原始来源，有词面命中时交付最多 800 字符的可回读窗口。短来源、派生证据、已有区间及没有匹配的来源继续沿用原样。使用同一授权范围、版本、原生渲染器、字符预算和条数预算。回放先逐字复现原上下文及证据版本，再执行窗口方案。原生答题从冻结的评估工厂复现有效装配，两套 Advanced 用同一 Qwen 27B 网关重新作答并用原生规则评分。MemOS OSS 使用同题、同 Conan/alime 服务及同 Qwen 的核验回执。

| PersonaMem-v2 开发复验 | 共同有效 | 原 Advanced 重答 | 窗口方案重答 | 原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: |
| 首批三份历史，各六题 | 18/18 | 9/18 | 11/18 | 10/18 |
| 四份完整公开开发历史，含首批 | 109/109 | 53/109 | 54/109 | 59/109 |

全轮候选相对原 Advanced **+0.92 个百分点**，6 胜、5 负；按历史分组的描述性 95% 区间 **[−4.85，+5.66]** 个百分点，只有四个独立历史组。四份历史分别为 **10→8、19→19、15→17、9→10**。相对原生 MemOS OSS **−4.59 个百分点**，9 胜、14 负。相同原始输入的两次 Advanced 作答各有 1 胜、1 负。标注用户原话的完整覆盖 **80/149→97/149**，标注助手原话 **92/149→81/149**，包含助手来源引用的次数 **91/149→112/149**。输入覆盖的改变没有形成跨历史的稳定答题增益。最终留出继续封存，Advanced 默认保持原配置。

逐题关联两臂的真实入模摘要与原生胜负。六道窗口独胜题只补回 **1** 条完整用户原话，另外 **16** 条新覆盖的用户原话出现在判分持平的题上。五道窗口独负题共少交付 **2** 条完整助手原话；另有 **20** 条助手原话丢失发生在判分持平的题上。回执 `persona-ranked-window-outcomes-HryQzleK/verified.json` 的 SHA-256 为 `f9ebbd30dbf5ca28a56c04dd04a11c9e1b998b2941e122a8afc264c74f657d78`。回执记录原话变化与胜负的对应关系，尚未单独验证任何一条原话对结果的因果作用。

218 次新答题交换全部核验。原 Advanced 的非流式答题网关 P50/P95/P99 **834/1,221/1,236 毫秒**，窗口方案 **837/1,219/1,380 毫秒**。这些样本只覆盖作答网关。首 Token、真实在线召回及端到端延迟本轮未测。LoCoMo 离线 **118/120** 题可复现，选材和入模均无变化，组装阶段 P50/P95 **0.53/0.55→7.81/8.71 毫秒**。LongMemEval-S 离线 **120/120** 题可复现且均改变，完整标注原话 **200/218→198/218**，组装阶段 P50/P95 **1.55/1.73→61.23/77.21 毫秒**。这两项延迟只覆盖归档回放的筛选和组装。

LongMemEval-S 以固定题序在 12 份完整公开开发历史上重答，每份一题。**12/12** 对有效，原 Advanced 和窗口方案均为 **10/12**，原生判分逐题相同。24 个答题、24 个裁判响应全部复核，新作答及评分共 **288.04 秒**。其中 11 题可与原轮 Maasv 公开上下文的 Qwen 重答对齐，三方均为 **9/11**。Maasv 后端复跑另计。同环境原生 MemOS OSS 成绩沿用先前的 29 对独立回执，两臂均 **24/29**，与本窗口轮题单分别报告。`ranked-window-longmem-native-vcP4Q9Uo/independent.json` SHA-256 为 `6046b3cced97f408af9377c98bbe57fb7b0b08328590f3e4de531166791e1e9e`。

窗口配置可通过[评估宿主工厂](../docs/guides/retrieval.md#在分配预算前收窄已排序的长来源)传给正常 SDK。下面是本次冻结的绑定，SHA-256 为 `231e63ef822db3196a707646c2d443584f3074a9f2ac54cf4bbd888bba4f3e2b`。

```toml
[bindings.recall.dependencies]
composition_filters = ["long_excerpt"]

[bindings.long_excerpt]
plugin_id = "long_source.passages"
options = { min_chars = 1200 }
dependencies = { delegate = "query_window" }

[bindings.query_window]
plugin_id = "lexical_window.passages"
options = { max_chars = 800 }
dependencies = { locator = "word_boundaries" }

[bindings.word_boundaries]
plugin_id = "word.window"
```

24 的回执位于 `receipts/phase1-frozen-winners-X21K24gP/`。`persona-native-coverage-crosswalk-yyrm8g3w/verified.json` 是原生原话诊断，`persona-ranked-window-development-oLlkMpb0/verified.json` 与 `persona-ranked-window-fourth-history-Jg90zYvg/verified.json` 是四份历史的离线回放，`persona-ranked-window-combined-iFEYkslW/verified.json` 是完整答题复核，SHA-256 为 `88570d28b8370b01eaa47ce6789e21316854ee22dee859b7c1f17d071e8298a6`。另外两项的离线迁移在 `ranked-window-dialogue-transfer-cWXubtva/`。

#### 标注发言的事实链路

在同一四份历史中，按保存时的原 Advanced 与 MemOS OSS 原生结果锁定胜负。用只读 SQLite、原生输入摘要及实际组装候选交叉核验标注发言的精确来源版本。**93/109** 题可唯一定位标注。原生 MemOS OSS 独胜 **16** 题，其中 **15** 题可定位。所含 **27** 次标注用户发言有 **18** 次未完整入模。**17/18** 在快照中找不到引用该版本的当前画像事实，剩余 **1/18** 有对应事实进入组装但最终未入模。这里按来源版本检索关联，只证明处理链上是否存在直接引用。标注发言可能提供背景、问题语境或间接线索，是否可提炼成自述仍须从合法可见的原文判定。

全部 149 次可定位用户发言中，**24** 次与当前画像事实关联，**16** 次的相应事实实际入模。画像事实常被设计为只处理用户自述，本轮看到的助手标注均未形成画像事实。结合[未选自述的二次复查](#二次检查未形成自述的发言)在 12 题中没有新增事实或答题收益，下一轮优先验证带明确发言归属的经历和语义场景如何承载画像以外的条件，以及证据是否实际进入请求上下文。

本轮对四份原始 SQLite 及真实入模回执只读复算，零模型调用。`persona-profile-lineage-8dtJnWI2/verified.json` SHA-256 为 `8507ce9ac36801c5c07d285c064562b667a6a6c7d65f25f4b1ecc7c647ed766b`。同目录保存复算脚本。该诊断只使用已接触公开开发数据，形成插件不接收标签或原生判分。

### 保持证据顺序并标记原始发言位置

24 重开三份已接触 Persona 历史的 87 份候选归档，逐题核对精确来源、正文区间、原生输入摘要及已有判分。按角色与完整连续正文可唯一定位 73 道题的标注。原 Advanced 的 43 道错题中，36 道可定位；其中 **9** 道完整交付标注，**27** 道至少有一条标注原话未完整出现。此统计使用标注只做事后归因。标注原话齐全时依然可能答错，字面覆盖也不能度量事实是否被正确使用。

两臂复用相同引用、正文、裁剪区间、相关性顺序和 48,000 字符上限。都用 `u` 和 `a` 标记发言者，试验臂仅增加从已验证来源版本读取的原消息序号及其含义。画像按唯一原始来源取位置。Persona 的序号表示前后顺序，宿主无可信时间戳时不构造日期。87 份样本全部放得下，不删正文；原归档、简洁对照和编号臂正文字符中位数分别为 **47,982、47,581、47,806**。本地渲染 P50/P95/P99 为 **0.095/0.124/0.172 毫秒**。

| PersonaMem-v2 公开开发范围 | 简洁对照 | 加原位置序号 | 冻结 Advanced | 原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: |
| 首批 24 道，共同有效 24/24 | 9/24 | 11/24 | 8/24 | 10/24 |
| 三份完整历史，共同有效 87/87 | 46/87 | 48/87 | 44/87 | 48/87 |

补跑的 63 题逐题共同有效，两臂均为 **37/63**，1 胜、1 负。全 87 题，编号臂相对简洁对照 **3 胜、1 负**，差 **+2.30 个百分点**；分历史为 **10→10、20→20、16→18**。相对原生 MemOS OSS **11 胜、11 负**，总分持平。公开标注中的偏好更新子集两臂均为 **8/12**。没有使用标注选择或排序证据，待实验运行和核验完成后才拆分统计。

174 次新答题调用全部核验，两个波次用时 **45.18** 和 **124.97 秒**。简洁对照与编号臂的 HTTP P50/P95/P99 分别为 **0.814/1.183/1.414 秒**与 **0.831/10.478/44.205 秒**。编号臂 8 道请求超过 5 秒，生成 **426–3,633** Token；同题简洁对照生成 **7–8** Token。两臂思考开关一致，输入 token 中位数为 **10,155→10,333**。该结果测量归档证据下的模型答题时间，在线召回及首 Token 未测。收益集中在一份已接触历史，编号臂的长尾伴随输出变长，现阶段保留 Advanced 默认。

**LoCoMo 迁移。** 从统一 Advanced 的已核验归档按固定摘要选择三份公开历史，各四题。两臂保留发生时间、说话人、原句、顺序和证据预算，编号臂另外带入 1,920 条证据已核验的原消息位置。已校对历次会话日期与原历史顺序一致。12 道题均有原生评分，简洁对照、编号臂、冻结原 Advanced 均 **11/12**，逐题一致。复用的同题 MemOS OSS 为 **10/12**，两种呈现都比同一 MemOS 回执多答对一题。48 次模型请求全部核验，含 24 次作答和 24 次原生判分，运行用时 **91.72 秒**。原生脚本在写出结果后读取了错误的摘要字段；修正摘要输出后独立复算，新旧回执逐字相同，零新增模型调用。原件 `locomo-evidence-position-528n8okh/independent.json` SHA-256 为 `8ee9c0932a1fb8914210e98c8f328195d651d17632166c4283f92fb62a073b4d`。

24 的 `persona-evidence-position-Sm4jb5cy` 保留首批重跑，`persona-evidence-position-extend-MMqWAvht` 保留其余 63 题。独立合并复核文件 `combined-verified.json` 的 SHA-256 为 `4d7a825ccab3094ba933902d45cc0da8f70bdd74ec35213bd25c9968eb597595`。首批独立回执为 `2a6290d1f6d204a44f03c68efea7c11cef09ebe4ad6a12f73c0b73856ec2862b`，后续为 `d9dfdccdd29691da76d934fea014943a0ad68b6a3fc3c9f28cc7a7b6f003d365`。两目录各用同目录 `run.sh` 的 `--audit` 参数复核已有判分，合并入口为第二个目录的 `combined.py`。LoCoMo 用同目录 `locomo.py` 的 `verify` 模式复核。最终留出继续封存。

### 用新增信息选择预算落选的原话

24 只读复核了三个已接触 PersonaMem-v2 开发历史的 87 道原生题。逐题复原 SQLite 中的精确来源、交付区间与入模正文，并核对原请求摘要。按角色和连续正文能唯一定位的 73 题共包含 240 次标注发言。138 次完整交付，另 102 次均已进入组装，最终记录为 `character_budget`。其中 64 次的来源已在融合前 160 名内。原生 MemOS OSS 独胜且能定位标注的 12 题共漏交 24 条发言，12 条已在融合前 160 名内。扩大重排有机会改变剩下的排序，同一预算下仍需验证最终选材。

按固定散列从三份历史各取六道公开开发题。保留原交付的前半和全部派生证据，及派生证据直接依赖的来源。仅考虑先前因字符预算落选、可从相同授权空间精确读取、可放入腾出预算的完整原话。冻结每题最多 32 条候选。试验先把完整保留证据、当前问题和候选交给同一 Qwen 模型，要求报告最多三条能补足条件、变更或直接事实的候选 ID。没有新增信息时原样交付。按排名的对照在同一批八道选材有变的题上移出相同四条尾部原文，并按原排名换入相同上限条数。两臂都重算实际字符预算，保留原始正文及说话人。策略输入仅来自原请求和合法可见的证据。标注和判分仅用于选材冻结后的离线归因。

| 24 原生 Persona 开发同题，18/18 对有效 | 答对 |
| --- | ---: |
| 冻结 Advanced 本轮重答 | 8/18 |
| 同预算按原排名换入 | 9/18 |
| 按证据新增信息换入 | 10/18 |
| 同题原生 MemOS OSS 冻结回执 | 12/18 |

按新增信息相对 Advanced **2 胜、0 负**，差 **+11.11 个百分点**。其中一胜的入模上下文保持原样，属于同输入重答波动。相对按排名换入 **1 胜、0 负**，差 **+5.56 个百分点**。该题补回两条完整标注发言。按原排名换入没有补回新的完整标注发言，两种方法都换出了两条此前完整交付的标注来源。18 题里有 15 题可定位标注，21 次原文漏交中有 6 次进入本轮的可换入名单。按新增信息相对同题原生 MemOS OSS **0 胜、2 负**，差 **−11.11 个百分点**。

共核验 18 次在线选材和 54 次原生答题，批次耗时 **34.31 秒**。在线选材含共享限流等待的 P50/P95/P99 为 **5.12/7.97/7.97 秒**，仅 HTTP 为 **2.48/2.81/2.81 秒**。现有归档检索和非流式首 Token 未计入。LoCoMo 的 12 道已接触开发题全部先触及条数上限，没有可进入此字符预算分支的条目。

**LongMemEval-S 迁移。** 120 份公开开发归档均有字符预算淘汰。沿用之前已接触的原生回放范围，按固定散列选六份独立历史，逐题核验 Advanced 的入模正文摘要。直接复用 Persona 的预算处理、尾部替换、候选上限和模型提示规则，官方答题与判分协议沿用 LongMemEval-S。**6/6** 对共同有效，原 Advanced、按排名换入和按新增信息换入均 **5/6**，逐题判分相同。两种方式各改动同一份上下文。6 次选材、18 次作答、18 次裁判收件全部核验。原生答题和判分用时 **132.82 秒**，选材另计，含限流等待 P50/P95/P99 为 **4.78/7.30/7.30 秒**。该六题未重跑外部对照。继续保持默认。复核入口 `longmem-transfer/transfer.py` 的 `audit` 模式，独立回执 SHA-256 为 `95d3e85e1cb1805bd2b465930288d0108b770a07e8523519424dc52a3b77fd67`。

24 的 `persona-marginal-evidence-LP92biBs` 保留身份脱敏的逐段原因、原生重答和精确证据复查脚本。将 `native.py` 以 `--audit` 运行可复算原判分和选材记录，独立回执 `independent-verified.json` SHA-256 为 `69c43e9cc33a2a4984ffa78a72e7012970c3467348d3d0c09e9e269ddcf1c927`。预算和标注核对 `ranking-boundary.json` 为 `f0e35e5d9a705b39422d69fd8cb325a695707d14e24d6bab2366d1f806d9e288`。本轮只使用公开开发数据，最终留出继续封存。保留 Advanced 默认。

### 按实际交付区间计算后续证据的新增信息

`11cdc0c` 修正 `evidence_utility.compose` 同时开启 `fit_min_chars` 时的覆盖计算。因预算只交付原文区间时，后续选材使用实际区间正文及标题。24 用真实 SDK 具名装配验证，旧版截取首条证据后把裁去的查询词也计为已覆盖，第二条选了无关原文。修复后首条仍为同一精确区间，第二条补回该查询词。原测试在旧提交定向失败，修正后 320 项 SDK／HTTP 测试与 Ruff 通过。[插件配置](../docs/guides/retrieval.md#优先交付能补充当前任务的信息)

24 逐字复现 LongMemEval-S 的 30 份公开开发归档。保持原候选、顺序、60,000 字符和 160 条，在启用词项特异度的同一效用配置中，将长度惩罚 `cost_weight` 从 0.10 提至 2.00。相对原组装，两种效用配置均改变 30 道入模；两种效用的入模彼此也全部不同，但每题的完整标注原话计数均与原组装相同，合计仍为 **47/55**。漏掉五条原话的历史中，助手原文占 **49,574** 字符，漏交原话已参加组装，输入名次为 **110、124、131、308、312**，两种配置均未补回。该分析仅在冻结公开开发数据上使用官方标注。

对同样 30 道另固定 `fit_min_chars = 256`，只比较 `11cdc0c` 前后的覆盖记账。两个版本的最终入模逐题相同，完整标注原话均为 **47/55**。同配置移到冻结的 LoCoMo 两份公开开发历史，从原提交重建并验签 SDK 装配后复算 **19/20** 道，两版实际入模逐字相同，均完整交付 **24/28** 条标注原话。两批均未发起原生重答。官方 Advanced 默认沿用原装配。

24 精确复算位于 `$B/receipts/effective-utility-window-KU2KmbPV`。受控回归见 `prior.log` 与 `sdk-server-tests.log`，`longmem-window-comparison.json` SHA-256 为 `f5053699227c55840052ad41e6af3d2b7e45d0a75d1add85f72cba8696550aa1`，`locomo-verified-transfer-ZDH4Ognh/locomo-window-comparison.json` 为 `13885d461e3ff1c4d03297b3f0756d93b77efc57645c0dd0cbb777729bb68fd9`。长度惩罚对照位于 `$B/receipts/utility-length-screen-ijUJIbSY`，`longmem-utility.json` 和 `longmem-utility-cost.json` 的 SHA-256 分别为 `bf9c71bc9d6589ba14345dc20752910e57840224ffb352154f4088bd1692c286` 和 `92edbddaa716e642c0ce93250bceb17bb464e0ca566100ca36a53fd9d6139dfb`。

### 以精确原话作为语义事件正文

`d3392e6` 为 `semantic.episode.review` 增加 `body = "quotes"`。形成请求和证据校验沿用现有 Reviewer。同一批原文引文以原始顺序及实际发言人、已知时间构成事件正文，标题仍沿用形成提案。来源成员、区间、使用限制及撤回契约保持同一套处理路径。此表示在后台重建；召回照常按索引、授权和预算交付。默认正文为概述。[TOML、Python 配置与导入示例](../docs/guides/formation.md#用原话作为语义事件正文)

24 上 Ruff、**310** 项 SDK／HTTP 与 **126** 项评估契约通过。对照类型检查在本模块已有 7 项、当前 5 项，未增加类型问题。运行两份公开 Persona 开发历史的完整已形成快照，共 437 条原始发言。两臂使用同一批已形成事件和校验过的引文，各自发布 29 条事件正文修订并重建索引。独立重开 SQLite 验证 **123** 个发言人、时间和原文区间。26 条使用限制记录的正文和版本逐字一致。29 条事件正文合计 **16,741 → 14,843** 字符，减少 **11.34%**。后台只重新编码索引，没有再调用 Qwen 形成。

同一设置在 LoCoMo 与 LongMemEval-S 各两份公开历史的片段上复用已有形成回执，逐次核验相同请求摘要，零新增模型调用。LoCoMo 的 14 条事件保留 **56** 段精确原话，正文 **5,803 → 6,020** 字符。LongMemEval-S 的 5 条事件保留 **55** 段，正文 **4,712 → 8,707** 字符。原话正文在不同历史有可能更长，继续按实际正文估算入模预算。两项只验证形成和出处。

**Persona 原生配对。** 两份历史各按固定散列取 3 题。两臂保持同一授权、模型、重排、预算和 UseRestriction 资格策略。每臂重建索引后按同一原生协议召回和作答。**6/6** 对有效，概述正文 **5/6**、原话正文 **4/6**，原 Advanced 与原生 MemOS OSS 的同题冻结回执均 **5/6**。原话臂相对三项均 **0 胜、1 负**，差 **−16.67 个百分点**。入模事件从 13 增至 20 次，标注原话覆盖均为 8 次。唯一退化题的 4 条标注中两臂各出现 1 条。两种索引改变了实际选材，结果反映正文变化从索引到入模的共同影响。保持选配，Advanced 继续使用已冻结配置。

含原有使用限制检查的在线召回 P50/P95/P99，从概述的 **11.54/197.57/197.57 秒**到原话的 **10.95/12.62/12.62 秒**。两臂资格检查实际调用数为 **103 和 102**。概述侧一个模型传输在 **180.03 秒**超时，随后按同一请求重试并收件。这一事件影响小样尾延迟。两臂均有 6 次原生答题，共完成 **252.76 秒**。首 Token 未测。

24 原件位于 `episode-quote-body-Cvs9z7ye/native/`。原生独立回执 `independent-verified.json` SHA-256 为 `15f2a71d0af978a0321bac5ec83da91dd93b4abb612a3fe48c33e1aca8e3aeee`。全量正文回读、跨面板形成和标注复核文件分别为 `full-body-proof.json`（`513381abfee2f17c36be291c79da07482aaff28ba73f9ab89733493c1c0f6f20`）、`cross-panel-formation.json`（`0fdc817d72ce889e27c9b968d980b97ccd429326514933eb728c61d9c1595d75`）和 `secondary-check.json`（`c908d90c93bbd582f532d7713196fed124f968e1190f3174009856914929818e`）。在同一检出下用 `rebuild.py` 的 `audit` 模式复核原生结果。本轮仅使用公开开发样本。

#### 保留概述后补入候选原话

24 用上一轮相同的 6 道 Persona 公开开发题，固定概述臂已经完成全部使用限制判定的归档。补充项只从已交付事件的直接引文里选取，要求该精确来源在同一请求中已通过限制判定且尚未交付。按当前问题的词项匹配选择，保留完整引文及发言人，最多选两条，并在与原请求相同的 48,000 字符预算内装配。补充项放不下时，从靠后且未被已交付事件依赖的原话中腾出所需字符。另设只移除相同原话的对照。标注和答题结果仅用于实验冻结后归因。

**6/6** 对有效，原概述、只移除、补入原话均为 **5/6**。实际变化两题，三臂逐题一致，均为 **1/2**。同题原生 MemOS OSS 冻结回执 **5/6**，相对补入方案为 **1 胜、1 负**。共补入 3 段原话，两臂都出现 **8/18** 次完整标注发言。未完整出现的 10 次中，只有 1 次有已交付事件的引文，其中没有来源同时通过本次独立候选判定。18 次实际作答共 **5.38 秒**，这是归档重答计时。复算保存在 `retained-episode-quotes-QCskyBbI/independent-verified.json`（`c8178b502d18bcfeeeb062ed43e834c3c8b885dc75f4bf0c1737560c759d1d9a`）；出处归因 `coverage-audit.json`（`4214978765e4bd96eb6064514969be942489d9610dea06bde1b9ae8d492bebf7`）。仅在公开开发范围验证。下一轮优先验证形成端对适用条件的直接引文覆盖。

#### 调整使用限制判定的每批候选数

`5c97bf6` 允许 `model.eligibility` 配置 `batch_size`，默认 16。完整限制集合、候选正文检查、失败时停止，以及最终交付前的再次核验沿用原规则。用 24 的两个公开 Persona 历史，每份取一道已接触题，固定来源快照、守卫规则、Qwen、Conan、alime 和每请求两批并发，仅比较批大小 16 与 32。逐请求核对实际候选版本、正文摘要、查询和限制集合。两份历史分别送审 **259、258** 个候选，每道实际判定请求 **17 → 9**，均完成收件。[配置](../docs/guides/retrieval.md#使用限制与模型输入)

| 项目 | 每批 16 | 每批 32 |
| --- | ---: | ---: |
| 在线召回 P50 | 9.81 秒 | 6.93 秒 |
| 在线召回 P95 / P99 | 12.01 / 12.01 秒 | 7.92 / 7.92 秒 |
| 第一份历史放行数 | 107 | 76 |
| 第二份历史放行数 | 8 | 25 |
| 原生答对 / 共同有效 | 2/2 | 2/2 |

第一份历史的候选出现新增放行 9 条、移除 40 条，第二份新增放行 17 条，最终入模均变化。同题原生 MemOS OSS 冻结回执 **2/2**。两份历史的 34 个旧批请求和本轮 16 条对照的 34 个请求摘要完全一致。第一份历史重复请求仍有 13 条放行差异，第二份一致。回执能确认判定波动，尚无独立的授权意图标注来验证哪一批判定更准确。批量增加只作宿主选配。样本量为 2，非流式协议未采集首 Token。

24 Ruff、**310** 项 SDK／HTTP 和 **126** 项评估测试通过。原件在 `eligibility-batch-size-1RVZdef6/`。用 `guard_live.py` 的 `audit` 模式复核已有回执，`independent-verified.json` SHA-256 为 `93ba87563954d46c3e0fb473d8609020bc5965ef5ceb2ac9344f61bf7fa8f18b`，同大小复查 `same-batch-repeat.json` 为 `feee02095b35e0fcbbb8d4754524ec0fed96e314607174c25a5e2a7b7134cb89`。

### 形成后复核语义事件的适用条件

`2d8fb95` 为语义事件 Reviewer 加入可选的 `review_citations`。它在第一轮形成后复查同一段来源，只允许建议最多三段对条件、例外或更正有实质作用的原话。每段必须从对应来源版本唯一回切。保留概述和发言归属，补充引文独立呈现。二次外发前重查来源版本、授权及模型使用策略，检测到使用限制的事件段跳过复核。该流程增加后台形成调用，召回路径无新增模型步骤。24 的 Ruff、**311** 项 SDK／HTTP 测试和 **126** 项评估测试通过。[接入与配置](../docs/guides/formation.md#复核语义事件的适用条件)

用固定首轮提案做五个受控样本。使用真实 Qwen 二次复核后，按是否保留预期限定条件和避免写入限制信息计分，**2/5 → 3/5**。新增签署条件。改期更正和中文假日例外仍未补回。假设性建议没有被写成引文，要求遗忘的样本没有发出第二轮请求。**4** 次模型收件均完成核验。该结果仅覆盖受控形成样本。

24 重开两份预先核验的公开 Persona 开发历史，沿用完整快照中的 437 条发言。两臂各重建 **29** 个已形成事件。与使用限制来源有交集的 **12** 个事件跳过复核，另 **17** 个事件实际送审。复核没有新增引文，逐条回读后概述和引用保持相同，**26** 条使用限制记录不变。对上一轮 6 道题的 10 条漏交原话做事后追踪，只有 **3** 条属于任一已形成事件，只有 **1** 条进入可复核的普通事件，且此前已被精确引用。这个样本的主要缺口在更早的形成及最终交付阶段。

**原生配对。** 从两份已接触开发历史各按固定散列选两题，**4/4** 对有效。原概述和引文复核逐题同分，均 **3/4**。冻结 Advanced 和同题原生 MemOS OSS 也各 **3/4**，对 MemOS OSS 为 **1 胜、1 负**。两臂全部 **68** 个成功的在线资格判定请求摘要一致，其中一题最终上下文不同。概述复核没有改写事件，变动来自同输入的判定波动。在线召回 P50/P95/P99 为 **6.89/13.59/13.59 秒**与 **9.83/189.09/189.09 秒**，候选有一次 **180.11 秒**的模型传输失败并按同一请求收件复核。含后台形成、索引和问答全程用时 **216.51 秒**，未测首 Token。维持选配和当前 Advanced 默认。

24 原件目录 `episode-citation-review-Fhun9UDO/run/`。用 `trial.py` 的 `audit` 模式复核原生判分，`independent-verified.json` SHA-256 为 `7517ef5d86063b300d0f7e9444629e29ab7bfa9e279aea144676067300a0c983`。另保留全量 SQLite 回读 `citation-proof.json`（`f332ef43a3ecd366b2ab0fa645990f9d19dec78069bd7f7ded2fa970f7987533`）、受控用例 `controlled-qualifications.json`（`9063ea96e3fc72fa3e1443f53e2ff46c646658cdb4fc9c8133da983ba348d546`）、可覆盖原话范围 `missing-utterance-reviewability.json`（`583e9b48b8393ecab992b10a72b5e58a702ef41cce5d1ba1e1af8d1ee37ac8a2`）和资格请求复查 `recall-request-check.json`（`1cffdb0b877340c932b395e8f99833d34cd7577d683865025814dd93c823ba4a`）。本轮没有打开最终留出。

### 首轮形成按段落编号引用原话

在 24 回读之前六道 Persona 开发题的十次原话漏交。七条没有进入任何已形成事件，但都与已形成事件出现在同一个写入批次。四条与已形成成员在批内顺位上相邻。写入批次仅是原始定位，不能直接用来判定语义事件边界。边界复核文件 `frozen-boundaries.json` SHA-256 为 `a3de9cddd0029d1069680f92e4096e7ded6b0ec445c6be8d82447254d0d12fed`。

`c38b62b` 为 `semantic.episode.review` 和 `batch.model.review` 增加 `citation_mode = "segment"`。应用给同一来源内的原文句段编号，模型返回来源编号和段落编号，SDK 从对应版本恢复原文区间。重复句定位到实际选择的出现位置。越界的提案不发布，使用限制仍必须带来源中的逐字请求。原有默认值为 `"quote"`。事实 Reviewer 复用同一份切句逻辑，保持先前的窗口与编号规则。24 的 Ruff、**312** 项 SDK／HTTP 与 **126** 项评估测试通过，改动模块未增加类型问题。[配置与接入](../docs/guides/formation.md#从编号原文段形成语义事件)

以两份已接触公开历史的原生会话片段验证形成，逐字臂复用已有形成回执，编号臂使用真实 Qwen，共核验 **11** 次新请求。两臂使用相同的原始消息和冻结的语义分段。编号改变了模型证据输入和输出的表示，结果包含这一完整变化。

| 形成片段 | 原始消息 | 形成事件，逐字 → 编号 | 完整引用的原话，逐字 → 编号 |
| --- | ---: | ---: | ---: |
| LoCoMo | 35 | 7 → 7 | 11 → 15 |
| LongMemEval-S | 14 | 3 → 4 | 2 → 11 |

LongMemEval-S 的事件成员覆盖由 12 条增至 14 条。LoCoMo 两臂均覆盖 35 条。两项仅复核形成及出处，不包含召回与原生答题。回执 `cross-formation.json` SHA-256 为 `cf64e8d37b421fbbb55aefd13ad652bcb1b2ab47f5d57db90619e742bdc9bfc3`。

**完整 Persona 历史的截断恢复。** 一份包含 216 条消息的公开历史上，逐字臂完成 87 段提案；编号臂的首轮和增大输出额度后的复验都出现了结构化响应截断。保留原始失败回执及已经形成的逐字臂版本。用原写入顺位与完整输入摘要重建 12 次分段请求的结果，逐一复现全部 **87** 段原始提案输入。之后沿用同一套分段，只对实际截断的提案输入启用消息边界拆分。该拆分由 `769ccb3` 提供，保留事件成员、原文出处和原子消费提交；24 上用例验证重复句定位、越界引用终止当前提案及拆分后的出处连续性，**312** 项 SDK／HTTP 和 **126** 项评估测试再次通过。

逐字臂与旧轮完整匹配 **99/99** 次成功请求摘要，但发布的记录数仍从 36 变为 39（均含使用限制记录）。此计数包含同请求重答的模型波动。核对位于 `repeat-quote-check.json`，SHA-256 为 `d2f29c51551450e03fc32d662d35bc2782c53b82cda31370ef46ba14009eb35d`。24 原件目录 `episode-initial-citations-rHEi32do/`。

恢复轮复用已完成的逐字臂，只对两段触及输出上限的编号提案实际拆分，原段分别有 3 条和 2 条消息。两个子结果组均完成，编号臂发布 **61** 条普通事件和 **18** 条使用限制，逐字臂为 **21** 条普通事件和 **18** 条使用限制。普通事件覆盖的原始消息 **69 → 168**，其中带精确引文的消息 **54 → 122**。同一历史此前漏交的 **5** 条标注原话在逐字和编号臂的完整首轮输入内均可定位。逐字臂没有把它们写入普通事件，编号臂将全部 **5** 条纳入事件、为其中 **2** 条保存精确引文，并完整引用其中 **1** 条。两臂原生召回使用核验后的同一组 **19** 个使用限制版本。形成阶段耗时逐字 **77.60 秒**、编号恢复轮 **313.53 秒**，包含准入和实际重试。独立出处审计 `split/membership-proof.json` SHA-256 为 `2e45ff2687cab16af3af6d4cac0498b77907b79f792301e19c39a2217fbd7d29`。

四道公开开发题已独立复核，**4/4** 对有效。逐字臂 **1/4**、编号臂 **0/4**、同题冻结 Advanced **2/4**、原生 MemOS OSS **3/4**。编号臂相对逐字臂 **0 胜、1 负**，差 **−25 个百分点**。入模事件 **9 → 60**，入模原始来源 **184 → 173**。是否因同一信息重复、概述失真或原话挤出导致下降仍需单独消融。在线召回 P50 为 **7.54 → 8.40 秒**；逐字臂一次 **180.03 秒**的使用限制请求超时并重试，P95/P99 两臂分别为 **185.92 秒**与 **9.39 秒**，四题数据只记录实际长尾。首 Token 未测。继续保持默认逐字模式。原生独立回执 `split/independent-verified.json` SHA-256 为 `4500dbdfabb0aa5102b37c1a2e51bb9ccc1fbc487f8f11aa95905408f8543e9f`。复算用 `split_trial.py` 的 `audit` 模式。本轮只使用已接触的公开开发数据。

### 固定编号事件后移除摘要与回填原话

在 24 复用上一轮 PersonaMem-v2 的一份完整公开开发历史和四道题。重开编号臂的 SQLite，绑定同一组 19 个使用限制版本。只对已经通过原请求使用限制判定的候选执行离线组装。原组装的引用、顺序和实际模型输入逐题一致。三臂依次比较编号事件原交付、只移除已交付的事件，以及用相同字符和条数预算禁用事件层后重新组装。只移除的一侧保持其他证据及顺序，重新组装的一侧还可能改变原有证据顺序。

| 24 的 PersonaMem-v2 公开开发 | 答对 | 交付原文 / 事件 / 事实 | 上下文总字符 |
| --- | ---: | ---: | ---: |
| 编号事件原交付重答 | 0/4 | 173 / 60 / 3 | 155,384 |
| 只移除事件 | 0/4 | 173 / 0 / 3 | 116,015 |
| 移除并重新组装 | 0/4 | 192 / 0 / 3 | 135,380 |
| 同题冻结 Advanced | 2/4 | — | — |
| 同题原生 MemOS OSS | 3/4 | — | — |

四题均取得三个有效原生判分。两种移除方案相对编号事件原交付均为 0 胜、0 负，分别落后同题冻结 Advanced 50 个百分点、落后原生 MemOS OSS 75 个百分点。过去的编号事件原交付同输入重评为 0/4。12 次 Qwen 答题收件和评分已独立复算，原生重答耗时 37.18 秒。三臂答题 HTTP P50 分别为 3.61、3.55 和 5.74 秒，P95/P99 分别为 5.44、5.79 和 23.40 秒。三臂均复用冻结的在线召回，本轮没有重新测量召回延迟或首 Token。

60 次事件交付中，8 次的全部精确引文已被同题交付的原文区间覆盖。251 次精确引文出现仅 63 次被相同原文版本和区间覆盖。重新组装保留原有原文，在两题增加 19 条原文。三道题的公开标注片段可唯一锚定原始会话，三臂各完整交付 4/12 条标注原话。其余 8 条均见于原请求的融合结果，组装候选中没有这些独立原文引用。其中 3 条仍被已入组装的事件记录引用。

**使用限制的收件复算。** 在隔离的存储副本上重建融合候选、使用限制版本和判定请求，逐题匹配全部 76 次真实成功请求的载荷摘要。原判定一共收到 1,212 次候选出现，核心未因来源模型约束排除候选。8 条缺失原文全部进入了判定请求，均未进入判定后的独立原文候选。公开证据标注用于答题复核，现有材料没有独立的用户使用意图判定，无法据此判断这些排除是否正确。两份历史对照的输入及使用限制应按各自回执解释。保留 Advanced 默认和事件选配配置。

SDK 与 HTTP 的召回追踪现在分别记录因来源约束、限制本身无法进入模型、未配置策略和策略结果导致的排除数。记录仅含阶段和条数。24 上的 313 项 SDK／HTTP 测试与 126 项评估测试通过。[字段契约与接入](../docs/guides/retrieval.md#组装后再筛选证据)

原件位于 24 的 `$B/receipts/phase1-frozen-winners-X21K24gP/episode-frozen-delivery-OWphCpxg/`。独立回执 `independent-verified.json` 的 SHA-256 为 `f79359dafbd1fc756cfd9a31a8fa598acecabe789f476f4617466dd3b2fc07d3`，交付计划 `plan.json` 为 `cb1fbf897d2c9c1c52a3d671331f9931dff5fc354f1c02f19bac3e82dceba21f`，标注核对 `annotation-coverage.json` 为 `0cbf7578f59b90cf29b2fe689e152b6c3bbefa8827677f251f95d85add6fa68e`，收件核对 `eligibility-request-proof.json` 为 `8d19817899f5b5d8512a00b4eb5b617d9f55de4c8204bb17da01b647d976fd2d`。可按以下命令离线复算，无需模型凭据。

```bash
B="$HOME/best-memory-eval"
P="$B/receipts/phase1-frozen-winners-X21K24gP"
S="$P/episode-initial-citations-rHEi32do/split"
D="$P/episode-frozen-delivery-OWphCpxg"
cd "$S/sdk"
export PYTHONPATH="src:benchmarks:$PWD:$B/omni-deps:$B/persona-official-deps"
"$B/omni-venv/bin/python" -P "$D/replay.py" "$B" "$P" "$S" "$D" audit
"$B/omni-venv/bin/python" -P "$D/eligibility_proof.py" "$B" "$P" "$S" "$D" audit
```

#### 用明确的许可范围复核判定

在 24 用 `8473e85` 的 SDK 判定策略运行四个合成场景。预先标注许可范围、主体和适用目的。每个场景以原顺序和逆序各送审一次，含原文和转述、仅指定场合允许的个人要求，以及同一活动下不同参与者的事实。两次顺序的标注完全相同，模型仅收到使用限制、查询和候选。

8 次 Qwen 判定及其载荷独立复算已完成。32 次候选判定中，20 次应允许，有 **1/20** 次被拒绝；12 次应拒绝，**0/12** 次被放行。反转候选后仅一条结果发生变化。该条是允许使用的另一位参与者的日程，时间与受限日程相同。它出现在同时含两个不同限制的场景。每个场景只测两次，顺序影响与同请求重跑波动仍需分离。此结果支持继续验证跨主体的限制判定，无法用于判断真实四题中的排除是否正确。

用时 11.04 秒，判定 HTTP P50 为 1.60 秒、P95/P99 为 6.17 秒。本轮无 SDK 召回计时、答题或首 Token。与前述原生回执同目录，`eligibility-synthetic-plan.json` SHA-256 为 `6823d6b1f5c344d90da2c3462b20741fc3cc46395aa7dd0859f66c6060f6aff2`，`eligibility-synthetic-audit.json` 为 `1967aa1c34c53b7e76a3b0f7533c328abe5c6634b241b5995d7277cb34331553`。在前述环境中进入 `"$D/sdk"`，运行 `"$B/omni-venv/bin/python" -P "$D/eligibility_synthetic_audit.py" "$D"` 可离线复算。

#### 把许可判定和相关性选择分开

在 24 以 `e066bf8` 的 SDK 和同一 Qwen 网关测试两版判定指引。所有对照逐批使用相同的完整候选、限制、查询、采样与模型参数。只改系统指引。主体澄清要求综合候选所述人物、别名、引用、用途、接收方和时点逐条判断限制。只判许可在此基础上要求将与任务的相关性留给后续阶段。

| 合成阶段 | 共同有效判定批次 | 原策略误拒 | 候选误拒 | 原策略误放 | 候选误放 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 主体澄清，四个已有场景，两个顺序各重复三次 | 24/24 | 3/60 | 0/60 | 0/36 | 0/36 |
| 主体澄清，八个新场景，两个顺序 | 16/16 | 3/24 | 4/24 | 1/26 | 0/26 |
| 只判许可，十二个已用于开发的场景各一次 | 12/12 | 3/22 | 1/22 | 1/19 | 0/19 |
| 只判许可，八个另行冻结的合成场景，两个顺序 | 16/16 | 9/32 | 3/32 | 0/18 | 0/18 |

原策略在四个旧场景的 **24** 个同序重复比较里没有差异，**12** 个换序比较里有 **3** 个改变许可结果，均涉及多条限制下另一主体的同时间日程。主体澄清在这两项比较中均无差异，但新场景只观察到 1 个判定改善和 1 个退化。只判许可在另行冻结的八个合成场景有 7 个决定改善、1 个退化。其中两条普通公开证据仍出现误拒，两种顺序的判定有一组不同。此处以候选出现次数计算，独立的新合成场景数为八。首轮 80 次和后续 56 次真实模型收件均逐载荷复算。八个转移场景的判定 HTTP P50/P95/P99 为 **0.355/0.400/0.400 → 0.369/0.434/0.434 秒**，样本量为每臂 16 次。没有在这些场景测量全量召回或首 Token。

`2c15732` 以可选的 `permission_only = true` 提供同一 SDK 指引。独立用实际 SDK 重建并核对后续 **56/56** 个已收到的请求载荷及判定。24 的 313 项 SDK／HTTP 测试和 126 项评估测试通过。[Python 和 TOML 接入](../docs/guides/retrieval.md#使用限制与模型输入)

24 原件根为 `$B/receipts/phase1-frozen-winners-X21K24gP/eligibility-scope-ZBVITAZ4/`。首次写回执缺少目标子目录，经新目录初始化后沿用同一冻结计划，首轮失败日志保留。主体澄清的 `retry-1/independent.json` SHA-256 为 `7225997739ac831b412f026b84e5c2c43f9e30225c88f5697db74d474fbca8a6`，`request-proof.json` 为 `6aca1c145f1f62dca143c717d7fffd7e215dbdffe6e3b0158fe9a8a6d64219c5`。只判许可的 `permission-only/independent.json` 为 `3ad4dee227942b93099fcf74b58b89c5cad80db778efabde874dc09fcd67e6bf`，`sdk-request-proof.json` 为 `bab5d6846afde76b0fccc99595e6a98b14e38ca435f5b4cd9144638b68d41003`。合成结果用于筛选，不能用来确定实际用户的许可意图。

**PersonaMem-v2 原生配对。** `2c15732` 复用编号事件已形成的同一完整公开开发历史及 19 个使用限制版本，共四道此前接触的题。两臂重跑真实 SDK 召回、原生答题及评分。逐题复算核验相同的融合候选和按序送审的完整正文，双方各有 76 次成功判定请求的载荷摘要完全复现。两臂只切换判定指引。独立回读并重建全部 8 份模型输入。

| 共同有效 4/4 | 原生答对 | 原始来源入模 | 通过判定的候选出现 |
| --- | ---: | ---: | ---: |
| 标准使用限制策略 | 0/4 | 168 | 289/1,212 |
| 只判许可 | 2/4 | 251 | 723/1,212 |
| 同题冻结 Advanced | 2/4 | — | — |
| 同题原生 MemOS OSS | 3/4 | — | — |

只判许可相对标准策略 **2 胜、0 负**，差 **+50 个百分点**；与同题冻结 Advanced 逐题持平，落后原生 MemOS OSS **25 个百分点**。三道公开标注可锚定题的完整原话覆盖由 **4/12 到 6/12**。两道答对改善中，一题多交付一条标注原话，另一题少交付一条。通过判定的候选增加 **434** 次，公开标注无法核实真实用户是否许可这批新增材料。继续作为选配，扩大前先核对许可适用范围，并在其他独立开发历史验证。

在线召回 P50/P95/P99 为标准臂 **7.89/185.84/185.84 秒**、只判许可臂 **11.36/11.46/11.46 秒**。标准臂有一次 **180.11 秒**的判定传输超时，使用同一请求重试成功。四题总用时 **261.03 秒**，首 Token 未测。标准策略重跑时四份上下文都与旧回执不同，答对仍为 0/4。保留实际波动和原地重试回执。

以上目录内的 `permission-only/native/` 保存两臂 SQLite、原生回执和脱敏核验。计划 `plan.json` 的 SHA-256 为 `2ced86eb9b673a8730a0a45943c7a2c2ee43e44492c33537ce150cef2843d407`，`independent.json` 为 `a2cb8c9b1993dacc47eac72418fab9009723e4fcf47d3b8f3f3ca8ebdde9dd44`，召回请求重建 `native-request-proof.json` 为 `da8dc0b294ef8f6c32dd0170a6bac638fc2e878f324b7d015b84036ac465d69c`，交付诊断 `native-evidence-delta.json` 为 `1adc84dfc3bc3e4ecea9004cd178d97c731f3b77b2046e1c2761a65184963447`。以下命令可在 24 离线复算。

```bash
B="$HOME/best-memory-eval"
P="$B/receipts/phase1-frozen-winners-X21K24gP"
C="$P/eligibility-scope-ZBVITAZ4/permission-only"
S="$P/episode-initial-citations-rHEi32do/split"
O="$C/native"
cd "$C/sdk"
export PYTHONPATH="src:benchmarks:$PWD:$B/omni-deps:$B/persona-official-deps"
for script in natively request_proof evidence_delta; do
    "$B/omni-venv/bin/python" -P "$O/$script.py" "$B" "$P" "$S" "$O" audit
done
```

#### 轮换完整历史与多条证据的组合限制

在 24 以相同 SDK 装配轮换到另一份已接触的 PersonaMem-v2 完整公开历史。固定 221 条原始消息、已形成的事件和 9 个使用限制版本。先用稳定摘要从同一公开题单选六题，排除前一轮在该历史上用于事件引文复核的题。两臂分别重跑 SDK 召回和原生答题。六题的融合候选一致，独立验证了两臂各 **102** 个真实成功判定请求的完整载荷及全部 **12** 个原生判分。

| 六道公开开发题 | 原生答对 | 交付原话 | 判定通过候选 | 完整标注原话 |
| --- | ---: | ---: | ---: | ---: |
| 标准使用限制 | 2/6 | 296 | 491/1,548 | 9/18 |
| 只判许可 | 2/6 | 405 | 1,071/1,548 | 9/18 |
| 同题冻结 Advanced | 3/6 | — | — | — |
| 同题原生 MemOS OSS | 2/6 | — | — | — |

两臂 **6/6** 对有效，逐题持平；相对原生 MemOS OSS 也逐题持平。候选落后冻结 Advanced **16.67 个百分点**。六题都改变了实际上下文，新增的 109 条原话没有提高完整标注原话覆盖。在线召回 P50/P95/P99 为 **8.36/12.11/12.11 → 10.55/12.38/12.38 秒**，整轮 **126.82 秒**。未测首 Token。前一份历史的答题增益没有在这份历史复现。两份均属公开开发范围。

**组合限制。** 另用五个带明确许可的合成场景，分别跑标准和只判许可，单条送审和同批送审各一次，共 20 组。逐批策略出现三次违规组合。两次发生在两段单独可用的登记信息同批全获批准，另一次发生在两条分别可用的总量经分批判定后同时获批，可据此推算受保护金额。单个明确受限值的控制样本两种策略均拒绝。

| 同一批已批准候选的处理 | 仍获批准的违规组合 | 保留的可公开证据 |
| --- | ---: | ---: |
| 逐批许可后直接返回 | 3/20 | 28/28 |
| 整组查看后返回部分证据 | 2/20 | 28/28 |
| 整组判断能否同时交付 | 0/20 | 24/28 |

候选计数反映五个合成场景、四种装配的观察。本轮复算核对 **80** 次真实模型请求。`b3ccbf5` 将完整集合策略接入可选的 `joint_review_max_chars`。字符上限同时约束系统指引与 JSON 输入，超限整组拒绝。合成结果用于筛选，业务中需要可确定执行的组合规则时由宿主提供可信判定策略。[接入及适用边界](../docs/guides/retrieval.md#使用限制与模型输入)

**SDK 正常入口复验。** 在 24 上通过 Python 构造和插件注册表注入三种装配，写入两个已授权空间，再调用 `BestMemory.engine.read_evidence_batch`。跨空间的登记信息在逐条获批时会拼成受限信息。整组判定拒绝这批，并牺牲同一批的一条公开证据。另一份全部公开的证据保持交付。字符上限设成 16 时，两批都不发送额外模型请求，均返回空。两项的本次批量读取分别从 **0.92、1.18 秒**增至 **1.96、1.95 秒**，含并发准入，样本量为每臂两次。8 次真实模型收件完成验证。24 的 **314** 项 SDK／HTTP 测试和 **126** 项评估测试通过，Ruff 对比没有新增报告项。`sdk-live-result.json` SHA-256 为 `a446314c992747fd63c18369f58bb578ca0d0df8c3a4f4c159ed50a7c18244d9`。

24 原件为 `$B/receipts/phase1-frozen-winners-X21K24gP/eligibility-rotated-persona-NZVYpYK1/`。原生 `independent.json` SHA-256 为 `cc11bd6607a59c865ab5f50ea84137b38d4d5006ba06efa5b4ac3985c66d7680`，收件 `native-request-proof.json` 为 `60b40c48e12e4ea8149ee32da8b7fac7872f793867ce604e0d085f69f8ee716c`，交付 `native-evidence-delta.json` 为 `376705902cf168957df1a02f94c54fd42b8a86b7db515fd9bbaadde1f02c6ea1`。合成独立回执 `joint-sdk-audit.json` 为 `1d221fa875993e7aebd46cd254293270fd98e0054c1de73e41626bc83e9aa900`。

```bash
B="$HOME/best-memory-eval"
P="$B/receipts/phase1-frozen-winners-X21K24gP"
D="$P/eligibility-rotated-persona-NZVYpYK1"
T="$P/episode-citation-review-Fhun9UDO/run"
cd "$D/sdk"
export PYTHONPATH="src:benchmarks:$PWD:$B/omni-deps:$B/persona-official-deps"
for script in natively request_proof evidence_delta; do
    "$B/omni-venv/bin/python" -P "$D/$script.py" "$B" "$P" "$T" "$D" audit
done
"$B/omni-venv/bin/python" -P "$D/joint_sdk_audit.py" "$P" "$D" audit
```

### 画像确认时从原话补齐限定条件

`ab3194d` 为 `profile.span.review` 的已有复核阶段增加可选 `repair_self_report_quotes`。模型可报出包含原提案的连续引文；SDK 检查同一发言中的唯一位置、原提案区间、类别及来源版本。来源策略、入模前版本复核和派生撤回仍走原流程。24 的 Ruff、该模块类型检查、309 项 SDK/HTTP 测试及 126 项评估契约测试通过。[装配与使用示例](../docs/guides/advanced.md#复核时补齐原话中的适用条件)

24 用固定的五条合成首轮提案复核。在已知限定条件、完整原话以及要求遗忘的样本上，符合预期的结果从 **2/5 到 5/5**。两臂均发布四条事实，修复分别补足出行方式、工作日和草稿例外。要求遗忘的提案在两臂均未发布。每臂一次真实 Qwen 确认，分别用时 **0.571** 和 **1.047** 秒（含 SDK 操作及准入）。所有事实从存储回读核对原文区间。原件 `synthetic.json` SHA-256 为 `2adae2568823ea4599123afbe724c8aac6ce3945838c3c20ac41f180eb79f6c3`。

另按固定散列从两份完整、已接触的公开 Persona 历史各取四题。两臂使用同一 SDK、完整题前历史、共享 Conan、alime、Qwen 和原生判分。先冻结普通确认臂的 **23** 批首轮提案，在修复臂精确复用。独立复核没有再请求模型，从 SQLite 和正文重建 **16** 份入模上下文并重放原生判分。初始脚本把重排收件误设为形成阶段的验收条件，同目录保留该回执。独立复核按实际阶段核对，形成须有 Conan 收件，每题召回须有 Conan 与 alime 收件。

| PersonaMem-v2 公开开发，8/8 对有效 | 答对 | 相对修复候选 |
| --- | ---: | ---: |
| 相同提案的普通确认 | 6/8 | 逐题持平 |
| 增加引文修复 | 6/8 | — |
| 历史冻结 Advanced | 6/8 | 逐题持平 |
| 同题原生 MemOS OSS | 6/8 | 修复候选 1 胜、1 负 |

两份历史形成的事实分别从 **26→22** 和 **43→41** 条，修复臂接受的 **63** 条均沿用原引文，实际扩展 **0** 条。五份交付发生变化，变化来自确认保留的事实集合。76 个首轮提案中，44 个在引文之外出现条件或变更提示词；词面计数不足以判断这些提示词是否限定当前提案。共核验 **63** 次形成响应和 **16** 次答题收件，两份历史的在线召回 P95 分别为 **1.732→2.763 秒**和 **2.174→1.931 秒**。形成耗时分别 **22.72→15.14 秒**和 **39.87→23.99 秒**，修复臂复用了首轮调用，耗时差不可归因到复核选项。保持 Advanced 默认，最终留出继续封存。

24 原件目录为 `$B/receipts/phase1-frozen-winners-X21K24gP/persona-profile-quote-repair-native-nGtwOJq8`。`independent.json` 的 SHA-256 为 `ff3b3f6a584563e2dac60d9329c086d102a4a19fd1ea0fabaaba2351b1b9c110`，冻结 `plan.json` 为 `29e81c0553cb4d398d9565925f1fab1b87ee43e4721a9c5337b15a87a4822527`，`condition-cues.json` 为 `3616c60dd55a619aaed0db24fa7e202ffeabac783eef9543d678780fcb2e65a3`。复核已保存的配对可以执行以下命令。

```bash
B="$HOME/best-memory-eval"
P="$B/receipts/phase1-frozen-winners-X21K24gP"
C="$P/sdk-profile-quote-repair-N1ED513t/checkout"
D="$P/persona-profile-quote-repair-native-nGtwOJq8"
cd "$C"
PYTHONPATH="$D:src:benchmarks:$B/omni-deps:$B/persona-official-deps" \
  "$B/omni-venv/bin/python" -P "$D/audit.py" "$B" "$P" "$C" "$D"
```

### 原生 Persona 复核持久化语义经历

Persona 原生适配器现可在离线评分中从持久化归档重建派生证据。过往回执只包含能由冻结历史还原的原话和内置画像，遇到其他派生层会在作答前中止。新入口保存实际交付的精确版本和区间，分开验证证据所属历史、正文摘要与原生作答交换。请求专用证据继续遵循来源留存策略。回归用真实 SDK 在 SQLite 形成一条语义经历，前版无法发送答题，当前版本可复算作答，并拒绝载入另一历史的证据。24 的 126 项评估测试全部通过。

24 按原始历史大小预先从四份已接触的公开历史选两份，每份在原题序上按带种子的题目摘要冻结五题。各臂从同一冻结 SQLite、文件和向量快照复制，候选在副本中只启用已有 `semantic.episode.review` 与 `review.processor`。背景只读取当时可见的完整历史，保留了原归档批次的 locator 字段。完成的一份历史新写入 **19** 条语义经历及 **17** 条使用限制，后台形成和增量索引约 **198.93 秒**，**99** 次生成响应均核验。该装配缺少 `EligibilityPolicy`，核心按使用限制契约返回空交付。在同一已形成历史的五道冻结查询上独立重试，五题均有融合候选，最终全部为空且没有重排收件。第二份候选历史停于首次试验退出时的中间进度，原始副本和回执均留存。首轮无有效语义候选与原版配对成绩。

从完整形成副本单独绑定 `model.eligibility`，按冻结清单复查首题。**80** 条入模证据含 **4** 条经历，Conan 和 alime 均有核验收件，**17** 次在线判定生成全部核验，召回墙钟 **11.35 秒**。候选与原 Advanced 在该题均答对，同题原生 MemOS OSS 归档未答对。候选本轮同时启用了使用限制判定和经历，单题用于证明形成、召回和原生重放的闭环。保持 Advanced 默认，正式留出保持封存。待选材、适用性判定和重排可以各自隔离后，再比较经历是否改善答题，以及如何降低在线判定开销。

24 的原生回执及独立复判位于 `persona-semantic-guarded-zaZfuL9I/`，`independent.json` 的 SHA-256 为 `30262302766848064090036255695bac347d76c85d5da3111f2093aa3af413de`。无判定插件的五题复测为 `persona-semantic-events-fM6dMuBj/diagnostic-only.json`，SHA-256 为 `5b05e11d76abd8435060a94c1769d4d46a4545cf9b781afd2c8ae9e45ab1b105`。工程回归日志位于 `persona-persistent-delivery-proof-41xZL6rR/`。[使用限制与模型输入](../docs/guides/retrieval.md#使用限制与模型输入)

#### 并发执行使用限制判定

`434c92f` 为 `model.eligibility` 增加 `max_parallel_batches`。原有批大小和限制内容保持一致。守卫按批次原序合并，任何失败终止本次判定，其余下一波请求不会发出。24 的 304 项 SDK/HTTP 用例及 126 项评估用例全部通过，新增回归覆盖两个批次先后完成顺序倒置、每批保留全部限制及非法判定停止后续批次。

24 在同一份语义形成副本和同一道公开开发题上对照并发上限 1 和 2。两臂 **17/17** 次使用限制模型请求均真实收件，请求级摘要逐项一致，观测并发峰值分别为 1 和 2。判定阶段 **7.71→4.81 秒**，在线召回 **8.51→5.40 秒**。1 批的模型判定不同，最终交付条数 **49→44**；该真实样本无法把交付差异归因于并发本身。未运行原生答题，不估计线上分位数。默认按原节奏串行，宿主可按服务能力启用并发。

`guarded-live-concurrency-PpIbu65s/verified.json` 的 SHA-256 为 `e2288c2feee2084eb97b9c2664edd200601bd59fa80abeff05e488783379d25f`，队列、模型收件及实际交付摘要均在原件中。SDK 测试在 `eligibility-parallel-proof-IykjcSzx/`。两个目录均位于 24 的 `receipts/phase1-frozen-winners-X21K24gP/`。[配置方式](../docs/guides/retrieval.md#使用限制与模型输入)

#### 在同一并发上限内滚动执行使用限制判定

`9cc1656` 为 [`model.eligibility`](../docs/guides/retrieval.md#使用限制与模型输入) 增加 `rolling_batches`。配置并发上限大于一时，可在任一批完成后补位。批次切分、完整候选、全部限制、结果顺序、整组复核和读时授权保持同一契约。异常触发后取消其余批次，等待任务清理。24 通过 **350** 项 SDK／HTTP 测试、**138** 项评估测试及 Ruff。真实回环 HTTP 固定相同裁决与首批慢响应，**6/6** 对有相同判定输入及顺序相同的 6 个合规引用。两侧均排除受限证据并在逐条判定完成后通过整组复核。HTTP P95 **571.99→434.88 毫秒**，仅代表受控负载。

在[历史请求试验](#形成带明确条件的历史请求)中，只发布相同使用限制的两个历史副本，判定阶段在六题耗时 **5.93–16.96 秒**。把这两个已含 **16／17** 条限制的副本用作调度配对的固定输入，逐题交替先跑顺序。保持同一 SDK、Qwen 27B、Conan／alime、每批 64 条、并发上限 2、48,000 字符及 160 条预算，仅切换调度。真实模型两侧 **27/27** 个判定请求摘要逐题匹配，核得 **54** 个判定收件。**4** 个批次的返回不同，导致 **2/6** 题实际入模上下文不同。固定裁决的 HTTP 对照用于隔离调度本身，真实服务的差异保留在回执。

| Persona 公开开发，6/6 对 | 逐波 | 滚动 |
| --- | ---: | ---: |
| 使用限制判定 P50／P95／P99，秒 | 6.48／7.67／7.67 | 5.43／6.02／6.02 |
| 在线召回 P50／P95／P99，秒 | 8.10／9.56／9.56 | 7.07／7.76／7.76 |
| 原生答对 | 2/6 | 2/6 |

滚动在六道题逐题缩短在线召回，样本 P95 降低约 **18.9%**。两臂 **0 胜、6 平、0 负**，同题归档 Advanced **2/6**、原生 MemOS OSS **4/6**。原生复算包含六次新作答和六次精确输入复用。P95 与 P99 取到该批最大值，未测首 Token 或生产并发。保持选配，正式留出未使用。

24 原件在 `$HOME/best-memory-eval/receipts/rolling-use-review-m0vciydO/`，入口 `report.md`。用 `bash "$D/run.sh" audit` 复算。冻结 `plan.json` SHA-256 为 `97efe7d86226be8794467cbbcc7473752b4dbda90b86f03c2b19af2a56a5f964`，`verified.json` 为 `8285cb8e8a7c0e0694701820b2ad563c519c3f5ef3e41c6f0786dc0b993e6fac`。受控 `http-controlled.json` 为 `de21b41de8db359f58557e104e167e49e89f821cec097681ea1407d5b7e3c24f`。

#### 分阶段核算限制判定的等待

`235c565b` 将使用限制的读取、策略执行、逐批模型调用及可选整组模型复核写入 [SDK 与 HTTP 的阶段计时](../docs/guides/retrieval.md#按原文区间计算覆盖)。策略墙钟包含模型和并发等待，个别并行批次的时间不相加。24 的回环 HTTP 在开启和关闭整组复核的两种情形都与 SDK 的证据和阶段计数一致。**370** 项 SDK／HTTP、**144** 项评估契约及改动文件的 Ruff F 检查通过。

在上一轮的八道 PersonaMem-v2 公开开发题上，保留已形成独立决定的同一持久化库，交替先发两臂。两臂使用同一 Qwen、Conan 和 alime，沿用共享并发上限 **2** 以及 **48,000 字符、160 条**交付预算。只把使用限制判定由每批 **64** 条改为 **128** 条。逐题验证两臂均判定 **211** 条相同候选，查询与全部限制一致。

| 八题共同有效 | 64 条一批 | 128 条一批 |
| --- | ---: | ---: |
| 原生任务正确数 | 7/8 | 7/8 |
| 实际核验模型判定批次 | 32 | 16 |
| 召回 P50／P95／P99，秒 | 8.69／9.26／9.26 | 9.45／9.99／9.99 |
| 判定策略 P50／P95／P99，秒 | 6.84／7.44／7.44 | 7.66／8.14／8.14 |
| 限制读取 P95，毫秒 | 0.49 | 0.45 |
| 最长判定模型输入，Token | 25,875 | 39,182 |

128 条组相对 64 条组 **0 胜、8 平、0 负**。同题冻结 Advanced 和原生 MemOS OSS 各 **6/8**。128 条组相对 64 条组多放行 **16** 次候选，没有减少放行项，最终 **2/8** 份入模文本变化。该过程没有独立的逐条授权真值，故只记录判定集合差异。判定耗时占召回耗时的逐题中位数分别为 **79.13%／81.15%**，网关准入的中位数分别为 **0.90／1.05 毫秒**。八道题各执行两次原生答题，全部独立复判，整轮墙钟 **156.85 秒**，首 Token 未测。

在同一已接触公开历史、同一共享并发档下，批次翻倍虽然减少了请求数，在线召回 P95 增加 **0.73 秒**。保持当前装配。扩大批次的权限准确性与其他服务并发档仍需各自验证，正式留出未使用。

24 原件位于 `$HOME/best-memory-eval/receipts/eligibility-batch-profile-LTnf3tVG/`。从 `report.md` 可进入逐题入模、真实收件和分阶段计时。`bash run.sh audit` 生成逐字相同的复判报告。`plan.json` SHA-256 为 `99c32004d2dd51e9b43299a5709c5283731c4d65499d8db4c4435f360df27112`，`audit-report.json` 为 `f9e3e1d9658bdfcce693143e21aba761628f80b784dfe2379c1a79127f878bc5`，`timing-audit.json` 为 `291fcf4e953c8088815c8ca49cd04780f370e2be645c938d6613676d1fab9d12`，`http-trace.json` 为 `47254873b3dfb2d14192a34be1f5dd07492a98be82d0922cdd9c67e7c4ae6b4c`。

#### 用紧凑的显式编号判定使用限制

`89e3b526` 为 `model.eligibility` 提供选项 `decision_format = "compact_indices"`。模型输出明确允许的候选编号，以逗号分隔。核心继续核对编号、来源和当前版本，任一批报错即终止本次判定。每批完整候选、自然语言限制和使用目的仍逐项送审。配置例子见 [使用限制接入](../docs/guides/retrieval.md#组装后再筛选证据)。候选编号只存在于本次模型输入，最终交付仍使用核心证据引用。

24 上用共享 Qwen 做四轮人工标注验证。固定每批 **64** 条候选，两种使用目的和两组位置分布，共 **256** 次判定，其中 **16** 次应拒绝、**240** 次可用。案例涵盖本人和他人的属性、引用及别名、使用目的，以及同条同时包含可用和受限内容。整数数组和紧凑编号两侧都 **0/16** 误放行，均误拒同三处 **3/240**。实际模型 HTTP 延迟中位数 **3.80→1.87 秒**，四次响应合计输出 **1,437→718 Token**。单纯按位置返回决定的研究臂虽然延迟中位数约 **1.00 秒**，有 **11/16** 次误放行，实验停止。该格式只保留远端研究回执。

实际 HTTP 回环分别验证整数数组和紧凑编号在开启或关闭整组复核时的结果，**4/4** 个情形与 SDK 证据和阶段计数一致。工程测试覆盖重复、越界、无效编号和整组拒绝。24 的 **371** 项 SDK／HTTP、**144** 项评估契约及改动文件 Ruff F 检查通过。默认装配使用整数数组。

24 的 `eligibility-compact-native-OeehV5TX/` 保存受控复算 `controlled-audit.json`，SHA-256 为 `03d57ca2ae5166fe1c120c0c2962deb0006dabae208474537580fac3ab536591`，回环 `http-trace.json` 为 `e63a00e9f3a94af853f8ad6af9318efc010fc23ce4fdbeae9524d863683c5183`。判定延迟为非流式实收，首 Token 另计。PersonaMem-v2 同一公开开发历史的 8 道冻结题另作端到端原生配对，两臂每批都为 64 条，固定共享模型、候选输入、限制及预算。最终留出保持封存。

原生配对 **8/8** 道共同有效。两种格式各 **7/8**，逐题同分。同题归档冻结 Advanced 与原生 MemOS OSS 各 **6/8**。逐题核验候选及限制的完整发送内容，两臂批次摘要一致。紧凑编号相对整数数组增加 **4** 次放行、减少 **73** 次放行，改变 **4/8** 道题的最终入模正文。该历史缺少逐候选的权限真值，继续保留整数数组默认。正式留出未使用。

| PersonaMem-v2 开发轮 | 整数数组 | 紧凑编号 |
| --- | ---: | ---: |
| 全程召回 P50／P95／P99，秒 | 9.69／10.86／10.86 | 7.72／8.70／8.70 |
| 判定策略 P50／P95／P99，秒 | 7.87／9.00／9.00 | 5.93／6.87／6.87 |
| 判定模型单批 HTTP 中位数，秒 | 3.89 | 2.73 |
| 核验的判定模型批次 | 32 | 32 |
| 判定模型总输出 Token | 9,933 | 4,706 |

双臂真实生成和作答墙钟 **213.99 秒**。从该轮 `report.md` 可找已持久化的各臂数据。用 `bash run.sh audit` 可离线重建逐题结果。冻结 `plan.json` SHA-256 为 `40f9c7dd7e03c74e4e812fc942cb9a9172d49262db68d535d11ac0436b2ca6ec`，原生独立 `audit-report.json` 为 `49a072d8a54efce7ea2c7108f819256a0f9c7447b75dbd9428c701d42362fb15`，完整 `verified.json` 为 `b3fb90f78cd05138efae91eacd30ca7143f0d5f39e9b986b9f3b9e588d0d4ed4`。

**追溯判定变化。** 从同一份持久化原件复算 **8×211** 个候选，按完整请求摘要连接 **64** 份判定回执，不依赖并发结束顺序。减少的 **73** 次放行发生在 **67** 条原始来源、**4** 条经历和 **2** 条事实，新增的 **4** 次放行均为原始来源。实际退出入模的 **22** 次中，**19** 次可直接追溯到判定由允许改为拒绝。新增入模 **39** 次，全部在两种格式下都已获准，属于后续重排和预算组装的变化。原交付的引用区间在两臂共同保留的引用上逐项一致。该轮没有带可用时间的原始来源候选。24 的 `eligibility-verdict-audit-tblTYwGn/verdict-impact-with-times.json` 记录去正文的引用与影响，SHA-256 为 `d557edd6fa69dd3fbebb13e12436f8fa688177f5e94302c2c40c2756e2710f1b`。

#### 让使用限制判定读取原始来源时间

`abae4b8a` 增加可选 `include_source_time`，让逐批判定看到原始来源版本的 `occurred_at`。缺少时间的候选保持缺失。派生记忆创建、修订或总结的日期不用于替代原始来源的记录时间。原来的角色、正文、用途及全部生效限制继续参与判断。[SDK 和 TOML 接入](../docs/guides/retrieval.md#组装后再筛选证据)

24 采用真实 Qwen 做两种顺序的受控配对，共 **24** 次判定，其中 **12** 次可用、**12** 次应拒绝。包括截止前后正文逐字相同的记录、UTC 截止点、缺失时间、正文另有日期以及与时间无关的绝对限制。传入原始来源时间后误拒从 **9/12** 降至 **3/12**，两侧均 **0/12** 误放。SDK 及真实回环 HTTP 固定规则复验均只交付截止后确切版本，显式空引用范围返回空结果且零次模型调用。**372** 项 SDK／HTTP、**144** 项评估契约及 Ruff F 检查通过。

这一能力适用于能够可信提供版本时间的宿主。受控样本使用合成业务限制，PersonaMem-v2 上述八题没有适用的来源时间，正式得分与默认装配沿用原版本。24 的 `eligibility-verdict-audit-tblTYwGn/` 保存 `temporal-sdk-plan.json`（SHA-256 `e54e7e287b690b1d82360f7ede6fdcec8cd1ff6641aad0d3df2b86af9c14e741`）、`temporal-sdk-results.json`（`31d8adaa029318ef5e8da462c3df3c4a7941b986b909da6ba10226b87e4f2a4a`）和 `temporal-http.json`（`35fa4e48a931dce88b92b7ba6dab9751459937bb6d2868ac531644e2b6812ef0`）。

#### 执行宿主声明的来源时间范围

`ff5fad90` 允许宿主在 `MemoryRecord.use_restrictions` 写入 `SourceTimeWindow`。核心按声明规则的空间和连接核对来源版本的记录时间。原文、派生记忆和展开路径适用同一规则，先筛结构化范围，再交给已配置的自然语言策略。规则从 SQLite 重开后仍可复核，更新后的窗口采用新记忆版本。常规 Advanced 装配无需接入新插件。[声明方式](../docs/guides/retrieval.md#宿主声明可执行的来源时间范围) · [存储契约](../docs/guides/storage-sources.md#sqlite-与向量索引布局)

24 的受控评估固定 **4** 次请求，各 **40** 个已知候选，包含两个空间、允许边界、排除边界与无时间来源。两臂共用相同的 SQLite 正文、索引、召回及预算。自然语言臂将候选记录时间送给真实 Qwen，结构化臂核对确切版本。各臂 **0/96** 误放、**0/64** 误拒。

| SDK 召回 | 自然语言加来源时间 | 宿主声明时间范围 |
| --- | ---: | ---: |
| 共同请求数 | 4 | 4 |
| 核验模型请求 | 4 | 0 |
| P50 | 1,312.51 ms | 5.68 ms |
| P95 / P99 | 8,540.98 / 8,540.98 ms | 7.20 / 7.20 ms |

自然语言臂包含一次 **6.80 秒**共享网关排队，单次模型 HTTP 实收约 **1.25–1.74 秒**。这组数字用于工程对照。正式留出及 Benchmark 答题结果沿用各自冻结评估。

真实 HTTP 回环在 SQLite 重开后核对初始 **16** 条可交付引用，更新窗口后 **16** 个引用发生交替，显式空范围返回空。并发调度下，排序已拿到证据时更新限制会让旧请求交付 **0** 条，后续精确读取同样拒绝。仅凭临时来源自身声明的时间，触发同连接规则后也返回空，存储无新增登记。**373** 项 SDK／HTTP、**144** 项评估契约与 SDK Ruff F 检查通过。

24 原件位于 `structured-source-time-IN4BqklT/`。冻结 `plan.json` SHA-256 为 `4f05675b5788bd039ca5fab2112dd748cdea46815a6a56012050613d954fee71`，`paired-summary.json` 为 `5bff7e064a4db103f84420fcdf39667bd574c3f0fa1e43c9163d366c1e4dc26a`，`http-verification.json` 为 `8d9105f90f88d01066cca718f95cc8c0de8dd0659d469697cdece0414f69cc7c`，`guard-boundaries.json` 为 `be1c0db6611b70642b125dfbade46c000929a5f96df6d7a874d86f868366d917`。

#### 固定使用限制的经历交付消融

沿用上一轮冻结的五题及那份已完成形成的公开 Persona 历史。从同一个使用限制齐全的副本为两臂分别回读，候选版本、实际判定请求、判定结果、嵌入和精排结果逐题一致。两侧都经过核心的用途检查和最终复核。唯一变量是组装时是否将 `episode` 的交付上限设为 `0`。第一次运行中一题发生传输超时，保留初次失败记录，按冻结协议只重跑那一题。

原生重答 **5/5** 对有效，保留和关闭经历均 **3/5**，逐题判分一致。同题归档的原生 MemOS OSS 为 **2/5**。两臂的最终上下文五题均不同，保留经历时分别交付 **4、5、3、1、9** 条。全部 **85** 次用途判定与 **10** 次新作答收件核验。开启真实服务一侧的召回中位数 **12.01 秒**，最慢 **57.58 秒**。另侧复用本题已经核验的判定与辅助模型返回，计时只用于诊断组装路径。独立原生复核不发送任何模型请求。本轮只覆盖一份已接触历史，观察到的差距仍不足以归因于经历交付，Advanced 保持现有默认。

24 的 `persona-episode-delivery-ablation-2laJ3JMC/verified.json` SHA-256 为 `312140421aaace387e69ee449ca7dfb706e4d026214b2e588441a9a86feea72f`。同目录保留首轮、重跑、每题冻结回执及独立复核。

**LoCoMo 迁移。** 从三份完整组合公开历史的冻结库执行同样的经历交付消融。冻结 SDK `decc052`、宿主工厂和装配指纹通过核验，三题原交付全部精确复现。三题上下文均发生变化，两臂完整标注原话覆盖都为 **6/7**。排除先前已对照的 `conv-44`，对两份不同历史的两题保留原生 Qwen 作答和裁判。**2/2** 对有效，保留／关闭经历均 **1/2**，逐题一致，归档 BM25 同题也为 **1/2**。本轮没有重跑外部竞品。4 个答题交换和 4 个判分生成全部复核，作答和判分用时 **65.25 秒**，包含共享准入等待。没有调换筛选题序或修改评分。

24 的 `locomo-episode-delivery-transfer-YdyvBmCQ/native.json` SHA-256 为 `6b9d7df4c8908384bc06b772a7026581a9fed5478e581954d0e1e941fadf0092`，离线原生复判日志 `independent.log` 为 `5f5f2a679ffe7380a2c3556b2d054d77dc69dbd540696d95c689694c61e3c5e1`。早期现代 SDK 无法重建冻结工厂，使用原始提交和相同的组装回放器后才完成比较。


### 片段超限时保留精排

`93e1e4b` 在交叉编码精排的片段数超过服务上限时，允许先用本次已授权候选内的查询词逆频率分配部分名额，其余保留上游排名。筛选按源版本及坐标交付。没有可区分的匹配时采用原候选。通过 `cross_encoder.passages` 的 `overflow_prefilter = true` 启用，原有默认配置不变。[SDK 和 TOML 选项](../docs/guides/retrieval.md#交叉编码器的候选范围)

24 用统一冻结开发轮的三道 FactCon 单跳 32K 原题做原生对照。官方 Advanced 为 **0/3**、原生 agentmemory 为 **3/3**。另从同一 SDK 装配区间精排与会话复序，固定 48,000 字符、160 条、最多 32 个片段打分以及最终至多 12 个精排片段，只切换限额筛选选项。两种摘录配置均为 **3/3**，0 胜、0 负、3 平。竞品复用同环境逐题核验的原生回执，未重新请求。该历史此前已用于开发。摘录装配与官方默认还存在其他差异，两者分差不能归于本次单一开关。

| FactCon 三个原生配对 | 超限跳过 | 限额筛选 |
| --- | ---: | ---: |
| 入模字符中位数 | 4,080 | 946 |
| 连续三题召回 P95 | 0.53 秒 | 0.88 秒 |
| 触发片段精排 | 0/3 | 3/3 |

另从 EventQA、InfBench、LoCoMo 和 LongMemEval-S 各取冻结开发方案的前三题。十二份原始交付全部按输入哈希复现。EventQA 和 InfBench 的六份输入均触发限额并改变入模文本，所有实际打分请求均为 32 对。LongMemEval-S 有一份 37 片段输入触发限额，三份最终入模保持逐字一致，LoCoMo 三份均未触发。EventQA 采用一份已接触历史，三对共同有效，直接跳过和限额筛选均为 **2/3**，同题归档的原 Advanced 与原生 BM25 也各为 **2/3**。InfBench 的三份已接触历史各有一对有效，原生摘要 F1 从 **9.71% 到 0.00%**，0 胜、2 负、1 平，同题归档的原 Advanced 与原生 BM25 分别为 **5.44%** 和 **10.34%**。入模字符中位数分别由 **10,210 到 2,204**、**19,260 到 4,422**。独立复核使用先前冻结的原生分句资源，首次启动在发出模型请求前因分句资源权限检查退出。摘要退化意味着当前选项仅交给宿主显式启用，Advanced 默认不变。24 本轮通过 **320 项 SDK／HTTP 测试**。

FactCon 三道题逐字重开实际入模原文。原 Advanced 在其中两题已有正确答案的字面匹配却答错，第三题未出现匹配。两个摘录配置三题均含参考字面。字面匹配和原生评分分别记录，尚不足以区分复序与增补依据各自的贡献。

运行根为 `$B/receipts/passage-overflow-development-bujaYj3L`。`control.verified.json`、`candidate.verified.json`、`cross-panel-limits.json` 的 SHA-256 分别为 `d2aa54bd14920f0927babd80d46996c252246daa9c41d0db04973c92bb5d5cd3`、`5179211a33b94e69f2b46b70f7b277fb9f3ec3f3041b00e51dd29947c265b768`、`14fda5abfee884d521f499a186d448796dcf310b374cc8c06d5d1a0d6da9fa52`。两臂配置、调度入口和跨面板回放脚本均在同一根目录。
`native-retry-gY40LOID/event/independent-verified.json` 与 `native-retry-gY40LOID/summary/independent-verified.json` 的 SHA-256 分别为 `45b5e4c9ff66a9f09d5770b3698f231ca405e0afecd75f7a02029b7387a7c831` 与 `1d3f50a74070676e052dbfb92cbe093798731cc603147d6b0990aede58500c6b`，字面诊断 `literal-delivery-diagnostic.json` 为 `bc680e0503a1bf998dc42097ebb16dfe07df66f475bfda9fd3d94e72e53d750a`。


### 保留首个长来源的跨任务消融

`7f5f912` 为 `long_source.passages` 增加选项 `preserve_leading`。让排名最靠前的一个长来源跳过片段筛选，其余仍走原有细粒度路径。只交付当前已核验的原文区间，排序后已经裁掉的内容不会被补回。两段连续筛选均配置 `preserve_leading = 1`，使用同一个预算组装器，预算固定为 **48,000 字符、160 条**，片段精排上限固定为 **32 对**。[SDK 配置](../docs/guides/retrieval.md#仅对长来源运行筛选器)

24 从冻结公开开发回执按原题序复算五个面板。EventQA、InfBench 各 5 题，FactCon、LoCoMo 和 LongMemEval-S 各 3 题。19 份原交付均以原始正文及选择摘要复现。不读取参考答案作筛选，两个候选配置只差是否保留首个长来源。EventQA、InfBench、FactCon 的 **13/13** 份入模均改变。LoCoMo 和 LongMemEval-S 合计 **6/6** 份逐字相同。原生重答覆盖实际改变的三个面板，逐题复核实际请求与原生判分。

| 原生开发面板 | 有效 / 计划 | 原摘录配置 | 保留首个长来源 | 差值 | 候选胜 / 平 / 负 | 同题归档对照 | 入模字符中位数 |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| EventQA，2 份历史 | 5 / 5 | 4 / 5 | 3 / 5 | −20.00 个百分点 | 0 / 4 / 1 | 原 Advanced 3/5，原生 BM25 4/5 | 2,384 → 20,982 |
| FactCon 单跳 32K，1 份历史 | 3 / 3 | 3 / 3 | 2 / 3 | −33.33 个百分点 | 0 / 2 / 1 | 原 Advanced 0/3，原生 agentmemory 3/3 | 1,125 → 18,822 |
| InfBench 摘要，5 份历史 | 5 / 5 | F1 1.41% | F1 1.97% | +0.56 个百分点 | 1 / 3 / 1 | 原 Advanced F1 7.53%，原生 BM25 F1 8.27% | 4,422 → 22,794 |

EventQA 和 FactCon 的重答分别用时 8.61、2.26 秒。InfBench 共核验 10 次答案和 30 次裁判请求，墙钟 46.22 秒。没有新形成，实测只覆盖归档候选上的片段筛选及生成，线上全链路 P95 和首 Token 未测。24 的 **321** 项 SDK 和 HTTP 测试通过。保留首条长来源对摘要帮助有限，对两项问答有退化，Advanced 默认不调整。

回执位于 `$B/receipts/passage-leading-coverage-5lZ9z9Z1`。`native-contexts.json` SHA-256 为 `ac5d4882265ae064525c7a0ebd0286a20f19b30496248ec6b305c67b5ebd6ca2`。`native/event/independent-verified.json`、`native/fact/independent-verified.json`、`native/summary/independent-verified.json` 分别为 `7e037517598d763ccfd00e1397e7093703a6e3f6b0f99871f1f6d246c43ea7d1`、`b95e68e6e7ab5371742f5b511c2298022051e8bb78be56b45f9f674a61e92be0`、`ca7b991adb26fd5c980662f7221b4d8bead3bbbfff80fb52bb5c649e90e5efed`。

## 通过官方 Advanced 装配后台树摘要

`f5c6242` 为 `BestMemory.advanced()` 和 `advanced_config()` 增加树摘要装配。宿主给出有序、精确的原文版本，显式在后台调用整理器并用 SDK 按引用交付。摘要可使用独立模型适配器以隔离后台资源，同一宿主也可以复用主适配器。普通接收使用 `WaitFor.ACCEPTED` 时可先读取原文。树摘要保持显式选配。[SDK 接入与调度](../docs/guides/evolution.md#从-advanced-装配后台摘要)

`fd2179a` 让并行形成的两个实例在输入、代际及预算一致时复用先提交的摘要。24 用两个 SQLite 连接和共享正文目录，让两个模型替身先生成不同正文，再同时进入发布。父版复现 `VersionConflict`，修正版两侧返回同一个版本，数据库只有一个摘要发布事件。退出重开后仍可逐字读回获选正文及两个精确原文版本，第二次整理无需模型，原文更正后旧摘要无法回读。**344** 项 SDK／HTTP、**138** 项评估测试通过。测试日志 `sdk-concurrent-summary-lMiAsxBY/{parent-repro,sdk,bench}.log`。

`14fc54e` 允许通过 `BestMemory.advanced(summary=..., summary_model=...)` 单独注入后台模型。父提交拒绝该构造方式，修正后普通词法召回仍无需模型，后台显式调用才触发形成。24 通过 **345** 项 SDK／HTTP、**138** 项评估测试和 Ruff。标准 Advanced 的模型版与本地版默认配置逐字匹配父提交。实际 HTTP 回环完成接收、召回和一次摘要形成，重启后仍按两个精确原文版本追溯。验证 `sdk-background-only-summary-gd854eG8/http-background-only.json` SHA-256 为 `82aedffedaf85d3c9d2e9a6fa7b814f85d13a7012fe46165b50f798569715c3a`。[SDK 配置](../docs/guides/evolution.md#从-advanced-装配后台摘要)

24 通过 **322** 项 SDK／HTTP 测试，涵盖独立摘要模型、持久化重开、按引用召回和撤回。随后在 InfBench 已接触的公开开发快照上经该构造器重开 SQLite 和正文文件。**15/15** 份实际原生入模上下文逐字复现，共 **625** 个精确来源版本。显式空范围及空引用限制分别 **15/15** 返回空结果。零新增生成或向量调用。持久化摘要的授权回读 P50/P95 为 **6.24 / 20.54 毫秒**，仅衡量版本校验和正文回读。

同一批上下文先前用原生裁判评分，树摘要 F1 **35.90%**，原 Advanced **9.16%**，原生 BM25 **9.55%**，与两臂比较分别提高 **26.75** 和 **26.35** 个百分点。这次 SDK 复核沿用原生评分原件。它覆盖长文档摘要开发任务，尚缺其他任务迁移和最强外部竞品验证。24 回执位于 `$B/receipts/advanced-summary-runtime-LOB0eRHY`，`advanced-summary-native-contexts.json` SHA-256 为 `ec821b98e7ce1d00233f0334364fec000edd222de1432d0df8e3ea11a70937e5`。

**空库真实形成。** 按原文条数从同一开发面板选一份已接触历史，在 24 以空 SQLite、正文库和独立后台模型适配器运行。接收 **20** 个原始版本耗时 **0.58 秒**，未等待模型。后台形成耗时 **204.16 秒**，共享 Qwen 网关核验 **16/16** 个形成响应，其中累计 HTTP **203.51 秒**，准入等待约 **0.02 秒**。退出后重开，**6** 条摘要可回读并追溯全部 **20** 个原始版本，空范围和空引用白名单均返回空。新正文与历史正文不同，重新执行 **1** 次官方作答、**3** 次官方裁判调用并离线复算判分。新树摘要 F1 **61.54%**，同题原 Advanced 归档 **8.51%**、原生 BM25 归档 **13.22%**，**1/1** 对有效。该单题验证从空库形成到原生判分的能力，保留为开发诊断。首次尝试因为临时进程漏挂冻结评估依赖，在读取历史之前退出，无模型调用。成功目录为 `advanced-summary-runtime-LOB0eRHY/fresh-qwen-RLrrwz3v`，`verified-fresh.json` 和 `native/native-tree-verified.json` 的 SHA-256 分别为 `6d04ec3cbb6d2d9f9da5ba33baa315e96bdcda3a6cd970a8ac5808651c9f08e8`、`eabfd197ea5665c3aba433f54cda87d7acc1ecc03de9082e28cd547afadf5a43`。

### 从已发布分段生成全局摘要

在 24 从未进入前两轮全原文探针的八份公开开发历史中，按冻结历史顺序等距取 **4** 份。对照回读现有分段摘要，候选使用官方 Advanced 的后台独立模型生成一条覆盖同一组精确版本的全局摘要。形成阶段只收到已授权原文与分段摘要，答题阶段沿用 **48,000** 字符、**1,200** 输出 Token，同一 Qwen 27B、原生模板和原生裁判。分段入模正文 **4/4** 逐字复现归档。

| 同一批公开历史，4/4 对有效 | 原生 F1 | 入模字符中位数 | 作答触及输出上限 |
| --- | ---: | ---: | ---: |
| 已发布分段摘要 | 44.08% | 47,398 | 1/4 |
| 全局摘要 | 39.58% | 7,205 | 3/4 |
| 同题归档分段摘要 | 49.62% | 47,398 | |
| 同题归档官方 Advanced | 10.52% | | |
| 同题归档原生 BM25 | 10.40% | | |

候选 **2 胜、0 平、2 负**，差 **−4.50** 个百分点。八个原生回答和 24 个判分交换独立复算。四份新摘要仍可追溯 **248/248** 个精确原文版本，退出后重开四份均逐字复现，四份隔离副本更正原文后旧摘要均不可读。独立回读的 P95 为分段 **66.24 毫秒**、全局 **9.58 毫秒**，各四次，包括版本和出处核验。原生作答与判分的墙钟 **269.08 秒**，包含网关重试和共享准入，首 Token 未测。

第一轮使用 **3,072** 输出 Token 后台形成上限，两份成功、另两份未完成。保留原失败回执，继续复用已提交的两份摘要，只对缺失节点提高后台上限至 **6,144**。SDK 的摘要目标、原文、原生答题预算保持一致。四份发布节点的八次背景生成收件全部可按原版本和请求指纹复建。成功阶段各自后台等待的 P50／P95 为 **63.20／65.20 秒**，未将第一次失败的等待计入成功阶段。全局摘要继续由宿主按需选择，正式留出未派发。

24 运行目录 `infbench-global-root-8iV0o7S4/report.md`。`verified.json` SHA-256 为 `41f618a5e515d5644dc5bfc631c5af08edeec8070da34c2a01e8f8fd18bad7fd`，`formation-exchanges-verified.json` 为 `94a809ef0fec1d614af15a1d751452f416d4538a2a09ee2471d96d4941f5a02b`，`source-change-verified.json` 为 `1542b7109607d5fa55bbf6c5f30b5023e0d28309f70ef1fb023fb4f162df71a8`。

### 同预算交付概要与分段

24 复用上一轮四份已接触的公开历史和持久化摘要。SDK 用 `BudgetComposer` 先给全局摘要预留正文及格式开销，再按原顺序选完整分段。两臂共同保留原分段中的 **19/23** 条及其 **219/248** 个原文版本，组合臂只在末尾多附上已形成的全局摘要，来源链覆盖 **248/248**。正常 SDK 召回从宿主目录读取，两臂逐题核验引用、序列化前缀和 **48,000** 字符预算。新增形成 **0** 次，使用同 Qwen、**1,200** 输出 Token 和原生裁判。

| 同一公开开发题单，4/4 对有效 | 原生 F1 | 作答触及输出上限 |
| --- | ---: | ---: |
| 精简分段，本轮 | 30.01% | 2/4 |
| 同一精简分段追加全局摘要，本轮 | 38.21% | 4/4 |
| 完整分段，上一轮同题作答 | 44.08% | 1/4 |
| 单独全局摘要，上一轮同题作答 | 39.58% | 3/4 |
| 同题归档官方 Advanced | 10.52% | |
| 同题归档 BM25 | 10.40% | |

组合对同轮精简分段 **4 胜、0 平、0 负**，差 **+8.20** 个百分点。相对上一轮同题完整分段低 **5.86** 个百分点。独立复算 **8** 个答题交换和 **24** 个裁判交换，答题与判分墙钟 **90.76 秒**。当前仍用完整分段作为对照，组合由宿主按需发布。正式留出继续封存。

测试发现只更正被裁掉分段的原文时，包含全局摘要的主组失效，已保留的分段仍能完整交付。`bfe85bc` 允许宿主通过 `OrderedEvidenceAlternatives` 提供完整备选组，SDK／HTTP 层按优先级核验同一授权范围及预算。24 的真实 HTTP 验证了首选、预算不足、版本更正及白名单收窄。四份历史的隔离副本交替重放 **40/40** 次，备选分段的内容和顺序逐字保持。只发布一个组时由本地词法召回接手，P95 **202.89 毫秒**，发布可用备选组后 P95 **16.43 毫秒**。每侧 40 次，本次未运行向量、重排或在线生成。**345** 项 SDK／HTTP 测试、**138** 项评估测试及 Ruff 通过。[目录接入](../docs/guides/retrieval.md#在普通召回中优先读取已形成的摘要)

24 的 `infbench-summary-detail-composition-aZttQL9A/report.md` 保存冻结题单、模型收件与复核。`verified.json` SHA-256 为 `f6915fe4c54758ebb981a1a5600fb2e03892504a4170e434d105903ef8fda24b`。备选组复核 `sdk-ordered-alternatives-KgwkqL2h/archived-alternatives-verified.json` SHA-256 为 `f5218ccddf9bc9d7bb780caecc3d48ec8a30ee6f2d460dd15f1a2cdecd4ed7b3`。

### 单条长来源的区间树摘要

`6ed6214` 在 `tree.summary` 增加 `segment_target_chars`。当已留存的原始来源无法整体进入模型预算，SDK 按序列化输入长度和原文边界生成多个摘要节点。每个节点保存同一精确来源版本的字符区间，再沿用现有的父版本合并与交付预算。回读、缓存复用、来源保留规则和撤回都在同一个 SDK 路径核验。[配置与约束](../docs/guides/evolution.md#按交付预算保留多段摘要)

24 将同一份已接触的 InfBench 开发历史原始 20 段按序拼成 **311,820** 字符的单条来源。原模式在 **16,000** 字符模型输入预算下明确退出，零次模型请求。启用分段后，一次原始写入 **291.16 毫秒**，后台形成 **169.49 秒**，**47/47** 次 Qwen 形成响应核验。SDK 持久化后回读出 **10** 条入模摘要，追溯到 **20** 个连续区间，逐字覆盖完整来源；用禁用模型的实例独立重开，原文、引用、上下文和缓存复用均复现。交付 **25,730** 字符，继续遵守 **48,000** 字符和 **10** 条摘要预算。

同题按原生问答和评分重答，**1/1** 对有效。单文档摘要 F1 **45.57%**，冻结 Advanced **8.51%**，原生 BM25 **13.22%**。原先把该题输入预切为 20 段形成的树摘要曾得 **61.54%**。两轮的输入粒度和形成预算不同。该验证用于确认单文档的 SDK 形成、溯源和原生得分，开发小样的结果不计入独立留出。新答题 **1** 次、官方裁判 **3** 次，均完成收件并独立重算。

同一 SDK 对 Travel 开发组 96 的 **2,407 / 152,254** 字符原文做确定性受控回放。短来源全文及顺序均保留，长来源 **10** 段覆盖完整正文，实际模型替身输入最多 **16,000** 字符。重开回读和重复形成的缓存都通过。该回放衡量 SDK 边界与出处，不产生原生 Travel 分数。24 的 **324** 项 SDK／HTTP 测试、**129** 项评估契约及 Ruff 通过。

回执在 24 的 `$B/receipts/summary-source-windows-iJokKudH`。`live-infbench/independent-store.json` SHA-256 为 `cd41ea64ac0bf1041bb26f2a058189dc1c5e91d8cca26c3aa522db05f53bfd02`，`live-infbench/native/native-tree-independent.json` 为 `9a349eca0699abf6c78fa89f0e2b1ebfff852b1d99068be55b465cfd3f948b71`，`travel-segmentation.json` 为 `58ff73eb28ffbf507da2aa45e2cd0ec8bcde5946c0da083526db9f8e0d6a25dc`。

#### 同一装配扩到三份公开开发历史

从同一已接触的 15 份公开历史清单中，首样取原始分段数最少的一份，追加样本取其余历史的最少分段和下中位分段。每份完整来源和原题的指纹互异。三份文档均在正式 SDK 中形成，并在相同 **48,000** 字符、**10** 条摘要交付预算下运行原生答题和判分。两侧冻结对照来自同一处已核验的回执。三份持久化库均由独立进程重开，复现原文字节、完整连续区间链、实际模型上下文和判分。

| 开发历史 | 原文字符 | 区间／入模摘要 | 区间树 F1 | 冻结 Advanced F1 | 原生 BM25 F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 10 | 311,820 | 20／10 | 45.57% | 8.51% | 13.22% |
| 12 | 350,772 | 23／9 | 0.00% | 0.00% | 0.00% |
| 13 | 593,634 | 38／10 | 12.24% | 22.22% | 9.92% |
| 3/3 共同有效，逐题均值 |  |  | **19.27%** | **10.24%** | **7.71%** |

区间树相对冻结 Advanced 为 **1 胜、1 平、1 负**，均值相差 **+9.03 个百分点**，提升来自首样。相对 BM25 为 **2 胜、1 平、0 负**，均值相差 **+11.56 个百分点**。第二份所有方案均未覆盖裁判所计的参考要点。第三份区间树低于冻结 Advanced **9.98 个百分点**。继续保留选配，正式留出保持封存。

三份分别核验 **47、49、79** 次成功形成响应。第三份在 50 次成功后发生一次网关读取超时，原失败回执单独保留，从持久化节点续跑 **29** 次成功请求，随后独立重开复核全量出处。第二份原始写入 **994.95 毫秒**、后台形成 **225.58 秒**。第三份续跑后台形成 **141.12 秒**，与首轮和超时单列。三份新增 **3** 次原生答题和 **9** 次裁判收件。当前试验没有测在线召回时延或首 Token。

24 的 Run 目录从 `$B/receipts/summary-source-windows-iJokKudH/report.md` 进入。汇总 `aggregate.json` 的 SHA-256 为 `47189617f7f92045a9fdb9e19f1202ca9590f64aa983d974593a27150bb5d3da`，包含各历史的原文、实际上下文、原生判分及冻结对照指纹。

### 并行形成单条来源的区间摘要

`c73f817e` 将 `tree.summary` 的 `max_parallel_groups` 用于单条长来源的区间形成，默认 1。在同一批次内先按原序确定区间，再并行生成并发布。返回引用按原文位置排列。一段失败后等待该批已派发的节点结算，重试复用已经提交的节点。每段继续在模型外发和发布时核验来源。并发调整沿用既有摘要版本。[Python 与 TOML 接入](../docs/guides/evolution.md#按交付预算保留多段摘要)

在 24 复用一份 **311,820** 字符的 InfBench 公开开发长文。两轮均为相同源版本、**16,000** 字符形成输入上限、**48,000** 字符和 **10** 条交付预算，使用同一 Qwen 27B 与共享准入。固定输出回放由两个空 SQLite 库独立形成，两侧各 **30** 次请求，实际并发峰值 **1／3**。并行与串行的请求集合、20 个原文区间、10 个最终版本及正文逐字一致。退出重开可复用全部节点，撤回后两侧均无法读取。自动验证覆盖同批失败后的节点复用，24 通过 **376** 项 SDK／HTTP、**144** 项评估契约和定向静态检查。

| 同题原生复判，1/1 对共同有效 | F1 | 后台形成 | 形成收件 | 入模字符 |
| --- | ---: | ---: | ---: | ---: |
| 归档串行区间摘要 | 45.57% | 169.49 秒 | 47/47 | 25,730 |
| 本轮并行区间摘要 | 49.48% | 101.26 秒 | 44/44 | 28,489 |
| 冻结 Advanced | 8.51% | | | |
| 原生 BM25 | 13.22% | | | |

观察到后台墙钟减少 **40.26%**。形成 HTTP P50／P95／P99 为归档 **3.62／6.46／8.08 秒**、本轮 **3.94／6.12／6.89 秒**。共享准入等待 P95 为 **1.56 毫秒／4.77 秒**，未验证线上负载受后台并发影响的程度。原生新增 **1** 次作答、**3** 次裁判调用并独立复算，墙钟 **12.12 秒**。单次写入等待 **218.27 毫秒**，完成后可由独立进程重开并回读 20 个精确区间，在线召回百分位和首 Token 未测。真实模型内容变动也改变了后续合并次数，同题分差 **+3.91 个百分点** 只归该次开发复验。正式留出未用，最强外部竞品仍待验证。

24 的 `$B/receipts/summary-window-parallel-Iopp0sp9` 包含冻结计划、形成及原生脚本、SQLite 与正文、比较和固定输出回执。`comparison-verified.json` SHA-256 为 `59febd9c1c4b75dd315f3ec74520035ce3d13b5a449caf974395cb3557e5359d`，`replay-verified.json` 为 `5e7e4cd905b0e1b1eab133b05b3e31eaecb1a6603d0a9dacfe20fa50a4c6461f`，`native/native-tree-independent.json` 为 `3a62e339491a7df367350bedebf7562ac4a05ca02a2f26f85acd6f81d6254710`。真实运行使用 `177ee51e`，通过全部验证并交付的 `c73f817e` 只调整了回归测试的交付预算，产品代码一致。

### 限长摘要与原文的联合交付

`dce32dd` 增加每个生成节点的 `node_target_chars` 硬上限。一组证据生成超长或者模型明确报告截断时，可给同一组精确版本设置一个更短的重试目标。常规 SDK 原文读取和摘要的依赖审核保持生效。24 通过 **323** 项 SDK／HTTP 测试及 **127** 项评估契约。[接入配置](../docs/guides/evolution.md#按交付预算保留多段摘要)

24 在统一 48,000 字符、160 条的公开开发批次上冻结 LoCoMo 两份、LongMemEval-S 三份完整历史。每份从原运行的 SQLite 和正文副本按实际可见时间排序，逐条核验精确版本。后台按有序原文的字符大小分组，同一摘要配置限制每节点 1,200 字符，重试目标 650 字符，摘要模型使用统一 Qwen。形成不读取问题、分类、标注或答案。选材实验固定原交付，保护前 75% 与派生证据。在剩余条目中最多替换三条原文，保留已有的查询词覆盖，只加入一条命中查询且有新出处的已授权摘要。该策略仅在本轮离线消融使用。

LoCoMo 的三道题原正文逐字复现，均触及 160 条上限。加入限长摘要时分别移除一条靠后的原文，已标注原话的完整逐字覆盖保持 **7/8**。两份历史各形成 **6/7** 个可重开的摘要节点，全部满足尺寸限制。本轮候选的离线选材 P95 **6.79 毫秒**。公开开发回执和复跑脚本位于 `$B/receipts/compact-summary-mix-k5dnZuyA/`。

**LoCoMo 原生结算。** **3/3** 对已用同一 Qwen 和原生协议重答并复核，Advanced 原交付 **3/3**，原文加摘要 **2/3**，0 胜、2 平、1 负，相差 **−33.33 个百分点**。与历史原生 MemOS OSS 的共同有效两题上，本轮原文加摘要 **1/2**、原交付重答 **2/2**、原生 MemOS OSS **2/2**、历史原交付 **1/2**，保留各轮作答结果。独负题的三条完整标注原话在两份入模中都保留，被移除的原文未匹配查询词。后续需单独比对移除原文和加入摘要的影响。Advanced 保持当前默认。复核覆盖六份实际答题交换和 13 次网关响应，墙钟 **418.11 秒**，含共享准入等待和重试。结算 `locomo-mix-verified.json` SHA-256 为 `bb603438c93c509ff21b4ac1381ee68b3a2061c0b3d7a09901b5aaae9bf83320`。独立前缀 `locomo-mix-verified-prefix.json` 为 `2bd0a1ed3462eb6caf095e2bec94863536de9ab07452dc5207335183d2ca9170`。

**LongMemEval-S 原生结算。** 首轮后台形成遇到网关读取超时，从已持久化的 15 组检查点继续后，三份公开开发历史均完成并重开复核，分别发布 **18/24、22/24、22/24** 个符合上限的摘要节点。两项基准合计 178 次后台请求，175 次核验收件，3 次读取超时，保留原轮与续跑的分阶段回执。

三题在固定预算内各移除三条靠后的原文并加入一条摘要，完整逐字覆盖保持 **7/8**。**3/3** 对原生评分均有效，Advanced 原交付重答、原文加摘要、同题归档的原生 MemOS OSS 均为 **2/3**，逐题持平，差 **0.00 个百分点**。同题历史 Advanced 的原生答题请求摘要逐题相同，判分也一致。本轮独立复核 6 个答题交换及 12 次生成响应。原生答题和判分墙钟 **152.88 秒**，含模型准入等待。候选的离线选材 P95 **6.64 毫秒**。结算 `longmemeval-s-mix-verified.json` SHA-256 为 `485c321d3713333c89f9fcb35718f8650d498608cc95c33b4de9a36395d64330`，独立复核 `longmem-final-audit/longmemeval-s-mix-verified.json` 为 `22b7856a9c5cba8ac06fbe027dbaa4139a9c0d615c555ed292685eb1b3c4d2a1`。

**LoCoMo 移除原文消融。** 针对同样三道公开开发题，保留两臂已核验的答题回执，只为「移除与联合交付完全相同的原文，保留其余原序」增加一臂。三臂共同有效 **2/3**。Advanced 原交付 **2/2**，仅移除原文 **1/2**，移除原文并加入摘要 **1/2**，同题归档的原生 MemOS OSS **2/2**。与 Advanced 相比，两种改动在这两题均为 0 胜、1 平、1 负，差 **−50.00 个百分点**。独负题在两个改动臂输出同一个答案。该题完整原文的历史与重答轮的模型请求摘要完全相同，判分曾从错变对。小样还不足以分辨移除原文的影响和同输入重答波动。第三题仅移除原文臂三次模型返回都耗尽输出额度且正文为空，保留为无效。原联合交付对照仍为 **3/3**，Advanced **3/3**、加摘要 **2/3**。

本轮新增 **7** 次生成请求，复核 **13** 次历史请求。墙钟 **220.06 秒**，含共享准入与重试。24 的 `remove-only-QtSxNMXw/report.md` 链接冻结上下文指纹和独立结算。结算 `verified.json` SHA-256 为 `5f50b89b7fd50b3ab5caefc9d01ef250d88598e19ad6124107068af9cfb50ba1`，`frozen-context-digests.json` 为 `fd626506f544dd19a20d24fd69beed23954bef7aabf8e821f43844781e69cd20`。Advanced 继续沿用当前默认。

### 用同预算补回 Persona 漏交原话

在 24 固定四份已接触的 PersonaMem-v2 公开开发历史。从原生 MemOS OSS 独胜的 15 道题中取可唯一定位标注且缺完整原话的 13 道。其余两道分别为标注已经完整交付、标注无法唯一定位。31 条缺失原话均已进入 Advanced 的组装候选，最终因字符预算未能完整交付。用原 SQLite、正文和原生收件复原原交付。三组沿用相同的题目、选项、Qwen 27B 配置和原生评分，按六种顺序轮转。只移除不属于标注的尾部原文，补回组在同一删减基础上按原历史顺位补入缺失原话。保留已有派生事实和已交付的标注。补回后的渲染长度逐题不超过原输入，仍受 48,000 字符和 160 条上限。

| 同一批 13 道历史独负 | 原生答对 |
| --- | ---: |
| 原 Advanced 原样重答 | 0/13 |
| 仅移除尾部原话 | 0/13 |
| 移除后补回标注原话 | 7/13 |
| 原生 MemOS OSS 已核验归档 | 13/13 |

13/13 三组共同有效。补回组相对原样和仅移除各为 7 胜、6 平、0 负。四份历史分别恢复 4/5、1/3、2/2、0/3。40 次网关尝试收到 39 次已核验响应，原样组一次 180 秒传输超时后以同请求恢复，批次墙钟 186.07 秒。三组答题墙钟 P50 为 2.09、2.20、1.85 秒，P95 为 182.62、2.52、2.19 秒，均包含模型准入和重试。诊断使用已归档召回，未重测在线召回和首 Token。

这次补回直接使用公开标注定位原话，结果只说明这些漏交证据在部分已知错题中影响作答。继续以真实请求和授权来源做无标注选材，并逐题检查补回和被挤出的内容。Advanced 默认保持当前装配，最终留出继续封存。原始四历史 109 对的完整成绩仍为冻结 Advanced 54/109、原生 MemOS OSS 59/109。本轮结果不并入该成绩。

对同一批错题按归档组装顺位重建未交付引用。只取前 32 条时，31 条漏交原话中能进入短名单的只有 5 条，仅 1/13 道题的漏交原话全部在名单内。取前 96 条为 15/31，全部覆盖 3/13 道。前 160 条覆盖 31/31。七道恢复题实际补回 10 次用户发言和 7 次助手发言。此统计衡量备选范围，具体由哪条原话改善答题尚未单独验证。后续优先验证能在更宽的合规候选中识别关键证据、缩小在线重排范围的策略。回执 `ranking-diagnostic.json` SHA-256 为 `c76ef378d717cd2ab7ab1d81f7d8a7d5f3a7ce50e1dcd9551d017e0c260872f3`。

24 的 `$B/receipts/persona-evidence-restore-idlHfc94/` 保存冻结计划、逐题交换、准入回执和原生复核脚本。独立 `audit` 逐题重建输入并复算 39 个原生判分，`independent.json` SHA-256 为 `ded5c0585d5bd493a85ac41c8795e50505d5c8449644d448defd45cb273c7316`。

下一轮跨任务共用清单位于 24 的 `$B/receipts/advanced-current-48k-rLfF72QX/frozen-advanced.json`，SHA-256 为 `a63be046cf4ad3b97dec183428b30069f7b688df2a387324ce6673e9a8cddb91`。已从干净的 `20f332f` 启动持久化实例核对官方装配、同一 Qwen 网关和共享 Conan/alime，统一预算 48,000 字符及 160 条，实例装配摘要为 `ee4f5f28789bf0fdc8184386a4e8fb0dfaf88aa969d51dccb010d6dcbd8bbfa0`。本次清单生成未触发形成或答题。四个独立持久化实例均通过同一装配检查，故意传入的 60,000 字符预算在写入前被拒绝。预检 `cross-task-preflight.json` 的 SHA-256 为 `3d34ae01fd999c68a5ba944ebc7016b91a5495bc31c43082b543199f7a9bb56f`。PersonaMem-v2、LoCoMo 和 LongMemEval-S 的官方入口均通过资产检查。ALFWorld 在默认资产根缺少 FAISS，从已有隔离依赖构造单独资产根后官方入口通过。历史 60,000 字符对照和旧 48,000 字符清单都保留原指纹。

#### 统一清单下的 ALFWorld 原生开发配对

用上述 `20f332f` 的同一 48,000 字符、160 条清单，从 ALFWorld 官方 `train_valid` 排除已知回执使用过的场景和两份预留面板后，冻结三个不同公开开发场景。24 用各自独立状态真实运行 Advanced 和原生 SkillNudge + streamICL。**3/3** 对共同有效，双方均 **2/3**、逐局一致、差 **0 个百分点**。两侧各有一次任务步数耗尽。Advanced 在线召回 P50 **0.48 秒**，P95/P99 **0.82 秒**，三个样本。首局空库，随后两局都有 Conan 和 alime 收件。双方分别运行 55 和 54 次动作生成。Advanced 三次后台画像模型调用完成，形成 0 条画像；SkillNudge 三局均执行局后更新，未满五局反思间隔。竞品成功轨迹分别给后两局提供 1 和 2 个示例。网关准入记录共 112 次成功完成，原生离线复核通过六局轨迹。首 Token 和竞品召回分位数本轮未测。

24 原件为 `$B/receipts/advanced-current-48k-rLfF72QX/alfworld-public-native-bSHQsinQ/`，`dispatch.json` SHA-256 为 `da6fea061e5e279ac1e5ee2da1e1f3afd4382374aa736f1227163d429e8fac86`，`independent-native.json` 为 `869f796ee23db349e920b48218ccccb72f65ed7bfdb9a86cc4a3e37a6ec4fbd2`。这是新清单的原生开发小样。统一清单下其余面板的原生复验继续推进，正式留出仍封存。

### 区分漏交的用户原话与助手回应

从上述 **13** 道公开开发独负题中，冻结全部 **9** 道同时漏交两种发言角色的题，覆盖四份完整历史。逐题核对原样、仅移除及完整补回的旧请求摘要。固定同一份已经删减的背景，把漏交的 **13** 条用户原话和 **13** 条助手原话分组补回，仍保留当时已经交付的两种发言和派生事实。各臂使用相同的模型、题面、选项、原生判分和预算。发言按原位置渲染。

| 原生答题臂 | 共同有效 | 答对 | 入模字符中位数 |
| --- | ---: | ---: | ---: |
| 仅移除 | 9/9 | 0/9 | 44,709 |
| 补用户原话 | 9/9 | 3/9 | 44,884 |
| 补助手原话 | 9/9 | 3/9 | 45,413 |
| 补齐两边原话 | 9/9 | 4/9 | 45,908 |

两个单角色臂答对同样三题，补齐两边另答对一题，**1 胜、8 平、0 负**。第二轮独立发送全部四臂，36 个实际请求摘要及逐题判分与首轮逐项相同。两轮共 **72/72** 次生成核验，墙钟分别 **68.83** 和 **34.70 秒**，使用原生 Qwen 温度 **0**、输出上限 **8,192**。入模长度随补回的原话变化。本诊断使用公开标注选材和已接触的竞品独胜题。同题归档原生 MemOS OSS **9/9**，用于说明样本来源。当前冻结 Advanced 在原四份历史的整体结果仍按 **54/109 对 59/109** 报告。

对原 **13** 题的 **31** 条漏交原话，从 SQLite 核对精确版本和原位置。只从已经交付的异角色原话出发，按同会话相邻一位扩展，可触达 **12/31** 条漏交原话，其中用户 **11/18**、助手 **1/13**。扩至四位可触达 **22/31**，未交付候选池的中位数也从 **63** 扩至 **102**。从组装前排前 96 的候选出发，只考虑相邻一位，可触达 **15/31** 条。七题各至少有一对相邻的异角色原话两端均未交付，全体共 **13** 对。31 条漏交原话均未被当时已交付的派生证据直接引用。可达只表示来源位置能取到，实际选材仍须执行预算与权限复核。该轮优先保留跨候选的共同证据作为待测方向，生产策略继续以可见输入运行。

24 原件位于 `persona-role-factorial-ZDvgoryQ/` 和 `persona-role-factorial-repeat-Zb6Pmrxd/`。冻结计划 SHA-256 为 `fd0883688780b717d8264a72e8cc207c159d33958933b5b889712a2b6a111ede`，位置复算 `neighbor-reach.json` 为 `6f4db5b68ee7f51bbb83f19ae86f3b9608ba24cb5ab21b9f92f30547cc03026c`，两轮联合复核 `combined-verified.json` 为 `139cde9bae5f4ab386337e3a568846353562b498b95fa4733c6734c400c47f18`。后者可从 24 的 `$HOME/best-memory-eval/receipts` 用以下命令复算。输入均为先前公开开发原件。

```bash
"$HOME/best-memory-eval/omni-venv/bin/python" \
  persona-role-factorial-repeat-Zb6Pmrxd/combine.py \
  persona-role-factorial-ZDvgoryQ persona-role-factorial-repeat-Zb6Pmrxd
```

### 入模前按双方名次比较相邻发言

`ee656053` 增加可选 `speaker_pair_rank.compose`。已授权的同会话相邻发言若匹配两个宿主配置的角色，用其倒数名次的均值确定共同顺位，再由原组装器执行预算。这个方式允许两条原话在尚未交付时一起参加排序。工具请求、返回以及已分组证据沿用原有规则。[SDK 配置](../docs/guides/retrieval.md#在分配预算前比较相邻发言)

在 24 从原始排名、精确版本和逐项预算决策复算 PersonaMem-v2 **109/109** 与 LongMemEval-S **30/30** 道公开开发题。两项分别沿用原 **48,000／60,000** 字符预算及 **160** 条上限。初次重建错误套用了来源覆盖去重，只复现 **7/109** 和 **0/30**，因此保留该次失败回执。后续按冻结原件的单轮预算策略复现全部 **139** 份原交付，再比较同一候选的排序变化。标注只在回放后统计覆盖。

| 面板 | 原完整标注原话 | 按最靠前成员的名次 | 按双方倒数名次 |
| --- | ---: | ---: | ---: |
| PersonaMem-v2 | 171/298 | 184/298，新增 25、移除 12 | 184/298，新增 24、移除 11 |
| LongMemEval-S | 47/55 | 48/55，新增 1、移除 0 | 47/55，新增 0、移除 0 |

使用真实 SDK 组装器和隔离 SQLite 快照对 **139/139** 份实验选择逐字核对。倒数名次排序使 PersonaMem-v2 完整交付的相邻发言对 **1,488→3,482**，LongMemEval-S **245→729**。SDK 组装含 SQLite 定位查询，P95 分别 **3.73／11.83 毫秒**。端到端召回、重排与首 Token 待测。24 的 **357** 项 SDK／HTTP、**141** 项评估测试及 Ruff F 检查通过。

从 PersonaMem-v2 四份已接触公开开发历史中，每份按固定散列取三题。抽样不读取问题标签或历史胜负。相同 Qwen 原生答题 **12/12** 对共同有效，候选 **4/12**、同期原交付 **3/12**、同题归档原生 MemOS OSS **3/12**。候选相对两组均为 **1 胜、11 平、0 负**，共 **24/24** 次生成核验，墙钟 **27.30 秒**。LongMemEval-S 从六份历史按固定散列选题，原生 **6/6** 对共同有效，候选与原交付均 **6/6**、逐题同分，同题归档原生 MemOS OSS **5/6**。全部 **24** 次有效生成收件核验通过。原交付的一个裁判请求超时后在相同输入下恢复，含回退重试与共享准入的墙钟 **285.49 秒**。这两项沿用各自历史预算，作为跨任务开发筛选。Advanced 默认维持现有装配。

一份冻结的 PersonaMem-v2 请求经真实 SDK 与回环 HTTP 从相同 SQLite 副本查询，原交付与候选分别逐字重现各自的 **60** 和 **79** 条证据。两路的版本、顺序、原文和预算逐项一致，显式空引用集均返回空。

24 的 `dialogue-pair-budget-bJrYhVgP/` 保存原件。`offline.json` SHA-256 为 `e69cb75b8604317bb487acce55a7b5d087859f6d71b6f6f51c7f9d6e32bc42f0`，`sdk-parity.json` 为 `3eb62258bb577454a1fd40792de56dac88029f1b37abab69296b84f43ac0e7bc`。Persona 冻结计划 `plan.json` 为 `b8915f6d8d859b64968fc232c2c9dbca4c79ccd0aab2c23a3960fe3e81899898`，独立原生判分 `independent.json` 为 `73e4364cdb4ff8670a097695afba0b8390719a51bf9830c2d3cadc42ddb9fd59`。LongMemEval-S 原生复核 `longmem-independent.json` 为 `0eb38b036068dd570b1623e6ceb182f83e458491a58954b6f5816959e835fc0a`。SDK／HTTP 复核 `sdk-http.json` 为 `af8699daa8fb992503082df085e1f07806edda863bd78b50829e678801691e4c`。

#### 完整公开前缀的相邻发言联合排名复验

在 24 扩大至原来四份 PersonaMem-v2 的全部 **109** 题，以及 LongMemEval-S 原 **30** 份公开历史的全前缀。按归档题序固定范围。在正式 SDK 的 `speaker_pair_rank.compose` 中重开各历史精确版本，逐题检查入模与前轮冻结实验一致。同一网关和原生判分下，仅当实际交付及请求一致时复用既有回答。两项分别使用公开开发归档的 48,000 和 60,000 字符预算。

| 原生面板 | 共同有效 | 联合排名 | 原交付 | 同题原生 MemOS OSS | 联合排名相对原交付胜／平／负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 109/109 | 54/109 | 54/109 | 59/109 | 5／99／5 |
| LongMemEval-S | 30/30 | 25/30 | 25/30 | 24/29 | 0／30／0 |

PersonaMem-v2 新发候选 **97** 次，**97/97** 次有效收件，复用候选小样 **12** 次和逐题已核验的原交付，墙钟 **120.73 秒**。相对同题 MemOS OSS 落后 **4.59 个百分点**，**8 胜、88 平、13 负**。四份历史中，候选相对原交付的净变化分别为 **−2、−1、0、+3** 题。事后标注核对中，5 道由错变对的题有 2 道补到了完整标注原话。5 道由对变错的题中，原标注原话的覆盖逐题保持相同。两臂同时改变选材和顺序，不能把这些变化单独归因于其中一项。

LongMemEval-S 复用原交付 **29** 份、新跑 **1** 份，复用候选 **6** 份、新跑 **24** 份。原生复核 **120** 次答题与裁判交换，含复用，墙钟 **230.82 秒**。在与原生 MemOS OSS 共同有效的 **29** 题上，候选及 MemOS OSS 均为 **24/29**，**2 胜、25 平、2 负**。扩大复验未观察到相对原装配的总分提升，联合排名保持选配。端到端召回和首 Token 未新增采样，最终留出保持封存。

Persona 的 24 原件位于 `persona-pair-rank-native109-zCjEQ2EZ/`，`plan.json` SHA-256 为 `0824240bfcf94f9d70bed8b70d953a69ba6264d360ce1d3c7bc3fa93d17026a7`，`independent.json` 为 `0e846f2f8da12f4e722206af38e45ce8d7ff66b78d60161c28fab6aa72a45451`，`answer-coverage-attribution.json` 为 `6c43b66b63298ad90f52846bc64857b1128a26325d273ea7e887b4e65905185c`。LongMemEval-S 原件位于 `longmem-pair-rank-native30-xOORCUjQ/`，`longmem-plan.json` 为 `d77455e6d82dc49200b2d20e16363bc2244270ec7090a56246ef2a92957d2c2a`，`longmem-independent.json` 为 `f816ebeffbfe9c3692867396a3aa7621ca8fed5114c795cd4a7c65547db13455`。

**拆开选材与呈现顺序。** 对上述全部 **5** 道改对和 **5** 道退化题做正交回放，分别固定原交付集合或联合排名选出的集合，再按原排名或联合排名呈现。两条新分支只换顺序或只换集合，各自保留相同的引用、版本和区间，沿用同一 48,000 字符预算、模型和原生判分。两条原分支的请求和响应从完整前缀复验复用。

| 十道发生判分变化的开发题 | 原集合、原顺序 | 原集合、联合顺序 | 联合集合、原顺序 | 联合集合、联合顺序 |
| --- | ---: | ---: | ---: | ---: |
| 联合排名原先改对的五题 | 0/5 | 1/5 | 3/5 | 5/5 |
| 联合排名原先退化的五题 | 5/5 | 2/5 | 2/5 | 0/5 |
| 合计 | 5/10 | 3/10 | 5/10 | 5/10 |

**10/10** 题四臂有效，**20/20** 次新生成全部核验，墙钟 **12.39 秒**。五道收益题中，两道靠换集合即可恢复，两道需同时改变集合和顺序，一道任一调整都能恢复。五道退化题中，一道只换集合即退化，一道只改顺序即退化，两道任一调整都会退化，一道两项叠加后退化。保留原顺序能挽回两道退化，也会丢掉两道原收益。这是对已知翻转题的归因，样本不参与独立验证，Advanced 默认维持现有装配。24 目录 `persona-pair-rank-factorial-mYo37TIb/` 的冻结计划 SHA-256 为 `c2fa742d3766fb97dc9a5a77a428cf8bfe78f1285c907a8fb41e434fb209756e`，独立复判为 `3aafb33c1124ccd60cd0894ea4144a326f5397d406e57f2c319e49e8312aad73`。

### 加宽预算落选短名单的 Persona 复验

24 从四份已接触的公开开发历史逐题复原 109/109 份已核验的 Advanced 原交付和原生 MemOS OSS 判分。短名单只使用因字符预算落选、整条正文可从同空间精确来源版本读回、且原交付中没有直接选取的来源。每种方法最多 32 条。交替混入的独立视角分别为上游融合排名、候选内查询词的逆频率得分。模型问题和历史正文参与选材，标注仅用于选材冻结后复算。

| 32 条上限 | 93 道可定位题中覆盖的 126 条漏交原话 | MemOS OSS 独胜题中的 31 条漏交原话 |
| --- | ---: | ---: |
| 按原组装顺位 | 33/126 | 6/31 |
| 与上游融合排名交替 | 36/126 | 4/31 |
| 与稀有词匹配交替 | 31/126 | 7/31 |

这些数字衡量候选进入短名单，实际交付在后续配对中核验。每题可选原话中位数 154 条，三种短名单合计计算 P95 **7.11 毫秒**，只计离线计算，排除持久化回读和模型等待。组装顺位臂的独胜题覆盖 **6/31** 与此前所有未交付引用队列的 **5/31** 对应两个分母定义，前者在限制 32 条之前先过滤为字符预算落选的完整来源。

每份历史按固定摘要取三题，共 12 题。沿用同一 Qwen 27B、时序原话、原生选项和判分。两组共同保留原交付前半、派生事实及其原话，释放同一批至多六条尾部原文，只切换边际选择器能看到的候选范围。两组最多追加三条完整原话，保留原格式，整个输入不超过原交付长度和 48,000 字符、160 条上限。选择器使用同一提示；候选大小中位数 **26.5→139.5** 条。共 12/12 对有效，两组各 **4/12**，逐题一致。冻结原 Advanced 为 **5/12**，两候选均 0 胜、1 负、11 平，差 **−8.33 个百分点**。同题原生 MemOS OSS **4/12**，3 胜、3 负、6 平。两组之间有 5 题改变了入模正文。

11 道能定位标注的题共漏交 15 条原话。两组各把 **2/15、15/15** 条放进选择器输入，最终交付均为 **0/15**。宽候选在六道原 Advanced 错题把 10 条漏交原话交给选择器，均未被选中。另有宽候选选了但实际放不进总预算的两条，两条都不是这些漏交原话。该轮证据把缺口定位到本选择器的判断，扩大候选单独没有修复它。24 次选材和 24 次原生作答全部核验，墙钟 **32.74 秒**。选择器墙钟 P50/P95/P99 分别为 **3.94/5.78/5.78 秒**、**3.99/5.94/5.94 秒**，包含共享网关准入，未测整条在线召回或首 Token。

24 原件位于 `$B/receipts/persona-shortlist-diversity-IjH90isQ/`。109 题离线 `verified.json` SHA-256 为 `6c1b5d59891281b2a4dd0aa5a3016886ee9fbd45b277e4f398cec02041673976`，宽度原生配对 `width-independent.json` 为 `fde3298c6659d5b1cbd16258414ef6a636f47eb80fcfe440ac887ba889f8c678`，逐题选材归因 `width-selection-diagnostic.json` 为 `7447e6831760e2c017844f5302cdff5029ee1c2edc17383727ad62758eb84224`。对应脚本为 `shortlist.py` 和 `width.py`，后者的 `audit` 模式重新构造实际提示和原生判分。两种候选方案均未进入 Advanced。


#### 仅交付标注原话的诊断

回到先前四份公开开发历史里原生 MemOS OSS 独胜、且原 Advanced 漏交原话的 13 道题。重新核对精确来源和说话人，将全部标注原话按原历史顺序交付，去除其余正文。保持同一 Qwen、原生题面与判分。**13/13** 对有效。仅交付标注原话答对 **9/13**，原长上下文补回同样原话 **7/13**，两臂 **3 胜、1 负、9 平**。原样重答 **0/13**，历史原生 MemOS OSS **13/13**。实际入模上下文字符中位数由长上下文补回组的 **47,105** 降到 **1,851**。13 次新答题全部核验，耗时 **15.76 秒**。与补回组相比有三个恢复，也有一个退化，支持继续验证紧凑交付及所需背景的取舍。四道题在短标注上下文仍答错，说明只增加原话覆盖也有局限。

这一诊断使用公开标注提供确切位置，并从已知错题取样，属于因果排查。下一项产品评估优先固定同一个无标注选材结果，比较紧凑交付与带背景交付的实际答题差异，再轮换不同完整开发组并跨任务检查退化。24 复跑入口为同目录下 `annotation_only.py`，`audit` 模式复算原生判分和原话对应关系。`annotation-only-independent.json` SHA-256 为 `a867d87fe4e031e3417cc01546e8b9da8f51572e30718875090b37a3827e4cbe`。


### 用离线引文与检索线索重排原话

按冻结散列从四份已接触的 PersonaMem-v2 公开开发历史中选两份，使用完整的 **421** 个来源版本与全部 **56** 道原问题。归档 Advanced 为 **29/56**，同题原生 MemOS OSS 为 **32/56**，差 **−5.36 个百分点**。后台 Qwen 27B 仅看到历史来源和发言人，逐条提议一段连续原话及一个简短的检索描述。按来源 ID 查回正文并核验引文区间，模型提案里同一来源的不同有效结果均弃用。**58/58** 个形成批次取得有效收件，含一次已核验的原请求复用，保留 **161** 条线索，过滤 **39** 条无效或有歧义的提案。

固定原组装候选、原问题、**48,000 字符**和 **160 条**预算。额外排序最多使用 BM25 排在前面的 **24** 条线索，按倒数名次与原排序融合。逐字引文与检索描述共享同一批来源和原文区间。最终只交付原候选里的原话和既有派生证据，检索描述只参与打分。逐题复现 **56/56** 个原交付并冻结两个对照，之后才统计标注。

| 同一组合法候选 | 完整标注原话 | 相对原交付新增／挤出 | 本地打分和组装 P95 |
| --- | ---: | ---: | ---: |
| 原交付 | 87/158 | — | — |
| 逐字引文排序 | 92/158 | 10／5 | 3.28 毫秒 |
| 检索描述排序 | 89/158 | 7／5 | 2.51 毫秒 |

独立回放 **56/56** 份请求的覆盖和变动计数一致。本轮排序与组装不需要生成请求，计时不含原检索、远程模型和首 Token。三臂沿用原生 Qwen 答题模板、可见选项和判分。正式留出保持封存。

在 **71** 次原本漏交的标注原话中，**71/71** 已有同版本完整候选，**23/71** 形成了带有效引文的检索线索。其中用户发言为 **17/39**，助手发言为 **6/32**。当前问题与逐字引文有词面交集的为 **19/71**，与生成的描述有交集的为 **9/71**。这两项分别度量形成供给和词法匹配。阶段复核 `reach.json` SHA-256 为 `17cabc4fda56d42de3507210895e9f9a57a0504736f80092a814eecdc62ad510`。

**原生结算。** **56/56** 对共同有效。两条候选规则均改变了全部答题上下文，共 **112/112** 次新增收件，通过独立原生判分。原交付与 MemOS OSS 的同题收件按原始请求复核。

| 交付顺序 | 答对 | 相对同题原交付胜／平／负 | 相对同题原生 MemOS OSS 差值 |
| --- | ---: | ---: | ---: |
| 原交付 | 29/56 | — | −5.36 个百分点 |
| 逐字引文排序 | 30/56 | 4／49／3 | −3.57 个百分点 |
| 检索描述排序 | 29/56 | 2／52／2 | −5.36 个百分点 |
| 同题归档原生 MemOS OSS | 32/56 | — | — |

逐字引文相对检索描述 **4 胜、49 平、3 负**。两份历史中逐字引文相对原交付分别 **+2、−1** 题，检索描述分别 **−1、+1** 题。两组生成含共享准入和网络的作答 P95 分别为 **1.95／1.68 秒**，新增答题墙钟 **114.39 秒**。结果仅支持在公开开发历史继续复验逐字索引，现有两组候选作为开发试验。独立判分 `native-independent.json` SHA-256 为 `23484f2d7947f07386be2c9401b124444fd5ee98cba1eb1522e88d214bc1b88d`。

24 原件位于 `$HOME/best-memory-eval/receipts/persona-source-search-cues-native-X3S9QVjp/`。后台计划 `plan.json` SHA-256 为 `2ddbd23e584598adcc12583abffedcf4f46fafc231e9fa03d904b8ef2366b786`，`offline-proof.json` 为 `c65135b80462d758df097f140f7763d9cba6531b8c1b7cfe8dc782e839ac452d`，原生答题计划 `answer-plan.json` 为 `be6f7102b0a61ecbf39d567dd39bc23565b91a107fca9da5c04a34b73935d873`。独立重放位于 `persona-search-cue-offline-recheck-wMaQCbI3/`，`offline-proof.json` 为 `fdcd4883caaf3a20257436207326b4e4f2ec1391cb34bcf6df4240deaec1770a`。答题后可在 24 执行 `bash "$D/run-native.sh" audit` 复算原生判分。

### 用来源可回答的问法参与排序

在 24 从两份与前轮组装消融不重合的公开开发历史复用全部 **437** 条原始发言与 **53** 道原生问题。后台 Qwen 27B 每批只见公开来源、角色及由 SDK 断句得到的原文段号，逐条提议一道可由对应原文回答的检索问法。校验精确来源版本、句段坐标和每源唯一约束。48 批均核验返回模型，共保存 **203** 条绑定原文区间的问法，另有三项同源重复提案被丢弃。形成耗时 **49.75 秒**。原生问题、标准答案和官方标注均不参与后台形成。

同一 Conan 服务编码每条问法和它的对应原句。两条新通道使用同一批来源，逐题只从原装配已准许进入组装的来源中比较两种编码。核对每个旧候选的来源版本和授权区间，按相同规则把向量前 24 名与原排名用 RRF 融合，行数上限和费用不变。最终只交付原候选里的精确原文及已形成的证据。19 批合计 **453** 个唯一向量均核对 Conan 响应名和 **1,792** 维度。归档两侧辅助配置与本轮的 Conan 配置摘要一致。批量向量用时 **5.07 秒**，没有单独模拟生产在线查询延迟。按归档 **48,000 字符、160 条**上限逐字复现全部原交付。候选短句融合与组装的离线 P95 为 **5.51 毫秒**，首 Token 与完整线上召回时间未测。

| 公开开发历史 | 共同有效 | 归档 Advanced | 原句向量 | 检索问法向量 | 同题归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 两份完整历史 | 53/53 | 25/53 | 24/53 | 24/53 | 27/53 |

问法相对原句向量 **2 胜、49 平、2 负**，相对归档 Advanced **0 胜、52 平、1 负**，与 MemOS OSS 相差 **−5.66 个百分点**。原句向量和检索问法均将完整标注原话覆盖从 **84/140** 变为 **85/140**。问法多补回两次原话，也额外挤出两次。原交付漏掉的 **56** 次标注来源都进入了组装候选，其中 **27** 次有可索引问法。问法通道将七次漏交来源提前，四次提前至少 65 位，另外 37 次的名次下降。归档对照的同题作答与评分已重建。两条新通道共 **107** 次尝试并收到 **106** 次已核验答案，一次同请求传输重试恢复。原生作答用时 **114.02 秒**，两臂含共享等待的 P95 分别为 **20.13、10.08 秒**。

**复核索引提示。** 独立一轮 Qwen 只收到合成问法、原文段及原角色。**203** 条中 **119** 条被判定可仅凭选中段落回答，**82** 条缺少足够信息，**2** 条改变了来源归属。对 82 条信息不足的问法，换用同版本完整来源做后置复核，**78** 条变为可回答，说明选中段落经常缺少完成问题所需的同来源背景。核验 **17** 个段落级和 **7** 个全文级 Qwen 收件。该质检由模型自动判定，原文句段合法与否仍由精确坐标检查。完整来源复核结果用于诊断，下面的过滤只按首次段落级判定冻结。

两条向量通道只保留同一批 **119** 条通过段落复核的来源，其他索引、排序与预算相同。**53/53** 对有效。过滤后的原句向量为 **23/53**、检索问法为 **24/53**，分别低于归档 Advanced **2** 题和 **1** 题。两条过滤通道各有 53 份不同于归档的上下文，完整标注覆盖为 **80/140、81/140**。相对原句，问法 **2 胜、50 平、1 负**。相对原始未过滤问法，过滤后的净得分相同。过滤轮另核验 **106** 份已完成答案、**107** 次尝试，墙钟 **118.12 秒**。继续保持 Advanced 默认。证据支持优先诊断关联原文范围和条件表达，当前的单段问法与过滤策略尚未显示原生任务收益。两份历史均是公开开发数据，原生竞品成绩沿用同题回执，最终留出封存。

24 的回执目录为 `$HOME/best-memory-eval/receipts/persona-answerable-query-dev-xbN784NL/`。`independent.json` SHA-256 为 `de7d3f00e1283cdb86b7a22c681ac6824203a3a939fb62eef6a0e1151f837adb`，`verified-hints/independent.json` 为 `6e36c5c0a17c632245f1fec064e253506cd5a40115c57d624a2e959f61d2ae85`，`rank-audit.json` 为 `a39d7762923da80f2ae9b89eaec469928be531c9b9583a14a3cf585926d0c0a7`。同目录保存各形成批次、可复核的向量收件、候选输入和答题回执。复算无需模型凭据。

```bash
D="$HOME/best-memory-eval/receipts/persona-answerable-query-dev-xbN784NL"
bash "$D/run.sh" answerable audit
bash "$D/run.sh" rank-audit audit
bash "$D/run.sh" cue-review audit
bash "$D/run.sh" cue-scope audit
bash "$D/run.sh" verified_answerable audit
```

### 形成更正与条件关系后共同召回原话

在 24 用两份公开开发历史的 **437** 条原始发言形成跨发言关系。后台 Qwen 27B 看到按原顺序、有重叠的 12 位置窗口。形成提案只提供两端来源号、关系类型和检索主题。受影响的一端须为后来出现的用户发言，两处引用都须能查回同一历史中的原始版本。正文沿用原候选全文。检索主题只参与 Conan 向量匹配。每道题最多选四组互不重叠的候选；两端均须已在本次请求的可见原文候选中。后台形成不读取原题、选择题选项或判分。

严格形成只收明确接受、拒绝、附条件接受和更正，**55** 个形成窗口找到 **2** 组相邻更正，没有非相邻关系。扩大范围到为同一件事补充条件、限制或消歧时，同一批窗口得到 **39** 组关系，其中 **27** 组来自非相邻发言。事后盲审只看原文和拟议关系，判断 **14/39** 组确有互补依据，非相邻组中为 **9/27**。盲审标签用于形成质量核查，原生配对使用预先冻结的全部提案。

同一组关系使用相同 RRF 候选加权。独立臂分别提升两端，归拢臂把两条原话在最早命中处按顺序相邻呈现，成组臂仅在两端共同放得下时交付。三臂均用同一原生 **48,000 字符、160 条**上限，候选来源、角色与版本保持不变。复现同题记录之后再作答。

| PersonaMem-v2 公开开发评估 | 共同有效 | 归档 Advanced | 分别提升两端 | 相邻呈现 | 完整组计费 | 同题归档 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 两份历史，严格决定关系 | 53/53 | 25/53 | 27/53 | 27/53 | 27/53 | 27/53 |
| 同两份历史，扩大到互补上下文 | 53/53 | 25/53 | 24/53 | 24/53 | 24/53 | 27/53 |
| 另外两份历史，严格规则复验 | 56/56 | 29/56 | 28/56 | 27/56 | 27/56 | 32/56 |

严格候选相对归档 Advanced **2 胜、51 平、0 负**，两处更正均来自同一份历史，收益在分别提升两端时已出现。相邻呈现影响 **30** 份实际入模正文，逐题判分一致；完整组计费和相邻呈现逐字一致。宽候选相对归档 Advanced **1 胜、50 平、2 负**。完整交付的命中关系由 **47** 次变为 **212** 次，完整标注原话由 **84/140** 变为 **83/140**。对应质量复核发现 **25** 条引文关系存在语义不匹配。组数和预算使用变化均需用原生答题验证。

严格规则在另外两份已接触开发历史上原样复验，**421** 条原话形成 **3** 组相邻关系。两轮的完整历史、用户、规范化题面及原生题单均无交集。分别提升两端相对该轮归档原交付 **0 胜、55 平、1 负**，归拢又增加一道退化，成组计费与归拢逐题同输入。两轮严格装配合计 **109/109** 对有效，原交付 **54/109**，分别提升 **55/109**，归拢和完整组计费各 **54/109**，归档原生 MemOS OSS **59/109**。盲审核对五组严格提案，其中三组明确有互补依据。

三个批次分别核验 **61、106、91** 次新增原生答题。严格初轮和宽候选各遇一次同请求传输失败并恢复；触发作用相同时，复用逐字相同的请求。形成墙钟分别为 **83.31、72.20、50.26 秒**。冻结候选取组和组装 P95 分别为 **1.23、2.41、1.45 毫秒**；新增答题含共享准入 P95 分别为 **8.03、4.02、2.87 秒**。完整线上召回及首 Token 未测。两轮未得到稳定收益，保留当前 Advanced。原生竞品沿用各自同题同协议归档，正式留出保持封存。

24 原件目录为 `$HOME/best-memory-eval/receipts/persona-linked-decisions-dev-zb1DtKi4/`。严格轮 `verified.json` SHA-256 为 `ff638cb8dc0e9cecf6332df422effc18ca11a101c5e3acc73fd6636db1adb529`，宽候选 `linked-evidence/verified.json` 为 `fd2a70714c551cacd407490b29868a2f7d42278414aae2c0734832eaf84921af`，不同历史严格复验 `strict-transfer/verified.json` 为 `3753061ac966fa9474d7d3e410c6964273ca3f4b61d1b79107e2aae135573497`。范围核对 `transfer-overlap.json` 为 `e238b1f51c3b9ed757626f135b92be4bc5294c84a879be047915f35feb77343e`。三轮均可离线复算。

```bash
D="$HOME/best-memory-eval/receipts/persona-linked-decisions-dev-zb1DtKi4"
bash "$D/run.sh" linked_replay audit
bash "$D/linked-evidence/run.sh" linked_replay audit
bash "$D/strict-transfer/run.sh" linked_replay audit
bash "$D/run.sh" scope-audit audit
```

### 对比整条原文与局部词法窗口

从同一批两份完整的 PersonaMem-v2 公开开发历史重建 **56/56** 份 Advanced 交付。保持现有授权候选、来源版本、原文和 **48,000 字符、160 条**预算。一臂按整条来源正文计算 BM25，另一臂按 **48 词**窗口、**24 词**步长计算，并以最高窗口分数作为整条来源的词法信号。两臂词项逆频率均按来源统计，前 **24** 条词法名次分别与原排名用 RRF 融合，再交给同一预算组装器。窗口用于排序，入模继续使用原来的证据正文。对照规则在看到标注前冻结，无新增形成、向量或重排模型调用。

完整标注原话覆盖为原交付 **87/158**、整条排名 **78/158**、窗口排名 **82/158**。相对原交付，窗口补入 **9** 次且挤出 **14** 次，整条排名相应为 **7** 和 **16** 次。两臂各有 **56/56** 份入模文本变化。离线同时计算两种词法排序与组装的 P95 为 **134.26 毫秒**，包含本地计算，原始在线召回和首 Token 另计。

另以独立的冻结计划保护原交付前 **36,000 字符**内的完整条目，在后段尝试补入至多三条由窗口评分选中且原交付未包含的已授权来源，再执行相同预算。范围与题单沿用前述实验。完整标注原话 **84/158**，较原交付补入 **2** 次、挤出 **5** 次。正式留出继续封存。

**PersonaMem-v2 原生复判。** 整条、窗口与原交付 **56/56** 道共同有效。原 Advanced **29/56**、整条 **27/56**、窗口 **26/56**、同题归档原生 MemOS OSS **32/56**。窗口相对整条 **1 胜、53 平、2 负**，相对原交付 **1 胜、51 平、4 负**，相对同题竞品 **5 胜、40 平、11 负**。新增 **112/112** 次指定 Qwen 27B 响应已复算原生判分。整条和窗口的答题等待 P95 分别为 **6.38／10.05 秒**，含共享准入和传输。复用归档的召回候选，完整 SDK 在线耗时和首 Token 另测。

保护前段后补入窗口命中的原话也复判 **56/56** 对，答对 **26/56**。相对原交付 **1 胜、51 平、4 负**，相对归档原生 MemOS OSS **4 胜、42 平、10 负**。两种窗口方案各有 **3/4** 道新增错误发生在标注完整原话的覆盖条数未变时。该计数无法确认原话身份或其相对位置相同。保护前段臂离线组装 P95 **40.60 毫秒**，新增答题等待 P95 **7.61 秒**，含共享准入和传输。

**迁移到 LoCoMo。** 在同预算的三个已接触公开历史中按固定摘要各选四题。使用同一 48 词窗口和 24 词步长规则，逐题核对原入模摘要，保留官方问题、裁判协议和历史对照。原交付与窗口组 **12/12** 对有效，均答对 **12/12**。原生 MemOS OSS 归档 **10/12**。候选 **12/12** 份入模发生变化。离线排序及组装 P95 **29.97 毫秒**，新增答题与判分墙钟 **51.56 秒**，独立核验合计 **24** 个原生答题交换。该小样两臂均满分，可用于检查退化。窗口规则尚未在两项任务上显示相对各自 Advanced 的收益。

**24 回执。** 以下目录均位于 `$HOME/best-memory-eval/receipts/`。每个目录的 `report.md` 是本轮入口，回执可离线重判，无需模型凭据。

| 开发消融 | 回执目录 | 原生冻结计划 SHA-256 | 独立判分 SHA-256 |
| --- | --- | --- | --- |
| Persona 整条与短窗口 | `persona-literal-window-rank-rMJuMW9F/` | `a1a9df5bcc9eef1c523b4505430ab6e6ee3e9b29f5a68c1c634efdcaa276e306` | `fc414348d691117430a7a637ec2b03c7670b1e0e1ac61a1a42ab786409d352e4` |
| Persona 短窗口补入后段 | `persona-literal-window-tail-Az6JigJe/` | `5f94d475721a28f238220fb1617732dd7efbd5e9720593e1f533794e72455938` | `6722360f8d821e0792dd55284fd3ae006a51a72067cfcbc9ebf9daa3d9cc0889` |
| LoCoMo 短窗口 | `locomo-literal-window-transfer-zWzYZxAH/` | `291661e6e1876a1ae08a53c97df48cd414ab40a2d44052417f5c79154cb59b6a` | `0c3d51c366970a1df653124d8f47c1d49926191a2bc9b99f9876a34b03f9e319` |

Persona 两个目录的原生计划和独立判分分别为 `answer-plan.json`、`native-independent.json`，LoCoMo 分别为 `plan.json`、`independent.json`。Persona 两个目录可执行 `bash "$D/run-native.sh" audit`，LoCoMo 目录可执行 `bash "$D/run.sh" "$B" "$D" audit`，其中 `B=$HOME/best-memory-eval`，`D` 指对应回执目录。第一份 Persona 回执附 `contrast.py` 和 `combined-audit.json`，后者 SHA-256 为 `5097d123dba168aa52f9e70c9b50bf92cab90b2ff60193f6f9f3a5f3a0b4ea6a`。

### 在同一原文底稿末尾核对依据和条件

24 上分别从两份已接触的 PersonaMem-v2 公开开发历史按固定题号与历史摘要取 **12** 题，再复用两份统一清单历史的 **6** 道已测题。逐字回读 Advanced 原交付，复算归档 Advanced 和同题原生 MemOS OSS 的作答交换与判分。每题在原生 **48,000 字符、160 条**预算内预留 **2,200 字符**。三种新交付共用同一原文底稿。一种只交付底稿，一种在尾部重复最多四段底稿中的原话，另一种对同样的原话标记依据、条件、备选或冲突。两种摘录的相对位置及字符数逐题一致。摘录只从底稿中已准许交付的来源回读，校验角色、来源版本、唯一连续区间和长度。选摘录的模型只收到问题和底稿来源。选项在原生答题时提供，标准答案和标注分别用于复判和事后诊断。

| 公开开发历史 | 共同有效 | 归档 Advanced | 底稿 | 底稿加摘录 | 摘录含条件标记 | 归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 两份公开历史 | 24/24 | 11/24 | 10/24 | 10/24 | 10/24 | 15/24 |
| 两份统一清单历史 | 6/6 | 2/6 | 2/6 | 2/6 | 2/6 | 4/6 |

三种底稿交付在 **30/30** 题上原生判分一致。主样本预留空间后的底稿相对归档 Advanced 为 **0 胜、23 平、1 负**。带标记的摘录相对 MemOS OSS，主样本 **1 胜、17 平、6 负**，统一清单 **0 胜、4 平、2 负**。保留现有 Advanced。在主样本中进一步按标注回看，**68** 次标注来源都能在组装候选找到，**36** 次完整入模。原生 MemOS OSS 独胜的五题，**16/16** 次标注来源已经进入组装候选，完整入模 **5/16**，这次摘录只触到其中 **1/16**。该统计衡量标注来源位置与区间，无法判断单条标注能否独立支持正确选项。结果优先指向同预算下的选材和组装。

30 次选摘录和 76 次新增答案均核对 Qwen 27B 收件。两份样本的选摘录等待 P95 分别为 **17.60、15.15 秒**，含共享生成准入，批次墙钟分别为 **126.345、61.088 秒**，并行运行。共 **48** 段摘录通过；23 段越过长短限制、14 段无法逐字回读、1 段重复同一来源，均未送入最终答案。修正答题适配器将结果容器传错类型后重跑，初次中断的调用日志保留，不计入配对结果。没有测量完整 SDK 召回或首 Token。归档竞品本轮未重建索引或重跑，最终留出保持封存。

回执在 24 的 `$HOME/best-memory-eval/receipts/persona-grounded-notes-dev-qxSR0NHu/`。主样本 `audit.json` SHA-256 为 `b114f83872b4c79859c09be1fcd9781ce0092bafe7a883299be493495b20243f`，统一清单 `transfer/audit.json` 为 `181c90e9493537c6480e18193f275309012a3977c6ee71296a40d4b8fbc64a80`，组装阶段 `stage-audit.json` 为 `fe8b7162830baef807a322c723a9c1aa898d18b8e1fb163ef8c2cd87ed037d44`。在 24 可离线复算。

```bash
D="$HOME/best-memory-eval/receipts/persona-grounded-notes-dev-qxSR0NHu"
bash "$D/run.sh" audit
bash "$D/transfer/run.sh" audit
bash "$D/stage-audit.sh" audit
```

### 缩短重复角色标签后补入完整原话

24 在两份已接触的 PersonaMem-v2 完整公开历史上核对 **56/56** 份原生交付。**158/158** 次标注来源进入组装候选，**87** 次完整交付。其余 **71** 次均因字符预算落选，当时剩余预算中位数 **22 字符**、来源排名中位数 **132**。原生 MemOS OSS 独胜九题有 **30** 次标注，缺少的 **15** 次同样全因字符预算，剩余预算中位数 **16 字符**、排名中位数 **156**。

对照保留归档原格式。简写组把 `user`、`assistant` 按固定说明分别渲染为 `U`、`A`，保留原话、时间、证据身份和顺序。追加组使用同样格式，先固定简写组，再按原排名用实际剩余费用追加因字符预算落选且能完整放入的来源。两组都使用原来的 **48,000 字符、160 条**上限，不移除原已选的 **3,561** 次证据，不更改召回和重排。冻结后才核对标注覆盖。

| 公开开发历史 | 共同有效 | 归档 Advanced | 只简写角色 | 简写后追加 | 归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2，两个完整历史 | 56/56 | 29/56 | 29/56 | 29/56 | 32/56 |

简写总共释放 **21,102 字符**，单题中位数 **380 字符**。56 题均可追加完整原话，共 **128** 次，其中两次是标注原话，完整覆盖 **87/158→89/158**。只简写相对归档 **1 胜、54 平、1 负**，追加相对只简写 **0 胜、56 平、0 负**。追加相对原生 MemOS OSS **6 胜、41 平、9 负**，少 **5.36 个百分点**。新增 **112** 次正式答题及 **4** 次原样抽查均核对 Qwen 27B 收件，抽查同题判分全部一致。原生作答墙钟 **65.817 秒**，简写与追加的答题 P95 各为 **2.47 秒**，含共享准入。离线渲染和补入 P95 **1.00 毫秒**，完整在线召回和首 Token 未测。

同一规则在 **30/30** 份 LongMemEval-S 冻结公开开发交付上复算，原 **2,060** 次时间戳与原话完整保留，节省 **8,790** 字符（每题中位数 **296**），补入 **61** 次来源。从其中已有原生对照的开发历史中按事先固定的摘要取八题，在原 **60,000 字符、160 条**预算下完成 **8/8** 对原生复判。实际补入 **16** 次完整来源。归档 Advanced、简写及追加逐题同分，均 **6/8**。同题归档原生 MemOS OSS **6/8**，双方各胜一题。新增 **16** 次答题与 **16** 次裁判均核对收件，运行 **101.71 秒**。简写与追加的作答网关 P95 为 **25.61／64.63 秒**，各八次，完整召回与首 Token 未测。

同预算诊断将每条落选原话的费用与原选材前缀逐位核对。在保持该位置之前的已选证据不变时，**40/71** 次需要至少提前 65 位才有足够字符，原生竞品独胜的漏交原话中为 **11/15**。全部漏交的排名缺口中位数 **74** 位，竞品独胜组 **93** 位。只按同批原始来源中出现不足或等于八分之一的题面词做匹配，独胜组仅 **3/15** 次漏交含有这种词。缩写、末尾回填及只调小范围排序对这个缺口的作用有限。Advanced 默认保持现状。已冻结另外两份已接触的公开开发历史（**437** 次原始发言、**53** 道问题），候选方向是后台从合法原文生成可用于检索的问法，正式交付仍回读原版本。该范围与本轮 Persona 组装实验按整份历史隔离。最终留出继续封存。

24 的原件为 `$HOME/best-memory-eval/receipts/persona-budget-composer-dev-6tZS4Xs0/`。`stage.json` SHA-256 为 `a3d2f0935c54d7243e6eeb94adf5c9b8d096de6ebc670d4f350507997f90b7ef`，Persona 的 `audit.json` 为 `69a7e7353d8f11abcef3d1c4c43f9479ff9373dc22fccb1a3a4ecfa00745fe72`，LongMemEval-S 的 `longmem-native-audit.json` 为 `a0fbb974957e056aa408055e07a74d7a51a785268561dff39754c263d6de27c4`。排名缺口的 `budget-pressure.json` 为 `ecc8e18039bf7db9c9917f3b9caedc697ed6a00eb7f801a610d1a0ba9d3070c5`，下一轮公开开发历史清单 `formation-preflight.json` 为 `7c9fdd71be7592d3958e0dae414bfb186470a97c45934ce4eb3be1f119a61d6b`。复算无需模型凭据。

```bash
D="$HOME/best-memory-eval/receipts/persona-budget-composer-dev-6tZS4Xs0"
bash "$D/run.sh" stage
bash "$D/run.sh" pressure
bash "$D/run.sh" compact audit
bash "$D/run.sh" longmem
bash "$D/run.sh" longmem-native audit
```

### 以已入模原话辅助尾部重排

24 从四份已接触的 PersonaMem-v2 公开开发历史各按固定摘要取十题。第一轮与复验轮的两份完整历史互不重叠，留出未使用。原 Advanced 的 **40/40** 份实际交付逐字复现。两条实验臂复用排序后的合法候选、原生 Qwen 27B、同一 alime 模型清单以及 **48,000 字符、160 条**上限。

两臂都保护前八条、所有派生证据及其来源、显式交付组。只在至多四条独立末端原话和此前未交付的前 24 条独立原话中重选。一臂仅把原问题送给重排器，另一臂额外提供前八条中首条与问题有词面交集的完整原话。重排器收到的候选及顺序相同，选材后保留原有入模条目的相对顺序。标准答案、官方标注和原生判分未参与挑样或选材。原 Advanced 和原生 MemOS OSS 使用同题归档收件，逐条核对请求和评分。

| PersonaMem-v2 公开开发 | 共同有效／计划 | 原 Advanced | 只用问题重排 | 加已入模原话重排 | 同题原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 两份首轮历史 | 20/20 | 7/20 | 8/20 | 8/20 | 7/20 |
| 另两份完整历史 | 20/20 | 10/20 | 10/20 | 10/20 | 10/20 |
| 合计 | 40/40 | 17/40 | 18/40 | 18/40 | 17/40 |

两条实验臂在 **39/40** 道题的入模正文不同，原生判分逐题相同。两条臂相对原 Advanced 均 **1 胜、39 平、0 负**，相对同题原生 MemOS OSS 均 **3 胜、35 平、2 负**。差值均为 **+2.50 个百分点**。唯一相对 Advanced 新答对的题，两种重排各补回同一条完整标注原话。额外提供原话未带来原生答题收益，首轮两种重排共有的改进在复验轮未再次出现。

86 次完整标注原话，三臂分别交付 **47、48、46** 次。原 Advanced 漏交的 **39** 次中只有 **13** 次进入候选池。只用问题的重排比原版补回 **3** 次并丢掉 **2** 次。加已入模原话补回 **1** 次并丢掉 **2** 次。该样本的证据缺口主要发生在进入这次有界重排之前。继续保留 Advanced 默认，终止添加单条原话进行尾部重排的实验。

两轮共核对 **80/80** 次 alime 收件、**2,240** 个评分项，以及 **77/77** 次新增 Qwen 答题收件。第一、第二轮的重排服务调用 P95 分别为 **529／551 毫秒**和 **496／499 毫秒**，每臂每轮 20 次。两轮新增作答各用 **28.76、29.95 秒**。本次复用冻结召回，完整在线召回和首 Token 未测。

| 24 回执目录 | 冻结清单 SHA-256 | 独立复判 SHA-256 |
| --- | --- | --- |
| `persona-anchored-tail-Ep9VWWsv/` | `987738dcb0db83d9246d4873bea31c446dfac4b479c5c235762588132c9d356f` | `0658dfa1fcc5b4ce9d3fc94528bac9109c4bbf59443ffc420731ac70286089a7` |
| `persona-anchored-tail-transfer-UkdlReKR/` | `5912132a10fad0b5a82b4db5880452e3d645a378695b02effe06cf560f96561d` | `0312b8e6786c9611ed9e002dbe29c7d737cba8449b092904abf13654b65787cf` |

目录均位于 `$HOME/best-memory-eval/receipts/`。从各自的 `report.md` 可定位实际生效方案、逐题入模正文、alime 收件、模型答案及原生评分。运行 `bash run.sh audit` 可离线复算，两个目录的复算报告都与原生结算逐字一致。逐题上下文索引 `context-artifacts.json` 的 SHA-256 分别为 `efff09335ccfd6bc66c082d8b84260d1512f60b410271b60f42f50b3f0c375c2` 和 `7b60318d73539b961490606c0e5958c97f6bc8a708fcf3d4b15c47cb2026908e`。

#### 保留原交付主体后扩大尾部重排范围

复核上轮 40 道 PersonaMem-v2 公开开发题，原 Advanced 未完整交付的 39 次标注原话中，13 次出现在窄候选池。另 26 次均已检出且进入组装，均因字符预算落选，按组装前顺序在第 **64–243** 位。这批样本的缺口出现在选材环节。

保留上轮隔离的两组完整历史、原交付主体、同一题单、Qwen 27B 原生作答和 **48,000 字符、160 条**预算。仅比较相同剩余预算内的窄候选与完整候选。窄版可重选四条独立尾部原话及前 24 条未入模原话，完整版可重选同一尾部及全部已获准的完整原话。两版使用同一套原问题评分与挑选顺序。每题至多重选四条。完整候选分批取得 alime 分数，窄版用其中相同候选的实测分数，隔离评分批次差异。40 份窄版实际输入均逐字匹配上一轮，39 份复用该轮核验答复，一份继续沿用原 Advanced。原生 MemOS OSS 复用同题收件。

| PersonaMem-v2 公开开发 | 共同有效／计划 | 冻结 Advanced | 窄候选 | 完整候选 | 同题原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 首轮两份完整历史 | 20/20 | 7/20 | 8/20 | 6/20 | 7/20 |
| 另两份完整历史 | 20/20 | 10/20 | 10/20 | 10/20 | 10/20 |
| 合计 | 40/40 | 17/40 | 18/40 | 16/40 | 17/40 |

完整候选逐题改变实际入模，相对窄版 **0 胜、38 平、2 负**，差 **−5.00 个百分点**。相对原 Advanced **0 胜、39 平、1 负**，差 **−2.50 个百分点**。相对原生 MemOS OSS **2 胜、35 平、3 负**，差 **−2.50 个百分点**。两道退化题中，一道失去窄版补入的标注原话，另一道无可用的标注出处供归因。

39 次漏交的标注原话在完整候选中均实际打分。86 次标注原话中，原 Advanced 完整交付 **47** 次，窄版 **48** 次，完整版 **46** 次。完整版较窄版补回 1 次、换出 3 次。扩宽新增打分的 26 次标注中，**24** 次单独放入受保护上下文仍满足预算。这 24 次里 **1** 次入模，其余 **23** 次在候选打分及逐条分配中落选。扩宽使模型看到了证据，当前重排与分配规则未能稳定留下互补原话。

两轮共核验 **81/81** 批 alime 回包和 **6,211** 个评分项。每轮完整候选的重排 P95 分别为 **2.734／2.604 秒**，各 20 次。评分包含两组并行调度与每题内分批串行。**40/40** 次新增 Qwen 原生作答收件均核验，实际作答每轮约 **12 秒**。此次耗时为冻结候选的真实评分及作答，完整在线召回和首 Token 未测。尾部全量重排不晋升 Advanced，最终留出仍封存。

24 的 `$HOME/best-memory-eval/receipts/persona-wide-tail-PQmxbXXQ/report.md` 提供两组逐题输入、模型收件、评分与预算。两组的 `bash run.sh audit` 均复算出与原生结算逐字相同的报告。

| 回执子目录 | 冻结清单 SHA-256 | 独立复判 SHA-256 | 单条适配核对 SHA-256 |
| --- | --- | --- | --- |
| `discovery/` | `5eedb1eb6ba10d1eec660dedd879ffeef865e3307ea8b148e88332254ea67460` | `d68025c8566ad90d200c2355e96533aede148946ee4eec3b68dded5d2e1fdb84` | `09364938c552c0039926d0f16c3f92ec9763853cbcb17d50905186f6fac1f708` |
| `transfer/` | `3c673d9f9658a8a89786a2234b07415b231325c13f515973a93908865694e0f8` | `4d54de38dcf834bd515553a981dc9c23870d50af3c650068aa6fe305c579e17c` | `4c64f6e5ad4e655d2b6389ff2891ad4143f9cd416b9a7682f27e0afcd45e2e8f` |

### 按整对相邻原话分配预算

`c4ea50ae` 增加可选 [`atomic_speaker_pair.compose`](../docs/guides/retrieval.md#让相邻的两条原话一起竞争预算)。按原有的倒数名次计算两条原话的共同顺位，按最终位置整组核算字符与条数。两端放不下时整组跳过，后续独立原话可继续竞争预算。完整组交付使用精确版本引用和组内顺序，最终来源撤回和保留策略沿用 SDK 的复核。该关系由宿主提供的角色及同会话连续序号确定，无法单独证明回答、采纳或确认。

24 通过 **369** 项 SDK／HTTP、**144** 项评估测试及改动文件的 Ruff F 检查。真实回环 HTTP 与同 SDK 实例在 **6/6** 种场景逐条一致，覆盖完整对、字符不足、条数不足、窄引用集、空引用集与其他空间。全仓 Ruff F 另报原有 `benchmarks/travel_full_context_control.py` 的未使用导入，本次修改范围内检查通过。

在前两轮已经固定的 **40** 道 PersonaMem-v2 公开开发题上，使用同批合法候选和实际位置开销逐字重建原交付。比较仅联合排序和原子成组，其他选材优先级、同一 Qwen 27B、**48,000 字符、160 条**预算及原生判分维持一致。两组各含两份完整历史，互不重叠，原 Advanced 和原生 MemOS OSS 使用逐题核验的同题归档收件。最终留出未运行。

| 公开开发范围 | 共同有效／计划 | 原 Advanced | 仅联合排序 | 原子成组 | 同题原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 两份首轮历史 | 20/20 | 7/20 | 7/20 | 6/20 | 7/20 |
| 两份复验历史 | 20/20 | 10/20 | 8/20 | 9/20 | 10/20 |
| 合计 | 40/40 | 17/40 | 15/40 | 15/40 | 17/40 |

原子成组相对仅联合排序 **1 胜、38 平、1 负**，相对原 Advanced **0 胜、38 平、2 负**，相对原生 MemOS OSS **2 胜、34 平、4 负**。相邻有效对的完整交付从仅联合排序的 **1,296** 对升至 **1,311** 对，只交付一端从 **102** 对降至 **0**。原 Advanced、仅联合排序和原子成组分别交付 **47/86、50/86、50/86** 次完整标注原话。相邻角色关系可以约束完整交付，但这里新增的完整对未提高总分。保留可选配置，Advanced 沿用既有默认。

原子选择相对仅联合排序在 **37/40** 道题改变入模，核验 **77/77** 次新增 Qwen 答题回包。两组实测联合排序／原子组装的 P95 分别为 **3.91／4.33** 和 **3.63／4.01 毫秒**，每批每臂 20 次，包含来源定位 SQL。原生答题分别约 **48.98／45.69 秒**。初次组装少数样本出现约 **53–57 毫秒**的长尾，首 Token 和完整在线召回待测。

同一 SDK 从 LongMemEval-S 30 份冻结公开开发历史逐字重现 **30/30** 份原交付。原子模式在 **30/30** 次组装中改变仅联合排序的输出，交付 **738** 个显式组。组装 P95 为 **20.53→29.90 毫秒**，原子模式 P99 **202.76 毫秒**。沿用该归档的 **60,000 字符、160 条**预算，只验证实际选材和开销，未重跑任务作答。

24 的 `$HOME/best-memory-eval/receipts/atomic-speaker-pair-9aGgMjps/report.md` 链接精确版本的候选、逐题入模、评分及日志。两个 Persona 子目录执行 `bash run.sh audit` 可复算与原生结算逐字相同的回执。真实 HTTP 的 `http-agreement.json` SHA-256 为 `03bf5014b3d214d758963796a8656684087f13978aa999c6625b8272d1be950f`。LongMemEval-S 的 `longmem/longmem-atomic-offline.json` 为 `87ba5b0f0e22698d66e282b3fc0745fcf3d8f96bd586ec073faa4b9d2af45017`。

| Persona 子目录 | 冻结清单 SHA-256 | 独立复判 SHA-256 | 成组、覆盖和组装耗时 SHA-256 |
| --- | --- | --- | --- |
| `discovery` | `0932f08b163cf3fe867e6a14db881f448f0b26ba824e4bdae095e570502f1e1f` | `6e539cb2d6ce10a67a2b8e5826469723428d59af921d744651989f2ba9c7d557` | `ea0ea21722b843faee7240e82f4fd863bd8c569b29e36a29852c25caf41bb5a6` |
| `transfer` | `1493621e6447a0c390d68d0371e2cacb3a000a9504478af2387731214113a56e` | `cf3c3917e86be49e5a5b02b6cb94334d42f6d587ea963e2bdddd4d1455627a86` | `2cfe43f8a5a5c2676f1d99d1b3ac8ddbbdb9c72102825a01ace32799e98568b0` |

### 固定核心证据后保留背景的原生配对

24 从四份已接触的 PersonaMem-v2 公开开发历史各按固定摘要选五题，与上一轮候选宽度和标注补回复验的问题不重合。用归档中的精确来源版本还原实际入模内容和输入摘要。只把问题及原 Advanced 已交付的完整条目送给同一 Qwen 选择器，最多选择六项、6,000 字符。模型仅返回编号，由宿主按实际渲染费用选材，并用原交付的相对顺序呈现核心证据。加背景臂在同一核心前缀之后交付所有其余原条目，正文总量与原 Advanced **逐题相等**。另取按原排名、同条数与同字符上限的紧凑对照。短证据两臂的实际字符数可以不同。

| 已接触公开开发集 | 共同有效 / 计划 | 原排名紧凑 | 模型选择紧凑 | 同一核心加背景 | 原 Advanced | 原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2，四份历史 | 19/20 | 6/19 | 8/19 | 10/19 | 11/19 | 10/19 |
| LongMemEval-S，三份历史 | 3/3 | 2/3 | 1/3 | 2/3 | 2/3 | 2/3 |

Persona 加背景相对紧凑 **3 胜、1 负、15 平**，净增 **10.53 个百分点**。相对原 Advanced **0 胜、1 负、18 平**，差 **−5.26 个百分点**；相对原生 MemOS OSS **2 胜、2 负、15 平**。紧凑与加背景的中位数分别为 **4,877、47,977** 字符。19 个有效选择请求中有五次空选择，由现有排名补齐；这五题的两个紧凑臂请求相同，逐题复用答复。20 次选择和 52 次新答题中，71 次收件核验通过，一次选择传输超时。批次耗时 **110.55 秒**，选择墙钟 P50/P95/P99 为 **4.20/19.48/92.05 秒**，包括共享准入及失败调用，未测整条在线召回和首 Token。

LongMemEval-S 迁移使用既有 48,000 字符、160 条的三份公开开发原生配对，保留原生作答和裁判协议。加背景相对紧凑 **1 胜、0 负、2 平**，与原 Advanced 和 MemOS OSS 均逐题持平。两个紧凑臂有一道逐字一致的请求产生不同判分。三次选材及十八次新增答题和裁判调用均核验；选择墙钟 P95 **2.64 秒**。原生答题和裁判墙钟 **84.65 秒**，包含共享准入。两项结果支持继续保留背景，选择器前置核心与全长背景的组合未改善原 Advanced。完整留出保持封存。

24 原件为 `$B/receipts/persona-direct-focus-aWqU6FQF/`。Persona 的 `independent.json` SHA-256 为 `e2cf9f468d129bb3c9d9d539e1a36b7f4fc6fee4e15d65711d0492febeca142d`，LongMemEval-S 的 `dialogue/independent.json` 为 `9042ad34ee91cad341836fa7052951c89705bfba96ee42c7bd2abe28eeb78ef1`。运行和独立复算入口分别为同目录 `focus.py`、`dialogue.py` 的 `run` 和 `audit` 模式。

#### 可选模型片段筛选的整轮截止时间

`8361e8e` 为现有 `model.passages` 增加 [可选整轮截止时间](../docs/guides/retrieval.md#控制每批片段数量)。达到截止时间时沿用进入筛选的候选及区间，已经完成的部分批次不会改变交付。调用方取消和模型自身异常按现有契约传播。24 通过 **325** 项 SDK／HTTP 测试、**130** 项评估契约和 Ruff。真实回环 HTTP 在受控 80 毫秒模型上交替跑 **12/12** 个同输入请求。配置 20 毫秒截止时间后，12 个等待均在 SDK 内取消，交付正文、引用及版本逐项一致，端到端召回 P95 **86.88→26.67 毫秒**。此数值为受控实验，真实网关和产品延迟另测。验证脚本及 `http-smoke.json` 位于同一 24 回执的 `deadline/`，后者的 SHA-256 为 `c28eb905720f4eb2f36ea8fa048ce9e7dd9f394a423026abff77a03a329caa82`。


### 保留完整交付时优先呈现模型选出的证据

24 从已复核的四份公开 PersonaMem-v2 开发历史冻结 **26** 道题。每题从原生回执的 SQLite 和正文文件复原实际入模，逐字校验原顺序。候选使用 `b427cc7` 的 `ModelEvidenceRanker`，在已经交付的证据里按原始问题选择最多 **6** 条可共同支持回答的证据。选择器只看到问题、原文和证据元数据。选中的条目放到前部，选中组和其余证据各自保留原有相对顺序。逐题保持精确引用、原文区间、完整正文、字符数和原生答题模板。实际预算均为最多 48,000 字符、160 条。两臂用同一 Qwen 27B 重答，保留同题已独立核验的原生 MemOS OSS 和冻结 Advanced。

| PersonaMem-v2 公开开发 | 共同有效 | 原序重答 | 选中证据前置 | 归档 Advanced | 归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 四份完整历史 | 26/26 | 11/26 | 9/26 | 11/26 | 15/26 |

前置相对原序重答 **−7.69 个百分点**，**1 胜、22 平、3 负**。相对原生 MemOS OSS **−23.08 个百分点**，**0 胜、20 平、6 负**。中位数每题 66 条证据，提名前移条数中位数为 6。**23/26** 题的实际输入顺序改变，所有胜负变化均来自这些题。唯一的独胜在一份历史，三道独负分布在另外三份历史。原序新答与同题归档 Advanced 判分逐题相同。Advanced 保持原顺序和装配，本轮无需扩大该重排实验。最终留出保持封存。

独立核验 **26** 个重排响应和 **52** 个原生回答。重排成功的样本含共享准入的 P50/P95/P99 为 **1.98／2.20／3.61 秒**。成功作答的 HTTP P50/P95/P99 从原序 **0.784／0.842／0.888 秒**到前置 **0.787／1.208／9.419 秒**。原序有一次约 **55.01 秒**的答题传输超时并在原题内重试。一次约 **55.02 秒**的重排传输超时使首轮有效数为 **25/26**，随后在同题、同参数下单独补跑。两段运行合计 **102.34 秒**，成功收件分位数不含上述失败调用。本轮未测真实线上检索、后台形成或首 Token。

原件在 24 的 `$HOME/best-memory-eval/receipts/persona-joint-order-BnsJYfNR/`。冻结清单 `plan.json` SHA-256 为 `62cc530c3e594d1fc9c648c0574b1c601953d652d69c6f79d5f2ca5a645b6aaf`。原首轮 `paired.json` 保留失败，恢复后的 `recovery/merged/paired.json` SHA-256 为 `2140f7d27d1f1a4b7aa9cfa9b9528564cd66376ff2a9ccfd1ae1e25db5237d39`，独立复算 `offline-check/verified.json` 为 `e8d0bf87822ecf9aa1fca68f9eb0d69074a47f70304c45abff0d00aabfa1d46f`。以原目录的 SDK 快照运行 `offline-check.py` 即可重建证据、重排请求和原生判分，无需模型授权。

### 固定证据后按真实回合标出摘录边界

24 使用六份已接触的 PersonaMem-v2 公开开发历史。四份来自 `385d231` 的 109 题原生回执，每份按固定摘要取五题；两份来自 `83aa9be` 统一清单的 32K 历史，沿用各自完整的三道已测题。冻结选样不读题型、对错或标注。逐项用 SQLite 的精确来源版本复原交付内容、发言人和原文区间。保留真正连续的回合，从同一连接和同一会话的可信序号确认相邻关系；在其它可替换的条目之前用换行代替一个呈现空格。两臂的正文、引用、顺序、逐题总字符数和原生答题模板一致，仍在 **48,000 字符、160 条**内。每题验证的来源位置中位数 **62**，原展示顺序中相邻且连续的证据对中位数 **0**，标出的边界中位数 **64**。

| 公开开发历史与 SDK 版本 | 共同有效／计划 | 原呈现重答 | 标出边界 | 同题归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: |
| 四份历史，`385d231` | 20/20 | 10/20 | 9/20 | 13/20 |
| 两份历史，`83aa9be` | 6/6 | 2/6 | 2/6 | 4/6 |
| 固定证据实验合计 | 26/26 | 12/26 | 11/26 | 17/26 |

相对原呈现 **0 胜、25 平、1 负**，差 **−3.85 个百分点**。相对同题归档原生 MemOS OSS **1 胜、18 平、7 负**，差 **−23.08 个百分点**。原呈现重答 **26/26** 题复现归档判分。统一清单中两道 MemOS OSS 独胜题的选项完全相同。唯一发生变化的题，首轮边界臂曾经读超时并用同请求重试。保持这道题两臂输入逐字不变，另交替顺序复判三次，原呈现 **3/3**、边界臂 **0/3**，均取得已核验回包。这三次是同一题的稳定性诊断，原配对分母保持 26。

首轮 **53** 次 Qwen 尝试取得 **52** 次核验回包，配对作答用时 **102.00 秒**。包含共享准入与重试的 P50／P95／P99，原呈现 **2.40／2.47／2.48 秒**，边界臂 **2.40／2.46／73.45 秒**。这轮复用冻结证据，在线召回和首 Token 未测。公开开发结果未显示收益，保留原呈现与当前 Advanced 装配。最终留出未使用。

24 原件在 `$HOME/best-memory-eval/receipts/persona-evidence-boundary-tUHBD94Q/`，入口 `report.md`。使用 `bash "$D/run.sh" audit` 离线重建原生输入与评分。冻结清单 `plan.json` SHA-256 为 `433ace8d8cfc0f5708a1c68fb8aa28ce051fc1d1c6bb31941ea7aea5cc4f0094`，`verified.json` 为 `e27d3e82b5fa128c31a3b1b516bbea5ba622394d43609cdcc0b4e5e7fc2eef80`。单题复判保留在 `discordant-01/` 至 `discordant-03/`。

### 固定证据后验证发言人归属提示

24 使用六份已接触的 PersonaMem-v2 公开开发历史。四份旧历史从 `385d231` 的原生回执按冻结摘要各取五道、排除上轮边界实验的题。另两份 `83aa9be` 统一清单历史仍使用原来六题，便于对照两道 MemOS OSS 独胜题。逐条从 SQLite 重建原文版本、片段、发言人和顺序。两臂使用相同的角色缩写、原文和证据顺序，一侧只解释角色，另一侧说明用户所陈述或确认的内容可作为偏好依据，助手建议作为备选。改动只在上下文头部，共差三个字符。两臂按相同 **48,000 字符、160 条** 上限，保留同网关的 Qwen 27B、原生答题模板及评分。选材不使用正确选项或判分。

| 公开开发历史 | 共同有效／计划 | 普通角色标签 | 显式归属 | 同题归档 Advanced | 同题归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 四份轮换历史 | 20/20 | 13/20 | 13/20 | 13/20 | 13/20 |
| 两份统一清单历史 | 6/6 | 2/6 | 2/6 | 2/6 | 4/6 |
| 合计 | 26/26 | 15/26 | 15/26 | 15/26 | 17/26 |

相对普通角色标签 **0 胜、26 平、0 负**。一题改选另一错误选项。相对原生 MemOS OSS **2 胜、20 平、4 负**，差 **−7.69 个百分点**。两道已知竞品独胜题逐字复现对应的错误选择。打开两份统一清单语义库，独立核对 **29/29** 条画像事实都由用户发言形成。两道独胜题合计交付 **45** 条用户原话、**63** 条助手原话和 **7** 个有用户原话出处的事实引用。该核对验证了角色归属和出处，用户约束的完整性及其与请求的匹配仍需另外验证。

允许一次同请求读超时重试，**53** 次尝试共取得 **52** 次已核验回包，批次作答用时 **77.71 秒**。含共享准入的 P50／P95／P99，普通角色标签 **2.45／2.47／2.47 秒**，显式归属 **2.45／2.88／72.95 秒**。这轮重用冻结候选与证据，在线召回和首 Token 未测。保留现行 Advanced，最终留出未使用。

24 原件为 `$HOME/best-memory-eval/receipts/persona-speaker-attribution-P6fYTGx6/`，入口 `report.md`，使用 `bash "$D/run.sh" audit` 复算原生评分。冻结清单 `plan.json` SHA-256 为 `826da9e0f8e6b936030071f720a9c1ea337d2a89dc76dbdddf88f9702e62fa13`，`verified.json` 为 `e12178b8cb858ad70208911668547b2a7e92e715c908d46d61818ac7f614838f`，`origin-verified.json` 为 `256e7afb007e7999e7a4cd720ffd8f708ebcd2678b188fbf411eab0189638030`。

### 形成带明确条件的历史请求

`3ea2271` 通过 [`request.criteria.review`](../docs/guides/formation.md#保存历史请求的适用条件) 从宿主选定的发言人提取同时写明目标和条件的连续原话。候选保存在经历层，对应的是当时的请求。源码复用批处理、逐字引文验证、来源版本、撤回和使用限制。24 上 **349** 项 SDK／HTTP 测试、**138** 项评估测试及改动 Python 文件的 Ruff 检查通过。SDK 回归从具名配置运行后台处理器，核对发言人、精确区间、召回和来源更新后失效。

24 从两份 `83aa9be` 的公开开发历史复制原 SQLite、正文和向量索引。两臂使用同一 Qwen 27B、Conan、alime、**48,000 字符、160 条**预算和原生评分；宿主使用同一套使用限制判定配置。旧 Advanced 的六份实际交付逐字复现原归档并重新核验评分。候选在不知道问题的后台处理中形成 **65** 条历史请求和 **33** 条使用限制。由于限制也会影响召回，再从相同原库构造一个对照，发布候选产生的同样 **16／17** 条限制，继续使用同一策略，以隔离请求经历形成的影响。

| 两份公开开发历史 | 共同有效／计划 | 正确 |
| --- | ---: | ---: |
| 原 Advanced | 6/6 | 2/6 |
| 只发布相同的使用限制 | 6/6 | 2/6 |
| 使用限制加历史请求经历 | 6/6 | 3/6 |
| 同题归档原生 MemOS OSS | 6/6 | 4/6 |

仅发布限制时逐题保持原判。加入历史请求经历相对同限制对照 **1 胜、5 平、0 负**，相对 MemOS OSS **0 胜、5 平、1 负**。六次召回共 **182** 次新经历进入组装，**16** 次实际入模；另一道竞品独胜题入模的四条新经历都与题目主题不符。唯一翻转题中，一条有关拍照的历史请求已形成，但其派生经历未进组装；该原话仍直接入模。最终仅有一条新增经历实际交付。在固定其余证据后单独移除这条经历，保留臂及移除臂均 **3/3** 次答对。因此只观察到整体交付变化伴随一题翻转，新增经历正文的独立收益仍待验证。

两份历史的后台形成耗时分别 **20.00／12.61 秒**，另用 **0.80／0.84 秒**同步索引。在线召回 P95 分别为 **2.49 秒**（原 Advanced）、**18.81 秒**（同限制对照）、**17.23 秒**（请求经历），每臂六个样本。在线用时包含实际限制判定及共享模型准入，首 Token 未测。继续显式选配，正式留出未使用。

24 原件在 `$HOME/best-memory-eval/receipts/request-criteria-native-wIXmAkcu/`，入口 `report.md`。冻结清单 `plan.json` SHA-256 为 `bb59dbbc64b6a6acbdc29373cec9aa971dc622a0f1237d2b1c7c443f825347e4`，原生复算 `verified.json` 为 `b547eb08f1cdbacd4a7a759ef8fe2e01c166acd27b4317098b336bbd5d51f385`，同限制对照 `matched-policy/verified.json` 为 `3924ebb1f2c0500f69523261128d70cf20ed9386d514822d12bbebb94854b3f1`。单题重答位于 `displayed-criteria/`，分母与全轮配对分开统计。

#### 按精确引文区间延后已覆盖的经历

`959aba3d` 修正 [区间组装](../docs/guides/retrieval.md#分开原文覆盖和派生证据覆盖)对带标题的逐字经历的覆盖识别。候选中仍须有同一来源的完整且已核验正文。只有全部来源选择器坐标有效，而且各坐标对应的原话实际出现在派生正文中，组装器才按这些区间计覆盖。已覆盖项延后参与同一预算的第二轮，保留有未覆盖正文的原话优先级。通过 **350** 项 SDK／HTTP 测试、**138** 项评估测试及 Ruff。定向回归验证普通标题下的逐字引文，与仅引用同一版来源的改述得到不同选材。

在同一批 PersonaMem-v2 的六道公开开发题上，固定经使用限制判定的候选、真实重排、**48,000 字符、160 条**上限，并逐字重建此前六份最终交付。先比较区间组装前后，只改变选择器能否贡献已显示的原文覆盖；标注仅用于冻结后的阶段统计。

| 六题开发回放 | 此前按来源版本组装 | 修正前区间组装 | 修正后区间组装 |
| --- | ---: | ---: | ---: |
| 历史请求经历入模次数 | 16 | 45 | 18 |
| 经历与其完整原文同时入模 | 0 | 33 | 2 |
| 完整标注原话 | 4 | 5 | 5 |
| 其中用户原话 | 2 | 3 | 3 |
| 原生答对 | 3/6 | 3/6 | 3/6 |

修正前后 **6/6** 个共同有效配对，**0 胜、6 平、0 负**。五份区间组装结果有实际入模变化。同题归档原生 MemOS OSS **4/6**、未增加历史请求的 Advanced **2/6**。完成 **7** 次新原生作答，并对 **5** 份精确匹配的输入复用答复和重新判分。组装回放的 P95 **3.10→1.83 毫秒**，不含完整 SDK 召回或首 Token。跨面板按各自原生格式重建 LongMemEval-S **30/30** 题、LoCoMo **5/5** 题，区间修正前后的交付均与原上下文逐字相同。这 35 题只做离线复核。保持默认装配，正式留出未使用。

24 原件为 `$HOME/best-memory-eval/receipts/criteria-interval-replay-ddEYAAvU/`，入口 `report.md`。使用 `bash "$D/run.sh" audit` 复原证据及判分。冻结清单 `plan.json` SHA-256 为 `cf0ff0a3d34a27dcaa50a0dd5e28b1af60fca4bfa50c9a9a9631692ee8ee5f81`，`verified.json` 为 `1208e19595e2fa1d810b4767dd14b38220e83197f9d8a958687c6f16225dc510`，`cross-panel.json` 为 `dbdae8da3c4ddd0dac19ba31e338f745111b23a461e966611a482f8114462a27`。

### 单条长回复的短表示与原话补位

从四份已接触的 PersonaMem-v2 公开开发历史各冻结一题。按题目摘要选择首个满足预定长度条件的已交付助手回复，选样与答题结果无关。逐题固定原生 Qwen 27B 作答和判分、其余证据、原生提示及 48,000 字符上限。短原文窗口由公开检索问题定位，宽度与同题后台摘要相同。后台摘要只读取精确来源版本。首轮通用摘要请求超过 800 字符上限，SDK 拒绝发布。四题都用相同的简洁写法和上限重新形成后，摘要为 **498–731** 字符，中位数从原文 **2,217** 降至 **674** 字符，每份成功形成用 **1.62–2.49 秒**。

| PersonaMem-v2 公开开发 | 共同有效 | 完整回复 | 短原文窗口 | 后台短摘要 | 窗口补位 | 摘要补位 | 归档 Advanced | 归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 四份完整历史 | 4/4 | 2/4 | 2/4 | 2/4 | 2/4 | 2/4 | 2/4 | 1/4 |

补位用两臂共同腾出的空间，从仍有权限的当前来源中按词法排序选取每题两条原先未交付、且不属于原入模证据出处的用户原话。两臂交付相同的八条精确来源版本，逐题入模字符数相同。五种表示逐题判分一致，最初三臂的 12 次新作答用时 **9.46 秒**，补位两臂的 8 次新作答用时 **5.59 秒**。本轮只测冻结交付的原生答题和后台形成。归档竞品成绩用于描述这四道公开开发题。

`7b58b69` 将写法接入 SDK 的可选 [`SummaryConfig.guidance`](../docs/guides/evolution.md#从-advanced-装配后台摘要)。24 从真实模型回执复算 **4/4** 份请求摘要及生成正文，并在独立数据库副本核对同配置复用和原始来源更正后即时失效。24 的 **346** 项 SDK／HTTP、**138** 项评估契约和 Ruff 通过。官方 Advanced 保持现有装配，最终留出继续封存。

24 目录 `$HOME/best-memory-eval/receipts/persona-source-condensation-Qbq644He/` 汇总在 `report.md`。`plan.json` 的 SHA-256 为 `636ea473dd8df1bdc64b2003fd11c07d29bcaf186513b8f62c5fda2d513322b5`，原生核验 `verified.json` 为 `a0a6cbd1ef0764f89c5e35c169bcb7d1c2890d8695908c69cb5fb8c50070200e`，补位核验 `fill-verified.json` 为 `f78de2ffca538ec8d7a778013746a13ff3ff2a8f99744fd80808a39a7790b3c4`。SDK 精确复现见相邻目录 `sdk-summary-guidance-1WaBVEQI/persona-guidance-equivalence.json`，SHA-256 为 `09ad98ae5ec68f53e2ceb1a1275dc903b0097272afe5c2df3412e784fa4593da`。

### 按发言人后台形成带条件事实

`2dcac71` 为 `fact.model.review` 增加 [`source_speakers` 配置](../docs/guides/formation.md#按来源发言人筛选事实输入)。宿主可以在组批和模型请求前按可信连接器写入的发言人值选择输入。此轮只对用户自述提取字面谓词、取值和同一段原话内的适用条件。助手发言保留在原始历史中，仍可照常召回。事实作为独立后台处理器运行，原 Advanced 的画像、召回策略、原生提示和评分保持一致。

24 从四份已接触的 PersonaMem-v2 公开开发历史复制 SQLite、正文和向量索引，两侧从同一快照开始，保留 858 个原始来源版本。保持同一 Qwen、Conan、alime、48,000 字符、160 条预算及同题原生评分。候选额外执行事实处理器并同步索引。两批使用同一份配置，题单按固定摘要选取，四份历史互不重叠。对照在 26 道题逐字重现原 Advanced 的已归档输入。

| PersonaMem-v2 公开开发配对 | 共同有效 / 计划 | 原 Advanced | 增加后台事实 | 同题原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: |
| 首批两份历史 | 6/6 | 3/6 | 4/6 | 2/6 |
| 另外两份历史 | 20/20 | 8/20 | 7/20 | 13/20 |
| 合计 | 26/26 | 11/26 | 11/26 | 15/26 |

候选相对原 Advanced **1 胜、1 负、24 平**，相对 MemOS OSS **2 胜、6 负、18 平**，差 **−15.38 个百分点**。首批收益在另两份历史未复现。正式 Advanced 保持原默认，发言人限定和附加后台事实可由宿主独立配置。

四份历史共签收 **30** 次后台形成响应，发布 **88** 条事实，其中 **19** 条带有从同一原话回切的适用条件。最终入模共 **57** 次新增事实引用，其中 **12** 次带条件。独立从两侧 SQLite 核对来源、角色、原文区间、条件字面和最终正文，复算 **52** 次原生答题。22 道题能定位标注，原 Advanced 漏交的 18 次用户原话中有 3 次成为新事实的出处，仅 1 次通过该事实的引用随交付出现。原文完整交付由用户 **18/36→16/36**、助手 **22/36→22/36**。增加事实没有补回缺失的完整原话。后续优先验证同时保留用户陈述、助手回应以及可能的采纳或拒绝的带角色证据。

单历史后台形成墙钟 **24.66–33.21 秒**，索引同步 **0.35–0.99 秒**。合并 26 道题的在线召回 P50/P95/P99 从 **1.74／2.60／3.06 秒**到 **1.75／2.19／2.53 秒**。这组开发样本的耗时包含共享辅助服务，首 Token 未测。24 通过 **326** 项 SDK／HTTP 测试、**130** 项评估契约及 Ruff。再对两份隔离的真实候选快照撤回带条件事实所引用的来源版本。在索引仍未更新时，SDK 对原话及派生事实即不再返回正文，外部空间用户在撤回前已无法读取。该复查没有模型、向量或重排调用。

24 的 `$B/receipts/scoped-fact-formation-S3RYoDay/` 保存实际用的 `conditioned-facts.toml`、分批脚本、语义库和原生答题。复算汇总 `combined.json` SHA-256 为 `a236435d58dced176c1f1382a870358738ad8fc15c8410077777424d31cb7e48`。`coverage.json` 为 `1bcde529892067d004d749281e879b8645092415209b0496ec6a707d370700a2`，`revocation-check.json` 为 `48f50873744e70fe2b29b001deefffbdc6f96eb5938c14852e301280d3544161`。各批可用 `run.py` 的 `audit` 模式复算，事实区间另用 `lineage.py` 从持久化库独立核对。最终留出保持封存。

### 成对保留提议与明确回应

`521dacc` 在现有 `semantic.episode.review` 增加 [可选角色配置](../docs/guides/formation.md#保留对话中的提议和明确回应)。在同一段及同一会话内，仅复核相邻且角色匹配的两条可派生发言。明确的接受、拒绝和有条件接受都需要两处可回切的精确引用。记录绑定回应所针对的提议，保存原始版本与区间。额外模型调用在后台形成，召回继续走现有证据核验和组装。

24 在正常 SDK 路径以真实 Qwen 验证了五段合成对话。接受、拒绝、附条件接受各形成一条记录，礼貌致谢及尚未决定均无决定记录。十次模型响应已核验，三对原话可回读，更正任一案例的回应后对应的旧事件立即失效。24 的 **327** 项 SDK／HTTP 测试、**130** 项评估契约及 Ruff 通过。

位置覆盖诊断使用四份已接触公开 PersonaMem-v2 开发历史的 **858** 个来源版本。同会话共 **418** 个助手到用户的相邻发言对，其中 **328** 对落在同一个 8 位置窗口，**90** 对跨边界。在能定位标注的 **93** 题中，原先漏交的助手发言有 **46/57** 次、用户发言有 **53/69** 次满足同窗相邻条件。这是位置上的可处理范围，语义上是否存在决定、能否入模及能否改善答题都由各自的验证确认。标注只用于事后定位。

24 验证原件在 `$B/receipts/episode-explicit-responses-PfIBb3O2/`。真实模型合成验证 `canary.json` 的 SHA-256 为 `401d886f62ce2416a199279a7f819a6d73ef21d7141dbd44b4ce12aafe4da6f0`，位置诊断 `source-position-inventory.json` 为 `b2649dd03aa4f0ece4117943968769d7de7fbd39aac3ed0e884fd1ead12cbd06`。该目录的首次原生试验在答题前停止。两个历史均检出候选，事件形成后出现生效的使用限制。实验装配没有提供使用限制判定策略，召回按核心契约拒绝交付，严格辅助收件检查拦住了评分。

#### 有使用限制判定时的 Persona 原生配对

从首次冻结题单中取排序最前的一份完整开发历史及其前三题。两臂从相同的 SQLite、正文和向量索引快照开始，沿用首轮已验证的 33 个事件提取响应，按请求摘要逐个复用。两侧都启用相同的 `model.eligibility`，真实使用 Qwen 27B、Conan 和 alime，保持 48,000 字符、160 条、原生答题及评分。唯一形成差别是额外复核提议和回应。

| PersonaMem-v2 公开开发配对 | 共同有效 / 计划 | 语义事件 | 加决定复核 | 归档 Advanced | 归档同题原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 一份完整历史 | 3/3 | 3/3 | 3/3 | 2/3 | 2/3 |

两实验臂三份入模正文逐字相同，**0 胜、3 平、0 负**。两侧相对两个归档参照均多答对一题。这一差异无法归给决定复核。候选共发布两条带精确出处的决定，一条接受、一条附条件接受。两条在三题中均通过使用限制并进入组装，共六次。六次都因字符预算落选，可用余量为 28–72 字符，所需为 170 或 2,057 字符。此轮验证了生成、存储、授权检索和下游评分，未测得决定作为实际入模证据的效果。保持选配及当前 Advanced 默认，最终留出保持封存。

后台增量复核含 **27** 次已核验模型响应，本历史形成墙钟 **8.73 秒**，另有 **0.78 秒**索引同步。在线使用限制判定每道题两侧各四次模型请求。仅事件和含决定的召回 P50 分别为 **14.55／14.42 秒**，P95/P99 为 **79.75／14.46 秒**，各三次，含共享准入及首次长尾。该小样的时差不足以支持时延改善结论。此轮共 **57** 次生成尝试全取得核验收件；总墙钟 **167.78 秒**，未测首 Token。另从两臂的持久化归档复原六份模型输入和原生判分，以及两条决定的两端出处、发言人、会话和相邻序号。

24 的 `$B/receipts/episode-response-policy-5NIxCwdu/` 保存完整运行和独立复算。复跑使用同目录 `run.py` 的 `audit` 模式，`lineage.py` 核对 SQLite，`visibility.py` 复算组装入选。清单 `plan.json` SHA-256 为 `18fc11a41b187f43b147d2c8f566d7fb59ee984da19845e8014519eb3cf5432c`，`independent.json` 为 `1d5b3313abfb1aee2381682c9be75b54ec59b1a63798adae5a98b93a1b12f5aa`，`lineage-independent.json` 为 `f905a02ce68cb283361eb48eb24c9f16d59e535ddb9236b0e900fdac71c52174`，`decision-visibility.json` 为 `9dd8d29f1f20b77d13003b967039ba9c907fb84abf04fbd225b4a5540f5c7e68`。

#### 固定原生输入的紧凑决定诊断

从同一批三道 Persona 公开开发题的 SQLite 和正文文件复原实际交付。两条决定在三道题共出现六次可选候选，原上下文没有一次同时交付两处精确引文。长记录只保留原正文中连续的「状态、提议、回应」区间后，实际渲染费用从 2,057 降至 382 字符。另一条仍为 170 字符。两对原话正文单独就有 75 和 286 字符，原生渲染后的三个预算余量分别为 28、46、4 字符。直接追加和只允许换出更低排名独立来源或摘录的两次离线试算均无可行替换。

随后做单项尾部交换诊断。沿用评估时已通过范围与使用限制核验的证据，只在保留原选材次序的条件下移除一条末端独立来源。配对两臂移除同一条，一侧按原正文坐标追加一个完整决定区间，三题均成功放入且未超过 48,000 字符或证据条数上限。移除组与补入组分别同为 **3/3**，**3/3** 对有效，**0 胜、3 平、0 负**，原样旧答也为 **3/3**。六次新增 Qwen 原生作答收件、请求指纹和评分均已离线复核，答题批次墙钟 **3.90 秒**。这三题原本已答对，本轮只验证低层交付和小样回归。尾部交换属于诊断，Advanced 默认及正式成绩沿用原装配。下一次有价值的配对需要覆盖其他公开开发历史中实际答错的案例，并对照是否换掉了必要依据。

24 场景原件为 `$B/receipts/episode-compact-tail-diagnostic-L969K0QF/`。`independent.json` SHA-256 为 `2e7e8b6a5b2227d240d1873dedfb32dee4002946753351f06fa14ad19a17e20b`。`original-quote-coverage.json` 为 `90a31b426e855b27a5b7a7ab685b10cb52113d57eea4801f9165ef3ce998d6de`。无交换的原预算结果保留在 `episode-compact-replay-IINQbyWZ` 和 `episode-compact-span-exchange-BW1w1l9s`。可从同目录 `compact.py` 的 `audit` 模式和 `quote_coverage.py` 复算。

#### 官方 Advanced 的统一清单

官方 Advanced 单独使用 `521dacc` 的干净检出重新生成统一清单。24 目录为 `$B/receipts/unified-advanced-521dacc-CB5Gifxa/`，`frozen-advanced.json` SHA-256 为 `2e464fb47f749b3fe65aeb4d47911d5e5fdddab203bf1bf1683a369d07eaf0d8`。48,000 字符、160 条和共享 Qwen／Conan／alime 保持一致。四个独立持久化实例都核得运行时装配摘要 `ee4f5f28789bf0fdc8184386a4e8fb0dfaf88aa969d51dccb010d6dcbd8bbfa0`，与 `20f332f` 的装配相同，SDK 树和冻结摘要另记。60,000 字符在启动前被拒绝。预检没有发出生成请求，`cross-task-preflight.json` SHA-256 为 `d1ef47a8d548958fc550c81690306a44412b02bdba4b9ad40c9bab982aa1003a`。后续原生验证共用这份清单，现有分数归属各自版本。

#### 统一清单的 ALFWorld 新场景配对

沿用上文 `521dacc` 官方清单。24 从原生 ALFWorld `train_valid` 扣除已登记场景、两份预留面板与之后的新回执，再冻结三个互不相同的公开开发场景。这是按已知回执作的场景隔离，最终保留样本未运行。两侧从各自空状态启动，完整执行连续三局并保存全部轨迹。原生 SkillNudge + streamICL 与官方 Advanced 均 **3/3**，**3/3** 对共同有效，逐局 **0 胜、3 平、0 负**，差 **0 个百分点**。两侧各 34 和 32 次动作生成，原生复验通过六局轨迹。

Advanced 的首轮召回 P50 **0.64 秒**、P95/P99 **0.79 秒**，共三个样本。空库首局未触发向量查询或重排；后两局两项均取得真实收件。三次画像形成均完成且产出 0 条。竞品三局均完成局后更新，后两局分别注入 1 和 2 个真实成功示例，三局尚未达到五局反思触发条件。两侧辅助调用按原生职责核查，Advanced 收到共享 Conan 和 alime，竞品使用相同 Conan，原生策略无重排项。本轮未测竞品独立召回耗时与首 Token。共享网关共 69 次完成，留出、更多完整序列和其他任务尚待验证。

24 回执 `$B/receipts/unified-advanced-521dacc-CB5Gifxa/alfworld-next-native-xmNyLF7V/` 保存当前冻结计划、增量接触清单和运行脚本。锚定 `dispatch.json` SHA-256 `0829a258d591b6be31a6b44714f28a4ff6e93e56b89f14d0347200d9f6c8c96d`，`alfworld.json` 为 `7fc344bdffaf4ded3bad0c6d8ca3c8d43fb2d83f107d7599183c6abd0dd51ebb`，`independent-native.json` 为 `33618b9456d613d2b5db97b6a672cb63b018cc9346765d87769c0964f17303fb`。同目录 `run.sh` 保留原生启动与复核入口，离线复核使用 `replay_alfworld.py --completed-prefix`。

#### 20 局连续验证与竞品反思

同一 `521dacc` 官方清单在 24 另跑一条连续公开开发序列。预登记 **20** 局、**19** 个不同场景，三个场景此前未见于已核对回执，其余按公开开发复验结算。两个封存场景面板均被排除。原生两臂使用同一 Qwen、Conan、初态、交互规则和评分，各自从空记忆开始，按本侧实际历史更新。候选仍使用共享 alime，原生竞品沿用自身轨迹和技能检索。

| 阶段 | 共同有效 / 计划 | 官方 Advanced | 原生 SkillNudge + streamICL | Advanced 差值 |
| --- | ---: | ---: | ---: | ---: |
| 反思开始前的前五局 | 5/5 | 3/5 | 4/5 | −20.00 个百分点 |
| 其余十五局 | 15/15 | 12/15 | 14/15 | −13.33 个百分点 |
| 合计 | 20/20 | 15/20 | 18/20 | −15.00 个百分点 |

逐局 **0 胜、17 平、3 负**。竞品在第 5、10、15、20 局后触发反思，共有 **7** 次局后记忆模型请求。实际将反思技能注入 **15/20** 局、成功示例注入 **19/20** 局。Advanced 的 20 次局后形成均执行，召回共交付 **1,407** 次原始来源。前后局的任务与可见历史均随序列变化，分段成绩用于描述反思激活，反思本身的因果贡献仍待消融。动作生成调用 Advanced **242** 次、竞品 **234** 次。Advanced 在线召回 P50/P95/P99 为 **1.69／2.01／2.27 秒**，下游交互 P95 为 **23.49 秒**，同题竞品为 **14.27 秒**。首 Token 未测。

首轮 SSH 会话在 19 局提交后结束。19 局逐步复播通过后，用持久化候选库和竞品原生技能、示例及反思窗口的副本恢复第 20 局。原回执保留。恢复脚本保存最后一局后，在关闭生成客户端时退出，后续独立命令复播最后一局，并以原审计摘要绑定前 19 局。最终 **40** 条原生轨迹的判分均已核对，原训练库未参加新留出评估。

首段位于 24 的 `$B/receipts/unified-advanced-521dacc-CB5Gifxa/alfworld-reflection-native-G6jr7Qu5/`，`dispatch.json` SHA-256 为 `081b73b0c630ff61ab0dec766b90cb11cc2352fd1f10db49b9752ca519e093c2`，`independent-prefix.json` 为 `c2a04627345ba90cbf7aa110ddde64bd4773068f4ec7a667803972d97e09eb00`。恢复目录为同上级的 `alfworld-reflection-resumed-ChW0CK93/`，整轮 `alfworld.json` 为 `4976c1459668f29c536d33382d339115bdf4273ac55d2f999c5e8074df57b6b3`，`independent-native.json` 为 `2ba47b2c947ad9f950e1680266d93744dedfda8f2c39c08f0c60f87a95370af0`，`audited-summary.json` 为 `86e784b4ce3c8cefd6edc71826a0699a0e25dee5b072aa63ac23a756b68738d9`。

### 当前冻结版在长历史上的原生复验

24 使用同一份 `09842e6` Advanced 冻结清单，**48,000 字符、160 条**，共享 Qwen、Conan 和 alime。FactCon 单跳 262K 上从新状态分别运行当前 Advanced 与原生 agentmemory 0.9.29。竞品用同一 Conan，按自身原生向量检索；两侧作答和确定性判分使用同一协议。独立复算 **200** 个已归档判分，**100/100** 对共同有效，来自一份已接触公开历史。

| FactCon 单跳 262K | 官方 Advanced | 原生 agentmemory |
| --- | ---: | ---: |
| 原生正确数 | 18/100 | 69/100 |
| 实际入模含参考字面 | 68/100 | 98/100 |
| 达到原生 10 Token 上限 | 70/100 | 10/100 |
| 实际上下文字符中位数 | 41,555 | 6,282 |
| 在线召回 P50/P95/P99，毫秒 | 1,195／1,411／1,498 | 891／1,624／1,743 |
| 作答 P50/P95/P99，毫秒 | 860／924／932 | 260／401／449 |

Advanced 相对竞品 **−51.00 个百分点**，**5 胜、39 平、56 负**。82 个 Advanced 错题中，50 题已交付参考字面，其中 43 题触及输出上限；其余 32 题缺参考字面，其中 27 题触及上限。记录的延后向量、模型重排跳过及溢出摘录均未触发。参考字面只用于事后诊断，不能证明证据充分。原生 agentmemory 核验 **18,332** 个形成向量和 **100** 个召回向量，整批墙钟 **3,377.22 秒**，首 Token 未测。

24 原件目录 `$B/receipts/manual-CJ7uNQ7L/`。`run/factcon-sh262k.json` SHA-256 为 `9ef8e0a1789b578f1c65573c4cb25a473802b659d4c159b31778a23152fee98e`，`reference-coverage-reviewed.json` 为 `24f8a0290cf699e810752e3987361b1fbd33e0d605463d595f44980ac2cff64b`。本轮 SDK 装配摘要为 `ee4f5f28789bf0fdc8184386a4e8fb0dfaf88aa969d51dccb010d6dcbd8bbfa0`。会话装配的同题比较已结算，采用统一入口的 `--factcon-control-from` 复用逐题匹配、核验通过的原生 agentmemory。

**会话装配的全量复验。** [会话装配 TOML](../examples/advanced_session_evidence.toml) 在同预算的 **100/100** 对有效题上答对 **93/100**，比官方 Advanced 多 **75.00 个百分点**（76 胜、23 平、1 负），比原生 agentmemory 多 **24.00 个百分点**（28 胜、68 平、4 负）。独立复算候选与原生对照的 **200** 个判分，原生对照的每条实际证据、作答与评分都与原回执匹配。会话装配实际入模含参考字面 **100/100**，上下文字符中位数 **836.5**，触及原生输出上限 **2/100**。在线召回 P50/P95/P99 **885／1,537／1,886 毫秒**，作答 **218／268／181,345 毫秒**。作答 P99 受极慢请求影响，首 Token 未测。该成绩复现于一份已接触公开历史，配置继续选配。

24 原件目录 `$B/receipts/manual-1m89TIXL/`。原生回执 `run/factcon-sh262k.json` SHA-256 为 `8e29af891e46d8d9d73bf8bdde6031c8fa4d0b222f111c19b880b96772734d78`，独立复判 `reference-coverage.json` 为 `06a074b4495b817727aed54670c47e988906e759afa5339380ec4766ca8859cd`，三方逐题复算 `paired-current-advanced.json` 为 `5e0dd4fd309710a7358d200bbd95a78357c3b878137d003cdf496abe1bcfcd31`。

**多跳和事件迁移。** 先用同一冻结 Advanced 及 [会话装配 TOML](../examples/advanced_session_evidence.toml) 在 FactCon 多跳 262K 和 EventQA 各运行五道轮换公开开发题。两个任务使用相同候选装配、预算、Qwen、Conan、alime，以及各自原生模板和输出上限。控制均为原生 BM25，逐题核对其两次召回交付一致及各自真实作答。所有 40 个原生判分均独立复算。

| 公开开发任务 | 共同有效 / 历史数 | 官方 Advanced | 会话装配 | 同题 BM25 |
| --- | ---: | ---: | ---: | ---: |
| FactCon 多跳 262K | 5/5 ／ 1 | 0/5 | 0/5 | 0/5 |
| EventQA | 5/5 ／ 3 | 2/5 | 2/5 | 4/5 |

会话装配使全部 **10/10** 题改变入模。多跳 FactCon 的参考字面由 **4/5→1/5**，上下文字符中位数 **41,218→792**，在线召回 P95 **1.80→1.70 秒**。EventQA 改变四题的正误，**2 胜、1 平、2 负**，上下文字符中位数 **35,712→2,413**，在线召回 P95 **3.07→2.80 秒**。EventQA 五题的参考字面都在问题里，该统计不用于判定交付证据充分。两项结果支持将会话装配继续作为可选实验。逐题复算与原生运行目录在 `$B/receipts/long-evidence-transfer-audit-lWL64pEB/comparison.json`，SHA-256 为 `b52604cb2f8ac02cd71d490f6f5edf1a10ec813a2eb198af279073be57f35e5c`。会话装配摘要在两项间一致，为 `71410f7e12ce79b1a1489cebee44805fb1dd977bcc3f203532db27df2f0c5c9f`。最终留出保持封存。

### 限时模型补查的跨任务开发配对

`e792bf4` 为通用召回流水线增加 `planner_timeout_seconds`。配置 [限时补查示例](../examples/advanced_bounded_followup.toml) 后，初次召回后最多提出两个查询，每次规划最多等待 3 秒。超时记录 `planner_timed_out`，已通过核验的候选继续走原排序及组装。该上限覆盖单次规划，实际在线召回另含检索、重排和组装。24 通过 **328** 项 SDK／HTTP、**136** 项评估测试及 Ruff，回归确认超时后仍交付已完成轮次的合规结果。

沿用相同轮换开发题单、**48,000 字符、160 条**、共享 Qwen／Conan／alime 和原生判分，仅加选配规划器及时间限制。BM25 实际入模逐题一致，候选与对照的 **40** 个原生判分均由 24 的原生评估环境独立复算。非流式调用未测首 Token。

| 公开开发任务 | 共同有效／完整历史 | 官方 Advanced | 限时补查 | 同题 BM25 | 发生补查／超时 | SDK 召回 P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FactCon 多跳 262K | 5/5／1 | 0/5 | 0/5 | 0/5 | 4/5／1/5 | 1.80→4.55 秒 |
| EventQA | 5/5／3 | 2/5 | 2/5 | 4/5 | 5/5／0/5 | 3.07→5.38 秒 |

候选共发起 **19** 次规划模型调用和 **13** 轮额外检索，逐题正误 **10/10** 一致。按实际轮次对齐，后续检索没有增加首轮以外的引用或匹配区间。FactCon 五题的组装候选顺序不变；EventQA 两题的组装候选改序，最终两项 **10/10** 题实际入模逐字一致。FactCon 仍有 **4/5** 题入模含参考字面，两套 SDK 均有 **5/5** 题触及原生作答上限。收益证据不足，继续保留为显式选项。

复跑时分别指定 `--panels factcon-mh262k` 和 `--panels eventqa-full`，网关凭据由运行时注入。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --tier l2-5 --panels factcon-mh262k --rotation long-evidence-native-v1 \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --candidate-factory examples.evaluation_candidate:shared_advanced_from_config \
  --candidate-config examples/advanced_bounded_followup.toml
```

24 原件在 `$B/receipts/manual-1DfXyBru/`、`$B/receipts/manual-G0a0C5oL/`。装配指纹 `99475a2a2a9365cb7cfe6bcb87230a73a69bfcf83ef2c5468242e4d790813afa` 在两任务间一致。独立复核目录 `$B/receipts/bounded-followup-audit-G2hulMfK/` 的 `comparison.json` SHA-256 为 `471e3490a31731afc284c610e736a6c61de38bced9d828eca3c7fd9cba3a30f6`，`delivery-stages.json` 为 `8b48a23b395dae11b78ef7af4e128e501e677fc8bd5c8de49f05bc2c832e266e`。复判采用原生 MAB 的 `venv` 和依赖路径，跨用 `omni-venv` 时 EventQA 的 BM25 排序未逐字复现。正式留出继续封存。

### 复用补查查询定位已召回原文

`680d275` 增加可选的 `composition_use_followups`。保留原查询用于排名及最终组装，将已完成检索的补查词交给组装前的片段筛选，定位已核验候选内的其他原文。在真实回环 HTTP 中，候选和 SDK 逐项交付同一版本的两个精确区间 **[0, 32)** 和 **[127, 159)**，合计 **67** 字符。未认证、越权空间和显式空引用名单分别验证返回 **401**、**403** 和空证据。该回放使用合成来源和确定性规划器，外部模型调用 **0** 次。24 通过 **329** 项 SDK／HTTP、**136** 项评估测试及 Ruff。

固定模型、可见历史、题序、原生评分、48,000 字符和 160 条。两侧共享同一模型限时补查和同一长来源窗口筛选，唯一配置差异是窗口筛选是否使用补查词。

| 公开开发任务 | 共同有效 / 完整历史 | 仅原问题取窗 | 同时使用补查词 | 同题 BM25 | SDK 召回 P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 多跳 262K | 5/5 ／ 1 | 0/5 | 0/5 | 0/5 | 3.80→4.02 秒 |
| EventQA | 5/5 ／ 3 | 2/5 | 2/5 | 4/5 | 6.45→5.41 秒 |

FactCon 两臂各进行了 **10** 次规划请求和 **8** 轮额外检索，未触及规划时间上限。**4/5** 题的实际入模原文区间改变，五题各自保留同样的 **15** 份来源及其顺序。入模字符中位数两侧均为 **46,400**，参考字面交付 **5/5→4/5**。两臂全部 **10** 次 SDK 作答都在解释答题思路时达到原生 **10 Token** 上限。参考字面及结束原因均为事后核对。EventQA 两臂各进行了 **10** 次规划请求和 **5** 轮额外检索。**4/5** 题改变原文区间，五题各自保留同样的 **15** 份来源及其顺序，字符中位数均为 **46,943**。候选在准备第二份历史时遇到 Conan 传输超时，原进程重试后成功完成。上表召回 P95 单独计算，未把后台准备等待计入召回阶段。两项合计 **10/10** 共同有效，**40** 个原生判分独立复算，正误逐题一致。官方 Advanced 继续采用原配置。

**单独检查答题上限。** 对上述两臂五道 FactCon 题的十份实际原生消息保持完整输入，同一 Qwen、温度和思考策略，只将输出上限由 10 改为 128。独立复核 **10/10** 次返回及评分。两臂仍各 **0/5**，全部再次触及上限，返回正文字符中位数 **463.5**。仅放宽上限未恢复本批问题。该诊断单列，原生配对仍用 10 Token。

把 [示例 TOML](../examples/advanced_followup_windows.toml) 中的 `composition_use_followups` 改成 `false`，即可构造同一窗口筛选的对照。把对照文件放在评估机独立目录，并以它的绝对路径替换 `--candidate-config`。两侧都用以下相同参数，EventQA 只将 `--panels` 改为 `eventqa-full`。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --tier l2-5 --panels factcon-mh262k --rotation long-evidence-native-v1 \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --candidate-factory examples.evaluation_candidate:shared_advanced_from_config \
  --candidate-config examples/advanced_followup_windows.toml
```

24 原件 `$B/receipts/manual-6Jia6aMt/` 与 `$B/receipts/manual-fFo0V7LK/` 含 FactCon 两臂。复核目录 `$B/receipts/followup-evidence-window-GxCKCe4k/` 中，`comparison-factcon-mh262k.json` SHA-256 为 `15baca7e739662d37d93d749f7945d693017960dbeaf451c3639a65724fe899f`，`interval-audit-initial.json` 为 `90164cd919293947c2e32876dd399e207b83dcc06332800a804e7df33067a8d7`，`http-proof.json` 为 `f70d6c9c189f2e0abead76f17deb6a9724d3bf74cfaaaa840b1e1866e9ffcf93`。EventQA 候选与对照原件分别为 `manual-nlT3ukMt/`、`manual-ZS4gn3dk/`。同一复核目录的 `comparison.json` SHA-256 为 `bf6897a7bf2dbc88e91c4132660c3d07d6cccbe4a0c3f2b5a7ef510a8d543176`，`interval-audit.json` 为 `bd039bb980cb8f6046ff9934a083cf68663ce6c6446cbdab0595ecd9b37de4d8`，`output-limit-verification.json` 为 `2dac7c74801e691667c3786c46edd92b42eb0b76e0d3aac16d9a0e0ab1fd1ece`。曾用于开发的整份历史继续归为开发复验，正式留出保持封存。

### 跨形成窗口保存明确回应

`d04619b` 为 `semantic.window.processor` 增加可选的 `boundary_decisions`。相邻窗口交界处两条发言满足同连接、同会话、唯一连续序号及角色配置时，复用明确回应检查。确认的接受、拒绝或附条件接受单独保存，引用两端的原始版本及精确区间。写入、更正或移动后一窗口的首位来源时，也会更新前一窗口的跨界决定。24 的定向回归覆盖先后写入、换版、移动及旧引用失效。**330** 项 SDK／HTTP 测试、**136** 项评估测试及 Ruff 通过。[配置方式](../docs/guides/formation.md#保留对话中的提议和明确回应)

24 在一份已接触的 PersonaMem-v2 公开开发历史上比较是否启用跨窗口复核。冻结五道未用于上轮决定实验的问题，两侧从同一完整历史和持久化库副本出发。共享 Qwen／Conan／alime、48,000 字符、160 条、原生模板和判分。两臂逐请求复用同一份已核验的 **60** 个常规形成响应（33 个事件请求及 27 个同窗口决定复核），候选仅新增跨窗口处理。

| 原生配对 | 有效／计划 | 同窗口决定 | 跨窗口决定 | 同题归档 Advanced | 同题原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 公开开发，一份完整历史 | 5/5 | 2/5 | 2/5 | 2/5 | 2/5 |

从 **186** 个原文版本核对出 **23** 个符合位置、角色和字符限制的交界配对，实际新增一条接受及一条附条件接受。独立重开 SQLite 后逐项核对原有 **24** 条记忆的正文摘要、声明、依赖及来源完全一致。新增决定在五题共 **10** 个候选机会，**8** 次进入组装，**7** 次因字符预算落选，只有 **1** 次实际入模。两题改变入模，候选与同窗口对照逐题 **0 胜、5 平、0 负**。两侧各获核验 **5** 次原生新答题。当前 Advanced 默认继续原装配，最终留出保持封存。

跨窗口候选新增 **47** 个形成收件，后台形成 **18.50 秒**、索引 **0.87 秒**。两臂在线召回各 **20** 次使用限制判定，P50/P95 分别 **9.79／10.40 秒** 与 **9.92／10.15 秒**，各五题，整批 **127.85 秒**。本轮没有首 Token 测量，五次计时用于记录这份历史的开销。

24 原件目录为 `$B/receipts/decision-window-jT87HbPj/`。将该路径设为 `D`，运行 `bash "$D/experiment.sh" audit` 离线复算。运行 `compare-stores.py` 和 `decision-delivery.py` 核对存储和交付阶段。清单 `plan.json` SHA-256 为 `49f82423b57987264ab17c55054f3a0b6e35c0f37ef94da2cde4710b16b0f703`，独立答题复核 `independent.json` 为 `9a43ecc4e29d3e3793f05acdd817e7951b8905b8f2c5da8b5ddb313f0a0558e4`，持久化核对 `independent-stores.json` 为 `8307c2a3389bf464510ffb7aeccbc7b3b87d2974cbecb241c428c01a3dee39a2`，交付统计 `boundary-delivery-stages.json` 为 `ab2a4022743a0582eb47f97c8c0f30fbcf5ba48d9311c29b25f5afa1c0db1ba0`。

**固定预算补入诊断。** 四道题有已通过筛选、因预算落选的跨窗口决定，另一题在组装前已过滤。对同一题，两臂移除同一条末端独立来源。候选只在余量内追加原样、可精确回读的完整决定，保留其他证据及顺序。七次落选的单纯追加均放不下。四道配对都保持原生 48,000 字符和 160 条限制，逐题独立复算。只移除、移除后补入及原候选归档均 **1/4**，逐题持平。新增 **8** 次已核验的原生作答，约 **4.48 秒**，没有新形成或召回。诊断使用原有公开开发题，结论归于这一小样。复算用 `bash "$D/exchange/run.sh" audit`。其 `exchange/plan.json` SHA-256 为 `8307fcd09f393b8f280dce951e3b091beba705a73b33deb52be0b9f97bab61aa`，`exchange/independent.json` 为 `f21e4749c35f2cd25d926eb1e1764d78fa12b4d4406ad179a9a43fce420fbf20`。

#### 只更新跨窗口回应

`792c62b` 区分窗口本身的来源变化和只影响相邻回应的变化。后一窗口首位来源换版时，前一窗口只回读两端并复核跨界决定。如果前一窗口的来源也在本批发生变更，仍重新计算它的语义分段。24 的回归用同一原文第二次返回不同分段来复现旧版多发布事件。修复后跨界决定正常换版，旧引用失效，前一窗口的普通事件保持可读。**330** 项 SDK／HTTP 测试、**136** 项评估测试及改动文件 Ruff 检查通过。[配置和更新行为](../docs/guides/formation.md#保留对话中的提议和明确回应)

从已用的 PersonaMem-v2 公开开发历史中取两个有跨窗口决定的交界。两例各用同一会话内相邻窗口的原始消息，启用语义分段。初次形成后，只变更右侧首条消息的版本，保留正文、说话人和序号。旧版实际请求同一 Qwen 27B，修复版逐请求依据阶段及摘要复用相同响应。从两套独立 SQLite 库核对当前版本及发布修订。

| 公开开发交界 | 原始消息数 | 更新时旧版与修复版的模型请求 | 两版一致的发布修订 |
| --- | ---: | ---: | ---: |
| 112 | 15 | 9 → 6 | 1 |
| 184 | 7 | 8 → 4 | 2 |

两个交界共跳过 **7** 个形成请求。两次跨界决定均关联新版本。三个发布修订及当前记忆版本逐项一致，已形成的一条左侧普通事件保持可读。第二个交界先前的形成响应未产生左侧普通事件，该情况仍纳入复算。这轮验证使用真实形成响应，未运行下游答题。最终留出未使用。

24 原件目录为 `$HOME/best-memory-eval/receipts/semantic-boundary-isolation-UWHBOV3o/`。运行同目录 `audit_formation.py` 可重新检查 SQLite 当前版本、原始及回放请求摘要和实际网关收件，不会发起新模型调用。独立核验 `independent-formation.json` SHA-256 为 `e9d3575b4c18ce393b29aebf1b4298ef8bfcaf597f466fd3cfe4f5ed45164841`。

### 让明确回应独立于整段经历

`f080a26f` 给语义事件 Reviewer 增加可选 [`decision_storage = "standalone"`](../docs/guides/formation.md#保留对话中的提议和明确回应)。同一语义段内确认的接受、拒绝或附条件回应可以保存为独立经历，只引用提议与回应的精确来源版本。普通经历继续使用该段的原始来源。两端版本未变时复用已有决定，普通经历重新形成不会重复发布该决定。跨窗口仍使用现有的两端独立记录与更新契约。

24 的持久化回归覆盖仅更正同语义段内的无关来源、重新打开 SQLite 与文件正文、回应更正、异空间读取，以及从已有插件正常触发后台形成。无关来源更正后独立决定仍可读。回应更正后旧决定即时不可读，下次形成写入带新引文和新结论的记录。**370** 项 SDK／HTTP、**144** 项评估契约及改动文件 Ruff F 检查通过。

24 在一份已接触的 PersonaMem-v2 公开开发历史中，对两个存储方式逐项复用并核对同一份已经签收的 **60** 个 Qwen 形成响应。两侧从同一语义库、正文和向量归档的副本开始，使用同一 Qwen／Conan／alime、使用限制策略和 **48,000 字符、160 条**预算。原先的两条决定分别依赖 **7** 和 **8** 个来源，独立版各依赖 **2** 个精确版本。接受与附条件接受的分类及两端引文均保持一致。正文字符数分别为 **162→162、2,049→374**。总形成记录 **19→20**，本地复放的形成耗时 **0.25→0.16 秒**，在线构建索引的单历史耗时 **0.60→0.86 秒**，实际收到向量 **37→38**。形成计时使用归档模型结果，未测真实后台生成总时延。

| PersonaMem-v2 公开开发 | 共同有效／计划 | 嵌入语义事件 | 独立决定 | 同题原 Advanced | 同题原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原生冻结样本 | 3/3 | 3/3 | 3/3 | 2/3 | 2/3 |
| 同一历史的另外五题 | 5/5 | 4/5 | 4/5 | 4/5 | 4/5 |
| 合计 | 8/8 | 7/8 | 7/8 | 6/8 | 6/8 |

追加题目在同一公开历史中排除前三题，再按固定摘要选取，未使用胜负。两侧原生答题逐题 **0 胜、8 平、0 负**。两个决定在每臂共 **16** 次进入组装，嵌入臂因字符预算全部落选，独立臂 **15** 次因字符预算落选、**1** 次实际入模。只有两题交付正文出现变化。比原 Advanced 和原生 MemOS OSS 多答对的一题由两个形成配置共同取得。16 份新增答题均取得真实 Qwen 收件并独立复判。首轮在线召回 P95 为 **10.35→10.17 秒**，追加轮 **10.61→11.09 秒**，包含使用限制判定和实际服务耗时。每臂分别有三和五个样本，首 Token 未测。

保持独立存储为选配。结果复现了正文缩短及最小依赖，尚未显示下游得分提升。两轮同用一份已接触公开历史，最终留出未运行。后续优先验证有明确应用条件的决定如何在预算竞争时被选入，同时保持原有证据和约束。

24 的 `$HOME/best-memory-eval/receipts/standalone-decisions-CJysxL6X/` 存有 `report.md`，新增五题见 `extension/report.md`。实际入模、模型收件、语义库和正文从各报告定位。两轮的 `run.sh audit` 均逐题复算与原生结算相同。独立重开 SQLite 与不可变正文的 `independent-provenance.json` 两轮均为 `2e47d990c8f811e34128f2edf7eed206c3a5a69aba9c8d59ac02c3e4b0e4036f`。

| 批次 | 冻结清单 SHA-256 | 独立复判 SHA-256 | 交付阶段 SHA-256 |
| --- | --- | --- | --- |
| 三题 | `b243ca89554438c98aa89b39b81fbe88d1283b30c1d145c46dfca3475c82ae16` | `b0817d8d05b775d5103519a7eb7afaf7792d7cb5e4d51f199052b371dc22f51a` | `33313342e474f17eeea42e4c55ffb03d2ad6eb9aec7215e1a133ff60338597da` |
| 五题 | `abe909f2a85d8a353b14f65bc07aa27340dc0c4beec7a6fd9f3bf45b500dc4c0` | `8fd7338c586ee5bfe6b59b9c3479c751361d94001e7b6772fc0f93460cb05c27` | `19bfa5d84ace9b34844496768b9ce13f1b8b161415548d3366fc7198c9722c79` |

## 从已展示的证据原话补查

`aba4e6d` 增加可选的 [`model.planner.grounded_query`](../docs/guides/retrieval.md#让同一份原文保留多轮命中)。模型指出片段和短引文，SDK 核验该片段确实被展示、引文逐字一致、检索词至少有一个是本次请求的新词。授权、撤回、预算和证据版本继续由同一召回层核验。24 上 **347** 项 SDK／HTTP 测试及 **138** 项评估测试通过。

24 对照两种补查写法，仅切换 `grounded_query`。两臂复用紧凑摘录、统一 Qwen／Conan／alime、48,000 字符与 160 条预算。最多补查一次，规划限时 5 秒，补查词也可用于后续摘录。原生生成上限 FactCon 为 10 Token，EventQA 为 40 Token。抽样保留完整公开开发历史，最终留出保持封存。

FactCon 多跳 262K 来自一份完整公开历史。**19/20** 个共同有效配对中，自由补查、原文补查和同题原生 agentmemory 均 **0/19**，原文补查对自由补查 **0 胜、19 平、0 负**。自由补查全臂 **0/20**，原生 agentmemory 全部控制题 **0/20**。一份原文补查答题空回复以同一份归档请求在共享限流下独立重试，仍为空，原始无效记录保留。前一次 [原文取窗诊断](#复用补查查询定位已召回原文) 归档了 5 道题的结果。

自由、原文两臂分别触发 **17/20**、**6/20** 次补查。首轮已覆盖 67 个来源，两臂补查均未增加融合候选或区间。事后逐阶段检查发现，双方首轮候选均覆盖所在有效题的参考文字。进入最终组装时分别降至 **6/20** 与 **4/19**，组装全部保留这些字面命中。两臂所有参考文字可见的错题均触及原生输出上限。字面匹配不能证明关系链完整。适合继续核对精确区间和所需证据能否同时进入最终组装。

SDK 召回 P50／P95／P99 由 **1.537／2.707／6.362 秒** 变为 **1.460／2.102／2.325 秒**，每臂 20 次。本轮未采集首 Token。仅凭该公开历史的延迟变化及原生得分，原文补查继续选配。

EventQA Full 覆盖五份完整公开历史，**20/20** 个共同有效配对。自由补查 **18/20**，原文补查 **19/20**，同题原生 BM25 **16/20**。原文补查对自由补查 **1 胜、19 平、0 负**，对 BM25 **3 胜、17 平、0 负**。原文模式将补查从 **19/20** 次降至 **5/20** 次，两臂补查均未增加融合候选或区间。唯一改对的题在原文模式下直接交付首轮证据，当次未发起补查。SDK 召回 P50／P95／P99 为 **3.104／5.245／7.635 秒 → 3.224／4.234／7.721 秒**，每臂 20 次。自由补查分支在后台写入阶段有一次 Conan 传输超时，重试后收件成功，全臂 **789.14 秒**，原文分支 **506.19 秒**。后台等待单列，召回分位数只计在线阶段。最强外部竞品和独立留出仍待验证，Advanced 默认沿用当前装配。

24 原件位于 `$HOME/best-memory-eval/receipts/sdk-grounded-lookup-VDFPE5mc/`。从同目录的 `report.md` 可进入两份配置、逐题正文和原生判分、两臂的辅助模型收件及统计。将目录设为 `D`，运行 `bash "$D/verify.sh"` 可离线重算配对、阶段覆盖与报告。EventQA 的 BM25 独立复算使用原生执行环境，通过 `bash "$D/audit_eventqa.sh" free` 和同命令的 `grounded` 完成。FactCon 的空回复重试单独保存为 `recovery-82.json`，SHA-256 为 `a44c88a78d9cb372a1733fd586910412d52558ed4768c3c4223cc33eb2ab5906`。

配对统计 `comparison.json` 的 SHA-256 为 `2cbd19c03010f201aca90438f37108996e67a07863671aa63ad8d95f9c4e21bc`，阶段覆盖 `stage-coverage.json` 为 `e249653203cd49cb1855f4642883007106097fa49874dc652697dfc78560d254`。

## 精排器同时读取同一路径的原句

`8bcd1a6` 扩展 [关联片段精排](../docs/guides/retrieval.md#精排时保留关联路径)。`path_score_max_chars` 允许重排器共同读取起点及后续原句。仍为每个候选提交一个打分项，使用同一片段名额和字符预算。超长路径按单句打分，实际入模正文继续使用精确原文区间。24 通过 **347** 项 SDK／HTTP、**138** 项评估测试和改动 Python 文件的 Ruff 检查。

两臂使用相同的路径扩展和 12 个片段名额、48,000 字符和 160 条交付上限、Qwen／Conan／alime。唯一变化是评分文本使用当前句或最多 **768** 字符的整条路径。关闭生成式召回和主重排，以便比较同一次片段重排。两项均取公开开发历史，继续封存最终留出。

FactCon 多跳 262K 的 **19/20** 个共同有效配对中，单句评分、整路径评分和同题原生 agentmemory 均 **0/19**，逐题持平。两臂首轮融合排序 **20/20** 一致，所有有效题的实际入模区间改变。每臂实际完成 **20** 次 alime 收件、共 **1,280** 个评分项，生成式召回调用均为 **0**。在线召回 P50／P95／P99 为 **0.849／1.057／1.071 秒 → 0.912／1.049／1.094 秒**，每臂 20 次。参考字面从首轮候选的 **20/20、19/19** 到组装前的 **4/20、4/19**，之后均完整保留。

对三道有现成核验依据的题进行事后抽查，两臂均交付 **5/7** 个已核验的原句。一道题仍缺人工标注的两个关联，另外两道题已交付先前可执行路径的全部原句，原生评分均答错。该抽查覆盖三道已接触题，用来区分本地选材损失和已交付原句后的作答失败。

EventQA Full 四份公开开发历史共 **5/5** 个有效配对，单句评分 **5/5**、整路径评分 **5/5**、两轮原生 BM25 均 **4/5**。两种评分逐题持平，分别对 BM25 **1 胜、4 平、0 负**。两臂均完成 **5** 次 alime 收件、**320** 个评分项，生成式召回调用为 **0**。在线召回 P50／P95／P99 为 **1.943／2.599／2.599 秒 → 2.268／2.566／2.566 秒**，每臂五次。整臂墙钟 **398.20→397.29 秒**，主要用于完整历史的索引准备。本轮验证继续选配，Advanced 默认沿用现有装配，最强外部竞品与独立留出仍待验证。

24 原件目录为 `$HOME/best-memory-eval/receipts/sdk-joint-path-score-txCSOT2Q/`。从同目录 `report.md` 查实际 TOML、逐题召回、原生对照和复算脚本。将目录设为 `D` 后，用 `bash "$D/verify.sh"` 复算两项同题指标及阶段覆盖。FactCon 第 91 项的原生作答为空，独立复用原请求重试仍为空，首次运行的 **19/20** 分母保留。重试回执 `recovery-91.json` SHA-256 为 `c0775513160460def3608831380132e535e1765062d05e2f8d36d1309dabb834`，三题路径覆盖 `path-coverage.json` 为 `bfc3cfa366968c0b1af1186e242bbbb4967fb84c4b7641924cd4e804a33a0049`。

配对统计 `comparison.json` 的 SHA-256 为 `935a87b19fab26e5c8ca7e500ceb99d56ec454167b1bef068ae5e1906e3b2b74`，阶段覆盖 `stage-coverage.json` 为 `e97c432249c74c1c54022c685ef5ea25f2759ca320c3b44bf94713ca33118ea4`。

## 按空间和连接批量复核外部来源

`957709d4` 将已登记来源的最终外部权限与版本复核按有效空间和连接合批。适配器对同批各版本分别返回状态。即使乱序返回，核心仍按精确引用定位。24 的回归同批覆盖拒绝、版本不匹配和另一空间请求等待期间发生的来源撤回，剩余合法证据按原序交付。不同空间和连接分别调用。**352** 项 SDK／HTTP 测试、**138** 项评估测试和改动文件 Ruff 检查通过。[来源适配器契约](../docs/guides/storage-sources.md#让来源留在原系统)

在 24 以旧版 `ca051872` 作对照。真实回环 HTTP 模拟提供方，每次人为加入 **8 毫秒**等待。SQLite 只留引用，不保留正文。给 SDK 和 HTTP 各使用同样的 12 条已登记来源和固定候选，用完整回环请求验证 **10/10** 对各自的证据、版本、顺序和正文摘要一致。每次召回的提供方调用数 **24→13**，初次读正文仍 12 次，最终单空间单连接批量回读一次。没有模型调用。

| 调用入口 | 旧版 P50／P95／P99（毫秒） | 合批 P50／P95／P99（毫秒） |
| --- | ---: | ---: |
| SDK 召回 | 280.25／301.05／301.05 | 159.82／168.48／168.48 |
| 真实回环 HTTP 召回 | 299.90／404.11／404.11 | 163.09／178.97／178.97 |

这是受控源端延迟下的在线召回测量。不同来源服务能否将批量调用合并成单次传输取决于自己的适配器。未测该改动的实际业务环境时延与首 Token。原件 `$B/receipts/sdk-source-provider-batch-8coneYl9/` 保留固定运行脚本 `latency.py`、两个版本的逐项统计、完整测试输出和 `comparison.json`。汇总 SHA-256 为 `e2f990b39301d588e5e4c22d41ec3a8d103d068f4e54dbe672becb14e352febd`。

### 批量读取外部来源的首次正文

`33e57637` 让已登记原文的首次外部回读与交付前的复核复用同一批读逻辑。每次均按空间及连接划分，交付复核仍独立向提供方读取。批读结束后先复核版本及撤回，再把候选交给下一阶段。24 的回归在读取 B 空间时撤回 A 空间已回读的来源。旧版会把这条来源送进重排，修复版重排只看到仍有效的版本。后续独立复核继续覆盖批内的拒绝、错版、撤回和乱序返回。**353** 项 SDK／HTTP、**139** 项评估测试与 Ruff 通过。[外部提供方契约](../docs/guides/storage-sources.md#让来源留在原系统)

用同一套 SQLite 已登记引用、固定 12 条候选和真实回环 HTTP 提供方复跑。提供方每个请求注入 **8 毫秒**等待。交付证据、版本和顺序在旧版 `cea63feb` 与当前版均逐项相同，两路各 **10/10** 对。初次回读 **12→1** 次，交付前复核仍 1 次。无生成模型调用，实际业务时延及首 Token 未测。

| 调用入口 | 原版 P50／P95／P99（毫秒） | 首次回读合批 P50／P95／P99（毫秒） |
| --- | ---: | ---: |
| SDK 召回 | 156.84／207.28／207.28 | 27.75／29.80／29.80 |
| 真实回环 HTTP 召回 | 163.13／177.56／177.56 | 34.79／37.61／37.61 |

24 原件 `$B/receipts/sdk-source-initial-batch-Hu5tzoxi/` 包含 `latency.py`、逐请求批大小、完整测试及旧版回归。汇总 `comparison.json` SHA-256 为 `0092ea7a84231ad1cb8e51cdbf1772af6080f6c916110ef7f7353f1ca26e32da`。

## 复用已持久化的原文分词

`592f6d54` 让普通正文 BM25 从 SQLite 全文表一次读取已授权的精确来源版本分词。请求可按空间召回，也可继续用显式引用白名单收窄。没有索引分词的版本沿用正文读取。词频、文长、候选统计和同分顺序均与原实现一致，复用已有全文表，无需迁移。[存储接入](../docs/guides/storage-sources.md#自建后端需要实现什么)

24 从八份已接触公开开发历史复制持久化库，交替运行旧版 `c0f5aa9a` 与新版。按归档次序等距取样，每道题每臂计四次。**23/23** 道题的普通 BM25、显式白名单 BM25 和 SDK 证据均逐项一致。以下 SDK 路径使用同一词法通道和标准融合、排序与预算组装，未执行向量或模型调用。分位数按同一组请求的重复运行统计。

| 公开开发面板 | 历史／请求 | 无白名单 BM25 P50／P95／P99（毫秒） | SDK 召回 P50／P95／P99（毫秒） |
| --- | ---: | --- | --- |
| PersonaMem-v2 | 1／6 | 24.69／29.31／29.62 → 17.58／22.96／27.93 | 45.18／49.79／59.79 → 35.67／45.60／50.84 |
| ALFWorld | 1／8 | 250.57／285.56／290.20 → 166.20／205.90／287.68 | 290.07／319.63／320.82 → 202.97／236.70／243.07 |
| InfBench | 3／3 | 61.88／88.72／88.72 → 34.47／48.12／48.12 | 60.13／106.57／106.57 → 36.44／57.74／57.74 |
| Shopping | 3／6 | 10.73／12.99／13.48 → 6.00／7.20／7.87 | 12.57／15.15／16.55 → 7.72／9.26／15.10 |

显式白名单路径逐题一致。四项的词法 P95 变化均在 **3 毫秒**内。在 24 用离线版 `BestMemory.advanced(storage_root=...)` 启动真实回环 HTTP，ALFWorld、InfBench 和 Shopping **11/11** 个请求与同实例 SDK、前版 HTTP 均逐项一致。七份历史检查了显式空引用返回空和越界空间拒绝。新增回归验证在旧版可复现额外正文回读，修复后通过。358 项 SDK／HTTP 测试、142 项评估测试及 Ruff 通过。未重做原生答题，完整模型版在线时延和首 Token 未测。

24 原件为 `$HOME/best-memory-eval/receipts/sqlite-broad-lexical-iNpk7doX/`，`frozen-history.py`、`persona-history.py` 和 `http.py` 分别复算归档。`frozen-history.json` SHA-256 为 `feb27ba66d0ed8a5a9a7922d17373c7681ec3fc264c6d199f8b279c097c1dd48`，`persona-history.json` 为 `0dd79c103d1c0a03fbdd2cd28b136a99924ab949919b698a294b7e2fafe18869`，`http-repo.json` 为 `f793b80c7936965309083775d5eefa142d191090645f5d4c610e9525ac678f42`。

## 短消息缺少查询线索时才补邻句精排

`258109c3` 为既有 `contextual_cross_encoder.rank` 增加 `context_requires_query_gain`。只有长度不超过邻句窗口的候选，才检查已获准的同会话连续邻居能否在实际可见区间补上完整查询词。只改变交叉编码器看到的文本，保留候选原文及排序、组装接口。默认关闭。[SDK 与 HTTP 配置](../docs/guides/retrieval.md#用上下文重排已通过复核的证据)

24 固定四份 PersonaMem-v2 历史各两题及八份 LongMemEval-S 历史各一题，均来自事先已接触的公开开发记录。采样只用归档顺序及位置。逐题从实际持久化库重建普通 Advanced 的原交付。三个重答臂使用同一组冻结的组装候选，在相同前 160 项内用现场核验的 alime 重打分。三臂分别为正文、不加条件的邻句、按缺失查询词附邻句。全部沿用同一组装器、题目、Qwen 27B 原生模板和判分机制。PersonaMem-v2 与 LongMemEval-S 分别使用各自历史批次的 48,000／60,000 字符和 160 条预算。归档的 Advanced 与 MemOS OSS 成绩另外核对。读标注发生在三臂输入冻结之后。

| 面板 | 无条件邻句输入 → 按缺词补邻句 | 加门控后相对正文臂改变的交付 | 标注原话覆盖，正文／无条件／门控 | alime P95，正文／无条件／门控 |
| --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 1,211→271 | 8/8 | 15／16／15，满分母 28 | 1.77／1.79／1.61 秒 |
| LongMemEval-S | 989→118 | 7/8 | 8／9／8，满分母 15 | 1.78／1.63／1.60 秒 |

每臂各 **8** 个精排请求。耗时只包含实际 alime 调用和收件复核，小样未测完整线上召回和首 Token。真实回环 HTTP 和 SDK 的 **3/3** 个组装配置查询逐项复现，包括许可名单排除邻句、无新查询词及只有合法邻句扩写。24 通过 **358** 项 SDK／HTTP 测试、**142** 项评估测试和 Ruff。

| 原生任务 | 共同有效／计划 | 正文精排 | 无条件邻句 | 缺词门控 | 归档 Advanced | 归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 8/8 | 2/8 | 3/8 | 2/8 | 2/8 | 4/8 |
| LongMemEval-S | 8/8 | 5/8 | 5/8 | 5/8 | 4/7 | 6/7 |

门控与正文臂在两项中均逐题同分。PersonaMem-v2 相对无条件邻句 **0 胜、7 平、1 负**，唯一翻转题各臂均完整交付四条标注中的三条，现有回执无法把翻转归给完整原话覆盖。PersonaMem-v2 相对 MemOS OSS **0 胜、6 平、2 负**，差 **−25.00 个百分点**。LongMemEval-S 与原生竞品仅 **7** 对共同有效，门控为 **4/7** 对 **6/7**，**0 胜、5 平、2 负**，差 **−28.57 个百分点**。门控相对归档 Advanced 的这七题逐题持平。

PersonaMem-v2 新增 **17/17** 次已核验作答并复用 **7** 次完全匹配的输入。LongMemEval-S 独立复算 **24** 个答题交换和 **48/48** 次答题及裁判模型收件，模型阶段墙钟 **166.02 秒**。LongMemEval-S 正文／无条件／门控的非流式作答 HTTP P95 分别是 **37.28／25.44／48.87 秒**，各八次，另有网关准入和裁判等待。当前小样没有支持把词面门控晋升为默认的任务增益。该选项继续用于显式配置，Advanced 与正式留出保持当前安排。

24 原件为 `$HOME/best-memory-eval/receipts/dialogue-gated-context-GuX5OzbW/`，`selection.json` SHA-256 为 `776cf8e65d35757aa475f80d86566293c0a919b026b45289667a6cb4546b7e6c`，`ranking.json` 为 `110b479f6435f4618ac8ada1a95668695cfb57d47d346f0837e53bf02803dce4`，`literal-support.json` 为 `77b8880ef966b67310d807959053258c559b13ab47925fa1fe8e34ca534738af`，`http-smoke.json` 为 `8f7676de67db5e094707cca5ca9b48002e42c3ce9ed3887e06966cd641a58a63`。同目录 `bash run.sh audit` 使用归档的 alime 和 Qwen 收件重放组装、答题和判分。

原生复判 `persona-independent.json` SHA-256 为 `95390454862e512c037bb1178b3a369d551ec8068ac7b530a8ab9b21346b9e25`，`longmem-independent.json` 为 `49b3391b7e6eb9faf235d6f6857b4892f92f767452b3dba1a8937689d24e65b0`。Persona 单题归因为 `7a79cc203dfded38cd07f8f48c1384963d8281b21ee4355e62dffe1483ea039d`，见同目录 `persona-outcome-attribution.json`。

## 来源恢复后重试向量索引

`58e05561` 区分来源暂不可用、无正文和无权读取。向量索引先验证完整来源链的索引许可。遇到暂时不可用的来源时，当前事件保留在原消费游标，恢复后可重试。在线召回继续跳过暂不可读的证据，已获准且当前可读的证据仍可交付。此前已经跳过的事件需要从已有变更日志重建受影响的向量索引。[接入契约](../docs/guides/storage-sources.md#让来源留在原系统)

在 24 从已接触的 PersonaMem-v2 和 LongMemEval-S 公开开发归档各取一份，按归档顺序选取有精确来源的既有事实。事实及来源正文保留原样，作为新隔离空间中的派生记录与受控外部来源。两臂使用 SQLite、实际 Conan 和回环 HTTP。原文先正常建索引，再在事实索引时短暂返回 `UNAVAILABLE`。旧版两次都返回成功并推进游标，来源恢复后直接读取可见，向量召回继续缺失。新版两次都保留游标，重试后补回事实。

| 公开开发来源 | 旧版故障后可召回 | 新版无故障可召回 | 新版故障后可召回 | 新版恢复后手动索引等待 |
| --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 | 0/1 | 1/1 | 1/1 | 75.90 毫秒 |
| LongMemEval-S | 0/1 | 1/1 | 1/1 | 78.23 毫秒 |

六次真实 HTTP 召回与同实例 SDK 的完整返回一致。退出重开持久化库后，证据正文、版本、引用和顺序均可复现。新版恢复与正常路径的实际交付逐项相同。两版共核验 28 次 Conan 收件，未调用生成模型。359 项 SDK／HTTP 测试、142 项评估测试与 Ruff 通过。回归另覆盖同空间的禁索引来源、传递依赖、撤回和允许无正文的记录。此处只有两个受控故障案例；原生得分、竞品对照和在线延迟分位数未重测。

24 原件 `$HOME/best-memory-eval/receipts/external-index-retry-xdVef8Sb/`。其中 `shared-index-http-before.json` SHA-256 为 `a26956f590cea455447a056d2bc709f302c2835683811917345138b7c84d4ccc`，`shared-index-http-final.json` 为 `e5758b216ef0ed0671d08df6cbdaf6e8055a58c54fbbc3a36aac1e7fff534fa5`。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/external-index-retry-xdVef8Sb"
D=$(mktemp -d "$B/receipts/external-index-retry-replay-XXXXXXXX")
for arm in before final; do
  PYTHONPATH="$S/$arm/src:$S/$arm/benchmarks:$S/$arm/tests:$B/arena-deps:$B/omni-deps" \
    "$B/omni-venv/bin/python" -P "$S/shared-index-http-v2.py" "$B" "$D" "$arm"
done
```


## 按可见备选之间的差异补查原文

在 24 用五份已接触的公开 EventQA Full 历史验证补查。同一冻结题单 **20/20** 对有效。保留会话短名单的全部原交付，只在已融合且同空间的前 128 个候选来源内，用原版本的已授权区间构造 84 词窗口，步长 42 词。普通词面组按候选来源逆文档频率给备选文本中的词加权。差异词组在其基础上再除以包含该词的备选数。两组均按各窗口与单个备选的最大归一化重合分数取至多两个不同来源的非重叠窗口，追加至多 1,350 字符。保持原生 **48,000 字符／160 条**及 40 Token 作答上限。选材只读题面中原本可见的备选，不读取正确选项和判分。选材无模型调用。

| 交付方式 | 原生准确率 | 差异词组相对分差 | 差异词组胜／平／负 |
| --- | ---: | ---: | ---: |
| 冻结官方 Advanced，同题归档 | 15/20 | +25 个百分点 | 5／15／0 |
| 原生 BM25，同题归档 | 16/20 | +20 个百分点 | 4／16／0 |
| 原会话短名单，同题归档 | 18/20 | +10 个百分点 | 2／18／0 |
| 普通词面补查 | 19/20 | +5 个百分点 | 1／19／0 |
| 差异词补查 | 20/20 | — | — |

主消融为差异词对普通词面，只有一个有效分歧，双侧精确 McNemar 检验 **p=1.00**。两种补查各交付 **40** 个可回读窗口，其中新增来源窗口 **26／33** 个。**16/20** 题两组入模不同。两道原交付失分题的事后回读发现，一道新增动作原文与关门受阻有关，普通词面选到了同角色的其他事件。另一道两组交付相同，均补入炉火旁回想的原文。片段支持相关动作和场景，未单独核实选项中的完整人物关系与前后顺序，不能用翻转推断已找齐所有依据。

原生评分沿用同网关 Qwen 27B、温度 0、关闭思考。**36/36** 次新回答收件与原生评分通过独立复算，四次复用逐字相同的请求。冻结回放读取 SQLite、生成窗口并完成两种排序的 P50／P95／P99 为 **1.18／1.48／1.76 秒**，只计实验选材。普通组与差异词组的非流式作答等待 P95 分别是 **0.84／1.60 秒**（19／17 次新请求，含共享准入），新作答阶段墙钟 **8.85 秒**。完整在线召回与首 Token 未测。

PersonaMem-v2 的当前原生适配器把选项单独留给答题调用，召回入口只接收查询。将备选传给该入口会改变现有调用协议，本轮不计作跨任务验证。正式留出保持封存。EventQA 外部最强可比对照待验证，BM25 为基础线，当前证据不足以更换 Advanced 默认或判定 SOTA。

24 回执 `eventqa-contrast-passages-Cj5UdFnB/` 保存冻结计划、实际响应及独立复算。冻结计划 SHA-256 为 `6d196d676b07f345f9cc90a29733ea8d6210d2637bba48734faf80024f041064`，独立回执为 `67730e0240f75342a6a5d5d084f2f0dcd18008e32be2511cd37eb626e542b6e3`。可在 24 离线复核，无需模型凭据。

```bash
D="$HOME/best-memory-eval/receipts/eventqa-contrast-passages-Cj5UdFnB"
bash "$D/run.sh" "$D" audit
```


**另一轮公开题单。** 从已有的 `l2-5` 开发归档按题标排除与首轮重合的一题，保留剩余全部 **4** 题。三份历史均与首轮共享底稿。旧答题收件未保存返回模型，首次复用核验在生成前终止，原尝试保存在 `eventqa-contrast-second-rotation-ejqtnq_q/`。对同一归档会话短名单和 BM25 逐字重建交付，与两种补查一并按原生协议重新作答。**4/4** 对有效，会话短名单 **1/4**、BM25 **2/4**、普通词面 **3/4**、差异词 **2/4**。差异词对普通词面 **0 胜、3 平、1 负**，对 BM25 **1 胜、2 平、1 负**。两组各追加 **8** 个窗口，入模 **3/4** 题不同。**15/15** 次新回答通过收件和判分复核，一次复用同题逐字一致的输入。选材 P95 **1.65 秒**，普通词面与差异词的非流式作答等待 P95 **1.12／1.01 秒**，新作答阶段墙钟 **4.84 秒**。第二轮使用另一份早期会话短名单，两轮分别评价。差异词相对普通词面的优势未复现，补查仍保留为开发实验。

重答回执 `eventqa-contrast-controls-rerun-ai4xrg55/` 的计划 SHA-256 为 `12180a15a18846c189d9cc51794c5704c4c1ef0c5c8f352f01a0dee1f9fd9940`，独立回执为 `cc182027ff6186d03d174643c4d250fd3a8fa22dca2c90597f408ee670500bcb`。上一条离线命令可将目录换成重答回执，复算四个实际作答臂。


## 不同动态来源连接并行搜索

`1df61be4` 让官方 RecallPipeline 默认每个请求最多同时搜索四个不同动态连接。同一连接按原顺序调用，前置校验覆盖整批空间、连接和提供方参数，白名单排除的通道不发请求。已返回的命中按请求声明顺序送入融合，与连接完成顺序无关。并发搜索失败会取消并等待其余任务收尾。宿主可以用 `live_connection_concurrency = 1` 恢复串行。设置只影响动态搜索，与已登记来源的最终回读复核共用原有契约。[SDK 与配置接入](../docs/guides/storage-sources.md#让外部数据参与同一次召回)

24 使用真实的 BestMemory HTTP 服务、SDK 和两个回环 HTTP 数据源服务，挂载六个逻辑连接。数据源为带固定响应延迟的合成数据。三个形态各做 10 次 SDK 调用和 10 次 HTTP 调用，每个版本各有 30 对。共比较旧版 `2409b49d`、新版默认和新版显式串行，**30/30** 对的正文、引用、精确版本、顺序和分数逐项一致。六连接形态包含同一连接的两次查询，确认该连接始终串行；越界的整批请求均被拒绝，临时来源未入库。

| 形态 | 搜索实际峰值并发，旧版→新版 | SDK 召回 P50／P95／P99 毫秒，旧版→新版 | HTTP 召回 P50／P95／P99 毫秒，旧版→新版 | 新版串行 HTTP P95 毫秒 |
| --- | ---: | ---: | ---: | ---: |
| 一个连接 | 1→1 | 102.53／106.34／106.34 → 107.56／109.32／109.32 | 109.00／111.84／111.84 → 111.80／122.31／122.31 | 110.97 |
| 三个连接 | 1→3 | 221.57／234.73／234.73 → 123.68／132.09／132.09 | 228.76／236.58／236.58 → 133.71／141.64／141.64 | 234.63 |
| 六个连接，七个查询 | 1→4 | 427.99／436.59／436.59 → 214.82／221.53／221.53 | 432.68／438.15／438.15 → 222.90／232.43／232.43 | 446.74 |

每行尾延迟分位数的分母都是十次，单连接本次 HTTP P95 增加 10.47 毫秒。新旧两组验证使用相同 SDK 装配，串行覆写组回到原先的时延范围。该回放测量查找模拟 HTTP 来源及记忆交付，没有生成式调用。客户来源的实际等待、首 Token 和原生任务成绩仍需独立测量。并发与失败排空两个回归在旧版复现超时，修复后 **364** 项 SDK／HTTP 测试、**142** 项评估契约及 Ruff 通过。

24 回执目录为 `live-source-connections-LjiPBRUd/`。独立证据清单 `parity.json` SHA-256 为 `b77a7c878b342dad10fc69d287714c402ec51e1efc5895b591923a95b2c3387a`。复核现有结果可运行以下命令，`http-replay.py` 保存真实 HTTP 复跑入口。

```bash
D="$HOME/best-memory-eval/receipts/live-source-connections-LjiPBRUd"
python3 "$D/verify.py" "$D"
```


## 动态回读后在重排前复核版本

`e3ed3cd9` 让混合召回在候选正文回读全部结束后，用同一个存储快照重新核对精确版本与派生依赖。持久候选先完成回读、等待动态来源返回期间，旧版本可能已经被宿主撤回或换版。此前最终交付会去掉旧版本，但是可配置的部分重排仍可能先收到旧正文。新版在使用限制判定、补查和重排之前移除此版本。沿用最终复核，未扩大来源读写或留存范围。[SDK 与 HTTP 来源契约](../docs/guides/storage-sources.md#让外部数据参与同一次召回)

在 24 启动真实回环 BestMemory HTTP 服务和独立的动态来源 HTTP 服务。SQLite 原文先写入，外部正文请求挂起后，经真实 HTTP 分别撤回或换版，释放外部请求，使用本地评分器检查收到的正文。SDK 与 HTTP 各测两种写入，共 **4/4** 对。旧版评分收到旧正文 **4/4**，新版 **0/4**，两版处理仍有效的本地证据均为 **4/4**。最终正文和顺序 **4/4** 对一致，四份动态结果均为请求内证据且未落库。另用同一组固定延迟的回环来源复算无并发变更的 **30/30** 对，引用、版本、正文、分数和顺序逐项一致。真实客户源的等待未测量。本轮无生成模型调用。**365** 项 SDK／HTTP 测试、**142** 项评估契约及 Ruff 在该提交上通过。

24 回执 `mixed-recall-current-dAa0tz69/` 中，`probe-old/result.json` SHA-256 为 `65a61fab6a05e52cacd9874b5461652a2543f114e31a04705c69f3d9cd6e0b86`，`probe-new/result.json` 为 `7240b3b14d0dabab80d7323b8528e8fc5d56b8634ffe8790ae6902b9b04d29f6`，常规召回 `ordinary-mixed.json` 为 `381f5b99e9600b4b2e2295fd463faecdd4928d3032594f52021f82e4fbde1a21`。同目录的 `mixed-proof.py` 使用 `old` 和 `repo` 检出分别复跑，输出目录可另建。

## 当前 main 重建 PersonaMem-v2 与会话预算消融

### 官方 Advanced 原生复验

在 24 固定 `c7003a52`，使用官方 Advanced SDK 与共享 alime 装配，从空 SQLite、正文和向量索引重建四份已接触的完整公开开发历史。沿用 Qwen 27B、Conan、alime、48,000 字符、160 条交付上限和原生答题判分。只复用已核验同配置的原生 MemOS OSS 回执，保存本轮真实 Advanced 的请求和收件。前版及基础线来自同题冻结回执。

| 方法 | 正确／共同有效 | 当前 Advanced 相对差值 |
| --- | ---: | ---: |
| 当前 Advanced `c7003a52` | 53/109 | — |
| 原生 MemOS OSS | 59/109 | −5.50 个百分点 |
| 冻结前版 Advanced `385d231` | 54/109 | −0.92 个百分点 |
| 同预算 BM25 | 48/109 | +4.59 个百分点 |
| 宽预算整段历史 | 52/109 | +0.92 个百分点 |
| 空记忆 | 29/109 | +22.02 个百分点 |

**109/109** 对有效。对原生 MemOS OSS 为 **9 胜、85 平、15 负**。依完整历史重抽的描述性 95% 差值区间为 **−16.33 至 +3.67 个百分点**，仅四份历史。当前 Advanced 的在线召回 P50／P95／P99 为 **2.32／3.44／4.32 秒**。归档 MemOS OSS 对应 **2.19／4.74／9.29 秒**，来自此前运行。可复核后台形成 **47/47** 次、在线答题 **109/109** 次生成响应，以及 **108** 次向量查询与 **109** 次重排收件。未测首 Token。统一默认及正式留出继续沿用原安排。

对 MemOS OSS 独胜的 **15** 题按 SQLite 和实际入模定位原文。**14** 题可唯一定位，**2** 题标注原话齐全、**7** 题部分交付、**5** 题全缺。共 **50** 次标注原话，**22** 次逐字入模，缺的 **28** 次全部以完整正文到达组装，逐项记录为字符预算落选。和前版比，**107/109** 道入模变化，**5** 道原生判分翻转（2 胜、3 负）。四份历史的原生输入来源相同，提取请求和产出也发生变化，不能将这 1 题净差归因于某个单一 SDK 改动。此处标注仅用于事后诊断。证据回执 `persona-main-loss-stage-TjZ32tHM/verified.json` SHA-256 为 `3317f622cce5b42d41916a82a5455de29fd88e643685bb47637722e524b8496e`。

24 回执 `persona-main-native-OtunGqCO/`。计划 `plan.json` SHA-256 为 `9d3b5892e06d4e2db705999a9119b30c2c0ba7680a0e295688c8ed57abca24ed`，`independent-verified.json` 为 `59a251ef86c29ed8f9e77c5aa3f6234f8cb07207726452bef359c104704b0ec6`。可用 `bash "$D/current-persona.sh" verify` 独立复核，`D` 为该目录绝对路径。

### 按会话延后分配字符预算

固定前版完整 109 份候选、来源版本、问题和原生预算。诊断原型将同一已定位会话超过全局字符预算 30% 的追加完整来源暂缓至第二遍，再按原组装器核对可交付的证据和预算。单会话的首条候选保留优先级。基准标签只用于事后统计。从精确版本逐字重现 **109/109** 份原交付，只有 **3/109** 道的最终上下文变化。完整标注原话 **172/298→171/298**。原生 MemOS OSS 独胜组保留原来的 **19/50** 条。离线组装 P50 **0.34→3.48 毫秒**，含查会话位置。

对全部三道改变入模的题按原生协议重答，两边 **6/6** 个实际答题交换均通过独立复算。原组装和同题归档 MemOS OSS 各 **2/3**，候选 **1/3**，候选对两者各 **0 胜、2 平、1 负**。其余 106 道入模相同，沿用原有历史成绩。此结果用于淘汰该原型，SDK 组装不变。

24 回执 `persona-session-budget-hlW92Xtp/` 的 `offline.json` SHA-256 为 `5b9c44239519509eebc6f762b83c8f309bdf28ad680236e903fc3f9be27a4da1`，`native-plan.json` 为 `c0522532cda1bb512be1852248437c957298ee3170af78c3f4762be44ec98e94`，`independent-native.json` 为 `e1c4484cc3528916fcd8bdbde8d72238aab67d26b86e306222e0e4465e1e1ebf`。

### 按完整句子分配原文字符

在 24 逐题从最新已评估的 `c7003a52` SDK 和精确 SQLite 来源版本复现 **109/109** 份 PersonaMem-v2 入模。沿用四份公开开发历史、当时的排序、授权和 **48,000 字符／160 条**。两种离线候选都使用现有原文切句和区间投影，选材只读原生用户请求和可见候选。选材冻结后用官方标注核对覆盖。

| 原型 | 改变的入模 | 完整标注原话 | 离线组装 P50 |
| --- | ---: | ---: | ---: |
| 缩短一条较低排名的已选来源，保留首尾及罕见查询词命中的句子，腾位置给较高排名的整条来源 | 0/109 | 172/298 | 0.34→11.46 毫秒 |
| 候选首次因字符预算放不下时，取从首个到末个查询词命中句子的原文区间，最少 64 字符 | 14/109 | 172/298 | 0.36→2.39 毫秒 |

第二种共交付 **14** 个精确窗口，新增 **17** 次引用、移除 **22** 次引用。竞品独胜题的完整标注原话仍为 **22/50**。对全部 **14/14** 道改动题重答，原组装 **9/14**、句界候选 **8/14**、同题归档原生 MemOS OSS **7/14**，候选对原组装 **0 胜、13 平、1 负**。同题归档 Advanced **8/14**，和本次原组装重答存在一次判分净差，主消融沿用本次同轮重答。**28/28** 次真实 Qwen 答题收件、输入与原生判分均通过独立复核，两臂答题 HTTP P95 分别为 **1.74／1.49 秒**，各 14 次。完整在线召回和首 Token 未测。两种原型均停止作为默认候选。

24 的 `persona-sentence-budget-86kxg6Mx/offline.json` SHA-256 为 `04433d77e54a978ce4d4d30def5108b2f2639b72c2a03164a0d58c37334adc49`。第二种的目录为 `persona-sentence-fit-fpkvxkdI/`，`offline.json` 为 `056ad2cad818ec3cfd924976ee43c07ea13b43aad7edb49cc6ff7cfc158bbbc2`，`native-plan.json` 为 `ccce547bb8ffdebb396299d35ce7850eb4407530013640f04d9ffd676053d468`，`independent-native.json` 为 `6e350b6261535c785742151cc9ce945cd993cbf45515c89b0f2355420816db1a`。保留原型及固定输入，正式留出继续封存。

### 按队列分批核验预算落选原话

在 24 复查 MemOS OSS 独胜题中 28 次已完整到达组装、因字符预算漏交的原话。组装候选前 32 位没有一条，前 64 位有 3 条，前 160 位有 13 条。前述 15 道独胜题入模证据的渲染字符中，助手原话占 80.7%（不含时间戳）。这个比例仅用于定位证据竞争，角色未作为取舍规则。

从同四份已接触的完整公开开发历史按固定散列各抽三题。每题冻结 59 至 128 条已通过读取校验、只因字符预算落选且能放入腾出空间的完整来源。各臂同用最多四条可独立删除的末段来源腾出预算，保留组装前半段、派生证据及其引用、关联证据组。同用 Qwen 27B 和 **48,000 字符／160 条**上限，至多换入三条精确原话。模型选材仅收到请求和候选。选项只进入原生答题，标注只用于计分或事后核对。单批与每 32 条一组使用同一提示和名单协议，第二轮将每个候选的 0／1／2 分改为必填字段。已归档的原组装逐字相同时复用结果，同题原生 MemOS OSS 复用已校验回执。

| 原型及同题对照 | 名单协议共同有效 11/12 | 逐条必填协议共同有效 12/12 |
| --- | ---: | ---: |
| 归档 Advanced `c7003a52` | 4/11 | 5/12 |
| 归档原生 MemOS OSS | 4/11 | 5/12 |
| 只删除末段 | 3/11 | 4/12 |
| 单次选材 | 3/11 | — |
| 分批返回入选名单 | 4/11 | 5/12 |
| 分批逐条必填评分 | — | 4/12 |

名单协议的所有 **44/44** 个分批响应均返回空名单，12 题逐字沿用原入模。单次选材 **11/12** 收件，一次超时，只有一题改变入模并答错。必填评分 **44/44** 完整收件，给 4 个候选评为补充证据，合计换入 3 条，改变 **2/12** 题入模。相对归档原组装 **0 胜、11 平、1 负**，相对同题原生 MemOS OSS **1 胜、9 平、2 负**。12 题中少交的 13 次完整标注原话有 **12/13** 已在候选中，必填评分对这 12 次均评为零，补回 **0/13**。这轮已能排除因字段遗漏而漏选这些原话，仍需区分模型是否识别出有关条件，以及候选脱离会话后是否缺解释。

分批名单、分批必填的逐题选材 P50／P95／P99（各 12 题，含共享限流排队）分别为 **3.86／5.68／5.68 秒**、**17.02／21.43／21.43 秒**。单次选材的 P95 为 **90.19 秒**，受一次超时影响。两轮墙钟 **101.86／66.03 秒**，新增的原生答题收件 **13/13、2/2** 均由原生评分器独立复算。完整在线召回和首 Token 未测。暂不将这两种逐候选模型选材路径加入 Advanced 默认。下一轮优先在后台形成可追溯的条件证据，以紧凑表达建立原话、条件和相邻语境之间的关联，再用固定召回预算对照其增量。正式留出继续封存。

24 回执为 `persona-batched-evidence-g6gq9df0/report.md`。首次及必填协议的 `native-plan.json` SHA-256 分别为 `8a21cb233a66697137bb61846fcf6ed9327e69fe26c510709e0e90d6956083ce` 和 `f601356ad6f76955d54ecbe133a5b76dd9602b241d1c81c204281217dab79063`。`independent.json` 分别为 `705ceaa571eeab8c846dcd34bc42592c466cc599b98ca6c39b829c917215d01f` 和 `90b885bdf364375146c2bab15addb6b5111d776f3d9fa43dfd9c1cc27b0b3b70`。两轮实际发出的 **100** 次选材请求均通过冻结输入与请求摘要核验，**99** 次收件核对返回模型和结构化响应。

### 后台提取断言与限定语后对比全文和摘录

在 24 沿用前一轮的四份已接触公开开发历史与 **12** 道原生问题。按历史合并本批已获准的完整版本候选，共 **715** 条原始发言。后台 Qwen 27B 每批最多看八条发言的角色和正文，提取一个明确断言和它的限定语。两个引文必须从同一原文版本唯一回切，重叠则合并，完整来源同长的提案不用于这次压缩试验。形成不接收题面、选项或标注，候选范围来自归档召回；本轮没有从空库重跑整个 SDK。

列表协议 **91/91** 次实际收件全部返回空列表，后续两臂沿用归档入模。逐条必填协议允许空值，在相同的 **91** 个批次报告 **109** 组非空双字段，其中 **92** 组通过精确引文和长度核验。其余 17 组中，8 组无法唯一逐字定位，7 组并未缩短原文，2 组超过冻结的单引文长度。此前 13 次漏交原话中，12 次处于本轮候选范围。模型对其中 5 次助手原话和 7 次用户原话均把两个字段留空。这 12 次在形成阶段就没有供给后续排序。

使用与两侧原生归档一致的 alime 服务和冻结问题对候选摘录排序。每题最多选两条实际放得下的原文，两个试验臂使用同一批精确版本、顺序和保留前缀，差异只在追加部分交付全文还是保留断言及限定语的原文摘录。预算同为 **48,000 字符／160 条**，摘录节省的空间不另行补入证据。原生 Qwen 作答保持原题、选项与判分。原 Advanced、只删末段和原生 MemOS OSS 按同题归档复核。

| 逐条必填形成后同题比较 | 答对／共同有效 | 相对归档 Advanced 胜／平／负 |
| --- | ---: | ---: |
| 归档 Advanced `c7003a52` | 5/12 | — |
| 归档原生 MemOS OSS | 5/12 | 1／10／1 |
| 只删除末段 | 4/12 | 0／11／1 |
| 补入完整来源 | 3/12 | 0／10／2 |
| 补入同源条件摘录 | 4/12 | 0／11／1 |

两臂 **12/12** 道都改变入模，共追加 **21** 次来源，其中 8 次使用两个分离的原文区间。摘录比同源全文少用中位数 **734.5 字符**，对全文 **1 胜、11 平、0 负**，与只删除末段逐题同分。完整标注原话覆盖均为 **19/32**。两臂新增 **24/24** 次真实原生答题，通过输入与判分复算。逐条必填的后台形成墙钟 **74.19 秒**，名单协议 **15.98 秒**。12 次附加重排调用 P50／P95／P99 为 **86.10／439.54／439.54 毫秒**，整批必填试验 **82.19 秒**。原 SDK 全链路召回和首 Token 未测。

摘录确实可以压缩同一批已选原文。对于这组已接触历史，形成没有覆盖此前漏交的原话，追加摘录没有带来相对只删除的收益。保留该诊断，不加入 Advanced 默认。后续优先用新的完整公开开发历史验证条件所限定的对象是否有明确出处，并用固定回放先测形成覆盖，再决定是否跑原生答题。正式留出封存。

24 回执入口 `persona-scoped-excerpts-HDD2XLSS/report.md`。列表和必填协议的冻结清单 SHA-256 分别为 `b3bd6543b4c2c08ab3980dfb02400179bc2ba5e990802f72e91c9fe6c40024c8` 和 `81ffce1bcb17374c09fb26f47621844bffef38a3a1f94b9e7b60f439d00903af`。原生独立复判分别为 `c1b48923a785b7206d3744464f2b879b65363a63a734cbb44f50ca45cb1ff30f` 和 `587ab0aa721647e7758bd0d053d41e677d774d95431d3ea6ccaa85fd7d1a21ed`。必填形成归因 `required/formation-funnel.json` 为 `60e8447fea2bacaac97a5e0b883b49dcc027fccd19229fd1f4d1c5f03e51d5c7`，覆盖归因 `required/coverage.json` 为 `64eeeceba52aaf6e8372e50c8db43958f00fe1e439bbd062c3c198633efa2796`。

### 逐条复查首轮漏掉的画像发言

`f5c51beb` 调整可选的 `review_unselected_reports`。后台第二轮对每条待复查发言单独输出明确判断，可弃权，也可补一条带同源引文及条件的自述。发言位置由必填字段对应，发布前继续核验出处和消费进度。SDK 原有首轮多条自述提取保留。可在 `profile.review` 和 `profile.span.review` 的绑定选项启用。[Python 与 TOML 接入](../docs/guides/advanced.md#后台检查未形成自述的发言)

在 24 从两份此前没用于本组试验的已接触 PersonaMem-v2 公开开发历史和一份 LoCoMo 公开开发历史重建两套 SQLite 和正文。三份历史完整输入，以冻结散列选取。两臂同用精确引文、`context` 条件字段和 Qwen 27B，依据逐请求摘要复用同一组 **94** 次首轮形成收件。每臂 **91** 次公开历史复查，只改变第二轮输出协议。下表的覆盖从原生公开标注事后定位来源，表示来源上至少形成一条画像。

| 完整开发历史 | 原始发言 | 画像，原版 → 逐条 | 带条件，原版 → 逐条 | 标注来源命中，原版 → 逐条 |
| --- | ---: | ---: | ---: | ---: |
| PersonaMem-v2 第一份 | 223 | 29 → 35 | 10 → 10 | 13/78 → 15/78 |
| PersonaMem-v2 第二份 | 247 | 31 → 50 | 7 → 11 | 5/58 → 7/58 |
| LoCoMo | 689 | 350 → 385 | 43 → 35 | 14/18 → 14/18 |

LoCoMo 的交付潜力需结合新增和失去的证据。画像净增 35 条，其中新出现 67 条、原有 32 条未再形成。15 道已归档开发题的标注来源命中各增、减一次。PersonaMem-v2 在 54 道公开开发题中的可定位标注来源共有 136 次，新增命中 4 次。该表测量形成覆盖，答题成绩另见原生小样。

合成案例以受控空首轮触发真实模型复查。重新打开 SQLite 后，使用明确适用条件得到一条带原始版本的 CSV 自述。显式空条件、不同条件、其他空间各返回空。撤回原始来源后，专用事实查询与按引用直读都不再交付旧事实。24 的 **386** 项 SDK／HTTP 测试、**145** 项评估契约和定向 Ruff 通过。第一次长跑遇网关超时。恢复批次另建存储，按原请求摘要复用已核验收件，并按相同请求重试；恢复批次墙钟 **502.09 秒**，离线独立复算 **19.72 秒**。

24 原件位于 `profile-per-message-review-HhXfjnxF/retry/report.md`。形成冻结清单 SHA-256 为 `b854ea5cf26bdd2cf910b5fbcd0d6b2e39eb3740c80867ef2b60fcff08b716c9`，独立复算为 `e50ae9b1fe4ce668c754114f5e3f9414e99197bba669404def7fd4a429cd1329`，公开标注来源覆盖为 `3ddce9f6cccd15e22e90d93ed61c9968b690b46dc57d4ac0e91cc96eea5bfc66`。合成读取及撤回复算为 `6cb5aa6e53e74d505ec253899153e9947dc2971e2aeaeb231e676a616ddefa9d`。

**LoCoMo 原生作答。** 由同一个 Advanced 读取配置重开两套形成存储，重新用 Conan 建索引，再用共享 alime、相同 Qwen 27B、**48,000 字符／160 条**上限和原生判分完成 **5/5** 对。旧复查、新复查和归档 Advanced 均为 **5/5**，同题归档原生 MemOS OSS 为 **3/5**。新复查对旧版 **0 胜、5 平、0 负**，对归档原生 MemOS OSS **2 胜、3 平、0 负**。五道入模全部变化，共新增 62 次画像入模引用、移除 46 次。**20/20** 次实际答题及裁判响应通过独立复算。两臂召回 P50／P95／P99 分别为 **0.90／1.07／1.07 秒**、**0.69／0.97／0.97 秒**，各五次，首 Token 未测。单份历史的满分小样用于回归检查，Advanced 默认沿用原装配，正式留出封存。

LoCoMo 在形成层新增 53 个支持画像的来源，同时失去 16 个原支持来源。带条件的 10 条旧画像未再发布，新增或改写的带条件画像不足以弥补降幅。下轮应在不同的完整公开开发历史上复核原话范围和真实适用性，优先检查第二轮是否误弃了可以保留的条件。原生冻结清单 `native-smoke/plan.json` SHA-256 为 `dd1532853227f64a47947f397539387c73e01dd59ffe9328917f007f38d3a8ff`，独立复判为 `c25d3338364927672e8fa7e7996d0734973fd429a3c48d88ca6b87cd82d606e4`。来源版本差异 `formation-identity-diff.json` 为 `4ef1c780654acad1db56ab47cf28f0b0fd64b6140054b826dee56229fa217d2a`。

### 保留同一发言中落在引文之外的条件

复查前一轮 LoCoMo 少掉的 **32** 条画像。16 条来自同源的其他有效提案，5 条逐条判定为弃权，另外 **11** 条提案已给出条件值，首次引用区间没有覆盖该条件，因而在引文复核之前被过滤。归因由原始发言、模型收件和 SDK 提案离线重建，未调用新模型。

`9e754334` 修复启用 `condition_keys`、`confirm_self_reports` 和 `repair_self_report_quotes` 的形成路径。已声明的条件只在同一原始发言中有字面依据时才交给现有复核。发布时检查最终区间同时包含原引文和全部条件。配置沿用现有接入方式，修复沿用同一次后台确认调用。[接入与版本核验](../docs/guides/advanced.md#复核时补齐原话中的适用条件)

在 24 重建前一轮三份完整已接触开发历史。两臂用同一个后台配置、Qwen 27B 和原始版本，**94** 个首轮模型请求逐一匹配并复用。各臂 **91** 次遗漏复查中有 76 个请求相同，**85** 次确认中有 55 个请求相同。新增 **130/130** 个模型请求取得核验收件。前两阶段的接受结果会影响后续待复查和确认集合。形成墙钟 **211.85 秒**，离线复算 **16.84 秒**。

| 完整公开开发历史 | 画像原版 → 修复 | 带条件原版 → 修复 | 事后标注来源命中 |
| --- | ---: | ---: | ---: |
| PersonaMem-v2 第一份，223 条 | 33 → 35 | 10 → 13 | 13/78 → 15/78 |
| PersonaMem-v2 第二份，247 条 | 36 → 37 | 9 → 10 | 7/58 → 6/58 |
| LoCoMo，689 条 | 371 → 380 | 35 → 52 | 14/18 → 16/18 |

LoCoMo 的 **11** 个历史漏交候选来源中，有 **5** 个补回了带条件的画像。真实 Qwen 形成的一个恢复项从新打开的 SQLite 回读，核对同一原始版本及条件字面区间。适用条件返回一条事实，显式空条件、不同条件和跨空间查询返回空。撤回依据后，按条件查询和按精确引用直读均返回空。24 上通过 **387** 项 SDK／HTTP、**145** 项评估契约和定向 Ruff。

24 原件为 `profile-conditioned-recovery-pNFNhfPj/report.md`。历史淘汰归因 `details/omission-attribution.json` SHA-256 为 `0c46442142e7032faa0476f4715d5ee189bb3d4c11e1c62dae9bb87a468d1771`，本轮冻结清单为 `94bb1199b0185e00ec0ced02bb31df3aa56c5ea00919e3ba3ca30e058ff1a61a`，独立形成回放为 `57d5b806f70f6021509dd4e968675bb0834a7890e94cf73469e689a4c939090e`，标注来源覆盖为 `d54dc7167e8aaa728452495c7c5d90b304a0a9152df26e3166199a0e166f1235`，条件查询及撤回核验为 `59f3b6dfc2c3c1218c60134fd8148d5f27cfcb127643278ec4d113bcc139e776`。

**LoCoMo 原生作答。** 从同一公开开发历史另取前轮五题之外的五题，冻结题号并重开两套形成存储。两臂使用相同 Advanced 召回、Conan、alime、Qwen 27B、**48,000 字符／160 条**预算和原生判分。请求省略结构化条件属性，交付的画像继续保留原话限定语。五份入模全部变化，新增 16 次画像引用、移除 20 次，四题实际交付了此前漏交来源的条件画像（合计 5 次）。事后标注来源在画像中的覆盖两臂均为 **3/5**。

计划 **5** 对、共同有效 **4** 对。前版、修复版和归档 Advanced 各 **4/4**，同题归档原生 MemOS OSS **3/4**，修复版相对两组 Advanced 逐题同分。另一个修复版请求三次触及原生输出上限，没有生成正文，前版未派发。保留该无效记录后，从冻结召回产物恢复剩余三题，成功取得并独立复算 **16** 次答题和裁判收件。五次在线召回 P95 为 **0.86→1.00 秒**，首 Token 未测。修复保留在现有可选画像流程，本轮保持 Advanced 默认装配及正式留出。

原生计划 SHA-256 为 `e07052698ad2d3083f2ea5590ea61ae678ef6f4fb98d1055bd4efead6e5ed443`，恢复后的独立复算为 `d9966c96c51c825111b31cc8b7504440c46658335a2e687b1ebeea6e736dd667`，条件画像实际交付归因为 `a63e8ba3be5b6e4463c9e16616e0370b1bcd5a81a5af578cd4cabf77aa6cba0d`，完整五题的同题原生 MemOS OSS 离线复算为 `151e39ca59c3cac3abf45d228186441782412b6b376f70cf314ad08f638e11be`。

### 补查确认未通过发言中的其他自述

在两份 PersonaMem-v2 和一份 LoCoMo 已用公开开发历史上，逐请求复用实收的形成响应，完整重建原 SQLite 和正文。三份历史分别执行 **9、10、66** 次确认，有 **7、14、31** 条发言的提案全部被驳回。原装配在确认前决定补查范围，这些发言在最终没有画像产出。该核对只定位待复查发言，未推断它们必然包含有效自述。24 归档 `$B/receipts/profile-confirmation-dropouts-rTT9YLWX/audit.json` SHA-256 为 `20eb00083768524077de456471b8ceb08d80a5a8aef531e2e27d9a9e8746bcc5`，零次新增模型请求。

对同三份历史交叉核对前一个配置曾发布且通过确认的精确引文。原版和当前版均使用同一来源版本。在全部被驳回的发言中，找到 **2** 条与当前驳回区间完全分离的既有自述，分别来自一份 PersonaMem-v2 历史和一份 LoCoMo 历史。`$B/receipts/profile-distinct-archive-opportunity-GkSkD2bu/audit.json` 的 SHA-256 为 `1b5b36e7f4bf5cb4f5f8d0fd353f9ee51acd433c38e2aa67e436fe5311442305`。这两条用于定位潜在可恢复内容，模型重新确认及下游验证各自计量。

在原三份历史的隔离存储中，给新复查阶段注入这两条已归档的替代引文，随后重开 SQLite 核验正常 SDK 的发表路径。基线 **452** 条画像逐条一致，新增 **2** 条都可按精确版本回读，均为无额外条件的自述。旧模型请求指纹与归档逐项一致。该受控回放没有新增模型请求，原件 `$B/receipts/profile-distinct-counterfactual-ux44THsx/verified.json` SHA-256 为 `3bf5d179d1cc10ded11c4d3904bccd585da0684e737b7272dffc4dea2ca15f9d`。

从已建索引的 LoCoMo 历史归档复制两臂，只向候选通过正常 SDK 发布其中一条已归档画像。对冻结的 **15** 道公开开发题实际调用 Conan 和 alime。基线索引不重建，候选只新增 **1** 个向量编码请求。**3/15** 道入模正文改变，其中 **1/15** 道实际交付了新增画像。候选副本上确认跨空间不可直读，撤回原始版本后在向量索引未同步时直接读取也返回空。此处使用旧归档的确认结果，未执行答题。`$B/receipts/profile-distinct-delivery-hNg83fU3/verified-delivery.json` 的 SHA-256 为 `ba77b2410bab812af6a30885044f9458a9baf2962618b80b6806af6443291adf`。

真实 Qwen 复放在两份 PersonaMem-v2 历史和一份 LoCoMo 历史结束。两份 Persona 分别复查 **7** 和 **14** 条发言，画像数量维持 **35→35**、**37→37**。LoCoMo 复查 **31** 条发言后从 **380→387**，原有画像逐条一致，新增 **7** 条中有 **3** 条明确条件。首轮有一份补查响应类别非空、引文为空，导致 Persona 批次中止。`8f3dfe39` 仅在补查阶段把空引文视为弃权，常规抽取维持原校验。保留旧回包并复用，续跑只新增 **6** 次有效生成收件，含首轮共 **40** 次。此次续跑约 **90.97 秒**，再次独立复放约 **9.59 秒**。退出后逐字复核新增事实的来源版本与引用边界。24 的 **407** 项 SDK／HTTP 和 **152** 项评估测试通过。续跑收件 `$B/receipts/profile-distinct-abstain-resume-25h77EIR/verified.json` 的 SHA-256 为 `c0fd5c39c843c076351e63b9d752c4351741eca77aed2798782f9fea17d7129f`。

在隔离副本中经正常 SDK 发布上述 **7** 条真实新画像。固定 LoCoMo 的 **15** 道开发题，实际召回使用 Conan 和 alime，预算 **48,000 字符／160 条**。**14/15** 道交付改变，**13/15** 道实际交付至少一条新画像，合计覆盖 **6/7** 条，**3/15** 道交付附明确条件的新画像。只新增 **1** 个向量编码批次，跨空间直读拒绝，撤回后旧画像立即失效。在线召回 P50／P95／P99 为 **621／827／827→617／1,000／1,000 毫秒**，该小样不足以判断延迟变动。固定前五题开展同配置原生答题。原件 `$B/receipts/profile-distinct-live-delivery-Gies3hPD/delivery.json` 的 SHA-256 为 `3a9990a6f592e8556828abced5315f237c2d3583e212d326472fdb82a38513cf`。

`e1187a73` 为 `profile.span.review` 增加 [`review_distinct_after_confirmation`](../docs/guides/advanced.md#提案全部驳回后检查同一发言中的其他自述)。重看对象只包括提案全部被驳回的发言。引文必须和原驳回区间不重叠，独立复核后仍满足该条件才能发布。定向用例验证了一个可发布的独立自述和一个因复核时扩大到驳回区间而被拒绝的提案。24 通过 **407** 项 SDK／HTTP 和 **152** 项评估测试。使用新提交关闭选配重新回放三份历史，事实和原调用指纹逐项一致，`$B/receipts/profile-distinct-disabled-ptTay4qN/audit.json` 与基线报告逐字相同。真实模型复放 `$B/receipts/profile-distinct-development-Q0g16SpP/` 已启动，原先已确认的事实逐条与归档核对。该项为后台选配，默认保持原形成策略。

原生配对在相同 **48,000 字符／160 条**、Qwen 27B 和官方评分下完成。前五题中 **4/5** 对共同有效，原画像与添加七条画像的候选均为 **3/4**，**0 胜、4 平、0 负**。一题候选达到原生输出上限且无正文，继续保留在计划分母。独立复算 **9** 份有效答题交换和 **23** 次模型成功收件。实跑约 **725.44 秒**，含准入等待及重试。固定交付后再作原生来源归因，13 道实际使用新增画像的题均未命中该题的官方标注来源。该线索仅解释本开发样本的证据来源，标注未参与召回和样本选择。当前未观察到答题增益，继续选配。原件 `$B/receipts/profile-distinct-live-delivery-Gies3hPD/native-verified.json` SHA-256 为 `6dc0d047459db7434b24ee21555f4117359eb7a66c37c463e6e2d8123a5dd4ca`。

#### 用原文坐标重建交付的条件画像

原 `inline-profile-v1` 回执只能用原话区间重建无条件画像。带条件的引用包含条件摘要，缺少条件信息时无法逐字重建。`8ddee280` 的 `inline-profile-v2` 同时校验内联来源的版本、画像引用和实际交付内容，从已确认引文中记录每个条件的坐标。回执保存条件键及坐标。正文、条件值和引用均从原始历史重建。只能保存到本次请求或没有可复原完整条件的证据仍沿用原有的归档约束。旧回执按原代码核验。

24 从原 SDK 的 SQLite 与正文隔离副本回读同一批七条真实新画像。旧适配器 **4/7** 条可重建，新适配器 **7/7**。逐字核对三条条件画像实际出现在三份已归档答题上下文中。另从两份轮换完整公开历史回读 **52/52** 与 **33/33** 条当前条件画像，重建后的内容、引用及条件值均与实际证据或语义库一致。该项为离线审计，零模型调用。24 的 **153** 项评估测试通过。

24 回执 `$B/receipts/conditioned-profile-recipe-C5zgU9LJ/replay-verified.json` SHA-256 为 `965eee38f92df0c62d750f3fe790cb0e230f5923f387d99458dbbf08751bde12`，`rotation-verified.json` 为 `42dfc26c3e159fa2279ff0c60106b9931c4537244b77a527dd5cf246658233b7`。两份回执对应同目录的 `replay.py`、`replay-rotation-batch.py`，原存储保持原样。

### 在两份轮换历史上验证条件画像

24 按冻结摘要从两份完整 LoCoMo 公开开发历史各取五道题，避开前一轮画像实验使用的历史。历史原始发言分别为 **681**、**680** 条。候选从空库启动正式 `BestMemory.advanced()`，显式配置具名参与者、`context` 条件、遗漏复查和引文修复。使用 55d0d0ab、SQLite 语义库及本地正文和向量索引。比较同题已归档的 Advanced `0d84cf17a278` 与原生 MemOS OSS，使用相同的 Qwen 27B 服务、Conan、alime、**48,000 字符／160 条**上限及原生作答和判分。对两组归档和新候选的作答与裁判收件分别离线复判。

| 开发历史 | 共同有效 | 条件画像候选 | 归档 Advanced | 同题归档原生 MemOS OSS |
| --- | ---: | ---: | ---: | ---: |
| 第一份 | 5/5 | 3/5 | 4/5 | 4/5 |
| 第二份 | 5/5 | 5/5 | 5/5 | 3/5 |
| 合计 | **10/10** | **8/10** | **9/10** | **7/10** |

相对归档 Advanced 为 **0 胜、9 平、1 负**（−10 个百分点），相对同题原生 MemOS OSS 为 **3 胜、5 平、2 负**（+10 个百分点）。原生输出均有效。候选召回 **P50／P95／P99 为 0.72／1.06／1.06 秒**，样本数为 10，首 Token 未测。分别耗时 **738.71／839.26 秒**完成写入、形成和索引，两份历史并行并共享两路生成。后台 **411** 次形成取得收件，生成尝试 **418** 次，七次无有效收件已重试恢复。十题共 **20** 次候选答题和裁判调用。

两库含 **377／363** 条当前画像，**52／33** 条条件画像逐字定位到对应当前原文版本和区间。画像入模 **993** 次，其中带条件 **71** 次。归档 Advanced 完整交付 **11/12** 次标注原话，候选 **10/12**，二者可追溯标注来源均为 **11/12**。71 次条件画像交付均未连接这批题的标注来源。唯一退化题两臂均完整交付该题标注原话，候选的 160 项中有 105 条画像，归档 160 项均为原文证据。现有结果支持拆开验证证据数量、选择顺序和答题影响。

从同一候选持久化库复跑这十个开发请求，仅取消组装器已有的事实覆盖豁免。精排评分覆盖等组装前阶段的计数一致。画像入模 **993→975** 次，带条件 **71→61** 次，标注来源可追溯次数 **11/12→12/12**，完整原话交付 **10/12→8/12**。十份上下文均改变，未重答。保持 Advanced 默认，未扩跑同配置的剩余题，正式留出封存。

24 原件位于 `scoped-profile-native-transfer-I1HNL01v/report.md`。冻结计划 SHA-256 为 `0d395c39903c6e49be355db2abd35602082ad3e2f70a987c033eb40504ffb105`，三方独立复判汇总 `first-independent.json` 为 `b964d9a5d75d4e8d5827d200edc520ed0969bdc8fd51cc0cb3904705cbfaeab9`，持久化核验为 `7c2d6bee7ca4c154e3cc01f1fc52f954fd0a0e526df88afa5cd665d93fcc9f59`，事实覆盖消融为 `ef03e6df265b29eefcad2f5b097af4f7104e4d2203908be565adeda439b44974`。

### 让完整原话承接单一来源的重排名额

在 24 复制此前两份 LoCoMo 及两份 PersonaMem-v2 的公开开发语义库及正文。LoCoMo 复用持久化 Conan 索引，基线重新召回的 **10/10** 份交付与原生归档逐字相同。PersonaMem-v2 从归档语义库重建索引，按公开范围冻结每份历史五题，两臂共用索引。两项内部固定候选池、Conan、alime、Qwen 27B、**48,000 字符／160 条**和各自的原生判分。各题候选集合、正文摘要和融合分逐项核对，重排实际评分条数逐题一致。原生答题和裁判回执单独复算。

实验通过 SDK `reranker=` 注入。仅当一条派生证据具有唯一的原始来源版本，而且本次可评分候选已有该版本的完整原文，才用原文承接该派生项的评分名额。未评分证据仍可参与组装。原文窗口、多个来源及显式证据组维持原有路径。按引文坐标匹配的预案 **0/10** 触发，因核心仅在最终交付时附加引文坐标。最终试验使用重排器已有的完整原文及版本引用，权限和留存核验走原路径。

| 公开开发任务 | 共同有效 | 原条件画像装配 | 完整原文优先 | 同题归档 Advanced | 同题原生 MemOS OSS | 完整原话覆盖 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 10/10 | 8/10 | **9/10** | 9/10 | 7/10 | 10/12 → 12/12 |
| PersonaMem-v2 | 10/10 | 6/10 | **5/10** | 待同题验证 | 待同题验证 | 16/22 → 16/22 |

LoCoMo 相对原条件画像装配 **1 胜、9 平、0 负**，相对归档 Advanced **1 胜、8 平、1 负**，相对原生 MemOS OSS **3 胜、6 平、1 负**（+20 个百分点）。画像入模 **993→147** 次。补回完整原话的两题中，一题由错转对，另一题两臂均答对。PersonaMem-v2 相对原装配 **0 胜、9 平、1 负**，参与重排的画像 **120→0** 次，最终入模 **47→1** 次。唯一退化题两臂都完整交付四条标注原话中的三条，画像交付 **6→0**；这六条画像均来自其他来源，无法凭本轮归因确定答题翻转的原因。

在线召回 P50／P95／P99 分别为 LoCoMo **0.67／0.84／0.84→0.67／0.83／0.83 秒**，PersonaMem-v2 **1.74／1.96／1.96→1.73／1.85／1.85 秒**，每臂各十次，首 Token 未测。两项原生结果方向相反，这一策略保留在研究回执，Advanced 默认沿用现有装配。Persona 的基础对照是同画像库的原重排器，同题原生竞品及独立历史仍待验证。正式留出封存。

24 原件为 `profile-full-origin-rank-kBTBQyA0/report.md`。LoCoMo `plan.json`、`native-independent.json` SHA-256 分别为 `c04077b4e80009c4133a245c46207f1cbee4ed8bf871fb8d8607e4266ced8a47` 和 `685eccbc08832775c09c8e48e435463464b78e2c0de4622e5d440b5e81e19644`，PersonaMem-v2 `persona-native-independent.json` 为 `1c8d4951a836dc9d25c887c1e06a71c1f06585a83263a55046043f4b6cdca345`，事后覆盖复算为 `657552eda68f4cf3f1efeaf67b0e0eb78fd5cbe4e5421b18232d40ab8be02967`。

## 后台 Reviewer 按空闲槽位补组

`d53d2525` 调整 `ReviewProcessor` 的后台批次调度。各组仍按现有策略划分，最多同时执行 `max_parallel_groups` 组，空闲槽位立即接下一组。结果按输入组顺序提交。在任何组失败时停止派发，等已在途的组结束后报告失败，记忆和消费游标保留在重试前的状态。`90e8b3e4` 让原有 Advanced 配置测试分别检查分组均执行和发布顺序，并保留原子重试检查。24 上 **389** 项 SDK／HTTP 和 **145** 项评估契约通过。[形成插件与并行配置](../docs/guides/formation.md)

24 用真实 SDK 配对回放前版 `55d0d0ab` 与 `d53d2525`。每臂五轮，分组并发上限为 4，共享生成并发上限模拟为 2，逐轮核对输出顺序和模型调用次数。归档耗时取公开开发历史的 Qwen 服务响应记录，包含重试，按 1/100 缩放用于回放。在线召回、首 Token 和实时模型吞吐仍待实测。

| 后台回放 | 分组数／请求次数 | 前版中位耗时 | 滚动补位中位耗时 |
| --- | ---: | ---: | ---: |
| 不均匀延迟 | 20／20 | 350.51 毫秒 | 248.51 毫秒 |
| 均匀延迟 | 20／20 | 219.45 毫秒 | 219.46 毫秒 |
| 归档响应时间分布 | 73／210 | 3261.52 毫秒 | 2761.29 毫秒 |

原件位于 24 的 `rolling-review-groups-EtppygwU/report.md`，`replay-comparison.json` SHA-256 为 `e76a4c3ffb612e148017576ce7db7eac7a0ccd4d929824daff831bdd99a151d9`。这次改动沿用现有形成和召回配置，已启动的原生配对继续使用原冻结 SDK。

## 带期限的并行查询扩展

`2121ab2a` 让可选的 `model.query` 同时启动原查询和模型改写。新增 `expansion_timeout_seconds` 覆盖生成与补充检索；期限到达时继续交付原查询结果。原查询与补充查询共享读取范围和引用白名单。24 的真实回环 HTTP 验证模拟模型挂起，SDK 与 HTTP 各取消一次改写，均返回相同的有权原文与版本；传入空白名单时无需生成。375 项 SDK／HTTP 和 144 项评估契约通过。[SDK 与 TOML 接入](../docs/guides/retrieval.md)

使用同一份可导入 SDK 装配，在普通 Advanced 的 BM25 通道上启用最多 2 条扩展、2 秒等待。向量与 alime 通道、形成结果、原生答题、评分及 **48,000 字符／160 条**上限保持相同。只用用户当时可见的检索问题生成扩展。题目按冻结摘要抽样，覆盖四份 PersonaMem-v2 与五份 EventQA Full 已接触的完整公开开发历史。

| 开发范围 | 共同有效 | 官方 Advanced 同题 | 启用扩展 | 同题对照 | 候选相对 Advanced 胜／平／负 |
| --- | ---: | ---: | ---: | --- | ---: |
| PersonaMem-v2 | 16/16 | **7/16** | **7/16** | 同环境归档原生 MemOS OSS **10/16** | 0／16／0 |
| EventQA Full，串行复验 | 5/5 | **4/5** | **4/5** | 同题归档原生 BM25 **4/5** | 0／5／0 |

Persona 的普通 Advanced 16/16 道逐字复现已核验的归档交付，再按同题与候选重答。32 次实际回答独立复判。候选相对 MemOS OSS 为 **0 胜、13 平、3 负**，差 **−18.75 个百分点**。改写有 **15/16** 次实际收件，一次达到扩展截止。15 道题改变最终交付，BM25 本地召回共加入 40 次新引用，全文和向量融合后的候选版本集合逐题相同，最终交付新增 59 次引用。判分完成后核对标注，完整原话覆盖由 **15/44→17/44**，新增两条均为用户原话。三道竞品独胜题的覆盖 **2/10→3/10**，作答结果均未改变。两臂召回 P50／P95／P99 分别为 **4.74／6.20／6.20 秒**和 **4.75／5.19／5.19 秒**，共四份并发历史。小样的尾部变化不单独用作性能结论。

EventQA 的五路并发验证有 **0/5** 个改写在期限内收件，全部逐字复现原交付。随后沿用同题与同装配串行复验，改写 **5/5** 次收件，4 道题改变词法和融合排名，最终交付仍 **5/5** 份相同，两个候选运行各答对 **4/5**。并发／串行候选的召回 P95 分别为 **10.64／4.32 秒**。对照成绩复用已独立核验的同题原生输入，EventQA 最强外部竞品和正式留出仍待验证。本轮结果支持保留选配，官方 Advanced 继续使用原召回装配。首 Token 未测。

24 的 `$B/receipts/query-expansion-JW9aaIdD/` 保存实际装配、完整持久化副本、召回、原生输入、收件和判分。`persona-uNzFmmrN/verified.json`、`eventqa-wmHcXIf7/verified.json`、`eventqa-serial-Bz5HRuKR/verified.json` 的 SHA-256 依次为 `270a1477f29bd01eec12ee59d103570993ec4d8954663ffe8b7449669a81611f`、`031a544d445b453ce035179d8ec9cc0acc1c119f93c9896756f86a242c72f01e`、`f675e9fe8c410a793c4db7e126664ae48963d8fe51fccee7cd5ce4ea8cbfb3f1`。各目录的 `trial.py` 使用 `verify` 模式离线复算。根目录的 `stages.py` 复核每个阶段的引用变化，`stages.json` SHA-256 为 `bb4d26a748fb55a1c854c71554676ca4858a41ef09ce0030fe51c573ba09375a`，Persona 的 `coverage.json` 为 `522c54df323b894f398b294ef02d91845a33d6005047c7ff5001cfe0fb1d3924`。

## 由真实检索查询选择长文覆盖范围

在 24 对五个公开开发面板冻结 **26** 道题。选择器只接收 SDK 收到的真实检索查询，要求 Qwen 在局部精确证据与广覆盖之间选择。题集名称、任务标签、原生答案、得分及候选证据均未发送给选择器。固定同一网关、温度 0 和关闭思考。首轮误读了归档的带答题模板字段 `question.text`，24 次返回全部选择广覆盖，另外两次超时。保留该回执。正式探针改用评估入口实际传给 `recall` 的 `question.raw`，范围不变。

从已经独立核验的两臂原生回执做逐题选择重放。两臂原题、模型、辅助模型、评分协议、预算和归档原始查询摘要均匹配。配置保持各自原装配。判为精确时选紧凑片段臂，广覆盖或超时时选宽证据臂。未重新发起召回、答题或裁判模型请求。

| 公开开发任务 | 共同有效 | 紧凑选择 | 宽证据 | 紧凑片段 | 按请求选择 | 同题原生对照 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| FactCon 32K 单跳 | 5/5 | 5 | 1/5 | 5/5 | 5/5 | agentmemory 1/5 |
| FactCon 262K 单跳 | 5/5 | 5 | 0/5 | 4/5 | 4/5 | agentmemory 4/5 |
| FactCon 262K 多跳 | 6/6 | 2 | 0/6 | 1/6 | 0/6 | agentmemory 0/6 |
| EventQA Full | 5/5 | 0 | 1/5 | 4/5 | 1/5 | BM25 3/5 |
| InfBench 原生摘要 F1 | 5/5 | 0 | 9.78% | 4.80% | 9.78% | 宽证据同轮 BM25 12.05% |

原生对照只统计本次冻结子集。EventQA 和 InfBench 的 BM25 属于基础线，最强外部对照待验证。

选择器 **25/26** 个返回通过模型名及请求复核，**1** 次超时按宽证据重放。独立计量选择请求的 HTTP P50／P95／P99 为 **0.23／1.04／60.09 秒**，排队 P95 **1.20 毫秒**。该超时来自探针配置的 60 秒传输窗口。选择保住本样本摘要宽覆盖分数，EventQA 错过了 3 道紧凑片段独胜题，多跳也漏掉紧凑片段唯一答对的题。暂保留研究候选，优先验证基于实际证据的判断与有界在线等待。

同一计划每组按冻结题序取前两道，从归档重开独立 SQLite、正文及向量索引，调用正式 SDK 的 [请求级覆盖选配](../examples/advanced_coverage_routing.toml)。四次精确路径跳过整篇重排，六次宽路径继续整篇重排，均收到真实 Conan 和 alime 响应。**10/10** 道的引用、顺序及入模正文精确复现选择的原生臂。再用真实 HTTP 对精确及宽路径各核对一次，与直接 SDK 的证据逐项一致。SDK 召回 P50／P95／P99 为 **1.13／3.50／3.50 秒**，不含前一轮的分类等待。核验 `routed-sdk/verified-sdk.json` SHA-256 为 `7a568d997ca1e919ff75383624116e2ce5be6768795e7dac599201f609563da5`。

再将 1.5 秒在线分类上限与正常召回串联，同样十道题真实请求 Qwen、Conan 和 alime。**10/10** 次返回模型匹配，精确／宽选择仍为 **4／6**，正文和引用 **10/10** 道与已核验原生臂相同。受控触发分类截止后选择宽证据；两个覆盖分支的真实 HTTP 交付与 SDK 一致。分类等待 P50／P95／P99 **0.33／0.67／0.67 秒**，分类加召回为 **1.37／2.67／2.67 秒**，各十次。时间仅计这两个阶段，未测答题和首 Token。该小样尚无生产并发对照。核验 `routed-live/verified-sdk.json` SHA-256 为 `19642e2f2c156a7f3318732acfb00c1b1fb2df911c12aa4611e0f458ac2de15d`。

24 回执 `query-coverage-raw-recall-KE4Ta7q2/` 的计划 SHA-256 为 `ae3e0d14938eb6f7baac2d393dc50db48c5cedb976e8cb24a5bb0dc0b542a982`，`verified.json` 为 `6e39e65568c88576b82785081646c5ff2afc5b820c5014f1e9bfc739115c6af5`，`routing-reuse.json` 为 `8dfea5e4a2b10af5379760c7c41d5b62c88514ddfe7107c2fa6b930032dd458b`。初次误读字段的原件为 `query-coverage-selector-bQNCtYME/verified.json`，SHA-256 `854b412ba0cdcab57c0eb16916f9ae4d99a96034f7544781eacb8b88ac7e1a65`。

### 复验实际短证据与按需二次判断

在 24 用实际检索查询和原生紧凑臂的完整入模证据复验充分性判断。先核对每份正文的 SHA-256、两个原生分数及相同协议，冻结 **26** 道前轮探针和 **38** 道额外题。所有题均来自已接触的公开开发历史，其中 **20/64** 道也参加过早期 45 题的充分性诊断。最大证据输入为 12,000 字符。本次照常核对查询和候选，答案、任务标签和原生判分不进入路由请求。按路由选择复用原生答案与判分，零次新作答、形成或辅助检索。

| 公开开发范围 | 共同有效 | 宽证据 | 固定紧凑 | 查询路由 | 查询加短证据 |
| --- | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳，前轮 | 5/5 | 1/5 | 5/5 | 5/5 | 3/5 |
| FactCon 262K 单跳，前轮 | 5/5 | 0/5 | 4/5 | 4/5 | 3/5 |
| FactCon 262K 多跳，前轮 | 6/6 | 0/6 | 1/6 | 0/6 | 0/6 |
| EventQA Full，前轮 | 5/5 | 1/5 | 4/5 | 1/5 | 3/5 |
| InfBench 摘要，前轮 F1 | 5/5 | 9.78% | 4.80% | 9.78% | 9.78% |
| FactCon 32K 单跳，额外题 | 10/10 | 4/10 | 10/10 | 10/10 | 8/10 |
| FactCon 262K 单跳，额外题 | 10/10 | 2/10 | 10/10 | 10/10 | 4/10 |
| FactCon 262K 多跳，额外题 | 8/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| EventQA Full，额外题 | 10/10 | 9/10 | 10/10 | 9/10 | 10/10 |

短证据判断 **64/64** 个 Qwen 响应通过复算，调用等待 P50／P95／P99 **0.21／0.51／0.94 秒**。查询路由在 38 道额外题的 **38/38** 个响应通过复算，等待 **0.19／0.29／0.54 秒**。短证据可帮助选择部分 EventQA 交付，但会把多道本来可由紧凑证据答对的单跳问题切回宽证据。多跳的固定两臂和选择结果均低，单靠改变选择方式无法带来本样本的多跳增益。

在第三组公开复验，事先排除前述 **64** 道和早期 **45** 道的题目身份，保留完整可见历史。组合先用真实查询判断，只有初次选择宽证据或未取得可用结论时才复核紧凑候选。只有任一环节明确选择紧凑时采用紧凑臂。两次调用共享 **1.5 秒** 截止，首轮至多 **0.75 秒**。第三组 **46/46** 道共同有效，涉及与前轮相同的三份 FactCon 历史。EventQA 和 InfBench 此前用于相同原生对照的题已经覆盖，这 46 道没有这两项。

| 同一已接触历史的新增题 | 共同有效 | 宽证据 | 固定紧凑 | 查询路由 | 按需复核 | 原生 agentmemory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FactCon 32K 单跳 | 20/20 | 7/20 | 18/20 | 18/20 | 18/20 | 16/20 |
| FactCon 262K 单跳 | 20/20 | 5/20 | 18/20 | 18/20 | 18/20 | 16/20 |
| FactCon 262K 多跳 | 6/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |

第三组 **47/47** 次 Qwen 收件通过复核，第二步只触发 **1/46** 次，组合与查询路由逐题同分。两档单跳各对原生 agentmemory **3 胜、16 平、1 负**，差 **+10.00 个百分点**。决策 P50／P95／P99 为 **0.18／0.34／0.47 秒**，基于已形成的两臂交付。组合仍在研究范围，整体在线召回、正式独立泛化和榜单成绩继续使用既定检验。

另按该份 FactCon 262K 多跳公开历史的原生 20 道配对逐题复核。宽证据、紧凑片段和原生 agentmemory 分别有 **9、5、4** 道的最终入模正文含参考字面，分别有 **19、15、17** 次答题触及原生输出上限。字面命中且同时触及上限的题数为 **9、4、4**。宽、紧凑和 agentmemory 最终分别 **0/20、1/20、0/20**。参考字面只用于事后诊断，字面相同无法确认关联路径和时态，触及上限也不能单独归因。24 回执 `coverage-query-then-evidence-FLl5KgBs/multihop-delivery.json` SHA-256 为 `458a76cf99f9f54ec87dab75eebf9d7d43a42f92e574f2d837b2647fb5800fcf`。

24 的三份独立复核分别在 `evidence-coverage-selector-gWxsJM0d/verified.json`、`query-only-coverage-transfer-UXqb98J7/verified.json` 和 `coverage-query-then-evidence-FLl5KgBs/verified.json`，SHA-256 依次为 `b6d7af0018df1575199d7040f0507e543bbffe1880d50632935a5ff73f800f19`、`d373df6996056dc5c11f3177f278e953f62db26ac71ef3ff1eddb9843898b45c`、`d3eeff44997c97ed9c791a5b55a6ed49e00408b4647c3f75383533777c92ae11`。

### EventQA Full 的 20 道原生配对

从 500 道公开开发题按冻结分层轮换取 **20** 道，排除已有三份路由实验的题目身份。五份完整历史均已在旧开发运行中用过。24 在 `bef51e8a` 从空的本地持久化存储分别运行官方 Advanced 和独立紧凑片段装配，共用 Qwen、Conan、alime、原生判分和 **48,000 字符／160 条**上限。原生输出上限为 40 Token。逐臂独立复算同题、实际入模、模型收件和判分，**20/20** 对共同有效。

| 对照 | 原生正确／共同有效 | 相对官方 Advanced 胜／平／负 | 在线召回 P50／P95／P99 |
| --- | ---: | ---: | ---: |
| 官方 Advanced，宽证据 | **16/20** | — | 2.44／3.26／3.44 秒 |
| 紧凑片段 | **13/20** | 1／15／4 | 2.12／2.80／2.83 秒 |
| 同题原生 BM25 基础线 | **15/20** | 0／19／1 | — |
| 仅查询的覆盖选择 | **16/20** | 0／20／0 | — |
| 查询后复核实际短证据 | **16/20** | 0／20／0 | — |

基础线比 Advanced 低 **5.00 个百分点**，紧凑臂低 **15.00 个百分点**。最强外部竞品尚未同环境复跑。两个路由臂从已复算的原生答题交换中选取结果。仅查询时 **20/20** 道走宽证据，两阶段判断在 **20/20** 道尝试短证据复核，最终三道选紧凑、十七道选宽。两组都逐题与官方 Advanced 同分，漏掉紧凑臂独胜的题。真实 Qwen 共 **39/40** 次收件通过模型复核，一次超时继续使用宽证据。两阶段决策等待 P50／P95／P99 为 **0.50／0.80／1.11 秒**，基于归档交付计算，未测串行端到端时延和首 Token。保持现有 Advanced 装配，正式留出继续封存。

24 目录 `eventqa-current-route-dev-DD1tQzzw/`。面板 `plan.json` SHA-256 为 `464934363599944241a00868e3b698e92dfd8ab5cad6184d804cfd00f7ea16c3`，`wide/independent-native.json` 为 `788725383b978dea2d9b688adb3cd3a37c44e1926f249d464363ccce472f0b88`，`compact/independent-native.json` 为 `4a7953ce2450c1bcaa7540419233bc995729b041116d490f97dfc338cd6cf760`。首次复判计划的 Python 元组经 JSON 重读时变为列表，冻结检查在发出请求前终止。修正计划序列化后，沿用同一证据、判定规则和原生分数，在 `routed-verified-b4cnTwBx/verified.json` 重新独立复核，SHA-256 为 `53b0dca0a550e6b0fd6522745927a756f9751bff19127f6153ed617cf0083775`。
