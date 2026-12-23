# FactConsolidation 262K 会话顺序组装复测

## 单跳

在 14 服务器上使用 `c2f1b5749e6e7d2daf3037e67cc63ff7bf0a1624` 运行[冻结的迁移协议](omni-protocol.md#会话顺序组装的跨长度复测)。全量 100 对共同有效，两边各先执行 50 次。所有回答均保留，未重跑失败配对。双方使用 `qwen38_27b_junlian_tp4`，温度为 0，关闭思考，官方 4096 token 分块、10 token 答题上限、RAG 模板和 `substring_exact_match` 评分，最多交付 10 份来源，共享 48000 字符上限。

| 方法 | 正确数 | 召回耗时中位数 | 交付字符中位数 | 答题触及长度上限 |
| --- | ---: | ---: | ---: | ---: |
| 原生 BM25 | 39/100 | 2.36 毫秒 | 33573 | 49 |
| BestMemory hybrid-session-compose | 94/100 | 2387.65 毫秒 | 135.5 | 2 |

BestMemory 独胜 56 题，独负 1 题，逐题双侧精确 McNemar p ≈ 8.05 × 10⁻¹⁶。100 题全部交付非空上下文。BestMemory 每题额外调用一次模型筛选，计入召回时间，且实际交付更短。不能把差距全部归因于顺序、片段长度或任何单项优化。仅比较交付顺序的实验见 [32K 开发报告](memoryagentbench-session-order-dev-report.md#单跳-32k-固定证据的交付顺序)。

本次覆盖同一份长历史，单题之间存在相关性。对问题转小写并合并连续空白后，100 道题互不重复，与单跳 32K、64K 各有一道相同文本的问题。单跳和多跳 262K 共用同一份历史。该题单已在[此前的完整来源复测](memoryagentbench-factcon-sh262k-transfer-v1-report.md)使用。保留官方分母，仅用于跨长度复测，不能充当新的独立留出或跨历史显著性证据。

### 原生 agentmemory 的同题对照

在 14 的 `0f3dad9` 另起原生对照。候选沿用上轮的 `hybrid-session-compose`，选材上限为一批 16,000 字符，模型筛选输出上限为 512 token。按原生协议保留同一 Qwen 答题模型、10 token 输出上限、48,000 字符预算、10 条证据及官方评分。对照沿用已完成 32K 评估的 agentmemory 0.9.29 和固定本地向量权重，在独立进程完整写入同一份原始历史。原候选回执留作参照；本轮两个系统分别召回和答题。

启动预检核对官方数据及配置的指纹，确认过去的 `holdout` 清单与本轮 `dev` 清单的 **100 道题逐题同序**。这些题已使用，当前归档为公开开发复验。新清单 SHA-256 为 `4a9d74d30e87f7f3c9c7db89694d13315350f9ab8c2795f04e7b3211c171bd29`。14 运行目录为 `$B/receipts/factcon-sh262k-two-engines-fNiVaDDe`。启动时在原生环境中提供模型地址和凭据，执行目录内的 `run.sh`，其 SHA-256 为 `060a92f8712a5a787748ea046017746934b072d48879bab7d841391a95c22b91`。预检结果 `preflight.json` 的 SHA-256 为 `6461bf5f1c82b58b72d545e293fd4a44c095bf3031aa8623c13ce5e7ed5a9a71`。运行和审计原件分别保存为 `paired.json`、`paired-audit.json`。

原生适配器从官方的 67 个来源块恢复 18,332 条需按原顺序写入的事实。14 上确认隔离的原生服务已通过健康检查，写入日志在同题答题开始前达到 18,332 条。独立复算 `expected-ingest.json` 的 SHA-256 为 `db1fa4479ff266416ba2963ab9905f8a60d5e38239c2e89e6665540c3f3c531d`。

原启动脚本末尾的离线复核命令缺少 `--verify-retrieval` 所需的向量模型目录参数。原生答题仍使用冻结运行器。复核从 `$B/receipts/mixed-agentmemory-audit-auzqzAWA/verify.sh` 独立执行，载入 `94153a2` 的混合复核实现和原轮 `0f3dad9` 的 SDK 及运行器。预检已核对真实候选绑定、评估版本、分段选择上限及向量清单。复核重建原生对照保存的交付，另外回放实际 SDK 召回和选择响应。[混合复核命令](omni-protocol.md#factcon-原生-agentmemory-对照)

首轮已完成全部 100 题，取得 97 个共同有效配对。原生对照有两题召回超时，BestMemory 有一题选材模型超时。首轮 `paired.json` 的 SHA-256 为 `be87434bf1ad12cfae5ed31d126b334e04b73422db1c205599c33552b5f5c1e7`。14 的 `$B/receipts/factcon-sh262k-recover-timeouts-9FByhvHc` 已从原件副本启动恢复，固定原提交、题单、模型和预算，仅将三对超时题的两臂重试，旧尝试写入 `previous_attempts`。原轮和恢复轮使用同一复核入口，已有效配对保持原样。

| 方法 | 共同有效的正确数 | 成功臂召回 p50 | 成功臂交付字符 p50 | 首轮实际答题调用 |
| --- | ---: | ---: | ---: | ---: |
| 原生 agentmemory | 72/97 | 314.482 毫秒 | 602.5 | 100 |
| BestMemory hybrid-session-compose | 90/97 | 1,404.353 毫秒 | 137 | 99 |

BestMemory 独胜 20 题、独负 2 题、75 题持平，差值 +18.56 个百分点。复核从原文区间和已保存的原生服务返回重建答题上下文，复算了两侧 197 次有效判分，没有新增模型调用。混合复核随后重建了 BestMemory 实际交付的 99 份检索结果和对应的 99 次选材。与此前对 BM25 的运行相比，99 道候选均有判分的题中，选材请求摘要逐题不同，3 份选材响应和交付上下文变化，1 道题判分变化。首轮来自一份已用开发历史，有效分母为 97，超时恢复单独运行。

首轮逐题复算位于 14 的 `$B/receipts/factcon-sh262k-score-audit-lditTNtu`。从同目录运行 `bash "$D/run.sh" "$NEW"`，其中 `D` 为脚本目录，`NEW` 为独立输出目录。输出 `paired-score-audit.json` 已核对 100 题原始回执逐项一致，SHA-256 为 `11a476969bc45884bec4c4a901c3a5b7300420d9e87bfb886d1bdaa66bb80d75`。

完整检索重放 `paired-audit.json` 的 SHA-256 为 `48e883ce74aaa9ac0e2c8527155eaebe39fb515cc60a3131101ac6e7ad9d3d9a`。同题复验差异由 `$B/receipts/mixed-agentmemory-audit-auzqzAWA/verified-comparison.json` 保存，SHA-256 为 `5b9dfb6e198199e69e309a13fc9e18fdead847a55ee3c5b914451b268fe610fd`。

### 超时恢复后的 100 对结算

14 保持 `0f3dad9` 的 SDK 与原生运行协议。恢复链独立校验了同一题单和协议，原样保留 97 对已有效记录，仅重试三对超时题并保留各自的历史尝试。复核后取得 **100/100 个共同有效配对**，BestMemory 为 **93/100**，原生 agentmemory 为 **75/100**，20 胜、2 负、78 平，差值 +18.00 个百分点。复算了 200 次原生判分，重放了 SDK 的 100 份检索交付及选材响应。两侧使用同一答题模型和生成上限，SDK 每份检索另外使用模型选材，原生对照保留其官方检索方式。这是单份已用开发历史上的同环境结果，独立泛化和公开最高参照仍待验证。

恢复回执、混合复核与恢复链检查均保存在 14 的 `$B/receipts/factcon-sh262k-recover-timeouts-9FByhvHc`。

| 原件 | SHA-256 |
| --- | --- |
| `paired.json` | `52c98e5bb01625b82bcf31d35ba3389a1dcdb3f6c20e9f8919bbaadd229cf72b` |
| `paired-audit.json` | `68801772ad5b97fce5f99b95f72476bebf6280891d18d383f58912b7460523e9` |
| `recovery-chain-audit.json` | `f5a15af4d297129689869d86797a8a303bd7b65ebbbbf682f468484ff0c72d44` |

### 标准 SDK 装配重放

在 14 用 `7ac717b` 和 `examples.evaluation_candidate:session_evidence` 启动标准 `BestMemory` 实例，重新索引同一原始历史。重放 **100 次**冻结筛选响应，逐题核对原始请求摘要、实际引用顺序、原文区间、渲染内容和各召回阶段。**100/100 份 SDK 交付一致**，两侧 **200 次原生判分**再次通过。重放耗时 **338.771 秒**，未重新生成模型答案，也没有新增独立样本。

原件在 14 的 `$B/receipts/session-evidence-sdk-u5CDIYbz`。其中 `repo` 固定在 `7ac717b`，`verify.py` 使用原生题单验证器，`sdk-parity-verified.json` 保存实际插件、宿主工厂与配置摘要。两份文件的 SHA-256 分别为 `2db8c2cbfa0da20c14cbba7f5ac6f3d7ef31c39d0a6f19b8425bef122323d204` 和 `6f0b53ee3e27e52a583cbe253d92d30b990e94a42537f49b95036ecda840a6cb`。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/session-evidence-sdk-u5CDIYbz"
OUT=$(mktemp -d "$B/receipts/session-evidence-parity-XXXXXXXX")
cd "$D/repo"
export PYTHONPATH="$PWD:$PWD/src:$PWD/benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export NLTK_DATA="$B/nltk-memoryagentbench" TIKTOKEN_CACHE_DIR="$B/assets/tiktoken"
"$B/venv/bin/python" -P "$D/verify.py" "$B" > "$OUT/replay.log"
```

该工厂可在统一入口用 `--candidate-factory examples.evaluation_candidate:session_evidence` 运行。线上筛选使用宿主提供的生成设置。历史 93/100 对应原轮的 512 token 筛选上限；标准入口的宿主模型上限固定为 2,048，每次选材还受插件输入预算约束。线上收益依照新回执独立结算。当前装配作为可选候选。

同一历史另做仅去掉交付复序的离线消融。直接观测 `SessionComposer` 委托选出的有序证据，每题继续用同一个索引、筛选响应和字数预算。100 道题的原文集合全部相同，**54/100** 道题的交付顺序和最终答题上下文改变。未重答另一顺序，耗时 458.004 秒。原件同目录的 `composition_ablation.py` 和 `composition-ablation.log` 的 SHA-256 分别为 `314b56c7cf088338be64e03d6b131063eac6fc736d7c217d8cbeb6e4612dec31` 与 `ea4f246a38ed2491e459452e38199ff4f3e4e14b90715c97e3b1eaef66d9d431`。

## 公开参照的适用范围

同环境评估已覆盖原生 BM25 和 agentmemory。公开强参照采用各自的数据处理和答题协议，仍待同环境核验。CAR 的同长度单跳得分为 93%，使用 GPT-4o、单事实分块和确定性处理。冻结解析器论文表 8 列出单跳 88%、多跳 36%。Hanzo 报告 typed search 单跳 97%、多跳 67%，无需生成模型阅读。[CAR 论文](https://arxiv.org/html/2606.01435v1) · [冻结解析器论文](https://arxiv.org/html/2610.09193v1) · [Hanzo 成绩](https://hanzo.ai/benchmarks/memoryagentbench/)

## 独立重放

进入上述冻结提交的检出，按[复测命令](omni-protocol.md#会话顺序组装的跨长度复测)执行合并器。使用原生分块重算 100 次 BM25，重建 SDK 召回及 100 次编号选择的请求和响应指纹，核对交付顺序、区间、上下文和阶段计数。使用已保存回答复算 200 个原生判分。逐题核对合并前后的记录完全一致。没有在该题单上运行参考文字覆盖诊断。

官方仓库提交为 `538026089d1a8a8eff05121d0db89b388f360eba`，数据文件 SHA-256 为 `24d5c3f09ce0ce15625cb9f8a98f44f0d864ca6c94d7b4ad04eb697ca3a5ff45`。以下路径省略 14 上的 `$HOME/best-memory-eval/receipts/memoryagentbench-factcon-`。

| 文件 | SHA-256 |
| --- | --- |
| sh262k-full-v1.json | `1092c38ba4f8bc63336994a35f6a43db6da2d36f2ba0807a5a349b1f9e709252` |
| sh262k-session-compose-transfer-v1.json | `e51d71c904e95478b6311e0de4b75cb479761c2a7e884787df88abad8f301ec7` |
| sh262k-session-compose-transfer-v1-audit.json | `10ebe534cc1064073b4dfdcf26be8c2f6027c00f2806dc4e6d32a3406d08b0b9` |

## 多跳的未完成记录

在相同提交 `c2f1b5749e6e7d2daf3037e67cc63ff7bf0a1624` 上使用[多跳复测参数](omni-protocol.md#会话顺序组装的跨长度复测)。100 对里只有 98 对共同有效，低于正式报告门槛，不计算两臂正确率。首次候选有一次召回超时、三次答题未返回正文。只恢复不完整的配对，第一次恢复后仍有两题空回答，第二次恢复没有新增有效配对。两次逐行核对已成功的配对和全部失败尝试，均一致。

两题在三轮尝试中各自的输入上下文指纹始终一致，长度为 89 和 270 字符。旧回执的 EmptyCompletionError 无法区分没有候选回答和已停止但正文为空。不能据此判断具体服务端原因。从第二次恢复回执重新构建两边各 100 次检索，核验 100 次编号选择，复算 198 个原生判分。两道失败题的候选证据也已通过回放。合并器写入审计回执后按预期以有效配对不足退出。保留官方生成上限 10 token，不改问题或评分，不用其他轮次的回答补齐。

| 文件 | SHA-256 |
| --- | --- |
| mh262k-session-compose-transfer-v1.json | `d7c1ee2ef200b8037e383e96bf3adcb2516c85aa5aad0cf3bde1288add69b4f6` |
| mh262k-session-compose-transfer-v1-retry.json | `1c0b14bfeb050b16c60063a3dd2fa68d094c97398335c732392c5880b149fd0d` |
| mh262k-session-compose-transfer-v1-retry2.json | `84b45fec6b924845db77d23b299ef081ec2d6e9d5ab6754a7270f836447b7eb4` |
| mh262k-session-compose-transfer-v1-retry2-audit.json | `3d71361046f61d5abaa10a82bd7e3e4813ff93bfc6ce7f1556df540c9b79e903` |

### 限定选择编号后的全量复测

按[复测协议](omni-protocol.md#会话顺序组装的跨长度复测)在 `f36dc29eec752bd01b45ce2df5e34d8072dce3e4` 重新跑完整面板。首次有两次召回超时和两次答题空返回。仅恢复四个不完整配对，两次召回超时均恢复成功。其余两题在首次和恢复时均为 `EmptyStopError`，模型返回停止信号且正文为空。两题的答题上下文指纹分别与上一轮最终尝试一致。可以排除这两题因选择区间变化导致本次空返回的解释，服务端原因仍不明确。

逐行核对已完成配对及失败历史，独立复算 BM25 和 BestMemory 各 100 次检索、100 次模型编号选择和 198 次原生判分。审计回执与恢复回执的全部题目记录一致。仍然只有 **98/100 对有效**，合并器按门槛退出，不报告正确率，不与前轮拼接。复用原题单仅用于排查失败，不能充当独立验证。

| 文件 | SHA-256 |
| --- | --- |
| mh262k-bounded-compose-repeat-v1.json | `1251796337d7466ef923ddcde2bbe805c767f18a517ca435d155aff75313a48f` |
| mh262k-bounded-compose-repeat-v1-retry.json | `16a71d42ba07cfa1fb3f44cb5b3beb6a91d5923c66d6cdf168d132c5ee9b8dee` |
| mh262k-bounded-compose-repeat-v1-retry-audit.json | `44c90b80e6efbf2ddbe8a4840cce75f4e26eed929e9a0d439c7f3a8746e33c0a` |

## 多跳 262K 扩大候选池

2026-12-13 在 14 上按[大候选池跨长度复测](omni-protocol.md#大候选池跨长度复测)运行。冻结 `4d44d76e28b0d1d7cf2231e9b43c4744f7dc3d22`。原生 BM25 与 `hybrid-expanded-compose` 各先执行 50 次，保持原生分块、模板、10 token 答题上限和评分。BestMemory 额外使用一次上限 1024 token 的编号选择，关联片段名额为 96。

**仅 99/100 对共同有效，未达到正式报告门槛，不发布准确率。** 该面板曾用于其他策略，另有 1 道题与 32K 开发问题归一化后相同。此处仅记录完整尝试及复核结果，不用于选型。

| 尝试 | 实际运行配对数 | 召回超时 | 停止但无正文 | 累计共同有效 |
| --- | ---: | ---: | ---: | ---: |
| 首次 | 100 | 1 | 2 | 97 |
| 恢复未完成配对 | 3 | 0 | 1 | 99 |
| 再次恢复剩余配对 | 1 | 0 | 1 | 99 |

逐次核对已成功配对没有变化，失败的两侧记录都保存在 `previous_attempts`。首次的两次空返回中，有一题在交付上下文指纹相同的情况下恢复。另一题三次选择请求、响应、编号和答题上下文指纹完全一致，三次均为 `EmptyStopError`。与前一轮最终空返回的两题相比，首次空返回有 1 题重合，本轮最终剩下的 1 题与它们均不重合。无法据此确定服务端原因。

独立重建两侧各 100 次检索，验证最终 100 份模型选择，复算 199 份原生判分。审计回执和最终尝试的 100 条记录逐条一致。没有在此面板运行参考文字覆盖诊断。未增加输出上限、替换题目或拼接其他协议结果。

| 文件（省略 memoryagentbench-factcon-） | SHA-256 |
| --- | --- |
| mh262k-expanded-transfer-v1.json | `eb8435bdc325616921abc55056be8421a8c788b3b6737099e22e8bcdc9fbe7ef` |
| mh262k-expanded-transfer-v1-retry.json | `0b0f895b0da3be925010998647588c95fb13c8014e7eae6843277d12878d6865` |
| mh262k-expanded-transfer-v1-retry2.json | `65392e301afdea4989e84af1e3b4cf49cfc27383dc12b363e5527341c874d7bd` |
| mh262k-expanded-transfer-v1-retry2-audit.json | `2ea9807735b9cc516d64bc3b6bb7644f1ae41d42e75cb976069e88f4ed51f3b1` |
