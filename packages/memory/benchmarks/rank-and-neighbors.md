# 最佳通道名次与相邻发言选材

2026 年 12 月 15 日，14 服务器开发实验。**推荐版不变。** 最佳名次融合在初始小样多交付 3 条标注，扩大到同一冻结开发池后少了 1 条。相邻发言选材在 120 题上补齐了 6 题的证据。[原生共同有效的 116 题](#locomo-120-题原生配对)中，相邻版比推荐版多答对 1 题，比 cachly 发布上下文重答少答对 2 题。各批用过的历史均归入开发，不能作为独立验证。

[融合器的 SDK 配置](../docs/guides/retrieval.md#优先保留单个通道的靠前命中) · [相邻发言的 SDK 配置](../docs/guides/retrieval.md#让相邻原话参与选材) · [开发评估入口](evaluation-tiers.md#完整对话开发池和逐题证据变化)

## 单因素与共同条件

- 以 `BestMemory.recommended` 为参照，两项实验分开构造。全文 BM25、E5、RRF、预算排序及原文交付为基线。统一用 `Xenova/multilingual-e5-small`、48,000 个字符和 160 条限制。答题模型为 `qwen38_27b_junlian_tp4`。两项对话沿用 OmniMemEval 原生问答和裁判，答题开启思考，上限 8,192 token，裁判关闭思考，上限 512 token。EventQA 用 MemoryAgentBench 原生完整长度、原生分块与子串精确匹配。
- 每次比较在同一个干净检出内完成，给两侧输入同一份完整历史和查询。离线先重建正文并核对交付摘要，再读取标注。实验只改变一个插件。插件不读取题目类别、参考答案、标注引用、难度或面板名，提示和评分不变。正文向量只复用同环境、同编码器、同批输入的结果。查询每次重新编码。
- `4cb9db2` 的 `best_rank.fusion` 优先取每个精确版本在任一通道的最佳名次，平局比较 RRF 分数。初始 Quick 的 LoCoMo 漏了 8 条标注消息，全部进入候选池。3 条在向量通道排第 60、71、111，融合后被 160 条上限截掉。这个发现用于提出假设，不能再把这 15 问视为盲测。
- `4f2333f` 在同一个 SDK 上允许回放整套冻结对话开发池。LoCoMo 推荐组漏掉的 36 条标注里，29 条的直接邻居至少有一条入选。其他未交付消息按请求累计有 20,578/53,906 满足同样条件。相邻只能当选材信号，邻居本身未必有用。
- `bd90908` 的 `neighbor.compose` 恢复原始 RRF。只在已授权且进入排序的来源版本内，按自己与更靠前直接邻居的平均名次参与预算分配。原来排第 8、邻居排第 2 时，用 5 作排序键。只算一步，不引入池外来源，不恢复整段会话的时间顺序。

## LoCoMo 完整开发池

两个实验的推荐组使用相同 120 题、8 份完整历史。1 题有无法定位的标注，整题从消息诊断分母排除，仍保留在原生问答题单中。标注消息按每题计次。完整要求本次交付该条消息的全部原文字符。题级完整要求本题所有标注都完整交付。

| 实验 | 完整消息 | 新增 / 丢失 | 证据齐全 | 补齐 / 不再齐全 | 更换引用数，进 / 出 | 召回 p50 / p95 毫秒 | 离线墙钟秒 |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 最佳名次 | 142 → 141 / 178 | 4 / 5 | 93 → 93 / 119 | 2 / 2 | 1,926 / 1,926 | 130.9 / 191.8 → 129.8 / 195.1 | 42.723 + 42.227 |
| 相邻发言 | 142 → 150 / 178 | 9 / 1 | 93 → 99 / 119 | 6 / 0 | 2,052 / 2,052 | 133.1 / 226.1 → 149.2 / 221.1 | 45.874 + 46.854 |

按完整历史重抽 10,000 次，保留每份历史原来的消息数和题数。最佳名次的消息覆盖差与题级完整率差的描述性 95% 区间分别为 [−4.50, +3.61] 和 [−3.25, +3.57] 个百分点。相邻发言分别为 [+1.60, +8.05] 和 [+1.54, +9.73]。两个开发假设都用到了本池的遗漏统计，且只有 8 份历史。区间不含重新选策略的不确定性，不能解释为未见数据的收益。

从原始历史独立重放最佳名次实验的两侧，240 次请求的版本选材、区间、渲染及费用遍历一致。两侧分别漏掉 36 和 37 条，均为条数上限。初始 Quick 中 LongMemEval-S 两侧遗漏的同一条消息均因剩余字符不足。排名复核只适用于普通预算顺序。

### LoCoMo 120 题原生配对

**同一组 116 道三方共同有效题，推荐版答对 103 题，相邻版答对 104 题，cachly 公开上下文重答答对 106 题。** 用的是 `bd90908` 的相邻实验，尚未引入角色保护。沿用上面的 120 题开发清单和 8 份完整历史，未用留出，未改变预算或提示。当前结果不能证明相邻版比推荐版稳定提升，也没有超过公开上下文对照。cachly 的上下文来自发布归档，生成和判分在本轮同环境执行，没有运行其线上检索服务。

按各比较两侧都有有效原生判分取交集。下表报告右侧相对左侧的结果。区间按 8 份历史有放回重抽 10,000 次。缺失界保留全部有效单侧判分，仅让未判分项取 0 或 1，计算全 120 题可能的差值。区间和缺失界均为百分点。

| 左 → 右 | 有效 / 尝试 | 答对数 | 右侧胜 / 负 / 平 | 准确率差 | 历史重抽 95% 区间 | 全批缺失界 |
| --- | --- | --- | --- | ---: | --- | --- |
| 推荐 → 相邻 | 116/120 | 103 → 104 | 3 / 2 / 111 | +0.86 | [−1.80, +3.54] | [−2.50, +2.50] |
| cachly → 推荐 | 116/120 | 106 → 103 | 2 / 5 / 109 | −2.59 | [−6.72, +1.65] | [−5.00, −0.83] |
| cachly → 相邻 | 118/120 | 107 → 104 | 3 / 6 / 109 | −2.54 | [−7.69, +2.54] | [−4.17, −1.67] |
| cachly → 相邻，仅三方有效 | 116/116 | 106 → 104 | 3 / 5 / 108 | −1.72 | [−7.03, +3.31] | 已固定有效组 |

三方共同的 116 题里，推荐准确率 88.79%，相邻 89.66%，cachly 91.38%。推荐和相邻的 116 对全部换了原文区间，双侧精确 McNemar p = 1。两项 SDK 与对照的直接比较即使让缺失项全部朝最有利方向变化，仍然落后。这个判断只针对该固定开发池，不是全榜推断。

**标注补齐与答题变化。** 两个 SDK 的 240 次在线交付，分别与同版本离线题序、精确版本选材摘要、证据列表、区间、渲染长度和正文摘要逐项一致。在交付完成后才连接标注。完整标注从 93 题增至 99 题，但补齐的 6 题中，有 1 题不能配对，另外 5 题的原生判分没有变化。

| 标注交付 | 题目 / 有效 | 推荐 → 相邻答对 | 相邻胜 / 负 | 回答正文改变 |
| --- | --- | --- | --- | ---: |
| 两侧齐全 | 93 / 91 | 84 → 83 | 1 / 2 | 47 |
| 仅相邻齐全 | 6 / 5 | 4 → 4 | 0 / 0 | 3 |
| 两侧均不齐 | 20 / 19 | 14 → 16 | 2 / 0 | 9 |
| 标注无法定位 | 1 / 1 | 1 → 1 | 0 / 0 | 1 |

标注并不穷尽可用的原文，生成和裁判也可能波动。不能由上表推断少给证据能提高分数。两侧独立运行，执行时间不同，没有做顺序平衡的重复试验。

**耗时与失败。** 第一批推荐和对照的在线墙钟为 5,480.410 秒，单侧候选 2,924.101 秒，二者有时间重叠。对照已有两条有效回执复用，少发 4 次请求。下表调用按实际发出计，含重试。每侧的上下文均在 48,000 字符以内，SDK 不超过 160 条。

| 方法 | 单侧答对 / 有效 | 无效原因 | 实发答题与判分请求 | 召回 p50 / p95 毫秒 | 上下文最多字符 |
| --- | --- | --- | ---: | --- | ---: |
| cachly | 108/119 | 答题触顶空输出 1 | 243 | 归档回放，无线上延迟 | 29,600 |
| 推荐 | 103/116 | 答题触顶空输出 2，判分 ValueError 2 | 251 | 147.2 / 241.9 | 35,186 |
| 相邻 | 104/118 | 答题触顶空输出 1，判分 ValueError 1 | 251 | 143.8 / 221.2 | 35,819 |

推荐版和对照完成原生复核后，对照存在失败，常规 `--reuse-from` 因此拒绝继续，外层任务退出码为 1。保留全部失败。相邻版按事先冻结的单侧离线回执独立运行，没有替换失败题或补写对照。两次独立复核共用同一批原件，每次重建 360 个上下文，核对 353 个判分及 3 次判分失败，输出逐字节一致。

### 复核 120 题原件

在 14 上从 `bd90908` 的干净检出读取原版 SDK 与原生模块。先按[在 14 重放](#在-14-重放)设置公共变量。单侧运行使用 `d115e2b` 的驱动，它与复核目录中的同名文件摘要一致。以下步骤不发模型请求。

```bash
cd "$B/checkouts/evolution-bd90908314"
A="$B/checkouts/evolution-e47e029b6b/benchmarks"
export PYTHONPATH="src:benchmarks:$A"
R="$B/receipts"
D=$(mktemp -d "$R/independent-audit-XXXXXXXX")
for i in 1 2; do
  "$B/omni-venv/bin/python" -P "$A/compare_dialogue_candidate.py" locomo \
    --original "$R/pool-neighbor-oSiEYLW1/base" \
    --offline "$R/neighbor-locomo-zYGxSGiq/neighbor" \
    --independent "$R/candidate-neighbor-E1hRpawI/neighbor" > "$D/result-$i.json"
done
cmp "$D/result-1.json" "$D/result-2.json"
```

复算标注分组时用 `db0687f` 的 `evaluate.coverage(..., message_hits=...)` 分别读取两个离线目录。按 `(case, index)` 对齐线上两侧，只在两侧 `valid_arm` 时计入胜负。直接对照与推荐用 `compare_dialogue_candidate.scores` 读取原始双侧全部行。重新运行单侧的方法见[独立运行入口](evaluation-tiers.md#完整对话开发池和逐题证据变化)。

| 回执或指纹 | SHA-256 |
| --- | --- |
| 同一冻结题序 | `34cc4543f5e0fcd81212861e3bce22cff9568bb52b14b6b5b38072ef9bd2a295` |
| 离线推荐 / 相邻 locomo.json | `56aa7afedc56cdc6afcd61989577e4b3d39a917b0081caa531464b4e169a244e` / `30204e45b54ca9bdc3dc4d227b92e8a3f2b2527ca2011204e421a2f4a4d934f7` |
| 原始双侧 locomo.json / base-report.json | `8f54911c9dd583c8e1fd807e3cac9a808675fe72049dcd1458881930123b7ad1` / `0ccf824d8bf8fa3111b01b7e5883d82ab8e4ed3599c5fc647510b77537d10380` |
| 独立相邻 locomo.json / candidate.json | `9fa10faba3147cd6117a7d828edd2bbb6d5606c1f16a4efa4e707b40312200a7` / `91fb6d1aea2c4048336fe6b61f96077c5636467a39cfaab9a5e4120531e81c9f` |
| 独立候选驱动 / 比较器 | `3879524f00522504a400dcb8821c8d10297f510bad263cfab6cf72be2d5725ac` / `89a8347fcc9856d7f67cda551a24282bf5d7b46996352fd6c77e4d3edbf77d19` |
| `independent-audit-KAoO4ruF/result-1.json` 和 result-2.json | `9b1b314ebf62954d51d6bf0db187fea7a63cb264028e9f905ff9048a84be9c3c` |

## 小批次与轮换

| 版本与轮换 | 面板 | 题 / 历史 | 完整标注消息 | 证据齐全 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 最佳名次 Quick | LoCoMo | 15 / 8 | 19 → 22 / 27 | 10 → 11 / 15 | 进出各 247 条 |
| 同上 | LongMemEval-S | 15 / 15 | 21 → 21 / 22 | 14 → 14 / 15 | 两侧均命中全部标注会话 |
| 最佳名次 L2 | LoCoMo | 5 / 3 | 4 → 4 / 5 | 3 → 3 / 4 | 1 题无法定位，与 Quick 重合 3 题 |
| 相邻发言 L2 | LoCoMo | 5 / 4 | 3 → 3 / 9 | 2 → 2 / 5 | 与最佳名次 L2、Quick 及 L3 的问题均不重合 |
| 最佳名次 L3 | LoCoMo | 5 / 4 | 5 → 5 / 5 | 5 → 5 / 5 | 与 Quick 问题不重合，历史重合 4 份 |
| 同上 | LongMemEval-S | 5 / 5 | 10 → 9 / 11 | 4 → 4 / 5 | 丢失 1 条，题级总数未变 |
| 相邻发言 L3 | LoCoMo | 5 / 4 | 5 → 5 / 5 | 5 → 5 / 5 | 更换 84 条引用 |
| 同上 | LongMemEval-S | 5 / 5 | 10 → 10 / 11 | 4 → 4 / 5 | 新增 31 条，移除 25 条 |

同一 L3 还包含 EventQA 的 5 题、4 份历史。最佳名次改变全部 5 题的选材，共替换 8 条。相邻发言侧选材及渲染均未变化。原生问题里本身可能出现参考字符串，不按字面命中推断真实证据。

离线并行两对话面板的 Quick 用时 31.258 + 32.137 秒。最佳名次 L3 三面板用时 329.421 + 42.965 秒，其中 LongMemEval-S 第一侧新编码 3,959 段。相邻发言 L3 用时 45.506 + 43.104 秒。两次 L2 离线分别为 14.879 + 15.134 和 15.650 + 14.996 秒。冷编码和服务器负载会影响耗时，不能把两次墙钟差归因于 SDK 加速。

### 原生答题

| 批次 | 面板 | 对照 / 推荐 / 实验 | 有效 / 尝试 | 推荐 → 实验改变回答数 | 对照 / 推荐 / 实验调用量 | 召回 p50 毫秒 |
| --- | --- | --- | ---: | ---: | --- | --- |
| 最佳名次 L2 | LoCoMo | 4 / 3 / 3 | 5 / 5 | 3 | 10 / 10 / 10 | 131.1 → 165.2 |
| 相邻发言 L2 | LoCoMo | 5 / 5 / 5 | 5 / 5 | 1 | 10 / 10 / 10 | 158.7 → 173.1 |
| 相邻发言 L3 | LoCoMo | 5 / 5 / 5 | 5 / 5 | 3 | 10 / 10 / 10 | 196.7 → 215.0 |
| 同上 | LongMemEval-S | 4 / 4 / 4 | 5 / 5 | 5 | 11 / 10 / 10 | 251.1 → 275.7 |
| 同上 | EventQA 全长 | 5 / 3 / 3 | 5 / 5 | 0 | 5 / 5 / 5 | 814.0 → 1,076.6 |

LoCoMo 对照为 cachly 已发布上下文重新答题，LongMemEval-S 为全文检索，EventQA 为原生 BM25。表中分数为每侧答对数。各行逐题判分都是 0 胜、0 负、5 平，组重抽差值区间退化为 [0, 0]，只能说明这批没有观察到判分变化。三批墙钟分别为 182.707 + 83.656、47.473 + 35.584、321.618 + 132.017 秒。复用已验证的对照分别省去 10、10、26 次请求。L3 的 15 题仅为三个面板的开发子集。两侧全部 50 次交付的选材、版本、区间与渲染通过离线对照，报告重新生成后逐字节一致。


## LongMemEval-S 完整开发池

120 题各自有完整历史。2 题没有可用的消息级标注。两次推荐组的交付摘要相同。相邻策略用 `082ffcf` 的保护配置，对话接入只有会话和序号，没有指定受保护角色。两种实验都各有一题未覆盖全部目标会话，未复制 LoCoMo 的消息收益。

| 实验 | 覆盖全部会话 / 120 | 完整消息 / 218 | 新增 / 丢失 | 证据齐全 / 118 | 补齐 / 不再齐全 | 引用进 / 出 | 召回 p50 / p95 毫秒 | 离线墙钟秒 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 最佳名次 | 120 → 119 | 211 → 209 | 1 / 3 | 112 → 111 | 1 / 2 | 1,426 / 1,098 | 194.3 / 335.7 → 178.1 / 241.1 | 1,895.786 + 114.305 |
| 相邻发言 | 120 → 119 | 211 → 210 | 0 / 1 | 112 → 112 | 0 / 0 | 471 / 528 | 178.7 / 258.5 → 181.5 / 255.4 | 116.252 + 113.311 |

按完整历史重抽的消息覆盖差及题级完整率差的描述性 95% 区间，最佳名次分别为 [−2.75, +0.88]、[−4.24, +1.69] 个百分点，相邻分别为 [−1.40, 0]、[0, 0]。最佳名次改变 120 题选材，相邻改变 118 题选材，两者都改变了 120 次渲染。LongMemEval-S 推荐组首次新编码 16,613 段，运行期间另有低优先级进程并行预热同批正文，后续三次均为热回放。热回放两侧合计仍超过 L1 的 120 秒目标。

## 工具轨迹与角色保护

按 [AgentMemoryBench 原始开发轨迹](pair-delivery.md)从第一步连续回放。每一步先核验推荐版的实际注入摘要，再接收当时已完成的可见记录。全程只比较两种 SDK 在同一份旧前史上的交付。三项各一条有状态序列，421 次请求中 416 次原生两侧都有有效判分，以下统计只用这 416 次。工具对要求调用及原生对应返回都完整交付，允许倒序。完整轨迹要求一次旧任务的所有来源都已交付。重复出现在不同请求中的引用分别计数。

- `08c49cb` 不限制被挤掉的角色。DB、OS、ALFWorld 分别有 92、72、2 次请求丢失原本入选的用户消息，累计少交付 491、436、2 条。多交付的用户消息不能抵消另一条精确版本的丢失。
- `082ffcf` 由宿主通过 `preserve_roles=["user"]` 保护用户消息。有受保护引用丢失时整批恢复原选择。逐步比较 421 次查询、原交付和有效性，全部一致。发生上述丢失时交付摘要都回到推荐版，其他步骤均与未保护版相同。三个面板的用户消息丢失均为 0。另用 LoCoMo 重新回放，120 题两侧的版本、区间、正文与未保护实验对应侧逐题相同，墙钟 64.828 + 62.477 秒。

| 序列 | 有效 / 尝试 | 至少一条完整轨迹的请求 | 完整轨迹总计 | 完整工具对 | 其中倒序 | 仅返回 | 仅调用 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DB | 148 / 151 | 45 → 64 → 51 | 197 → 237 → 224 | 1,169 → 1,484 → 1,298 | 425 → 502 → 437 | 1,953 → 1,470 → 1,787 | 2,779 → 3,297 → 2,803 |
| OS | 148 / 150 | 39 → 43 → 42 | 165 → 194 → 193 | 1,051 → 1,117 → 1,099 | 305 → 273 → 279 | 520 → 351 → 399 | 1,754 → 2,576 → 2,070 |
| ALFWorld | 120 / 120 | 3 → 3 → 3 | 6 → 6 → 6 | 107 → 179 → 178 | 107 → 173 → 172 | 3,374 → 3,264 → 3,265 | 11 → 15 → 14 |

各列依次是推荐版、未保护版、整批恢复版。整批恢复版相对推荐版，DB 有 7 次新带回至少一条完整轨迹、1 次不再带回，OS 为 3 和 0，ALFWorld 为 0 和 0。ALFWorld 的 178 个完整工具对里仍有 172 个倒序。需要保证请求在响应之前时，应单独验证显式关联与顺序策略。

| 面板 | 未保护，推荐 → 实验 p50 / p95 毫秒 | 整批恢复，推荐 → 实验 p50 / p95 毫秒 | 两轮墙钟秒 |
| --- | --- | --- | --- |
| DB | 228.2 / 472.8 → 256.4 / 545.3 | 229.1 / 387.0 → 245.8 / 403.4 | 93.198 / 83.464 |
| OS | 230.8 / 437.2 → 265.5 / 475.3 | 190.1 / 308.6 → 203.5 / 307.6 | 91.508 / 67.593 |
| ALFWorld | 573.1 / 1,171.9 → 674.3 / 1,257.3 | 439.9 / 802.8 → 474.6 / 784.0 | 193.961 / 135.392 |

## MemoryArena Travel 的完整计划回放

`aac6dba` 从原生的 40 份计划复核开发样本和判分，使用其中推荐版完成的 20 组计划逐人重建可见前史。18 个不同的起始行程，145 人。推荐版和相邻发言版使用相同的逐人问题、前史摘要及长度。只改变 2 次选材和渲染，另外 143 次均不变。两侧都交付了 365 条来源，其中 49 次包含全部前史，130 次包含初始计划，包含最新一步的请求由 113 降至 112 次。两侧各有 119 次未按原序交付，均无空请求。合计正文与格式字符 4,761,723 → 4,772,645。

召回 p50 / p95 为 132.9 / 264.1 → 120.8 / 267.5 毫秒，墙钟 842.345 秒，新编码及复用各 4,932 段。原始 v1 回执未记录每次 SDK 选材，以上是当前两组 SDK 在原计划上的新回放。与工具回放一样，均没有新增动作、问答或判分调用，不能用旧计划的成功率给新插件计分。


## 固定原候选位置，减少整批回退

`0c2252a` 只改动角色保护发生冲突时的行为。如果原本入选的用户消息被相邻候选挤掉，将这些受保护引用放回原候选队列的位置，其余空位按相邻优先级填充。复用原组装器检查位置费用及层限额。仍有必需引用丢失才整批回退。没有排序变化时只调用一次委托。

**保持同一工具回放环境。** `pinned-matched-XKHFWGGV` 使用与前两轮相同的 E5 依赖和缓存指纹。逐条核对 421 次查询、原始 SDK 交付摘要、有效性及原轨迹统计，均相同。三套工具轨迹均未丢失原来入选的用户引用。未触发保护的步骤与最初未保护版逐条一致。以下仍只统计 416 个原生有效步骤。

| 面板 | 至少带回一条完整轨迹的请求 | 完整工具对 | 其中倒序 | 仅返回 | 仅调用 | 工具对增加 / 减少的请求 | p50 / p95 毫秒，推荐 → 固定位置 | 墙钟秒 |
| --- | --- | --- | --- | --- | --- | --- | --- | ---: |
| DB | 51 → 57 | 1,298 → 1,381 | 437 → 455 | 1,787 → 1,576 | 2,803 → 3,015 | 44 / 10 | 178.2 / 309.4 → 196.9 / 342.1 | 67.623 |
| OS | 42 → 42 | 1,099 → 1,111 | 279 → 270 | 399 → 342 | 2,070 → 2,301 | 13 / 7 | 176.5 / 325.0 → 193.8 / 364.5 | 66.151 |
| ALFWorld | 3 → 3 | 178 → 179 | 172 → 173 | 3,265 → 3,262 | 14 → 16 | 1 / 0 | 397.9 / 780.7 → 434.4 / 785.6 | 127.358 |

除延迟外，表中比较的是整批恢复与固定位置。DB 的 6 次新增覆盖没有抵消项，但增加了 212 个孤立调用。三份回执按 alfworld、db、os 顺序拼接的 SHA-256 为 `dddeade93e5dab5d579d82af528fc3054ce92c3019088cf3c38049fd56d6b6d9`。原始 SDK 装配指纹与整批恢复相同，须同时绑定代码版本。新完整实验配置名为 `experimental/neighbor-pin-user`，配置 SHA-256 为 `39338f1879a349e52828d8c91b6cd3320d02ae8a6a65d16ed1012d6ef69dc535`。

另保留一次加载其他 E5 依赖的回放 `pinned-neighbor-7TRpOlgS`，缓存指纹不同。对照与实验的全部 421 次交付分别与同环境复跑一致。该轮计时不用于版本比较。LoCoMo 对话回放 `neighbor-locomo-Q9co7zFj` 两侧分别用时 41.809、45.500 秒，逐题交付与旧实验一致。比较文件在 `offline-compare-KXXdUguF`，SHA-256 为 `14c4b29fbb3b30fd3b38ba72d09b4e0cac1aab634c8cd1f41572351fe795ccfd`。

### 三组原生连续任务

`90349e8` 接通 SDK 实验与三套原生执行入口。每个面板从空状态运行一条完整的五题前缀，原生 SkillNudge 对照逐条复用。对照模型、官方任务、工具、原生判分与预算不变。DB 为 L2，另两项是 Quick 的两个连续面板。每项 5/5 有效，推荐版与实验逐题都是 0 胜 0 负 5 平。每项只有一条有状态序列，无法估计独立组区间。

| 面板 | SkillNudge / 推荐 / 固定位置成功数 | 模型调用，SkillNudge / 推荐 / 固定位置 | 推荐 → 固定位置 p50 / p95 毫秒 | 面板秒 |
| --- | --- | --- | --- | --- |
| DB | 4 / 4 / 4 | 21 / 18 / 18 | 49.0 / 118.9 → 46.8 / 53.6 | 227.421 + 63.100 |
| OS | 4 / 4 / 4 | 21 / 24 / 18 | 55.0 / 59.4 → 59.1 / 66.8 | 174.290 + 38.167 |
| ALFWorld | 1 / 2 / 2 | 88 / 89 / 87 | 115.9 / 123.3 → 94.6 / 135.2 | 245.638 + 101.338 |

DB 两轮墙钟 227.425 + 63.102 秒，OS 与 ALFWorld 并行墙钟 245.651 + 101.346 秒。复用合计节省 130 次 SkillNudge 请求。三项均从第二题起前史不同，后续四次注入均改变。ALFWorld 第二题的前史差异仅是调用 ID，第三题起另有差异。跨轮成绩包括前序行为的影响。

在 14 用上述 `90349e8` 检出与独立的新目录复现。参数数组替换为 `args=(--tier quick --panels os alfworld --rotation 2026-W51-pinned-check --jobs 2)` 时复现另外两项。密钥仅在进程启动时提供。两个版本都通过原始提交的 `screen_report.py` 复算后再比较。最后两行只做固定前史回放，使用 `c64d67e` 里的独立复核脚本。对 OS 和 ALFWorld 分别传对应面板名。

```bash
args=(--tier l2-5 --panels db --rotation 2026-W51-pinned --jobs 1)
"$V" benchmarks/evaluate.py "${args[@]}" --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-plugin neighbor.compose --reuse-from "$D/base" --output "$D/neighbor"
A="$B/checkouts/evolution-c64d67e923/benchmarks/replay_pair_histories.py"
PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps" \
  "$B/dbbench-venv/bin/python" -P "$A" db "$D/base" "$D/neighbor" --output "$D/db-history.json"
```

ALFWorld 的固定前史复核改用 `$B/venv/bin/python`，从上述 PYTHONPATH 去掉 `:$B/product-e5-deps`。原生回执目录分别为 `pinned-db-lu9zpHqu` 和 `pinned-os-alf-HvvJpMxB`。

独立复核先在原提交重建两侧 `screen_report.py` 的报告，逐字节一致。再用 `compare_screens.py` 复算配对，所有字段一致。每份历史分别送入推荐版及实验版，共核验 30 次原始注入。下表中的每个箭头都在同一份实际发生的前史上比较，变化只用于解释交付。

| 固定的历史 | 仅顺序改变 / 选材改变 | 完整工具对，推荐 → 固定位置 | 其中倒序 | 回放秒 |
| --- | --- | --- | --- | ---: |
| DB 推荐 | 4 / 0 | 27 → 27 | 6 → 8 | 10.090 |
| DB 实验 | 4 / 0 | 27 → 27 | 9 → 8 | 9.964 |
| OS 推荐 | 4 / 0 | 35 → 35 | 17 → 19 | 11.700 |
| OS 实验 | 3 / 0 | 26 → 26 | 13 → 10 | 10.065 |
| ALFWorld 推荐 | 3 / 1 | 93 → 108 | 92 → 106 | 26.372 |
| ALFWorld 实验 | 3 / 1 | 97 → 107 | 97 → 103 | 26.357 |

`pinned-audit-kH5eKYwS` 和 `pinned-audit-lm8sWTp0` 内按 base-report、neighbor-report、paired 三份 JSON 顺序拼接的 SHA-256 分别为 `5af7f349dddb6eae06fdafd09e6e38d4954534d36df2401b8e7befe33833b4c6`、`6ebcd2cb949f7b53feb9e7032bc5b51574d938b153a92d36de791cbc7323ac53`。固定前史 `db.json`、`os.json`、`alfworld.json` 依次为 `8c83b1937b95159e70ac7351e734a805017e499b6e24c69673a24ec802aec262`、`1946b4a2aece79add1e1ba9f330f9e3da51b58b316bffa5f9ad957c03ee7e190`、`ff36ea157332d3b397750b906d17eb37b543cd149db4c6f8a79e160d389b626f`。

## 相邻发言的查询词互补条件

`391ea72` 给 `neighbor.compose` 增加可选的 `require_complementary_terms`。只在两条已获准的相邻发言来自不同发言人、且双方分别命中对方未覆盖的查询词时，才使用更靠前一条的名次调整选材。比较中沿用相同的角色保护、候选池、字符与条数预算。普通相邻臂和互补臂的归一化配置只差这个开关和用于记录实验的配置名称。

动机来自两套冻结产品开发回执的错题复核。LoCoMo 13 道错题中，5 道存在未交付标注消息但交付了其直接邻居的情况，其中 2 道存在词项互补。LongMemEval-S 的 11 道错题中仅 1 道存在这种直接邻居，且不满足互补条件。此处在原生答题和判分结束后还原交付摘要，仅定位可能的证据缺口。错题与标注未用于 SDK 策略或本轮抽样。

在 14 服务器离线配对 LoCoMo 与 LongMemEval-S 的完整开发池，各 120 道已用问题。每臂按相同完整历史重新检索，正文向量全部命中同批次缓存。表中耗时为面板墙钟，召回延迟按该臂 120 次请求计算。

| 面板 | 配置 | 完整标注消息 | 完整覆盖的题 | 召回 p50 / p95 毫秒 | 墙钟秒 |
| --- | --- | ---: | ---: | ---: | ---: |
| LoCoMo | 推荐 | 142/178 | 93/119 | 159.4 / 277.9 | 61.022 |
| LoCoMo | 普通相邻 | 150/178 | 99/119 | 177.7 / 250.8 | 63.263 |
| LoCoMo | 词项互补 | 144/178 | 94/119 | 180.2 / 292.0 | 57.098 |
| LongMemEval-S | 推荐 | 211/218 | 112/118 | 188.4 / 275.0 | 196.176 |
| LongMemEval-S | 普通相邻 | 210/218 | 112/118 | 234.2 / 343.8 | 140.937 |
| LongMemEval-S | 词项互补 | 210/218 | 112/118 | 263.4 / 364.5 | 144.392 |

LoCoMo 有 1 题的标注未能定位，共 8 份完整历史。直接对比普通相邻，互补条件使 5 题从完整覆盖转为不完整，没有反向变化。按完整历史重抽的题级差值描述性 95% 区间为 [−9.01, −0.76] 个百分点。LongMemEval-S 有 2 题没有消息级标注，其余 118 份历史中，两种相邻策略逐题命中的标注消息完全相同，但 112 次渲染、82 次选材发生变化。独立性受历史间的会话重用限制。

互补开关继续作为可选能力。本轮没有答题或裁判调用，只能比较交付。相对普通相邻没有值得扩大的跨任务信号，因此本轮不增加原生答题对，也不晋升任何相邻配置。

14 上的原始对照目录为 `$B/receipts/dialogue-complementary-neighbors-Vb8QA5KN`。在 `391ea72` 的 GitLab 检出中沿用[下节环境](#在-14-重放)，各臂使用 `--tier dev-pool --rotation 2026-W51-complementary-neighbors --panels locomo longmemeval-s --jobs 2 --evidence-only`。从推荐装配开始，另两臂分别追加 `--evidence-plugin neighbor.compose`、`--evidence-plugin neighbor.compose:complementary-terms`。新运行使用独立目录。复核原件时依次用 `compare_screens.py` 比较推荐与两种相邻臂，并用目录中的脚本直接核验两种相邻臂的配置、题目、原历史和版本交付。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/dialogue-complementary-neighbors-Vb8QA5KN"
PYTHONPATH=src:benchmarks "$B/venv/bin/python" -P "$D/compare-neighbors.py" "$B" "$D" \
  | cmp - "$D/neighbor-to-complementary.json"
```

| 原件 | SHA-256 |
| --- | --- |
| `dialogue-neighbor-gap-fowxhUwM/complement.py` | `9503f95d596e21a886af29ea46d5aa4fa2288ca605a6afcbb0efe139820fb183` |
| `dialogue-neighbor-gap-fowxhUwM/complement.json` | `dc03c3d0371609e7a4647d6d6e1aceb3c03131005cf3dc618d1f32ab3a652ad0` |
| `recommended-to-neighbor.json` | `cc453fd4bed5f437b6e4f57778d0e306819ad0fa20dfe70d6d6c72369d944d1e` |
| `recommended-to-complementary.json` | `b0e397364ad1b4bca6bcd643cde65fc2d99773ed7f646300755b506c312a5c02` |
| `compare-neighbors.py` | `06ea2bc621f8918063b0e11692486dbf6471df2d9bea081650696ddb06a55765` |
| `neighbor-to-complementary.json` | `259f8ecc59a3911a47a7dc9e08c42bf76b75e4ddde4d93f04fb7ee2e562f1cf3` |
| `tests.log` | `daf339ae6bfbb46cd8acb50cea50dbabf29dcc108c75837a6408311e8344f480` |

同一检出在 14 通过 186 项 SDK 测试、37 项评估契约测试及 Ruff、mypy。另执行 `examples/host_view.py` 和 `examples/optional_plugins.py`，核验目录融合、动态说明页、单项目读取范围、跨项目读取拒绝、白名单收窄和可选形成装配。

## 会话递补的离线对照

在 14 用 `348e5c6` 的统一推荐版，按产品开发回执选取 LoCoMo 和 LongMemEval-S 各 120 题。两侧使用相同的完整历史、全文检索、向量检索、初排、48,000 字符预算和 160 条上限。候选侧在预算分配时让同一会话前四条候选先参与选材，其余留到下一轮。选完后恢复原相关性顺序。分组只读取本次可见来源的空间、连接和会话定位信息。标注仅在交付结束后用于复核。

| 开发面板 | 历史数 | 完整交付的标注消息，由基线到候选 | 完整交付所有可定位标注的问题 | 覆盖增加 / 减少 / 相同 |
| --- | ---: | ---: | ---: | ---: |
| LoCoMo | 8 | 144/180 → 143/180 | 94/120 → 93/120 | 4 / 5 / 111 |
| LongMemEval-S | 120 | 211/218 → 191/218 | 112/118 → 98/118 | 0 / 18 / 102 |

240 条基线交付与原生归档完全一致，另从原始历史复核了两臂合计 480 份上下文、引用和预算。LoCoMo 有 1 个官方标注无法定位，该题保留在配对清单，可定位的标注计入分母。LongMemEval-S 有 2 题没有消息级标注，仍保留在交付对照中。LoCoMo 用时 63.160 秒，LongMemEval-S 用时 264.170 秒，分别复用 4,845 和 119,322 段向量。

LongMemEval-S 的交付会话数中位数从 17 升到 20，字符数中位数几乎相同。丢失的 20 条标注消息都来自候选仍有交付的会话，且在基线中，同一会话都有至少四条其他消息排在前面。这个固定规则扩大了会话覆盖，代价是漏掉会话内的后续关键消息。该方案止于离线筛选，未调用答题或裁判服务，也未加入 SDK 推荐装配。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/dialogue-session-allocation-w68MQlSM"
cd "$R/checkout"
export PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps"
"$B/omni-venv/bin/python" -P "$R/verify.py" "$B" "$R" locomo | cmp - "$R/locomo-verified.json"
"$B/omni-venv/bin/python" -P "$R/verify.py" "$B" "$R" longmemeval-s | cmp - "$R/longmemeval-s-verified.json"
"$B/omni-venv/bin/python" -P "$R/longmem_losses.py" "$B" "$R" | cmp - "$R/longmem-losses.json"
```

| 14 上的回执文件 | SHA-256 |
| --- | --- |
| `locomo.json` | `43a7fdf94dad7a554b0ae5c3d2b234d27b6df28b7fd5917e2b9bb031a927331e` |
| `locomo-verified.json` | `bb0de810a9fb996cf19a894bf8e2deda0e8d66e7c98ef696aede8ac48fa484cf` |
| `longmemeval-s.json` | `9c5df62ff365cc1287372233049cc5a2085ad619216ce3ad509de568f38ce9e4` |
| `longmemeval-s-verified.json` | `22af1a25aa52763734fafbe93bbf1a73fde2c91f9c27852299440df1ebf29342` |
| `longmem-losses.json` | `2f8ebb8a23e8aff32991f0339667f38656ec080caa377705e760f2fab7ee0540` |

## 由直接回应回查用户原话

在 14 用 LongMemEval-S 的 120 道开发原件重建推荐版上下文，120/120 次实际交付摘要一致。基线漏掉的 7 条可定位标注消息均为用户发言。从同一原始会话的逐条消息位置核对，3 条的直接下一条助手回应已经交付。空消息留下的序号缺口不会当作相邻。这是标注后的机会审计，识别到配对也不能推断补齐会改善判分。

保留推荐版原选条目时，3 条用户原话的对应请求都有剩余条数，但完整消息加原生时间和角色格式均超出剩余字符预算。在引用和原文固定的试算中，把 UTC 时间的 `+00:00` 写成 `Z`，整分钟的时间省略零秒。两种表示的时间值一致。120 道题合计节省 41,456 字符，2 条原话的完整格式可以放入各自请求的余量。余量在请求之间不可借用。此处未变化实际选材或调用答题模型。

### 成组交付的实际回放

仍用 `348e5c6`、同一批历史和 48,000 字符、160 条限制。宿主只为同一会话中原始序号连续的用户发言和助手回应注册精确关联版本。两臂都收到相同的定位信息，候选侧仅启用现有的 `pair.compose`，同时保留原有独立证据和已完整选中的配对。LoCoMo 原件的发言者是人物姓名，未用这些名字推断请求和回应。

| 指标 | 推荐版 | 成组交付 |
| --- | ---: | ---: |
| 完整用户发言–助手回应对 | 1,092 | 2,564 |
| 其中相邻且请求在前 | 78 | 2,564 |
| 完整交付的标注消息 | 211/218 | 208/218 |
| 完整交付所有标注的题 | 112/118 | 111/118 |

120 道题全部改变选材，逐题标注覆盖 2 增、5 减、113 平。推荐版的 1,092 对最终全部保留。候选找回了 2 条原本只交付回应的用户原话，另漏掉 5 条原本完整交付的标注消息。墙钟 187.738 秒，复用 119,322 段向量，无生成或判分请求。独立脚本逐次核对 240 份上下文和精确来源，验证成组交付确实增多。由于标注覆盖下降，停止将这套组装配置推进到原生答题。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/dialogue-pair-opportunity-YqePBQfA"
P="$B/receipts/dialogue-explicit-pair-replay-LDefgS4B"
cd "$B/receipts/dialogue-session-allocation-w68MQlSM/checkout"
export PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps"
"$B/omni-venv/bin/python" -P "$R/budget.py" "$B" | cmp - "$R/pair-budget.json"
"$B/omni-venv/bin/python" -P "$R/compact_headroom.py" "$B" | cmp - "$R/compact-headroom.json"
"$B/omni-venv/bin/python" -P "$B/receipts/dialogue-session-allocation-w68MQlSM/verify.py" \
  "$B" "$P" longmemeval-s | cmp - "$P/longmemeval-s-verified.json"
"$B/omni-venv/bin/python" -P "$P/verify_pairs.py" "$B" "$P" | cmp - "$P/pairs-verified.json"
```

| 14 上的原件 | SHA-256 |
| --- | --- |
| `pair-budget.json` | `c038c83f96127a0d473a31c70487a23615d0b8ce5c1e528bcfc3acfaee6c0e65` |
| `compact-headroom.json` | `29e2af587bcbb7f01292f370c5fafbe1823267cdd9a8e44d21a3b037be937885` |
| `$P/longmemeval-s.json` | `85b5493dd59ba1dc46b1a08bab5883d236b133201e4b7db71733ad8b13ffb56f` |
| `$P/longmemeval-s-verified.json` | `83041ccad8800ee14cd1db81cc8767a5eb9cc09aad48833c4280be0bcc82d602` |
| `$P/pairs-verified.json` | `d5d06aeebf367e44638ac56350b933297210498d5d615246161847bbba95a3fc` |

### 简写时间与保留原有选材的补全对照

在同一版本、同一开发池上单独缩短时间格式，并按相同的排名和预算重新走 SDK 组装。120 道题均改变入选集合，合计新增 254 项、移出 219 项。完整标注消息由 **211/218 降到 210/218**，完整交付所有标注的题仍为 112/118。耗时 212.099 秒，独立解析核对了候选交付的 5,217 个时间戳，简写前后的时间值都相同。预算余量使不同长度的候选得以入选，简单重走组装仍会挤掉旧证据。

另做一个固定选材的离线对照。两臂先对推荐版归档中的相同正文使用同样的时间简写。试验侧仅在剩余预算可放下时，将缺失的完整用户发言插在已经选中的直接回应之前。补全顺序沿用已选回应的排名，完全依据原始会话和消息位置。120 道题共补入 243 条用户原话，原有引用、相对顺序和正文坐标全部保留。完整标注消息由 **211/218 增至 213/218**，完整交付所有标注的题由 **112/118 增至 114/118**。接入价值仍需用真实答题和其他历史检验。这两次离线回放不调用生成或裁判模型。

```bash
C="$B/receipts/dialogue-compact-timestamps-nBaLZPx8"
"$B/omni-venv/bin/python" -P "$C/verify_compact.py" "$B" "$C" | cmp - "$C/compact-verified.json"
"$B/omni-venv/bin/python" -P "$C/retained_completion.py" "$B" | cmp - "$C/retained-completion.json"
```

| 14 上 `$C` 中的原件 | SHA-256 |
| --- | --- |
| `longmemeval-s.json` | `f122b50299b76f1e94b919985eb50d0dea8139c4579e968f019002ead1a2fc89` |
| `compact-verified.json` | `17ecc48c5e4e7593a45358166aacd62a968a6e06bbd355c8034dfbd45702b4ee` |
| `retained-completion.json` | `a2e5668ac21c19a4d8ed385d76992f61e1be7bcc2017381e2a3cd610778dc2c6` |

### 通过 SDK 用交付余量补查

在 14 的 `3406b58` 上用同一批 120 题及完整可见历史重新索引和召回。两臂沿用原格式的计费来冻结初选，用压缩后的等价时间格式计量实际交付。候选臂只启用 [`delivery_expander`](../docs/guides/retrieval.md#保留现有交付用余量补查)，由 `source.request` 在剩余条数和字符内追加已选回应对应的用户原话。补入的内容放在交付末尾。依赖关系来自原始会话中相邻且角色明确的发言，标注只用于结束后的核对。

120/120 次原有交付的引用、相对次序和原文区间全部保留，新增引用集合也逐题匹配离线试算。共追加 243 条原话。完整标注消息由 211/218 增至 213/218，完整覆盖的题由 112/118 增至 114/118。实际交付字符的中位数由 47,660.5 增至 47,963。回放用时 194.022 秒，向量缓存复用 119,322 段，无生成或裁判服务调用。14 上的 207 项 SDK 测试、37 项评估契约以及 Ruff、mypy 通过。

```bash
S="$B/receipts/delivery-expansion-3406b58-1wZBD2Fl"
cd "$S/checkout"
PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps" \
  "$B/omni-venv/bin/python" -P "$S/verify_delivery.py" "$B" "$S" | cmp - "$S/delivery-verified.json"
```

| 14 上 `$S` 中的原件 | SHA-256 |
| --- | --- |
| `replay.py` | `69d4abde628af0293e5e38190d235ca1963f3c55e871c76dd9d3b076b8335749` |
| `longmemeval-s.json` | `8b83f93a8690cd691788a9423fdc59711a91547c29859199a43b0fe8427cec1b` |
| `delivery-verified.json` | `825bd36e19bcdee6d4a4fe8acf101eaffc0ea9da372f63a6e632117eeb28820f` |
| `native-panel.json` | `a54bd9d9d995004bfbb16f16fcf00777e1d6b0e872e83f1998aad0f531476c38` |

按固定轮换 `2026-W51-delivery-expansion` 冻结五道开发题。抽样只使用已有开发池、历史长度、题目长度和任务分层。两臂使用同一份实际交付格式和原生问答、判分配置。**5/5 对共同有效，两臂都是 4/5，5 对判分持平。** 11 次答题请求含一次重试，裁判请求 10 次，墙钟 361.135 秒。首次进程载入了旅行环境的依赖，在调用模型之前退出。使用官方对话评估环境重启后完成全部配对。离线复算按原生问答函数核对 10 份答题交换和对应判分。原件 `$S/native.json` 与 `$S/native-verified.json` 的 SHA-256 分别为 `2ea84d6b46d3f1c55d044edb69b5122ab809089d5a462ef83842ecbe19f1fee8` 和 `9cb5182966512f594215f15bf7a3d67ec55cc8870063b83687220ca481042d0a`。

```bash
cd "$S/checkout"
PYTHONPATH=src:benchmarks "$B/omni-venv/bin/python" -P "$S/native.py" "$B" "$S" verify \
  | cmp - "$S/native-verified.json"
```

另以 SDK 推荐装配运行 LoCoMo 与 LongMemEval-S 的固定 L3 回归。两项各 5 题，10/10 条交付的推荐配置、引用、区间、选材和上下文摘要均与此前原件相同。回执 `$S/product-l3-verified.json` 的 SHA-256 为 `2f73c68ea7c5a8aa25b380586fa7218772b4bb6060bbea0270a546d73ed909b1`。

同一 SDK 还重放了 AgentMemoryBench DB 的 151 次原生开发轨迹，保留 148 次共同有效记录。两臂的 148 次实际交付摘要逐项相同，均交付了 1,169 个完整工具对，补查没有改变选材。127 次请求有只有工具结果的旧记录，其中 113 次同时留有条数和字符余量，最大字符余量为 89。回放复用了原生输入和历史，没有执行数据库操作或重新判分，耗时 98.266 秒。在这批轨迹的原预算和来源约束下，补查未追加完整请求。14 上 `db-delivery-expansion-3406b58-xy3ykit1/db.json` 的 SHA-256 为 `6ffb149196fb9f7d1c18581abe0c778648f2770f88760043280292babf4ffd9b`。

## 在 14 重放

在对应提交的干净检出中执行下列命令。表中给的是 `~/best-memory-eval/receipts` 下的原始目录名。每次新运行都另建目录，不能向原件补写数据。当前分支上的保护语义已更新，复算旧版本需使用表中的提交。工具实验里的 `sdk_sha256` 只绑定 SDK 装配，和含模型及实验名称的 `config_sha256` 分开记录。

| 提交 | 实验 | 批次与面板 | 原件 |
| --- | --- | --- | --- |
| `4cb9db2` | best_rank.fusion | Quick 两对话、L2 LoCoMo、L3 两对话及 EventQA | `rank-quick-9lLDrD4n`、`rank-l2-5-c7BzhYoN`、`rank-l3-AzDw4015` |
| `4f2333f` | best_rank.fusion | dev-pool 两对话各单独运行 | `rank-locomo-7MicS9nw`、`rank-longmemeval-s-VCKpTGKO` |
| `bd90908` | neighbor.compose | L2、L3、dev-pool LoCoMo | `neighbor-l2-5-b0EwBkvd`、`neighbor-l3-oITSSrxH`、`neighbor-locomo-zYGxSGiq` |
| `08c49cb` | neighbor.compose | 三条连续工具历史 | `replay-neighbor.compose-ns0V8g9I` |
| `aac6dba` | neighbor.compose | 旅行回放 | `travel-neighbor-SbD7BfIN` |
| `082ffcf` | neighbor.compose 整批恢复 | 三条工具历史、LoCoMo、LongMemEval-S | `replay-neighbor.compose-ELpjsTLJ`、`neighbor-locomo-dHCH4ThS`、`neighbor-longmemeval-s-8pgiDx9a` |

```bash
set -eu
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
D=$(mktemp -d "$B/receipts/repeat-XXXXXXXX")
args=(--tier dev-pool --rotation 2026-W51-rank-pool --panels locomo --jobs 2)
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-only --output "$D/base"
"$V" benchmarks/evaluate.py "${args[@]}" --evidence-only --evidence-plugin neighbor.compose --output "$D/neighbor"
"$V" benchmarks/compare_screens.py "$D/base" "$D/neighbor" --evidence-only --panels locomo
```

当时的 `bd90908` 尚无离线比较入口，最后一句在 `1716f57` 检出执行。复现最佳名次改为 `best_rank.fusion` 和目录名 `rank`。Quick、L2、L3 依次改为 `quick`、`l2-5`、`l3`，轮换值依次为 `2026-W51-budget`、`2026-W51-rank-answer` 或 `2026-W51-neighbor-answer`、`2026-W51-rank-regression`。L3 的 `--panels locomo longmemeval-s eventqa-full` 保持一致，离线消息比较只指定两个对话面板。在线命令使用相同参数和新目录，移除两侧的 `--evidence-only`，按[在线入口](evaluation-tiers.md#在-14-运行)单独注入端点和密钥，插件侧额外传 `--reuse-from "$D/base"`。用 `screen_report.py --run-dir "$D/base" --output "$D/base-report.json"` 和同一命令复查实验侧，使用 `compare_screens.py` 核对 `paired.json`。

```bash
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/product-e5-deps"
for task in db:151 os:150 alfworld:120; do
  panel=${task%:*}
  "$V" benchmarks/replay_pairs.py "$panel" --count "${task#*:}" \
    --evidence-plugin neighbor.compose --output "$D/$panel.json"
done
PYTHONPATH="src:benchmarks:$B/arena-deps:$B/product-e5-deps" \
  "$B/omni-venv/bin/python" benchmarks/replay_travel_evidence.py \
  --evidence-plugin neighbor.compose --output "$D/travel.json"
```

### 摘要与复核

- 推荐版、最佳名次、相邻发言、整批恢复的配置 SHA-256 依次为 `ccc35d9719b23c4f911eba4dac0d3cdebc42dd1931f08d784a2941b5311f63d4`、`5d0e33a99e478425f6024efe0529778e1b2b2666ef418442357869e4617d56e7`、`5dc9eacb2b50b02d44f1ad988d555c133c65c5ffb5bc562bcd4069a2a2bcc053`、`6525329fed7b00a2b9a58e834dc414527f0e6a758dcaf1bf75af033d23a72b46`。
- 首七组逐题离线比较在 `offline-compare-UqqhMVQd`，按文件名拼接 JSON 的 SHA-256 为 `11ce58c68054fd8382e1695ac0420dbb69913b5a41f1daeb9a98d6fb3561ffd1`。LongMemEval-S 两个 dev-pool 的比较在 `offline-compare-SZdA8DKY` 和 `offline-compare-GRUE8VLv`，依次为 `b02d99387484d761b200272a3b0b26100ebc518c051ea809119cea5e0a5e6118`、`6ff9b6f69c89c2e76f3ca6d65efca7555da323d6168ee1b7a9657b87133a3df1`。LoCoMo 整批恢复在 `offline-compare-tvILbR4W`，为 `b94c7807d64047b666500c81d110e7fdf25f70f71f6b88f8d0e5017805d6f4aa`。
- 两批最佳名次排名复核在 `rank-audit-GPppXT0F` 和 `rank-audit-pool-jOeqqf7p`，依次为 `206c21ffa7378e4cb1d73f4177c8704629e31c2155383a55e7983e6b540ea54d`、`220997281f9f65e243ef14ff244cb8fc76e3917ad79744c7192a7c8c6cae02f6`。
- 工具三份 JSON 按 alfworld、db、os 顺序拼接，未保护和整批恢复依次为 `37f5e0bf32ccc6cae1207f3e4c86b932f2e4b9c7f881b0198aaa4eda6da5a6ed`、`3d48594825a327e02986b7a5d0eecf121dfffb5589e3be057a05b9a78d9d524b`。旅行回放 `travel.json` 为 `d2cfe5e70e2a1bbebba49bd3d5d70221bacac609a801e9415ae1d7c131ecfad4`。
- 原生答题按 `cat base-report.json "$side-report.json" "$side/paired.json" | sha256sum` 核对。最佳名次 `l2-rank-CHoMWVri` 的 side 为 rank，值为 `4f045d7204faf159ab4259eacea6675544cdc4dc3a49b97ad5f9d554f46283df`。相邻 `l2-neighbor-5gxbCL4U` 和 `l3-neighbor-5D9EZfnD` 的 side 为 neighbor，值分别为 `2538e97b66fe5e7c23cbe664d8ffc2e47950219c5e823962b44b0b10976d1f7b`、`a5b38a686ebdab2fb7ed2c82e6313c6fea3674e7929d3c745f1cc116a3ddd6bc`。摘要绑定原始文件，重新运行会改变计时和摘要。
