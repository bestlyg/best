# 全文检索与原文区间实验

2026 年 12 月 15 日在 14 服务器开展。两项实验分别与本提交的 `BestMemory.recommended` 比较，一次只启用其中一项。保持模型、原始历史、原生分块、向量索引和 RRF、48,000 字符和 160 条上限。实验均为开发复验。问题的类别、答案、标注及面板名不进入 SDK。没有修改提示或打开留出。

## 文档级 BM25 与相邻词对

[SDK 接入](../docs/guides/retrieval.md#用相邻词对补充全文检索) · `beb61aa` · `--evidence-plugin bigram.features`。只为全文通道注入已有的词对特征。查询和获准文档按相同规则提取，普通词频、长度与位置不变。每个附加特征在同一文档最多贡献一次。文档字段分别处理，避免跨字段产生短语。

**未进入在线筛选。** 两套开发池共 240 题。LoCoMo 的 8 份历史中有 1 题标注无法定位，LongMemEval-S 的 120 份历史中有 2 题无消息标注。题级完整性未变，消息覆盖没有净增益。LoCoMo 多丢失一条标注。开发池已经反复使用。

| 面板 | 完整消息，推荐 → 词对 | 新增 / 丢失标注 | 齐全题 | 换选材 / 仅调序 | 新选 / 移除引用 | 召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- | --- | --- |
| LoCoMo | 142 → 141/178 | 0 / 1 | 93 → 93/119 | 55 / 44 | 315 / 315 | 124.5 / 166.3 → 152.8 / 243.3 |
| LongMemEval-S | 211 → 211/218 | 1 / 1 | 112 → 112/118 | 108 / 12 | 673 / 619 | 166.9 / 244.3 → 258.4 / 376.9 |

独立重建 480 次双通道排名、预算遍历和交付。LoCoMo 的遗漏均来自条数上限，36 → 37 条。LongMemEval-S 分别有 7 条因字符不足被排除。按完整历史重抽 10,000 次，消息覆盖差值的描述性 95% 区间分别为 [−1.51, 0] 和 [0, 0] 个百分点，题级均为 [0, 0]。在 LongMemEval-S，同一份历史内有标注一进一出，净变化为零。未调用答题或裁判模型。

两项并行，墙钟 108.283 + 122.871 秒。推荐版在 240 题上的题序、引用、选材、区间和渲染摘要与 [首段补齐实验](anchor-delivery.md)的推荐版逐项一致。

### 复现和回执

在 `beb61aa` 的检出使用[同环境运行步骤](relative-fusion.md#复现与原件)。设置 `--tier dev-pool --panels locomo longmemeval-s --rotation 2026-W51-lexical-pool --jobs 2 --evidence-only`，第二轮只增加 `--evidence-plugin bigram.features`。用 `compare_screens.py --evidence-only` 比较两份输出，再分别用 `replay_dialogue_ranks.py` 核对两侧排名。

| 原件 | SHA-256 |
| --- | --- |
| 推荐版配置 | `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4` |
| 词对配置 | `1e17b5ad44ee046e21e42c183fbcc27fec9505414aa7103fdb4224337fbcad71` |
| `score-dev-pool-68UugWBM/compare.json` | `f2e4995fcfa2d7c6bb286b681f3f3944d9b2d194aa3fd2db3cca0873f0b045d5` |
| `bigram-rank-ADtmQqxP` 依次拼接 `{locomo,longmemeval-s}-{base,experiment}.json` | `6a4b72c28d085dce8aa50c7fbefd5127250d1a0e1d60e209ed262f0ff6163350` |

## 先交窗口会丢掉完整信息

[SDK 接入](../docs/guides/retrieval.md#优先完整交付靠前的来源) · 只使用当次可读版本中的原文坐标。窗口宽度沿用推荐版的向量块宽 800 字符。每次实验均从同提交的推荐版出发，保持官方输入历史和分块、模型、提示、工具链与预算。对话按 OmniMemEval 执行，MemoryAgentBench 使用原生任务和评分。以下均为公开开发复验。

### 初版 Quick

`26d2ec3` 的 `term.window` 在 BM25 文档排名后定位查询命中，由 `coverage.spans` 分配预算。优先给更多来源各一个窗口，有余量时再考虑同版本获准的较长区间。

离线 50 题，墙钟 64.325 + 74.676 秒。LoCoMo 15 题的引用顺序、坐标、选材与渲染摘要全部相同，标注完整 17/23、齐全 10/15，省去重复答题。LongMemEval-S 15 题共 700 → 1,343 个引用，但完整消息从 20 降至 19/21，齐全题从 14 降至 13/15。其余三项的引用总量分别为 FactCon 单跳 15 → 295、多跳 15 → 295、EventQA 26 → 590。引用更多不表示回答更准。

| 原生面板 | 有效 / 历史组 | 对照 / 推荐 / 窗口通过数 | 窗口相对推荐胜 / 负 / 平 | 回答变化 | 推荐 → 窗口召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- | --- |
| LongMemEval-S | 15 / 15 | 14 / 15 / 15 | 0 / 0 / 15 | 10 | 175.1 / 255.4 → 288.7 / 382.3 |
| FactCon 262K 单跳 | 5 / 1 | 2 / 3 / 2 | 0 / 1 / 4 | 3 | 224.9 / 256.2 → 439.2 / 538.1 |
| FactCon 262K 多跳 | 5 / 1 | 0 / 0 / 0 | 0 / 0 / 5 | 4 | 214.8 / 247.6 → 487.1 / 638.2 |
| EventQA 完整长度 | 10 / 5 | 9 / 10 / 9 | 0 / 1 / 9 | 1 | 615.4 / 850.3 → 1,504.0 / 2,010.0 |

**窗口优先未晋升。** 在线 35/35 对有效。对话参照为内部词法检索，其他三项为原生 BM25。LongMemEval-S、EventQA 按历史重抽的准确率差 95% 区间为 [0, 0]、[−27.27, 0] 个百分点。FactCon 单跳、多跳共享一份长历史，无法估计独立组区间。

两轮墙钟 337.074 + 200.701 秒。两次 SDK 各 50 次答题和裁判调用，原生对照 50 次，第二轮复用全部 35 条对照，少发 50 次。逐字节复算两份原生报告，配对结果逐字段相同。70 次 SDK 在线交付与离线逐项相同，包括版本、引用、区间、顺序、字符和渲染摘要。原比较器拒绝混合离线面板，保留首次输出，用 `eb6c36a` 的比较器在原运行检出重新核对，两个对话结果与原分项报告一致。

### 固定 320 题区分窗口边界与预算策略

开发池含 120 份 LongMemEval-S 历史和 FactCon 单跳、多跳各 100 题。LongMemEval-S 有两题无消息标注，保留在交付审计中。三项各自包含上述 Quick 的全部对应题。以下数字只描述证据，不能作为原生问答得分。

| 版本 | LongMemEval-S 完整 / 只交付部分 / 缺失消息，共 218 条 | 齐全题 / 118 | 较推荐新增 / 损失齐全题 | 齐全率差 95% 区间，百分点 | 三项并行，两侧墙钟秒 |
| --- | --- | --- | --- | --- | --- |
| 推荐版 | 211 / 0 / 7 | 112 | — | — | 见下列各轮首项 |
| `b4d6c7f` 居中窗口 | 202 / 12 / 4 | 103 | 3 / 12 | [−14.41, −1.69] | 112.420 + 132.705 |
| `b6e7dcf` 增补边界窗口 | 202 / 12 / 4 | 103 | 3 / 12 | [−14.41, −1.69] | 111.173 + 129.883 |
| `50917e4` 全文优先 | 210 / 0 / 8 | 111 | 0 / 1 | [−2.54, 0] | 113.088 + 123.576 |

三轮推荐侧按题核对原文坐标、引用顺序、选材和上下文摘要一致，模型、预算、任务、题单和原生参数一致。跨版本的提交标识和对话对照代码摘要随源码变化。两个词法窗口版本的装配指纹相同，归档必须同时绑定提交。

**定位。** 初版只检查词中心，可能错过能同时容纳多个完整词的区间。新版另试命中词右端贴边，同分保留原居中方案。用种子 20261215 和 `PYTHONHASHSEED=0` 在 14 上生成 5,000 组混合字符输入，逐起点穷举校验非负词权的单窗最高分，381 组提高，4,619 组选择不变。另检查最多三个窗口的重叠限制。真实历史中单跳、多跳和 LongMemEval-S 分别有 53、72、107 题的正文改变，分别改变 171、191、366 个共同引用的坐标，引用及其顺序没有变化。更高词法覆盖分没有修复消息被切断的问题。

**预算。** `whole_first.spans` 只在同一版本具备获准的全文备选时优先尝试全文。LongMemEval-S 改变 66/120 题，新增 136 个引用、移除 217 个。召回 p50 / p95 从 175.3 / 250.0 变为 273.7 / 402.6 毫秒。它能减少裁剪，却仍会让早期窗口占掉后续可完整交付的来源。

| 面板，各 100 题 | 推荐版引用 / 字符 | 两个窗口优先版本引用 / 字符 | 全文优先引用 / 字符 | 全文优先较推荐新增 / 移除 | 全文优先轮推荐 → 实验 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- | --- |
| FactCon 单跳 | 300 / 4,150,009 | 5,900 / 4,795,700 | 1,874 / 4,758,656 | 1,662 / 88 | 196.5 / 273.6 → 472.9 / 636.2 |
| FactCon 多跳 | 300 / 4,147,821 | 5,900 / 4,795,700 | 1,829 / 4,755,168 | 1,612 / 83 | 206.1 / 290.0 → 594.1 / 784.9 |

### 窗口复现

先按[同环境准备](relative-fusion.md#复现与原件)设置 14 上的路径及环境变量，切换到表中对应提交的独立干净检出。每个实验用新目录。下例为全文优先，初版和边界版把 `plugin` 设为 `term.window`。

```bash
D=$(mktemp -d "$B/receipts/window-dev-pool-XXXXXXXX")
plugin=whole_first.spans
args=(--tier dev-pool --rotation 2026-W51-window-pool --jobs 3 --panels factcon-sh262k factcon-mh262k longmemeval-s)
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-only --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-only --evidence-plugin "$plugin" --output "$D/experiment"
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment" --evidence-only > "$D/compare.json"
```

Quick 初版使用 `--tier quick --rotation 2026-W51-window-cross --jobs 2 --panels locomo longmemeval-s factcon-sh262k factcon-mh262k eventqa-full`。在线改用 3 个并发，去掉 LoCoMo 和 `--evidence-only`，另建目录。给实验轮增加 `--reuse-from "$D/base"`。用 `screen_report.py --run-dir "$D/$side" --output "$D/$side-report.json"` 重建两侧报告，在线联合摘要统一按 `base-report.json`、`experiment-report.json`、`experiment/paired.json` 顺序拼接原始字节。模型密钥由宿主注入。

| 原件 | SHA-256 |
| --- | --- |
| 窗口优先配置 | `89bee2491154b0f1826bb70f8164f18045198ca91700f2ce06f9a195309782b8` |
| 全文优先配置 | `4882363668dcdb367c0b2a1c7255903036d0293a65c3c9e97c59cfc211d5e1ce` |
| `score-quick-e9cUV0rq` 由新比较器复核为 `window-compare-P7rR88vm/mixed.json` | `a84f2f1279258f6c56bcb7a581a9bbcb776389216b80069a5cd856e6b6aa5a51` |
| `window-quick-vnwNq8Tx` 在线联合 | `9ee41fb2e321715e6b4958eb14aa3f737c217079492dc6ffa087b5b8cbc5bcfc` |
| `window-dev-pool-ToG5d28B/compare.json` | `66cc96e151c9f6adf279c77f40a68861a9461ca5a0d20afa0e7c1936a18b745b` |
| `window-dev-pool-EiZGIcmU/compare.json` | `7e7c90dcc7357688fdbaef4b4e96ac75f76944d673808af192b2559056cd024e` |
| `window-dev-pool-OazRxRmE/compare.json` | `45dfef27d66cfc28bc5144f41d2501150408a24ec10fa9cc590a79ea825caea3` |

## 先保留原有选材，再使用剩余字符

[接入示例](../docs/guides/retrieval.md#保留全部已选证据只用余量补窗) · `be37abc` · `--evidence-plugin remainder.compose`。检索、融合、去重和预算排序完全沿用推荐版。先将普通预算选出的每条证据按原序保留，只有在剩余条数、字符和当前位置格式费用均允许时才追加。组装器看不到全文通道的语料频率，给每个不同查询词相同初始权重，沿用 `term.window` 在未入选的完整来源中定位一个 800 字符窗口。因定位时点和权重均与前两种方案不同，此处只对同提交推荐版解释差异。

**原有证据无损。** 320 题的推荐交付与上一轮逐项相同，全部完整引用、坐标和顺序在新结果中保留。每个新增引用都复核为单个 800 字符区间。LongMemEval-S 的 120 次渲染不变，完整标注 211/218、齐全题 112/118。两轮并行面板墙钟 113.936 + 110.190 秒。离线结果只支持保留原交付这一结论。

| 开发池 | 引用总数 | 字符总数 | 追加 / 丢失引用 | 召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- |
| FactCon 单跳 100 题 | 300 → 1,053 | 4,150,009 → 4,761,598 | 753 / 0 | 196.9 / 308.7 → 233.5 / 332.4 |
| FactCon 多跳 100 题 | 300 → 1,055 | 4,147,821 → 4,761,036 | 755 / 0 | 211.1 / 311.0 → 253.8 / 362.9 |
| LongMemEval-S 120 题 | 5,182 → 5,182 | 5,758,093 → 5,758,093 | 0 / 0 | 173.9 / 240.3 → 170.7 / 244.6 |

**轮换 Quick 子集。** 另用 `--tier quick --rotation 2026-W51-remainder-cross --jobs 3 --panels locomo longmemeval-s eventqa-full factcon-sh262k factcon-mh262k`。离线 50 题，两轮各 45.939 秒。LoCoMo 15 题来自 7 份历史，标注 23/28，齐全 12/15。LongMemEval-S 15 题中有 14 题有标注，标注 21/21，齐全 14/14。两项交付逐题未变，不重复调用模型。EventQA 9/10 题有新增窗口，共 123 条。单跳、多跳各 5 题全部触发，新增 39、37 条。三个长文面板与首版 Quick 的问题不重复，但共享相同历史。两个对话面板分别与首版重复 1、4 题，不能作为独立留出。

复现时按上一节的开发池命令仅替换提交和插件。轮换 Quick 按上段参数运行，在线保留后三项及其顺序。保持原始分母，不筛除未触发补窗的问题。

| 原件 | SHA-256 |
| --- | --- |
| 余量组装配置 | `d36b3506f038c61f5c046c969ae736da340526c4894e571d06fd1fc42c8cf0c8` |
| `rest-dev-pool-tWe5A2BI/compare.json` | `846735b188576b96fecaec8696bedbfdd7dc574b3c3e4e9fecd1f6aa20bcc2a8` |
| `rest-quick-GnF1JVls/compare.json` | `42861f5bfa9f2b5730a51c233193a6588b5f1bfacfd04004c0b0e84b624299a7` |

### 余量补窗的 Quick 原生配对

三个原生面板 20/20 对共同有效，未发生失败和重试。两轮墙钟 40.321 + 32.153 秒。推荐侧和实验侧各 20 次回答请求，第一轮原生 BM25 对照请求 20 次，第二轮完全复用。原生评分不调用模型。独立复算两份报告及配对，逐项核对 40 次在线 SDK 交付，全部匹配离线原件。

| 面板 | 题数 / 历史组 | BM25 / 推荐 / 补窗通过数 | 补窗相对推荐胜 / 负 / 平 | 推荐 → 补窗召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- |
| EventQA 完整长度 | 10 / 5 | 9 / 9 / 10 | 1 / 0 / 9 | 534.0 / 714.1 → 708.7 / 935.9 |
| FactCon 单跳 | 5 / 1 | 3 / 1 / 3 | 2 / 0 / 3 | 229.7 / 269.5 → 286.5 / 403.7 |
| FactCon 多跳 | 5 / 1 | 0 / 0 / 0 | 0 / 0 / 5 | 200.1 / 210.8 → 357.8 / 434.2 |

EventQA 提升发生在交付变化的 9 题中，按历史重抽的差值 95% 区间为 [0, +42.86] 个百分点。两组 FactCon 各只有一份历史，无历史组区间。多跳有 3 题回答变化，仍全部答错。以上只作为扩样依据。在线目录 `rest-quick-native-xWcdFJtc` 的三原件联合 SHA-256 为 `fab39d913aadcffd160d19b79df02c4b48eb20cb2a7b9bac1c071aeef7507895`。

### 独立重建检索与判分

`565a470` 开始支持在原始运行检出中用 [replay_planning.py](replay_planning.py) 重新执行固定开发面板的 SDK 检索。它校验原始提交、实际配置、E5、题序、数据、原生文件、正文向量复用环境，从完整官方分块建立新索引，逐题核对阶段计数、来源版本、选材、区间、原文和答题交换摘要，再按原生规则重算判分。整个重放不请求答题或裁判服务。使用 `-P` 确保只从运行检出加载被测 SDK、协议和适配器。

在 14 上按前文设置路径与环境变量。只对原生子串评分的开发面板可选 `--reference-coverage`。它只在复核后对连续原文区间分别匹配，不跨区间拼接，不把参考文本提供给召回策略。

```bash
cd "$B/checkouts/evolution-be37abc452"
A="$B/checkouts/evolution-565a470674/benchmarks/replay_planning.py"
D="$B/receipts/rest-quick-native-xWcdFJtc"
T=$(mktemp -d "$B/receipts/independent-native-XXXXXXXX")
for panel in eventqa-full factcon-sh262k factcon-mh262k; do
  for side in base experiment; do
    "$V" -P "$A" --panel "$panel" --run-dir "$D/$side" --reference-coverage --output "$T/$panel-$side.json"
  done
done
cat "$T"/{eventqa-full,factcon-sh262k,factcon-mh262k}-{base,experiment}.json | sha256sum
```

重建 40 次 SDK 检索、复算 80 条判分记录，含复用的对照。Quick 的单跳样本中原文出现参考文本从 2/5 增至 4/5，多跳保持 1/5。EventQA 全部 10 题的问题本身已含参考文本，不能用这个指标判断是否命中。多跳也不能据字面出现推断证据链完整。`independent-native-psP4KizD` 六份文件按上方顺序拼接的 SHA-256 为 `7a90d5e9daace80c57c6c6e67e4dc5d8dc598e9c1b542385ea7a7dedbecdbbd5`。

另用种子 20261215 在 14 上构造 2,500 组混合长度、不同格式费用和已有区间的预算输入。2,304 组不变，196 组共新增 223 个窗口。无原引用移位、重选、超预算、从片段重复裁剪或坐标偏移。该项仅检查组装器契约，用时 0.997 秒。

## FactCon 262K 原生开发复验

**单跳局部提高，未通过晋升。** 每个配置在单跳和多跳上分别取得 100/100 个有效配对。各配置反复使用同样的 200 道题，单跳与多跳共用一份历史。无法估计独立历史的置信区间。题级双侧精确 McNemar 只作描述。没有打开新留出。未从局部结果拼接产品成绩。

| 轮次 | 任务 | 原生 BM25 / 推荐 / 候选，答对题数 | 候选相对推荐胜 / 负 / 平 | 回答改变 | 推荐 → 候选召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- | --- |
| `50917e4` 全文优先 | 单跳 | 39 / 41 / 48 | 16 / 9 / 75 | 49 | 218.8 / 293.8 → 500.0 / 751.9 |
| 同上 | 多跳 | 1 / 1 / 0 | 0 / 1 / 99 | 73 | 238.0 / 331.2 → 639.8 / 932.4 |
| `be37abc` 余量补窗 | 单跳 | 39 / 41 / 39 | 10 / 12 / 78 | 50 | 206.5 / 276.8 → 263.2 / 369.8 |
| 同上 | 多跳 | 0 / 1 / 0 | 0 / 1 / 99 | 69 | 215.0 / 314.6 → 283.8 / 390.4 |
| `be37abc` 仅会话复序 | 单跳 | 39 / 41 / 41 | 1 / 1 / 98 | 9 | 206.5 / 276.8 → 218.5 / 300.6 |
| 同上 | 多跳 | 0 / 1 / 1 | 0 / 0 / 100 | 22 | 215.0 / 314.6 → 248.1 / 359.8 |

**先看同一版本内的配对。** 全文优先单跳 +7 个百分点，p = 0.230。余量补窗单跳 −2 个百分点，p = 0.832，未重现小样增益。两种方案多跳各少答对 1 题。用旧版 32K、不同模型或长上下文的公开数字作直接差值均不合适。两版均保留为可选策略。

**复序单独运行。** 与余量补窗共用同一份推荐版和原生对照。实验只启用 `--session-order`，未启用补窗。200 题引用、版本与区间相同。单跳 48 题、多跳 41 题上下文顺序改变，全部与事先从原始块序号计算的渲染摘要一致。单跳的 1 胜 1 负均在顺序变化的题上。上下文完全不变的 52 和 59 题中分别有 2 和 5 次回答变化，评分均未变。

**跨轮波动。** 两版推荐侧每项 100 个上下文摘要逐题一致，单跳、多跳仍各有 4、13 题回答不同，判分相同。BM25 的单跳复用了同一份整批对照。多跳未复用整批，100 个上下文相同但 14 个回答不同，1 个判分不同。不能直接用跨轮差值归因。

### 覆盖、输出上限和得分

只在 SDK 检索重建与原生评分后，用官方归一化在单个连续区间内检查参考文字。以下分母每行均为 100。问题没有包含参考文字，完整历史中均可找到。字面命中不能确认是否为当前有效事实，也不能验证推理链。

| 实验 | 任务 | 文字已交付 | 已交付但答错 | 未交付且答错 | 原生返回 length |
| --- | --- | --- | --- | --- | --- |
| 全文优先 | 单跳 | 79 → 95 | 38 → 47 | 21 → 5 | 36 → 27 |
| 全文优先 | 多跳 | 38 → 42 | 37 → 42 | 62 → 58 | 90 → 99 |
| 余量补窗 | 单跳 | 79 → 92 | 38 → 53 | 21 → 8 | 39 → 38 |
| 余量补窗 | 多跳 | 38 → 42 | 37 → 42 | 62 → 58 | 91 → 97 |

单跳中，全文优先额外交付参考文字的 16 题里有 8 题独赢。余量补窗新增的 13 题中有 6 题独赢，但原来已能交付的题出现退化。多跳两个版本均有 42 题交付了参考文字，仍无答对。官方生成上限为 10 token，`length` 表示到达上限，不能单凭该标记断言答案错误。保留原生判分，不重写提示、不调高预算、不补答。

### 实际调用和复核

| 轮次 | 推荐轮 / 实验轮墙钟秒 | 实发 BM25 / 推荐 / 实验调用，含重试 | 推荐轮 / 实验轮节省对照调用 |
| --- | --- | --- | --- |
| 全文优先 | 1,089.127 / 360.511 | 205 / 202 / 201 | 0 / 205 |
| 余量补窗 | 307.223 / 305.450 | 98 / 200 / 201 | 103 / 201 |
| 仅复序 | 共用余量轮 / 309.973 | 0 / 0 / 201 | 未重跑 / 201 |

用独立进程按原始历史重建 1,000 次 SDK 检索，复算 2,000 条判分记录，包含复用对照。三项实验只运行了两组推荐版。按上节命令设置变量。每版在相应提交单独运行，两个长文任务原生参数相同，`plugin` 依次取 `whole_first.spans` 或 `remainder.compose`。输出到新目录。

```bash
args=(--tier dev-pool --rotation 2026-W51-window-pool --jobs 3 --panels factcon-sh262k factcon-mh262k)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin "$plugin" --reuse-from "$D/base" --output "$D/experiment"
# 只在 be37abc 的原推荐轮上另做复序。独立候选目录与补窗目录分开。
"$V" benchmarks/evaluate.py "${args[@]}" --session-order --reuse-from "$D/base" --output "$S/experiment"
```

每个运行目录用 `screen_report.py` 重建报告。用上节 `replay_planning.py` 命令进一步复核，面板顺序为单跳、多跳，面板内顺序为推荐、实验，复序仅计算新实验侧。在线联合摘要沿用前文的三原件顺序，复序的首份文件来自余量轮。额外字面统计用 `count_reference_presence`，在核对原生对照、题目及顺序相同后，把两次 SDK 交付作为左右两侧重算。

| 原件 | SHA-256 |
| --- | --- |
| 全文优先 `whole-native-UztHDdhI` 在线联合 | `fc7cf277794553eea0cb029437c56e130e29422791030d9698e6d0d0d7e1bc33` |
| 余量补窗 `rest-native-PFThu6DR` 在线联合 | `bd1bf635c984805c0c705eb81564fc6255cec1710bd0e049a53ca28207380ee5` |
| 会话复序 `order-native-fXc8cEEv` 在线联合 | `a2f86aa0634f1e2e7b60aec40398cb8e23f72ea13d7c97d79c43a77f2a168886` |
| 会话复序配置 | `6387094534ef7cfda37ddf3bad661d0e65fcb7a7b072ee4584c801d1677ffedf` |
| `independent-native-NHjntk1Z` 全文优先重建 | `42d06c48578118ae510944acb71761c3b96f7d521e2911cee6a1c7e250b7087c` |
| `independent-native-Q8mUmhhs` 余量补窗重建 | `76ab7b53ec5bd2606786f8b67e18331ab092924ddfcf187d3acce5e904fe9693` |
| `independent-native-qOkKpyh5` 会话复序重建 | `70520d8a3b1c8de51cf7c46002d37ba70e835304bd4800edb157e71c94ab6f25` |
| `paired-presence-NwATwDnu/presence.json` 全文优先 | `29b26b7df399e04d6e71141c3299f788154e9cced41e533a9ca65455312dd1dd` |
| `paired-presence-fo4qXB9z/presence.json` 余量补窗 | `10974ce13427fdb35799392487c4689cebd2310358b49801b5f42a4fd4b499dc` |

## EventQA 完整历史的全文优先复验

**Standard 开发筛选，20 对全部有效。** 在 14 独立检出 `50917e4`，保持五份完整历史、原生字符串匹配、模型及输入输出预算不变。BM25 和推荐版各答对 17 题，`whole_first.spans` 答对 20 题。相对推荐版 3 胜、0 负、17 平。20 题均改变选材，3 题改变答案。按历史重抽的准确率差 95% 区间为 [+3.57, +33.33] 个百分点。仅有五组，且与初版和余量轮的 Quick 各重复 1 题，剩余 18 题也来自已用于开发的公开历史。不能作为独立验证或晋升依据。

| 指标 | 推荐版 | 全文优先 |
| --- | ---: | ---: |
| 交付引用 / 字符 | 55 / 762,741 | 352 / 952,967 |
| 召回 p50 / p95 毫秒 | 573.0 / 735.8 | 2,055.1 / 2,786.0 |
| 离线 / 在线墙钟秒 | 37.987 / 60.854 | 67.189 / 256.980 |
| SDK 答题调用 / BM25 实发 | 20 / 20 | 21 / 0 |

全文优先新增 308 条引用，移出 11 条。候选侧答题含一次重试，复用 20 次对照。按[窗口复现](#窗口复现)的步骤，将参数替换为 `--tier standard --rotation 2026-W51-long-cross --panels eventqa-full --jobs 1`，分别使用新目录做双侧离线、在线运行。复算在线两份报告和配对结果，逐题核对 40 份线上线下选材、区间及渲染摘要。另用 `565a470` 的 `replay_planning.py` 在原运行检出重建 40 次 SDK 检索，复算含复用记录的 80 条判分。各摘要按原始字节计算。

| 原件 | SHA-256 |
| --- | --- |
| `whole-standard-s3tPBoYT/compare.json` | `e6d00c677fbdb3a08835e37cbadf44b13477352777d1d9b7645b1dc4eb45f695` |
| `whole-standard-native-59nm8QqE` 在线联合 | `54c26ca5ede5598aa38a07189e83bead87cb83f226607adf6488ed7ac8ff30a7` |
| `independent-native-rI5P7JUK` 按 `eventqa-full-{base,experiment}.json` 顺序重建 | `4b4588fb96332b1f2471a5fd318531bf67cec884ca9f633fd4ffc3eff124a4d5` |

### 窗口定位的等价加速

**同一批 EventQA Standard 的两次召回总时间下降 34.05%。** `50917e4` 的 20 次检索中，全文通道用了 31.913 秒，定位 2,840 个窗口用了 26.348 秒，涉及 49,494,521 个原文字符。滑窗每次移动都计算整个词集的权重，重复命中会造成相同的求和。用 `dfa4dbd` 仅在一个词进入或退出命中集合时重新调用 `fsum`。只取一个窗口时直接取最大值。同分依次按居中优先、原文起点靠前排序。多窗口仍受重叠限制，权重、预算和提示不变。

在 14 上按新、旧、旧、新顺序执行上一节同一条离线实验命令。四轮均 20/20 有效，逐题与原实验核对检索阶段、选材、原文区间、顺序、渲染和字符数，全部相同。无答题调用。这是同批材料的重复计时，不能算 80 个独立问题。

| 顺序 | 版本 | 召回累计，秒 | 召回 p50 / p95 毫秒 | 墙钟秒 |
| --- | --- | ---: | ---: | ---: |
| 1 | dfa4dbd | 28.023 | 1,350.9 / 2,058.6 | 55.880 |
| 2 | 50917e4 | 42.336 | 1,969.6 / 3,079.3 | 72.598 |
| 3 | 50917e4 | 41.940 | 1,965.7 / 3,479.2 | 69.894 |
| 4 | dfa4dbd | 27.554 | 1,269.4 / 1,842.1 | 55.313 |

两轮墙钟合计从 142.492 秒降到 111.193 秒，节省 31.299 秒。服务器并发负载会影响耗时。最初新增的同分测试忽略了文末窗口也能由词中心生成，已在旧检出复现。`6d4422e` 仅修正该用例，同时覆盖居中和仅贴边两种情况。以种子 20261215 在 14 使用多语字符、变长大小写折叠、重复词和不同权重做 10,000 组合成输入，每组比较单窗和多窗，20,000 次对照的 35,219 个区间逐项一致。

另用 `6d4422e` 在[固定 320 题](#固定-320-题区分窗口边界与预算策略)上按同一开发池命令单独运行全文优先，墙钟 133.126 秒。FactCon 单跳、多跳及 LongMemEval-S 的 100、100、120 次交付分别与 `50917e4` 对应题完全一致。三项 p50 分别为 476.0、537.1、290.1 毫秒，未在全部任务看到同等加速。

| 原件 | SHA-256 |
| --- | --- |
| `locator-runtime-hDR4ftzo` 的四份 `summary.json` 按执行顺序拼接 | `48080e296d82bad319f186fa4d94c9946038c0e28091f5551a454a107589b4e7` |
| `locator-cross-5VCv8U5n/new/summary.json` | `54b165988e178f3bf02f3015681b6a670e0cf4494e2b86ec286c696bd5d4fc69` |

### EventQA 五份历史的 500 题离线复查

`50917e4` 将 Standard 的 `--tier` 换为 `dev-pool`，其余参数一致。500 对离线交付全部有效，全部换选材。推荐组 1,321 条引用、19,033,066 字符，全文优先 8,720 条、23,815,734 字符，换入 7,667 条，移出 268 条。推荐与实验的 p50 / p95 分别是 507.2 / 753.5 和 1,799.4 / 2,782.0 毫秒。两轮墙钟分别 305.271 和 994.165 秒。仅复核交付，不从字符数估算答题得分。`whole-event-pool-lvaF6KB4/compare.json` 的 SHA-256 为 `412f8e336256b4951a8cbcb7e131cbe2d0d17042866596df674c7f50a6d57ca0`。

**加速版的 500 题复核。** 在 `6d4422e` 的独立检出只运行上节 500 题的全文优先离线命令。与旧版 `50917e4` 逐题核对问题身份、检索阶段、版本选材、区间、顺序、字符数和交付摘要，500/500 全部一致。未用相同交付推算新一轮答题准确率。

| 全文优先版本 | 召回 p50 / p95 毫秒 | 累计召回秒 | 离线墙钟秒 |
| --- | --- | ---: | ---: |
| 50917e4 | 1,799.4 / 2,782.0 | 935.596 | 994.165 |
| 6d4422e | 1,282.7 / 1,876.6 | 665.925 | 724.645 |

491/500 题召回变快，9 题未加快。累计召回缩短 28.82%，墙钟缩短 27.11%。五份历史中每题平均节省分别约 508、811、653、287、438 毫秒。按历史进行 10,000 次配对重抽，平均节省的描述性 95% 区间为 [390.2, 704.9] 毫秒。两次开发池测量的并发负载不完全相同，需结合前述交叉计时解读。14 上 `locator-event-dC68ozXZ/new/summary.json` 的 SHA-256 为 `b62da00f1e0fee88207a89f5bc0e924fe7563ad2f45fccc4bd3b5e5a67d3bc1e`。

## 对齐词界能否改善长文交付

**开发选项。** 在 14 上使用 `8840e01`，实现来自 `08f53f0`。对照为 `whole_first.spans`，实验为 `word.window`。两者共用全文优先、同一词法打分、向量通道、RRF、48,000 字符和 160 条上限。唯一变化是[词界定位器](../docs/guides/retrieval.md#避免窗口切断英文词和数字)。它允许等宽平移，不重写正文，不查看来源类型以外的任务元信息、参考答案或标注。两组都与同一推荐版生成配对报告，判断定位器增益时直接比较两种窗口，不能将全文优先本身的收益归入词界对齐。

### 先查实际切点

从 `50917e4` 的 EventQA 和 FactCon 完整开发池回执读取原文坐标。核对原始文件、按官方配置重建每份历史，再使用同一来源顺序和区间重建上下文摘要。在大小写折叠后，切点两边若属于同一个连续英文字母或数字串，算一次断词。两端都被截断的窗口只计一次。完整来源不进入窗口分母。保留窗口内每一次完整的查询词命中，逐距离穷举原来源中可用的等宽位置。700 题都有断词，10,966 个窗口中 8,397 个有断词，其中 7,481 个存在两端都完整的可行位置。该项是改动前的上限估计。

**合成复核。** 种子 20261215，10,000 组不同长度的英数、汉字、表情、组合符、大小写折叠会扩展的字符和随机权重。非空查询分别选 1 或最多 3 窗，共 19,314 次请求，逐窗校验宽度、命中位置、窗口顺序、最大重叠量和最近合法起点。首次穷举允许高度重叠的窗口互相越过，已将穷举条件与保留窗口原序的契约对齐。31,240 个窗口通过复核，断词从 7,956 降至 2,841，移动 5,115 个，用时 10.515 秒。新增单测最初用两个相同的查询词，旧定位器只计一次分，未选中预期双命中窗口。用两个不同词验证后通过，未调整词法权重。

### Quick 轮换对照

`2026-W51-word-cross`，离线 50 题，各侧均有效。推荐版、全文优先、词界对齐各用 48.352、50.968、59.134 秒。两种窗口之间引用、顺序和上下文字符数逐题相同。LoCoMo 的 15 题均未改变渲染，不重复答题。LongMemEval-S 改变 10/15 题，另三项共 20 题全部改变。两套对话的标注消息完整数均未改变，分别为 15/19 和 23/24，齐全题为 12/15 和 14/15。

| 原生长文面板 | 有效 / 历史 | BM25 / 推荐 / 全文优先 / 词界对齐，正确数 | 词界对齐相对全文优先胜 / 负 | 原定位 → 词界对齐，召回 p50 / p95 毫秒 |
| --- | --- | --- | --- | --- |
| EventQA 完整长度 | 10/10，5 | 9 / 7 / 10 / 10 | 0 / 0 | 1,831.5 / 2,453.1 → 1,359.8 / 2,006.6 |
| FactCon 单跳 262K | 5/5，1 | 2 / 1 / 3 / 3 | 0 / 0 | 587.3 / 777.9 → 453.8 / 677.4 |
| FactCon 多跳 262K | 5/5，1 | 0 / 0 / 0 / 0 | 0 / 0 | 630.2 / 860.9 → 584.5 / 752.3 |

三次原生执行各耗时 40.954、53.177 和 41.073 秒。三套 SDK 各 20 次生成。BM25 首轮实发 12 次，复用 8 次，其余两轮各复用 20 次。原生自动评分。独立重算三份报告、两份配对，核对 60 份在线与离线交付。两定位器逐题判分相同，EventQA 按历史重抽的差值区间为 [0, 0]，小样无法证明等效。单跳与多跳共用一份历史。未见答题增益，保持可选。并发负载不同，不能用这批计时判断哪种定位器更快。

### 复现与原件

在 14 按上文设置运行环境。用三个新目录执行，开发对照使用同一提交、相同轮换和题单。下面的 `"$V"` 是评测虚拟环境的 Python。离线采用五项，并行度 3。在线采用三个长文面板，并行度 3。模型配置只在原生运行时传入。

```bash
D=$(mktemp -d "$B/receipts/word-quick-XXXXXXXX")
Q=$(mktemp -d "$B/receipts/word-native-XXXXXXXX")
common=(--tier quick --jobs 3 --rotation 2026-W51-word-cross)
long=(eventqa-full factcon-sh262k factcon-mh262k)
for plugin in base whole_first.spans word.window; do
  opt=()
  if [ "$plugin" != base ]; then opt=(--evidence-plugin "$plugin"); fi
  "$V" benchmarks/evaluate.py "${common[@]}" --panels locomo longmemeval-s "${long[@]}" \
    --evidence-only "${opt[@]}" --output "$D/$plugin"
  if [ "$plugin" != base ]; then
    "$V" benchmarks/compare_screens.py "$D/base" "$D/$plugin" --evidence-only > "$D/$plugin.json"
  fi
done
for plugin in base whole_first.spans word.window; do
  opt=()
  if [ "$plugin" != base ]; then opt=(--evidence-plugin "$plugin" --reuse-from "$Q/base"); fi
  "$V" benchmarks/evaluate.py "${common[@]}" --panels "${long[@]}" "${opt[@]}" --output "$Q/$plugin"
  "$V" benchmarks/screen_report.py --run-dir "$Q/$plugin" --output "$Q/$plugin-report.json"
done
```

在线联合摘要依次拼接 `{base,whole_first.spans,word.window}-report.json` 和 `{whole_first.spans,word.window}/paired.json`。均是开发证据。

| 14 上的原件 | SHA-256 |
| --- | --- |
| 词界对齐配置 | `f4b32d54dd61b8c251ebced7b01cc155dc2d0f13465ae095d0f80e61d5c1b56d` |
| 原窗口 `edges-OSNqsAoP/audit.json` | `04ae5420208609a3ccff2b33671e32f1bda45746568a377d2cab69df449820de` |
| 合成 `word-random-btzk5plw/results.json` | `9f0d2093be4f4a475fde1aab617629b89c5c97a28b78d8b3e0d845aff92ab8cb` |
| `word-quick-1GeiwX6D` 依次拼接 `{whole_first.spans,word.window}.json` | `a3490e6ef969150fea6078a90b1ec9c130cfa3384987c45ab9b22fb7ad02e126` |
| `word-native-zizvzI5O` 在线联合 | `2cd99172b7cc2948cba2a7e6d5b97ad9e80649bafed17adc53ff62eeee86569a` |

### 词界定位的独立核对

三组长文 Quick 在线执行另用 `565a470` 的 [replay_planning.py](replay_planning.py) 在 `8840e01` 检出按上文方法重放。60 次 SDK 召回和 120 份含复用记录的判分一致。原件 `independent-native-tHpNsUvl` 按 `{eventqa-full,factcon-sh262k,factcon-mh262k}-{base,whole_first.spans,word.window}.json` 顺序拼接，SHA-256 为 `a8000789be949013d35b96f9f307b9f8467b0dad6783acde2c9ebae46e64598a`。

**820 道离线问题。** 在 `8840e01` 检出单独跑 `word.window`。按本文的两批原始开发池参数，复用 `6d4422e` 已验证的全文优先交付作为核对对象。两边提交不同，本项仅核对固定输入及交付内容。每题的身份、引用顺序、上下文字符数相同。EventQA 的 500 题均改变渲染，两组 FactCon 各 100 题均改变渲染。LongMemEval-S 的 120 题中有 43 题改变。前一轮与后一轮的固定历史重复，独立样本量没有增加。

```bash
D=$(mktemp -d "$B/receipts/word-pool-XXXXXXXX")
common=(--tier dev-pool --evidence-only --evidence-plugin word.window)
"$V" benchmarks/evaluate.py "${common[@]}" --rotation 2026-W51-long-cross --jobs 1 \
  --panels eventqa-full --output "$D/event" &
"$V" benchmarks/evaluate.py "${common[@]}" --rotation 2026-W51-window-pool --jobs 3 \
  --panels factcon-sh262k factcon-mh262k longmemeval-s --output "$D/mixed" &
wait
```

两批并发，墙钟分别 777.315 和 162.208 秒。`word-pool-SRGSBZOd` 按 `event/summary.json`、`mixed/summary.json` 拼接的 SHA-256 为 `8f46174e5587e91af97fdfe80bf4c7f0117f72ed345a697f00ee3c12d17429b3`。

**LongMemEval-S。** 两边各交付 5,012 条完整来源、89 个摘录。按原文坐标核对 966 处查询词的完整出现位置，全部保留。断词窗口 62 → 5，移动 57 个。完整标注消息均为 210/218，证据齐全题均为 111/118，比推荐版少 1 题。没有新增或丢失的完整标注，另有两题无标注。召回 p50 / p95 从 290.1 / 404.0 变为 360.9 / 578.8 毫秒，两轮负载不同。`edges-long-Z8BertGa/audit.json` SHA-256 为 `007232a4cb65fb34ec681a9dd7c61b9178af805257ca2acb2752575b646ab8f1`。

### 七百题的原文切点复核

用官方数据文件重建历史、问题和来源。按两套回执的原文坐标重建每次交付摘要，对原窗口逐距离枚举所有保留完整查询词的等宽位置，与新回执核对。窗口数不含已恢复全文的来源。单跳、多跳共用同一份材料。

| 开发题 | 窗口 | 断词，原定位 → 词界对齐 | 移动窗口 | 原窗的完整查询词出现次数，全部保留 | 仍有断词的题 |
| --- | ---: | --- | ---: | ---: | ---: |
| EventQA | 7,678 | 5,723 → 726 | 4,997 | 387,451 | 384/500 |
| FactCon 单跳 | 1,669 | 1,364 → 70 | 1,294 | 32,520 | 45/100 |
| FactCon 多跳 | 1,619 | 1,310 → 120 | 1,190 | 54,092 | 71/100 |

实测 7,481 个窗口移动，与改动前估算的可行数相同，仍有 916 个无法在这个约束下对齐。这里的完整性只涉及词法边界。14 上 `edges-RV8hD211/audit.json` SHA-256 为 `d26368eab8f5e23f139d3489c83bbd657a153b640469a8faf7387414cad840c2`。

### LongMemEval-S 词界对齐原生配对

沿用 `2026-W51-word-cross` 的 15 道开发题，线上命令将 `--panels` 改成 `longmemeval-s`、`--jobs` 改成 1。按 OmniMemEval 原流程生成和判分。各 15/15 对有效。逐题核对 45 份线上与离线交付。两个定位器之间 10 次上下文改变，其中 1 次从错变对，9 次判分相同。5 次上下文不变，逐题判分相同。按 15 份历史重抽的准确率差 95% 区间为 [0, +20] 个百分点。与推荐版逐题比较，全文优先少 1 题，词界对齐 0 胜 0 负，不能据此认定有稳定收益。

| 方法 | 通过数 | 召回 p50 / p95 毫秒 | 回答及裁判请求 | 对应轮次墙钟秒 |
| --- | ---: | --- | ---: | ---: |
| 内部全文对照 | 12 | — | 31 | 与推荐版同轮 |
| 推荐版 | 13 | 198.6 / 638.6 | 30 | 612.041 |
| 全文优先 | 12 | 283.8 / 739.6 | 30 | 238.610 |
| 全文优先加词界对齐 | 13 | 338.7 / 678.7 | 30 | 238.367 |

两轮实验各复用 31 次对照请求。线上 `word-dialogue-H8kmhzEc` 按本节五份原件的顺序拼接 SHA-256 为 `120ef2dbc335eb7c1ae7312c285204fc5b9d712a26bcb57635f80d4768f52828`。

### 去掉窗口的第二次分词

`a2db91c` 复用全文定位时按原文位置排列的命中。对入选窗口二分查找最左、最右两个完整命中，直接得到可移动范围。对上述合成集逐次比较 `8840e01` 与新实现，两种定位器各 19,314 次返回的区间与次序完全一致。14 上 `word-random-i04Gx1q0/results.json` SHA-256 为 `6c39315a5a3acab6f750d77470f9849ea2cb6ba6ea72aae371e78f4b22b07e44`。

同一 120 题按新、旧、旧、新依次运行。使用 `--tier dev-pool --rotation 2026-W51-window-pool --jobs 1 --panels longmemeval-s --evidence-only --evidence-plugin word.window`。480 次交付均核对题序、版本选材、引用顺序、原文坐标、字符及渲染摘要。独立历史仍为 120 份。没有调用模型答题。

| 顺序 | 累计召回秒 | 召回 p50 / p95 毫秒 | 墙钟秒 |
| --- | ---: | --- | ---: |
| 1 新 | 35.315 | 270.2 / 397.0 | 132.787 |
| 2 旧 | 37.978 | 293.6 / 425.3 | 131.091 |
| 3 旧 | 38.254 | 299.6 / 436.8 | 131.464 |
| 4 新 | 36.046 | 282.5 / 412.1 | 132.786 |

**累计召回耗时降低 6.39%，端到端没有加速。** 73/120 题两次均值下降，平均节省 20.30 毫秒。按完整历史重抽 10,000 次，描述性 95% 区间为 [7.29, 33.57] 毫秒。两轮墙钟合计 262.555 → 265.573 秒，另增加 3.018 秒。原件 `word-speed-COo23g0U` 按 `{1-new,2-old,3-old,4-new}/summary.json` 顺序拼接 SHA-256 为 `afb1c62547237f24fe83d59d9d7de964ba8662d3495e088383825aad51f264cc`。

## EventQA 完整长度原生 500 题

**开发复验。** 14 服务器，冻结 `50917e4`、原生模型和计分。500/500 对共同有效。推荐版 410/500（82.0%），同环境 BM25 414/500（82.8%），[全文优先](../docs/guides/retrieval.md#优先完整交付靠前的来源) 453/500（90.6%）。实验在推荐版的全文通道定位 800 字符原文区间，优先尝试已获准的整条来源。使用同一向量通道、RRF、预算、题目和提示。没有使用后续的词界对齐或会话复序。

| 同轮配对 | 独胜 / 独负 / 同分 | 准确率差，百分点 | 完整历史重抽 95% 区间，百分点 |
| --- | --- | ---: | --- |
| 全文优先相对推荐 | 58 / 15 / 427 | +8.6 | [+5.6, +11.4] |
| 全文优先相对原生 BM25 | 60 / 21 / 419 | +7.8 | [+7.0, +9.0] |

**按回执顺序拆分。** 500 题全部换选材，83 题改变答案，73 题改变判分。五份完整历史各 100 题，按历史重抽而非把所有问题当作独立样本。此前 Standard 的 20 道题包含在内，剔除它们后其余 480 道推荐版 393、全文优先 433，55 胜 15 负。这 480 道仍与开发题共享历史。

| 历史 | BM25 | 推荐版 | 全文优先 | 相对推荐版胜 / 负 |
| --- | ---: | ---: | ---: | --- |
| 1 | 80 | 80 | 88 | 12 / 4 |
| 2 | 81 | 80 | 91 | 14 / 3 |
| 3 | 86 | 80 | 93 | 14 / 1 |
| 4 | 85 | 89 | 92 | 7 / 4 |
| 5 | 82 | 81 | 89 | 11 / 3 |

**成本。** 推荐召回 p50 / p95 为 570.0 / 856.0 毫秒，全文优先 1,902.6 / 2,778.0 毫秒。基础轮 1,995.604 秒，实验轮 2,245.572 秒。推荐版实发 502 次答题，实验版 504 次。BM25 首轮实发 487 次，复用记录省去 16 次请求。第二轮全量复用，省去 503 次请求。原生字符串评分、形成和召回无大模型调用。使用的是定位加速前的冻结版本，不把优化后的离线延迟计入本轮。

**结论边界。** 逐题精确 McNemar p 值相对推荐版、BM25 分别为 4.09 × 10⁻⁷、1.69 × 10⁻⁵。五组样本太少，区间仅供描述。这一套完整公开历史反复用于开发。[公开参照](sota-reference.md)使用其他模型和上下文方法。不能用这轮结果宣称 SOTA。FactCon 多跳仍有退化，跨任务与独立验证条件均未满足，不替换推荐版。

### 原生 500 题复现

使用上文 [窗口复现](#窗口复现) 的环境，在 `50917e4` 检出执行。按原始输入复核 1,000 次线上 SDK 交付与此前离线清单的版本选材、区间、顺序、上下文摘要和计费字符。每轮均复算 1,000 个原生判分，含同一对照重复核验。

```bash
D=$(mktemp -d "$B/receipts/whole-event-native-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-long-cross --panels eventqa-full --jobs 1)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin whole_first.spans \
  --reuse-from "$D/base" --output "$D/experiment"
for side in base experiment; do
  "$V" benchmarks/screen_report.py --run-dir "$D/$side" --output "$D/$side-report.json"
done
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment"
```

- `whole-event-native-rIsFQmbJ` 的 `base-report.json`、`experiment-report.json`、`experiment/paired.json` 依次拼接 SHA-256 为 `ff6e26adf3ebcb1ba0a071f77b2db5ac5c572865110039ef97fc885308242c39`。
- `event-differences-TVLuDRiz/audit.json` 的分历史胜负、原生对照和去除 Standard 后复算 SHA-256 为 `c316cec07889a6dbc963495c7b9b7316f1449555da2fdcb6d45c01de895a9d41`。

### 独立复算 500 题

在 14 的原始 `50917e4` 检出中，使用 [独立重建检索与判分](#独立重建检索与判分)的 `565a470` 复核器。只运行 `eventqa-full`，不传 `--reference-coverage`，输入 `whole-event-native-rIsFQmbJ`。按冻结数据从头执行检索，两轮各 500 次交付完全匹配，各复算 1,000 条原生判分，其中各含 500 条 BM25 记录。原件 `independent-native-k372wlUR` 按 `eventqa-full-base.json`、`eventqa-full-experiment.json` 顺序拼接 SHA-256 为 `6d15cbf9bc93f0fadd28e07f63ea54b5b788c4a6881a22ff528bbd0287101ce7`。没有重新请求模型或加入新题，这项检查验证的是结果可复算性。

## 同一版本在对话历史中的表现

使用 `50917e4`、`whole_first.spans`、同一 E5 和预算，单独复核[原生 500 题实验](#eventqa-完整长度原生-500-题)能否迁移到对话。标注不参与生成和检索。没有改动提示或开启留出。

**LoCoMo。** 完整开发池 120 道、8 份历史。每题的选材摘要、引用顺序、原文坐标、上下文摘要和字符数与推荐版相同。1 题的原生标注无法完整定位。完整标注消息两边均为 142/178，证据齐全题均为 93/119，按历史重抽的差值区间为 [0, 0]。两侧墙钟 44.170 和 45.694 秒，召回 p50 / p95 从 131.5 / 200.3 变为 152.0 / 235.2 毫秒。没有重新生成同一批输入，不计入原生答题分母，也不由相同输入推断两轮判分相同。

```bash
D=$(mktemp -d "$B/receipts/whole-locomo-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-window-pool --panels locomo --jobs 1 --evidence-only)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin whole_first.spans --output "$D/experiment"
"$V" benchmarks/compare_screens.py "$D/base" "$D/experiment" --evidence-only > "$D/compare.json"
```

14 上 `whole-locomo-7TUWEKug/compare.json` 的 SHA-256 为 `2cbac25cf2cd7d6645913cefd78f3d0d735d64b6e8c567bfb98d1ca2100f824d`。

### LongMemEval-S 整批服务错误

**有效样本不足。** 120 份完整开发历史，按上文 `50917e4` 的离线题序执行 OmniMemEval。答题阶段开始连续出现 `InternalServerError`。独立短请求在这批结束后也收到 HTTP 502。没有把本轮错误都推断为同一 HTTP 状态。所有 360 次上下文可重建，两套 SDK 的 240 次交付与各自离线结果一致。32 条实际取得的判分通过复算。保留失败，不补题，不合并历史答题。

| 方法 | 取得判分 / 120 | 生成失败 | 回答及判分调用，含重试 | 召回 p50 / p95 毫秒 |
| --- | ---: | ---: | ---: | --- |
| 内部词法对照 | 10 | 110 | 350 | 51.4 / 89.6 |
| 推荐版 | 9 | 111 | 351 | 183.2 / 300.4 |
| 全文优先 | 13 | 107 | 347 | 276.1 / 350.5 |

两套 SDK 和三方共同有效的都是最前面 9 题，三方各对 7 题。全文优先对推荐版 0 胜 0 负 9 平。已知单侧判分约束下，全批差值仍可能落在 [−89.17, +92.50] 个百分点。不能用这 9 题的同分推断全批等效。推荐和词法对照一侧 1,155.594 秒，候选并行 733.419 秒。

**区分交付和判分。** 54 题的最终上下文不变，6 题共同有效，各对 5 题，其中 4 题回答文字不同。66 题的上下文改变，只有 3 对有效，各对 2 题，其中 2 题回答文字不同。66 题共新增 136 条、移出 217 条、缩短 5 条原有来源。被移出的 217 条中，199 条正文不超过一次窗口的 800 字符。原始标注完整消息少 1 条。标注只用于事后核对。

使用上文[窗口复现](#窗口复现)的环境。两路答题分别在原检出启动，完成后执行比较。独立目录中复算的报告与原件逐字节相同。

```bash
F="$B/receipts/window-dev-pool-OazRxRmE"
D=$(mktemp -d "$B/receipts/whole-dialogue-XXXXXXXX")
"$V" benchmarks/evaluate.py --tier dev-pool --rotation 2026-W51-window-pool \
  --panels longmemeval-s --jobs 3 --output "$D/base"
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
"$B/omni-venv/bin/python" -P benchmarks/answer_dialogue_screen.py longmemeval-s \
  --offline "$F/experiment" --output "$D/candidate"
"$B/omni-venv/bin/python" -P benchmarks/compare_dialogue_candidate.py longmemeval-s \
  --offline "$F/experiment" --independent "$D/candidate" --original "$D/base" > "$D/audit.json"
```

- `whole-dialogue-Mo8m62pl` 按 `audit.json`、`candidate/candidate.json` 顺序拼接 SHA-256 为 `306ac723c96200a0bfd4d4b7063380b8ac9f7518bac02ff1e2af33358f8699c8`。
- `whole-delivery-y8Tub1kO/audit.json` 按上下文摘要拆分胜负与失败，SHA-256 为 `44dfe531c74f89d0a9f6ec9b4a85b65b40e617c4b3b05ee1e1dfdc22220a6bb4`。

### LongMemEval-S 全池复跑

14 服务器用 `6d8f771` 重新执行同一开发池的 120 份完整历史，固定 `2026-W51-window-pool`、模型、原生 OmniMemEval 判分和共同词法对照。推荐版 120 条有判分，全文优先出现 1 条生成长度异常。119 道共同有效题上，两侧均答对 **109/119**，全文优先 1 胜 1 负，按历史重抽的差值 95% 区间为 [−2.52, +2.52] 个百分点。词法对照在同一批共同有效题上为 106/119。

实际选材变化的 65 题，全文优先 0 胜 1 负。另 54 道交付一致的题，全文优先唯一的胜出发生在答案文字变化时。该复跑支持保留全文优先作为可选策略。

| 运行量 | 推荐版 | 全文优先 |
| --- | ---: | ---: |
| 召回 p50 / p95，毫秒 | 208.40 / 279.16 | 298.31 / 417.91 |
| 候选回答和判分调用，含重试 | 250 | 247 |
| 复用的词法对照题数 | 0 | 120 |
| 避免的词法对照调用 | 0 | 243 |
| 整轮墙钟，秒 | 7,620.962 | 4,772.745 |

两轮各重建 240 份上下文，复算 479 个有结果的判分，包含复用的对照。独立复核和报告比较用时 40 秒，未调用模型。120 份历史此前已用于开发。实验与上轮服务错误分开保留，不合并分数。

```bash
set -eu
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-6d8f7711fc"
R="$B/receipts/whole-longmem-transfer-G34p389y"
D=$(mktemp -d "$B/receipts/whole-longmem-transfer-audit-XXXXXXXX")
V="$B/omni-venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/product-e5-deps" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
for side in base experiment; do
  "$V" -P benchmarks/replay_screen_grades.py --panel longmemeval-s --root "$B" \
    --run-dir "$R/$side" --output "$D/$side.json"
done
"$V" -P benchmarks/compare_screens.py "$R/base" "$R/experiment" --root "$B" > "$D/paired.json"
```

| 14 服务器回执目录下的文件 | SHA-256 |
| --- | --- |
| `whole-longmem-transfer-G34p389y/base/longmemeval-s.json` | `d401dbdfde40f1224b0dff69013ea84d006c4e5361b8ae003774382225eb3c44` |
| `whole-longmem-transfer-G34p389y/experiment/longmemeval-s.json` | `54b3a45c998d1fe64acc508a9cae89045fae4f0adb38bb8a99f866994bf4a381` |
| `whole-longmem-transfer-G34p389y/experiment/paired.json` | `5e36dc78aa8866596c88a7cb3a675be5b9ecd2e640147a01e96c46959d9c698c` |
| `whole-longmem-transfer-audit-dp6TcvQ7/base.json` | `cf67936444fd586785eb69b4524c647faedb909c68c5c3458d59bce4e394b035` |
| `whole-longmem-transfer-audit-dp6TcvQ7/experiment.json` | `ff2ead8279b893a2f26702fe74c86e9170b7e805f53e2a57e13ca3a72fbeae4e` |
| `whole-longmem-transfer-audit-dp6TcvQ7/paired.json` | `c8c9432e1f1510db8d04de6fd9bc9976f2f49dc6565191d9a3e3493b1e6e58c5` |

### 对话结果按实际输入复算

用 `8a4cc55` 的 [compare_dialogue_candidate.py](compare_dialogue_candidate.py) 在两份原始检出中重放同批答题，分别用原来的离线实验、原始推荐和独立候选目录。仅切换比较器脚本的路径，用 `-P` 保持 SDK 及答题驱动来自原始版本。[分组口径](evaluation-tiers.md#完整对话开发池和逐题证据变化)使用问答前实际渲染的上下文摘要。四种配对的胜负、正确数、分母及原有复核字段保持不变。

| 原始实验 | 上下文 | 共同有效 / 计划 | 推荐 / 插件答对 | 回答文字改变 | 插件胜 / 负 |
| --- | --- | --- | --- | ---: | --- |
| LoCoMo 发言人检索 | 相同 | 2/2 | 2 / 2 | 0 | 0 / 0 |
| 同上 | 不同 | 114/118 | 102 / 101 | 55 | 3 / 4 |
| LongMemEval-S 全文优先 | 相同 | 6/54 | 5 / 5 | 4 | 0 / 0 |
| 同上 | 不同 | 3/66 | 2 / 2 | 2 | 0 / 0 |

原件 `dual-context-DEqy7Mw8` 按 `locomo.json`、`longmemeval-s.json` 顺序拼接 SHA-256 为 `ea64632b5c378de694cc76059d137034458db584f994b342733471fd7357cce9`。

## 跨会话的事件时间线

先在冻结开发回执上用可见原话核对事件时间。按会话内序号复序后，LoCoMo、LongMemEval-S 的 120 道各自开发题仍全部需要跨会话调序。LongMemEval-S 有 50 道的实际日期顺序不同于历史数组顺序。证据各自的事件时间取自宿主原始历史。该核对不调用模型。14 原件为 `dialogue-clock-audit-b9GKgleo/audit.json`，SHA-256 为 `dacc17faf4594ffd665b101dc7d55cb030876589bf24c0eb5608a35ea28e7f62`。

在 `c405ec8` 上启用 `session.compose` 的 `order_by_time`，先沿用推荐版的预算选材，再按会话内部序号和事件时间排定阅读顺序。实际位置费用超预算时，保留委托组装器给出的顺序。两个离线开发池共核对 240 道，全部只改交付顺序。对照和时间线的正文区间、来源版本、选材摘要、上下文字符数逐次一致。以原始时钟独立计算的上下文摘要与 SDK 实际输出全部匹配。标注只在复核阶段使用。

| 开发池 | 完整标注原话 | 标注原话齐全题数 | 同会话标注倒序 | 推荐版 → 时间线召回 p50 / p95 毫秒 |
| --- | ---: | ---: | ---: | --- |
| LoCoMo | 142/178 | 93/119 | 2 → 0 | 155.38 / 203.00 → 160.80 / 211.91 |
| LongMemEval-S | 211/218 | 112/118 | 4 → 0 | 211.31 / 286.67 → 209.78 / 263.97 |

完整开发池只用于检查交付。两侧离线墙钟 202.224、140.104 秒，共无答题或判分请求。14 上 172 项 SDK 测试、36 项评估契约测试、Ruff 和 mypy 通过。离线原件 `dialogue-timeline-offline-WM2BaO1k/comparison.json` SHA-256 为 `1c4b995b1b21db0ac20cb0dbc0b29fbfdeaaf309195dfc8d843bc5c77acec0a8`。[宿主如何启用该策略](../docs/guides/retrieval.md#先选证据再按会话交付)

在 14 的冻结检出复现两个开发池。每次从新目录启动。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-c405ec8"
export PYTHONPATH="src:benchmarks" PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
V="$B/venv/bin/python"
D=$(mktemp -d "$B/receipts/dialogue-timeline-offline-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-timeline --panels locomo longmemeval-s --jobs 2 --evidence-only)
"$V" -P benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" -P benchmarks/evaluate.py "${args[@]}" --evidence-plugin session.compose:time --output "$D/timeline"
"$V" -P benchmarks/compare_screens.py "$D/base" "$D/timeline" --evidence-only --root "$B" > "$D/comparison.json"
```

### 原生答题与会话内复序对照

在 14 用同一提交及轮换值 `2026-W51-timeline-native` 执行 LoCoMo 和 LongMemEval-S 的 L3 开发题。三侧都从相同的完整历史开始，保留同一模型、原生提示、预算、答题先后协议及判分。会话内复序、跨会话时间线两侧分别复用推荐轮的原生对照，互相比较时唯一的装配差异是跨会话时间排序。10 对均有双方有效结果。离线复核重建 60 份上下文和 60 次判分，含复用对照。

| 开发面板 | 题数 / 完整历史 | 对照 / 推荐版 / 会话内复序 / 时间线 | 时间线对会话内复序胜 / 负 / 平 | 会话内复序 → 时间线 p50 / p95 毫秒 |
| --- | ---: | --- | --- | --- |
| LoCoMo | 5 / 4 | cachly 发布上下文 5 / 5 / 5 / 4 | 0 / 1 / 4 | 164.28 / 215.00 → 153.95 / 225.78 |
| LongMemEval-S | 5 / 5 | 全文 5 / 5 / 5 / 5 | 0 / 0 / 5 | 224.11 / 232.65 → 200.91 / 242.37 |

跨会话时间线与会话内复序的实际交付在 10 道均有顺序变化，原选材摘要和原文区间逐次一致。原生运行共 630.208 秒，答题和判分实发 82 次，其中 2 次为重试。小样中会话内复序已全部答对，时间线在 LoCoMo 少对一题。当前保留显式启用项。后续正式比较继续按独立历史与不少于 100 个共同有效配对的要求执行。此次开发样本不用于公开排名。

14 的原生运行目录为 `dialogue-timeline-native-mx03bxk3`，独立复核目录为 `dialogue-timeline-native-audit-dVb3KDYG`。使用上段的冻结检出和环境变量。原生轮次按启动提示提供模型密钥，`MODEL_ENDPOINT` 从宿主环境传入。

```bash
R=$(mktemp -d "$B/receipts/dialogue-timeline-native-XXXXXXXX")
: "${MODEL_ENDPOINT:?Set MODEL_ENDPOINT to the model gateway URL}"
args=(--tier l3 --rotation 2026-W51-timeline-native --panels locomo longmemeval-s --jobs 2)
"$V" -P benchmarks/evaluate.py "${args[@]}" --output "$R/recommended"
"$V" -P benchmarks/evaluate.py "${args[@]}" --reuse-from "$R/recommended" --session-order --output "$R/session"
"$V" -P benchmarks/evaluate.py "${args[@]}" --reuse-from "$R/recommended" \
    --evidence-plugin session.compose:time --output "$R/timeline"
```

独立复核使用 `compare_screens.replay_native` 传入每个原始运行目录、面板和资产根，沿用原生驱动的 Python 及依赖路径。然后对同一推荐回执派生的两侧逐题比较。

| 14 的回执文件 | SHA-256 |
| --- | --- |
| `dialogue-timeline-native-mx03bxk3/session/paired.json` | `aace5c27308676a6568ab4d272ea7375825388930fe656ae95e6b5fdd8739e31` |
| `dialogue-timeline-native-mx03bxk3/timeline/paired.json` | `35e6ee71afa1dd92b0090d72ceafab556122b594bc938c42b9e85c1b71b92de1` |
| `dialogue-timeline-native-audit-dVb3KDYG/siblings.py` | `32a151eba69b2f548e41d47a7f9398c098a64d4f5ce294161a79d2276304b7d3` |
| `dialogue-timeline-native-audit-dVb3KDYG/direct.json` | `f517aa56707094a6bc4c07f785cdfb636278c9d6f231951e5fd0c2dec614723b` |

## 保留短来源的完整正文

**开发实验，未晋升。** 在 `2c58473`，把[全文优先](../docs/guides/retrieval.md#优先完整交付靠前的来源)的区间选择器换成 [compact.spans](../docs/guides/retrieval.md#为短消息保留完整交付的机会)。其余绑定、原始历史、查询、预算和渲染不变。若一个候选有获准的全文备选，且某个窗口占用的正文空间足以放入后面两条完整来源，这个窗口便不参与回退。只对获准的区间做选择。既不读取标注，也不按输入所属面板切换策略。下面同时列出同一检出中的推荐版，隔离选择器影响时只比较两种窗口策略。

### 轮换 Quick 的 50 道离线问题

在 14 运行。推荐、全文优先、短来源实验的墙钟分别为 60.048、60.304、61.098 秒。每题三次 SDK 检索，答题和裁判调用均为零。14 组 Python 配置示例在文档提交 `27576bd` 的真实 E5 环境运行通过，包括作用域收窄和显式空引用。

| 面板 | 题数 | 实验相对全文优先改变上下文 | 推荐、全文优先、实验召回 p50 / p95 毫秒 |
| --- | ---: | ---: | --- |
| LoCoMo | 15 | 0 | 143 / 202、216 / 302、194 / 279 |
| LongMemEval-S | 15 | 9 | 271 / 330、309 / 783、392 / 975 |
| EventQA | 10 | 0 | 755 / 1,070、1,583 / 2,439、1,590 / 3,134 |
| FactCon 单跳 | 5 | 0 | 334 / 350、469 / 550、538 / 646 |
| FactCon 多跳 | 5 | 0 | 248 / 337、548 / 635、477 / 699 |

LongMemEval-S 全文优先移出 45 条、增加 18 条，短来源实验恢复推荐版的全部 646 条原始引用及其位置，完整标注仍为 27/27。LoCoMo 6 份历史，三种方案均为 16/25 条标注和 8/15 题齐全。20 道长文题的两种窗口交付一致。没有重答这些相同输入，也不能从相同交付继承其他轮次分数。召回延迟为同轮观测，服务器同时有其他编码任务。

在 14 的独立检出按[窗口复现](#窗口复现)设置环境。每批均使用新目录，先对推荐版逐侧复核协议，再在两种窗口之间逐题比较 `selection_sha256`、`context_sha256`、`evidence` 和 `evidence_ranges`。

```bash
D=$(mktemp -d "$B/receipts/compact-quick-XXXXXXXX")
args=(--tier quick --rotation 2026-W51-compact-cross --jobs 3 --evidence-only
      --panels locomo longmemeval-s eventqa-full factcon-sh262k factcon-mh262k)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
for p in whole_first.spans compact.spans; do
  "$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin "$p" --output "$D/$p"
  "$V" benchmarks/compare_screens.py "$D/base" "$D/$p" --evidence-only > "$D/$p.json"
done
cat "$D"/{whole_first.spans,compact.spans}.json | sha256sum
```

- 短来源实验的配置指纹为 `edae2d51cd45edea59b31b318fa94457d4213cc36414ceb9e168e27725dba702`。
- `compact-quick-MEkIIFF0` 两份比较联合 SHA-256 为 `da1351e33ca74ddd6decbb7b65cf4fb9e6cfb1c2db9011628b520ad3d8819db2`。三组交付差异 `compact-audit-eCIuKWXD/stats.json` 为 `320d46ff6648617f920708326ddd717f329a8b4f9dec75e696f2944cdc74f69b`。

### 两个对话池和两项冲突事实的 440 题回放

**恢复了对话中被挤出的原文。** 14 上使用同一个 `2c58473` 和同一套配置。三轮分别为 139.927、150.474、150.560 秒，1,320 次 SDK 交付均完成。每侧复核了选材、区间、实际正文摘要和预算。没有答题或裁判调用。

| 开发池 | 题数 | 完整标注消息，推荐 / 全文优先 / 实验 | 齐全题，推荐 / 全文优先 / 实验 | 三轮召回 p50 / p95 毫秒 |
| --- | ---: | --- | --- | --- |
| LoCoMo | 120 | 142 / 142 / 142，分母 178 | 93 / 93 / 93，分母 119 | 176 / 246、189 / 256、177 / 269 |
| LongMemEval-S | 120 | 211 / 210 / 211，分母 218 | 112 / 111 / 112，分母 118 | 211 / 321、319 / 497、319 / 445 |
| FactCon 单跳 | 100 | 无消息标注 | 无 | 279 / 399、553 / 831、557 / 776 |
| FactCon 多跳 | 100 | 无消息标注 | 无 | 283 / 388、604 / 823、602 / 805 |

- 两个窗口版本在 LoCoMo 的 8 份历史上交付不变。LongMemEval-S 有 120 份历史，实验相对全文优先，恢复 217 条被移出的引用及 5 条被缩短的正文，另移出 136 条引用。66 题改变上下文，46 题引用增加、13 题减少、7 题数量不变。所有 120 题的交付都与推荐版相同。可定位标注齐全率相对全文优先增加 1/118，按历史重抽的 95% 区间为 [0, +2.54] 个百分点。相对推荐版差值为零。不能推断答题准确率提高。
- 两组 FactCon 共用一份历史。200 次交付与全文优先逐题相同，仍有单跳 7 条、多跳 7 条原有来源被缩短。上述 Quick 中对应四项共 40 题都落在本批内，不能重复计入样本量。

**适用边界。** 在 14 用种子 20261215 随机生成 3,000 组授权范围、区间、同分候选、字符预算和位置费用。逐项枚举后续两条完整正文的组合，核对选择器的线性扫描、投影范围以及实际组装开销。全部相符。38 组改变交付，完整条数增加 22 组、减少 2 组，交付总条数增加 14 组、减少 5 组。正文长度不能代表最终费用，使用片段的来源也可能包含独有信息。仅保留为可选项。合成检查耗时 2.407 秒。

按上一节更换新目录，使用 `--tier dev-pool --rotation 2026-W51-window-pool --jobs 4 --evidence-only --panels locomo longmemeval-s factcon-sh262k factcon-mh262k`。相同的两份比较联合摘要和逐题差异摘要分别为以下原件。

| 原件 | SHA-256 |
| --- | --- |
| `compact-dev-pool-VPBxDJLV` 两份比较 | `220bb6d56bc15634e8a8aa34c0eb181f669cd8aa0ce1cfd2f27b9d539866d638` |
| `compact-audit-e6NOkPWq/stats.json` | `2d03947c5ba04a50cb09372571fb980574b7e22ff117336ba37c2c00976c9948` |
| `compact-property-L0pRAEPK/counts.json` | `8c1db2529824562a22337e72028a1cb10859e70785166bf72adec4984fb8d4df` |

### 初版在长历史上的复核

**以下仍为 `2c58473` 初版。** 在 14 对 EventQA 按上文的 `--tier dev-pool --rotation 2026-W51-long-cross --panels eventqa-full --jobs 1 --evidence-only --evidence-plugin compact.spans` 运行 500 题。与 `50917e4` 已冻结的全文优先逐题比对。检索阶段、引用版本、顺序、原文坐标、字符数和上下文摘要全部一致。协议差异仅为提交与评估配置。初版耗时 875.294 秒，p50 / p95 为 1,528.7 / 2,394.0 毫秒。仅限交付复核，没有把原版 453/500 的问答成绩记入新插件。

补充两项此前未用来设计选择器的开发任务，沿用初版 Quick 命令，换到新目录并改为 `--panels redial infbench --jobs 2`。推荐版、全文优先、实验分别耗时 481.686、43.072、47.085 秒。首轮 InfBench 新编码 4,163 个正文片段，另两轮均完全复用。两种窗口交付逐题相同。对比推荐版，ReDial 5 题中有 4 题改变选材，共增加 4 条引用，无移除。InfBench 5 题全部改变，共增加 69、移出 2 条。两项均无新原生答题，不能作为 Recall@5 或 F1 提升。

| 14 上的原件 | SHA-256 |
| --- | --- |
| `compact-event-iyWc5G3H/experiment/summary.json` | `d6a748bae270f99a4ed5d5072b769896f3e801eaa7ef1681ecf7d91ffc240303` |
| `compact-event-iyWc5G3H/comparison.json` | `6f42cb7bc8e58881f56a682e7f10e1a7cec998a326f696939f8fe123b0ce55d2` |
| `compact-quick-Wx4hTTYr` 两份比较 | `ffd82502421911440ef0883013393fffec83d3625c257f3d7a4208ab15ed8a43` |
| `compact-audit-ivBQ9307/stats.json` | `e248b8ce783dc21b52df9f87d82968a601b1cb7ce1f3cc78000df84f0da8ea23` |

### 按实际位置计费，保留已有完整引用

**修订版 `d9c2c54`。** 重新逐条检查初版 LongMemEval-S 原件，发现相对于全文优先，有 38 题丢掉了至少一条原本完整的来源，共 52 条。即便总体条数增加，也没有保住每题已交付的完整消息。合成反例中，跳过一个窗口后，另一个候选能先消耗余量，改变后续可用的位置和格式费用。因此已删除初版按两条最短正文估算的逻辑。

[现行 SDK](../docs/guides/retrieval.md#为短消息保留完整交付的机会)在默认排序和预算组装规则下，分别试算全文优先、只把有明确全文备选的窗口换为全文两种方案。去重并计入实际格式费用。只有交付总条数增加、完整引用集合严格包含原集合时才改选。禁止扩大仅有区间可用的引用。两版本的装配指纹相同，要同时绑定提交。

在 14 用相同的 3,000 组合成输入独立执行真实 `BudgetRanker` 和 `BudgetComposer`。16 组切换，全部增加完整原文和总条数，未丢失已选完整来源。其余 2,984 组保留原方案。复核耗时 2.258 秒。138 项 SDK 测试、33 项评估测试、Ruff、mypy 共 10.936 秒，14 组接入示例另行通过。

**开发池。** 推荐、全文优先、修订版在两个面板并行的墙钟为 156.438、149.925、132.685 秒。用原始对话的每条消息长度核验完整性，逐一比对版本选材、区间、顺序及渲染。未请求答题或裁判。

| 120 题，完整历史 | 推荐、全文优先、修订版召回 p50 / p95 毫秒 | 修订版相对全文优先切换 | 完整引用总数变化 | 完整标注消息变化 | 标注齐全题变化 |
| --- | --- | ---: | --- | --- | --- |
| LoCoMo，8 份 | 193 / 258、211 / 285、156 / 234 | 0 | 19,200 → 19,200 | 142 → 142/178 | 93 → 93/119 |
| LongMemEval-S，120 份 | 244 / 358、305 / 480、291 / 403 | 23 | 5,012 → 5,105 | 210 → 211/218 | 111 → 112/118 |

LongMemEval-S 的 23 题全部保留全文优先已经交付的完整原文，共增加 93 条、移出 29 个摘录，引用合计 5,101 → 5,165。另有 97 题没有切换。对照**推荐版**，仍有 43 题的交付不同，共移出 124 条、换入 107 条、缩短 5 条，完整标注和齐全题都没有净变化。该约束仅保护同次全文优先方案，不能推断新方案保住了推荐版的全部引用。

**轮换 Quick。** 另测 50 题，耗时 59.648、64.867、63.229 秒。LongMemEval-S 的 15 题中 5 题改选，完整引用 608 → 633，新增 25 条、移出 7 个摘录，未减少完整引用。LoCoMo 15 题和长文 20 题的两种窗口方案逐题交付一致。两个对话面板各与上一批 Quick 重复 3 题。三组长文没有重复问题，仍共享原始历史。开发池包含两批 Quick 的对话问题。没有据此替换推荐版。

**复现。** 按[轮换 Quick 命令](#轮换-quick-的-50-道离线问题)换到修订版，轮换设为 `2026-W51-compact-regression`。对话开发池另建目录，参数为 `--tier dev-pool --rotation 2026-W51-window-pool --panels locomo longmemeval-s --jobs 2 --evidence-only`。完整引用仅计原件 `evidence_ranges[id] == [[0, len(source)]]`，相同问题逐一计算完整集合的增加和减少。各原件均在 14，两份比较联合顺序与初版一致。

| 原件 | SHA-256 |
| --- | --- |
| 初版 `compact-exact-SCOO6Q5a/audit.json` | `e490f30860ec41d17666a4c2b179c10b43e4ce880047bf608b99c57878061173` |
| 修订版 `compact-checked-Wtuc2V15/counts.json` | `851f3f28afd9c91a5ef3031d78860a351bcfea5618fa9e96d014ebfcfe4e30d9` |
| `compact2-dev-pool-Jzw2tWnj` 两份比较 | `9a2a6b1fcc121e65ea5198ecde7de392b04470789e10b7ae2096f05dd49f49e6` |
| `compact2-audit-bOZg3yaP/stats.json` | `a9cf3ebf89f2b7a2a3766f30eee5309c6bcf89b39750bb3d01a98dd5e46b4cbb` |
| `compact-exact-NQcDfCQd/audit.json` | `7f4dea567dbb81b3f17d9997df31026cb03b14699c37fabeeffb0efb27732530` |
| `compact2-quick-vnyU8QLx` 两份比较 | `d71ce0cf1a6d80b148741b11036927a86993bf53adacab26af8fd0802ad12d14` |
| `compact2-audit-v7rxj7xP/stats.json` | `ae55c54a11796994948e133689d692f51776a0c1163704b2f794ef25312bfcbf` |
| `compact-exact-hZ2C9IeM/audit.json` | `93bd8b9443ea0b56ec03e092b23ae46373004362d1fe4ccd916171196b6be2a2` |

### 修订版在 EventQA 五份完整历史上的复核

在 14 使用 `d9c2c54`，按[初版的完整历史命令](#初版在长历史上的复核)另建输出目录，冻结 500 题。先校验两次运行的面板回执哈希、插件实际配置和题单，再按 `(case, index)` 逐题核对。与 `50917e4` 的 `whole_first.spans` 相比，500/500 的检索阶段、选材摘要、证据引用、原文区间、上下文长度和上下文摘要均一致。两轮协议只有代码版本和评估配置不同。

修订版耗时 1,878.491 秒，召回 p50 / p95 为 3,394.8 / 4,836.0 毫秒。旧轮对应为 994.165 秒、1,799.4 / 2,782.0 毫秒。修订版运行时同机有 Search 编码任务，两次耗时不能隔离选择器开销。本轮答题和判分请求均为零。旧轮原生答题结果仍只归属于旧提交。

| 14 上的原件 | SHA-256 |
| --- | --- |
| `compact2-event-PFxoFykt/experiment/summary.json` | `224b620342374f43d386828b6577e26a108b80d69b1598456b68fa416ceb6bf6` |
| `compact2-event-PFxoFykt/comparison.json` | `2067c487c18e30dc8bb49af2cd2097dc76d3644ba800c5348e8e37a8f4de824d` |

## 同一来源的第二个窗口

### 定位器在重叠限制下漏掉的命中

[SDK 接入](../docs/guides/retrieval.md#同一来源保留两个命中位置) · [修复 ad5c745](https://gitlab.dipeak.com/bestlyg/best-memory/-/commit/ad5c74528d083af09cb6aa577066c7cc4dae0819)

当第二个命中词的居中和右端贴边窗口都与第一窗冲突时，旧定位器会漏掉仍可完整引用的原文。14 上用 `...cat....dog............`、权重 2 和 1、窗口宽度 9、重叠上限 0 复现。旧版仅返回 `[0,9)`，修订后还返回 `[9,18)`。位置按未经转换的原文计算。首窗仍按旧规则打分，确定窗口后，在原候选之外加入该窗右侧第一个可用起点。新增起点必须有完整命中，且使用相同词权与同分规则。逐次贪心选择，不保证组合得分全局最优。只开启一个窗口的应用，包含默认的本轮全文优先实验，不会因此改变选材。

**独立穷举。** 14 上使用 `random.Random(20261215)` 构造 10,000 组含大小写折叠、重复词、汉字、空白和数字的输入。宽度 1～30，重叠量 0 至宽度减一，每组最多 2～5 窗。逐个字符起点计算所有能容纳完整词的窗口，按不同词的权重除以本文词频平方根求和，同分优先居中、再优先靠前。排除与已选项冲突的位置后逐轮选最高分，与实际区间元组逐项核对。

- 全部与穷举一致，10,000 组首窗都与 `37b2738` 一致。1,658 组改变多窗结果，其中 509 组多找到窗口，样本内没有窗口数量减少。合计 21,672 → 22,241 窗。用时 3.650 秒。
- `ad5c745` 的 138 项 SDK、34 项评估测试、Ruff 和 mypy 在 14 通过，墙钟 16.546 秒。合成检查回执 `next-window-vqHo1UW2/counts.json` SHA-256 为 `6e7b92fe824cad20008c78a5f775899d060910f0c800c5d1b80d3657f6b12fe8`。
- 后续 `7ebaf8b` 将双窗配置和原件核验接入开发入口，`a18f5c2` 支持直接复核单窗与双窗的差异。两次均通过上述测试和静态检查。使用 `2a2319f` 的文档在 14 运行了 15 组 Python 示例，实际 E5 实例、装配和读取范围核验通过。

### 双窗对照和未变化的 50 题

使用 `7ebaf8b` 的同一检出。比较 `whole_first.spans` 与 `whole_first.spans:2` 的实际装配，把第二份的 `search.max_spans_per_ref` 恢复为 1 后两者逐字段一致。推荐版另作参照。使用相同原始历史、题序、检索和格式费用，48,000 字符、160 条，不读取题型或答案，未打开留出。

**单窗与双窗 50/50 题最终上下文相同**，3,363 个原文区间全部保留，没有新增区间。二者相对推荐版在 LongMemEval-S 都有损失。标注完整交付 25 → 24/26，标注齐全题数 14 → 13/15。LoCoMo 三组都是 19/23 条标注完整、10/14 题齐全。还有一题标注不能完全定位，仍保留在交付分母。没有重做相同输入的答题或判分。

| 面板 | 请求 / 历史 | 单窗和双窗的交付区间数 | 单窗剩余字符最大值 | 单窗 → 双窗召回 p50 / p95 毫秒 |
| --- | --- | ---: | ---: | --- |
| LoCoMo | 15 / 8 | 2,400 | 23,177 | 365 / 471 → 247 / 596 |
| LongMemEval-S | 15 / 15 | 598 | 31 | 636 / 975 → 582 / 2,110 |
| EventQA 完整长度 | 10 / 5 | 182 | 784 | 2,924 / 3,947 → 2,856 / 4,311 |
| FactCon 单跳 | 5 / 1 | 87 | 582 | 649 / 814 → 1,049 / 1,140 |
| FactCon 多跳 | 5 / 1 | 96 | 789 | 977 / 1,409 → 1,104 / 1,663 |

两个 FactCon 面板共享背景。单进程顺序运行，推荐、单窗、双窗分别用时 318.317、307.276、288.266 秒，合计 913.859 秒，约 15.23 分钟，未计独立复核。每轮复用 41,857 段正文，新增编码 0 段。共享服务器正在执行 Search 冷编码，两个较慢的单窗面板是 EventQA 99.149 秒和 LongMemEval-S 97.811 秒。该轮是五个面板的 Quick 子集，不能当成全套 Quick 耗时。

**原有预算还剩多少。** 另在 14 读取 `50917e4` 的三批已核验单窗原件，共 940 题。核对各面板摘要和冻结装配，用 `48000 - context_chars - 1` 还原非空交付后的余额。两类渲染均在预算内多计末尾一个换行。新窗口与旧窗相邻至少需要 800 字符，分开还要 3 字符分隔符。LoCoMo 120/120 已经用满 160 个来源名额，剩余字符中位数 18,283。同一来源再加窗口无需额外名额，但短消息已经完整时没有可追加的原文。LongMemEval-S 120 题最多剩 43 字符，中位数 12。EventQA 500 题和 FactCon 各 100 题中分别有 11、1、2 题余额至少 800，余额至少 803 的分别为 9、1、0 题。这里只说明固定原选材后的剩余空间，不能用这个统计替代新版逐题回放。

**复现。** 进入 14 的 `7ebaf8b` 检出，按[窗口复现](#窗口复现)设置环境。比较器用 `-P` 在原始检出加载 SDK。首次复核分别与推荐版比较，最后只比较两种窗口数。

```bash
D=$(mktemp -d "$B/receipts/multi-quick-XXXXXXXX")
args=(--tier quick --rotation 2026-W51-multi-transfer --jobs 1 --evidence-only
      --panels locomo longmemeval-s eventqa-full factcon-sh262k factcon-mh262k)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
for p in whole_first.spans whole_first.spans:2; do
  "$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin "$p" --output "$D/$p"
  "$V" benchmarks/compare_screens.py "$D/base" "$D/$p" --evidence-only > "$D/$p.json"
done
A="$B/checkouts/evolution-a18f5c25a6/benchmarks/compare_screens.py"
"$V" -P "$A" "$D/whole_first.spans" "$D/whole_first.spans:2" --evidence-only > "$D/check.json"
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `multi-quick-s546CX8Q` 单窗、双窗相对推荐的比较，按命令顺序拼接 | `b2e062304f8804feb161c7bbd744466f39754f9439722860c534e92dd46e1c36` |
| `multi-report-VrG3LmnE/check.json` | `ef5aa6f1cc96c3b4936edad4eed2017e78bda240eef20b11aeb2386ad4958ff7` |
| `window-room-EQVgCYz1/stats.json` | `cd664de75ca2b57702285170342c18f931bf5c129c10007b1bf98267883837a2` |

### 双窗在完整 Search 开发历史上的开销和覆盖

**开发诊断。** 在 14 给 `7ebaf8b` 的单窗和双窗版各建独立 SDK。原始 110 组里沿用[两侧均完成的 35 组](evaluation-tiers.md#两种窗口策略在全部既有-search-轨迹上的结果)，逐步加入上一条可见的原生观察。排除各组无历史的首问，配对 233 次。两次回放都确认了推荐版与原始交付相符。查询、可见历史、来源版本、预算、向量模型、题序和提交相同。只有 `max_spans_per_ref` 从 1 变为 2。

| 实际交付 | 推荐版 | 单窗 | 双窗 |
| --- | ---: | ---: | ---: |
| 有前史但交付为空 | 195/233 | 0/233 | 0/233 |
| 原文完整交付 / 合并后摘录 | 41 / 0 | 36 / 935 | 36 / 1,852 |
| 全部交付中的查询词命中 / 6,374 | 752 | 5,122 | 5,603 |
| 累计字符费用 | 1,124,333 | 1,642,609 | 2,379,760 |
| 召回 p50 / p95 毫秒 | 两轮分别为 281 / 920、346 / 1,085 | 600 / 2,056 | 671 / 2,699 |

**相对单窗。** 227 次改变选材，来源、顺序和原文区间没有丢失。共 1,853 个 800 字符窗口，其中一对相邻窗口合并为一个区间。双窗多计 737,151 字符，增长 44.88%。每步按 SDK 原文词界统计当次查询中出现过的不同词，完整来源与摘录取并集，同一请求内每词只计一次。151 次请求新增命中，76 次增加文字但没有增加查询词，6 次交付相同。35 个任务组均有新增，累计新增 481 次，未丢失旧词。覆盖率 80.36% → 87.90%，差值 +7.55 个百分点，按完整任务组重抽 10,000 次的描述性 95% 区间为 [+6.25, +8.91] 个百分点。**词面重合不验证内容是否正确或有助于后续决策。** 旧历史有 75 组无法配对，未用这些数值计算 SR 或 PS。

**相对推荐版。** 两种配置仍然各缩短 5 次完整引用。双窗相对推荐版新增 4,871 个词次，同时在 3 次请求失去 20 个词次。原回放器的 `matched_terms` 只统计摘录中的词，单窗 4,932、双窗 5,456。使用 `4362175` 起的 `after_covered` 计算全交付，避免把完整原文遗漏在分子之外。旧字段保持单独报告。

**先导复核。** 在 `ad5c745` 检出以原始可见前史算文档逆频率，对 973 次超过 800 字符且命中查询词的来源调用，分别运行 `37b2738` 和修订定位器。都指定最多两窗、宽度 800、重叠 0。两边各 1,946 段，位置全部相同。耗时 684.233 秒。上表的增量来自允许第二个窗口，不能归功于重叠边界修复。另在 `7ebaf8b` 用 `--offset 2 --groups 1` 执行同一组的短链，4 次有前史请求的窗口由 10 增至 20，字符费用 8,010 → 16,040。单窗和双窗回放分别用时 8.051 和 7.574 秒。这一组已包含在 35 组内。

**整批复现。** 用[搜索回放环境](evaluation-tiers.md#超长来源开发回放)，先进入 `7ebaf8b` 检出。两次整批回放分别用时 415.720 秒和 441.553 秒，每次复用 358,834 段正文，新增编码均为零。含各自原版复核在内共 951 秒。独立双侧核验在 `8ed6bd5` 另用 92.400 秒。该命令只访问原始开发回执和本地资产，不调用答题或裁判。

```bash
D=$(mktemp -d "$B/receipts/multi-search-XXXXXXXX")
for p in whole_first.spans whole_first.spans:2; do
  "$V" benchmarks/replay_overflow.py --groups 110 --evidence-plugin "$p" --output "$D/$p.json"
  "$V" benchmarks/audit_search_windows.py --evidence-plugin "$p" "$D/$p.json" > "$D/$p-check.json"
done
A="$B/checkouts/evolution-8ed6bd5af1/benchmarks/audit_search_windows.py"
"$V" -P "$A" --evidence-plugin whole_first.spans:2 "$D/whole_first.spans:2.json" \
  --compare-from "$D/whole_first.spans.json" > "$D/paired.json"
```

| 14 上的原件，双侧按单窗、双窗顺序拼接 | SHA-256 |
| --- | --- |
| 定位器复查 `boundary-search-Wn9PmboL/counts.json` | `37d5df8a9575d5c306173a68fa9b4cddc4630f7b6f67d333cbab8b6921425f2e` |
| 短链 `multi-short-suUGlm05/diff.json` | `c2df810657b4c7ce568d2639724a79d356f493b22d3069198b6900be46123a72` |
| `multi-search-QvGtatbS` 双侧原件 | `cb4bd192a22f9994b4f65283baba6d9297bf612393a53091130cb06bb83e5ee4` |
| `multi-rebuild-IatB66h2` 两份全交付复核 | `16f1cd8ea4b54ac2621b8a17ae859731300000690ed01b32a3a54ddf4640f0a2` |
| `multi-group-OqH9MCpA/paired.json` | `909be792ea6656ed71b23e96b4de9900700f0a7bc88ef4e0e38d264cf441b81e` |

## 修订版在 LongMemEval-S 的 120 题原生对照

**保留推荐版。** 在 14 用 `d9c2c54` 的[修订版](#按实际位置计费保留已有完整引用)和同提交推荐版做 OmniMemEval 开发配对。120 份完整历史各一题，均已用于开发。网关恢复后另开原件目录，未补跑或合并[旧轮的 9 个有效配对](#longmemeval-s-整批服务错误)。

| 两侧均有效的 SDK 输入 | 题数 | 推荐版答对 | compact.spans 答对 | 实验胜 / 负 / 平 | 回答文字不同 |
| --- | ---: | ---: | ---: | --- | ---: |
| 上下文相同 | 77 | 68 | 70 | 2 / 0 / 75 | 57 |
| 上下文不同 | 43 | 41 | 40 | 0 / 1 / 42 | 30 |
| 全部 | 120 | 109 | 110 | 2 / 1 / 117 | 87 |

实验版比推荐版高 0.83 个百分点，按完整历史重抽的 95% 区间为 [−1.67, +3.33]，精确 McNemar p = 1。两次胜出都发生在实际上下文相同的题上，改变交付的题少对 1 道。两侧离线完整标注均为 211/218，标注齐全均为 112/118。无法把总分的微小变化归因于选材。

**三方共同有效 119/120。** 第 107 题内部全文对照 `lexical` 答题请求三次后发生 `APIConnectionError`，没有判分。共同分母上推荐版、实验版、全文对照分别答对 108、109、103 道。实验版对推荐版 2 胜 1 负 116 平，差值 +0.84 个百分点，95% 区间 [−1.68, +3.36]。对全文对照 8 胜 2 负 109 平，差值 +5.04 个百分点，95% 区间 [0, +10.08]，精确 p = 0.109375。计入缺失项可能的两种判分，全批相对全文的差值界为 [+5.00, +5.83] 个百分点。内部全文对照不能代表公开竞品或 SOTA。

**环境和耗时。** 两侧 SDK 均用 multilingual-e5-small、48,000 字符、160 条。三个方法使用同一 qwen38_27b_junlian_tp4，答题开思考、上限 8,192，裁判关思考、上限 512。推荐版和实验版召回 p50 / p95 分别为 238.456 / 440.576、325.316 / 459.418 毫秒。含重试的答题 / 裁判调用分别为推荐 126 / 121、实验 125 / 122、全文 127 / 120，合计 741 次。推荐和全文一侧用时 6,202.270 秒，实验侧用时 2,999.530 秒，两路并行。独立复算另用 43.201 秒，360 个上下文和 359 个实际判分全部通过。两套 SDK 的 240 次交付逐题匹配各自离线版本、原文区间、顺序和渲染，复算与初次比较逐字节一致。

### 修订版对话复现

按[窗口复现](#窗口复现)准备原提交、模型环境和冻结的离线开发池。以下命令在 14 的原检出中执行。

```bash
F="$B/receipts/compact2-dev-pool-Jzw2tWnj"
D=$(mktemp -d "$B/receipts/compact2-dialogue-XXXXXXXX")
"$V" benchmarks/evaluate.py --tier dev-pool --rotation 2026-W51-window-pool \
  --panels longmemeval-s --jobs 2 --output "$D/base" &
base_pid=$!
export PYTHONPATH="src:benchmarks:$B/product-e5-deps"
"$B/omni-venv/bin/python" -P benchmarks/answer_dialogue_screen.py longmemeval-s \
  --offline "$F/compact.spans" --output "$D/candidate"
wait "$base_pid"
"$B/omni-venv/bin/python" -P benchmarks/compare_dialogue_candidate.py longmemeval-s \
  --offline "$F/compact.spans" --independent "$D/candidate" --original "$D/base" > "$D/audit.json"
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `compact2-dev-pool-Jzw2tWnj` 中 compact.spans 的 LongMemEval-S 离线回执 | `a89df065057f92fd986d4aafa2b5ce3c650506c55d03a5c10a29018eadffad0a` |
| `compact2-dialogue-ds0ldRvb/base/summary.json` | `10119031089b47eceec19f75da6af378e3e52acfbf3bfb76937e864dc8b59a07` |
| 同目录 `audit.json`、`candidate/candidate.json` 按序拼接 | `b9ba09360190bba24829eb41dc820121c8232da6bafedc22e06262dd3b525577` |
| `compact2-answer-check-JByaelS5/verified.json`，与原 `audit.json` 相同 | `394c79d528b99a6c1b08a5fb1bdcddaa72657e40e8e888e56a595c9e310d6249` |

## 完整来源策略在 ReDial 和 InfBench 的原生迁移

2026 年 12 月 16 日，14 服务器使用 `8a4c285`。沿用此前离线轮换 `2026-W51-compact-cross`，对 ReDial 与 InfBench 各取 5 题。两项使用同一个 `compact.spans` 装配，唯一实验变量是证据交付插件。题单、完整来源、48,000 字符与 160 条上限、Qwen 模型和原生评分固定。保留两臂相同的 BM25 结果并重跑 SDK 侧。在交付完成前，插件只读取宿主可见的原文、问题和现有候选。

| 原生指标 | 共同有效 / 尝试 | 历史组 | 原生 BM25 | 推荐版 | 完整来源 | 候选胜 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReDial Recall@5 | 5/5 | 1 | 46.67% | 6.67% | 6.67% | 0 / 0 |
| InfBench F1 | 5/5 | 5 | 16.74% | 11.88% | 13.76% | 2 / 2 |

ReDial 四题改变交付及答案正文，分数逐题持平。InfBench 五题均改变交付及答案，较推荐版增加 1.88 个百分点。按五份历史重抽的 95% 描述性区间为 [−0.79, +4.88] 个百分点。两项候选均低于同题 BM25，继续保留为可选交付策略。本轮为同批开发配对。

推荐版用时 149.839 秒，候选用时 82.077 秒，双侧总计 231.916 秒。候选复用两项共 10 条已核验的 BM25 结果，省去 25 次答题或评分调用。在同一检出离线重建 20 次 SDK 召回及原文交付，复算两个任务的 40 次原生判分。

在 14 使用同一 Git 检出复现，在线命令按提示输入模型凭据。复算使用已经完成的回执。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/compact-native-transfer-Elcz2uM0"
V="$B/venv/bin/python"
cd "$D/checkout"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1

args=(--root "$B" --tier quick --rotation 2026-W51-compact-cross --panels redial infbench --jobs 2)
OUT=$(mktemp -d "$B/receipts/compact-native-repeat-XXXXXXXX")
"$V" -P benchmarks/evaluate.py "${args[@]}" --output "$OUT/base"
"$V" -P benchmarks/evaluate.py "${args[@]}" --evidence-plugin compact.spans --reuse-from "$OUT/base" --output "$OUT/compact"
"$V" -P benchmarks/compare_screens.py "$D/base" "$D/compact" | cmp - "$D/compare.json"

A=$(mktemp -d "$D/replay-XXXXXXXX")
for side in base compact; do
  for panel in redial infbench; do
    "$V" -P benchmarks/replay_planning.py --root "$B" --run-dir "$D/$side" --panel "$panel" \
      --output "$A/$side-$panel.json"
  done
done
```

| 14 回执文件 | SHA-256 |
| --- | --- |
| `$D/base/summary.json` | `ffe71e26411c191f119944317139a9c1189d9874ad3189e8eccf42014cde71d0` |
| `$D/compact/summary.json` | `dc02248cdcda52b9112c09949f32542d192d9d71964c7625934355b34ea344f8` |
| `$D/compare.json` | `b0f6fbb62744946781833b3745be0056b3f106a841521fe94493f83206d234d0` |
| `$D/replay-yFbS9g9e/base-redial.json` | `891591c6e59591558b1f1d90e2d228ce862ad40c81f035f8626bfe81fb985bce` |
| `$D/replay-yFbS9g9e/compact-redial.json` | `594d3544fcf792441f8109ab029b66c2504c90bec1800f76a90bbf9e4af94470` |
| `$D/replay-yFbS9g9e/base-infbench.json` | `f79ec8c3db38d66b5cfa3e2978a4c46f7cc1503a854ee27b5934a9d266b23086` |
| `$D/replay-yFbS9g9e/compact-infbench.json` | `f4a2ec1d7e4627ce0705efacd50fe16a4808464a86b4f1dfd8af7bb097351ff8` |

## 只给补充新词的窗口分配余量

**开发回放，保持默认关闭。** 先前[双窗回放](#双窗在完整-search-开发历史上的开销和覆盖)发现 76 次追加文字没有增加全交付中的查询词。SDK `ed54e1d` 在首轮选材之后，按原顺序检查窗口合并后能否覆盖尚未命中的完整查询词。全文和片段一起计入。一次请求独立计算，不读取题型、标注、裁判或未来步骤。详见[接入与取舍](../docs/guides/retrieval.md#只为尚未覆盖的查询词追加窗口)。

**同提交消融。** 14 上使用 `7a0bde8`，只将双窗的 `coverage.require_new_terms` 从 false 设为 true。固定 E5、RRF、48,000 字符、160 条和计费规则。冻结装配连同开发配置的指纹分别为 `2194c5c8d091d30b35ac8a39f8b9f132fceb8b8f30f13554f4050ab750ff2f7f`、`05d25317f5b5611fb581485aec83e4f5f7fafea8cffe653f111cca8f7aba3494`。以下不含新答题和判分。

### Search 同历史配对

沿用原开发回执，110 组中 35 组双侧完整，75 组不能配对。每组从第 1 问起保留历史，第 2 问起计入差异。共 233 次配对，同组的调用有依赖。先用 14 上的 `bb77547` 另查清单下标 2 的四次请求，费用 16,040 → 11,222，命中 106/121，耗时 4.317 和 4.538 秒。它们已经包含在整批内。

| 实际交付 | 原双窗 | 追加需新词 |
| --- | ---: | ---: |
| 来源数，其中完整原文 | 971，其中 36 | 971，其中 36 |
| 合并后的摘录区间数 | 1,852 | 1,189 |
| 全文与摘录合计命中 / 查询词数 | 5,603/6,374 | 5,603/6,374 |
| 仅摘录命中，供排查 | 5,456 | 5,437 |
| 累计字符费用 | 2,379,760 | 1,846,571 |
| 召回 p50 / p95 毫秒 | 743 / 3,033 | 748 / 2,954 |
| 含推荐版核对的回放秒数 | 589.739 | 589.773 |

**节省 533,189 字符，降幅 22.41%。** 35 组均有节省。按完整组有放回重抽 10,000 次，种子 20261213，每次按抽中组的总节省除以总原费用，描述性 95% 区间 [16.07%, 30.34%]。189 次减少区间原文，44 次相同。逐次核对来源顺序、全文集合不变，所有保留的摘录都落在原来已选的区间中。8 次仅摘录的命中减少，其他已交付的全文已包含这些词。全交付没有新增或丢失查询词。两侧相比推荐版仍各缩短 5 次原有完整引用。

**边界。** 首轮以外被删掉的原文可能包含纠正、否定、同义表达和结论。词面重合无法说明这些信息是否保留。两侧并行，各复用 358,834 个正文分块，新增编码 0。两份独立 SDK 轨迹的比较另用 117.048 秒。没有据此认定答题改善、推理加速或达到正式验收。

### 轮换回归与配置复现

同一检出按 `2026-W51-new-terms` 取 Quick 的五个面板，避开按已知成败筛题。50 次请求共 3,439 个区间、2,116,170 个渲染字符，引用、顺序、区间和渲染逐项相同。未重复答题。LoCoMo 有 1 题标注无法定位。开发样本与旧批次可重合。两次回放分开用时 183.595 和 143.088 秒，复算另用 62.992 秒，各复用 41,353 个正文分块，新增编码 0。服务器同时执行 Search，不能据此估计插件提速。

| 面板 | 配对 | 区间 | 两侧完整标注消息，齐全题 | 双窗 → 追加需新词的召回 p50 / p95 毫秒 |
| --- | ---: | ---: | --- | --- |
| LoCoMo | 15 | 2,400 | 17/19，12/14 | 197 / 489 → 187 / 257 |
| LongMemEval-S | 15 | 671 | 30/31，14/15 | 355 / 821 → 364 / 759 |
| EventQA 完整长度 | 10 | 174 | 不使用答案判断命中 | 1,818 / 2,999 → 1,405 / 2,137 |
| FactCon 单跳 | 5 | 98 | 同上 | 609 / 1,209 → 507 / 604 |
| FactCon 多跳 | 5 | 96 | 同上 | 613 / 691 → 544 / 761 |

另在 `bb77547` 用种子 20261215 合成 5,000 组预算、位置费用、来源、大小写折叠和重叠区间，以原文字符位置集合独立计费、取完整词。逐项匹配，追加 1,103 次，27,036 个放得下的备选没有补充新词，耗时 3.917 秒。16 套 SDK 示例已在 `b3762c8` 使用真实 E5 核对，包括开关、有效范围和空白名单。

在 14 的 `7a0bde8` 检出设置[回放环境](evaluation-tiers.md#超长来源开发回放)。为两种配置分别保留新目录。以下两段可并行，复核分别在各自的两侧完成后执行。

```bash
a=whole_first.spans:2
b=whole_first.spans:2:new-terms
D=$(mktemp -d "$B/receipts/newterms-search-XXXXXXXX")
"$V" benchmarks/replay_overflow.py --groups 110 --evidence-plugin "$a" --output "$D/$a.json" &
pid=$!
"$V" benchmarks/replay_overflow.py --groups 110 --evidence-plugin "$b" --output "$D/$b.json"
wait "$pid"
"$V" benchmarks/audit_search_windows.py --evidence-plugin "$b" "$D/$b.json" \
  --compare-from "$D/$a.json" > "$D/check.json"

Q=$(mktemp -d "$B/receipts/newterms-quick-XXXXXXXX")
args=(--tier quick --rotation 2026-W51-new-terms --jobs 1 --evidence-only
      --panels locomo longmemeval-s eventqa-full factcon-sh262k factcon-mh262k)
for plugin in "$a" "$b"; do
  "$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin "$plugin" --output "$Q/$plugin"
done
"$V" benchmarks/compare_screens.py "$Q/$a" "$Q/$b" --evidence-only > "$Q/check.json"
```

| 14 上的原件，双侧按原双窗、新开关顺序拼接 | SHA-256 |
| --- | --- |
| `newterms-synthetic-OAJOjBPL/counts.json` | `b4a308af253e1d0461a7cef82bfde060d2724db4d02bb631fd59d1c6aac8e8bf` |
| `newterms-short-GkGZYlps` 双侧回执 | `337fd7b23eb4d51915070316851c5cff7482722004a8e4ff8a2574a17c4f5d10` |
| `newterms-search-3qgFoCBI` 双侧回执 | `b0d18940aa6f94f8dda681181b94f9f223b456f4eb044fbc62b2ccbbe5ad9592` |
| `newterms-search-3qgFoCBI/check.json` | `dab63663f71525bd3cd97c83d239839ec5529a79bbe4dba7a7305fd1635e7f0c` |
| `newterms-usage-Y1DCgLJC/counts.json` | `c39caca2d395701599a07a5f7fa4d2d6632f75da9c20f766f7b665b5a8dca672` |
| `newterms-quick-JJPOxDAg` 双侧 summary.json | `c6880ef24cbfa3839e52953c458242b120f9cc99bd6aff682c221d3e583fc758` |
| `newterms-quick-JJPOxDAg/check.json` | `d4f47058dc5bfaff348866f898d929173a2e78c3d8d9a47a5da203c0ef28f106` |

### Search 一组八步原生配对

2026 年 12 月 15 日，14 服务器。在独立检出 `bb77547c7549a79592665fc66de779d7059140be` 继续已启动的开发任务。从空历史运行下标 5 的整组 8 步，对照 `whole_first.spans:2`，实验 `whole_first.spans:2:new-terms`。仅更改追加窗口是否需要新词。使用相同答题模型、原生工具和裁判、48,000 字符与 160 条候选上限、原生最后文本提取协议和分词器。

**共同有效 1 组，0 胜 0 负 1 平。** 两侧 SR 与 PS 都为 0。16 个子问均判错，无缺失评分或整组运行错误。不能将同一组的 8 步作为 8 份独立历史，无法估计跨组区间。用时 5,809 秒，原生重放复核另用 672 秒。复核覆盖全部 16 次交付、124 次 Agent 调用的传输记录、16 份判分和分组统计，重新编码 6,271 个片段。

| 记录 | 原双窗 | 追加需新词 |
| --- | ---: | ---: |
| 交付 / 裁判 | 8 / 8 | 8 / 8 |
| Agent 调用 | 65 | 59 |
| 原生任务耗时秒 | 3,647.66 | 2,100.94 |
| 召回 p50 / p95 毫秒 | 731 / 1,048 | 580 / 873 |
| 交付区间 / 字符 | 56 / 44,912 | 31 / 68,657 |

两边首步都是空历史，模型及工具返回已经造成后续差异。第 2 至 8 步前史和给模型的记忆正文摘要全部不同。先前固定历史节省的 22.41% 不能外推到真实交互，在线字符、耗时和调用差异也不能单独归因于窗口开关。没有增加新的调参，保持默认关闭。

在 14 复核时保留原始日志目录，命令如下。首次完整核验使用空正文缓存，再次运行时可以复用已验证向量，耗时及缓存统计可能不同。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-bb77547c75"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
D="$B/receipts/newterms-native-TUndCU1W"
sha256sum "$D/group-5.json" "$D/check.json"
"$B/venv/bin/python" benchmarks/replay_search_screen.py "$D/group-5.json"
```

| 原件或复核量 | SHA-256 |
| --- | --- |
| `group-5.json` | `05ea9f6a8a331ec33c5f23ed6594228bcbb222992ce98aaca5623866dcc2cfd7` |
| `check.json` | `898dfebc7c958551824d0faf7680e14b13d4e7442bfafb345f44be7d10e0d1b2` |
| 两侧逐步交付合计 | `18c2070c5ba8664018faf2cc83cbf19da6f37f11f9e810349c776934cde5102f` |
