# ALFWorld 的 151 局封存场景复验

14 服务器在 AgentMemoryBench 的同一原生环境内完成 **151 道共同有效配对**。冻结的 BestMemory `trajectory-feedback` 完成 **145/151（96.03%）**，原生 SkillNudge 完成 **125/151（82.78%）**，相差 **13.25 个百分点**。按场景有放回重抽的 95% 描述性区间为 **[4.83, 22.83] 个百分点**。两侧独胜分别为 22 局、2 局。

## 冻结范围

- 从此前盘点中没有被声明或运行的场景里预先封存 9 个完整场景，取其中全部 151 局。两侧训练固定为同序的 120 个公开开发任务、74 个场景，与留出场景无交集。先完成训练的原生和记忆复核，再载入两侧冻结状态运行留出，留出期间两侧均未用其轨迹更新记忆。独立性限于已有评估台账及场景划分。[清单与派发协议](evaluation-tiers.md#alfworld-的新场景隔离清单)
- 两侧共用固定上游提交 `9dfda8de`、原生 ALFWorld 工具和环境、`qwen38_27b_junlian_tp4`、温度 0、每步最多 256 个生成 token。BestMemory 的运行提交为 `d59e59a`，最多交付 20 条证据、24,000 字符，示例上限为 3 条。SkillNudge 沿用上游配置和自己的选择器。对照测量的是在同一环境下两套冻结记忆方法的效果。[训练与复现命令](evaluation-tiers.md#运行-alfworld-的场景留出)

## 配对结果

| 先执行的一侧 | 有效局 | BestMemory 成功 | SkillNudge 成功 | 仅 BestMemory 成功 | 仅 SkillNudge 成功 |
| --- | ---: | ---: | ---: | ---: | ---: |
| BestMemory | 76 | 72 | 65 | 9 | 2 |
| SkillNudge | 75 | 73 | 60 | 13 | 0 |
| 合计 | 151 | 145 | 125 | 22 | 2 |

123 局两侧均成功、4 局均失败。逐局双侧精确 McNemar `p = 0.00003588`，同场景局可能相关，跨场景不确定性以按组重抽结果为主。九个场景中七个为正差，一个持平，一个为负差。最大单场景的净差为 8 局，来自场景 407。

| 原生场景 | 有效局 | BestMemory 成功 | SkillNudge 成功 |
| --- | ---: | ---: | ---: |
| 209 | 18 | 18 | 16 |
| 212 | 15 | 13 | 12 |
| 213 | 8 | 8 | 5 |
| 223 | 9 | 9 | 8 |
| 310 | 18 | 18 | 18 |
| 313 | 22 | 22 | 19 |
| 320 | 20 | 20 | 17 |
| 322 | 19 | 16 | 17 |
| 407 | 22 | 21 | 13 |

BestMemory 的 1,270 次答题请求、1,265 个实际助手动作，对照为 1,739 次请求、1,737 个动作。请求数包括工具交互期间的重试，SkillNudge 的选择器调用单计。单臂每局执行时间中位数分别为 6.89 和 9.09 秒，包含各自的记忆读取和模型服务等待。

## 原生与冻结记忆复核

`4644b56` 的原生复核重放了 302 条完整游戏轨迹，共 3,002 次助手动作。全部末态、原生状态、工具观察和判分与原件一致。已另核对保存的环境奖励与原生判分。所有 151 对均保留在分母中。

BestMemory 从训练原件重放 120 次形成响应，恢复 307 条可直接读回的技能。151 个留出首轮请求的交付摘要全部一致，每局交付 17 条技能和 3 条示例，累计涉及 64 条技能和 44 条示例。注入增量字符中位数为 13,211，最大 16,268。留出原件的形成响应数为零。BestMemory 此轮交付正文多于 SkillNudge，质量差值属于整套方法的比较。

SkillNudge 从训练快照恢复了四条原生技能。按运行日志记录的每局选择 ID 调用其原生注入过程，逐局复现 151 个首轮模型请求摘要，并确认复原后的技能库和待处理反馈窗口保持原训练快照。该复核没有重发选择器或答题请求。实际有 91 局选择一条技能、14 局选择两条、46 局选择三条。注入正文字符中位数为 7,035，最大 9,288。

本次复验支持冻结研究配置在 ALFWorld 的这九个场景上领先原生 SkillNudge。该配置和 [统一 SDK 产品基线](product-baseline.md) 分开记录。DBBench、常规 OS、其它 MemoryArena 面板和 OmniMemEval 仍各有自己的同环境及独立验收要求。

## 原件和复现

原件目录为 14 服务器的 `$B/receipts/alfworld-reserve-holdout-qJqk1hwp`。按[原生复核和两侧冻结配置](evaluation-tiers.md#运行-alfworld-的场景留出)可独立复跑。对照的首轮交付可进一步用同一 GitLab 检出和现有记录复算，无模型请求。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/alfworld-reserve-holdout-qJqk1hwp"
O="$B/receipts/alfworld-skillnudge-context-audit-KQau1KN7"
cd "$B/receipts/alfworld-reserve-runner-RYn1u9W1/checkout"
export PYTHONPATH="src:benchmarks:$B/dbbench-skillnudge-deps:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1
"$B/venv/bin/python" -P "$O/check.py" "$B" "$D" | cmp - "$O/check.json"
```

| 文件 | SHA-256 |
| --- | --- |
| 训练 `training.json` | `2a7afd9abcdaafa6e614d2380ce02673923146eaf55a70d3a5918c0179dc99b7` |
| 场景清单 `panel.json` | `8e79afe118efe8b38dbcc03099d769da3ea5658b25abd23a3754d269b9a6dedf` |
| `holdout.json` | `facec21a3d752cb64d56f1ae0624295d4ce864b032f937780effbeb7379e9963` |
| `holdout-native-audit.json` | `231e0f178f213237e050b720c225a0ea662093d74e26881656adb95ca81ec019` |
| `holdout-memory-audit.json` | `8ca4f80449936cce5b864efe9b7f7d59f0731ea7f8c7be35feeff3035b94482a` |
| 对照交付复核 `check.py` | `e75288edaa4086a9cbeac9ee0e16af06eef6023dba4e56229851bdd725266e6a` |
| 对照交付复核 `check.json` | `a3c85b084c787d39db54e3d8c378a50925291cb33ff0983d94cd22bd43fdd9d7` |

## 通用 SDK 的第二批场景

此前 151 局的场景已执行过，后续使用它们属于公开复验。14 上的暴露复核读取了 20,705 个候选文件，识别 43 份原生回执。历史声明覆盖 `train_valid` 的 271 局和 83 个场景。剩余 25 个场景共 546 局，在盘点范围内没有出现在已登记的任务清单。预先按固定种子取完整场景，登记 7 个场景、157 局。本次只核对题目身份和场景边界，尚未执行第二批的任务。

| 14 上的原件 | SHA-256 |
| --- | --- |
| `$B/receipts/alfworld-scene-exposure-refresh-oQBdeFCS/current-exposure.json` | `b1dfa1b854bf7befc9bd474c733d9124f31ce3a0f5b26dd4506a9569e0c7e78f` |
| `$B/receipts/configured-alfworld-reserve-A1QwaZN0/panel.json` | `9722cd4617a9b97b460a8883a2a4e674c9dd399d475aa7151c3323d6b553c3cc` |
| `$B/receipts/configured-alfworld-reserve-A1QwaZN0/preflight.json` | `9cac89553ef6fbd7e0da72934d04973349077d5092a697c2770e39c80618d5ff` |

复算登记清单可用 `prepare_alfworld_scene_panel.py --catalogue "$B/upstream/AgentMemoryBench/data/alfworld/train_valid.json" --inventory "$INVENTORY" --output "$OUT"`。输入是原始封存前的暴露原件。真正派发前还需核对随后产生的暴露记录，确认在候选、策略、命令和阈值锁定前没有使用目标场景。 原生 Worker 已枚举 3,150 个游戏并确认这 157 局均存在，和当前 120 局开发序列及上一批封存场景没有场景交集。预检执行游戏和调用模型次数均为零。

两项 120 局对照和五局同源去重筛选结束后，14 重新核对上一轮盘点之后更新的 3,949 份 JSON 文件，识别 16 份原生 ALFWorld 回执。回执声明和已执行任务均未与预留的 7 个场景、157 局相交。未启动留出，也未调用模型。扫描范围为本项目回执目录内在上一轮盘点后修改的文件。原件 `$B/receipts/alfworld-sealed-inventory-refresh-BYE3ORfc/preflight.json` 的 SHA-256 为 `f1028913de04fb608cb08373664e8dc865e472445cafaef66d39c81e11ee7a61`。复跑可在评估检出用 `$B/venv/bin/python -P "$D/preflight.py" "$B" "$OUT"`，其中 `D` 为原件目录、`OUT` 为新文件，环境沿用原生评估的 `PYTHONPATH`。脚本 SHA-256 为 `e33a89621514bfae2cc3c3222d217960d88192facf46b8f6cf353fdd0d56e213`。

可配置候选先在同一提交、模型及环境上运行完整的 120 局开发序列，按原生协议取得至少 100 对共同有效结果。留出启动时重建开发抽样、核对两臂顺序和场景交集，并从训练回执恢复实际 SDK 插件装配、形成响应及 SkillNudge 状态。留出只召回，禁止用留出轨迹继续形成。原生复核以及候选的 SDK 回放仍分别核对环境和实际注入。

### 原生 streamICL 对照

行动记录、抽象执行经验和成功示例的逐项禁用、增补和已验证结果见[执行记忆组件消融](execution-ablation.md)。

ALFWorld 的开发面板可通过 `--baseline stream_icl --stream-icl-model-dir "$MODEL_DIR"` 使用官方 streamICL。沿用上游的 FAISS 检索、最多四条示例和原生提示注入。适配器只替换本地编码器和独立轨迹文件路径。两边收到同一官方环境给出的终局奖励，streamICL 根据原配置只写入正奖励轨迹。未看到终局奖励时跳过记忆写入。

14 使用 [BGE Base EN v1.5](https://huggingface.co/BAAI/bge-base-en-v1.5/tree/a5beb1e3e68b9ab74eb54cfd186867f64f240e1a) 的固定快照和 `faiss-cpu==1.11.0`。本地模型只需要其 safetensors 权重、BERT 配置和 tokenizer 文件。回执记录源代码、配置、模型文件和 Python 依赖版本。相同游戏上的两臂使用同一动作模型、原生工具和评分，首轮实际增加的正文字符分别记账。BestMemory 的字符预算沿用运行参数，streamICL 保持原生的示例条数预算。比较时同时核对实际交付大小。当前任务 Session 保存可见对话与工具结果，未把模型的推理附加字段口径对齐到原论文。

使用下方已有的 worker 和 SDK 参数。设 `V="$B/omni-venv/bin/python"`，让 `PYTHONPATH` 包含安装了 FAISS 的独立依赖目录，`MODEL_DIR` 指向模型快照。14 的 `transformers==4.57.6` 需要 `huggingface-hub<1.0`，此次在独立目录提供 `huggingface-hub==0.36.0`，两份依赖均在回执中指纹化。将开发轮命令中的 `--baseline skill_nudge` 改为 `--baseline stream_icl --stream-icl-model-dir "$MODEL_DIR"`。在 `replay_alfworld.py` 命令中传入相同的 `--stream-icl-model-dir`。复核会重建两侧首轮注入、对照最终轨迹快照及原生动作评分。

论文的组合对照可选 `--baseline skill_nudge_stream_icl --stream-icl-model-dir "$MODEL_DIR"`。它启用官方 SkillNudge 的轨迹检索分支，限制技能为 3 条、示例为 2 条。冻结回执同时保存技能库、尚未整理的窗口及示例轨迹。组合中的技能选择与整理实时调用辅助模型。原生复核能验证工具动作、评分、模型资产和 BestMemory 的首轮交付。组合对照的技能选择输出当前仅保留首轮交付摘要，无法无模型重建。

14 的运行目录为 `$B/receipts/agentbench-streamicl-1HwMyQXj`。`4dc5e5f` 的 streamICL 对照运行 120 局开发面板，`45429fc` 的组合对照运行同面板前五局。候选共用 `examples.evaluation_candidate:execution_examples`。合成回放验证零和缺失奖励时不写入，重建 FAISS 后恢复相同的注入。合成回执 `synthetic-audit.json` 的 SHA-256 为 `aaf9aa7d3871a54d763cdea4e00070c8a24a8015a1d9d3acd55e6f68189a47fd`。

组合小样 5/5 局取得有效配对，BestMemory 与组合对照各成功 3 局、各发起 74 次动作生成。两边首轮新增正文的中位数分别为 37,116 和 4,256 字符。离线核对了双方 10 条原生轨迹、BestMemory 的 5 次首轮交付和 10 次形成响应。组合末态保存两条技能和三条示例，五局内的交付来自示例缓冲。该结果只作为开发预检。原件 `combined-l2.json` 的 SHA-256 为 `1190bc97adeec1fa47b344db56d79b78cd422d2a9036a0417cb460ad135b82d9`，复核 `combined-l2-audit.json` 为 `5f7321c5b9377c5d996e78cc76e59b85fc5f6929ffe7c78e84c1e0c3b0b6f779`。组合的完整 120 局开发对照已在 `baeb646` 派发，回执为 `combined-run.json`。

#### 两项强对照的完整开发结果

两次在 14 各自从空状态按相同顺序完成 **120/120 个共同有效配对**，覆盖同 74 个场景。使用相同原生任务、环境、评分、动作模型及生成设置。BestMemory 的 48,000 字符和 160 条预算两次一致。各对照保留原生注入规则。两轮分别使用 `4dc5e5f`、`baeb646` 检出，候选同一工厂，经验处理器 `lesson` 的实现及调用行为有变动。连续轨迹分别生成，BestMemory 两轮有 4 局的成功状态不同。

| 同环境对照 | BestMemory / 对照成功 | 胜 / 负 / 平 | 差值及按场景重抽的 95% 描述性区间 |
| --- | ---: | ---: | --- |
| streamICL | 94/120 对 91/120 | 10 / 7 / 103 | +2.50 pp，[−3.88, +8.73] pp |
| SkillNudge 加 streamICL | 94/120 对 97/120 | 5 / 8 / 107 | −2.50 pp，[−8.26, +3.42] pp |

原生审计覆盖两轮全部轨迹与得分，每轮重现 BestMemory 的 120 次实际注入和 240 份可用形成响应。独立 streamICL 的 120 次注入也全部重现。组合对照复核原生动作与评分，其辅助模型选择仍受前述摘要保留约束。两次的 BestMemory / 对照动作调用为 1,427 / 1,431 和 1,412 / 1,392。首轮新增正文字符中位数为约 47,962 / 24,535 和 47,959 / 15,146。BestMemory 形成调用为 240 和 241 次，含一次重试。长程任务仍按完整在线序列计算。157 局的新场景留出继续封存。

| 原件，相对于 `$B/receipts/agentbench-streamicl-1HwMyQXj` | SHA-256 |
| --- | --- |
| `standalone-run.json` | `20d4b132e45ee1636a4319011829b2de132e4a430429f6c1970ee05e19247a7e` |
| `standalone-run-audit.json` | `6b1d7a58490f519f1adcdc39b5b1f0cb9e8e3e4cb53e7eb5782f2689be646df4` |
| `combined-run.json` | `bd007f6738bcf55dea04e238c969c4b21efc7325eac6358ba3e00199b70233b7` |
| `combined-run-audit.json` | `9d54f2d0bd358b5b51abb5d1884fb3be632851a5ab7b3bddbe466e96b8fdfd5e` |

在公开组合对照的冻结检出中执行 `$B/venv/bin/python -P "$D/controls.py" "$R" "$B" "$OUT"` 重算，`D` 指向 `$B/receipts/alfworld-two-native-controls-5ZYh4MO5`，`R` 为上面表格的目录，`OUT` 为新文件。按 74 个场景有放回重抽 10,000 次。原汇总 `controls.json` 的 SHA-256 为 `e10a302bf0b9326bc247555434c473f56d12664ed659e24cd2dcb040988b9771`。

### 动作引用拒绝与断点恢复

原 SkillNudge 对照轮的 `6fd3ced` 在第 102 局写入阶段拒绝了整理模型的动作引用。原文件保留前 101 个共同有效回执，BestMemory 成功 70 局，SkillNudge 成功 75 局。第 102 局两侧原生评分和消息已写入 pending，整轮仍待完成。原始模型提案在异常前未写入回执，无法进一步区分具体引用错误。

`baeb646` 将同一轨迹的动作引用归一为去重的原始顺序，跳过缺少可用依据的提案并保留告警。14 的 SDK 回归验证了无效引用后轨迹仍在、后续执行可正常形成，以及归一后的正文、断言和原文引用一致。原基线的续跑另起 `$B/receipts/execution-examples-frozen-retry-5gOVv6xE`，沿用原提交、模型和题单，复制断点并保留原件及 SHA-256。此续跑不会将新 SDK 的结果混入原基线。

冻结续跑已写齐 120 个开发配对，覆盖 74 个场景。BestMemory 成功 83 局，原生 SkillNudge 成功 87 局，独胜分别为 8 和 12 局。两臂动作生成分别为 1,554 和 1,514 次，BestMemory 形成调用 242 次。差值为 −3.33 个百分点，按场景重抽的 95% 描述性区间为 [−11.02, 3.82] 个百分点。开发轮是同一连续学习序列，场景数用于描述覆盖。第二批 157 局留出仍保持封存。续跑原件 `train.json` 的 SHA-256 为 `22dac8a10b18fdfbde13053cc5ec1535897904a494fcb1c509708e2fedbc2962`，统计原件 `train-statistics.json` 为 `4ef3e4052b24a6c66203c715fa5598cc29ae1aef3859191f9ef37249fd227f9d`。14 已完成 120 对原生环境复核，重现 120 次 SDK 注入和 240 条保存的形成响应。复核 `train-audit.json` 的 SHA-256 为 `bf406025dfcd81b7a78c77cbf34acec1d991c3d479c00b629f4b11c0072f205b`。

下列是有成功示例的候选命令。执行第二阶段前，必须完成训练回执的原生和 SDK 复核。该命令示例随候选选择调整，复核阶段的工厂选项必须和实际运行一致。

```bash
B="$HOME/best-memory-eval"
V="$B/venv/bin/python"
D=$(mktemp -d "$B/receipts/alfworld-configured-pair-XXXXXXXX")
SCENES="$B/receipts/configured-alfworld-reserve-A1QwaZN0/panel.json"
export PYTHONPATH="src:benchmarks:$PWD:$B/dbbench-skillnudge-deps:$B/product-e5-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OMP_NUM_THREADS=1
worker=(--agentbench "$B/upstream/AgentMemoryBench"
        --worker-python "$B/assets/alfworld-native-python39/venv/bin/python"
        --worker-root "$B/assets/alfworld-native-python39/worker"
        --assets-manifest "$B/assets/alfworld-build-native-v2/assets-manifest.json")
assembly=(--embedding-dir "$B/models/multilingual-e5-small"
          --candidate-factory examples.evaluation_candidate:execution_examples)
recipe=(--split train_valid --seed alfworld-online-v1 --baseline skill_nudge
        --memory-profile configured --budget 48000 --limit 160
        --model qwen38_27b_junlian_tp4 --base-url "$MODEL_ENDPOINT")
frozen=(--training-receipt "$D/train.json" --scene-panel "$SCENES")

"$V" -P benchmarks/official_alfworld.py "${worker[@]}" "${recipe[@]}" "${assembly[@]}" \
  --screen dev-pool --rotation sdk-action-examples-v1 --count 120 --output "$D/train.json"
"$V" -P benchmarks/replay_alfworld.py "${worker[@]}" "${assembly[@]}" --workers 2 \
  --receipt "$D/train.json" --output "$D/train-audit.json"
"$V" -P benchmarks/official_alfworld.py "${worker[@]}" "${recipe[@]}" "${assembly[@]}" "${frozen[@]}" \
  --count 157 --output "$D/holdout.json"
"$V" -P benchmarks/replay_alfworld.py "${worker[@]}" "${assembly[@]}" "${frozen[@]}" --workers 2 \
  --receipt "$D/holdout.json" --output "$D/holdout-audit.json"
```
