# MemoryArena 模拟购物开发轮 v1

14 服务器完整跑完 90 组，540 个购买步骤共同有效。每组使用独立记忆，连续执行六次购买。步骤共享轨迹，独立组数为 90。按组计算的成功率只有 90 个观测，不能宣称已完成 100 个独立购物组。

| 方法 | 六步全部成功 | 成功步骤 | PS 全部 | PS 首步 | PS 第 2 至 6 步 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 官方 long_context | 0/90 | 123/540 | 0.26573 | 0.41852 | 0.23517 |
| BestMemory 混合召回 | 0/90 | 124/540 | 0.26451 | 0.57852 | 0.20170 |

按组内平均过程分比较，BestMemory 高 41 组，低 31 组，持平 18 组。PS 配对差 −0.00122。按组有放回抽样 10,000 次，差值的 95% 区间为 [−0.04724, 0.04468]（Python Random 种子 20261212，每次 choices 抽 90 组，排序后取第 250 和第 9750 个值）。没有证据支持升级默认策略。

| 开发类别 | 有效组 | long_context PS | BestMemory PS |
| --- | ---: | ---: | ---: |
| baking | 30 | 0.26139 | 0.25722 |
| electronics | 30 | 0.25523 | 0.25713 |
| home | 30 | 0.28056 | 0.27917 |

## 首步差异如何影响归因

原生轨迹首条是固定示例。跳过示例后，90 组的首次输入均相同，记忆为空，只有 9 组的首个实际动作一致。首步 PS 的优势发生在尚无历史可召回时。此后两侧读取各自的历史，先前动作也会改变后续输入。第 2 至 6 步的差距不能全归因于召回。保留原生独立执行的完整统计，未挑选动作一致的子集计分。

## 恢复和复核

首次完整执行有 89 组、534 步共同有效。第 66 组 BestMemory 的首个 episode 发生交互错误。原始 PS 依次为 0.26684 与 0.26326。复制原回执后用相同协议续跑，仅替换这一组的失败臂。已对比两份回执，其他 179 条组内轨迹未改动，失败臂完整保留在 previous_attempts。

