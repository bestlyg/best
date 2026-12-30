# 形成、索引与召回算法

一条记忆从写入到进入回答，经过四个可插拔环节：**记忆形成 → 全文与向量索引 → 多通道检索与融合 → 选片、重排与预算组装**。先判断问题发生在哪一环，再决定调参或换插件。

## 1. 记忆形成与事实更新 {#formation}

先确定是否真的需要派生记忆：只需还原原话时，直接检索 `Source` 即可；需要跨消息归纳规则、追踪偏好演化或提炼执行经验时，再启用对应处理器。

| 产物 | 入口与机制 | 适用边界 |
| --- | --- | --- |
| 原始观察 | 默认 `observe` 直接登记 `Source` | 零模型开销、保留逐字依据；长对话依赖检索质量 |
| 经历（`episode`） | 离线 `advanced` 的 [episode.review](./plugins/episode-review) / Node `EpisodeProcessor` | 按连接+来源 ID 维持稳定记忆 ID，重放幂等，更正换版，撤回失效 |
| 画像与事实（`fact`） | Python [profile.review](./plugins/profile-review) / Node `FactProcessor` | 提取带逐字引文的陈述；默认在线配置面向 `inline` 连接的 `user` 发言 |
| 事实演化（`profile_evolution`） | Python [profile.evolution](./plugins/profile-evolution) | 关联前后两条自述，不覆盖旧原话；需 `profile_updates=True` 才即时执行 |
| 执行经验（`skill` / `caution`） | [action.trace](./plugins/action-trace)、[evidence.feedback](./plugins/evidence-feedback)、[action.lesson](./plugins/action-lesson) | 必须基于已返回的真实结果；成功经验与失败警示分开 |

Python 将形成拆为两类接口：`Reviewer`（消费来源变更，`ReviewProcessor` 负责收窄空间与批处理）和 `Curator`（消费父记忆与相关记录，产出下一层修订）。

TypeScript 的 [周期窗口技能处理器](./plugins/action-skill_window-processor) 可设置 `distribute_trace_steps = true`（SDK 的 `distributeTraceSteps`），默认关闭。轨迹超过 `max_trace_chars` 时保留首尾，并按最大时间间隔的中点选择其余步骤。按原执行顺序交付动作和已授权的原始工具观察；可交付步数少于首尾选材时采用首尾选材。完整轨迹沿用原序。

## 2. 全文与向量增量索引 {#indexing}

「按财务月」能用关键词搜到，却搜不到「结账周期」，通常要先确认向量索引是否启用且追上写入进度。

| 路径 | 更新时机 | 核对重点 |
| --- | --- | --- |
| SQLite FTS5 全文 | 允许索引且有正文时，随语义写入同一事务更新 | 提交立即可查，依赖词面匹配 |
| 向量索引 | `WaitFor.INDEXED` 或显式 `sync_index` / `syncIndex` 推进消费偏移 | Python 按批次最多 100 事件、每批 32 片段调用嵌入模型并校验维度；Node 将向量写入与偏移放进同一 SQLite 事务 |

### 切分长原文的四种策略

| 策略 | 适用场景 | 取舍 |
| --- | --- | --- |
| `WholeTextChunker` | 短消息、短标题 | 语义完整，长文易超嵌入模型上限 |
| `SlidingTextChunker` | 长文本分段（`recommended` 默认 800 字符、160 重叠） | 重叠保护跨边界句子，但会增加块数 |
| `ContextualChunker` | 片段离开标题或说话人难理解 | 嵌入输入附加语境，原文引用坐标不变 |
| `MeasuredChunker` | 模型有严格输入容量上限 | 按宿主容量计量二次切分 |

TypeScript 向量后端可通过 `maxChunksPerRef` 声明单版本的分块上限。超过上限时，滑窗分块器先减少相邻窗口的重叠。正文长过所有窗口能覆盖的总长度时，窗口从首至尾均匀分布，引用仍指向准确的原文区间。宿主分块器返回的块超限时，SDK 从原有块中均匀取样。全文索引仍使用授权范围内的完整原文。持久向量索引将容量写入消费标识，容量变更后可重新同步已有记录。

> **更换嵌入模型或分块器**：旧向量不能直接与新查询比较，从原偏移继续同步只会处理后续变更。应在隔离目录重建索引并验证后再切换。

## 3. 多通道检索、融合与重排 {#ranking}

### 四种排名融合策略

以 `ReciprocalRankFusion`（`k=60`）为例，每条引用按各通道首次出现的名次累计 `1 / (k + rank)`：同时排在词面第 2、向量第 2 的证据得 `2/62 ≈ 0.03226`，高于只在单通道排第 1 的 `1/61 ≈ 0.01639`。

| 策略 | 核心逻辑 | 适用场景 |
| --- | --- | --- |
| `ReciprocalRankFusion` | 跨通道累加倒数排名分 | 通道分数量纲不同，看重多路共识 |
| `RelativeScoreFusion` | 通道内归一化分差后合并 | 需保留同通道分数悬殊差异 |
| `BestRankFusion` | 优先取单通道最佳名次 | 保护单通道极强命中 |
| `InterleavedRankFusion` | 交错合并多轮检索候选 | 多轮补查场景 |

### 预算生效与重排边界

1. **候选池**：Python 流水线按 `candidate_limit` 或 `limit × candidate_multiplier` 取候选；Node 为每通道取 `max(100, limit × 4)`。
2. **回读与合规筛选**：融合后按精确版本回读，过滤失效、过期和受使用限制的候选；仅允许送入模型的证据才会交给模型重排器。
3. **重排不等于权限过滤**：Node `reranker` 返回有序引用，未排到的合法项会按原序补回；Python 最终交付前仍由 `RecallSession.finalize` 统一复核版本与依赖。
4. **预算组装**：`budget.compose` 计入正文、标题/格式开销、来源覆盖与条数限制；长原文放不下时可由 `overflow.excerpt` 定位命中窗口。

TypeScript 的 [`source_projection.compose`](./plugins/source_projection-compose) 可配置 `global_lineage_rank = true`。启用后，派生证据使用去重后总序中的名次计算来源加分。默认使用派生证据内部的名次。原话的直接相关性仍按原话内部的名次计入，来源加分要求派生引文被当前可交付区间覆盖。

TypeScript 的 [`cross_encoder.rank`](./plugins/cross_encoder-rank) 可通过 `query_window_chars` 限定重排器看到的每份候选正文长度。长正文优先使用覆盖查询词的连续原文窗口。没有查询词命中时使用开头。每份候选提交一次评分，后续组装仍使用原始证据及引用。省略该项时，重排器接收完整的候选正文。

## 排查退化顺序

固定题单、版本、授权、模型与预算，每次只换一个环节，依次检查：① 正确依据是否进入候选 → ② 选片与组装是否裁掉关键否定词或时间 → ③ 同正文下模型作答是否稳定。

实现位置：[Python 召回流水线](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/plugins/retrieval/pipeline.py) · [Python 融合](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/plugins/retrieval/fusion.py) · [Node 检索](https://github.com/bestlyg/best/blob/main/packages/memory/typescript/src/retrieval.mts) · [双端检索对照测试](https://github.com/bestlyg/best/blob/main/packages/memory/integration/test_memory_retrieval.py)