按[冻结面板与原生运行说明](omni-protocol.md#memoryarena-模拟购物冻结面板)使用 `adcd83dffabf81026d9b216e614f7daf0674d993`，上游 `6cd9de14b71915e39ac742a20dc33785e14b6aab`。双方共用 qwen38_27b_junlian_tp4、官方动作与评估流程。留出使用 60 个类别隔离组，须单独报告。

审计版本 `c38d4dc7314cdecc39ba01b6fa90013519ccb798`。核对 1,267 份日志，连同先前失败尝试重新计算 1,086 个步骤奖励。原回执只记录属性划分，复核用原生评分函数重新计分，无法独立验证裁判当时的自然语言判断。

```bash
B="$HOME/best-memory-eval"
R="$B/receipts/memoryarena-shopping-dev-v1-retry"
PYTHONPATH="src:benchmarks:$B/arena-deps" "$B/omni-venv/bin/python" \
  benchmarks/audit_memoryarena_shopping.py --upstream "$B/upstream/MemoryArena" \
  --panel "$B/receipts/memoryarena-shopping-panels-v1/panel.json" \
  --assets "$B/assets/memoryarena-shopping-46120a5c" --receipt "$R.json" \
  --output "$R-opening-audit-new.json"
```

| receipts 下的文件 | SHA-256 |
| --- | --- |
| memoryarena-shopping-panels-v1/panel.json | `85d663237f1824640ad284400a17186a68da0ae3f1869dbf42820070e2c9cd35` |
| memoryarena-shopping-dev-v1.json | `c94cfeccbc145c8d39ad817356ea1794517eb5ce908b140a16353d66625cd0d4` |
| memoryarena-shopping-dev-v1-retry.json | `42ff1b1401699952abdd3e4d3ff4b4d16082f40570c5d6e945ff724fad69156f` |
| memoryarena-shopping-dev-v1-retry-opening-audit.json | `6106cbc118818552ddfd20fa92bbe2f0b048de4bbc3f57e58b892e84a6729bb0` |

## 公开参照与 ASIN 复算

14 核对了 [MemoryLake 的固定任务清单](https://github.com/memorylake-ai/memorylake-memoryarena-benchmark/blob/c666daba2e47e7b8a28f8bf004608ed7cdeb3a80/eval/queries/shopping_task_ids.tsv) 和[逐组得分](https://github.com/memorylake-ai/memorylake-memoryarena-benchmark/blob/c666daba2e47e7b8a28f8bf004608ed7cdeb3a80/eval/results/per_item_scores.md)。发布文件与固定提交的 Git blob 指纹一致。按商品类别和任务文件名匹配，公开的 150 组覆盖了本轮全部 90 个开发组。公开表统计每步购买 ASIN 与参考 ASIN 精确相等的次数。上文原生 PS 还计入属性、价格等部分得分，二者须分别报告。公开研究使用 `gpt-5-mini`，本轮使用 `qwen38_27b_junlian_tp4`。核对基于公开逐组得分，未取得完整的原始购物轨迹或同机运行 MemoryLake。[论文协议](https://arxiv.org/html/2608.13883#S3.SS3)

| 公开系统 | 发布全量 ASIN 匹配 | 发布全量六步均匹配 | 重合开发组 ASIN 匹配 | 重合开发组六步均匹配 |
| --- | ---: | ---: | ---: | ---: |
| MemoryLake | 266/900 | 0/150 | 137/540 | 0/90 |
| Mem0 | 219/900 | 0/150 | 112/540 | 0/90 |
| text-embedding | 267/900 | 0/150 | 135/540 | 0/90 |
| Long Context | 270/900 | 1/150 | 134/540 | 0/90 |

从本轮 180 份原生结果回读购买 ASIN，与冻结任务文件独立核验。BestMemory 精确匹配 122/540，官方长上下文 118/540，组级精确成功均为 0/90。按组比较为 34 胜、24 负、32 平，相差 +0.74 个百分点。以组为单位抽样 10,000 次得到 95% 区间 [−3.70, +5.19] 个百分点，沿用上文种子与分位计算。首步精确匹配为 50/90 对 36/90，后五步为 72/450 对 82/450。当前证据不足以将全程差值归因于记忆或晋升默认配置。两份实验虽有 90 组任务重合，模型和运行协议有差异，分数只用于对照研究口径。

同一口径复核另一轮[共享首步产品版](product-baseline.md#memoryarena-webshop-开发复核)的 180 份原生结果。推荐版和长上下文在首步均精确匹配 45/90，后五步为 78/450 对 86/450。六步为 123/540 对 131/540，按组 28 胜、31 负、31 平，整组精确成功均为 0/90。六步差为 −1.48 个百分点，以组重抽的 95% 区间为 [−5.19, +2.22] 个百分点。这轮的 ASIN 精确匹配方向与原生 PS 一致。共享首步协议按后五步计算有效配对门槛，90 组仍为开发样本。

14 上使用固定发布文件和原生回执复算，不启动购物环境或模型。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/memorylake-public-release-vpU3Nlsk"
P="$B/receipts/memoryarena-shopping-panels-v1/panel.json"
"$B/omni-venv/bin/python" -P "$D/check_shopping.py" "$D" "$P"
"$B/omni-venv/bin/python" -P "$D/regrade_native_exact.py" "$P" \
  "$B/receipts/memoryarena-shopping-dev-v1-retry.json"
"$B/omni-venv/bin/python" -P "$D/regrade_native_exact.py" "$P" \
  "$B/receipts/product-v1-shopping-dev.json"
```

| `D` 下的回执 | SHA-256 |
| --- | --- |
| `shopping-audit.json` | `f739e0df88b0bd6e0958577020f800a584cd3df65f7240fd869c5116c678fe82` |
| `native-shopping-exact.json` | `d667462fc5567901a3c15783677c00d8621cf7473a298478d31b56c8aaffd60c` |
| `product-v1-shopping-exact.json` | `98c6dae52287eeca47b291a4022d1d6ff2eeb3c2d9b6d12a4b9596db4b197d78` |

## 已完成购买的回执有没有进入后续上下文

14 从共享首步的 90 组产品轮核验原生日志指纹，再读取每个非共享步骤的第一次实际模型请求。查找该臂在此前步骤实际买过的商品 ASIN 是否出现在记忆正文。每个请求内按不同 ASIN 计数，跨请求可以重复。字面出现只能证明标识可见，不能确定模型知道它已被购买。

| 指标，后五步共 450 请求 | 长上下文 | 推荐版 |
| --- | ---: | ---: |
| 此前买过的 ASIN 出现在记忆中 | 1,314/1,314 | 1,156/1,309 |
| 此前买过商品且所有 ASIN 都可见的请求 | 446/446 | 326/446 |
| 上一步买过的 ASIN 仍可见 | 441/441 | 429/437 |
| 共同首件购买的 ASIN 可见 | 430/430 | 373/430 |

86 组在共同首步实际买到商品。后五步的 430 个请求中有 57 个仅长上下文提及同一个首件购买 ASIN。两臂的后续操作可以分叉，因此各自的历史购买统计使用各自分母。

随后检查真实环境消息。长上下文的 531/531 笔购买、推荐版的 526/526 笔购买，都能在当步最终环境消息中找到实际 ASIN。使用现有 `resolve_injections` 做离线回放，宿主从完成事件的可见环境消息中只拷贝购买回执行，记录原消息指纹和字符区间。每步调用前按会话规则仅注入此前已完成的回执，并检查其来源版本。判分字段、参考商品和未来步骤均不进入规则或正文。推荐版自身历史的 1,309 个累计标识均可精确回读，覆盖原正文缺失的 153 个标识。回执正文中位数为 105 字符，最大 180 字符，使用独立的 4,000 字符试验额度。未在相同总预算下重新运行召回或模型，因此尚不能据此计算对原生得分的影响。

三项核对分别用时 25.191、5.353、4.932 秒，无模型调用。下面三条命令均只读取已经核验的共享首步产品回执。使用同一脚本复算时，忽略运行时间字段。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/shopping-purchase-visibility-di8U0XDL"
cd "$B/receipts/reviewer-source-precheck-TohuTt17/after"
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1
for script in visibility terminal injection; do
  "$B/venv/bin/python" -P "$D/$script.py" "$B/receipts/product-v1-shopping-dev.json"
done
```

| `D` 下的回执 | SHA-256 |
| --- | --- |
| `visibility.json` | `4c95674ad7d929ed8145c34fa0ba2678a6e83915a925bd9fd8ad9641aa29d873` |
| `terminal.json` | `6e856c14404b23a5aad2ff692707adf12359926af79e032505e5a9028096a545` |
| `injection.json` | `b2672e4a20a3bd9e1959c8e0ca74b1b038e88250b63e28f733a8021e35e6cd1d` |

### 同预算的原生回执对照

原生入口用 `--memory-profile recommended --compare-receipts` 配对运行推荐版和会话回执候选。两侧使用同一 SDK 装配、首步动作、环境、回答模型和评分。候选根据已结束工具操作的可见观察，逐字提取交易回执行。宿主保留原消息摘要和字符坐标，将回执写到独立的会话存储，再用 `resolve_injections` 读取当前授权范围内的版本。原始来源仍按同样方式写入推荐版召回索引。回执预留字符数和条数先从原有的 48,000 字符和 160 条中扣除，再用余量执行原召回。环境观察中的其他终止诊断不参与回执提取。没有使用题面、目标商品或判分做路由。

`--smoke` 固定选择开发面板第一组。首步由原生环境逐轮复用同一个模型响应，后五步各侧独立执行。收据的实际交付、总记忆字符及完整渲染内容指纹写入回执。独立审计使用各臂自己的实际历史重放记忆和原生评分，检查回执交付与答题输入是否一致。该入口生成开发回执，不能并入统一产品榜。`074cd69` 的首次启动因 CLI 局部变量与配置函数重名，在模型调用前退出。`90a917f` 修复入口并将协议检查移到大文件校验之前，以同一模型、题单和策略在 14 重新启动。原始失败日志保存在 `shopping-receipt-native-pair-cIYVpacX/runner.log`。两边均未使用独立留出任务。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/shopping-receipt-native-retry-Cl3pCwvm"
bash "$D/run.sh"
```

`run.sh` 在该目录的冻结检出中执行原生双臂运行与独立复核。凭据从运行环境传入。需要独立复跑时复制脚本至新的回执目录，使用相同提交的检出。脚本的 SHA-256 为 `1b89c1fbe21e66b23a6d6f9b6b04108861156ee9857a65de4377564fc9b0e47b`。该检出在 14 通过 220 项 SDK 测试和 47 项评估契约测试。

运行同一候选适配器对首组 72 的已保存历史做离线预检。推荐版 6 次实际请求与历史原件逐字一致，候选首步与对照一致，后五步全部改变。候选在 48,000 字符和 160 条总限制内保留了 1、2、3、4、5 条当时已完成的回执。预留容量为 37、73、108、144、179 字符，记忆正文最高 47,452 字符。此轮用时 47.450 秒，未请求模型。原目录 `shopping-receipt-native-pair-cIYVpacX` 的 `replay_first_group.py` SHA-256 为 `a92ebbb4156396cb301c10f67fc0a85d4a224338392a017b716288313669d85e`，`historical-preflight.json` 为 `719ff1fc3f244b7989472015a03d79d017e672daa641d9607b90a2792cbd6e21`。修正入口另用 `check-entry.py` 复核实际命令能进入资产校验阶段，结果保存在重试目录的 `startup-proof.json`。

要扩大开发筛选，从 `run.sh` 的公共参数移除 `--smoke`，仅在原生运行命令末尾添加 `--screen-groups 20`，审计命令从回执自动恢复所选范围。使用含该选项的 Git 版本并写入新目录。该选项沿冻结开发面板的类别和原有顺序轮取完整组。20 组最多有 100 个非共享配对步骤，独立观测单位是 20 个任务组。开发筛选的回执不能作为产品成绩或留出运行的开发前置。

14 用原冻结题单验证，20 组覆盖电子产品 7 组、烘焙 7 组、家居 6 组，与预留类别没有重合。新命令通过入口预检，48 项评估契约测试通过。`$B/receipts/shopping-screen-contract-PS4crOhf/frozen-panel-proof.json` 的 SHA-256 为 `e8dfeb598c91c8bb3f3378cfb8ad980eb05b00084b3d1ec612a57288f036362a`。该回执只验证选题和门槛，不含模型输出。

14 已完成真实首组 72 的双臂结果和独立复核。覆盖 6 对共同有效步骤，其中共享首步和 5 对后续步骤。复核重新计算 12 个原生奖励、重放 12 份记忆请求，核对 14 份原生日志及 6 次共享首步动作。首步后两臂的环境历史分叉。

| 装配 | 六步 PS | 后五步 PS | 精确成功步骤 | 组级 SR |
| --- | ---: | ---: | ---: | ---: |
| 混合召回 | 19.44% | 23.33% | 1/6 | 0/1 |
| 混合召回加收据 | 2.78% | 3.33% | 0/6 | 0/1 |

后五步的过程分差为 −20.00 个百分点。单组结果保留为开发信号，收据继续按需试用。用 `6826c06` 启动已冻结的 20 组开发筛选，回执目录 `$B/receipts/shopping-native-screen20-LXA73iCK`。首组 `pair.json` 的 SHA-256 为 `6edf2535209fec33697b36711ea3e719761c8fcf151d2c26830e9e606d7438bc`，`audit.json` 为 `c4a43ecad425a2fef699fda37314ddf81ce4622e76f14292e6fad9d085cc88ad`。

### 二十组回执开发轮

14 全部完成 **20/20 个任务组、120 个共同有效步骤**。每组 6 步，20 个共享开场步骤保留在六步 PS 中，剩余 **100 个共同有效步骤**用于主要配对比较。独立审核在同一官方环境和商品资产下核验 280 份原生日志、232 次开场动作，重放 240 份记忆请求并复算 240 个原生奖励。两臂开场 PS 均为 45.00%。在线运行约 74 分钟，离线审核约 17 分钟。

| 指标 | 混合召回 | 混合召回加收据 | 差值 |
| --- | ---: | ---: | ---: |
| 开场后五步 PS | 16.78% | 24.85% | +8.07 pp |
| 六步 PS | 21.49% | 28.21% | +6.72 pp |
| 后五步 ASIN 精确匹配 | 11/100 | 21/100 | +10 pp |
| 组级 SR | 0/20 | 0/20 | 0 pp |

按任务组比较后五步 PS，10 组提升、3 组下降、7 组持平。以完整任务组为单位有放回重抽 10,000 次，差值的描述性 95% 区间为 **[+1.90, +14.23]** 个百分点。烘焙 7 组提高 7.14 个百分点，电子产品 7 组提高 2.57 个百分点，家居 6 组提高 15.56 个百分点。电子产品有 3 胜、3 负、1 平。候选在后五步 100 份答题上下文中均带回回执，共占用 10,622 个含分隔符的字符。结果支持在类目隔离的原生面板继续验证回执策略。整组成功率仍为零，本轮只覆盖开发类目，继续作为可选能力。

```bash
B="$HOME/best-memory-eval"
S="$B/receipts/shopping-native-screen20-LXA73iCK"
PYTHONPATH="$S/checkout/benchmarks:$S/checkout/src" \
  "$B/omni-venv/bin/python" -P "$S/paired_effect.py" "$S"
```

汇总脚本使用已完成的原生审核，线上复跑入口仍是同目录的 `run.sh`。保留原运行的 Git 检出和原件，使用新目录复跑。

| 原件 | SHA-256 |
| --- | --- |
| `pair.json` | `ca4fc79d7eb31a1ae7763dded2b47c652179a88a1302804190f1dd75cbcff4a3` |
| `audit.json` | `87a5ae7275a300a1589a6c0eeccb37d6674ee07b8c2b80094757be0b76c1162d` |
| `paired-group-effect.json` | `cc29a688608129b4d9e51eb39c6afd36b79c3ac0671a3e1f2f44ae760278d381` |

`eab4754` 让 SDK 的会话规则直接引用原始来源版本与字符区间。`e5b0f09` 在购物适配器复用该入口，写入保留原生工具返回，规则只保存版本与区间。授权、有效版本、使用限制和字符预算仍由 SDK 核验。旧回执使用当时冻结的检出复核。新适配器从同一原生互动离线重建全部 20 组的 **120/120** 份候选答题输入，逐字一致，另核对 116 次候选臂的开场动作。回放用时 376.045 秒，模型调用为零。50 项评估契约测试与 Ruff F 通过。

新版回放位于 `$B/receipts/shopping-source-rule-replay-5WiSCMxH`。`parity.json` 的 SHA-256 为 `66ec1e4686504d9c128fb1d9857277d9df14617b4adeec8edbde81fe16b9534f`。在该目录的检出中运行 `"$B/omni-venv/bin/python" -P "$R/replay.py" "$B" "$S" "$R"`，其中 `S` 是 20 组原件目录，`R` 是新版回放目录。

14 的全范围原生运行入口位于 `$B/receipts/shopping-source-rules-full-jVuyWMKv/run.sh`。冻结同一版 SDK，先跑 90 组开发类别，完成原生审计后，再使用已冻结的同一配置执行 60 组不同类别的公开复验。60 组历史此前参与过其他方法的公开试验，当前结果按类别隔离的公开复验报告。脚本 SHA-256 为 `c89476c48d8ddf4222e4d6e45416d8997d5645175e9b34f55a6a7bf6389f31a3`。

### 全部 90 个开发组的原生奖励复算

14 已校验 1,260 份原生日志，并按官方评分代码重算两臂的全部 1,080 个步骤奖励。属性判断使用每步保存的原生输出。90 个组首步输入和动作逐组一致，后续两侧从各自执行产生的历史继续。共同有效 90/90 组、540/540 步，其中开场后有 450 个共同有效步骤。

| 指标 | 混合召回 | 增加已完成操作回执 |
| --- | ---: | ---: |
| 六步组级成功 | 0/90 | 0/90 |
| 六步过程分 | 24.34% | 27.63% |
| 开场后五步过程分 | 20.10% | 24.04% |
| 开场后实际结账 ASIN 匹配 | 73/450 | 86/450 |

开场后过程分相差 **+3.94 个百分点**。按组为 38 胜、27 负、25 平，按组重抽的 95% 描述性区间为 [−0.44, +8.29] 个百分点。烘焙、电子、家居三类各有 30 个组，过程分差值分别为 −1.64、+4.64、+8.83 个百分点。结果支持继续验证回执策略，暂作为可选能力。完整 SDK 记忆与输入重放、60 组类别隔离复验分别结算。

14 的评分审计原件在 `$B/receipts/shopping-native-scores-dZeLY0nr`。审计器来自 `8e95205`，运行环境从原开发回执的冻结检出加载原生评分依赖。用同目录 `run.sh` 中的命令追加 `--native-scores-only`，能在无模型调用的情况下复算奖励及首步一致性；审计标有 `scope = "native_scores_only"`。完整 SDK 审计仍沿用原命令。两种模式的回执分别保留。

| 原件 | SHA-256 |
| --- | --- |
| `native-score-audit.json` | `eedcc646b8a6ec6a994b07b720af76470defa0cad6612c2500b3b228b6afbc34` |
| `native-score-effect.json` | `b3b991703d0630eb630007b99eb8b5e7cc682cd478c69e1daebc1b99250eed78` |
| `paired.py` | `dd97d68c5df62b81df2807253007d4757f92b7866efb0218b70f828ebb21c8b4` |

### 全部 90 个开发组的 SDK 回放

冻结的 `e5b0f09` 已独立重建两臂的 1,080 次记忆请求及 1,140 个开场动作检查，原生奖励与单独评分审计一致。回执候选臂 540 次记忆请求中有 447 次实际交付相关回执，共 47,282 个字符。按三类分组，开场后差值保持为烘焙 −1.64、电子 +4.64、家居 +8.83 个百分点。该比较验证了实际写入与召回路径。整组成功率仍均为 0/90，类别隔离的 60 组公开复验已由冻结脚本启动。

完整原件位于 `$B/receipts/shopping-source-rules-full-jVuyWMKv`。该目录的 `aggregate_dev.sh` 从原生回执和完整 SDK 审计复算分组差值，无需重新发起答题请求。按原运行 `run.sh` 中的冻结参数，`audit_memoryarena_shopping.py` 的完整模式用于重建动作与记忆。

| 原件 | SHA-256 |
| --- | --- |
| `dev.json` | `39dbca3bca865612a8600f13f8cd9a54a71521698a709ad54fab67766cc586f1` |
| `dev-audit.json` | `2a37955d4f073de48b1aa4225395c0e28e5a99752cfc1c4fe7ebf965a4934a8e` |
| `dev-paired-group-effect.json` | `7ab80b8185c2e88157fac462d8a03044a395f66c218ca72a7bf047c4c97ff5ed` |

### 类别隔离公开复验的前 20 组

14 在原 60 组原生运行中按冻结题序另存前 20 个完整任务组。美妆、食品杂货各 10 组，全部 20/20 组、120/120 个购买步骤共同有效。每组首步输入和动作相同，之后两侧各自积累真实交互历史。按原生日志核验 280 份原件，复算两臂全部 240 个奖励，未调用模型。以下比较在同一个 SDK 中切换操作回执策略。

| 指标 | 混合召回 | 增加已完成操作回执 |
| --- | ---: | ---: |
| 六步组级成功 | 0/20 | 0/20 |
| 六步过程分 | 34.58% | 36.40% |
| 开场后五步过程分 | 29.50% | 31.68% |
| 开场后共同有效步骤 | 100 | 100 |

开场后过程分相差 **+2.18 个百分点**，按组 7 胜、7 负、6 平，按 20 个任务组重抽的 95% 描述性区间为 [−4.82, +9.50] 个百分点。美妆为 +8.00 个百分点，食品杂货为 −3.63 个百分点。这个前缀有 100 个开场后配对步骤，仍只有 20 个任务组，并且此前已在其他公开实验接触。60 组复验继续运行。外部竞品及独立留出需要单独核对。

原件在 14 的 `$B/receipts/shopping-category-prefix20-live-2AC2qIzb`。对应的静态回执在原生运行目录内，便于用原文件路径和哈希验证原生日志。前缀复核只调用原版审计器的 native-scores-only 路径，保持题序、评分、资产指纹和冻结开发回执校验。本节未重建完整 SDK 注入。脚本 `audit-prefix.py`、静态回执和 `audit.json` 的 SHA-256 分别为 `ad3064f3a73fd14f4ceb8fc40c50cf02b7b549f9e01b93fa9ea9b44aad7922d5`、`0e2b4612c02450e61d14d26a91fb01406e5dfa59a44ed9cf62704002319f05fd`、`38133d61fb0de17b5a72a07d05c5dfe2736397646179805c0483917f288b0f6b`。

### 重复审计复用固定资产校验

在同一台机器上重复开发审计时，可为确认未变更的固定商品库传入 `--asset-verification-receipt "$D/verified-assets.json"`。首次运行逐文件核对内容，后续按清单、文件身份、大小及时间戳判断能否复用。快速原地覆写可能具有相同的文件状态，因此由正式入口逐文件重算内容摘要。独立复核应省略回执参数。

2026 年 12 月 17 日，在 14 上对原生购物的 88 个文件、共 12,471,970,359 字节实测。首次完整哈希耗时 **426.087 秒**，同进程立即复用的校验耗时 **0.013 秒**。两次返回相同的校验回执摘要。此计时只覆盖资产校验，端到端审计仍需加载商品目录并核对原生动作和奖励。

| 实测原件 | SHA-256 |
| --- | --- |
| `$B/receipts/shopping-real-asset-verification-Mhwe5fKO/measure.py` | `fb9a1e4b4cf7a67f0c3dc5bee3766bd0db8701d57be9731feb53c251578e2748` |
| `$B/receipts/shopping-real-asset-verification-Mhwe5fKO/measurements.json` | `ec3d2e7041ba263e1cc40be93e6d1909e199f2bfbc4c766959a5ac2851f21266` |
| `$B/receipts/shopping-real-asset-verification-Mhwe5fKO/verified-assets.json` | `28aa1769e18983f942c979b01e473035d6f7051489f65ba230b973c5caf7d1d4` |

报告的 `asset_verification.mode` 区分本次计算了完整内容哈希还是复用已有校验。官方动作日志、奖励、输入版本和 SDK 上下文复演仍按原审计路径执行。核验回执放在本次对应的评估工作目录，供同一台服务器上的重复复核。

14 上 `f3416c2` 通过 53 项评估契约测试及 Ruff E9/F。新增测试核对缓存命中、同大小内容变化且原修改时间被恢复时重新校验，以及指定到其他结果文件时保留原文件。真实资产清单包含 88 个文件、约 12.47 GB，完整哈希与复用耗时由 14 上的独立测量记录，奖励复算耗时单列。
