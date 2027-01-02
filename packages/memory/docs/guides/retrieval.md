# 组合全文、向量与结构化召回

核心通过 `RecallStrategy.recall(session)` 调用策略，最终由 RecallSession 验证返回证据。官方 `best_memory.plugins.retrieval.pipeline.RecallPipeline` 组织检索规模、通道、融合、展开和排序。默认 BestMemory 装配 SQLite FTS 与 BudgetRanker。若不需要召回，将 recall 配置为 null。

| `best_memory.plugins.retrieval` 子模块 | 可替换能力 |
| --- | --- |
| `pipeline`、`registry` | 召回编排、索引处理器和具名插件注册 |
| `retrievers`、`vectors`、`chunking` | 检索通道、向量索引、正文分块和编码器预算 |
| `fusion`、`ranking`、`scoring`、`model_retrieval` | 候选融合、排序、打分和可选模型策略 |
| `expansion`、`planning`、`overview` | 来源展开、有限补查以及代表性段落采样 |
| `spans`、`localization`、`passages` | 原文区间定位、选择与过滤 |
| `composition`、`session`、`transitions` | 预算组装、会话复序和工具调用关联 |

```mermaid
flowchart TD
    A[RecallPipeline] --> B[检索通道]
    B --> C[核心过滤授权引用]
    C --> D[CandidateFusion]
    D --> E[核心回读并在完整正文上检查使用限制]
    E --> P[可选 QueryPlanner 依据可见图补查]
    P --> B
    E --> F[EvidenceExpander]
    F --> G[核心回读扩展、检查使用限制]
    G --> H[SpanSelector]
    H --> I[核心按原文生成片段]
    G --> O[可选 OverflowExcerpt 仅处理超预算的全文来源]
    O --> I
    I --> J[Ranker]
    J --> L[EvidenceComposer]
    L --> K[核心复核引用、版本、预算]
```

[补查与组装示例](evolution.md) 演示如何复用默认绑定、实现 QueryPlanner、计入格式开销和通过 RecallTrace 分析各阶段。Retriever.search_scoped 可下推可见集，默认按需扩大 Top-K。重排后再次核验需要实时授权的持久来源与派生链。

## 临时来源和已存证据一起排序

在 recall 的 source_queries 中传入 SourceQuery(space, connection_id, parameters)。若 allowed_refs 非空但不含当前空间与连接的来源引用，query_source 返回空元组。多来源召回为这个请求保留空通道，不调用该提供方的 search。未授权的空间仍按原契约拒绝。官方流水线在首轮并行执行动态来源查询和持久索引检索。两侧就绪后按持久通道、动态通道的顺序进入融合及 session.resolve。后续补查复用首轮的动态候选。自定义 RecallStrategy 也要显式消费 session.search_sources(limit) 返回的通道。临时引用只在此次会话解析，仍受授权、来源版本、使用限制、limit 与字符预算约束。连接配置与四种数据源的适配方式见[来源接入指南](storage-sources.md#让外部数据参与同一次召回)。

> **2026-12-14 变更**　动态来源回读结束后，核心会在交付前再检查一次所有来源的本地版本。假设先后读取消息 A 和 B，等待 B 返回时宿主已把 A 的撤回写入存储，本次结果会剔除 A，保留有效的 B。若撤权仅发生在飞书等外部系统，且尚未同步到本地，核心只能依据提供方最近一次回读结果判断。第三方存储见[迁移指南](storage-sources.md#自定义存储迁移)。

## 构造官方流水线

```python
from best_memory import MemoryEngine
from best_memory.plugins.retrieval.pipeline import RecallPipeline
from best_memory.plugins.retrieval.vectors import InMemoryVectorIndex
from best_memory.plugins.retrieval.retrievers import (
    IndexedSourceRetriever,
    SQLiteFTSRetriever,
    VectorRetriever,
)
from best_memory.plugins.retrieval.chunking import SlidingTextChunker
from best_memory.plugins.retrieval.fusion import ReciprocalRankFusion
from best_memory.plugins.retrieval.ranking import BudgetRanker
from best_memory.plugins.retrieval.expansion import AdjacentSourceExpander
from best_memory.plugins.retrieval.spans import CoverageSpanSelector

index = InMemoryVectorIndex(max_chunks_per_ref=3)
pipeline = RecallPipeline(
    [SQLiteFTSRetriever(store), VectorRetriever(index, embedding), IndexedSourceRetriever(store)],
    fusion=ReciprocalRankFusion(), ranker=BudgetRanker(),
    expanders=[AdjacentSourceExpander(store)],
    vectors=index, embedding=embedding, chunker=SlidingTextChunker(max_chars=800, overlap=160),
    span_selector=CoverageSpanSelector(), candidate_multiplier=4,
)
engine = MemoryEngine(store, recall_strategy=pipeline, connections=connections, providers=providers)
```

embedding 继承 EmbeddingModel，查询与正文可分别实现 embed_query 和 embed；VectorIndex 维护 ref、chunk_no、字符范围及向量。相同 index 和 embedding 实例同时用于写入和查询。核心在索引时检查来源政策及分块原文一致性。

`AdjacentSourceExpander` 从本次已入围证据的来源定位相邻消息。有 `allowed_refs` 时先按白名单收窄定位请求。普通请求用 `SemanticStore.sources_at_positions` 查询锚点所在会话的有界序号区间。重复位置仍排除，同一请求的版本和来源则在回读与交付时复核。[会话位置存储](storage-sources.md#自定义存储迁移)

### 向量输入长度和失败重试

> **2026-12-14 变更**　补充[查询端截断复核](../../benchmarks/product-baseline.md#查询在向量编码时丢失了什么)。`VectorRetriever` 把完整查询交给 `EmbeddingModel.embed_query(text)`。正文分块只影响 `embed(texts)`。接入时分别核对两种前缀、模型长度上限和分词器的截断方向。可以用两条前缀相同、末尾不同的长请求，比较实际编码的 token 和向量。即便向量相同，全文通道仍可能区分两条请求。生产日志只保留必要的长度和聚合计数。

`SlidingTextChunker(max_chars=800, overlap=160)` 按原文字符分块。接入外部编码器时，用实际分词器检查完整输入，包括模型前缀、特殊 token 以及分块插件提供的 `embedding_context`。例如 [E5 输入复核](../../benchmarks/product-baseline.md#向量编码实际覆盖的原文)使用的编码器上限为 256 token。长数字、公式和工具返回值可能只用很少字符就超过上限。相邻窗口能补回一部分内容，不能保证补齐。宿主若需要每个片段都能完整编码，可以实现 `Chunker.chunks(evidence)`，按实际 token 预算划分，再把每段精确映射为原文的左闭右开字符区间。模型前缀应留在编码器中，不能加到 `TextChunk.text` 里。

`EmbeddingModel.embed(texts)` 按输入顺序每条返回一个非空向量，维度一致，平方和有限。零向量合法，内置余弦相似度对它返回 0。外部索引已知维度时，通过 `VectorIndex.dimension` 声明，尚未确定时保留 `None`。引擎会在写入前核对已声明的维度以及本批所有向量。后端仍需在 `upsert` 中约束索引维度并支持按版本和块序号幂等重写。

使用 `WaitFor.INDEXED` 时，来源可能已经提交，索引同步随后才失败。模型返回数量不符、空向量、维度冲突或非有限模长时，本批变更尚未删除旧分块、写入新分块或推进索引游标。修复编码服务后执行 `await app.engine.sync_index(access, space)` 即可从上次成功位置重试。原始版本检查仍然生效，索引中保留的旧分块不会使已过期的来源重新可见。这个保证仅针对本批编码校验，无法回滚已完成的批次或后端写入中途发生的故障。旧版本已写入异常向量且游标已前进时，使用新的索引和 `consumer_id` 从变更流重建。

若可建索引的来源或派生记忆的来源链返回 `ReadStatus.UNAVAILABLE`，当前批次也停在上次成功位置。定时任务或显式的 `sync_index` 在提供方恢复后可消费同一批变更。索引任务先检查派生链全部来源的索引权限，避免仅用于在线读取的外部来源影响其他变更。读取和召回仍按当前访问状态略过暂不可用证据。

自定义向量库需实现新版 `VectorIndex.search(access, embedding, limit, *, allowed=None)`。向量通道每次搜索只向索引提交一个查询向量。后端先限定 `access.read_spaces`，再按 `allowed` 中的完整版本引用过滤，最后按来源聚合分块并取 Top-K。不能只比对文件名或来源 ID。传入 `None` 时仅限制可读空间，空集合不调用模型和索引。外部向量库若无法下推过滤，应在插件内复用同一向量分页查找可见结果。

### 向量空间尚未就绪时的召回

InMemory 和 SQLite 向量索引会在查询编码前探测本次 `ReadScope` 是否已有分块。请求只涉及尚未建索引的空间时，向量通道立即返回空候选，全文和其他召回通道继续运行。已有向量的其他空间不会触发额外编码。当前空间写出第一条分块后，后续查询恢复混合召回。

外部 `VectorIndex` 可覆盖异步的 `has_chunks(access)` 接口。只有能确认该权限范围内没有分块时才返回 `False`。默认返回 `True`，以便后端无法低成本确认时正常检索。该探测按可读空间执行，具体引用白名单、版本和撤回仍由后续检索与核心核验处理。

### 避免长查询被静默截断

如果两条请求的区别出现在编码器输入上限之后，可给查询端单独配置 `measured.query`。短查询原样调用宿主一次。超限时，插件按字符中点递归二分，直到每段带查询前缀和特殊 token 都能放下。每段单独调用 `embed_query`，先取单位方向，按该段原文字符数加权求和，最后归一化。各段方向相互抵消时返回零向量。全文通道仍收到完整原查询，正文索引无需重建。

下例接收使用 Hugging Face Tokenizers 的宿主编码器。它必须提供实际的 `query_prefix` 和已配置截断上限的 `tokenizer`。其他模型请按实际协议继承 `PassageMeter` 实现同步的 `fits`，并确保它可在线程中运行。只做本地计量，避免提交模型请求来探测长度。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.plugins.retrieval.chunking import PassageMeter
from best_memory.runtime import EmptyConfig, PluginBinding

class QueryMeter(PassageMeter):
    """按查询前缀计量，溢出窗口代表实际输入会被截断。"""

    def __init__(self, encoder):
        self.encoder = encoder

    def fits(self, text: str) -> bool:
        return not self.encoder.tokenizer.encode(self.encoder.query_prefix + text).overflowing

def with_measured_queries(encoder, max_parts=32):
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    registry.add("host.query_meter", "passage_meter", EmptyConfig,
                 lambda cfg, embedding: QueryMeter(embedding), ("embedding",))
    base = recommended_config()
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "embedding": "pooled"}) if b.name == "vector" else b
        for b in base.bindings
    )
    meter = PluginBinding("meter", "host.query_meter", dependencies={"embedding": "embedding"})
    pooled = PluginBinding("pooled", "measured.query", {"max_parts": max_parts},
                           {"meter": "meter", "embedding": "embedding"})
    return BestMemory(replace(base, bindings=(*bindings, meter, pooled)), registry, environ={})
```

使用 `async with with_measured_queries(encoder) as app`，再调用 `app.engine.observe` 和 `app.engine.recall`。直接用类组合时，可从 `best_memory.plugins.retrieval.chunking` 导入 `MeasuredQueryEmbedding`、`QueryEmbeddingConfig`，构造 `MeasuredQueryEmbedding(QueryEmbeddingConfig(max_parts=8), encoder, QueryMeter(encoder))` 传给 `VectorRetriever` 的 `model`。宿主继续管理原编码器的生命周期。

- `max_parts` 是正整数，默认 32。超过上限或单字符仍溢出时，在第一次分段模型调用之前抛出 `ValueError`。宿主应根据编码成本设置上限，并在请求入口限制总输入大小。
- 分段可能切开词和句子，分段向量合成也可能淡化局部语义。编码开销会随段数增加。[实测](../../benchmarks/measured-query.md)消除了原有四组截断冲突，但两批 EventQA 的得分都没提升。裸实例和推荐版均未启用。

- 共用的同步切分方法现为 `PassageMeter.fit(chunks, *, max_parts=None)`，原先直接调用 `MeasuredChunker.fit(chunks)` 的宿主改为调用计量器。正文和查询的前缀不同，应分别提供计量实例。

#### 让长查询的各段独立召回

`measured_query.search` 使用同样的宿主计量和分段上限，将各段分别交给同一检索通道。它把同一版本的命中融合为一条候选，并按默认倒数排名融合保留来自各段的原文区间。短查询直接透传下游分数。每一段读取同一个空间范围和版本白名单。分段超限在访问下游之前报告。索引和正文编码沿用原装配。

沿用上例的导入和 `QueryMeter`，将推荐装配中的 `vector` 包装成 `segments`。这个示例保留全文通道和原始向量索引。

```python
def with_segmented_queries(encoder, max_parts=8):
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    registry.add("host.query_meter", "passage_meter", EmptyConfig,
                 lambda cfg, embedding: QueryMeter(embedding), ("embedding",))
    base = recommended_config()
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "retrievers": ["search", "segments"]})
        if b.name == base.recall else b for b in base.bindings
    )
    meter = PluginBinding("meter", "host.query_meter", dependencies={"embedding": "embedding"})
    segments = PluginBinding("segments", "measured_query.search", {"max_parts": max_parts},
                             {"retriever": "vector", "meter": "meter"})
    return BestMemory(replace(base, bindings=(*bindings, meter, segments)), registry, environ={})
```

用 `async with with_segmented_queries(encoder) as app` 接入。按原路径写入来源并调用 `app.engine.recall`。超过 `max_parts` 时整条请求报告计量失败，由宿主按输入大小策略处理。

直接装配可将 `MeasuredQueryRetriever(QueryEmbeddingConfig(max_parts=8), original_vector_channel, query_meter)` 放入现有 `RecallPipeline` 的 `retrievers`。从 `best_memory.plugins.retrieval.retrievers` 导入该类。通过可选的 `fusion` 依赖或构造参数替换各段融合策略。直接调用与具名配置都可使用原有的 `QueryEmbeddingConfig`。相比把各段合成一个向量，这种方式每段调用一次下游检索，适合不同片段携带独立线索的请求。默认装配未启用。

### 用实际分词器限制向量输入

如果工具返回中有公式、长数字或多语言文本，可以给现有分块器叠加 `measured.chunk`。它只改变向量索引写入。原始文件、SQL 来源版本、查询文本和交付字符预算都不变。裸实例与推荐版默认关闭。

以下示例接收宿主的 `EmbeddingModel`，该适配器提供 `tokenizer` 与 `passage_prefix`。示例使用 Hugging Face Tokenizers，已按编码器实际输入上限启用截断并保留 `overflowing`。其他分词器需比较**未截断**的实际 token 数和上限，包括特殊 token。不要直接用截断后数组的长度判断能否放下。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.plugins.retrieval.chunking import PassageMeter
from best_memory.runtime import EmptyConfig, PluginBinding

class HostMeter(PassageMeter):
    """复用正文编码器的前缀和分词规则，完整输入不溢出才接受。"""

    def __init__(self, encoder):
        self.encoder = encoder

    def fits(self, text: str) -> bool:
        tokens = self.encoder.tokenizer.encode(self.encoder.passage_prefix + text)
        return not tokens.overflowing

def with_measured_chunks(encoder, *, contextual=False):
    """先按宿主选择生成语境，再核算实际向量输入。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    registry.add("host.meter", "passage_meter", EmptyConfig,
                 lambda cfg, embedding: HostMeter(embedding), ("embedding",))
    base = recommended_config()
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "chunker": "bounded"})
        if b.name == base.recall else b for b in base.bindings
    )
    meter = PluginBinding("meter", "host.meter", dependencies={"embedding": "embedding"})
    delegate = "chunker"
    if contextual:
        context = PluginBinding("context", "contextual.chunk", dependencies={"chunker": delegate})
        bindings = (*bindings, context)
        delegate = context.name
    bounded = PluginBinding("bounded", "measured.chunk",
                            dependencies={"delegate": delegate, "meter": "meter"})
    return BestMemory(replace(base, bindings=(*bindings, meter, bounded)), registry, environ={})
```

在 `async with with_measured_chunks(encoder) as app` 中按常规流程观察来源，用 `WaitFor.INDEXED` 或 `sync_index` 同步。也可直接向 `RecallPipeline` 传入 `MeasuredChunker(delegate, HostMeter(encoder))`，该类与 `PassageMeter` 同模块。

- **计费边界**　`TextChunk.embedding_text` 是传给 `embed` 的字符串。非空的 `embedding_context` 会加上换行放在正文之前。使用 `contextual.chunk` 时把它设为内层 `delegate`。模型前缀只由宿主添加一次。`fits` 必须是可在线程中执行的同步本地操作，返回布尔值。
- **原文映射**　原窗口合规时原样保留，超限时按字符中点二分，重新计量左右两段。保留初始窗口的重叠，二分处不另加重叠。两个子块分别继承上下文，坐标只指向各自的原文。连单个字符都放不下会报错，本批索引游标不推进。应缩减上下文或修复编码限制，避免丢弃后半段。
- **代价与迁移**　额外分词会增加写入开销，更多窗口也会改变向量批次、存储量和召回排序。更换策略后，已有持久索引需要用新索引和新的 `consumer_id` 重建。不要把输入覆盖率当作问答分数。可先在独立检出运行 `benchmarks/audit_encoder_coverage.py` 的 `--measure-passages`，再用 `evaluate.py --evidence-only --evidence-plugin measured.chunk` 核对实际交付。

### 让向量输入包含语境

如果来源允许把发言人和时间交给向量模型，可使用上例的 `with_measured_chunks(encoder, contextual=True)`。默认仍只编码正文。普通来源会附带发言人和可用的时间，记忆还可以带标题及不同于发言人的主体。请先按来源策略确认这些字段可以发送到编码服务、进入向量索引并按相应规则删除。授权仍由宿主生成的请求范围限定。

直接构造时，可把以下对象传给 `RecallPipeline` 的 `chunker` 参数。`HostMeter` 来自上例。

```python
from best_memory.plugins.retrieval.chunking import MeasuredChunker
from best_memory.plugins.retrieval.chunking import ContextualChunker, SlidingTextChunker

def contextual_chunks(encoder):
    """先拼入语境再按模型的上限细分，同一块的所有子段都带语境。"""
    raw = SlidingTextChunker(max_chars=800, overlap=160)
    return MeasuredChunker(ContextualChunker(raw), HostMeter(encoder))
```

只绑定内层的 `contextual.chunk` 就能单独测试语境的效果。若先计量再拼入语境，最终输入仍可能被截断。验证时同时检查 `part.embedding_text` 加模型前缀的实际分词长度，以及 `part.text == source.text[part.start_char:part.end_char]`。交付给调用方的正文不会增加索引前缀。详见[真实历史的分词复核](../../benchmarks/speaker-retrieval.md#向量语境和实际编码上限)。

## 具名配置

```python
config = {
    "bindings": {
        "embedding": {"plugin_id": "app.embedding"},
        "vectors": {"plugin_id": "memory.vector", "options": {"max_chunks_per_ref": 3}},
        "vector-search": {"plugin_id": "vector.search",
                          "dependencies": {"index": "vectors", "embedding": "embedding"}},
        "chunks": {"plugin_id": "sliding_text.chunk", "options": {"max_chars": 800, "overlap": 160}},
        "spans": {"plugin_id": "coverage.spans"},
        "recall": {"options": {"candidate_multiplier": 4, "expansion_weight": 0.85},
                   "dependencies": {"retrievers": ["search", "vector-search"],
                                    "vectors": "vectors", "embedding": "embedding",
                                    "chunker": "chunks", "span_selector": "spans"}},
    },
}
```

默认每轮每路召回的候选数为请求的 `limit * candidate_multiplier`。希望只交付少量证据，同时保留更大的检索范围时，在 `[bindings.recall.options]` 设定 `candidate_limit = 640`，请求仍可用 `limit=24`。固定候选数优先于乘数，适用于全文、向量等检索通道以及动态来源查询。排序、授权复核和预算照常执行，最终条数仍受请求的 `limit` 控制。用 Python 直接装配时可传 `RecallPipeline(..., candidate_limit=640)`。

app.embedding 由宿主注册为 EmbeddingModel 工厂。默认 recall 绑定选择 retrievers、ranker；局部映射保留未覆盖的依赖。TOML 与环境配置使用相同结构。索引变化时使用新的 consumer_id 以重建。

| 组件 | 内置插件 ID | 配置和依赖 |
| --- | --- | --- |
| 规划 | proximity.planner | 无模型依赖。配置 max_items、radius、max_terms，需启用多轮检索 |
| 规划 | model.planner | model，可选 excerpt。配置 max_items 和 item_chars。recall.pipeline 的 max_rounds 默认 1 |
| 补查摘录 | match.excerpt、query.excerpt | 在已核验的同一份正文中选择起点 |
| 组装 | measured.compose | max_units 限制宿主计量单位，依赖原组装器 delegate 和计量器 meter |
| 组装 | budget.compose | coverage 和 timeline 默认关闭，layer_limits 按记忆层限制交付条数，source_limit 限制原始来源交付条数 |
| 组装 | remainder.compose | 保留普通预算选材，依赖 locator。可用余量达到 width 和格式费用时追加窗口 |
| 组装 | density.compose | 实验选项，保留第一条可交付证据，用字符与条数成本比较其余完整候选 |
| 分会话交付 | session.compose | store 和已配置的组装策略 delegate，默认未启用 |
| 会话相邻证据 | neighbor.compose | store、delegate，在预算分配前按可见邻居的名次调整候选次序 |
| 补齐首条命中 | anchor.compose | store、delegate，仅尝试交付首项所在的连续候选段 |
| 保留起点和末端状态 | boundary.compose | store、delegate，保留连续段两端和首条命中，支持 preserve_roles |
| 概览 | overview.ordered | store，按 session 和 ordinal 采样，可配置 span_chars、max_spans_per_ref |
| 词法定位 | term.window | lexical.bm25 可选依赖 locator，需启用文档级计分及 span_chars |
| 避免截断英文词与数字 | word.window | 与 term.window 使用同一端口和参数，保持窗口宽度及原有完整命中 |
| 保留完整命中原句 | sentence.window | 优先交付包含词法命中的连续完整原句，同用 LexicalLocator 接口 |
| 全文 | sqlite.fts、sqlite.timeline、lexical.bm25、speaker.bm25 | store，外置正文时 BM25 还需 files。BM25 可配置 layers、include_sources、memory_title_only、span_chars、span_overlap、max_spans_per_ref、scoring_unit |
| 向量 | memory.vector、vector.search | max_chunks_per_ref、project_matches；index、embedding |
| 查询编码 | measured.query | embedding、meter，max_parts 控制最多调用几次查询编码器 |
| 查询分段检索 | measured_query.search | retriever、meter，可选 fusion，max_parts 控制最多检索几段 |
| 结构断言 | semantic.claim | store、planner（ClaimQueryPlanner） |
| 模型查询扩展 | model.query | retriever、model；max_queries、expansion_timeout_seconds |
| 融合 | rrf.fusion | 默认 k=60，merge_channel_spans 合用不同通道的原文命中 |
| 单通道最佳名次 | best_rank.fusion | 先比最佳名次，再按 RRF 破同分。与 rrf.fusion 共用配置 |
| 相对分数 | relative.fusion | 按每个通道的最小和最大分数归一化，再按版本求和 |
| 跨轮融合 | interleave.fusion | 每轮独立 RRF，再从原问题开始轮流取未出现的引用。选项与 rrf.fusion 相同 |
| 原文分块 | whole_text.chunk、sliding_text.chunk | max_chars、overlap |
| 语境分块 | contextual.chunk | chunker |
| 区间选择 | coverage.spans、anchor.spans、cross_encoder.spans | 先分配来源主区间再补充；交叉编码器需要 scorer，可配置 max_pairs |
| 展开 | source.lineage、source.adjacent、source.request | 后两项依赖 store |
| 排序 | budget.rank、neighborhood.rank | neighborhood 需要 store；radius |
| 重排 | cross_encoder.rank、model.rank | scorer / model；交叉编码器支持 max_candidates 和 rrf_k |
| 长正文打分 | windowed.scorer | scorer，支持 max_chars、overlap、max_windows_per_text 和 focus_query |
| 语境重排 | contextual_cross_encoder.rank | scorer、store，支持 max_candidates、context_chars 和 rrf_k |
| 来源投影 | source.projection | k；派生来源链参与排序，最后输出原话 |
| 重排后的来源投影 | source_projection.compose | delegate（EvidenceComposer）、k、retain_derived、restore_source_rank；按派生出处提升原话 |
| 使用限制 | model.eligibility | model；在顶层 eligibility 绑定 |

在交叉编码器重排后绑定 `source_projection.compose`，用派生证据的引文关系提升本次可见候选中的原话。默认只向委托组装器提供原话。开启 `retain_derived` 后，原话仅在原话的候选位置之间重新排序，派生证据保留各自的位置，继续按相同预算参与选材。显式成组证据整批交给 delegate 处理，以保留工具调用与返回等完整交付组。预算、授权和最终版本由原有组件继续校验。

派生证据声明 `start_char` 和 `end_char` 时，已摘录的原话候选必须包含至少一处完整引文才获得这条派生记录的排序加分。只包含引文一部分或位于同一原文其他位置的候选，继续按直接命中的名次参与分配。完整原文与只引用整条来源的派生记录沿用来源版本关联。

可设置 `restore_source_rank = true`，让投影决定选哪些证据，再把入选原话填回上游相对名次。派生证据位置、入选引用、原文区间和正文保持原样。复序导致格式超预算，或证据带有必须整体交付的分组时，沿用组装器的出参。[同一证据集合的原生消融](../../benchmarks/advanced.md#隔离来源投影的选材与原话顺序)

```python
config = {
    "bindings": {
        "project_sources": {
            "plugin_id": "source_projection.compose",
            "options": {"k": 60, "retain_derived": True},
            "dependencies": {"delegate": "composer"},
        },
        "recall": {"dependencies": {"composer": "project_sources"}},
    },
}
```

将以上覆盖项与已有的高级装配合并后构造 `BestMemory`，其中 `composer` 是现有预算组装器的名称。Python 宿主也可以构造 `SourceProjectionComposer(projector, delegate, retain_derived=True)`。

[Advanced 的 TOML 覆盖](../../examples/advanced_source_projection.toml)可用于同预算消融。在评估入口传入 `--candidate-factory examples.evaluation_candidate:shared_advanced_from_config --candidate-config examples/advanced_source_projection.toml`。配对对照沿用同一个工厂并省略 `--candidate-config`。两侧使用同一候选检索、重排、字符与条数预算。

### 按原文区间计算覆盖

`budget.compose` 的 `coverage` 默认按来源版本识别重复。在检索同时返回原文和引用片段时，可给现有 `composer` 绑定开启区间覆盖。

调用 SDK 时可传入 `trace = RecallTrace(composition=True)`，再执行 `await app.engine.recall(access, query, budget, trace=trace)`。每个请求创建自己的追踪对象。内置预算组装器在 `trace.composition` 中记录候选进入组装前的一基排名、记忆层、轮次、原因和当时剩余字符。排名是本次组装内的匿名编号。只有执行过成本计算的项才有 `cost`，时间线排序的成本包含重新编号引起的格式开销变化。

通过 `RecallTrace(timing=True)` 还可读取 `trace.timings_ms`。它记录各检索通道、融合、候选解析、补查、重排、组装及最终可见性复核的墙钟时间，数值以毫秒表示，数组保留阶段的重复调用。HTTP 召回请求设置 `include_trace: true` 时一并返回 `timings_ms`。`strategy` 包含整个召回策略的时间，`stored_retrieval` 包含并行检索通道的时间。两类总耗时与内部阶段有重叠，应分别分析，阶段明细也不包含模型答复或首 Token 时间。 使用限制的 `eligibility.snapshot` 记录读取当前限制的时间，`eligibility.policy` 记录策略的墙钟时间。内置模型策略另记录每个 `eligibility.model_batch`，开启整组复核后记录 `eligibility.joint_model`。并行批次的耗时会重叠，按策略墙钟计入在线等待。追踪字段仅含阶段和毫秒数。

交叉编码器收到并验证全部分数后，按证据层记录 `cross_encoder.scored.<layer>` 和 `cross_encoder.unscored.<layer>`。例如 `cross_encoder.unscored.skill` 统计在重排器内部保留初排顺序的技能候选，`cross_encoder.scored.source` 统计实际完成打分的原话候选。核心在模型调用前排除的证据由独立的来源保护阶段记录。组装与最终交付另有各自的计数。

同源项可能先以 `source_deferred` 延后，再记录第二轮的实际结局。`selected` 表示组装器选中，`item_limit`、`layer_limit` 和 `character_budget` 表示触发的上限。核心完成交付校验后，用 `decision.delivered` 标记该候选版本是否实际交付。直接调用组装器时该字段为 `None`。`trace.stages` 的 `delivered` 汇总最终交付条数。追踪由调用方持有，不保存原始正文、查询、真实引用或凭据，也不替代适用性判定。

流水线的 `input_rank` 可对应评估归档中的 `composition_candidates`，从 1 开始。包装组装器重排后，`rank` 记录该次分配所用的候选名次，`attempt` 区分委托预算组装器的每次调用，`selection_pass` 区分同一次调用的首轮和延后补选。比如同一候选可以在第一次尝试排名第 5、达到条数上限，在第二次尝试排名第 3 并最终交付。两条记录的 `input_rank` 都是 5，`delivered` 均反映整个请求最终是否交付该候选。

```toml
[bindings.composer.options]
coverage = true
coverage_by_interval = true
```

已入选的原文明示区间只覆盖所占字符。派生记忆依赖单一来源且候选中有该来源全文时，组装器只按能回到该原文的逐字引文计算覆盖，包括结构化正文中的 JSON 字符串。带标题的逐字经历可通过精确来源选择器参与覆盖计算，组装器核对该版本的引用坐标和派生正文实际包含的全部引文。摘要和无法定位的内容继续按原排名参与选材。仍有未覆盖字符的候选会保留正常优先级。已经完整覆盖的候选排到第二轮，使用同一份预算和条数上限。默认配置未启用该选项。

#### 用已覆盖的逐字事实腾出原文预算

如果同一次召回已交付来源全文和从该版本逐字提取的字符串事实，可用 `verbatim_coverage.compose` 包装现有组装器。

```toml
[bindings.verbatim_coverage]
plugin_id = "verbatim_coverage.compose"
dependencies = { delegate = "composer" }

[bindings.recall.dependencies]
composer = "verbatim_coverage"
```

Python 可以从 `best_memory.plugins.retrieval.composition` 导入 `VerbatimCoverageComposer`，构造时传入现有组装器。在 SDK 或独立 HTTP 服务的同一配置中启用即可。组装器只检查同参与者、同观测时间、同一精确来源版本中能唯一逐字定位的断言值。带条件、业务有效期或整组交付的证据沿用常规组装。只有新的原文确实能按原预算加入，且其余已选证据和顺序保持一致，才采用补充结果。默认预设保持常规组装。[公开开发回放](../../benchmarks/advanced.md#原文已覆盖逐字事实时补入其他原文)

#### 分开原文覆盖和派生证据覆盖

开启 `coverage` 后，可设置 `count_derived_as_original_coverage = false`。某条原文只按已入选的原文判断是否延后，派生证据仍按该模式的覆盖规则处理。可以同时开启 `coverage_by_interval = true`，让同一来源的两段原文分别参与选材，直到各自的区间已经交付。默认按来源版本计算覆盖。

参与来源覆盖的证据可以按层配置。比如 `coverage_exempt_layers = ["fact"]` 让结构化事实保留原有选材优先级，也避免事实提前标记原话为已覆盖。该层仍和其他证据共用字符、条数及分层限制。此设置同样适用于原文区间覆盖。

```toml
[bindings.composer.options]
coverage = true
count_derived_as_original_coverage = false
```

### 优先交付能补充当前任务的信息

`evidence_utility.compose` 在有限的候选窗口中比较原始排名、尚未覆盖的查询词、与已选正文的词面重合、正文长度和来源引用。只有实际入选的证据会影响后续优先级。词面信号用于决定尝试顺序，语义适用性仍由宿主策略判断。实际字数和位置开销沿用预算组装器，有显式交付组时保留原候选顺序。该策略不新增模型调用。

```toml
[bindings.utility]
plugin_id = "evidence_utility.compose"

[bindings.utility.options]
coverage = true
lookahead = 24

[bindings.recall.dependencies]
composer = "utility"
```

这个具名配置补丁可用于 SDK 或 HTTP 服务。使用 Python 直接装配时可传入同结构的配置映射。策略也可由 `best_memory.plugins.retrieval.evidence_utility` 导入，构造时传入 `EvidenceUtilityConfig`。默认权重可分别由 `novelty_weight`、`overlap_weight`、`cost_weight` 和 `provenance_weight` 覆盖。配合 `RecallTrace(composition=True)` 能看到入选及预算规则的实际执行顺序。

与 `fit_min_chars` 一同使用时，因预算只交付原文区间的来源只累计区间正文及标题中的词。后续来源仍可补充被裁去的查询词。已选区间继续通过会话的精确来源校验。

设置 `query_specificity = true` 后，新增查询词的权重来自本次已核验候选中的文档频率。多个候选已经提及的查询词权重较低，在可见候选中稀缺的查询词权重较高。该开关只影响新增信息的排序项，预算、各层名额、交付组和权限校验仍由原流程执行。候选集合之外的正文不参与频率统计。

官方类及其构造参数可直接使用。PairScorer.score 返回与输入文本对应的有限相关性分数；ModelEvidenceRanker 可设置 batch_chars、max_items、max_candidates、max_parallel_batches 和 include_unranked。ContextualChunker 在向量输入增加来源已有的语境元信息，TextChunk.text 与真实区间完全一致。CoverageSpanSelector 返回已核验匹配区间的非空子集。SourceProjectionRanker 按原始与派生来源链的排名融合，派生文本不占最终正文预算。

`RecallPipeline(..., span_context_chars=1024)` 或在 `recall.pipeline` 的 `options` 中配置该字段，可为命中区间提供同一原文内按字符裁剪的前后上下文。覆盖选择器先给各来源保留一个可放下的命中，再逐轮增加同一来源的其他命中，最后尝试扩展上下文。应用也可通过 `span_selector` 注入区间选择策略，从核心提供的区间中选择。空间、引用、来源政策和原文版本均按同一查询继续验证。

`LexicalRetriever(store, span_chars=800, span_overlap=160, max_spans_per_ref=3)` 为原始来源返回词法命中区间。默认 `scoring_unit="document"` 按整份文档计算 BM25，再按文档逆频率加权的查询词覆盖量选窗口。

对于少量长文档，可设置 `scoring_unit="passage"`。此时必须提供 `span_chars`。每个来源窗口独立参与 BM25 统计，来源按最佳窗口得分排序，同一版本最多返回 `max_spans_per_ref` 个原文区间，只占一个来源名额。派生记忆的标题、正文、主体和声明仍作为一个单元评分，不生成合成文本偏移。窗口重叠也会影响词频统计。该策略每次查询都要切分候选原文，适合先在代表性历史上验证成本和收益。

```python
from best_memory.plugins.retrieval.retrievers import LexicalRetriever

options = dict(scoring_unit="passage", span_chars=800, span_overlap=160, max_spans_per_ref=3)
lexical = LexicalRetriever(store, **options)
```

若使用默认内存库，可以在构造时替换 `search` 绑定。默认召回流水线会使用该绑定。下面用 `environ={}` 隔离环境变量，生产环境中可省略。

```python
from best_memory import BestMemory

config = {"bindings": {
    "search": {
        "plugin_id": "lexical.bm25",
        "dependencies": {"store": "store"},
        "options": {"scoring_unit": "passage", "span_chars": 800,
                    "span_overlap": 160, "max_spans_per_ref": 3},
    },
}}
memory = BestMemory(config=config, environ={})
```

目录视图传入 `allowed_refs` 时，`lexical.bm25` 在读取正文、切分和计算词频前筛选引用。`ModelQueryRetriever` 向原查询和扩展查询传递同一集合。空集合跳过扩展模型。自定义通道若需要让统计量也只反映可见集，应实现 `Retriever.search_scoped`。基类的通用实现只能扩大检索窗口并筛选返回值。

可在 `model.query` 选项中设置 `expansion_timeout_seconds = 1.5`，或直接传给 `ModelQueryRetriever(retriever, model, max_queries=2, expansion_timeout_seconds=1.5)`。原查询和生成改写同时开始，期限覆盖生成与补充检索。期限到达或生成模型暂时不可用时，原查询继续按自己的期限运行并交付。拦截到补充查询的向量编码超时时，仍使用原查询和其它成功补充项。调用方取消会传递给全部在途操作。未设该选项时不设扩展总期限，`RecallTrace.timings_ms["query_expansion"]` 记录实际等待。

将检索通道接入 `ReciprocalRankFusion(merge_channel_spans=True)`，可让词法和向量通道轮流提供区间。具名装配时，将对应参数放入 `lexical.bm25` 与 `rrf.fusion` 的 `options`，并在 `recall.dependencies` 选择检索通道与融合绑定。


### 交叉编码器的候选范围

`max_candidates` 控制送入重排模型的条数，最终字符与条数预算继续由组装器控制。希望对更靠后的候选使用同一个打分模型时，可在 Python 中注入 `CrossEncoderRanker(scorer, max_candidates=320)`。

```python
from best_memory import BestMemory
from best_memory.plugins.retrieval.ranking import CrossEncoderRanker

ranker = CrossEncoderRanker(scorer, max_candidates=320)
memory = BestMemory.advanced(embedding, model, reranker=ranker)
```

`scorer` 由宿主提供并实现 `PairScorer`。下面的 TOML 将 Advanced 的重排器连接到宿主注册的 `host.scorer`。评估入口可传入 `--candidate-factory examples.evaluation_candidate:shared_advanced_from_config --candidate-config wide.toml`，该工厂用统一辅助模型实现 `host.scorer`。

```toml
[bindings.score]
plugin_id = "host.scorer"

[bindings.ranker]
plugin_id = "cross_encoder.rank"

[bindings.ranker.options]
max_candidates = 320

[bindings.ranker.dependencies]
scorer = "score"
```

调整后可对照入模证据、答题结果及在线重排耗时。[公开开发复验](../../benchmarks/advanced.md#扩大重排范围与尾部预留)

`CrossEncoderRanker(scorer, max_candidates=160, lexical_tail_slots=16)` 可给初排靠后的词法命中留出部分精排名额。先保留初排前 144 项，再按可见候选中的查询词逆频率得分选择其余 16 项。仍只对 160 项打分，未精排候选继续按原顺序参与预算组装。倒数排名融合沿用候选的真实初排名次。具名配置可在 `cross_encoder.rank` 或 `contextual_cross_encoder.rank` 中设置 `lexical_tail_slots`，默认值为 0。

历史包含多个独立会话时，可在同一精排上限内为覆盖较少的会话留出候选。`session_cross_encoder.rank` 从本次候选的精确原文版本读取 `locator.session`。按空间、连接和会话分组，每选一条便计入该组的已占名额，组名额相同按初排名次选择。缺少会话信息的候选可按初排名次补齐。宿主提供 `scorer` 绑定，将 `ranker` 指定为召回使用的重排器。

```toml
[bindings.ranker]
plugin_id = "session_cross_encoder.rank"

[bindings.ranker.dependencies]
scorer = "scorer"
store = "store"

[bindings.ranker.options]
max_candidates = 160
session_tail_slots = 16
```

Python 可构造 `SessionCrossEncoderRanker(SessionCrossEncoderRankConfig(max_candidates=160, session_tail_slots=16), scorer, store)`，将其注入 SDK 的重排绑定。HTTP 服务装配同一具名插件。该选项与 `lexical_tail_slots` 互斥，保留正常证据回读、权限和预算控制。官方预设默认继续用原有短名单。

`CrossEncoderSpanSelector(scorer, max_pairs=160)` 对核验后的原文区间逐段打分，把分数用于同一原文内的区间优先级。来源之间沿用已有排名。`max_pairs` 是本次查询和区间的打分对数上限。只有一个可用区间的来源无需比较。其余来源按排名先各取两个不同区间，然后轮流补充，未打分区间保留原顺序作为备选。覆盖选择器按预算选段和合并重叠。具名装配使用 `cross_encoder.spans`，将 `dependencies.scorer` 指向交叉编码器绑定，再通过 `recall.dependencies.span_selector` 注入。

`cross_encoder.passages` 通过 `PassageFilter` 选择不同来源的原文片段，可以接在 `linked.passages` 后面减少传给回答模型的无关正文。将 `dependencies.scorer` 绑定到实现 `PairScorer` 的交叉编码器，把该过滤器加入 `recall.dependencies.passage_filters`。`max_pairs` 默认为 64，`max_passages` 默认为 12。候选数在两者之间时调用一次打分服务，按分数保留原文区间。同分时沿用输入顺序，最后由组装器决定呈现顺序。候选数小于或等于 `max_passages`，或超过 `max_pairs` 时保留原候选。过滤器复用记忆引擎对模型调用、来源留存和授权区间的约束。

可在该绑定的 `options` 中设置 `timeout_seconds = 4.0` 来限制一次片段打分的等待时间。SDK 的截止时间到达后，召回沿用进入片段精排前的原文区间及原有预算。打分器自身报错仍按原错误契约返回。省略该选项时由宿主打分器决定超时。交付回执中的 `passage_filter_abstained` 同样记录截止后的放弃筛选。

如果候选经常超过服务上限，可在具名绑定的选项中设置 `overflow_prefilter = true`，或用 `CrossEncoderPassageConfig(overflow_prefilter=True)`。超限时最多将向上取整的一半精排名额分配给包含稀缺查询词的片段，其余按上游顺序选取。没有可区分的查询词时保留原候选。每次至多按 `max_pairs` 打分，最终仍交付原文坐标。

`CrossEncoderRanker(scorer, max_candidates=64, rrf_k=60)` 将初排和交叉编码器的名次按等权倒数排名加和，分数相同按初排先后决定。参与重排的候选在前，重排范围外的候选按初排顺序补充。使用具名配置时为 `cross_encoder.rank` 设置 `options = {"max_candidates": 64, "rrf_k": 60}`，并绑定 `scorer`。省略 `rrf_k` 时按交叉编码器分数重排。

### 长候选的查询窗口重排

长候选可使用 `CrossEncoderRanker(WindowedPairScorer(scorer, max_chars=800, overlap=160, max_windows_per_text=32), rrf_k=60)`。评分器逐窗口打分，取最高分代表候选。窗口超出上限时先沿全文等距选取原文坐标，包含开头和末尾，然后仅截取入选的正文。窗口仅用于计算相关性，召回返回的证据沿用原文、引用和字符预算。通过具名配置接入时，新增 `windowed.scorer` 绑定，将其 `dependencies.scorer` 指向宿主提供的 PairScorer，再把 `cross_encoder.rank` 的 `dependencies.scorer` 指向该窗口评分器绑定。

若正文中间的查询命中常被等距取样跳过，可在 `windowed.scorer` 上设置 `focus_query = true`，或在 Python 构造时传入 `focus_query=True`。至少配置三个窗口。当长文超出窗口数量上限时，按查询词定位一个原文区间，替换离它最近的内部取样窗口。首尾和窗口数保持一致。短来源、无查询词命中的来源继续使用原取样规则。

宿主的重排服务应能一次接收该批全部窗口。可先按 `max_candidates × max_windows_per_text` 估算单次请求上限，再根据服务对条数和请求体大小的限制配置。例如 32 条候选、每条最多 4 窗时，单次请求最多 128 个打分对。评估时分别观察长文尾部证据能否进入最终上下文及在线重排 P95/P99。

`VectorRetriever(index, embedding, project_matches=False)` 仍使用来源的分块向量，检索时使用匹配分块的得分排序完整来源引用。适合宿主需要完整文档段、消息或操作经历的场景。核心仍回读原始版本并执行使用限制和完整正文预算，超过预算的来源不会被选入。通过 `vector.search` 的 `options: {"project_matches": false}`，或 `create_memory(embedding=embedding, vector_project_matches=False)` 均可启用。默认 `True` 时，向量通道返回匹配的原文区间。

### 用上下文重排已通过复核的证据

`CrossEncoderRanker(scorer, context_store=store, context_chars=256)` 会在打分时为候选添加同一空间、连接和会话中的前后一条消息。邻近消息必须已经通过本次召回的原文及使用限制检查。重排器按本次读取范围批量读取精确来源版本的 `locator.session` 和 `locator.ordinal`。同一可见位置有多条消息时，该位置不作为锚点或邻句。`context_chars` 限制每侧提交给打分器的正文字符数。最终证据仍由核心按候选原文、引用和请求预算生成。通过具名绑定启用时，使用 `contextual_cross_encoder.rank`，`dependencies` 绑定 `scorer` 与 `store`，再将该绑定指定为 `recall.dependencies.ranker`。直接调用上下文重排器时传入 `rank_scoped(access, query, candidates, budget)`。

在 `contextual_cross_encoder.rank` 的选项中设置 `context_requires_query_gain = true`，可将邻句限制在正文不超过 `context_chars` 的候选。邻句实际可见区间内须有候选自身缺少的完整查询词。英文和数字词至少三字符，中文单字可参与。该选项默认关闭，候选的授权范围、打分条数和最终原文交付沿用原流程。

## 限制在线模型重排等待

宿主可在 `RecallPipeline(..., rank_timeout_seconds=4.0)` 设置重排阶段的等待上限，或在现有 `recall.pipeline` 的 TOML 绑定上增加一个选项。

```toml
[[bindings]]
name = "recall"
plugin_id = "recall.pipeline"
[bindings.options]
rank_timeout_seconds = 4.0
[bindings.dependencies]
retrievers = ["search", "vector"]
ranker = "reranker"
```

该选项默认关闭。它覆盖模型重排及重排器内部重试。到期时请求取消重排。重排器声明 `include_unranked=True` 时，同批证据按融合分数继续组装，`RecallTrace.stages` 记录 `model_ranker_timed_out`。声明必须经模型选择的重排器会把超时返回调用方。评分器自行抛出的错误和调用方主动取消会照常传递。

回退使用已投影的证据，继续走请求原有的组装和最终核验，遵守读取范围、来源规则和预算。SDK 与 HTTP 共用此设置。自定义重排器和评分器需要使用可取消的异步 I/O，`rank_timeout_seconds` 不负责其他召回阶段的等待。

### 保留按时返回的重排分数

用 `CrossEncoderRanker(scorer, batch_timeout_seconds=4.0)` 启用批次超时。通过 TOML 装配时，在现有的 `cross_encoder.rank` 或 `contextual_cross_encoder.rank` 绑定中增加同名选项。默认关闭。请先验证打分服务支持并发调用且同一查询的分数可跨批比较。

```toml
[bindings.reranker.options]
batch_timeout_seconds = 4.0
```

重排器按候选顺序交错分成两批并行打分。两批都完成时统一排序。一批超时时，已评分证据只在它们原先占用的位置之间重排，其余证据保持融合顺序。两批都超时则继续使用融合排序。追踪记录实际评分条数和未评分条数。评分服务主动返回错误时，召回取消同轮尚未完成的批次并传递原异常。若同时配置了整个重排阶段的 `rank_timeout_seconds`，请为批次超时后的组装留出余量，否则外层超时会取消整个重排。

### 大请求按候选字符数分批

对单次请求常包含大量长候选的评分服务，可显式启用按负载分批。下例在 `cross_encoder.rank` 或 `contextual_cross_encoder.rank` 的既有选项上配置，也可把同名参数传给 `CrossEncoderRanker`。

```toml
[bindings.reranker.options]
batch_max_chars = 524288
max_parallel_batches = 2
batch_timeout_seconds = 8.0
```

`batch_max_chars` 按查询和实际参与评分的候选正文字符数计算。候选按初排顺序装入批次，单个候选超过目标时完整单独发送。启用字符上限后，`max_parallel_batches` 控制同一请求的并发数。`batch_timeout_seconds` 是整轮评分共用的截止时间，到时停止派发并取消尚未完成的任务。已收到的分数继续参与重排，未评分的候选留在初排位置。服务返回错误时仍传递原异常。

请在实际评分服务上验证不同批大小的分数可比性。该配置主要约束请求体大小和等待，实际候选保持完整。它与令牌上限或传输字节上限各自独立。该模式缺省关闭，见[原生检索复验](../../benchmarks/advanced.md#按候选负载给在线精排分批)。

### 使用宿主提供的重排查询

宿主已持有明确的任务目标时，可以用完整查询检索候选，单独把目标交给重排器。直接构造时传 `RecallPipeline(..., rank_query_attribute="task_intent")`。在现有的具名 TOML 绑定上可设置同一选项。

```toml
[bindings.recall.options]
rank_query_attribute = "task_intent"
```

```python
await app.engine.recall(
    scope,
    "当前工作区包含历史订单资料，用户正在核对发票。",
    budget=4000,
    attributes={"task_intent": "查找历史订单的开票方式"},
)
```

HTTP 的 `/v1/recall` 请求通过同名 `attributes` 字段传入目标。词法和向量检索、扩展及组装继续使用原查询。重排选项未设置时，或请求未提供所选属性时，重排也使用原查询。存在候选且排序查询取自属性时，追踪记录 `rank_query_from_attribute` 计数。遇到模型重排超时，另有 `model_ranker_timed_out` 记录。配置复用当前读取范围、证据预算和模型使用限制。

### 限制在线查询编码等待

模型版 Advanced 的在线查询向量编码默认最多等待 4 秒。可在 `vector` 绑定上调整，例如设为 6 秒。

```toml
[bindings.vector.options]
query_timeout_seconds = 6.0
```

超时会取消本次在线编码及客户端内部重试。混合召回可用其他通道已返回的授权候选继续融合，追踪记录 `vector_query_timed_out`。其他通道也没有候选时，返回查询编码超时，便于区分请求失败和正常空结果。向量索引读取、后台分块编码、调用方取消和编码模型自身返回的错误维持原有处理方式。未配置等待上限的装配由模型客户端决定超时。SDK 和 HTTP 加载相同配置。


## 限制模型重排的输入大小

在宿主已有 `Model` 实例 `model` 和检索器列表 `retrievers` 时，可以直接构造重排器。

```python
from best_memory.plugins.retrieval.model_retrieval import ModelEvidenceRanker
from best_memory.plugins.retrieval.pipeline import RecallPipeline

ranker = ModelEvidenceRanker(
    model, batch_chars=16000, max_items=24, max_candidates=160,
    max_parallel_batches=2, include_unranked=True,
)
pipeline = RecallPipeline(retrievers, ranker=ranker)
```

具名配置使用 `model.rank`，在 `dependencies` 中将 `model` 指向模型绑定，在 `options` 中填写相同参数。再将 `recall.pipeline` 的 `ranker` 依赖指向此绑定。

- 从初排去重后的前 `max_candidates` 条取材。每批的 `batch_chars` 限制实际发给模型的 JSON 字符数，包含查询、序号、说话人、主体、日期、正文、转义和分隔符。系统指令、结构约束和模型输出不在此限制内。服务商的 token 限额需另外预留。
- 一条证据单独放入仍超限时，不截取正文，也不发给重排模型。其他可放下的证据照常分批。每批重新从 0 编号，每批最多选 `max_items` 条，同时最多执行 `max_parallel_batches` 批。
- 默认 `include_unranked=True`，超限、超出候选数量或模型未选中的证据会按原顺序排在选中项后面，最终交付仍受召回预算和范围限制。只允许模型选中的证据时设置为 `False`。当所有证据都超限，该设置会使结果为空。
- 从仅统计正文的版本迁移时，原配置可能产生更多批次。对于长来源，可先用[命中区间](#让词法窗口围绕命中词取原文)或[片段筛选](#在命中范围内提取关联片段)收窄材料。

## 让发言人参与全文检索

聊天记录中，作者通常不会在正文重复自己的名字。如果宿主允许将 `Source.speaker` 用于检索，可把现有的全文通道换成 `speaker.bm25`。它使用本次授权语料，按文档计分。下例仅依赖 InMemory。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def main():
    space = SpaceRef("example", "team")
    access = AccessContext("example", "reader", {space}, {space})
    config = {"bindings": {"search": {
        "plugin_id": "speaker.bm25",
        "dependencies": {"store": "store"},
    }}}
    async with BestMemory(config, environ={}) as app:
        ref = SourceRef(space, "inline", "note-1", "v1")
        await app.engine.observe(access, space, [Source(ref, {}, "Mina", None, "周五交付。")])
        hit, = await app.engine.recall(access, "Mina", 128)
        print(hit.speaker, hit.text, hit.spans)

asyncio.run(main())
```

输出为 `Mina 周五交付。 ()`。直接用类装配时传 `LexicalRetriever(store, include_speaker=True)`，类从 `best_memory.plugins.retrieval.retrievers` 导入。组合向量时只替换 `recommended_config()` 中名为 `search` 的绑定 ID，保留 `store` 依赖及 `host.embedding` 的原注册。

- 发言人参与词频及逆文档频率。文档长度和平均长度只按正文计算，查询没有命中任何可见发言人词元时，分数及顺序与普通 BM25 相同。词元匹配不能识别同名人物，也不能推断原文描述的主体。说话人只存通用角色时，应先复核效果。
- 仅处理可读空间和引用范围内、当前有效且有可检索正文的来源。没有正文的动态来源仍由提供方决定如何检索。发言人不会拼入正文，不用作授权或身份认证。派生记忆沿用原来的索引字段。
- 只支持 `scoring_unit="document"`。设置 `span_chars` 后，窗口仍在原文内定位。只有发言人命中而正文无词命中时，内置窗口检索返回全文候选，仍须满足交付预算。自定义 `locator` 仅能在真实正文上选择区间。

## 用相邻词对补充全文检索

例如检索“上海银行”时，可让有序相邻字参与文档级 BM25。普通词频仍按原文计，补充特征按每篇出现与否计一次，文长不增加。先按可读空间及 `allowed_refs` 收窄文档，再计算频率。缺少有序词对的查询保持原始 BM25 行为。该方法在[两套各 120 题的开发历史](../../benchmarks/lexical-evidence.md)未改善题级完整性，默认关闭。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_phrases(encoder):
    """只给全文通道增加特征，复用推荐版的向量通道与预算。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    base = recommended_config()
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "features": "phrases"})
        if b.name == "search" else b for b in base.bindings
    )
    features = PluginBinding("phrases", "bigram.features")
    return BestMemory(replace(base, bindings=(*bindings, features)), registry, environ={})
```

通过 `async with with_phrases(encoder) as app` 打开，照常调用 `app.engine.observe` 和 `app.engine.recall`。只使用 InMemory 的全文通道时可直接传 `BestMemory({"bindings": {"phrases": {"plugin_id": "bigram.features"}, "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store", "features": "phrases"}}}}, environ={})`。

`features` 依赖实现 [PassageFeatures](../../src/best_memory/plugins/retrieval/passages.py)，也可直接构造 `LexicalRetriever(store, features=BigramFeatures())`。自定义类实现 `extract(self, text: str) -> set[str]`，注册到 `passage_features` 端口后替换 `bigram.features`。仅在本机对查询和每个获准字段使用同一规则，避免缓存原文。返回的独立查询词会被去除以免重复计分。内置词对不跨标点、换行或标题与正文边界。该依赖要求 `scoring_unit="document"`。词对不会写入正文，窗口定位器仍只接收原始单词的权重。

## 优先保留单个通道的靠前命中

全文和向量通道各有擅长的输入。希望保留某个通道独自排在前面的命中时，可以把融合器换成 `best_rank.fusion`。同一引用在各通道的名次分别为 2 和 80，另一条为 3 和 3，此时前者优先。最佳名次相同才按倒数排名之和排序，再相同则保持按通道首次出现的先后。不同版本的引用独立计算。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig

def with_best_rank(encoder):
    """保留推荐版的两个通道和预算，只替换融合器。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    base = recommended_config()
    bindings = tuple(
        replace(b, plugin_id="best_rank.fusion") if b.name == "fusion" else b
        for b in base.bindings
    )
    return BestMemory(replace(base, bindings=bindings), registry, environ={})
```

把宿主的 `EmbeddingModel` 实例传给 `async with with_best_rank(encoder) as app`。直接组合时可以用 `best_memory.plugins.retrieval.fusion.BestRankFusion(k=60, merge_channel_spans=False)` 作为 `RecallPipeline` 的 `fusion`。默认从名次最靠前且带区间的通道取区间，打开合并后轮流取各通道的命中。对外分数为 `1 / (k + 最终名次)`，名次从 1 开始。依赖分数阈值的下游需重新验证。

这种排序也会抬高单个通道的噪声。在 120 题对话开发回放中，补回 4 条标注消息，又丢失 5 条。推荐版保留 `rrf.fusion`。

## 按通道内的分差融合

当每个通道都是分数越大越相关时，可把上例的 `plugin_id="best_rank.fusion"` 改为 `plugin_id="relative.fusion"`，不传其他选项。手工组装时传入 `best_memory.plugins.retrieval.scoring.RelativeScoreFusion()` 作为流水线的 `fusion`。如果向量库返回的是距离，先在检索器中转成越大越好的有限分数。

同一精确版本在各通道内先取最高分。在每个通道分别计算 `(分数 - 最低分) / (最高分 - 最低分)`，再对同一版本求和。只有一项或全体同分时，每个命中贡献 1，未命中贡献 0。非空原文区间取各通道中排名最前的一份。输出分数取决于本次候选池，不能跨请求当作置信度。

例如全文通道的 A、B、C 得分为 100、75、0，向量通道的 B、A 得分为 0.5、−0.5。B 的融合分是 1.75，A 是 1，C 是 0。极端值会压缩其他命中的分差。该策略保持可选，推荐版仍使用 RRF。

## 优先补齐首条命中所在的连续段

宿主希望把一次操作或一段对话的局部上下文一起交给模型时，可选 `anchor.compose`。它只使用排序器已经交给组装器的候选。与固定选材的 `session.compose` 相比，这个插件允许换掉一部分已选来源。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_anchor(encoder):
    """先按推荐预算选材，只有能完整交付首条命中附近的原话时才尝试替换。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    base = recommended_config()
    anchor = PluginBinding("ordered", "anchor.compose", {"preserve_roles": ["user"]},
                           dependencies={"store": base.storage, "delegate": "composer"})
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "composer": anchor.name})
        if b.name == base.recall else b for b in base.bindings
    )
    return BestMemory(replace(base, bindings=(*bindings, anchor)), registry, environ={})
```

用 `async with with_anchor(encoder) as app` 启动。也可以直接给流水线传入 `best_memory.plugins.retrieval.session.AnchorComposer(store, delegate)`。宿主需在来源定位里给出 `session` 与整数 `ordinal`。执行过程如下。

1. 先用 `delegate` 产生正常选择。取实际交付的第一项作为中心。若首项不是完整来源，或已选中所有候选，保留原选择。
2. 按精确版本查询定位。仅同空间、连接和会话内、序号连续、未裁剪的候选可成段。候选中有重复序号或已知会话内有缺序项时，不对该会话成段。未召回、不可见或只返回摘录的中间消息会形成断点。
3. 若整段已经入选，保留原顺序。否则把该段按原序放到最前，其他候选保持相对顺序，再由同一个委托组装器分配预算。任一段内引用未能入选就整批沿用原选择。默认预算组装器会按新顺序计入位置开销。

例如排名为 A2、B1、A4、A1、A3，未声明角色，限四条、字符充足时，改为 A1、A2、A3、A4。若只允许三条，这段放不下，仍为 A2、B1、A4。插件不读取候选池外的来源，不保证整段覆盖一次完整任务。

示例用 `preserve_roles` 保护宿主在 `locator.role` 中标为 `user` 的已选来源。若 B1 属于此类，四条的预算无法同时容纳连续段和 B1，仍用原选择。只有受保护的版本被挤掉时，才在段后优先排列这些版本并再试一次。默认空列表关闭保护。直接构造时可传 `config=SelectionProtectionConfig(preserve_roles=("user",))`，配置类和组装器均从 `best_memory.plugins.retrieval.session` 导入。自定义委托和计费函数必须可重复执行且无副作用，单次召回最多调用三次委托。

### 长任务保留起点、首条命中和末端状态

例如多轮修改计划时，需要同时展示最初约束、与当前问题有关的修改和最近状态。把上例的 `anchor.compose` 改成 `boundary.compose`，其他配置不变。也可直接以 `BoundaryComposer(store, delegate, config=SelectionProtectionConfig(preserve_roles=("user",)))` 构造，类从 `best_memory.plugins.retrieval.session` 导入。仍由委托组装器核算每条的实际位置费用。

以排名 A2、B1、A4、A1、A3 为例，限三条且无保护角色，原有完整 A1 至 A4 段无法放下。新插件可以先交付 A1、A2、A4。若 B1 是原已选且受保护的用户消息，此时三条额度无法同时满足四个引用，就保留原选择。若 A3 不可见，连续段止于 A2。此时 A4 不会作为末端被强制加入，已授权的 A4 仍能按普通相关性入选。

端点只指本次可见、已经入围、序号连续的完整来源。不能据此保证找到了真实的会话开头、全部中间过程或全局最新版本。所需成员已全部入选时不重排。它可能替换其他证据或拆开已选的工具调用与返回。见[对话、工具及连续计划回放](../../benchmarks/anchor-delivery.md#长任务优先保留连续段的两端)。

### 重排时保护已经选中的完整工具对

新版把 `RoleProtectionConfig` 改名为 `SelectionProtectionConfig`。`anchor.compose`、`boundary.compose` 和 `neighbor.compose` 都支持可选的 `preserve_complete`，默认关闭。需要同时保护用户请求与完整工具交互时，在上例 `with_anchor` 中把 `anchor` 绑定改成以下内容。

```python
anchor = PluginBinding("ordered", "boundary.compose",
                       {"preserve_roles": ["user"], "preserve_complete": True},
                       dependencies={"store": base.storage, "delegate": "composer"})
```

直接构造可用 `BoundaryComposer(store, delegate, config=SelectionProtectionConfig(preserve_roles=("user",), preserve_complete=True))`。配对和 `pair.compose` 共用同一检查。宿主在 `Source.locator` 声明相同的 `session`、`pair_id`，两端的 `pair_role` 依次为 `request` 和 `response`，整数 `ordinal` 递增。返回如提供 `request_ref`，其 `source_id` 和 `source_version` 也要与请求一致。

只保留原预算中已同时入选的完整两端。缺端、同一会话存在冲突、来源被截取或只有一端原本入选时，不为另一端预留名额。不补读不可见的原文，也不强制调整两端次序。需要将两个独立候选合并计费和按请求在前的顺序交付时，可使用 `pair.compose`。

### 保留选材并按会话复序

工具返回与问题更相似时，检索可能把返回排在对应调用之前。若需要先保留两端，再按会话内的来源序号阅读，可把 `session.compose` 放在最外层。下面是独立的 SDK 示例，沿用推荐配置的检索通道和预算组装器。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_chronology(encoder):
    """先确定交付哪些证据，再在同一会话占据的位置内恢复原序。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    base = recommended_config()
    protected = PluginBinding("ordered", "boundary.compose",
                              {"preserve_roles": ["user"], "preserve_complete": True},
                              {"store": base.storage, "delegate": "composer"})
    order = PluginBinding("chronological", "session.compose",
                          dependencies={"store": base.storage, "delegate": protected.name})
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "composer": order.name})
        if b.name == base.recall else b for b in base.bindings
    )
    return BestMemory(replace(base, bindings=(*bindings, protected, order)), registry, environ={})
```

用 `async with with_chronology(encoder) as app` 启动。假设选中了会话 A 的返回、会话 B 的消息、会话 A 的请求，且 A 的请求序号更小。结果依次为 A 的请求、B 的消息、A 的返回。它不会把 A 的两条消息移到一起，也不会补回未选的消息。位置费变化导致超预算时，外层保留内层交付顺序。请按 SDK 返回的次序渲染。可参阅[固定选材回放](../../benchmarks/anchor-delivery.md#固定选材后的会话复序)。

## 让相邻原话参与选材

一条回复可能只写了代词或数值，上一条消息才包含主题。若两条都进入了候选池，`neighbor.compose` 可在分配预算前调整顺序。只使用本次候选的原始排名，不调用模型，也不扩展候选池。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_neighbor_support(encoder):
    """用原有预算组装器作为 delegate，避免宿主的格式开销失效。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    base = recommended_config()
    wrapper = PluginBinding("ordered", "neighbor.compose", {"preserve_roles": ["user"]},
                            dependencies={"store": base.storage, "delegate": "composer"})
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "composer": wrapper.name})
        if b.name == base.recall else b for b in base.bindings
    )
    return BestMemory(replace(base, bindings=(*bindings, wrapper)), registry, environ={})
```

1. 写入时由宿主给 `Source.locator` 提供可靠位置，例如 `{"session": "design-42", "ordinal": 7}`。同一会话内序号为整数，只有差 1 的原话可互相支持。不同空间、连接和会话隔离。可见候选中同一会话有缺失或重复序号时，整个会话不参与调整。
2. 用 `async with with_neighbor_support(encoder) as app`，按通常方式调用 `app.engine.observe` 和 `app.engine.recall`。组装器按指定来源版本批量读取定位信息。直接组合可用 `best_memory.plugins.retrieval.session.NeighborComposer(store, delegate)`，其中 `delegate` 可传 `BudgetComposer()`。如果不使用向量，可在裸实例的具名绑定中增加 `select` 指向 `budget.compose`，将上述 `delegate` 改为 `select`，再把 `recall.dependencies.composer` 指向 `ordered`。
3. 候选排第 8，直接邻居最靠前的是第 2，则按 (8 + 2) / 2 = 5 参与选材。同分保持原序。没有更靠前的邻居时保留自身排序键。这个调整只计算一次，不沿整段对话传播，不修改原始分数、正文和引用。

如果只想让内容互补的相邻发言参与选材，可在 `neighbor.compose` 的选项中设置 `{"require_complementary_terms": True}`。两条已获准的相邻原话须来自不同发言人，而且各自都包含对方未覆盖的查询词。匹配只使用实际入围的正文，裁剪后看不到的内容不计入。直接构造时传入 `config=NeighborConfig(require_complementary_terms=True)`。普通名次融合和默认装配不受这个选项影响。

示例用 `preserve_roles=["user"]` 保护原本能入选的用户消息。宿主须在 `Source.locator["role"]` 填入真实角色，例如 `{"session": "design-42", "ordinal": 7, "role": "user"}`。插件按精确字符串匹配，不能从发言人或正文推断。直接装配可传 `config=SelectionProtectionConfig(preserve_roles=("user",))`。默认空列表关闭保护。

如果重排结果漏掉受保护的候选，插件会用原排序调用同一个 `delegate`，确认哪些受保护引用原本能入选。发生实际丢失时，将这些引用固定在原候选队列的位置，其余位置依次填入相邻重排后的候选，再交给同一组装器。如果因为字符成本、格式开销或层限额仍有丢失，整批沿用原选择。原队列位置与最终展示顺序可能不同。

默认关闭保护时只调用一次委托。开启后最多调用三次，组装器和格式计费函数应当可重复调用且无副作用。保护对象是本次候选中的精确来源版本，不能强制引入原本无法入选的候选，也不能替代请求范围检查。

最终交付仍受 `delegate`、字符、条数和宿主格式开销约束。相邻发言可能挤掉另一条直接命中，工具调用和返回也可能分离。需要保证配对时参考[一起交付请求与响应](#一起交付请求与响应)。只希望恢复已选内容的会话顺序时使用 `session.compose`。两项新插件均需要显式启用。

### 保留前排证据再补邻句

`retained_neighbor.compose` 先按普通字符和条数预算选出证据，保留最靠前的 `retain_percent` 比例，按条数向上取整。只有这部分未裁剪的原话能作为邻接锚点。插件按锚点顺序，从本次获准的候选中优先选取同一空间、连接和会话内序号差 1 的消息。缺少整数序号或位置冲突的消息不建立邻接。尾部仍按真实格式成本和原有预算交付。

```python
config = {"bindings": {
    "neighbors": {
        "plugin_id": "retained_neighbor.compose",
        "options": {"retain_percent": 90},
        "dependencies": {"store": "store"},
    },
    "recall": {"dependencies": {"composer": "neighbors"}},
}}
memory = BestMemory(config)
```

在推荐装配中，可把前一节的 `wrapper` 替换为 `PluginBinding("ordered", "retained_neighbor.compose", dependencies={"store": base.storage})`，其余装配方法相同。若要沿用 Advanced 的来源覆盖、层级名额或其他组装配置，将当前组装器绑定到 `delegate`。例如在前述依赖中设置 `"delegate": "composer"`。前缀和邻句加入后的选材均由同一个委托计费。直接构造可传入 `RetainedNeighborComposer(store, delegate=composer, config=RetainedNeighborConfig(retain_percent=90))`，从 `best_memory.plugins.retrieval.session` 导入。参数为 1 至 100 的整数，默认 90，设为 100 时直接使用原组装结果。[开发配对](../../benchmarks/dialogue-delivery-limit.md#保留前-90-原证据后的邻句试验)

宿主有明确的回复关系时，可将 `options` 设置为 `{"retain_percent": 90, "interaction_only": True}`，也可直接使用 `RetainedNeighborConfig(interaction_only=True)`。插件沿用[请求与响应的定位契约](#一起交付请求与响应)。同一个会话内按 `pair_id` 和 `pair_role` 校验交互，回复如果提供 `request_ref`，必须匹配精确请求版本。序号只用于验证先后。选中前缀的完整原话可以提升其相关回复或请求的候选优先级，最多用相同委托再选一次。只有确实补齐至少一组、原前缀和之前已完整交付的各组均保留，才采用新结果。缺少可信链接、没有权限读取另一端或预算不足时，沿用普通组装结果。

会话有可靠的原始序号与发言者字段时，可使用 `options={"retain_percent": 90, "adjacent_speakers": ["user", "assistant"]}`，或直接构造 `RetainedNeighborConfig(adjacent_speakers=("user", "assistant"))`。角色值对应宿主写入的 `Source.speaker`，先后顺序按 `locator.ordinal` 决定。它只为同一空间、连接和会话内序号连续的两条完整原话选材。另一端必须已入围并通过授权与版本核验。只在原交付前缀和此前完整的组均保留、且新增完整组时采用新结果。这个选项不会向来源或语义库写入回复关系，与 `interaction_only` 二选一。

### 用一条较低排名的原话补齐相邻发言

`adjacent_swap.compose` 是显式启用的组装选项。保留原来已选内容的相对顺序。当一条完整发言已入选，紧邻的完整发言只因字符预算落选时，可用它替换一条排在锚点之后的独立原话。已有成对发言、工具交付组和已入选派生证据引用的原话均受保护。插件以请求原有格式重新计算费用，并让同一委托按原有约束验证替换。只有整份调整后的交付仍被接受时才采用替换，否则沿用原选择。

```toml
[bindings.composer]
plugin_id = "budget.compose"

[bindings.adjacent_swap]
plugin_id = "adjacent_swap.compose"

[bindings.adjacent_swap.options]
adjacent_speakers = ["user", "assistant"]

[bindings.adjacent_swap.dependencies]
store = "store"
delegate = "composer"

[bindings.recall.dependencies]
composer = "adjacent_swap"
```

通过 `BestMemory(config_file=...)` 使用以上配置。已有 Advanced 宿主装配可按同样方式覆盖 `recall` 的组装器依赖，例如使用 `examples.evaluation_candidate:shared_advanced_from_config`，并将 `delegate` 指向该装配的原组装器。角色必须是两个不同的发言者标识，默认依次为 `user` 和 `assistant`。宿主在 `Source.locator` 中提供可靠的 `session` 与 `ordinal`。插件只比较当前授权候选，不搜索池外原话，也不把邻接写作回复关系。委托需要报告实际字符预算淘汰，例如内置 `budget.compose`。[开发实验](../../benchmarks/advanced.md#保留相邻的用户发言与助手回应)

### 条数触顶后用重排器补一条邻句

`scored_neighbor.compose` 先调用现有组装器。达到请求的证据条数上限后，取原交付前八条完整原话，在本次候选中找同一空间、连接和会话内序号相差 1 的邻句。保留原选材前缀，允许替换末尾一条可独立交付的原话。工具交互与派生证据引用的末项受保护。加入的新原话须符合原字符预算及格式计费，整份结果交给同一个委托确认。

插件的 `scorer` 依赖接受 `PairScorer`。由召回会话按精确版本取得获准用于模型的候选正文，复核实时读取策略、撤回及使用限制，再以原始查询对候选打分。评分器接收实际候选正文及说话人、主体和发生时间。临时证据、被裁剪的版本及来源策略禁止外发的正文不进入评分。选出得分最高且可交付的邻句。同分沿用锚点及候选原顺序。候选为空、原预算不足或评分超过设置的等待时间时，沿用原交付。追踪中的 `composition_source_scoring` 为实际评分请求耗时，`composition_sources_scored` 为已核验打分条数。

[Advanced 配置示例](../../examples/advanced_scored_neighbor.toml) 适用于 `examples.evaluation_candidate:shared_advanced_from_config`，其 `host.scorer` 复用宿主提供的共享重排适配器。业务可通过 `registry.add("host.scorer", "scorer", EmptyConfig, lambda _: scorer)` 注入已配置的 `PairScorer`。使用 `BestMemory(config_file=..., registry=registry)`，并在原有 binding 中保留 `composer` 作为委托。`anchors` 默认 8，`score_timeout_seconds` 默认 2 秒，等待上限涵盖候选复核和评分。

直接构造可用 `best_memory.plugins.retrieval.session.ScoredNeighborComposer(ScoredNeighborConfig(), store, delegate, scorer)`，将它作为 `RecallPipeline(..., composer=...)` 的组装器。独立 HTTP 用 `create_app(memory)` 共享同一装配，或通过 `best-memory serve --factory` 加载宿主的可信工厂。直接调用组装器时，缺少召回会话的评分能力会沿用委托结果。[同题原生开发试验与触发范围](../../benchmarks/sota-reference.md#在漏交题中区分缺原话与证据位置)

## 让词法窗口围绕命中词取原文

固定窗口可能把完整词拆开。文档级定位和片段级 BM25 都只计完整落在窗口里的词，避免把 catapult 的前半截计作 cat。若查询词本身跨越窗口边界，选择 `term.window` 可以把窗口移到该词附近。文档级 BM25 的来源顺序不变。

```python
from best_memory import BestMemory

config = {"bindings": {
    "position": {"plugin_id": "term.window"},
    "search": {"plugin_id": "lexical.bm25",
               "dependencies": {"store": "store", "locator": "position"},
               "options": {"scoring_unit": "document", "span_chars": 800,
                           "span_overlap": 160, "max_spans_per_ref": 3}},
}}
memory = BestMemory(config=config, environ={})
```

在 `async with memory` 中按常规调用 `memory.engine.recall`。直接构造时导入 `best_memory.plugins.retrieval.localization.TermWindowLocator`，传给 `LexicalRetriever(store, span_chars=800, span_overlap=160, max_spans_per_ref=3, locator=TermWindowLocator())`。省略 locator 继续使用固定分窗。定位器要求提供 span_chars，不能与片段级计分一起使用。

每个能完整放下的匹配词产生两个候选窗口，分别把词放在中间和右端。靠近正文两端时向内移动。例如在 `.....cat...dog.....` 中，宽度为 9 的居中窗口只能覆盖一个词，右端对齐可以同时交付 `cat...dog`。对非负权重，任一窗口左移到最右命中贴边或到达文首都能保留所有完整命中，因此首个窗口能取得最高覆盖分。

窗口分数为不同查询词的逆文档频率除以该词在本文出现次数的平方根后求和。同一窗口里的重复词只贡献一次。同分优先居中，再按原文顺序取舍。多窗口按分数依次选择，`span_overlap` 限制最大重叠，`max_spans_per_ref` 限制条数，多窗组合不保证全局最优。仅原始来源使用定位器，派生记忆中的标题和声明没有可靠的原文偏移。

### 先分配命中窗口，再补全文

长来源在同一预算里竞争时，可组合 `term.window` 和 `coverage.spans`。下例沿用推荐版的向量分块宽度。只改变词法命中的交付区间及其预算分配，文档分数、向量检索和 RRF 均保持原配置。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_term_windows(encoder):
    """从已授权版本定位词法窗口，剩余预算交给原文区间选择器。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    base = recommended_config()
    width = next(b.options["max_chars"] for b in base.bindings if b.name == "chunker")
    bindings = []
    for b in base.bindings:
        if b.name == "search":
            b = replace(b, options={**b.options, "span_chars": width},
                        dependencies={**b.dependencies, "locator": "locator"})
        elif b.name == base.recall:
            b = replace(b, dependencies={**b.dependencies, "span_selector": "coverage"})
        bindings.append(b)
    config = replace(base, bindings=(
        *bindings, PluginBinding("locator", "term.window"), PluginBinding("coverage", "coverage.spans"),
    ))
    return BestMemory(config, registry, environ={})
```

用 `async with with_term_windows(encoder) as app` 调用。每篇词法命中的长来源先提供一个窗口。若同版本还获准交付全文，例如未投影区间的向量通道也命中，预算允许时可以恢复全文。纯向量命中仍按整篇竞争。短来源可直接交付，字符和条数仍按最终格式计费。

`Evidence.spans` 为空表示全文，非空时用 `start_char` 与 `end_char` 在原版本取左闭右开的区间。不能将窗口当作完整对话、完整工具调用或整条事实更新。该组合会牺牲前后文，建议在接入前同时核对来源是否命中、消息是否完整以及原生任务是否改善。

### 从结构化原文交付完整字段

`json.fields` 可从完整可见的 JSON 对象取出宿主指定的顶层字段。它保留字段名、原始转义、值和在原文中的字符区间，支持字符串、数字、对象和数组。其中 `fields` 是必需字段，`optional` 仅在源中有该字段时加入。多个区间保留文档原序，之间使用 SDK 的原文区间分隔符。宿主可直接把结果作为模型可见的原文片段交付。

通过 `connection_ids` 将字段契约绑定到产生该 JSON 结构的来源连接。混合召回时，其余连接和派生记忆沿用收到的正文和区间，同名字段也一样。显式空列表跳过字段投影。省略该选项时，筛选器检查本次收到的所有完整输入。

将筛选器放在 `passage_filters`，并绑定 `all.spans` 令每个来源的全部选中区间作为一组进入预算组装。字段组超限时整个来源不入选，避免只交付请求或只交付结果。召回会话通过 `TextChunk.covers_source` 标记覆盖整份正文的输入。部分命中即使恰好可以解析为 JSON 对象，也沿用原有区间。缺少必需字段、重复顶层键或无法解析的输入同样沿用原有区间。空正文跳过字段交付，可按引用回读。

```python
from dataclasses import replace

from best_memory import recommended_config
from best_memory.runtime import PluginBinding

base = recommended_config()
bindings = tuple(
    replace(binding, dependencies={
        **binding.dependencies,
        "passage_filters": ["artifact"],
        "span_selector": "field_group",
    }) if binding.name == base.recall else binding
    for binding in base.bindings
)
config = replace(base, bindings=(
    *bindings,
    PluginBinding("artifact", "json.fields", {
        "fields": ["request", "result"],
        "optional": ["submitted_at"],
        "connection_ids": ["inline"],
    }),
    PluginBinding("field_group", "all.spans"),
))
# 注册 host.embedding 后，将 config 和注册表传给 BestMemory。
```

SDK 仍用完整原文建立索引并提供按引用读取。筛选只影响当前召回的交付内容，不复制或改写原文，也不会让权限范围外的字段进入请求。适合来源提供方已经区分主要产物和附加轨迹的情况。需要审计附加内容时，从结果的版本引用回读。参见[宿主注入方式](assembly.md#如何选择配置)。


### 用剩余预算交付完整记录

同一来源同时包含主请求、最终产物和很长的操作记录数组时，可以将 `recall.dependencies.composer` 绑定到 `json.records.compose`。它先用正常的召回排名和预算分配主字段，再用剩余字符预算纳入查询相关的完整数组元素，已选主字段和来源顺序保持。每个元素都是同一原文版本中的完整区间，可以包含配对的工具调用和返回。索引和按引用读取继续使用原始正文。

```toml
[bindings.structured_history]
plugin_id = "json.records.compose"

[bindings.structured_history.options]
fields = ["request", "result"]
optional = ["submitted_at"]
records_field = "actions"
max_records_per_source = 4
connection_ids = ["workflow"]
```

在 SDK 的 `PluginBinding` 中可以传入相同的 options 字典。宿主声明数组的语义以及来源连接。缺少必需字段、记录字段类型不符、来源只授权了一段文本或证据已经属于显式交付组时，沿用这条候选的原有表示。多个区间按原文顺序返回，SDK 会核对版本、只读范围及最终字符预算。此组装器供需要结构化交付的应用显式配置。

### 优先完整交付靠前的来源

当同一条记忆的前后文需要一起阅读时，把上例中的 `PluginBinding("coverage", "coverage.spans")` 改成 `PluginBinding("coverage", "whole_first.spans")`。直接构造时传 `best_memory.plugins.retrieval.spans.WholeFirstSpanSelector()` 给流水线的 `span_selector`。

选择器按相关性逐条处理。当前版本有获准的全文备选时，先按当前位置的正文和格式费用试放全文。放不下时依次试原有命中窗口。只有片段获准时，候选对象即使带有全文也不能补读。前面条目的窗口仍可能占用后续短消息的位置。若业务要求消息不可裁剪，沿用推荐版的整条交付。

### 同一来源保留两个命中位置

需要同时引用一条原始记录中相距较远的两段时，仍使用上面的 `with_term_windows` 构造函数。选择器用 `whole_first.spans`。把函数里对 `search` 的替换改成以下代码。

```python
if b.name == "search":
    b = replace(b, options={**b.options, "span_chars": width, "max_spans_per_ref": 2},
                dependencies={**b.dependencies, "locator": "locator"})
```

这里的 `span_overlap` 默认为 0。先按原顺序尝试全文和首个命中，剩余预算可再分给第二个位置。两个窗口共用一条来源名额。相邻窗口在交付时合为连续区间，隔开的窗口按原文顺序用 `best_memory.text.SPAN_SEPARATOR` 连接。分隔符参与计费，坐标仍指向原文。两个窗口覆盖了全部正文时，`spans` 为空。评估命令中的 `whole_first.spans:2` 是这组配置的名称，SDK 注册的选择器名仍为 `whole_first.spans`。

例如正文是 `...cat....dog............`，窗口宽度为 9，重叠为 0。先选中 `[0,9)` 时，第二个词的居中窗口会和首窗冲突。从 `[9,18)` 开始仍能完整引用它。`term.window` 和 `word.window` 都会在每次选中后检查这个新起点，按同一分数比较剩余可用位置。若没有完整命中或没有剩余预算，不会为凑满两个窗口而补入文字。

### 只为尚未覆盖的查询词追加窗口

如果上下文成本较高，且业务希望同一查询词只触发一次追加，可以在上述双窗示例中替换选择器绑定。保留 `search.max_spans_per_ref = 2` 和已有的依赖名。

```python
PluginBinding("coverage", "whole_first.spans", {"require_new_terms": True})
```

手动构造流水线时，传入以下 `selector` 作为 `span_selector`。希望优先交付首个命中区间时，也可以把同一个选项传给 `coverage.spans` 或 `CoverageSpanSelector`。

```python
from best_memory.plugins.retrieval.spans import SpanCoverageConfig, WholeFirstSpanSelector

selector = WholeFirstSpanSelector(SpanCoverageConfig(require_new_terms=True))
```

选择器先按原策略给每个来源尝试一次。它只从首轮实际放得下的全文和区间里统计命中。后续窗口按原次序竞争预算，至少补齐一个尚未出现的查询词才会加入。比如查询 `red blue`，一个已选来源有 `red`，另一个来源的追加窗口只命中 `red`，此时跳过这段。截断的 `bluebell` 前缀不算 `blue`，相邻区间合并后补全的 `blue` 可以计入。英数按连续词、中文按单字统计。不含可分词内容的查询仍保留首轮。

该策略只在本次选择阶段计算覆盖，不改变来源权限、版本和可选原文范围。后续重排、去重或撤回可能改变最终交付。修订、否定或互相印证的记录可能使用相同词语，跳过重复词窗会丢掉这些细节。需要对照多次陈述时保持默认值 `False`。默认配置和推荐版均未启用此策略。

### 为短消息保留完整交付的机会

当检索结果同时包含长记录和短消息时，可将上例中的选择器改为 `PluginBinding("coverage", "compact.spans")`。直接构造可从 `best_memory.plugins.retrieval.spans` 导入 `CompactSpanSelector`，将 `CompactSpanSelector()` 传给 `RecallPipeline` 的 `span_selector`。无需改动宿主存储、向量模型和授权范围。默认装配和推荐版均未开启。

选择器先得到 `whole_first.spans` 的方案。另一套方案只把同版本明确提供全文备选的摘录换成全文。仅获准读取区间的来源仍用原区间。然后分别按默认相关性排序、正文去重、条数限制和实际位置的格式费用试算交付。只有第二套方案保留第一套的每个完整引用、增加至少一条新的完整证据，且交付总条数也增加时，才切换。

例如剩余 800 字符，一个长来源有获准的全文和 800 字符窗口，它后面还有两条 400 字符的短消息。若不计格式费用，第二套方案会跳过放不下的全文，交付两条完整消息。若仅第二个位置多收 1 字符，就放不下两条，选择器会保留原窗口。

上述试算对应 `BudgetRanker` 与默认 `BudgetComposer()`。自定义排序、分层配额、二次过滤、交付时版本变化或撤回均可能改变最终结果。传入的 `overhead` 应是无副作用的确定性函数。插件可能放弃一段重要的原始摘录。若必须保留普通预算原有的全部选材，使用下文的 `remainder.compose`。

### 避免窗口切断英文词和数字

需要把摘录展示给用户时，可以把上例的定位器换成 `PluginBinding("locator", "word.window")`。检索通道、向量索引、候选数、全文优先策略都不变。它也可以单独与 `coverage.spans` 或自定义区间选择器组合。以下示例可直接调用定位器。

```python
from best_memory.plugins.retrieval.localization import WordWindowLocator

body = "abcde cat  dog ..."
span, = WordWindowLocator().locate(body, {"cat": 1, "dog": 1},
                                   width=10, overlap=0, limit=1)
print(span.start_char, span.end_char, repr(body[span.start_char:span.end_char]))
# 5 15 ' cat  dog '
```

原窗口是 `[4, 14)`，起点在 `abcde` 内。右移 1 个原文字符可以消除断词，保留两次命中。算法先用 `term.window` 选窗，再按原优先级逐个尝试。只接受两端都没有切断词的最近位置，同距离优先靠前。所有原先完整命中的查询词及重复出现的位置都要保留，宽度不变，不能越过相邻窗口或超过配置的重叠量。没有合法位置就保留原窗。

词界沿用 SDK 的词法规则。英文字母和数字在大小写折叠后按连续串处理，汉字按单字处理。它无法保证金额、日期、完整句子或中文短语一定在同一窗口里。引用始终使用原文坐标。开启后附近的非查询文字可能变化，格式化后仍要按实际位置核算预算。

### 在词法窗口中保留完整原句

可将定位器替换为 `PluginBinding("locator", "sentence.window")`，也可将下面的配置片段用于 [`advanced_ranked_source_windows.toml`](../../examples/advanced_ranked_source_windows.toml) 的同名绑定。定位器先按 `term.window` 选窗，再试着把每个窗口改为包含原先所有完整词法命中的连续原句。该区间可以比原窗口更短。完整原句放不下时，优先将窗口移到词界。若无法同时保留完整命中、宽度和重叠限制，则沿用原窗口。来源、词法排序、版本、原文坐标和最终预算沿用现有流程。

```toml
[bindings.ranked_term_locator]
plugin_id = "sentence.window"
```

### 在原排名位置尝试交付片段

给 `budget.compose` 设置 `fit_min_chars` 后，排在前面的来源超出剩余预算时可以尝试交付原文窗口。窗口至少保留配置的字数和当前候选正文的一半，并计入实际渲染费用。候选带有原文区间时，窗口只在其中一个已核验的连续区间内定位。引擎重新从同版本原文截取正文并核验坐标。显式交付组和派生记忆仍按组或按条计费。窗口一旦入选便占用当前位置和预算，可能挤掉后续条目。该选项默认关闭，且与 `timeline` 互斥。

```python
config = {
    "bindings": {
        "compose": {"plugin_id": "budget.compose", "options": {"coverage": True, "fit_min_chars": 256}},
        "recall": {"dependencies": {"composer": "compose"}},
    },
}
app = BestMemory(config)
```

默认使用 `term.window`。可以声明其他 `locator` 插件并绑定到组装器的 `locator` 依赖。最终交付沿用核心的来源版本、授权、区间和预算核验。

TypeScript 也支持同名绑定选项。将 `budget.compose` 直接接入召回流程并使用内置 `budget.rank` 时，启用排名截窗后会保留原排名顺序，交付预算由组装器核算。

### 保留全部已选证据，只用余量补窗

长文档按整篇放入时，可能还剩几千字符，却放不下任何一篇候选。若允许追加部分原文，使用 `remainder.compose`。它先运行原始 `BudgetComposer()`，不移动、不缩短任何已选项。随后按原排名检查未入选的完整来源。能放下一个命中窗口及它在实际位置的格式费用时，才在末尾追加。未命中查询词、只获准读取片段、已入选或条数已满时都不会补窗。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_remainder(encoder):
    """沿用推荐版的检索和排序，只替换组装器。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: encoder)
    base = recommended_config()
    width = next(b.options["max_chars"] for b in base.bindings if b.name == "chunker")
    composer = PluginBinding("composer", "remainder.compose", {"width": width}, {"locator": "locator"})
    bindings = tuple(composer if b.name == "composer" else b for b in base.bindings)
    config = replace(base, bindings=(*bindings, PluginBinding("locator", "term.window")))
    return BestMemory(config, registry, environ={})
```

用 `async with with_remainder(encoder) as app` 调用。直接构造时从 `best_memory.plugins.retrieval.composition` 导入 `RemainderComposer`、`RemainderConfig`，从 `best_memory.plugins.retrieval.localization` 导入 `TermWindowLocator`，给 `RecallPipeline` 传入 `composer=RemainderComposer(RemainderConfig(width=800), TermWindowLocator())`。

定位器接收去重后等权的查询词。每个来源至多补一个固定宽度窗口，空元组表示没有可补的窗口。自定义组装器只能把完整来源收窄为同一版本的有效区间。核心按原文坐标重取正文并复核授权、撤回、版本和总费用。与 `overflow.excerpt` 不同，这里允许来源单独放得下、在已选内容之后放不下的情况。该插件以默认预算组装为基础，不继承自定义的层级配额或时间线规则。[复验与限制](../../benchmarks/lexical-evidence.md)。

### 按既有来源配额补入预算落选证据

在 `budget.compose` 中配置 `remainder_window_chars`，可在普通选材结束后使用剩余字符。已经选中的正文和顺序保留。只考虑前两轮因字符预算落选的完整原始来源，派生记忆、已有投影和必须成组交付的来源沿用原来的决策。组装器仍核算来源配额、发言者配额、条数及追加位置的格式费用。可将 `budget.compose` 的 `locator` 依赖指向 `sentence.window`，在配置宽度内选择包含命中的完整原句。定位器返回较短原文时按实际字符及格式费用计价。

```python
from best_memory import BestMemory

app = BestMemory({
    "bindings": {
        "locator": {"plugin_id": "sentence.window"},
        "composer": {
            "plugin_id": "budget.compose",
            "dependencies": {"locator": "locator"},
            "options": {"remainder_window_chars": 768, "remainder_limit": 2},
        },
        "recall": {"dependencies": {"composer": "composer"}},
    },
})
```

窗口宽度为零时关闭，`remainder_limit` 限制本次额外来源数。该模式需要保留原顺序，不能和 `timeline` 一起启用。可用 `locator` 依赖替换窗口定位器。默认 Advanced 不启用该选项。[共享模型候选配置](../../examples/advanced_remainder_windows.toml)

### 接入第三方定位器

继承 `LexicalLocator`，实现 `locate(text, weights, *, width, overlap, limit)`。下面的策略先按内置规则选窗，再按时间线文本中靠后的位置优先展示。应用需要在可信边界内运行插件，它可见候选来源正文。

```python
from best_memory import builtin_registry
from best_memory.plugins.retrieval.localization import LexicalLocator, TermWindowLocator
from best_memory.runtime import EmptyConfig

class LaterWindowFirst(LexicalLocator):
    """优先保留靠近原文末尾的已选窗口。"""

    def locate(self, text, weights, *, width, overlap, limit):
        spans = TermWindowLocator().locate(text, weights, width=width, overlap=overlap, limit=limit)
        return tuple(sorted(spans, key=lambda s: s.start_char, reverse=True))

registry = builtin_registry()
registry.add("app.later", "locator", EmptyConfig, lambda cfg: LaterWindowFirst())
config["bindings"]["position"] = {"plugin_id": "app.later"}
custom = BestMemory(config=config, registry=registry, environ={})
```

`weights` 是当前可见语料上查询词的只读权重。返回值为 `tuple[TextSpan, ...]`，使用未经转换的原文字符偏移，左闭右开。可用 `best_memory.text.term_positions` 获取词与原文起止坐标。检索器拒绝越界、超宽和超过数量限制的窗口。返回空元组表示保留整条文档候选，后续仍须满足交付预算。窗口排序决定预算紧张时优先保留哪段，最终同一来源的多个区间仍按原文顺序呈现。

## 保留同一对象在不同位置的修订

例如会议中先讨论“青杉”项目 3 月上线，后文又说“青杉”改到 4 月。两个片段都可能有用。选择 `anchor.spans` 后，插件会合并每份候选原文中重叠的可选区间，统计查询词在合并区间中的出现次数。从出现过的查询词中取频次最低的全部词，在同一来源内部按这些词出现的总次数从高到低排列区间。相同分数保持原顺序。没有查询词命中时沿用原顺序。

```python
from best_memory import BestMemory

config = {"bindings": {
    "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
               "options": {"span_chars": 800, "span_overlap": 160, "max_spans_per_ref": 3}},
    "spans": {"plugin_id": "anchor.spans"},
    "recall": {"options": {"span_context_chars": 1024},
               "dependencies": {"span_selector": "spans"}},
}}
memory = BestMemory(config=config, environ={})
```

进入 `async with memory as app` 后使用 `app.engine.recall(access, query, budget, limit=10)`。上例使用默认内存库和词法通道。若已有混合召回，保留检索通道和融合器，只改 `spans.plugin_id` 和 `recall.dependencies.span_selector`。直接装配可从 `best_memory.plugins.retrieval.spans` 导入 `AnchorSpanSelector`，向 `RecallPipeline` 传入 `span_selector=AnchorSpanSelector()`。

来源排序、每来源首个可放下的区间、格式成本和后续轮流分配沿用 `coverage.spans`。插件只改变原文区间的先后次序。它不能恢复检索通道未提供的原文，也不判定哪个版本的事实有效。宿主仍需提供正确的时间、来源版本和请求范围。词法切分使用 ASCII 英数词和单个汉字。统计时只计入完整位于窗口内的词，例如 catapult 在 cat 处被截断时不计为 cat。低频字、错别字和短尾窗口可能影响排序，需在自己的数据上测量。

开发时的 `coverage.spans` 选项 `query_cover` 已删除。复现实验请使用固定提交。迁移时删除该选项，保留默认 `coverage.spans` 或显式换为 `anchor.spans`。两者都不会按词是否出现过来剔除后续记录。

## 有序来源概览

应用要回顾整段会议或长文档时，可以显式装配 `overview.ordered`。它不使用查询词或模型，也不会通过问题类型自动切换策略。需要按问题定位事实时仍应使用相关性检索。

```python
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def overview():
    config = {"bindings": {
        "search": {"plugin_id": "overview.ordered", "dependencies": {"store": "store"},
                   "options": {"span_chars": 800, "max_spans_per_ref": 16}},
        "spans": {"plugin_id": "coverage.spans"},
        "recall": {"options": {"candidate_multiplier": 1},
                   "dependencies": {"span_selector": "spans"}},
    }}
    space = SpaceRef("org", "project")
    scope = frozenset({space})
    access = AccessContext("org", "reader", scope, scope)
    notes = [Source(SourceRef(space, "inline", str(i), "1"),
                    {"session": "review", "ordinal": i}, "editor", None, f"第 {i} 段记录")
             for i in range(7)]
    async with BestMemory(config=config, environ={}) as app:
        await app.engine.observe(access, space, notes)
        return await app.engine.recall(access, "回顾会议", 2000, limit=3)
```

上述示例交付第 0、3、6 段。直接注入时从 `best_memory.plugins.retrieval.overview` 导入 `OverviewRetriever` 与 `OverviewConfig`，构造 `OverviewRetriever(OverviewConfig(span_chars=800), store)`。候选倍数设为 1，使采样数量与最终来源上限相同。上限为 1 时仅选首份来源。

只处理视图内有可读存储正文、有效会话标识和整数序号的原始来源。按空间、连接、会话类型、会话值、序号和来源 ID 排序。不同会话没有共享时间轴，调用方需要单文档概览时应通过 `allowed_refs` 限定。 概览将精确引用传给语义库，存储实现需在已授权空间内只返回当前可用的匹配版本；SQLite 从这些版本开始查找。只存引用的外部数据不参与此通道。选中来源仍经过核心版本与使用限制复核。

长正文按字符均匀取窗，优先提供首尾，再二分中间空隙。每份最多 16 段，每段最多 800 字符，默认值均可调整。覆盖选择器按实际预算取舍，最后按原文顺序合并。预算小于单个窗口加格式开销时，可能没有结果。窗口可能截断句子，也可能错过没有被采样的重要事实。原始证据仍可由 `ref` 和 `spans` 定位。

## 在普通召回中优先读取已形成的摘要

`ordered_evidence.recall` 适用于宿主已经选定文档、会话或其他完整资料的请求。后台形成后，宿主将 `Consolidator.compact()` 返回的全部精确引用按原序发布到自己的目录。这组引用可以包含摘要和未压缩的原文。在线只查目录与当前证据。目录无记录、所有证据组均无法完整交付、定位或校验超时时，外层策略调用原召回。整组进入最终核验后再发生撤回时，本次会省略整组。

下面的目录示例限定一个已授权空间。实际宿主应使用可信身份和业务规则核验文档访问，将当前文档代际与后台摘要代际放在一次目录查询中比较。追加、删除和调序都会改变当前文档代际。目录应在新的完整摘要就绪前返回空，保留旧记录供后台诊断。HTTP 请求里的文档标识只是查找参数。

```python
from dataclasses import replace

from best_memory import BestMemory
from best_memory.plugin_registry import builtin_registry
from best_memory.plugins.retrieval.ordered_evidence import OrderedEvidenceAlternatives, OrderedEvidenceProvider
from best_memory.presets import advanced_config
from best_memory.runtime import EmptyConfig, PluginBinding


class DocumentSummaries(OrderedEvidenceProvider):
    def __init__(self, catalog):
        self.catalog = catalog

    async def locate(self, request):
        document_id = (request.attributes or {}).get("document_summary")
        if document_id is None or len(request.access.read_spaces) != 1:
            return ()
        space, = request.access.read_spaces
        publication = self.catalog.get((space, document_id))
        if publication is None:
            return ()
        current_generation, published_generation, ordered_refs = publication
        if current_generation != published_generation:
            return ()

        async def is_current():
            return self.catalog.get((space, document_id)) == publication

        return OrderedEvidenceAlternatives((tuple(ordered_refs),), is_current=is_current)


def open_memory(catalog):
    registry = builtin_registry()
    registry.add("host.document_summaries", "ordered_evidence_provider", EmptyConfig,
                 lambda _: DocumentSummaries(catalog))
    base = advanced_config(offline=True)
    bindings = base.bindings + (
        PluginBinding("documents", "host.document_summaries"),
        PluginBinding(
            "document_first", "ordered_evidence.recall", {"timeout_seconds": 0.5},
            {"provider": "documents", "delegate": base.recall},
        ),
    )
    config = replace(base, bindings=bindings, recall="document_first")
    return BestMemory(config, registry, environ={})


async def recall_meeting(access, catalog):
    async with open_memory(catalog) as memory:
        return await memory.engine.recall(
            access, "回顾这次会议", 4_000,
            attributes={"document_summary": "meeting-2026-12-21"},
        )
```

在线目录只保存引用与发布代际。正文、索引、实际来源版本和撤回状态继续由 BestMemory 管理。多进程部署可将示例字典换成应用已有的共享数据库查询。模型版 Advanced 也可使用同样的召回包装，索引同步沿用被包装的原召回。显式历史读取或带实时来源查询的请求直接交给原召回。启用追踪后可检查 `ordered_evidence_selected`、`ordered_evidence_delegated`、`ordered_evidence_timed_out` 和各阶段用时。

同一个可信业务范围有多套已发布的内容时，`locate()` 可以返回 `OrderedEvidenceAlternatives`。例如首组选中分段及全局摘要，次组只包含分段。SDK 按声明顺序在同一超时内检查各组，整组满足权限、引用白名单、当前版本和实际格式预算时才交付。启用追踪后，`ordered_evidence_alternative` 的取值是最终选中备选组的零起始位置。首组命中时沿用 `ordered_evidence_selected`。

如果宿主的文档内容或授权目录可能在查找后变化，为备选组传入异步 `is_current`，复核当次发布快照。SDK 在最终来源复核前执行该检查，沿用目录阶段剩余的等待时间。代际已更新或检查耗尽时间时，本次省略整组，追踪记录 `ordered_evidence_publication_unavailable`。宿主下一次查询可以读取新发布，或在暂未发布时沿用普通召回。

```python
from best_memory.plugins.retrieval.ordered_evidence import OrderedEvidenceAlternatives

return OrderedEvidenceAlternatives((tuple(with_overview), tuple(detailed_refs)))
```

在同一个实例中，将 [覆盖策略](#按请求选择证据覆盖范围) 配置在被包装的召回流水线中。请求传入 `{"evidence_coverage": "focused"}` 时直接使用该流水线，摘要目录无需查询。若传入 `broad` 或省略该字段，则先尝试读取完整的已发布摘要。宿主自定义覆盖字段名时，将 `ordered_evidence.recall` 的 `coverage_attribute` 与 `coverage.composition_policy` 的 `attribute` 设为相同名称。SDK 和 HTTP 使用同一请求约定。

覆盖字段只接受 `focused` 和 `broad`。其他值在目录查询前被拒绝，SDK 抛出 `ValueError`，HTTP 返回 400。

对于“总结这份资料”等多文档下可重复的请求，查询中的词项不足以区分当前资料。目录应从宿主当前文档、会话或明确的授权引用获取范围；没有可确认的文档时返回空，由原召回继续处理。[多文档定位复验](../../benchmarks/advanced.md#只给问题文本时的文档定位)

## 用邻近词补查

首轮找到项目代号后，可以用它继续找相关记录。内置的 `proximity.planner` 只从已经允许用于规划的证据提取词。下面保留默认 InMemory 和文本检索，最多执行一轮初查、两轮补查。

```python
from best_memory import BestMemory

memory = BestMemory(config={"bindings": {
    "plan": {"plugin_id": "proximity.planner",
             "options": {"max_items": 8, "radius": 8, "max_terms": 4}},
    "recall": {"options": {"max_rounds": 3}, "dependencies": {"planner": "plan"}},
}}, environ={})
```

在 `async with memory` 内按常规调用 `memory.engine.recall`。自行装配流水线时可直接传入 `best_memory.plugins.retrieval.planning` 中的 `ProximityPlanner(ProximityConfig())`。三个参数均为正整数，示例使用默认值。只注册规划器却保留 `max_rounds=1` 时不会补查。

每轮按分数取前 `max_items` 条证据。以最近一次查询的词为中心，在左右各 `radius` 个词内按距离、词频给邻词计分。合并重叠命中，分隔的区间独立统计。没有命中区间时使用该节点全文。排除历轮查过的词，最多选 `max_terms` 个新词组成下一次查询，无新词就停止。常见邻词仍可能让补查偏离原问题，建议同时比较最终交付的证据和回答。

规划本身无需模型。补查词可能含内部代号，后续向量化或检索服务也会收到这些词。受限部署应在宿主选择合规的下游适配器，沿用同一请求范围。需要模型理解上下文时可改用下节的 `model.planner`。

## 让同一份原文保留多轮命中

同一文档的开头可能给出项目代号，结尾才记录最终决定。规划器可以用代号补查。若通道只返回整个文档，或融合只取一个通道的区间，补查可能改变候选分数，最终正文仍然相同。下面将定位、跨轮融合和覆盖选择分别绑定。宿主传入实现 `Model` 的对象，在 `async with build_memory(model) as memory` 内调用 `memory.engine.observe` 和 `memory.engine.recall`。

```python
from best_memory import BestMemory, builtin_registry
from best_memory.ports import Model
from best_memory.runtime import EmptyConfig


def build_memory(model: Model) -> BestMemory:
    """将宿主模型用于一次可选补查，沿用默认内存库和排序器。"""
    registry = builtin_registry()
    registry.add("app.model", "model", EmptyConfig, lambda cfg: model)
    config = {"bindings": {
        "model": {"plugin_id": "app.model"},
        "search": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
                   "options": {"span_chars": 800, "span_overlap": 160, "max_spans_per_ref": 3}},
        "excerpt": {"plugin_id": "query.excerpt"},
        "plan": {"plugin_id": "model.planner", "dependencies": {"model": "model", "excerpt": "excerpt"},
                 "options": {"item_chars": 512, "max_items": 8}},
        "fusion": {"plugin_id": "rrf.fusion", "options": {"merge_channel_spans": True}},
        "spans": {"plugin_id": "coverage.spans"},
        "recall": {"options": {"max_rounds": 2, "span_context_chars": 256},
                   "dependencies": {"planner": "plan", "fusion": "fusion", "span_selector": "spans"}},
    }}
    return BestMemory(config=config, registry=registry, environ={})
```

加上前面的向量绑定时，在 `recall.dependencies.retrievers` 里同时列出 `search` 与 `vector-search`。区间按版本去重。同一来源既有局部命中又有整篇命中时，全文作为备选。若全文索引没有给出精确位置，局部命中可能漏掉该词，需由词法通道提供区间。未启用选择器且没有扩展上下文时，所有区间一起投影，全文会覆盖局部。默认 `max_rounds=1`，不会调用规划模型。实时来源只查首轮，禁止持久化、派生或索引的来源不进入规划输入。

可在 `recall.options` 设置正数 `planner_timeout_seconds`，限制每次等待规划结果的时间。超时会取消本次规划，使用已经完成检索并通过核验的候选，继续正常排序和组装。该上限不包括检索或重排耗时。追踪中的 `planner_timed_out` 记录是否发生超时。示例 [advanced_bounded_followup.toml](../../examples/advanced_bounded_followup.toml) 在 Advanced 上最多补查两次，每次规划最多等待 3 秒。

如果补查模型遇到短暂传输故障，流水线使用已核验候选继续组装，追踪记录 `planner_unavailable`。OpenAI SDK 的连接错误、请求超时、408、429 及 5xx 响应属于这类故障。宿主模型可覆写 `Model.is_temporarily_unavailable(error)` 识别其服务的短暂故障，其他错误保留原异常。分类只在可选的在线规划调用中使用，后台形成和普通模型调用保留原有错误语义。

`model.planner` 可以设置 `grounded_query = true`，只允许模型从本轮实际看到的片段中逐字选出一个短语。模型还须给出对应的片段编号。SDK 本地核对编号和原文，补查词至少包含一个先前未检索的词。找不到原话、只重复旧词或模型主动放弃时结束补查，继续组装已核验的候选。请求仍受相同授权范围和轮次限制。受限部署需要确保规划模型获准读取这些片段，向量服务也获准处理所选短语。该选项默认关闭。

```toml
[bindings.followup]
plugin_id = "model.planner"
options = { max_items = 8, item_chars = 1024, grounded_query = true }
dependencies = { model = "model", excerpt = "query_window" }
```

当检索补查找到的是同一份完整原文时，可在 `recall.options` 设置 `composition_use_followups = true`。此时重排后的 `composition_filters` 会使用原问题和已完成检索的补查查询，从已有候选中定位相关片段。同源片段以原始版本和区间一起交付。前置检索、重排、最终组装和其他筛选仍读取各自原有的查询。没有完成补查时沿用原问题。选择规则没有扩大时序、权限、原文区间或预算，并且不会单独发起规划请求。追踪中 `composition_followup_queries` 是筛选时采用的补查数，不收集查询正文。见 [Advanced 长来源配置](../../examples/advanced_followup_windows.toml)。

### 选择补查模型看到的原文

假设一份会议纪要的首个命中只写了项目名，第二个命中写了负责人。检索通道已经找到了两段，补查模型每份来源只能看一段。可以更换 `model.planner` 的 `excerpt` 依赖来决定把哪一段交给模型。上面的 Python 配置可以直接运行。

| 绑定方式 | 传给规划模型的片段 |
| --- | --- |
| 省略 `dependencies.excerpt` | 每份正文的开头 |
| `match.excerpt` | 首个已核验区间的中心 |
| `query.excerpt` | 在同一份证据内比较多个命中窗口，优先覆盖在这些区间中较少出现的查询词 |

`query.excerpt` 对合并去重后的区间统计查询词出现次数。对长命中以半个窗口为步长取样，包含首尾。窗口内每个完整匹配的不同查询词贡献一次出现次数的倒数。同分时优先保留首个命中的中心，接着按候选窗口的生成顺序选择。没有区间时从正文开头取样。没有可匹配词时保留首个命中的中心。实际摘录仍可能带上同一正文的前后文。多个相关位置不能保证同时进入一个窗口。

```python
from best_memory.plugins.retrieval.planning import ExcerptPolicy, ModelPlanner, PlanningConfig, QueryExcerpt
from best_memory.models import TextSpan


class LatestMatch(ExcerptPolicy):
    """按原文位置选择最靠后的命中，适合按时间追加的记录。"""

    def start(self, query: str, text: str, matches: tuple[TextSpan, ...], width: int) -> int:
        end = max((span.end_char for span in matches), default=len(text))
        return max(0, end - width)


def make_planner(model, *, latest=False):
    policy = LatestMatch() if latest else QueryExcerpt()
    return ModelPlanner(PlanningConfig(max_items=8, item_chars=512), model, excerpt=policy)
```

具名装配时，在上面的 `build_memory` 函数内注册 `registry.add("app.latest", "excerpt", EmptyConfig, lambda cfg: LatestMatch())`，再把 `bindings.excerpt.plugin_id` 改为 `app.latest`。插件是宿主信任的本地代码，可读取这份获准持久证据的完整正文。输入是本轮查询、原文、同一版本的命中区间和字符上限。返回值必须是 0 到 `max(0, len(text) - width)` 之间的整数起点。规划器在调用模型之前验证偏移量，从原文切片，不接受插件拼写的证据。最终交付区间仍由 `span_selector` 和核心处理。

迁移旧配置时删除 `PlanningConfig.focus_matches` 和对应的 `options` 字段。原值为真时改用 `excerpt=MatchExcerpt()` 或绑定 `match.excerpt`，原值为假时省略。评估回执里的 `focus_matches` 只描述两臂是否围绕命中摘录，`excerpts` 记录具体策略。

## 给补查找到的新来源留出位置

原问题检索到项目代号与会议记录。用代号再次查询时，可能检索到负责人。若只有两个候选位置，默认融合会让各轮所有通道共同竞争。可选 `interleave.fusion` 每轮先按 RRF 排序，从原问题开始，各取一条未出现的引用，跳过重复版本。只有一轮时行为等同于 RRF。后续资格检查、重排和预算裁剪仍会改变最终交付结果。

```python
import asyncio

from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, builtin_registry
from best_memory.plugins.retrieval.planning import QueryPlanner
from best_memory.runtime import EmptyConfig


class ProjectPlanner(QueryPlanner):
    """从可见证据中查找关联项目代号。"""

    async def next_query(self, queries, graph):
        for item in graph.nodes:
            if item.text.startswith("Project code "):
                return item.text.removeprefix("Project code ")
        return None


async def main():
    registry = builtin_registry()
    registry.add("app.project", "planner", EmptyConfig, lambda cfg: ProjectPlanner())
    config = {"bindings": {
        "planner": {"plugin_id": "app.project"},
        "mix": {"plugin_id": "interleave.fusion",
                "options": {"k": 60, "merge_channel_spans": True}},
        "recall": {"options": {"max_rounds": 2},
                   "dependencies": {"planner": "planner", "fusion": "mix"}},
    }}
    space = SpaceRef("tenant", "example")
    spaces = frozenset({space})
    access = AccessContext("tenant", "user", spaces, spaces)
    rows = [
        Source(SourceRef(space, "inline", str(i), "1"), {}, "user", None, text)
        for i, text in enumerate(["Project code Atlas", "Project meeting notes", "Atlas owner Chen"])
    ]
    async with BestMemory(config, registry, environ={}) as app:
        await app.engine.observe(access, space, rows)
        hits = await app.engine.recall(access, "Project code", 200, limit=2)
        print([hit.text for hit in hits])


asyncio.run(main())
```

这个例子输出 `['Project code Atlas', 'Atlas owner Chen']`。它只使用默认内存存储。宿主在入口收窄 `access`，每轮沿用同一范围和可选的 `allowed_refs`。临时与动态来源只在首轮查询，补查沿用首轮的候选。无需挂载目录。

第三方实现继承 `best_memory.ports.CandidateFusion`，实现 `async fuse(self, query, channels)`。默认 `fuse_rounds` 将所有轮次的通道展平后交给它。需要区分轮次时，覆盖 `async fuse_rounds(self, rounds)`，按顺序读取每轮的 `(query, channels)`。只返回输入中出现的引用与命中区间，引用去重并提供有限分数。通过 `registry.add("app.mix", "fusion", EmptyConfig, lambda cfg: MyFusion())` 注册，把上例的 `mix` 改为 `{"plugin_id": "app.mix"}` 即可。需要参数时改用自己的配置类和工厂。

### 融合时保留命中区间

`Candidate.spans=()` 表示命中全文。升级后，如果所有通道对这一版本都只命中局部区间，融合器丢掉区间会触发 `ValueError`。例如通道返回 `[0, 5)`，插件重新构造 `Candidate(hit.ref, score, "host")` 就会误请求全文。只调整分数或通道名时用 `dataclasses.replace` 保留命中信息。下面的插件按宿主给定的通道顺序选每个版本首次出现的命中。

```python
from dataclasses import replace
from best_memory.ports import CandidateFusion

class FirstHit(CandidateFusion):
    """按通道优先级去重，沿用首次命中的引用和全部区间。"""

    async def fuse(self, query, channels):
        chosen = {}
        for channel in channels:
            for hit in channel:
                if hit.ref not in chosen:
                    chosen[hit.ref] = replace(hit, score=1 / (1 + len(chosen)), channel="host")
        return tuple(chosen.values())
```

如需用分块向量排序、交付整份可读来源，应在检索通道显式设置 `VectorRetriever(index, model, project_matches=False)`。同一引用和版本存在全文候选时，融合器可以选择它。其他来源或旧版本的全文命中不能替代本版本。后续依然检查请求读取范围、来源策略、撤回、时效和预算。这里限制融合插件的输出，宿主另行配置的上下文窗口仍按其独立规则扩展。

## 迁移第三方 SpanSelector

`SpanSelector.select(self, query, candidates, matches, budget, limit, *, cost)` 新增必传的关键字参数。旧实现需更新签名。以 `cost(project_spans(item, parts), position)` 试算，`project_spans` 从 `best_memory.text` 导入。位置从 0 开始，返回值已含正文、片段分隔符和应用的 `overhead`。该回调可能反复执行，应保持纯函数。追加片段时比较同一位置的新旧成本，重叠文字只计一次。两段各 3 字符、格式开销分别为 1 和 2 时，预算 9 刚好保留两段。

为 `matches` 中每个引用返回非空区间子集，后备候选也要保留。首选放不下时，覆盖策略会尝试同一版本更短的命中。自行截断、跨版本拼接或构造新偏移会被核心拒绝。重排、去重或按时间重排可能改变位置，组装器和核心按实际顺序再次计费。选择阶段无法保证每个候选最终都会交付。

## 扩展插件如何遵守请求范围

`EvidenceExpander.expand` 新增必传的关键字参数 `allowed_refs`，第三方实现需要同步修改。插件只接收通过使用限制的锚点。宿主把授权与业务选择的交集放在 `access.read_spaces` 中。未挂载目录也能使用扩展。引用集合为 None 时只按空间筛选，显式空集时整个召回直接返回空。非空时按完整版本引用检查。内置 `source.adjacent` 在指定引用集合时只查询其中的当前来源，无需枚举所有空间的候选。

### 补充相邻消息

对于带有可靠 `session` 和整数 `ordinal` 的来源，下面的配置从分数靠前的最多 4 个来源锚点各向前、向后查看 2 个序号。两项均为正整数，默认 `anchors=8`、`radius=1`。查询多个空间时不跨空间、连接或会话。相邻只描述位置，不能证明工具请求与返回有关联。

```python
from best_memory import BestMemory

config = {"bindings": {
    "neighbors": {"plugin_id": "source.adjacent", "dependencies": {"store": "store"},
                  "options": {"anchors": 4, "radius": 2}},
    "recall": {"dependencies": {"expanders": ["neighbors"]}},
}}
memory = BestMemory(config, environ={})
```

查位置时使用 [source_locators 的 current_only 模式](storage-sources.md#自定义存储迁移)，不读正文。当前可见集合内某个位置有冲突时，不把该位置用作锚点或邻居。若冲突项在本次范围外，则不影响可见的另一条。原始命中仍参与排序，补查出的引用交由核心回读并复核。没有指定 `allowed_refs` 时，该插件仍需枚举本次空间的当前候选引用，长历史应单独测量开销。

### 按引文展开来源

`source.lineage` 可为使用标准字符定位区间的连接设置 `options={"text_connections": ["inline"]}`。内核从已核验锚点的直接来源取出已保存的各段 `start_char` 和 `end_char`，再从同一精确版本回读。分离的片段按原文顺序呈现，组装预算计入片段分隔符。没有该定位信息的来源沿用全文展开。已有的独立检索命中仍使用原命中方式。多条区间提案可合并。同一来源也收到全文展开提案时，保留全文。

```python
config = {"bindings": {
    "lineage": {"plugin_id": "source.lineage", "options": {"text_connections": ["inline"]}},
    "recall": {"dependencies": {"expanders": ["lineage"]}},
}}
```

直接构造用 `SourceLineageExpander(text_connections=("inline",))`。第三方扩展器也可用 `Expansion(source, anchor, use_source_selector=True)` 请求读取引文，位置由核心从锚点的原始记录取得。使用限制对完整来源生效，最终交付仍按实际片段计费。批量形成引文的配置见[形成指南](formation.md#批量形成与模型选项)。

#### 从已选摘要中按问题补充原文

向 `source.lineage` 注入 `retriever`，并通过 `source_limit` 设置本次可提出的不同原始来源数。来源候选取自已选锚点的精确来源版本与当前请求允许范围的交集。有检索命中时按其排名提出来源，无命中时保留原交付。设置 `limit` 可调整参与展开的锚点数，默认 8。已有的全文或引文保留自身的交付和区间。通过 `delivery_expander` 装配时，补充来源只使用剩余预算。

```python
config = {
    "bindings": {
        "raw": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"}},
        "lineage": {"plugin_id": "source.lineage",
                    "dependencies": {"retriever": "raw"},
                    "options": {"source_limit": 4}},
        "words": {"plugin_id": "word.window"},
        "raw_window": {"plugin_id": "lexical_window.passages",
                       "dependencies": {"locator": "words"},
                       "options": {"max_chars": 600}},
        "recall": {"dependencies": {"delivery_expander": "lineage",
                                    "supplement_filters": ["raw_window"]}},
    },
}
```

`raw_window` 在核心核验完整来源及使用限制后选择原文片段。可替换为宿主的区间筛选插件。该策略适用于要保留概览，同时需要按当前问题补充日期、名称或原话的请求。

SQLite 上的文档级 BM25 可在显式限定版本的查询里复用写入时已索引的来源分词。分词复用沿用限定集合内的 BM25 统计。其他存储或缺少索引分词的版本按原有方式回读正文。

### 自定义来源链扩展

下面的插件将命中的派生项关联到一个可见的直接来源。将配置传入前面示例的 `BestMemory(config, registry, environ={})`。如需全部直接来源，可以直接绑定官方 `source.lineage`。

```python
from best_memory.models import Expansion
from best_memory.ports import EvidenceExpander
from best_memory.runtime import EmptyConfig


class FirstSource(EvidenceExpander):
    """为每条记录提出首个允许展开的直接来源。"""

    async def expand(self, access, query, candidates, *, allowed_refs):
        additions = []
        for item in candidates:
            for source in item.sources:
                if source != item.ref and access.permits(source, allowed_refs):
                    additions.append(Expansion(source, item.ref))
                    break
        return additions


registry.add("app.first", "expander", EmptyConfig, lambda cfg: FirstSource())
config = {"bindings": {
    "first": {"plugin_id": "app.first"},
    "recall": {"dependencies": {"expanders": ["first"]}},
}}
```

核心忽略没有有效锚点或超出范围的提案，重新读取新增引用并复核使用限制。不得将临时正文写入插件缓存。

## 替换完整召回编排

外部实现继承 `best_memory.ports.RecallStrategy`，接收一次 `RecallSession`。以下示例用一个通道召回，核心统一约束访问和文本预算。

```python
from best_memory.ports import RecallStrategy

class DirectRecall(RecallStrategy):
    """仅使用宿主注入的检索通道。"""
    def __init__(self, retriever):
        self.retriever = retriever

    async def recall(self, session):
        request = session.request
        candidates = await self.retriever.search_scoped(
            request.access, request.query, request.limit, request.allowed_refs,
        )
        evidence = await session.resolve(candidates)
        evidence = await session.eligible(evidence)
        return session.project(evidence, session.matches(evidence))
```

可以用 session.filter_channels 在融合前过滤可见范围，resolve(candidates, offered=channels) 校验融合结果，先对完整证据调用 eligible，再把结果交给扩展插件。用 expand(evidence, additions, weight=...) 核验扩展锚点，有新增提案时对合并结果再调用 eligible。最后用 matches/project 生成可核验的原文返回。核心独立校验最后返回的引用，返回核心持有的正文，并检查最终字符预算、数量、版本和父链。未回读的引用无法直接作为结果返回。

以 recall 端口注册 DirectRecall，例如 `registry.register(PluginSpec("app.recall", 1, "recall", EmptyConfig, ("retriever",)), lambda cfg, retriever: DirectRecall(retriever))`。设置 recall 指向其 binding。插件生命周期及通道依赖遵循 [装配指南](assembly.md)。

## 在命中范围内提取关联片段

`linked.passages` 是可选的抽取插件。如果第一段写着“Aster 使用 Nimbus”，另一段写着“Nimbus 部署在 Vega”，仅按 Aster 排序可能只留下第一段。这个插件先在已通过使用限制的候选中找直接依据，再用这些依据里的其他词查找关联原句。两条记录仍分别引用各自的来源版本。它不会改写正文，也不能从未入选的来源中找回漏掉的事实。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def demo():
    a = SpaceRef("org", "a")
    b = SpaceRef("org", "b")
    spaces = frozenset({a, b})
    grants = AccessContext("org", "user", spaces, spaces)
    config = {"bindings": {
        "search": {"plugin_id": "sqlite.timeline", "dependencies": {"store": "store"}},
        "related": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 2}},
        "recall": {"plugin_id": "recall.pipeline", "dependencies": {"passage_filters": ["related"]}},
    }}
    async with BestMemory(config=config, environ={}) as app:
        for space, text in [(a, "Aster uses Nimbus. Other notes."),
                            (b, "Nimbus runs on Vega. Roadmap pending.")]:
            ref = SourceRef(space, "inline", "manual", "v1")
            await app.engine.observe(grants, space, [Source(ref, {}, "user", None, text)])
        for selected in [(a,), (a, b), ()]:
            hits = await app.engine.recall(grants.narrow(selected), "Aster", 200)
            print(sorted(h.text for h in hits))

asyncio.run(demo())
```

三次输出分别是 `['Aster uses Nimbus.']`、`['Aster uses Nimbus.', 'Nimbus runs on Vega.']`、`[]`。例子用默认内存后端的时间线通道提供候选。已有混合召回只需增加 related 并在 recall.dependencies 绑定有序列表 passage_filters。也可以直接传入 `RecallPipeline(retrievers, passage_filters=[LinkedPassageFilter(LinkedPassageConfig(anchors=8, links=16))])`。两个类都从 `best_memory.plugins.retrieval.passages` 导入。

- anchors 是本次请求直接命中的句子数量上限，默认 8。links 是通过共享词补充的句子数量上限，默认 16，设为 0 可以只看直接命中。两个参数都按整次请求计算。默认未装配此插件。
- hops 指定直接命中之后最多扩展几轮，默认 1。每轮只沿上轮新发现的词寻找尚未选中的句子。所有轮次共用 links，剩余名额按剩余轮数向上取整分配。例如 `{"anchors": 1, "links": 2, "hops": 2}` 可以从 Aster 找到 Nimbus，再由 Vega 补到第三句 `Vega hosts Orion.`。没有新线索会提前结束，可能用不完名额。默认仍为一轮，增加深度可能挤掉更相关的第一轮证据。
- 以换行和常见句末标点切分，按当前可见片段中的词频降低常见词权重。未找到查询词时保留原候选。没有分隔符的长段落可能仍放不进预算。共享词只能说明线索相关，不证明存在事实关系，也不自动判定新旧事实。
- 调用顺序为使用限制复核、提供命中区间及上下文、逐个执行 passage_filters、span_selector、原文投影、重排和组装、交付前复核。插件不重新检索，允许在同一请求的多个可读空间中关联。`RecallTrace` 的 filtered_refs 统计保留的来源或记忆引用数，filtered_passages 统计插件明确选出的去重区间数，返回 None 时不记录后者。最终交付还要经过预算和版本复核。只允许单空间关联时由宿主分别调用。原始片段可能涉及临时数据，linked.passages 只在当前请求中计算。

### 固定片段数量下的关联词覆盖

当一个查询同时涉及多个主题时，重复出现的关联词可能占满扩展名额。可以在创建 BestMemory 前修改上例的绑定。

```python
config["bindings"]["related"]["options"].update(diversify_links=True)
```

也支持在 TOML 的对应插件 options 表中设置 `diversify_links = true`。直接构造时可用下面的写法。

```python
from best_memory.plugins.retrieval.passages import LinkedPassageConfig, LinkedPassageFilter

related = LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=2, hops=1, diversify_links=True))
```

假设直接命中为 `atlas azure violet`，候选依次有 `azure port`、`azure dock`、`violet market east`、`violet market west`。默认两个短句优先。启用后，选中 `azure port` 会使 azure 对剩余候选的贡献减半，第二个名额就给了 `violet market east`。每个关联词的贡献除以「1 + 本轮已选的含该词的句数」，同分时沿用候选输入顺序。每轮独立统计，不修改直接命中、总名额和下一轮传播使用的原始分数。

默认关闭。若一个实体的多次更新都很重要，降权也可能漏掉部分修订。此开关只改变原文区间选择。需要按时间或会话序号交付时，另配组装插件。

### 为不同的直接命中保留关联名额

在 `linked.passages` 的选项中设置 `diversify_link_origins = true`。每个后续片段按贡献最大的关联词归到一个直接命中。即使再扩展一跳，也沿用这个起点。同一轮已选入的片段越多，共用该起点的后续候选优先级越低。假如查询同时直接命中 Atlas 和 Cedar，Atlas 下有很多高分片段，Cedar 下也有一个相关片段，启用后 Cedar 的依据有机会在相同名额内入选。

默认关闭，可与 `diversify_links` 同时设置。两项分别按起点和词项降权，原有片段范围、总名额和模型调用保持现有契约。分配结果依赖实际匹配的文字，来源交集仍需结合原文判断关系。

### 在每一跳融合语义排名

当两个片段都包含同一个关联词，而本轮只剩一个名额时，可以让模型判断哪个片段更切题。下面的查询中，Atlas 的直接依据提到了 Nimbus。两个后续片段词数相同，都提到了 Nimbus，只有一个谈到部署。最后一行虽然也和部署有关，但没有连接到已选句子，不能单靠语义得分进入结果。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, builtin_registry
from best_memory.ports import EmbeddingModel
from best_memory.runtime import EmptyConfig

class DemoEncoder(EmbeddingModel):
    """用两个主题演示调用路径。生产接入时替换为同一向量空间的查询与正文编码器。"""

    async def embed_query(self, text):
        return (1.0, 0.0) if "hosting" in text else (0.0, 1.0)

    async def embed(self, texts):
        return [(1.0, 0.0) if "deployed" in t else (0.0, 1.0) for t in texts]

async def demo():
    registry = builtin_registry()
    registry.add("demo.encoder", "embedding", EmptyConfig, lambda config: DemoEncoder())
    config = {"bindings": {
        "encoder": {"plugin_id": "demo.encoder"},
        "score": {"plugin_id": "embedding.scorer", "options": {"batch_size": 64},
                  "dependencies": {"embedding": "encoder"}},
        "links": {"plugin_id": "linked.passages",
                  "options": {"anchors": 1, "links": 1, "hops": 1, "rrf_k": 60},
                  "dependencies": {"link_scorer": "score"}},
        "recall": {"dependencies": {"passage_filters": ["links"]}},
    }}
    space = SpaceRef("org", "a")
    spaces = frozenset({space})
    access = AccessContext("org", "alice", spaces, spaces)
    ref = SourceRef(space, "inline", "manual", "v1")
    text = "Atlas uses Nimbus.\nNimbus exports reports as CSV.\nNimbus is deployed on Vega.\nOrion is deployed elsewhere."
    async with BestMemory(config=config, registry=registry, environ={}) as app:
        await app.engine.observe(access, space, [Source(ref, {}, "alice", None, text)])
        hit, = await app.engine.recall(access.narrow([space]), "Atlas hosting", 200)
        print([text[s.start_char:s.end_char] for s in hit.spans])

asyncio.run(demo())
```

输出为 `['Atlas uses Nimbus.', 'Nimbus is deployed on Vega.']`。已有嵌入服务可直接把 `score.dependencies.embedding` 指向它。也可以实现 `best_memory.ports.PairScorer` 的 `async score(query, texts)`，按输入顺序为每段返回一个有限分数，越大越相关。用代码装配时将实例传给 `LinkedPassageFilter(config, link_scorer=scorer)`。

- 每一跳只给当前可达的原文片段打分。词项关联和语义各排一次名，同分同名次。从第 1 名起，两路各贡献 `1 / (rrf_k + 名次)`。若两个候选恰好在两路排名中互换位置，合计相同，默认保留输入顺序。省略 `link_scorer` 时保持原有词项排序。
- `embedding.scorer` 在一次打分内去掉重复正文并分批编码，默认每批最多 128 条。用余弦相似度评分，零向量得 0 分。批大小限制模型输入条数，不增加交付预算。量化模型对同批输入敏感时可设为 1。
- 绑定评分器后，整个筛选器会被视为需要模型。若输入混有禁止模型处理的来源，官方流水线会跳过该筛选器。可读空间和可选的 `allowed_refs` 仍由请求限定，不能靠插件拓宽。

### 组合筛选并按编号选择原文

`recall.pipeline` 的构造参数和具名依赖统一改为有序列表 `passage_filters`。旧的 `passage_filter="related"` 改为 `passage_filters=["related"]`。单个策略注册时端口名仍为 `passage_filter`。默认空列表不做筛选。每个策略只看到上一阶段通过核验的连续原文，无法恢复已经排除的内容。返回 None 保留上一步结果，返回空映射提前结束。

下面先通过共享词找关联句，再让模型按局部编号选择依据。示例使用本地演示模型，运行无需网络。

```python
import asyncio
import json
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, builtin_registry
from best_memory.ports import Model
from best_memory.runtime import EmptyConfig

class LocalSelector(Model):
    """用简单条件演示第三方模型的返回契约。"""

    async def complete(self, system, prompt):
        units = json.loads(prompt)["passages"]
        return json.dumps({"ids": [p["id"] for p in units if "Vega" in p["text"]]})

async def demo():
    registry = builtin_registry()
    registry.add("host.selector", "model", EmptyConfig, lambda cfg: LocalSelector())
    config = {"bindings": {
        "selector": {"plugin_id": "host.selector"},
        "linked": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 2}},
        "pick": {"plugin_id": "model.passages",
                 "options": {"max_chars": 16000, "max_items_per_batch": 80, "max_batches": 2},
                 "dependencies": {"model": "selector"}},
        "recall": {"dependencies": {"passage_filters": ["linked", "pick"]}},
    }}
    space = SpaceRef("org", "a")
    spaces = frozenset({space})
    access = AccessContext("org", "reader", spaces, spaces)
    async with BestMemory(config, registry, environ={}) as app:
        source = Source(SourceRef(space, "inline", "note", "v1"), {}, "user", None,
                        "Aster uses Nimbus. Nimbus runs on Vega. Other notes.")
        await app.engine.observe(access, space, [source])
        hits = await app.engine.recall(access, "Aster", 500)
        print([(item.text, item.spans) for item in hits])

asyncio.run(demo())
```

返回第二句 `Nimbus runs on Vega.` 及其原文区间。生产环境可将示例工厂替换为 `lambda cfg: OpenAIModel(client, model_name)`，从 `best_memory.openai_model` 导入 OpenAIModel，由宿主管理异步客户端与凭据。也可以从 `best_memory.plugins.retrieval.passages` 导入 `ModelPassageFilter`、`ModelPassageConfig`，直接构造 `ModelPassageFilter(ModelPassageConfig(max_chars=16000), model)`。

- 模型收到查询和候选片段的正文与局部编号。只接受 `{"ids": [0, 2]}` 形式的结果。空数组表示无依据。每批返回的编号数不得超过该批片段数，计数在去重前完成。在这个上限内重复编号会去重。来自 `best_memory.plugins.retrieval.passages` 的 `InvalidPassageSelection` 表示已解析的选择结构或数量不符合约束。子类 `InvalidPassageID` 表示负数、跨批、越界或非整数编号。两者都继承 ValueError，异常不携带原文或模型输出。输出文字始终由核心从所选区间截取。模型返回顺序不决定交付顺序。
- 通过 `Model.complete_json(system, prompt, schema=...)` 接入第三方模型时，用本次调用的 schema。编号在一次请求内连续分配，例如第二批收到 7、8 两个编号，`items.minimum` 为 7、`items.maximum` 为 8、`maxItems` 为 2，返回 `{"ids":[8]}` 可选中第二段。不要将编号从 0 重新计数，也不要跨批复用 schema。只实现 `complete` 的文本适配器由插件在收到 JSON 后执行同样的本地校验。约束解码需要模型端支持这些字段。
- max_chars 限制每批序列化后的输入 JSON 字符数，不含系统提示。max_batches 默认为 1，整批超限时沿用上一阶段结果。需要分批时可配置 `{"max_chars": 16000, "max_batches": 4}`。先检查能否完整分批，再按原顺序逐批调用模型。单段放不下或总批数超限时跳过整轮模型筛选。每次只能选择本批提供的编号，跨批编号会报错。各批独立筛选，模型看不到其他批次的冲突信息。默认未装配此插件。额外模型调用会增加耗时，也可能丢失有用依据。
- 可在 `model.passages` 的绑定选项中设置 `timeout_seconds = 0.8`，或从 Python 传入 `ModelPassageConfig(timeout_seconds=0.8)`。配置值必须为有限正数，覆盖同一次筛选的全部模型批次。截止时间触发后整轮沿用进入筛选时的证据，已完成批次的部分选择不提交，并记录 `passage_filter_abstained`。缺省时由宿主和模型客户端管理等待时间。调用方取消及模型本身抛出的异常继续向上游传播。
- 自定义模型筛选插件需声明 `uses_model = True`。引擎发现当前批次含临时来源或不允许持久化正文、派生或索引的来源时，保留整批并跳过该模型阶段。宿主仍需确认所选模型可以接收请求与来源内容。第三方插件在宿主进程中运行，必须可信。
- `RecallTrace.stages` 依执行顺序记录每轮 filtered_refs 和有明确选择时的 filtered_passages。因来源限制跳过模型时记录 `model_filter_skipped`。插件主动返回 `None` 时记录 `passage_filter_abstained`，例如内置模型筛选器的输入无法在批数限制内分完。主动选空时记录 `filtered_passages=0`，交付为空。该追踪没有保存原文和模型响应。

### 控制每批片段数量

同样的字符数，几百条短消息可能比几篇长文需要返回更多编号。用 `max_items_per_batch` 限制一次送给筛选模型的片段数，按片段计算，同一个来源的两个分离区间计两项。默认 `None`，设置后必须是正整数。每批仍受 `max_chars` 限制，任一上限先到就分批。设置 `max_batches` 时要覆盖全部输入。例如每批 80 条、最多两批，161 条会在调用模型前跳过整个筛选，沿用上一阶段结果。

```python
from best_memory.plugins.retrieval.passages import ModelPassageConfig, ModelPassageFilter

limits = {"max_chars": 64000, "max_items_per_batch": 80, "max_batches": 2}
policy = ModelPassageFilter(ModelPassageConfig(**limits), model)
```

具名装配时将 `limits` 传给上例 `pick` 的 `options`。模型需要同时比较前后文时，可保留整批，另用 `OpenAIModel(client, model_name, max_tokens=1024)` 为筛选实例预留输出空间。片段上限不能保证生成的 JSON 一定完整。两种配置都不更改最终交付的字符预算。分批会增加调用次数，也可能把相互关联的消息分开。

### 自定义片段筛选

继承 `best_memory.ports.PassageFilter` 并实现异步 select。passages 按带版本引用分组，每个 TextChunk 的 text 是一段连续的获准正文，start_char 和 end_char 是它在原文里的绝对字符坐标。下例由宿主只保留各候选中包含完整短语的区间。

```python
from best_memory import BestMemory, TextSpan, builtin_registry
from best_memory.ports import PassageFilter
from best_memory.runtime import EmptyConfig

class ExactPassage(PassageFilter):
    """只交付包含指定短语的原文块。"""

    async def select(self, query, passages):
        selected = {}
        for ref, chunks in passages.items():
            hits = tuple(TextSpan(p.start_char, p.end_char) for p in chunks if query in p.text)
            if hits:
                selected[ref] = hits
        return selected

registry = builtin_registry()
registry.add("app.exact", "passage_filter", EmptyConfig, lambda cfg: ExactPassage())
memory = BestMemory(registry=registry, environ={}, config={"bindings": {
    "exact": {"plugin_id": "app.exact"},
    "recall": {"plugin_id": "recall.pipeline", "dependencies": {"passage_filters": ["exact"]}},
}})
```

返回 None 继续使用原候选。空映射表示无结果。其他映射只保留指定引用，每个值是非空的 TextSpan 元组，按优先级排列。核心拒绝不存在的引用、错误版本、越界和跨未命中区间的片段。后续预算选择器只能在已核验的区间中选择，最终从原文按原始位置合并和切片。

### 区分模型停止和解析失败

`best_memory.openai_model.OpenAIModel` 校验返回的模型名和第一条回答。可以在宿主自己的调用边界捕获异常并记录类型，避免记录包含查询、证据或输出的对象。以下语义适用于此适配器，直接实现 `Model` 的插件自行处理其服务端错误。

| 现象 | 异常 |
| --- | --- |
| 响应模型与构造参数不同 | `UnexpectedModelError` |
| 没有可选回答 | `MissingChoicesError` |
| 正文为空 | 停止原因为 `stop` 时抛出 `EmptyStopError`，为 `length` 时抛出 `EmptyLengthLimitError`，其他原因抛出 `EmptyCompletionError` |
| 纯文本已有正文，停止原因为 `length` | `TruncatedTextError` |
| 有正文但 JSON 解析失败 | 停止原因为 `length` 时抛出 `TruncatedJSONError`，其他情况保留 `json.JSONDecodeError` |

没有可选回答和几种空正文异常均可由 `EmptyCompletionError` 捕获。空数组 `{"ids":[]}` 是有效选择，表示没有片段入选。即使停止原因为 `length`，能正常解析的 JSON 仍会交给插件按本批约束校验。

构造 `OpenAIModel(client, model_name, max_tokens=1024, text_retry_max_tokens=2048)` 可为 `complete` 配置一次长度重试。设置 `json_retry_max_tokens=2048` 可为 `complete_json` 单独开启长度重试。重试使用相同消息和响应格式，只增加输出 token 上限。两个选项默认关闭，上限都须高于 `max_tokens`。最后一次仍截断时，适配器抛出对应异常。

### 组装后再筛选证据

当每次能召回很多相关对话、模型只能处理其中一部分时，可以把 `PassageFilter` 绑定到 `recall.pipeline` 的 `delivery_filters`。默认空列表。筛选器在重排和组装之后运行，只能看到满足本次读取范围、版本、条数和字符预算的原文区间。传给筛选器的内容不含展示分隔符，坐标仍从每份原文的起点计算。

从候选检查到交付前，核心会再读取一次本次 `read_spaces` 内生效的使用限制。若有效限制集合发生变化，整批结果返回空，`RecallTrace` 记录 `restrictions_changed`。这包括 `allowed_refs` 以外的限制记录，因为先前的限制可能已经影响排序和选段。宿主需要结果时可重新发起请求，新请求按最新规则调用 `EligibilityPolicy`。集合不变时，交付复核不会重复调用模型判定。这里检查的是本次请求中的限制版本，不能替代宿主计算权限交集，也无法撤回插件此前已收到的内容。

使用限制生效时，`RecallTrace.stages` 按每轮实际执行记录候选排除数。HTTP 请求设置 `include_trace: true` 后从 `trace` 读取同一计数。

| 阶段 | 计数含义 |
| --- | --- |
| `eligibility_policy_unavailable` | 本次没有配置判定策略，排除本轮候选 |
| `eligibility_restriction_forbidden` | 有生效的限制不能交给判定模型，排除本轮候选 |
| `eligibility_candidate_forbidden` | 核心在调用模型策略前排除的候选，包括临时来源和禁止交给模型的来源 |
| `eligibility_policy_excluded` | 判定策略实际收到的候选中，未被批准的条数 |

同一个候选可出现在多轮，分析时以每轮为单位。计数里没有来源标识、正文、限制内容或模型输出，无法据此推断对单条候选的拒绝原因。

下面的示例交付前只保留正文中含完整短语的原句。直接复用前面的 `ExactPassage` 类和注册代码，给 `linked.passages` 留出关联句，再由 `app.exact` 在组装后收窄。

```python
import asyncio
from best_memory import AccessContext, Source, SourceRef, SpaceRef

async def demo_delivery():
    space = SpaceRef("org", "a")
    spaces = frozenset({space})
    access = AccessContext("org", "reader", spaces, spaces)
    source = Source(SourceRef(space, "inline", "report", "v1"), {}, "user", None,
                    "Atlas budget uses EUR. EUR rates are updated daily.")
    config = {"bindings": {
        "links": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 1}},
        "final": {"plugin_id": "app.exact"},
        "recall": {"dependencies": {"passage_filters": ["links"], "delivery_filters": ["final"]}},
    }}
    async with BestMemory(config, registry, environ={}) as app:
        await app.engine.observe(access, space, [source])
        hit, = await app.engine.recall(access, "Atlas budget", 500)
        print(hit.text)

asyncio.run(demo_delivery())
```

输出为 `Atlas budget uses EUR.`。在 Python 中直接构造时，可用 `RecallPipeline(retrievers, delivery_filters=[ExactPassage()])`。如果要用编号选择模型，可在前面的模型示例中把 `passage_filters` 改成 `["linked"]`，同时在同一 dependencies 中加入 `"delivery_filters": ["pick"]`。模型仅收到查询、正文和局部编号，时序和说话人不会自动加入筛选提示。

| 绑定位置 | 能看到的原文 | 返回空映射的效果 |
| --- | --- | --- |
| linked.passages 的 anchor_filter | 直接命中的句子 | 停止扩展，保留直接命中 |
| recall.pipeline 的 passage_filters | 区间选择与重排前的有效候选 | 本次没有证据 |
| recall.pipeline 的 composition_filters | 重排后尚未分配预算的有效候选区间 | 本次没有证据 |
| recall.pipeline 的 delivery_filters | 已组装且复核过的证据 | 本次没有证据，不补入其他候选 |

每一轮可以返回 `None` 沿用输入。后续轮次不能恢复先前丢弃的来源和区间，也不能跨缺口。筛选后会再次复核版本、撤回状态、来源与开销，动态来源可能额外回读。模型策略遇到临时或受限来源整批跳过。通过 `RecallTrace.stages` 中的 `composed`、每轮 `delivery_refs` 和最终 `delivered` 观察条数变化。编号选择会增加调用和延迟，缩短上下文也可能漏掉中间依据，建议结合任务级评分决定是否启用。

### 在分配预算前收窄已排序的长来源

配置 `composition_filters` 后，官方流水线先完成现有重排，再从已核验的候选区间选择要交给组装器的片段。保留剩余候选的相对次序和重排分数。组装器按收窄后的正文和格式费用分配预算，可为原本放不下的其他候选留出空间。使用 `long_source.passages` 可以只筛选达到指定长度的原始来源。

```python
from best_memory import BestMemory

memory = BestMemory({
    "bindings": {
        "links": {"plugin_id": "linked.passages", "options": {"anchors": 16, "links": 48, "hops": 2}},
        "focused": {
            "plugin_id": "long_source.passages",
            "options": {"min_chars": 4096},
            "dependencies": {"delegate": "links"},
        },
        "recall": {"dependencies": {"composition_filters": ["focused"]}},
    },
})
```

既有区间限制、读取范围和版本校验继续生效。使用 `RecallPipeline(retrievers, composition_filters=[...])` 也可直接注入。阶段耗时记录在 `composition_filter`，每轮留下的候选数记录在 `composition_filter_refs`。Advanced 可通过宿主装配使用相同绑定。

只想收窄某些发言人的长来源时，在 `long_source.passages` 设置 `source_speakers`。例如以下配置只处理由宿主登记为 `assistant` 的长原文，其他说话人沿用原区间。省略 `source_speakers` 时按长度过滤所有原始来源，空列表会跳过委托。标签按来源版本中的已核验值匹配。

```toml
[bindings.recall.dependencies]
composition_filters = ["long_assistant"]

[bindings.long_assistant]
plugin_id = "long_source.passages"
options = { min_chars = 1200, source_speakers = ["assistant"] }
dependencies = { delegate = "query_window" }

[bindings.query_window]
plugin_id = "lexical_window.passages"
options = { max_chars = 800 }
dependencies = { locator = "window_locator" }

[bindings.window_locator]
plugin_id = "word.window"
```

需要将最终交付中的原文摘录按会话原序呈现时，可用下列 TOML 包装 Advanced 的预算组装器。保留前述 `composition_filters` 配置。`projected_sources_only` 只重排原文摘录占用的位置，预算选中的引用与正文不变。

```toml
[bindings.recall.dependencies]
composition_filters = ["focused"]
composer = "ordered_excerpts"

[bindings.ordered_excerpts]
plugin_id = "session.compose"

[bindings.ordered_excerpts.options]
projected_sources_only = true

[bindings.ordered_excerpts.dependencies]
store = "store"
delegate = "composer"
```

当单行包含主体、适用条件和多句正文时，可在 `linked.passages` 的 `options` 加 `"line_context_chars": 256`。Python 和 TypeScript 均在选句、关联扩展和路径评分完成后恢复行上下文。若入选句所在行在当前获准区间内的部分不超过 256 字符，就按原文一并交付。过长的行仍只交付已选句子。以换行为边界，原文版本、预算及条数继续由流水线复核。省略此配置或设为 `0` 时沿用句子范围。

如果长来源关联后仍混入较多次要片段，可以串联 [`advanced_ranked_shortlist.toml`](../../examples/advanced_ranked_shortlist.toml)。该配置先选关联原句，再让宿主的 `PairScorer` 对可见长来源的片段做一次全局重排，最多保留 12 个。第二阶段按核验过的来源全文长度判断是否适用，避免第一阶段压缩后跳过原本适用的长来源。短来源及派生记忆照常参与组装，最终仍按请求的字符与条数预算交付。

运行评估时，可用 `--candidate-factory examples.evaluation_candidate:shared_advanced_from_config` 和 `--candidate-config examples/advanced_ranked_shortlist.toml`。直接在 Python 或 HTTP 宿主装配时，为这个 TOML 中的 `host.scorer` 绑定宿主使用的 `PairScorer`。外发前按原文的模型用途限制核验，实际模型耗时计入 `composition_filter`。超过本次最大对数或已经低于保留数时，现有筛选器沿用已选区间。

问答需要交付原文片段时，可用 [`advanced_ranked_shortlist_ordered.toml`](../../examples/advanced_ranked_shortlist_ordered.toml)。主排序沿用确定性融合分数，由组装前的 `cross_encoder.passages` 执行一次片段模型精排，随后按会话原序交付摘录。该选配在 FactCon 单跳 32K、262K 和 EventQA 的公开开发配对中降低了召回 P95，准确率均值持平或提高。需要比较仅改变会话顺序的历史双重排实验时，使用 [`8d3bb50` 的冻结配置](https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/8d3bb50/examples/advanced_ranked_shortlist_ordered.toml)。[配对回执](../../benchmarks/advanced.md#紧凑复序仅移除主模型重排)

```bash
uv run --no-project scripts/eval.py --panels eventqa-full --tier l2-5 \
  --auxiliary-config benchmarks/askbi_auxiliary.toml \
  --candidate-factory examples.evaluation_candidate:shared_advanced_from_config \
  --candidate-config examples/advanced_ranked_shortlist_ordered.toml
```

### 精排时保留关联路径

对需要跨句关联的长文，`linked.passages` 可绑定 `path_scorer` 并设置 `max_path_passages`。仍由 `anchors`、`links` 和 `hops` 决定供给范围。对这批原句做一次相关度打分后，一个关联片段与它尚未入选的上游片段一起占用名额。例如三段路径只剩两个名额时，继续检查下一个候选。已选中的公共上游只计一次。返回精确原文区间，仍由后续组装器执行整次请求的字符和条数预算。

可以在现有紧凑复序配置中把 `recall.dependencies.composition_filters` 改为 `["ranked_long_sources"]`，将原来独立的片段精排交给关联筛选器。

```toml
[bindings.ranked_passage_links]
plugin_id = "linked.passages"
options = { anchors = 16, links = 48, hops = 2, max_path_passages = 12 }
dependencies = { path_scorer = "passage_scorer" }
```

`passage_scorer` 为已有宿主 `PairScorer` 绑定。Python 和 TypeScript SDK 使用同一配置。计算的是共享词派生的候选路径，来源准入、模型用途和版本仍由 SDK 校验。该功能为选配。

在上例的 `options` 内加入 `path_score_max_chars = 768`，可让重排器共同读取从起点到当前句的原话。每个候选仍占一个评分项，路径长度含换行。超过该上限时按当前句打分，请按重排器的实际输入上限选择该值。缺省值 `0` 沿用单句评分。评分用的拼接正文不会进入记忆或替换入模的原文区间。

### 按请求选择证据覆盖范围

[`advanced_coverage_routing.toml`](../../examples/advanced_coverage_routing.toml) 通过 `coverage.composition_policy` 为 Advanced 增加请求级取证方案。该示例的 `broad` 沿用流水线组装器，适合需要较完整原文的请求。`focused` 在已排序的长来源上执行关联筛选、片段精排和摘录复序。两种路径共享原有索引、读取范围、来源留存、版本和预算校验。

宿主已经明确请求需要何种覆盖时，可以在 `engine.recall` 的 `attributes` 传入 `{"evidence_coverage": "broad"}` 或 `{"evidence_coverage": "focused"}`。使用 `BestMemory.resolve_context` 时，将同一字段传入 `ContextRequest.attributes`，它会随使用召回的注入规则生效。HTTP `/v1/recall` 和 `/v1/context` 使用相同的 `attributes` 字段。省略字段或候选中没有达到门槛的长来源时，沿用常规组装。字段名和长来源门槛可配置。路由只读取已传入的覆盖需求与已核验候选，不增加生成式模型调用。`composition_policy` 和 `composition_policy_override` 分别记录路由阶段耗时与实际是否采用替代方案。

```python
from pathlib import Path

from examples.evaluation_candidate import shared_advanced_from_config

async with shared_advanced_from_config(
    embedding=shared_auxiliary,
    model=model,
    config_file=Path("examples/advanced_coverage_routing.toml"),
) as memory:
    evidence = await memory.engine.recall(
        access, "北区仓库的交接截止时间是什么？", 8000,
        attributes={"evidence_coverage": "focused"},
    )
```

`shared_auxiliary` 由宿主提供，实现 `EmbeddingModel` 和 `PairScorer`。`model` 用于 Advanced 现有的后台形成能力。服务调用传入相同字段。

```bash
curl --json '{"query":"北区仓库的交接截止时间是什么？","budget":8000,"attributes":{"evidence_coverage":"focused"}}' \
  -H "Authorization: Bearer $BEST_MEMORY_SERVER_TOKEN" http://127.0.0.1:8000/v1/recall
```

自定义策略可实现 [`CompositionPolicy`](../../src/best_memory/plugins/retrieval/composition_policy.py) 的 `choose(request, ranked)`。返回 `CompositionPlan` 绑定处理本次请求的组装器和预算前筛选链，返回 `None` 沿用流水线配置。注册到 `composition_policy` 端口后注入 `recall.pipeline` 的同名依赖。运行中只接受宿主配置的绑定，外部请求字段可以表达覆盖需求。

如果宿主将紧凑摘录设为默认，可以在同一策略的依赖中绑定 `broad_composer = "composer"`。显式传入 `{"evidence_coverage": "broad"}` 时使用这个组装器和它的 `broad_filters`，未声明宽证据筛选链时直接组装当前排序后的候选。下例可在上述 TOML 的相应表内追加或合并。组装前已经由其他召回阶段裁剪的区间继续使用当前可见结果。

```toml
[bindings.recall.dependencies]
composition_policy = "coverage_route"
composer = "ordered_excerpts"
composition_filters = ["ranked_long_sources", "shortlist_long_sources"]

[bindings.coverage_route.dependencies]
composer = "ordered_excerpts"
filters = ["ranked_long_sources", "shortlist_long_sources"]
broad_composer = "composer"
```

示例在 `coverage_route.options` 启用了 `skip_source_rerank = true`。如需对精确请求依次进行整篇和片段重排，将其设为 `false`。只有宿主显式选择 `focused`、已核验候选包含符合长度要求的长来源，且整篇模型重排器声明允许沿用初排时，才从融合次序直接进入片段筛选。宽覆盖、未声明覆盖方式、只有短来源，以及要求必须执行的整篇重排器继续使用原设置。该选项要求筛选链包含模型片段重排。跳过整篇重排时追踪记录 `model_ranker_skipped_for_composition`，来源、区间与预算继续由 SDK 核验。

进入模型片段筛选的候选仍含动态或其他禁止模型处理的来源时，该筛选器跳过这一批。若配置 `rerank_eligible_subset = true`，整篇模型重排仍在合规证据原本占用的位置内执行，受限依据按原位置参与组装。

宿主如果用独立的查询理解服务选择覆盖范围，可以将分类后的值直接传入同一个请求。分类服务读取传给 `recall` 的原查询。下面的 `classify_query` 是宿主异步函数，返回 `focused` 或 `broad`。示例在超时或返回不明确时走宽覆盖，选择的等待上限包括排队。在线实验验证了同一装配的两种实际交付，并单独记录分类与召回耗时。[回放和在线核验](../../benchmarks/advanced.md#由真实检索查询选择长文覆盖范围)

```python
import asyncio

async def recall_with_coverage(memory, access, query, budget, classify_query):
    try:
        async with asyncio.timeout(1.5):
            coverage = await classify_query(query)
    except TimeoutError:
        coverage = "broad"
    return await memory.engine.recall(
        access, query, budget,
        attributes={"evidence_coverage": "focused" if coverage == "focused" else "broad"},
    )
```

### 会话和长来源的联合召回装配

[`advanced_session_evidence.toml`](../../examples/advanced_session_evidence.toml) 可叠加到 Advanced。它以整份来源计算 BM25、为向量块补充索引上下文，并融合词法及向量命中的原文区间。在来源排序之前，先对至少 2,400 字符的可见正文扩展关联句，再按原文长度判断是否进行会话内保留与精排。短来源参与混合召回和预算排序。组装器在预算内选材，并恢复具有可信原序的会话片段顺序。画像和其他形成处理器继承 Advanced 的配置。

宿主需将 `host.scorer` 绑定到 `PairScorer`，用于 13 至 64 个待比较片段的交叉编码。向量块的索引内容随配置改变，切换时请使用新索引，或用仍可读取的来源重建。原文用途限制、授权范围、版本和预算由原流水线继续核验。用本仓库的评估工厂可复用相同装配。

```bash
uv run --no-project scripts/eval.py --panels factcon-sh32k --tier l2-5 \
  --candidate-factory examples.evaluation_candidate:shared_advanced_from_config \
  --candidate-config examples/advanced_session_evidence.toml
```

### 选择用于扩展的直接命中

当同一个词连到多个主题时，可以让宿主决定沿哪些原句继续查找。将一个 `passage_filter` 绑定到 `linked.passages` 的 `anchor_filter` 依赖。它只收到本次直接命中的原句。选中某句会允许该句引出其他材料。未选中的直接命中仍会交给下游，最终是否返回由后续筛选和预算决定。

以下示例只沿包含 blue 的句子扩展。查询 atlas 时，两条直接命中都保留，额外找到 blue south。示例只用内存存储，无需模型和目录视图。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, TextSpan, builtin_registry
from best_memory.ports import PassageFilter
from best_memory.runtime import EmptyConfig

class BlueTopic(PassageFilter):
    """示例宿主按主题选择扩展起点。"""

    async def select(self, query, passages):
        selected = {}
        for ref, chunks in passages.items():
            spans = tuple(TextSpan(p.start_char, p.end_char) for p in chunks if "blue" in p.text)
            if spans:
                selected[ref] = spans
        return selected

async def demo():
    registry = builtin_registry()
    registry.add("host.topic", "passage_filter", EmptyConfig, lambda cfg: BlueTopic())
    config = {"bindings": {
        "topic": {"plugin_id": "host.topic"},
        "linked": {"plugin_id": "linked.passages", "options": {"anchors": 2, "links": 2},
                   "dependencies": {"anchor_filter": "topic"}},
        "recall": {"dependencies": {"passage_filters": ["linked"]}},
    }}
    space = SpaceRef("org", "a")
    spaces = frozenset({space})
    access = AccessContext("org", "reader", spaces, spaces)
    source = Source(SourceRef(space, "inline", "note", "v1"), {}, "user", None,
                    "atlas red\natlas blue\nred north\nblue south")
    async with BestMemory(config, registry, environ={}) as app:
        await app.engine.observe(access, space, [source])
        hit, = await app.engine.recall(access, "atlas", 500)
        print([source.text[s.start_char:s.end_char] for s in hit.spans])

asyncio.run(demo())
```

也可直接构造 `LinkedPassageFilter(LinkedPassageConfig(anchors=2, links=2), anchor_filter=BlueTopic())`，两个内置类从 `best_memory.plugins.retrieval.passages` 导入。

- 不配置或返回 `None` 时，允许从全部直接命中扩展。返回 `{}` 时，只保留直接命中。作为普通流水线筛选器时，空映射仍会清空结果。
- 每个引用对应非空的 `tuple[TextSpan, ...]`，只接受提供过的完整区间和原始版本。不可缩短区间、拼接新句或更换版本。多轮共用 links 名额。links 为零时不调用该依赖。
- 可以复用前文的 `model.passages`，在扩展前和扩展后分别筛选。两次调用各有自己的编号与批次上限。前一次主动放弃时仍从全部直接命中扩展。若嵌套策略声明 `uses_model = True` 且来源限制禁止模型处理，整个关联步骤跳过，原候选继续向下游传递。宿主应评估额外调用成本，并单独验证召回收益。

### 在已选片段旁补充关联依据

有时模型只选中“Atlas 使用 Nimbus”，漏掉“Nimbus 部署在 Vega”。在[多跳开发对照](../../benchmarks/memoryagentbench-link-expansion-dev-report.md#筛选后补充关联片段)中，额外片段增加了文字覆盖，也使答题正确数从 24/100 降到 16/100。输出预算较紧时尤其要检查此风险。

可选插件 `support.passages` 将内部选择器的结果作为起点，从**同一批已获准的原文**中补充依据。关联打分只用本轮原文。可选的初选和复核模型由宿主绑定。默认装配不启用。宿主可以传入自己的 `PassageFilter`，也可以绑定 `model.passages`。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, TextSpan, builtin_registry
from best_memory.ports import PassageFilter
from best_memory.runtime import EmptyConfig

class MentionsAtlas(PassageFilter):
    """宿主按原文选择起点，每个起点都是输入中完整的片段。"""

    async def select(self, query, passages):
        result = {}
        for ref, chunks in passages.items():
            spans = tuple(TextSpan(p.start_char, p.end_char) for p in chunks if "Atlas" in p.text)
            if spans:
                result[ref] = spans
        return result

async def demo():
    registry = builtin_registry()
    registry.add("host.topic", "passage_filter", EmptyConfig, lambda cfg: MentionsAtlas())
    config = {"bindings": {
        "pool": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 3}},
        "topic": {"plugin_id": "host.topic"},
        "support": {"plugin_id": "support.passages", "dependencies": {"anchor_filter": "topic"}},
        "recall": {"dependencies": {"passage_filters": ["pool", "support"]}},
    }}
    space = SpaceRef("org", "project")
    spaces = frozenset({space})
    scope = AccessContext("org", "reader", spaces, spaces)
    row = Source(SourceRef(space, "inline", "note", "1"), {}, "user", None,
                 "Atlas uses Nimbus. Nimbus runs on Vega. Harbor is offline.")
    async with BestMemory(config, registry, environ={}) as app:
        await app.engine.observe(scope, space, [row])
        item, = await app.engine.recall(scope, "Atlas", 500)
        print([row.text[p.start_char:p.end_char] for p in item.spans])

asyncio.run(demo())
```

输出为 `['Atlas uses Nimbus.', 'Nimbus runs on Vega.']`。在 Python 中也可以直接从 `best_memory.plugins.retrieval.passages` 导入 `SupportingPassageFilter`，调用 `SupportingPassageFilter(anchor_filter=MentionsAtlas())`。

- `pool` 将原文切成直接和关联候选。内部的 `topic` 只负责选起点。若将它单独排在 `support` 前面，已经删除的片段无法找回。权限、保密和强制排除规则应在外层执行，不能用起点选择器表达。
- 起点必须匹配输入的完整引用、版本和原文坐标。返回 `{}` 时无结果，返回 `None` 时保留本步输入。嵌套模型沿用 `uses_model` 声明和受限来源跳过规则。
- 从起点去除本次查询中的词，用剩余词在当前候选池中的逆文档频率打分。仅补充一轮，默认添加的片段数最多等于去重后的起点数。同分时按输入顺序取舍。需要稳定会话顺序时将 `session.passages` 包在外层。
- 补充项与起点一起参与后续选择、重排、条数和字符预算。紧预算下起点也可能被淘汰。对内容完整性有要求的宿主应检查最终证据区间。该策略适合关系查找，可能额外带入同名对象或无关更新。

### 复核关联片段

如果应用需要的是部署地点，初选可能只选中系统名，直接补充又可能混入无关变更。在 `support.passages` 里给 `review_filter` 绑定第二个 `PassageFilter`，它可以从起点和关联片段中重新决定交付内容。只有找到补充时才调用。复核器也可以移除起点。

沿用上一节的例子，定义下面的类，在 `demo()` 中创建好 `config` 后、构造 `BestMemory` 前执行注册与配置。此例不需要模型，运行后只输出 `['Nimbus runs on Vega.']`。

```python
class Deployment(PassageFilter):
    """宿主只交付明确记录部署关系的完整句子。"""

    async def select(self, query, passages):
        result = {}
        for ref, chunks in passages.items():
            spans = tuple(TextSpan(p.start_char, p.end_char) for p in chunks if "runs on" in p.text)
            if spans:
                result[ref] = spans
        return result

registry.add("host.deployment", "passage_filter", EmptyConfig, lambda cfg: Deployment())
config["bindings"]["review"] = {"plugin_id": "host.deployment"}
config["bindings"]["support"] = {
    "plugin_id": "support.passages",
    "options": {"extra_per_anchor": 3},
    "dependencies": {"anchor_filter": "topic", "review_filter": "review"},
}
```

直接构造的等价写法如下。把 `policy` 放在候选生成器之后，传给 `RecallPipeline` 的 `passage_filters`。

```python
from best_memory.plugins.retrieval.passages import SupportingPassageConfig, SupportingPassageFilter

policy = SupportingPassageFilter(
    MentionsAtlas(), config=SupportingPassageConfig(extra_per_anchor=3), review_filter=Deployment(),
)
```

- `extra_per_anchor` 是正整数，默认 1。两个不同起点、倍率 3 时共用 6 个补充名额，按关联分统一分配。复核看不到其余候选。引用和区间必须原样选取，即使初选见过的片段，也不能在复核时从池外找回。
- 初选返回 `None` 表示放弃整个步骤，返回 `{}` 表示无结果。复核返回 `None` 时只保留初选，异常向上传播。复核的空映射按下面的职责范围处理。
- 想让同一个模型分两次判断，可将两个依赖都指向前文的 `pick`。每轮独立编号，分批预算分开计算。两者任意一个声明 `uses_model = True` 时，整个步骤都遵守模型来源限制。第三方插件必须如实声明模型使用。
- 这项策略默认关闭。需要用[同环境配对验证](../../benchmarks/omni-protocol.md#关联依据复核对照)分别检查可见依据、最终答题和额外调用成本。复核无法恢复未进入本次候选池的原文。

### 只复核新增片段

当起点本身是必须随附的出处时，可以限制复核器的职责。把前例中的 `options` 换成 `{"extra_per_anchor": 3, "review_scope": "additions"}`，或直接传入 `SupportingPassageConfig(extra_per_anchor=3, review_scope="additions")`。两个模式看到同一批起点和补充，复核器都不能选取池外原文。

| 复核返回值 | `all`（默认） | `additions` |
| --- | --- | --- |
| 只选中部署地点 | 只交给下一步部署地点 | 交给下一步系统名及部署地点 |
| 空映射 `{}` | 本步无结果 | 没有补充，保留初选 |
| `None` 或没有补充可供复核 | 保留初选 | 保留初选 |

未传入 `review_filter` 时不执行复核，沿用按分数补充的行为。若要求某个选择器有权删除原文，请使用 `all` 或独立的强制筛选步骤。`additions` 只保留**这一步**的初选。后续重排、字符预算、来源撤回和最终范围检查仍可能淘汰起点。应用要求完整引用时，应核对最终 `Evidence.spans`。

## 诊断

先检查来源是否已观察、当前版本与访问范围；直接读回原文验证来源政策；检查变更游标和向量索引进度；检查通道返回的 Candidate、融合后的 ref/spans、扩展锚点、使用限制、排序与最终 budget。不要将测试问题标签或参考答案送入形成和召回。

### 按会话顺序提供筛选材料

多轮对话、修订记录和任务轨迹可以在写入时传入 `Source(..., locator={"session": "thread-1", "ordinal": 12}, ...)`。session 是字符串或整数，ordinal 是表示先后顺序的整数。在上面的编号选择示例中，创建 config 后、构造 BestMemory 前加上以下两行。

```python
config["bindings"]["ordered"] = {"plugin_id": "session.passages", "dependencies": {"store": "store", "delegate": "pick"}}
config["bindings"]["recall"]["dependencies"]["passage_filters"] = ["linked", "ordered"]
```

也可以从 `best_memory.plugins.retrieval.session` 导入 `SessionOrderedFilter`，用 `SessionOrderedFilter(engine.store, pick)` 包装已有的 PassageFilter。插件只读取已获准的来源版本，按空间、连接、会话分组，各组只在自己原来的位置内排序。同一会话内的入选项只要有一条缺少整数序号，或出现重复序号，该组就保留原顺序，也不按位置扩展。未知会话的来源及派生记忆保留原位。同一来源内按 start_char 升序恢复原文次序，包括按相关度提供的扩展起点。片段边界保持不变，模型不会看到会话标识。若下游声明使用模型，来源限制仍在进入包装器前生效。

该插件只改变传给筛选器的输入顺序。最终交付仍由重排和组装插件决定。每个候选来源需额外读取一次存储记录，使用远程后端时应评估延迟。

### 超长来源的区间交付

一条工具轨迹可能比整个上下文预算还长。宿主能接受部分证据时，可以显式接入 `overflow.excerpt`。默认配置与 `BestMemory.recommended(embedding)` 均关闭此插件。下面用内存存储和默认全文通道展示配置，`access`、`space` 由宿主提供。

```python
from datetime import UTC, datetime
from best_memory import BestMemory, Source, SourceRef

async def recall_excerpt(access, space):
    config = {"bindings": {
        "locator": {"plugin_id": "query.excerpt"},
        "window": {"plugin_id": "overflow.excerpt", "options": {"max_chars": 64},
                   "dependencies": {"excerpt": "locator"}},
        "recall": {"dependencies": {"overflow": "window"}},
    }}
    ref = SourceRef(space, "inline", "task-log", "v1")
    text = "progress " * 100 + "Atlas delivery arrived"
    async with BestMemory(config, environ={}) as app:
        await app.engine.observe(access, space, [Source(ref, {}, "agent", datetime.now(UTC), text)])
        hits = await app.engine.recall(access, "Atlas delivery", budget=128, overhead=lambda *_: 1)
        return [(hit.ref, hit.text, hit.spans) for hit in hits]
```

- **范围**　只处理本次允许读取全文、没有已选匹配区间的 `SourceRef`。原文连同格式开销单独放不下时才尝试。已有限定区间、派生记忆、已撤回或不在请求范围的记录不能借此扩展。
- **预算**　`max_chars` 默认 2,048，必须是正整数。定位器给出一个连续窗口，核心按来源版本截取左闭右开的 `[start_char, end_char)`。原文不变。默认排序与组装下，完整证据先占用预算，剩余额度放不下窗口就跳过，不截成零散尾段。最终仍按 `overhead` 和 `limit` 复核。自定义重排或组装器可能改变选择，应单独核验。
- **保留标题**　只有宿主确认首行可作为标题时，才将示例里的 `window.options` 换成 `{"max_chars": 2048, "header_chars": 256}`。默认值 0 表示关闭，取值必须为小于 `max_chars` 的非负整数。首行非空、有换行且长度不超过此值时，插件为完整首行和 `\n…\n` 分隔符预留字符。若标题和窗口重叠则直接交付连续开头。无合适标题或预留后已没有正文空间时仍只给正文窗口。分段交付时按 `hit.spans` 分别引用，分隔符没有原文坐标。保留标题会减少正文空间，可能丢失原本命中的查询词。
- **换定位器**　实现 `best_memory.plugins.retrieval.planning.ExcerptPolicy.start(query, text, matches, width)` 返回合法的原文字符起点。在 `builtin_registry()` 上以类型 `excerpt` 注册工厂，替换示例中 `locator.plugin_id`，将注册表传给 `BestMemory(config, registry, environ={})`。内置策略只按查询词覆盖定位，不识别工具调用边界。需要完整调用和返回时不能把命中一个区间当作完整动作。
- **引用**　保存或展示时携带 `hit.ref` 和 `hit.spans`，空区间元组代表全文。请求级来源仍遵循原连接的保留策略。带 E5、全文和 RRF 的装配见[开发实验](../../benchmarks/product_baseline.py)，通过 `overflow_config()` 从推荐配置派生，实验结果见[开发回放](../../benchmarks/evaluation-tiers.md#超长来源开发回放)。

#### 只在正常选材为空时交付窗口

复用上例的 `locator` 和 `window`，将召回的 `overflow` 依赖改为组装器绑定。委托组装器仍使用原来的选材策略。只要已有一条入选证据，就直接交付原集合和顺序。正常选材为空时，从本次获准且超出预算的完整 `SourceRef` 定位原文窗口，再交给同一组装器按实际格式费用选材。

```python
config["bindings"]["base_composer"] = {"plugin_id": "budget.compose"}
config["bindings"]["fallback"] = {
    "plugin_id": "excerpt_fallback.compose",
    "dependencies": {"delegate": "base_composer", "overflow": "window"},
}
config["bindings"]["recall"] = {"dependencies": {"composer": "fallback"}}
```

直接组装 `RecallPipeline` 时，也可将原组装器包装后传给 `composer`。

```python
from best_memory.plugins.retrieval.composition import (
    BudgetComposer, ExcerptFallbackComposer, OverflowConfig, OverflowExcerpt,
)
from best_memory.plugins.retrieval.planning import QueryExcerpt

composer = ExcerptFallbackComposer(
    BudgetComposer(),
    OverflowExcerpt(OverflowConfig(max_chars=64), QueryExcerpt()),
)
```

回退仍受当前请求的来源版本和白名单约束，已有片段或派生记忆不会被扩大为新窗口。核心在交付前重新核对引用、区间和预算。若已选结果在最终复核时被撤回，本次交付仍可能为空。

#### 原始消息先可读，随后形成和建索引

需要缩短写入等待时，SDK 可传 `wait_for=WaitFor.ACCEPTED`，HTTP 的 `POST /v1/observations` 可传 `"wait_for": "accepted"`。该模式返回已提交的来源版本。词法通道可先查询获准持久化和索引的原文，派生处理和向量更新由宿主调度。当一份原文比请求预算大时，可组合上例的摘录回退，交付当前版本里的可核验片段。回退需要词法或其他通道先找到候选。来源连接和本次请求的读取范围照常生效。存储与调度见[形成接入指南](formation.md)，受控验证见[长来源回放](../../benchmarks/advanced.md#长来源的并行事实形成)。

#### 用长来源的原文窗口换取更多完整证据

如果组装已用满大部分字符预算，但还有条数名额，可显式绑定 `rebalance.compose`。它先按宿主的原组装器和实际格式费用选材。随后在已选的完整原始来源中按长度考虑至多 `max_sources` 条，默认 1。每条来源先尝试一个至多 `max_chars` 字符的窗口。启用 `max_windows` 后，单个窗口装不下全部原有查询词时，可用多个原文区间保留这些词。默认只用一个窗口。每条来源的区间与分隔符合计仍受 `max_chars` 约束，已成组交付的来源保持原区间。

只要缩短了至少一条，就使用同一候选顺序重新选材一次。只有原来入选的引用均保留、相对顺序不变、其余已选正文一致，且新增至少一条完整证据时才接受。预算、读取范围、原文区间和版本仍由核心复核。

```python
from best_memory import BestMemory

app = BestMemory({"bindings": {
    "locator": {"plugin_id": "query.excerpt"},
    "budget": {"plugin_id": "budget.compose"},
    "rebalance": {
        "plugin_id": "rebalance.compose",
        "options": {"max_chars": 2048, "max_windows": 2},
        "dependencies": {"delegate": "budget", "excerpt": "locator"},
    },
    "recall": {"dependencies": {"composer": "rebalance"}},
}})
```

直接装配可向 `RecallPipeline` 传入 `composer=RebalanceComposer(RebalanceConfig(max_windows=2), BudgetComposer(), QueryExcerpt())`。前两种类在 `best_memory.plugins.retrieval.composition`，`QueryExcerpt` 在 `best_memory.plugins.retrieval.planning`。使用原来已有的组装器时，将它作为 `delegate`。这是按需启用的策略。需要完整动作与返回的来源宜交给工具成组策略。窗口可能省去查询词附近的回答细节，需结合下游任务验证。

### 一起交付请求与响应

工具动作和返回分开检索时，单条按相关性计费可能只留下返回。宿主能提供可靠的调用标识时，可将组装器换成 `pair.compose`，同时支持一条请求发出多次调用。默认内存版和混合召回推荐版都没有开启它。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def read_exchange():
    space = SpaceRef("tenant", "project")
    spaces = frozenset({space})
    access = AccessContext("tenant", "operator", spaces, spaces)
    config = {"bindings": {
        "exchange": {"plugin_id": "pair.compose", "options": {"reserve_unpaired": True},
                     "dependencies": {"store": "store"}},
        "recall": {"dependencies": {"composer": "exchange"}},
    }}
    records = [
        Source(SourceRef(space, "inline", role, "1"),
               {"session": "trace-8", "ordinal": i, "pair_id": "call-19", "pair_role": role},
               speaker, None, text)
        for i, (role, speaker, text) in enumerate([
            ("request", "agent", "Atlas inventory lookup"),
            ("response", "tool", "Atlas has 12 units"),
        ])
    ]
    async with BestMemory(config, environ={}) as app:
        await app.engine.observe(access, space, records)
        hits = await app.engine.recall(access, "Atlas", budget=128, limit=2, overhead=lambda *_: 1)
        return [(hit.ref.source_id, hit.text) for hit in hits]

print(asyncio.run(read_exchange()))
```

1. 宿主在来源接入时映射 `locator`。同空间、连接、会话的两条记录共用一个非空字符串 `pair_id`，角色分别为 `request` 和 `response`，请求的整数 `ordinal` 必须更小。并行调用的单条消息不能用第一个 ID 代表所有调用。来源提供方若声明了定位模型，模型也需接受这些字段。标识会随来源元数据保存，禁止持久化的标识不应放入定位信息。
2. 插件只检查已经通过范围、版本和来源检查的入围项。两端均为完整原文且关联唯一时，在较早命中处按请求、响应顺序一起扣减字符和条数。放不下整对就继续考察其他项。缺端、冲突、区间或没有已存定位信息时按单条处理。插件不查询另一端，也不解析正文。
3. 预留选项分别控制下面两类证据。两项默认关闭，允许同时开启。任一开启时，先对当前入围项做一次普通预算选择，再为受保护的部分按成组后的实际位置计算费用。组装器从剩余名额和费用中选择其他交互。
4. 计费函数应可重复调用。调整位置导致仅预留项就超预算时，沿用普通预算原始交付，此时可能只保留一端。成功成组的材料在最终交付时一起复核并按实际位置计费。SDK 的 `Evidence.delivery_group` 和 HTTP 的 `evidence[].delivery_group` 返回整组的精确引用及其顺序。本地评估逐题归档保留该字段，可复核组内证据是否相邻、完整和按序。后置筛选或版本复核移除或缩短任一成员时，整组省略，独立证据继续参与计费。`pair.compose` 只处理调用与返回，恢复整段会话顺序可另行配置 `session.compose`。

| `pair.compose` 的选项 | 保护的内容 | 取舍 |
| --- | --- | --- |
| `reserve_unpaired=True` | 普通预算已选、在当前候选中没有合格配对的独立证据，例如说明或用户消息 | 为独立证据保留额度，可能少放一些交互 |
| `reserve_complete=True` | 普通预算已同时选中请求和至少一个对应返回时，预留完整交互 | 补齐整组后若超过条数或字符上限，沿用普通预算原结果 |

例如限额为 3 条，普通排序依次是“甲的响应、乙的响应、乙的请求、甲的请求”。普通预算可以完整交付乙。直接成对会先选甲，余下一个位置容不下乙。将上例的 `exchange.options` 设为 `{"reserve_unpaired": True, "reserve_complete": True}` 后，会保留乙的请求和响应。这里假设四条均符合成组条件且字符足够。保护范围以进入组装器时的排序为准，扩展器或重排器先前移走的项不在保证之内。

下例从推荐装配派生新实例。`embedding` 由宿主提供。这样保留全文、向量和 RRF 的现有配置。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_exchange(embedding):
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    base = recommended_config()
    pair = PluginBinding("composer", "pair.compose", {"reserve_unpaired": True}, {"store": base.storage})
    bindings = tuple(pair if b.name == pair.name else b for b in base.bindings)
    return BestMemory(replace(base, bindings=bindings), registry, environ={})
```

第三方可继承 `best_memory.plugins.retrieval.composition.EvidenceComposer` 并实现 `async compose(self, request, ranked)`。只从 `ranked` 返回原有证据。用 `dataclasses.replace(item, delivery_group=refs)` 在相邻成员上声明同一组按顺序交付的完整版本引用。一个引用只属于一组。核心使用自己读取的正文，并核对成员完整性、顺序及预算。按最终位置调用 `request.cost(item, index)`，同时遵守 `request.limit` 和 `request.budget`。用 `registry.add("host.pairs", "composer", PairConfig, MyComposer, ("store",))` 注册，再替换上例中的插件名。内置类和选项为同模块的 `PairComposer` 与 `PairConfig`。

### 一条请求包含多个工具调用

一条助手消息调用两个工具时，把它保存为一条来源。在请求定位信息里用 `pair_ids` 声明全部调用，单次调用仍用 `pair_id`。下面的例子可以直接运行。库存先请求，价格先返回。交付顺序按可见历史中的 `ordinal` 确定。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def read_parallel():
    space = SpaceRef("tenant", "project")
    spaces = frozenset({space})
    access = AccessContext("tenant", "operator", spaces, spaces)
    config = {"bindings": {
        "parents": {"plugin_id": "source.request", "dependencies": {"store": "store"}},
        "exchange": {"plugin_id": "pair.compose", "dependencies": {"store": "store"},
                     "options": {"reserve_complete": True}},
        "recall": {"dependencies": {"composer": "exchange", "expanders": ["parents"]}},
    }}
    request = SourceRef(space, "inline", "lookup", "v1")
    link = {"source_id": request.source_id, "source_version": request.source_version}
    records = [
        Source(request, {"session": "s", "ordinal": 0, "pair_role": "request",
                         "pair_ids": ["stock", "price"]}, "agent", None, "Check price and stock")
    ]
    for ordinal, (key, body) in enumerate([("price", "Atlas USD 60"), ("stock", "Atlas 12 units")], 1):
        records.append(Source(SourceRef(space, "inline", key, "v1"),
                              {"session": "s", "ordinal": ordinal, "pair_role": "response",
                               "pair_id": key, "request_ref": link}, "tool", None, body))
    async with BestMemory(config, environ={}) as app:
        await app.engine.observe(access, space, records)
        hits = await app.engine.recall(access, "Atlas", budget=128, limit=3)
        return [hit.ref.source_id for hit in hits]

print(asyncio.run(read_parallel()))  # ['lookup', 'price', 'stock']
```

- `pair_ids` 是至少两个不同的非空字符串组成的列表，和 `pair_id` 互斥。响应各用自己的单个 `pair_id`。同一空间、连接、会话内，每个标识恰好匹配一个请求和一个返回。每条响应的整数序号不同且晚于请求。如有 `request_ref`，须与同一请求版本一致。
- 只有全部成员都入围且正文完整时，`pair.compose` 才在最靠前的成员位置尝试整组。请求占一个名额，返回各占一个，按最终位置分别计费。普通成组放不下时整组跳过。若开启预留且预留本身无法满足，保留原始选择，可能只含部分返回。不能据此推断所有调用均已完成。
- 缺少成员、声明重复、顺序冲突或版本不符时按单条处理。`source.request` 只可沿可见响应提供的精确引用补回授权请求。它不会按列表查找另一个返回，白名单、撤回和版本约束仍然生效。宿主只应在允许向本次请求展示整条调用原文时授权该来源。

### 按返回补查精确请求版本

如果动作正文没有命中查询，组装器看不到它。宿主知道原始关联关系时，可以在上例的响应定位信息中写入 `request_ref`，并独立启用 `source.request`。请求应声明响应的 `pair_id`，多次调用时该标识须属于请求的 `pair_ids`。双方还要提供相同的 `session`、各自的 `pair_role` 及整数 `ordinal`。两个插件都通过 [source_locators](storage-sources.md#自定义存储迁移) 批量读取元数据。下例在上面的 `read_exchange` 中构造完 `records` 后、进入 `async with` 前插入。把查询改为只匹配响应的 `"units"`。

```python
from dataclasses import replace

request, response = records
link = {"source_id": request.ref.source_id, "source_version": request.ref.source_version}
records[1] = replace(response, locator={**response.locator, "request_ref": link})
config["bindings"]["requests"] = {"plugin_id": "source.request", "dependencies": {"store": "store"}}
config["bindings"]["recall"]["dependencies"]["expanders"] = ["requests"]
```

扩展器只查看通过使用限制的已登记响应，逐个检查精确引用，空间和连接取自响应自身。已在候选池的请求不重复加分。若请求版本不在本次 `allowed_refs` 内、会话或关联标识不同、先后不符，不能由此补回。核心对扩展提案再次执行版本、撤回和来源策略检查。不会把旧请求自动替换成新版本。即使没有开启扩展器，组装器也尊重已提供的 `request_ref`，版本不匹配时不成组。扩展增加来源读取和索引后的处理成本，默认关闭。见[开发回放](../../benchmarks/pair-delivery.md)。

需要让补查请求优先级低于直接命中时，在上例装配前加上 `config["bindings"]["recall"]["options"] = {"expansion_weight": 0.0}`。在推荐版的正分 RRF 和按分数降序排列下，补查项将排到直接命中之后，成组时仍可跟随先入围的响应。该权重作用于管线中的所有扩展器。预留保护的是组装时的独立证据，无法保证其他步骤不改变选材。宿主需同时核对已入选的用户消息、完整对和整对丢失情况。

### 保留现有交付，用余量补查

将来源扩展器绑定为 `recall.pipeline` 的 `delivery_expander`，便可从实际入选的证据发现附加来源。以下示例使用上节的精确请求与回应定位。原召回、原组装器和原交付筛选先完成。扩展器只接收这批已核验的锚点，补充项按提议顺序使用剩余字符和条数，追加到交付末尾。

```python
config = {"bindings": {
    "requests": {"plugin_id": "source.request", "dependencies": {"store": "store"}},
    "recall": {"dependencies": {"delivery_expander": "requests"}},
}}
app = BestMemory(config)
```

还可直接构造 `RecallPipeline(retrievers, delivery_expander=RequestExpander(store))`。此选项默认关闭。扩展只接受 `SourceRef`，在同一次请求中复核精确版本、来源权限和使用限制。补充项单独经过已配置的片段及交付筛选，前序已排除或裁剪的引用不会作为新全文入选。最终失去锚点时，附加项也不交付。补查未用完条数或字符预算时，原结果的引用、排序和正文区间仍由原组装过程决定。

### 在组装完成后省略指定层

需要保留原本选中的示例和原话，只省略独立的行动记录时，可用 `omit_layers.compose` 包装现有组装器。插件在委托组装完成后执行，保留其余证据的相对顺序、版本和正文。显式交付组保持完整，腾出的名额不会在该步骤补选，核心仍按最终顺序复核可见性和费用。[原生消融与逐条复核](../../benchmarks/action-formation.md#只移除已选的行动记录)

```toml
[bindings.without_traces]
plugin_id = "omit_layers.compose"
options = { layers = ["action_trace"] }
dependencies = { delegate = "composer" }

[bindings.recall.dependencies]
composer = "without_traces"
```

将配置合并到启用了成功示例的 Advanced 装配，再交给 SDK 或 HTTP 服务加载。自定义组装时可从 `best_memory.plugins.retrieval.composition` 导入 `OmitLayersComposer` 和 `OmitLayersConfig`。需要让其他候选使用原层腾出的预算时，在委托组装器中配置 `layer_limits`，该配置在选材阶段生效。

使用统一评估入口复验时，把上面的片段作为候选 TOML，在已配置共享辅助模型的命令中传入 `--candidate-factory examples.evaluation_candidate:advanced_with_shared_execution_examples --candidate-config "$CANDIDATE_TOML"`。该工厂沿用成功示例的形成与索引，按 TOML 装配最终交付插件。

### 从已选成功示例补交工具返回

启用由执行结果驱动的[行动示例](formation.md#从成功示例回读原始观察)后，可以将 `action.observations.expand` 绑到同一交付阶段。插件从首个已入选的完整成功示例出发，读取原始轨迹记录的首末动作，对有调用依据的返回提出精确来源版本。使用本次请求剩余预算，优先保留原已选证据。每条补充都作为独立的原始 `Evidence` 返回，保留原文及引用。宿主需要逐条展示调用与返回的对应关系时，可用 `read_example_steps` 回读完整动作组。

```toml
[bindings.observations]
plugin_id = "action.observations.expand"

[bindings.observations.dependencies]
store = "store"

[bindings.observations.options]
max_observations = 2

[bindings.recall.dependencies]
delivery_expander = "observations"
```

该片段可合并到已有示例形成配置，用 `BestMemory(config_file=...)` 启动 SDK 或 HTTP 服务。Python 自定义装配也可传 `RecallPipeline(..., delivery_expander=ActionObservationExpander(ActionObservationExpansionConfig(max_observations=2), store))`，两个类均位于 `best_memory.plugins.experience.actions`。示例依赖宿主确认的成功结果。宿主提交了 `execution_receipts` 时，补查只提出所选动作中已确认的具体返回版本。省略时沿用原始调用与工具返回的匹配关系。显式 `allowed_refs` 需要授权示例、父轨迹、所选动作的调用及拟补交的返回。任一相关版本失效、成功回执撤回或超出预算时，核心按通常的证据规则过滤。该插件为可选，默认 Advanced 无需配置它。

在 `[bindings.observations.options]` 中设置 `step_selection = "query_overlap"`，可以按当前查询与已选示例的实际动作名称及参数选步。纯数字标识不参与匹配，同一个词出现在多步时降低权重。无匹配时只保留原已选证据。此规则只使用本次可见的示例正文，在 SDK 和 HTTP 中都无需额外模型调用。缺省 `"endpoints"` 保留首末动作的选材规则。

可将 `step_selection` 设为 `"trajectory_order"`，从已选示例按原执行顺序提出补充观察。然后在 `[bindings.recall.dependencies]` 给 `supplement_ranker` 绑定一个已配置的重排器，在使用限制检查及原文投影之后按实际返回正文排序。也可直接传给 `RecallPipeline(..., delivery_expander=observations, supplement_ranker=ranker)`。候选数仍由 `max_observations` 控制。原已选证据保持原顺序和预算，重排仅决定余量内的补充内容。禁止模型处理的候选不会传给模型重排器。若配置了 `rank_timeout_seconds`，它对该重排阶段独立计时。未配置重排器时沿用补查插件提出的顺序。

如需检查最多三份已入模的完整示例，可在同一配置中设 `max_anchors = 3`。插件按示例入模顺序从各自排好的动作中交错提出工具返回，一份示例没有匹配动作时继续考虑后续示例。`max_observations` 仍是整次补查的全局上限。省略 `max_anchors` 时检查第一份示例。历史配置中的 `max_examples` 更新为 `max_anchors`。

设置 `layers = ["example", "skill", "caution"]` 后，补查也支持已有实际执行结果的技能与失败提醒。示例仍使用 `step_selection`。技能和失败提醒先补整理时直接引用的工具返回，再按余量补当时提供过的前置观察。同一个来源只补一次。插件要求父轨迹的成功结果与技能对应、失败结果与提醒对应。设置 `require_execution_receipts = true` 时，示例、技能与失败提醒都只补交由宿主通过 `execution_receipts` 确认的工具返回版本。没有执行回执的经验仍可按权限召回正文。返回原始工具观察，宿主可用 `read_lesson_steps` 检查对应动作。若要同时接收这三类经验的观察，也需将 `max_anchors` 调到与请求预算相符的值。默认只补查 `example`。

如果工具来源约定在字符串第一行写入实际结果，其余行保存详细日志，可以只交付该行的原文区间。配置 `supplement_filters` 时，原有的候选和交付筛选先执行，新增筛选只应用于补查来源。加入下面的 `outcome_line` 绑定，并在已有的 `[bindings.recall.dependencies]` 表中增加 `supplement_filters = ["outcome_line"]`。

```toml
[bindings.outcome_line]
plugin_id = "json.first_line"
options = { field = "content", connection_ids = ["inline"] }
```

正文保留该行在 JSON 中的字面编码及精确字符区间，`ref` 仍指向原始工具返回版本。没有符合字段契约的完整 JSON 来源、本次白名单排除的来源及放不进剩余预算的行均不会补交。需回读完整上下文时，通过精确引用调用 `read_evidence` 或从示例调用 `read_example_steps`。

当同一条工具返回还记录了实际执行参数，可以设置 `options = { field = "content", include_fields = ["executed_call"], connection_ids = ["inline"] }`。首行和这些完整字段各引用同一来源版本中的精确原文区间，按原顺序共同交付并计入预算。任一指定字段缺失时省略该条补充证据。若需限定为宿主确认的执行回执，可同时启用 `require_execution_receipts`。

按 [ALFWorld 原生评估](../../benchmarks/README.md#交互任务-alfworld-接入)准备资产后，使用下面的命令评估 SDK 配置。配置文件及资产路径需要在评估机可读。此命令启用每轮独立的持久化目录。同一工厂可装配另一份关闭补查的 TOML 做组件对照。

```bash
uv run --no-project scripts/eval.py --remote liyigang@192.168.110.24 \
  --root "$ALFWORLD_ROOT" --panels alfworld --tier l2-5 \
  --candidate-factory examples.evaluation_candidate:execution_examples_ablation \
  --candidate-config "$OBSERVATIONS_TOML" --auxiliary-config "$AUXILIARY_TOML" \
  --generation-gate "$GATE" --jobs 1
```

### 从已选关系补交父事实的引文

画像变更、例外及其他派生关系可能只引用父记忆版本，字符坐标保存在父记忆上。宿主可把 `source.lineage` 的 `quotes_only = true` 绑定到交付阶段。扩展器只从已选记忆中提出精确来源版本。核心沿可见且仍有效的依赖链定位原文，复用剩余预算交付。

```toml
[bindings.parent_quotes]
plugin_id = "source.lineage"

[bindings.parent_quotes.options]
text_connections = ["inline"]
quotes_only = true

[bindings.recall.dependencies]
delivery_expander = "parent_quotes"
```

将这段配置传给宿主的 `BestMemory(config_file=...)` 或合并到现有装配。Python 插件入口也可直接使用 `SourceLineageExpander(text_connections=("inline",), quotes_only=True)`。`text_connections` 指定采用字符坐标的来源连接。缺少可复核坐标、父版本超出本次白名单或来源已撤回时跳过对应引文。引文恰好覆盖整条消息时，返回的正文就是完整原文。原记忆与补充引文分别使用当前请求的交付名额。

### 先选证据再按会话交付

如果要保留检索和重排决定的证据集合，只改变最后的阅读顺序，可以单独启用 `session.compose`。它与 `session.passages` 使用相同的定位字段，前者作用于交付，后者作用于筛选输入。两者可独立启用。

```python
config = {"bindings": {
    "select": {"plugin_id": "budget.compose"},
    "series": {"plugin_id": "session.compose", "dependencies": {"store": "store", "delegate": "select"}},
    "recall": {"dependencies": {"composer": "series"}},
}}
```

传给 `BestMemory(config, environ={})`，或从 `best_memory.plugins.retrieval.session` 导入 `SessionComposer`，将 `SessionComposer(engine.store, existing_composer)` 注入召回管线。先按已有策略分配正文预算和条数，再按空间、连接和 session 对已选来源分组，在每组原本的位置内按 ordinal 排序。同一组的入选项必须都有唯一整数序号。序号可以不连续。已知会话中只要有一项缺失序号、类型不符或序号重复，该组整体保留相关度顺序。其他会话仍可排序，未知会话的来源及派生记忆保持原位。来源的 `locator.session` 应标识宿主能够确认的会话。按条数、请求体大小或重试切开的写入批次属于传输元数据，应另行记录。只看本次已选证据，不探测未授权或未选中的消息。若按新序号计费会超出预算，保持已选集合及原有顺序。宿主的格式开销函数需要可重复调用，且最终展示应沿用返回顺序。

`session.compose` 将已选来源的精确版本和本次 `request.access` 一起交给 `store.source_locators` 批量查询，不重读正文。历史请求使用入选版本自己的定位，不能用当前版本的序号替代。没有登记定位的动态来源保持原位。`session.passages` 的筛选接口只接收候选片段，仍按各自引用读取版本记录。序号体现来源记录顺序，不能推断事实生效时间、撤回或冲突关系。若内层组装器声明多条证据必须一起交付，例如 `pair.compose` 的工具调用和响应，外层按首条证据的位置移动整组，保留组内顺序。未成组的证据仍按各自的位置排序。

长文摘录与完整对话混合交付时，可以在 `series` 绑定中设置 `"options": {"projected_sources_only": True}`。只有未声明交付组且带原文字符区间的单条来源会在彼此的槽位之间移动。整条消息、派生记忆和已声明的交付组保留各自的槽位，同会话的可见入选来源仍全部参与序号一致性检查。该模式也可与 `order_by_time` 合用。连续片段聚合会移动其他槽位，因此 `group_adjacent` 需要单独使用。

如果来源的 `occurred_at` 在会话之间使用同一个可信时钟，可以在 `series` 绑定中加 `"options": {"order_by_time": True}`。组装器先恢复每个会话内的顺序，再把已入选证据从最早排到最晚。同一时间保持会话内复序的结果，缺少时间的证据排在末尾。调整后的实际格式费用超出预算时，交付按相关性选出的原始顺序。该选项与 `group_adjacent` 分别用于跨会话时间线和连续片段交付，构造时选择其中一种。

### 归拢已经选中的工具调用和返回

当宿主提供可靠的会话、序号与调用标识时，可将 `interaction_order.compose` 放在原组装器外层。它使用内层已经选中的证据，把完整的工具交互移到其中任一成员最先出现的位置，组内先交付调用，再按来源序号交付返回。其他原文和派生记忆保持相对顺序。已有交付组也保持完整。缺少已登记的返回、定位有歧义或引用经过裁剪时，该交互的成员保留原有相对顺序。整批调序超过预算时，沿用内层完整结果。

```toml
[bindings.recall.dependencies]
composer = "ordered_interactions"

[bindings.ordered_interactions]
plugin_id = "interaction_order.compose"
dependencies = { store = "store", delegate = "composer" }
```

示例可叠加到官方 Advanced 的正常配置，`delegate` 指向宿主已有的组装器。也可以直接从 `best_memory.plugins.retrieval.composition` 导入 `InteractionOrderComposer`，构造 `InteractionOrderComposer(engine.store, existing_composer)`。插件只批量读取已选来源的定位元数据，召回结束时整组一起复核版本与权限。

### 按本轮观察补交历史原话

当执行器拿到新的工具返回后，可以把仍然有效的原请求作为 `query`，将本轮观察作为请求属性 `current_observation`。宿主可用 `initial_observation` 指明最初可见的状态，用 `observation_goal` 指明较短的任务目标，两项缺省均沿用 `query`。启用 `observation.compose` 后，已有组装器先正常选材。外层从尚未入选且本轮已核验的来源中，选择一条同时匹配任务词和新增观察词的历史摘录。较少在同批候选出现的词项获得较高权重。该选择只使用本次已有候选，局内计算无需额外模型调用。

```toml
[bindings.recall.dependencies]
composer = "follow_observation"

[bindings.follow_observation]
plugin_id = "observation.compose"
dependencies = { store = "store", delegate = "composer" }
```

宿主在写入来源时，用 `Source.locator["observation_span"] = {"start_char": start, "end_char": end}` 声明可独立交付的原文区间。坐标从该来源版本的正文第一个字符开始，左闭右开。若工具返回存在必须连同返回交付的执行参数，优先使用成组交付，并仅对能独立说明状态的部分声明摘录区间。已有交付组、来源版本、授权白名单和正文坐标继续由核心复核。

同一工具返回含多条可独立理解的记录时，可用 `Source.locator["observation_spans"]` 声明有序区间数组，例如每条包含商品编号、名称和价格的原文。使用数组时，每个区间独立匹配和计费。相同优先级按宿主声明顺序检查，组装器在同一次补证中交付一条。整页较大时，宿主仍可保留原始版本，同时交付其中能在预算内容纳的完整记录。

历史原话仅在特定业务环境有效时，在 `[bindings.follow_observation.options]` 设置 `applicability_attribute = "warehouse_layout"`。宿主在写入来源版本时设置 `Source.locator["warehouse_layout"] = "west-v3"`，并在当前 SDK 或 HTTP 请求的 `attributes` 中传入 `"warehouse_layout": "west-v3"`。组装器在计算相关性和预算前按同名字符串逐字匹配。请求缺少该属性时直接返回委托组装结果，历史来源的值缺失或不一致时跳过该来源。该条件仅约束额外补入的观察。宿主应使用实际可见状态产生该值，并继续让当前工具确认当前事实。

如果同一请求可以使用多个作业区域，宿主可以实现 `ObservationApplicability`，用已授权来源的 `locator` 和当次请求属性做本地判断。下面的接入约定在写入时记录 `Source.locator["dock"]`，在可信请求入口把当前开放站点编码为以空格分隔的业务标识。`allows` 返回 `False` 时跳过对应的额外摘录。可同时配置静态 `applicability_attribute`，两项条件都要通过。

```python
from best_memory import BestMemory, builtin_registry
from best_memory.plugins.retrieval.observation import ObservationApplicability
from best_memory.runtime import EmptyConfig


class AvailableDock(ObservationApplicability):
    """只补当前设施清单里的历史观察。"""

    def allows(self, request, locator):
        docks = (request.attributes or {}).get("open_docks", "").split()
        return locator.get("dock") in docks


registry = builtin_registry()
registry.add("host.available_dock", "observation_applicability", EmptyConfig, lambda _: AvailableDock())
memory = BestMemory(config_file="memory.toml", registry=registry)
```

保留前面的召回绑定，将 `follow_observation` 配置替换为以下内容。

```toml
[bindings.available_dock]
plugin_id = "host.available_dock"

[bindings.follow_observation]
plugin_id = "observation.compose"
dependencies = { store = "store", delegate = "composer", applicability = "available_dock" }
```

Python 直接装配也可为 `ObservationComposer` 传入 `applicability=AvailableDock()`。独立 HTTP 部署可通过 `best_memory_server.create_app(memory, access_resolver=...)` 使用注册了此策略的实例。访问范围、白名单、版本和预算仍在 SDK 核验，应用执行前继续让工具确认当前状态。

```python
from best_memory import BestMemory

async with BestMemory(config_file="memory.toml") as memory:
    evidence = await memory.engine.recall(
        access,
        "安排包裹签收",
        budget=48_000,
        limit=160,
        attributes={
            "current_observation": "仓库确认封签完整，等候签收",
            "initial_observation": "包裹已到仓库",
        },
    )
```

HTTP 服务使用同一份 TOML。将上例的 `query`、`budget`、`limit` 和 `attributes` 作为 `POST /v1/recall` 的请求字段，观察属性可传工具返回的完整文本。Python 自定义装配也可从 `best_memory.plugins.retrieval.observation` 导入 `ObservationComposer` 和 `ObservationComposeConfig`，构造 `ObservationComposer(ObservationComposeConfig(), store, delegate)`。应用可通过插件选项 `state_attribute`、`baseline_attribute`、`goal_attribute` 自定义属性名。

缺省使用委托组装后的预算余量，保留全部原交付。要允许替换，在插件选项中设置 `protected_chars`，并在可替换的来源版本上写入 `locator["observation_displaceable"] = True`。组装器最多移除一条完全位于保护前缀之后的独立原文。已有的工具调用及返回、已选派生证据的出处与成组交付保持完整。实际布局的字符开销、条数与正文共同计费，选取得分最高且能放入预算的摘录。所有摘录均无法放入时沿用原交付。启用 `RecallTrace(composition=True)` 后，`observation_supplemented` 标记选中的历史观察，`observation_replaced_source` 标记腾出预算的原文。一次替换的两条记录共用 `attempt`，`delivered` 反映最终交付结果。

宿主已知道本轮缺少哪个对象或字段的证据时，可以显式配置 `need_attribute`。例如库存执行器需要先定位一个托盘，可在首轮召回传入 `attributes={"missing_object": "托盘"}`，并用下列配置指定这个属性。SDK 与 HTTP 使用同一属性和值。组装器只在宿主声明的观察区间内查找大小写无关、词界完整的逐字匹配，按原候选顺序选择第一条能放入预算的摘录。完成这个步骤后，从请求中去掉该属性，组装器直接交付委托的选材。宿主决定对象或字段是什么，以及何时已经解决。在执行前仍应依据当轮工具返回确认当前值。

当摘录跨任务或跨会话交付时，建议在最终提示中保留其历史观察身份。商品编号可以指向曾经买过的商品。库存位置、价格或页面内容可能已变，仍由当前工具返回确认。相同名称或位置编号不会证明历史状态在当前环境成立。[原生任务复验](../../benchmarks/action-formation.md#在首轮补入当前所需的观察证据)

```toml
[bindings.follow_observation.options]
need_attribute = "missing_object"
```

### 省略当前输入已有的完整段落

如果宿主把同一份召回查询逐字交给下游模型，可用 `query_overlap.compose` 省略已选原文中已经出现在查询里的完整段落。查询与历史都按空行分段，默认匹配至少 120 字符的逐字段落。只会裁剪独立且尚未截取的原始来源，保留证据版本、顺序和其余原文区间。整条来源都将被省略时仍交付原条目。SDK 继续按实际渲染成本、访问范围和当前版本核验。

```toml
[bindings.recall.dependencies]
composer = "visible_query_overlap"

[bindings.visible_query_overlap]
plugin_id = "query_overlap.compose"
options = { minimum_chars = 120 }
dependencies = { delegate = "composer" }
```

直接装配可从 `best_memory.plugins.retrieval.query_overlap` 导入 `QueryOverlapComposer` 和 `QueryOverlapConfig`，构造 `QueryOverlapComposer(QueryOverlapConfig(), existing_composer)`。如果下游只收到改写后的查询或宿主会截断原查询，应沿用可完整交付历史正文的组装器。

如果希望先省略重复段落，把节省的字符用于同一批候选的其他证据，可设置 `before_selection = true` 并注入语义存储。SDK 只批量查询可能被裁剪的来源定位，保留登记为工具请求或返回的全文。委托组装器按投影后的正文重新分配预算，可能改变最终选中的引用。这个模式适用于下游完整接收当前查询的宿主。

```toml
[bindings.recall.dependencies]
composer = "visible_query_overlap"

[bindings.visible_query_overlap]
plugin_id = "query_overlap.compose"
options = { minimum_chars = 120, before_selection = true }
dependencies = { delegate = "composer", store = "store" }
```

直接注入时使用 `QueryOverlapComposer(QueryOverlapConfig(before_selection=True), existing_composer, engine.store)`。服务端 TOML 使用相同插件与选项。

### 在分配预算前比较相邻发言

`speaker_pair_rank.compose` 在同一个请求的已核验候选中，按同空间、同连接、同会话和相邻序号配对。两条完整来源分别匹配宿主指定角色，默认先 `user` 后 `assistant`。两条候选用各自倒数名次的平均值竞争顺位，组内按发生顺序交给委托组装器。委托仍独立应用原有预算和条数上限。有工具交互标记的来源继续沿用自身名次。候选已携带交付组时保留委托原有输入。

```toml
[bindings.recall.dependencies]
composer = "speaker_pair_rank"

[bindings.speaker_pair_rank]
plugin_id = "speaker_pair_rank.compose"
options = { adjacent_speakers = ["user", "assistant"] }
dependencies = { store = "store", delegate = "composer" }
```

Python 直接注入可从 `best_memory.plugins.retrieval.session` 导入 `SpeakerPairRankComposer` 和 `AdjacentSpeakersConfig`，用 `SpeakerPairRankComposer(AdjacentSpeakersConfig(), engine.store, existing_composer)`。本选项只重排已获准的候选，SDK 继续复核来源版本、撤回和实际交付预算。

### 让相邻的两条原话一起竞争预算

当单独交付一端可能缺少必要语境时，可使用 `atomic_speaker_pair.compose`。它用上一节的角色和倒数名次规则排列候选，再按最终位置对整对原话计费。留不出两个位置或容不下两条原话时，整对跳过，后续独立候选仍可参加选材。请求时就不可见的一端不参加配对。配对后任一成员被撤回或失效，最终核验会省略整对。每条已交付成员的 `delivery_group` 提供同一组精确版本引用及顺序。

```toml
[bindings.recall.dependencies]
composer = "atomic_dialogue"

[bindings.atomic_dialogue]
plugin_id = "atomic_speaker_pair.compose"
options = { adjacent_speakers = ["user", "assistant"] }
dependencies = { store = "store" }
```

Python 直接装配使用 `SpeakerPairRankComposer(AdjacentSpeakersConfig(), engine.store)`。具名配置与 Python 装配同样适用于 HTTP 服务。该插件直接应用请求的字符和条数预算，无需委托组装器。工具调用和返回可继续使用 `pair.compose`。该能力只依据同会话、同连接的相邻发言和角色识别成对原话，无法证明后一条确实回答或确认前一条。

### 把已经选中的连续原话放在一起

若一组问答都已入选，中间却夹着其他会话的内容，可将上例改成按连续段交付。

```python
config["bindings"]["series"]["options"] = {"group_adjacent": True}
```

直接装配时可从 `best_memory.plugins.retrieval.session` 导入 `SessionComposer` 与 `SessionConfig`，构造 `SessionComposer(engine.store, existing_composer, config=SessionConfig(group_adjacent=True))`。默认为 `False`，沿用上节的会话内复序。

例如已选队列按相关度为 A4、B2、A2、A3、A0、B1。开启后交付 A2、A3、A4、B1、B2、A0。每段放在该段首次命中的位置，段内按原序。A1 没有入选，因此 A0 仍单独参与排序。若本次无权读取 A3，A4 和 A2 也不会合并。无定位项、序号不可靠的会话和单条来源不参与合并，保留相对次序，绝对位置可能移动。

这只调整已选证据的顺序，不能补回遗漏，也不证明相邻两条存在工具调用关系。分段不会读取其他来源或改写证据区间。位置变化导致总费用超限时，整批沿用委托给出的原顺序。若要在预算分配前改变选材，请单独评估 [neighbor.compose](#让相邻原话参与选材)。

### 将已选的派生证据和出处相邻交付

可将 `lineage_order.compose` 接到现有选材器之后。只有派生证据和全部精确版本的完整原话都已入选，而且每份出处只被一条入选的派生证据引用，才把它们并为连续片段。片段从其中最靠前的已选位置开始，组内保留原顺序。已经声明的工具交付组保留完整，成员和正文区间沿用委托结果。宿主使用位置相关计费时，组装器重新核对字符预算，超限即恢复原顺序。

```toml
[bindings.ordered]
plugin_id = "lineage_order.compose"
[bindings.ordered.dependencies]
delegate = "composer"
[bindings.recall.dependencies]
composer = "ordered"
```

这里的 `composer` 是宿主原先给召回绑定的组装器名称。直接构造时可在 `best_memory.plugins.retrieval.composition` 导入 `LineageOrderComposer(delegate)`。它只使用已经选入本次上下文的证据，沿用引擎对来源、授权、版本和撤回的最终复核。

### 按单位预算得分选择完整证据

长消息可能使字符预算先于条数用尽。可以通过 `density.compose` 比较两种完整选材。这个插件适用于按同一尺度的正分数降序排列的候选，例如 RRF 配合 `budget.rank`。它不需要模型，不更改证据区间。裸实例和推荐版都未启用。

```python
from best_memory import BestMemory

memory = BestMemory({"bindings": {
    "pack": {"plugin_id": "density.compose"},
    "recall": {"dependencies": {"composer": "pack"}},
}}, environ={})
```

也可直接从 `best_memory.plugins.retrieval.composition` 导入 `DensityComposer`，传给 `RecallPipeline(..., composer=DensityComposer())`。这是普通预算组装的替代选项，不继承其他组装器的预留、时间轴或分层配额。

1. 先按普通预算组装。无可用结果、已用满条数、全部放下、存在非正分数或分数未降序时，保留普通结果。
2. 固定第一条能放下的证据。剩余候选按得分除以预计占用比例降序选择。比例取单条占剩余字符预算和占剩余名额比例的较大值，估价使用首个剩余位置。短消息也要消耗一个名额。
3. 只有总分严格增加且按原排名恢复后仍能付清实际位置费用，才采用新选择。宿主的 `overhead` 需可重复调用。最终版本与正文复核仍由核心完成。

若混合检索或重排之后只能保证候选顺序，给绑定配置 `options = {"rank_k": 60}`。该模式用 `1 / (rank_k + 名次)` 比较选材，结果保留原有证据分数和相对顺序。遇到显式交付组时沿用普通选材。两套 SDK 均支持该配置，Python 对应 `DensityComposer(DensityConfig(rank_k=60))`，TypeScript 对应 `new DensityComposer({ rankK: 60 })`。省略 `rank_k` 时，两端继续使用各自的分数密度策略。

**风险**　大量短消息的总分可能超过少数关键长消息。选择更多来源不保证答案更准。[开发验证](../../benchmarks/evaluation-tiers.md#按单位预算得分选材)已观察到答题退化，建议仅用于研究对照。

### 用首轮选择补查关联证据

如果直接命中和第一轮关联片段给出了中间对象，但尚缺下一条依据，可以在 `linked.passages` 上绑定 `feedback_filter`。默认不启用。它只在本次传给该插件的原文内补查，不访问其他目录、来源或索引。

以下示例用宿主策略确认包含 Nimbus 的两条依据。查询 Atlas 先得到 Atlas 与 Nimbus 的关系，沿 Nimbus 找到 Vega。反馈步骤再从 Vega 找到部署区域，止于这一轮。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, TextSpan, builtin_registry
from best_memory.ports import PassageFilter
from best_memory.runtime import EmptyConfig

class ConfirmLinks(PassageFilter):
    """保留涉及指定服务的完整原文区间。"""

    async def select(self, query, passages):
        confirmed = {}
        for ref, chunks in passages.items():
            hits = tuple(TextSpan(p.start_char, p.end_char) for p in chunks if "Nimbus" in p.text)
            if hits:
                confirmed[ref] = hits
        return confirmed

async def demo():
    registry = builtin_registry()
    registry.add("host.confirm", "passage_filter", EmptyConfig, lambda cfg: ConfirmLinks())
    config = {"bindings": {
        "confirm": {"plugin_id": "host.confirm"},
        "linked": {"plugin_id": "linked.passages",
                   "options": {"anchors": 1, "links": 2, "hops": 1},
                   "dependencies": {"feedback_filter": "confirm"}},
        "recall": {"dependencies": {"passage_filters": ["linked"]}},
    }}
    space = SpaceRef("org", "project")
    spaces = frozenset({space})
    access = AccessContext("org", "reader", spaces, spaces)
    source = Source(SourceRef(space, "inline", "services", "1"), {}, "ops", None,
                    "Atlas uses Nimbus.\nNimbus runs on Vega.\nVega serves Europe.\nEurope has multiple regions.")
    async with BestMemory(config, registry, environ={}) as app:
        await app.engine.observe(access, space, [source])
        hit, = await app.engine.recall(access.narrow([space]), "Atlas", 500)
        print([source.text[s.start_char:s.end_char] for s in hit.spans])

asyncio.run(demo())
```

输出为 `['Atlas uses Nimbus.', 'Nimbus runs on Vega.', 'Vega serves Europe.']`。也可直接构造 `LinkedPassageFilter(LinkedPassageConfig(anchors=1, links=2), feedback_filter=ConfirmLinks())`，两个内置类都在 `best_memory.plugins.retrieval.passages`。

| 接入位置 | 选择器看到的内容 | 选择的作用 |
| --- | --- | --- |
| `anchor_filter` | 直接命中 | 控制第一轮沿哪些命中展开，仍保留全部直接命中 |
| `feedback_filter` | 直接命中和首轮扩展结果 | 用确认的区间重新选材，向本插件收到的原文补查一轮 |
| 后续 `passage_filters` | 补查完成的候选池 | 继续收窄，决定哪些区间可供最后交付 |

- 首轮按 `hops` 和 `links` 扩展。反馈选择器返回 `None` 时保留首轮候选，返回 `{}` 时整批选空。没有直接命中时插件沿用输入。`links=0` 时不调用两种嵌套选择器。
- 反馈选择器必须返回本轮提供的完整区间和版本。每个去重后的起点权重相同。补查至多再选 `links` 个片段，含起点的总数仍不超过 `anchors + links`。未被确认为起点的句子仍可能作为相关依据再次出现。需要强制排除的内容应在外层按范围或最终过滤策略处理。
- 可把 `feedback_filter` 指向已有的 `model.passages` 或其 `session.passages` 包装，并将同一选择器作为 `passage_filters` 的下一项。两轮分开编号，后一轮选择仍受模型输入预算限制。包含临时或禁止模型筛选的来源时，按嵌套选择器的 `uses_model` 跳过模型步骤。请根据实际调用次数和[配对复测](../../benchmarks/memoryagentbench-link-expansion-dev-report.md#首轮共享的反馈补查实测)评估是否启用。

### 按标题找示例并按层限制交付

当一条记忆的标题是原始请求、正文是操作示例时，按请求匹配可以避免大量相同的工具名和参数干扰排序。将示例和技能分别接到两个 `lexical.bm25` 实例。应用决定哪些经历可以派生为示例。已有执行反馈时可以[从成功经历提取操作示例](formation.md#从成功经历提取操作示例)。下面假定两次导出已经成功，来源允许派生。

```python
import asyncio
from best_memory import AccessContext, BestMemory, MemoryRecord, MemoryRef, Revision, Source, SourceRef, SpaceRef

async def examples():
    config = {"bindings": {
        "examples": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
                     "options": {"layers": ["example"], "include_sources": False,
                                 "memory_title_only": True}},
        "skills": {"plugin_id": "lexical.bm25", "dependencies": {"store": "store"},
                   "options": {"layers": ["skill"], "include_sources": False}},
        "compose": {"plugin_id": "budget.compose", "options": {"layer_limits": {"example": 1}}},
        "recall": {"dependencies": {"retrievers": ["skills", "examples"], "composer": "compose"}},
    }}
    space = SpaceRef("demo", "reports")
    spaces = frozenset({space})
    access = AccessContext("demo", "editor", spaces, spaces)
    async with BestMemory(config, environ={}) as app:
        for key, layer, title, body in [
            ("pdf", "example", "export report", "print PDF"),
            ("csv", "example", "export weekly report data", "download CSV"),
            ("guide", "skill", "export", "check the report period"),
        ]:
            source = Source(SourceRef(space, "inline", key, "1"), {}, "operator", None, title + " " + body)
            await app.engine.observe(access, space, [source])
            record = MemoryRecord(MemoryRef(space, key, 1), layer, title, "team", "operator", None,
                                  body, sources=(source.ref,))
            await app.engine.publish(access, Revision(record, 0, key))
        hits = await app.engine.recall(access, "export report", 500)
        print({hit.layer: hit.text for hit in hits})

asyncio.run(examples())
```

输出包含 `skill` 的 `check the report period` 和 `example` 的 `print PDF`。直接组装可用 `LexicalRetriever(store, layers=("example",), include_sources=False, memory_title_only=True)` 和 `BudgetComposer(CompositionConfig(layer_limits={"example": 1}))`，后两类在 `best_memory.plugins.retrieval.composition`。

- `memory_title_only` 默认关闭。开启后，记忆的词频与文档长度只按标题计算，匹配阶段无需读取外置正文。来源没有此标题语义。要排除原始来源，请另设 `include_sources=False`。交付仍回读实际正文，检查授权、引用版本、撤回与使用限制。
- `layer_limits` 默认空映射。非负整数限制本次实际选入的条数，0 禁止该层入选。未配置的层和原始来源仍受整体条数与字符上限约束。放不下的正文不会扣减分层名额，延后考虑的同源条目共享该层名额。后续交付筛选仍可删除已经选中的证据。
- `source_limit` 可为 `budget.compose` 或 `evidence_utility.compose` 单独限制直接交付的原始来源条数，省略时沿用整体条数及字符预算。设为 0 可关闭原文证据交付，引用这些来源的技能、事实等派生记忆仍按各自的配额参与选材。来源仍可用于检索、形成、关联和按引用回读。使用 TOML 时，在对应组装器的 `[bindings.<name>.options]` 中设置，例如 `source_limit = 12`。
- `source_speaker_budget_percent` 按来源发言者占用的正文字符分配独立上限，格式开销继续记入总预算。默认空映射。配置 `source_speaker_budget_percent = { assistant = 50 }` 时，标为 `assistant` 的原始来源正文至多使用本次字符预算的 50%。超过该发言者剩余预算的候选会跳过，记录 `source_speaker_budget`，其中剩余量和成本均指正文字符。其他发言者和派生证据依原规则竞争总预算。使用来源中的实际发言者值，宿主可配置任意角色或发言者。
- 这是交付策略。需要限制谁能看到某个项目时，宿主应先构造有效的 `read_spaces`，按需用 `allowed_refs` 进一步收窄。不要把层名额当作访问控制。

### 优先交付同源证据的一种表示

如果同一次执行的行动记录和成功示例保留了相同的动作，应用可以声明这两层可以互相替代。用 `representation.compose` 包装现有组装器，按 `layers` 中的顺序选择优先层。只有同空间、完整原始来源版本集合相同并且已经入选的两种派生表示才会相互替代。例如将行动记录排在成功示例前，保留记录中的可见执行结果。

```toml
[bindings.execution_representation]
plugin_id = "representation.compose"
options = { layers = ["action_trace", "example"] }
dependencies = { delegate = "composer" }

[bindings.recall.dependencies]
composer = "execution_representation"
```

`composer` 是原来绑定的组装器。原始来源、已裁剪的证据、未声明的证据层和原子交付组继续沿用委托的结果。保留项沿用原次序，省下的预算不补入新候选。SDK 按变化后的序号复核预算。Python 宿主也可从 `best_memory.plugins.retrieval.composition` 导入 `PreferredRepresentationComposer` 与 `PreferredRepresentationConfig`，传入配置与现有组装器。只在应用能确认两层为可替代的表示时启用。

### 用成功示例替换同源原文

在已有成功示例形成和检索的配置上，可以让一个成功示例替换它直接引用的已选原文。[可直接加载的 TOML](../../examples/advanced_action_example_replacement.toml) 启用紧凑示例，并让委托组装先选择原有证据。

```toml
[bindings.action_examples.options]
compact_request = true

[bindings.composer.options]
layer_limits = { example = 0 }

[bindings.example_delivery]
plugin_id = "action.example.replace_sources"
dependencies = { delegate = "composer" }

[bindings.recall.dependencies]
composer = "example_delivery"
```

`action_examples` 是从有真实结果的行动轨迹形成示例的绑定。紧凑正文用宿主已提交的原文目标作为 `request`，保留已观察到的动作及任务成功标记，完整任务请求仍可通过父轨迹回读。宿主可在执行完成时传入 `task_intent`。

若以 Advanced 为起点，将上面的覆盖保存为 `memory.toml`，再传入应用自己的向量和生成模型。这里先将 TOML 应用到可选预设，再把整套结果作为构造配置交给 SDK。

```python
from dataclasses import asdict
from pathlib import Path
import tomllib

from best_memory import BestMemory, advanced_config, builtin_registry
from best_memory.config import merge_engine_config
from best_memory.runtime import EmptyConfig


def build_memory(embedding, model):
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda _: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda _: model)
    base = advanced_config(execution_examples=1)
    with Path("memory.toml").open("rb") as stream:
        config = merge_engine_config(asdict(base), tomllib.load(stream))
    return BestMemory(config, registry)
```

使用 `async with build_memory(embedding, model) as app` 进入生命周期。[执行完成和任务目标示例](formation.md#没有任务结果时记录行动)。

委托组装已交付成功示例时沿用其结果。否则，新组装器按候选排名选择第一份能放进同源预算的完整成功示例，在第一条被替换原文的位置交付。仅替换出处集合中精确同版本的独立全文，保留其他来源、区间、请求级来源、已有交付组和相对顺序。会按变化后的序号计入格式开销，整批成本以委托结果和本次预算中较小者为限。替换追踪使用 `example_replaced_source`，最终引用随常规召回做权限、版本和撤回复核。Python 宿主可直接构造 `ActionExampleComposer(delegate, replace_sources=True)`，该类位于 `best_memory.plugins.experience.composition`。上述配置在 Python SDK 和 HTTP 中使用同一装配。

### 用成功示例替换其已选父轨迹

启用成功示例形成、召回后，可让示例和父轨迹共享原来的交付位置。以下配置委托预算组装，并由外层组装器处理同版本替换。SDK 和 HTTP 使用同一配置。

```toml
[bindings.composer.options]
layer_limits = { example = 0 }

[bindings.trace_form]
plugin_id = "action.example.replace_trace"
dependencies = { delegate = "composer", store = "store" }

[bindings.recall.dependencies]
composer = "trace_form"
```

委托已经交付示例时直接使用其交付。外层按候选排名选择第一个具有精确父轨迹的合格示例，只替换已选中的完整、独立父轨迹。其他证据、原始来源和组内顺序照常交付。新结果在请求预算和委托结果原有花费之内，权限、版本和撤回继续经过召回最终复核。追踪分别记录 `example_replaced_trace`、`example_parent_unavailable` 和 `character_budget`。Python 可直接实例化 `ActionExampleTraceComposer(delegate, store)`。该策略按需启用。

如果应用需要保留工具返回、初始状态等原始观察，将上面的 `plugin_id` 改为 `action.example.keep_sources`。组装器在首条已选同源原文之前插入一个示例，保留所有已选原文和相对顺序。额外示例必须同时满足本次剩余的字符预算与条数限制，否则返回委托结果。Python 可用 `ActionExampleComposer(delegate, replace_sources=False)`。

开启组装追踪后，示例插入使用与委托组装不同的 `attempt`。`example_source_unavailable` 表示仅在本轮已选证据里找不到同版本的可用完整原文。`item_limit` 表示保留原文时已经没有额外条数。`character_budget` 记录按新位置计算的示例成本，以及计入其余证据后可留给该示例的字符数。通过委托直接交付示例时，宿主沿用委托的追踪结果。SDK `RecallTrace(composition=True)` 和 HTTP `include_composition=true` 提供同一套脱敏判断。

### 把交付格式计入证据预算

宿主决定最终序列化格式。传入 `overhead(item, index)` 返回这条证据在当前位置额外占用的字符数，序号从 0 开始。标题、分隔符和整批前后缀各计一次，正文由核心计入。返回值必须为非负整数。下面的 `budget` 仅包含注入部分，宿主需要另外预留用户问题与模型输出的空间。

```python
async def build_context(engine, scope, query, budget):
    prefix, suffix = "Memories:\n\n", "\n\n"

    def overhead(item, index):
        return len(prefix) + len(suffix) if index == 0 else 1

    items = await engine.recall(scope, query, budget, limit=30, overhead=overhead)
    if not items:
        return ""
    return prefix + "\n".join(item.text for item in items) + suffix
```

按插件给出的顺序拼接。再次按标识或内容摘要排序会打乱技能的相关性次序，也可能改变位置相关的费用。要按时间交付对话，可以绑定 `session.compose`。实现自己的 `EvidenceComposer.compose(request, ranked)` 时使用 `request.cost(item, index)` 计算总成本，保留能放下的后续候选。核心会在最终复核后按实际位置再次检查预算。默认 InMemory 与持久后端共用这套接口。

#### 标注基准版本和历史变体

宿主可以从当前工单或版本目录取得每份产物的角色，例如当前变更请求使用的原始方案，以及此前其他用户生成的变体。按精确的 `SourceRef`（含空间、连接、来源和版本）传入由宿主维护的角色映射。角色由可信业务元数据决定，模型只会看到已获准交付的证据及其角色。选材与最终渲染共用同一份标注成本。

```python
async def build_artifact_context(engine, scope, query, budget, roles):
    labels = {
        "baseline": "Authoritative baseline\n",
        "variant": "Historical variant\n",
    }
    prefixes = {ref: labels[role] for ref, role in roles.items()}
    items = await engine.recall(
        scope, query, budget,
        overhead=lambda item, index: len(prefixes.get(item.ref, "")) + int(index > 0),
    )
    return "\n".join(prefixes.get(item.ref, "") + item.text for item in items)
```

标签放在渲染内容中，引用、原文区间和存储正文继续由 SDK 维护。标签占用预算，紧预算下可能导致候选减少。需要限定本次请求能读哪些版本时，同时使用宿主计算的 `ReadScope` 和 `allowed_refs`。

### 保留直接相邻的获准消息

当一句回复依赖前一个问题时，宿主可以为 `session.passages` 配置 `context="neighbors"`，默认关闭。先执行[自定义片段筛选](#自定义片段筛选)中的注册代码，再把下面配置传给 `BestMemory`。初始化和写入可复用[交付筛选示例](#组装后再筛选证据)。

```python
config = {"bindings": {
    "pick": {"plugin_id": "app.exact"},
    "dialogue": {
        "plugin_id": "session.passages",
        "options": {"context": "neighbors"},
        "dependencies": {"store": "store", "delegate": "pick"},
    },
    "recall": {"dependencies": {"delivery_filters": ["dialogue"]}},
}}
app = BestMemory(config, registry, environ={})
```

也可直接构造 `SessionOrderedFilter(engine.store, ExactPassage(), context="neighbors")`。内层筛选器在这个组合里负责选锚点。需要强制排除某些片段时，先用独立的前置筛选器移除它们。

- 只在本轮输入内检查同空间、同连接、同会话的来源。锚点位置为 8 时，仅保留其中序号为 7 或 9 的消息，不向外再走一步。缺少定位信息时只按内层选择处理。
- 邻近消息仅带入本轮获准的原文区间。两个相邻的锚点各自保留所选区间，不能互相恢复被裁剪的正文。选中集合为空时依然返回空，内层放弃选择时沿用整批。
- 用在 `delivery_filters` 时不重新检索，不增加模型请求。对应的来源如果已被预算或目录条件排除，就无法补回。交付前仍按原序复核版本、使用限制、范围和序列化费用。

### 保留本次输入里的同会话消息

`session.passages` 的 `options.context` 和直接构造时的 `context` 使用同一个选项。旧的 `include_neighbors=True` 请改为 `context="neighbors"`，旧的 False 直接删去。

| context | 内层选中一条来源后，额外带回哪些消息 |
| --- | --- |
| `none`（默认） | 不带回。只调整交给内层筛选器的顺序 |
| `neighbors` | 仅带回序号相差 1 的消息 |
| `session` | 带回输入中同空间、同连接、同会话的其他消息，允许序号不连续 |

沿用上一节的 `registry` 和 `config`，在构造实例前切换策略。宿主可将 `pick` 换成自己的 `PassageFilter`。

```python
config["bindings"]["dialogue"]["options"] = {"context": "session"}
app = BestMemory(config, registry, environ={})
```

例如一次请求只能读取项目 A，输入包含会话 S 的第 2、3、8 条消息，内层只选中第 3 条中的一句。选 `neighbors` 会额外带回第 2 条，选 `session` 会带回第 2、8 条。两者都只保留第 3 条命中的那一句。项目 B 即使使用相同的会话标识，也不会参与。插件不会回到来源拉取缺失的第 4 至 7 条。

来源需在 `locator` 提供字符串或整数 `session` 和整数 `ordinal`。建议把 `ordinal` 设为原始消息顺序，筛掉消息后保留空位。每个会话只在自己占据的位置内按序号排列。缺少定位的来源仍可被直接选中。选择 `session` 通常会增加答题上下文，是否值得由宿主在开发集上衡量。

### 使用限制与模型输入

记录带有生效的 `use_restrictions` 时，核心在选段前筛选完整候选。结构化来源时间范围由核心执行。自然语言限制交给 `EligibilityPolicy.filter`，有自然语言限制但未绑定策略时停止交付。直接读取、目录批量检查、动态查询、上下文注入和普通召回共用这条规则。模型插件与[后续模型重排](#模型重排与受限来源)有不同的失败处理，不能跳过限制直接放行。

以下示例由宿主传入已获准的 `best_memory.ports.Model` 实例。通过具名依赖绑定判定模型。要在本地执行可确定的规则，可实现 `EligibilityPolicy` 并将其注册为 `eligibility`，在 `filter` 中只返回满足全部生效限制的原始候选子集。

```python
from dataclasses import replace
from best_memory import BestMemory, builtin_registry, default_config
from best_memory.runtime import EmptyConfig, PluginBinding

def with_eligibility(model):
    registry = builtin_registry()
    registry.add("host.approved", "model", EmptyConfig, lambda cfg: model)
    base = default_config()
    config = replace(base, eligibility="check", bindings=(
        *base.bindings,
        PluginBinding("review_model", "host.approved"),
        PluginBinding("check", "model.eligibility", dependencies={"model": "review_model"}),
    ))
    return BestMemory(config, registry, environ={})
```

第三方判定器若调用模型，必须在类上声明 `uses_model = True`。默认值 `False` 用于可信的进程内规则。包装插件需传递下游的声明。宿主仍负责审查第三方插件、模型服务与日志。

`model.eligibility` 默认逐批判定，每批至多 16 条候选。可通过 `options.batch_size` 调整单批候选数，通过 `options.max_parallel_batches` 调整同一请求内同时送审的批数。Python 可直接构造 `ModelEligibilityPolicy(model, batch_size=32, max_parallel_batches=2)`。调大单批条数时，按候选完整正文和生效限制核对模型的上下文容量，并复测实际判定差异。所有批次使用相同的限制集合，按输入批次顺序合并。任一批次失败会终止本次判定，核心仍在最终交付前复查限制是否发生变化。并发上限以单次请求计，宿主可以用模型客户端为多请求共用的服务设置总上限。

并发数大于一时，可设置 `options.rolling_batches = true`，或构造 `ModelEligibilityPolicy(model, max_parallel_batches=2, rolling_batches=True)`。一批完成即补位，最快完成的批次先释放槽位，最终仍按原输入顺序合并。任一批次出现错误后停止发新批次，并取消仍在进行的判定。整组复核或最终交付继续等待全部批次成功。默认 `false`，按整波完成再发下一波。

可在上例的 `check` 绑定设置 `options={"permission_only": True}`，对应 TOML 的 `[bindings.check.options]` 下填写 `permission_only = true`。直接装配时可构造 `ModelEligibilityPolicy(model, permission_only=True)`。此选项要求判定模型逐一匹配限制涉及的主体、事实、用途和条件，并把相关性选择交给后续召回阶段。判定使用同一批完整候选和全部生效限制；一条候选同时含允许和受限内容时按整条排除。访问授权、来源约束、版本复核和模型响应验证由原有流程执行。默认值为 `false`。采用自有模型时，应先按业务中明确标注的允许和禁止场景复验。

可设置 `decision_format = "compact_indices"`，或构造 `ModelEligibilityPolicy(model, decision_format="compact_indices")`，让模型将明确允许的候选编号写为逗号分隔的十进制字符串。空字符串表示该批没有可用候选。重复、越界及不合规的编号会终止本次判定。候选输入仍包含完整正文和全部生效限制，默认输出仍为整数数组 `indices`。部署前用实际模型复验用途、主体和间接披露的允许与拒绝判定，并测量在线等待。

使用限制明确依赖来源记录的日期时，可以设置 `include_source_time = true`，或构造 `ModelEligibilityPolicy(model, include_source_time=True)`。逐批判定会附上有时间的原始来源版本的 `occurred_at`，并说明字段指来源记录的时间。缺失时间的来源及派生记忆按现有正文判断。宿主应从可信来源传入带时区的记录时间。这个选项默认关闭，整组复核继续按其原有输入工作。

### 宿主声明可执行的来源时间范围

受信的宿主已有明确政策时，可以把 `SourceTimeWindow` 作为一条使用限制发布。它作用于该限制记录所在空间及指定连接，本例包含 9 月 30 日零点，排除 10 月 7 日零点。端点均需带时区，可以仅指定起点或终点。已有多条适用范围时按交集执行。限制本身的生效、更新与撤回仍走记忆版本契约。

```python
from datetime import UTC, datetime

from best_memory import MemoryRecord, MemoryRef, Revision, SourceTimeWindow

rule = MemoryRecord(
    ref=MemoryRef(space, "incident-use-window", 1),
    layer="episode",
    title="事故记录共享时间范围",
    subject="事故记录",
    speaker="policy-owner",
    occurred_at=None,
    content="项目负责人确认本期共享时间范围。",
    sources=(approved_policy_source.ref,),
    use_restrictions=(
        SourceTimeWindow(
            "incident-log",
            start=datetime(2026, 9, 30, tzinfo=UTC),
            stop=datetime(2026, 10, 7, tzinfo=UTC),
        ),
    ),
)
await memory.engine.publish(access, Revision(rule, 0, "incident-use-window-v1"))
```

原始来源按精确版本的记录时间校验。匹配空间和连接的原始来源缺少时间或尚未登记时，相关证据被排除。派生记忆及其展开路径继承全部匹配来源的限制。核心在检索、精确读取及供目录使用的批量可见性检查中都执行这项筛选。规则变化后，旧快照上的结果会在最终交付前被丢弃。

只有结构化范围时，无需配置模型。若同时存有自然语言限制，结构化范围先筛候选，余下正文仍由原有使用限制策略复核。来源时间和限制版本只使用宿主写入的记录，HTTP 请求自行声明的时间或属性无法改写它们。用于诊断的 `eligibility.source_time` 计时和 `eligibility_source_time_excluded` 计数显示实际执行次数与排除数。

有些使用限制只在组合多条证据后触发。可在同一绑定中设置 `joint_review_max_chars = 24000`，或构造 `ModelEligibilityPolicy(model, joint_review_max_chars=24_000)`。逐批判定结束后，用一次模型请求复核全部获批候选及全部生效限制，判断能否同时交付。模型拒绝时整组丢弃。系统指引与 JSON 输入超过字符上限时整组丢弃，并跳过该次额外模型调用。协议错误会终止读取。此步发生在常规召回排序和组装前，因此被拒组中可能含本可单独交付的证据。默认值 `0` 关闭整组复核。复核范围是本次判定收到的候选组。若宿主合并多个请求或多个独立判定组，应按最终合并内容执行自身的使用规则。

1. 有限制需要模型判定时，临时证据和来源不允许保留正文、派生或索引的候选不发送，也不交付。普通候选可以继续接受判定。没有合格候选时不调用模型。
2. `UseRestriction.model_eligible` 是必填布尔字段。引擎根据该限制所有直接和间接来源计算它。任一生效限制本身不能传给模型时，本批不调用模型且返回空结果。即使限制记录不在 `allowed_refs` 中也不能忽略它。自定义本地规则仍需执行全部限制。
3. 没有生效限制时，此插件不参与。请求内动态证据仍可根据连接策略交给宿主，宿主决定最终回答服务可见的范围。

### 模型重排与受限来源

宿主在可信入口先生成 `ReadScope`。官方 `recall.pipeline` 对片段筛选、区间选择和重排使用相同的来源条件。仅本次请求有效的消息，以及依赖不允许持久化正文、派生或索引的来源的候选，都不能送到这些模型插件。规划器只收到允许规划的节点及节点间的边。

| 环节 | 受限批次的默认行为 | RecallTrace 中的计数 |
| --- | --- | --- |
| 模型片段筛选 | 沿用该步输入 | `model_filter_skipped` |
| 模型区间选择 | 用 `CoverageSpanSelector` 在已有区间中按预算选段 | `model_selector_skipped` |
| 模型重排 | 允许未排序项时沿用融合排名，否则返回空结果 | `model_ranker_skipped` |

自定义 `Ranker`、`SpanSelector`、`PassageFilter` 调用模型时须声明 `uses_model = True`。包装插件需继承下游的声明。`Ranker.include_unranked` 默认关闭，内置 `CrossEncoderRanker` 允许保留初排，`ModelEvidenceRanker` 由构造参数决定。严格重排提前返回空时不再调用选段或组装插件。策略只对当前请求生效。普通查询改写和查询向量化仍可能接收用户输入。

### 只重排混合来源中允许送模型的证据

在同时召回本地数据和禁止落库的飞书消息时，可以在 `recall.pipeline` 开启 `rerank_eligible_subset`。模型重排器只收到满足来源条件的候选。受限项在重排阶段保留其初排位置，可重排项在余下的位置内重新排序。模型省略的合格项按初排补在可重排项的末尾。最终预算和来源回读仍决定实际交付。

```python
from best_memory import BestMemory, builtin_registry
from best_memory.runtime import EmptyConfig

def with_mixed_source_ranking(model):
    registry = builtin_registry()
    registry.add("host.rank-model", "model", EmptyConfig, lambda cfg: model)
    return BestMemory({"bindings": {
        "rank-model": {"plugin_id": "host.rank-model"},
        "ranker": {
            "plugin_id": "model.rank",
            "options": {"include_unranked": True},
            "dependencies": {"model": "rank-model"},
        },
        "recall": {"options": {"rerank_eligible_subset": True}},
    }}, registry)
```

把这组绑定合并到已配置动态来源的实例，通过 `engine.recall(..., source_queries=...)` 发起混合召回。直接构造召回插件时可传 `RecallPipeline(..., rerank_eligible_subset=True)`。该选项默认关闭，仅在模型重排器声明 `include_unranked=True` 且同时存在合格和受限候选时启用局部重排。`model_ranker_protected` 记录该阶段保留在本地的候选数。全部候选均受限时使用初排，严格重排继续对受限批次返回空结果。模型筛选与模型区间选择仍使用上表规则。

在 14 服务器用 `19c827e` 和冻结的 BGE 交叉编码器检查了两条本地资料和一条模拟临时消息。查询要求找到恢复账单服务前的数据库回滚步骤。关闭选项时，值班联系资料位于首条，正确的数据库迁移回滚资料排第三。开启后 BGE 只收到两条本地资料，回滚资料升到第一，临时消息仍排第二。另在 SDK 测试中模拟重排期间撤权，最终交付移除对应临时消息。该检查验证的是来源隔离及排序，使用合成资料。

复核原件在 14 的 `$HOME/best-memory-eval/receipts/mixed-source-ranking-NHrB1ImM`。`live-rerank-probe.py` 与 `live-rerank-probe.json` 的 SHA-256 分别为 `f522d1294e4534f4181e13f717a9e1ea7b6eaf9f70dc1a51ed0c3706d0efa9db` 和 `ad5b5574c18f8accbdc99f7ee3007ce027f50d9cd602b2cb11fe876f1df09b7f`。可以为复跑传入新的回执路径。

```bash
B="$HOME/best-memory-eval"
D="$B/receipts/mixed-source-ranking-NHrB1ImM"
cd "$D/checkout"
export PYTHONPATH=src:benchmarks:tests PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
OUT=$(mktemp -d "$B/receipts/mixed-source-repeat-XXXXXXXX")
"$B/omni-venv/bin/python" -P "$D/live-rerank-probe.py" "$B" "$OUT/probe.json"
cmp "$OUT/probe.json" "$D/live-rerank-probe.json"
```

全自定义 `RecallStrategy` 在对模型提供正文前应调用 `session.model_eligible(item)`，并沿用核心的范围、来源及最终复核。插件运行在宿主进程内，宿主还要管理模型服务、外部检索和日志的数据边界。

### 用相邻词组匹配关联证据

默认 `linked.passages` 将词拆开统计。遇到由相同词组成的地名、人名、线路或产品名时，可将 `bigram.features` 绑定到它的 `features` 依赖。查询和每个原文片段都同时保留单词与有序相邻词对。以 `oak elm` 为例，`elm oak` 能命中两个单词，但不能命中相同的词对。中文使用相邻汉字，空格和制表符允许连接，标点和换行会中断。词对不会跨来源或原文区间。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def routes():
    space = SpaceRef("demo", "routes")
    spaces = frozenset({space})
    access = AccessContext("demo", "reader", spaces, spaces)
    source = Source(SourceRef(space, "inline", "plan", "v1"), {}, "user", None,
                    "route oak elm\nelm oak north\noak elm south")
    config = {"bindings": {
        "pairs": {"plugin_id": "bigram.features"},
        "links": {"plugin_id": "linked.passages", "options": {"anchors": 1, "links": 1},
                  "dependencies": {"features": "pairs"}},
        "recall": {"dependencies": {"passage_filters": ["links"]}},
    }}
    async with BestMemory(config, environ={}) as app:
        await app.engine.observe(access, space, [source])
        hit, = await app.engine.recall(access, "route", 500)
        print([source.text[s.start_char:s.end_char] for s in hit.spans])

asyncio.run(routes())
```

输出为 `['route oak elm', 'oak elm south']`。词对参与直接命中和关联传播的频率统计，原始文本、坐标、筛选名额和交付预算均不变。候选有可能改变。启用前请在自身数据上核对多词实体的漏召回与单词查询的正确率。删除依赖或改用 `terms.features` 可恢复独立词项。

`linked.passages` 可设置 `short_passage_chars = 32` 和 `short_context_max_chars = 256`。首项大于零时，将不超过该长度的片段与紧随其后的单个句子合成一个候选，在词面统计、关联扩展和后续打分前生效。两段必须来自同一个获准区间，合并后超限时各自保持原边界。派生结果仍引用原始版本和连续坐标。默认关闭。简短值、引语和操作回执较多的来源，可用同题消融确认是否适合该设置。

自定义特征时继承 `best_memory.plugins.retrieval.passages.PassageFeatures`。例如宿主可以将已知别名并入同一个词项。下面的实现只使用本次传入的字符串，不写入跨请求状态。

```python
from best_memory import builtin_registry
from best_memory.plugins.retrieval.passages import PassageFeatures, TermFeatures
from best_memory.runtime import EmptyConfig

class RouteFeatures(PassageFeatures):
    """宿主维护的站名别名只用于匹配。"""

    def extract(self, text: str) -> set[str]:
        words = TermFeatures().extract(text)
        if "central" in words:
            words.add("downtown")
        return words

registry = builtin_registry()
registry.add("host.routes", "passage_features", EmptyConfig, lambda cfg: RouteFeatures())
```

把上例 `pairs` 的 `plugin_id` 改成 `host.routes`，构造时传入 `BestMemory(config, registry, environ={})`。也可直接调用 `LinkedPassageFilter(LinkedPassageConfig(), features=RouteFeatures())`。使用 `support.passages` 做补充时，可以将其 `features` 也指向同一绑定。特征提取器是同步的进程内计算，不能自行从其他空间补充正文。

### 交付正文时去掉固定附录

如果宿主把主文与工具轨迹、诊断记录或归档附件写在同一个文本里，旧轨迹可能再次包含整份模型输入。可用可选插件 `before.section` 从交付结果中排除附录。插件只返回同一版本内的原文区间。写入、索引与按引用回读仍针对完整原文，默认不启用。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

async def run():
    space = SpaceRef("demo", "work")
    grants = frozenset({space})
    scope = AccessContext("demo", "reader", grants, grants)
    row = Source(SourceRef(space, "inline", "r1", "1"), {}, "user", None,
                 "Atlas 已验收。\n## 诊断记录\n上一次执行日志")
    config = {"bindings": {
        "brief": {"plugin_id": "before.section", "options": {"heading": "## 诊断记录"}},
        "recall": {"dependencies": {"delivery_filters": ["brief"]}},
    }}
    async with BestMemory(config, environ={}) as app:
        await app.engine.observe(scope, space, [row])
        hit, = await app.engine.recall(scope, "Atlas", 500)
        assert hit.text == "Atlas 已验收。\n"
        assert (await app.engine.read_evidence(scope, hit.ref)).text == row.text

asyncio.run(run())
```

直接构造可从 `best_memory.plugins.retrieval.passages` 导入 `BeforeSectionFilter` 和 `SectionBoundary`，将 `BeforeSectionFilter(SectionBoundary("## 诊断记录"))` 放进 RecallPipeline 的 delivery_filters。配置中的 heading 是区分大小写的单行字面前缀，含空格，首个匹配行开始的内容不交付。句中出现相同文字不会触发截断。标题位于第一行或截断后正文只剩空白时，跳过这条证据。无标题时保留连续可见的开头部分。

只在交付完整来源或从字符零开始的前缀时使用。插件没有权限越过区间缺口，孤立的中后段不会保留。交付发生在排序和字符预算分配之后，节省的字符不会自动补回其他候选。若有多个过滤器，按配置顺序执行。应用必须能区分正文和附录，正文允许出现同名标题时应改用结构化字段和自定义 PassageFilter。这个插件只控制展示，不负责敏感信息隔离，禁止保留的内容仍须在来源策略和写入入口处理。

### 在分节归档中交付相关章节

将多段记录按原格式保存在同一个来源时，可用 `relevant.section` 交付其中一段相关原文。宿主提供每节起始行的字面前缀。插件在该来源全文可见且至少有两个起始行时比较各节。当前候选中较少出现的查询词权重更高，同分取原文靠前的一节。文首的可见正文也参与比较。无匹配时沿用收到的证据区间。

原文以空行分段时，可设 `boundary = "paragraph"`，省略 `heading`。空白行可包含空格或制表符。Python 和 TypeScript 均可设 `scoring = "bm25"`，以节内词频和章节长度计算分数。默认按查询词是否出现及其稀有度计分。

```python
config = {"bindings": {
    "archive_section": {
        "plugin_id": "relevant.section",
        "options": {"heading": "Entry ["},
    },
    "recall": {"dependencies": {"passage_filters": ["archive_section"]}},
}}
memory = BestMemory(config)
```

`passage_filters` 在预算分配前选节，章节变短后可以纳入更多来源。在 `options` 设置 `"max_sections": 2` 可让单份来源提供最多两节，每节均须命中查询词。默认区间选择器先分配各来源的首个可用章节，再用余量选择其他章节。输出按原文位置呈现，保留来源版本和精确字符区间。按引用读取仍返回该版本的完整来源。

若应用需要先固定来源和顺序，可改绑 `delivery_filters`。此时按原来源分配预算，然后在其已获准的区间内选节，选节后省出的预算留在本次已确定的交付集合中。

混合多个连接时，在 `options` 加上 `"connection_ids": ["archive"]`，仅处理该来源连接的原始正文。省略该选项会检查本次可读取的所有证据，传空列表会跳过章节选择。多个归档格式可以分别绑定各自的连接与标题。读取权限仍由请求范围和宿主策略决定。

可同时给召回配置 `overflow.excerpt`。章节过滤器原样放行的完整来源仍能在全文超出预算时提供摘录，已经选中的章节仍按它的原文区间交付。

需要同时处理有章节的归档和普通文档时，将 `source_fallback.passages` 绑定为一个筛选阶段。它先运行 `primary`，保留该插件实际收窄的原文区间。仍保有原区间或未被主筛选选中的候选交给 `fallback`。例如让 `relevant.section` 保留完整章节，让已配置的 `long_source.passages` 筛选其余长文。

```toml
[bindings.section_or_passage]
plugin_id = "source_fallback.passages"

[bindings.section_or_passage.dependencies]
primary = "archive_section"
fallback = "long_document_passages"

[bindings.recall.dependencies]
composition_filters = ["section_or_passage"]
```

这里的两个依赖都接收本次请求可见的原文区间。主筛选已选出部分原文的来源只交付所选区间，其他来源由后备筛选决定是否收窄或交付。最终仍按现有排序、预算和来源版本校验组装。

### 按宿主格式限制交付大小

引擎的 `budget` 按字符计量。若模型按 token 限制输入，或消息通道按 UTF-8 字节限长，可叠加 `measured.compose`。宿主实现 `EvidenceMeter`，为单条证据预估费用，并按最终展示顺序核算整批费用。使用本地确定性计量，避免将受限正文交给外部服务。内置的 `budget.compose` 先分配字符和条数，两个上限同时生效。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, builtin_registry
from best_memory.plugins.retrieval.composition import EvidenceMeter, MeasuredComposer
from best_memory.runtime import EmptyConfig

class Utf8Meter(EvidenceMeter):
    """宿主按 UTF-8 字节计费，记录之间使用换行分隔。"""

    def item_cost(self, item):
        return len(item.text.encode())

    def total_cost(self, items):
        return len("\n".join(item.text for item in items).encode())

async def run():
    registry = builtin_registry()
    registry.add("app.utf8", "meter", EmptyConfig, lambda cfg: Utf8Meter())
    config = {"bindings": {
        "base": {"plugin_id": "budget.compose"},
        "bytes": {"plugin_id": "app.utf8"},
        "wire": {"plugin_id": "measured.compose", "options": {"max_units": 24},
                 "dependencies": {"delegate": "base", "meter": "bytes"}},
        "recall": {"dependencies": {"composer": "wire"}},
    }}
    space = SpaceRef("org", "A")
    spaces = frozenset({space})
    grants = AccessContext("org", "user", spaces, spaces)
    async with BestMemory(config, registry, environ={}) as app:
        rows = [Source(SourceRef(space, "inline", str(i), "1"), {}, "user", None, text)
                for i, text in enumerate(("Atlas 周报", "Atlas 月报"))]
        await app.engine.observe(grants, space, rows)
        hits = await app.engine.recall(grants.narrow(spaces), "Atlas", 1000)
        wire = app.runtime.get("wire", MeasuredComposer)
        if not wire.fits(hits):
            raise ValueError("Final context exceeds transport budget")
        return "\n".join(item.text for item in hits)

print(asyncio.run(run()))
```

两个标题各 12 字节，加换行后为 25 字节，因此本例只交付一条。直接构造时，从同一模块导入 `MeasuredBudget` 和 `BudgetComposer`，使用 `MeasuredComposer(MeasuredBudget(24), BudgetComposer(), Utf8Meter())`。接入模型时，在两个方法中使用对应分词器，计入实际模板及分隔符，另行给问题和输出留出预算。计量值必须为非负整数。

组装器按内层顺序分配宿主预算。独立证据按条计费，内层已声明一起交付的证据按组计费。放不下的整组不占额度，后续证据继续参与选材。整批复核仍超限时，依次移除末尾的独立证据或整组。交付筛选器只会看到选中的批次。切片标记、版本撤回或宿主渲染可能改变最终费用，发送前可用 `fits` 复核。若复核失败，应缩小预算重新组装或拒绝本次发送。

### 连续操作间的状态去重

一个操作的输出经常原样出现在下一步的输入中。例如导出完成后收到文件列表，下一步把同一列表送去校验。宿主可把 `transition.overlap` 绑定在 `delivery_filters` 最后。它只对当前已交付的来源切片，保留前一条的输入、操作和状态，以及后一条的输入。未配置时不去重。

```python
import asyncio
from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef

fields = {"input_heading": "输入 ", "action_heading": "操作 ",
          "output_heading": "输出 ", "status_heading": "状态 "}
config = {"bindings": {
    "steps": {"plugin_id": "transition.overlap", "options": fields,
              "dependencies": {"store": "store"}},
    "recall": {"dependencies": {"delivery_filters": ["steps"]}},
}}

async def main():
    space = SpaceRef("demo", "exports")
    spaces = frozenset({space})
    actor = AccessContext("demo", "reader", spaces, spaces)
    bodies = [
        "输入 Atlas\n操作 导出\n输出 a.csv\nb.csv\n状态 已导出",
        "输入 a.csv\nb.csv\n操作 校验 Atlas\n输出 文件齐全\n状态 已完成",
    ]
    rows = [Source(SourceRef(space, "inline", str(i), "1"),
                   {"session": "export-8", "ordinal": i}, "worker", None, body)
            for i, body in enumerate(bodies)]
    async with BestMemory(config, environ={}) as app:
        engine = app.engine
        await engine.observe(actor, space, rows)
        hits = await engine.recall(actor.narrow(spaces), "Atlas", 2000)
        by_ref = {item.ref: item.text for item in hits}
        print(by_ref[rows[0].ref], by_ref[rows[1].ref], sep="\n")

asyncio.run(main())
```

每条记录的四个字段各占一个行首，字段值可跨行。前缀按原样匹配，注意末尾空格。前缀不能为空或互为前缀。字段重复、顺序不对或存在区间缺口时保留已有内容。可直接构造 `best_memory.plugins.retrieval.transitions.TransitionOverlapFilter(TransitionFields(**fields), store)`，两个类在同一模块。

只有同空间、同连接、同会话、序号相差 1 且位置唯一的来源才会比较。上例只省去第一条的文件列表输出，第二条保留原文。若读取时用 `allowed_refs` 只选第一条，则不省略。按引用直读仍保留两份原始记录。该插件不会回读其他操作补齐缺失输入，也不会改变索引。若宿主还有 token 限制，应在 `EvidenceComposer.compose` 中先选好容得下的记录，再运行 `delivery_filters`。交付后单独删掉下一条会丢失唯一的状态副本。可参考 [ArenaTokenMeter](../../benchmarks/memoryarena_backend.py)，它按实际分隔符及展示顺序复核总量。

## 为长来源启用片段筛选

### 在已选长来源中交付查询窗口

只想压缩当前已选证据时，在 `recall.pipeline` 的 `delivery_filters` 绑定 `lexical_window.passages`。该插件在现有排序、选材与条数约束生效后运行。完整长来源在有查询词命中时默认交付一个原文窗口。设置 `max_windows` 后，每份来源可保留多个不重叠的命中窗口，`max_chars` 限制单个窗口宽度。交付以原文顺序排列。派生记忆、已投影的区间以及无命中的来源沿用既有交付。来源集合和次序保持固定，省出的字符留在本次请求里。

```python
from best_memory import BestMemory

memory = BestMemory(config={"bindings": {
    "terms": {"plugin_id": "term.window"},
    "brief": {"plugin_id": "lexical_window.passages", "options": {"max_chars": 800},
              "dependencies": {"locator": "terms"}},
    "recall": {"dependencies": {"delivery_filters": ["brief"]}},
}})
```

`connection_ids` 可将窗口限制在应用指定的来源连接。Python 也可以用 `LexicalWindowFilter(LexicalWindowConfig(max_chars=800), TermWindowLocator())` 构造实例并传给 `RecallPipeline`。`LexicalWindowFilter` 和配置类位于 `best_memory.plugins.retrieval.passages`，`TermWindowLocator` 位于 `best_memory.plugins.retrieval.localization`。交付结果的 `spans` 使用源版本的原文坐标，按引用仍可读取完整正文。

### 保留已交付事实所引用的原文

同批结果已经选中派生记忆及其原文时，可在 `recall.pipeline` 的选项设置 `cited_source_context_chars`。值为 `0` 时交付直接引用的原文区间，正整数在每段两侧增加相应的字符数。重复和重叠的引用合并为原文区间，多个位置按照原文次序交付。省略选项时使用既有交付。

对话和长文档可以共用同一配置。`cited_source_min_chars` 为最终收窄设置完整来源的最小字符数。短于该值时保持原有全文，达到该值时按引文计算交付区间。默认值为 `0`，只在启用 `cited_source_context_chars` 时生效。它不改变已经定位的片段或预算选材。

```python
from best_memory import BestMemory

memory = BestMemory(config={
    "bindings": {"recall": {"options": {"cited_source_context_chars": 0, "cited_source_min_chars": 1024}}},
})
```

该步骤使用最终通过版本和权限复核的派生记忆及其直接区间。它只收窄同批已入选的完整原文，保留已选引用和顺序。没有同批直接出处、已经裁剪或属于原子组的来源沿用当前正文。格式化后费用增长时保留原文。剩余预算留在本次已选清单中。

通过 `source.lineage` 等策略已经取得片段时，用 `span_context_chars` 在组装前提供前后文。使用 `all.spans` 时，组装器按原引用一次计入全部选中区间。完整来源仍可通过 `cited_source_context_chars` 在组装后按同批引文收窄。可以在一套配置中分别设置这两个阶段的字符数。

```python
from best_memory import BestMemory

memory = BestMemory(config={
    "bindings": {
        "lineage": {
            "plugin_id": "source.lineage",
            "options": {"text_connections": ["inline"]},
        },
        "original_spans": {"plugin_id": "all.spans"},
        "recall": {
            "options": {"span_context_chars": 64, "cited_source_context_chars": 64},
            "dependencies": {"expanders": ["lineage"], "span_selector": "original_spans"},
        },
    },
})
```

这里的字符数也适用于应用已有的其他命中区间。若需要在预算内优先保留各来源主命中，再补充周边字词，可将 `all.spans` 换成 `coverage.spans`。

#### 将上下文限制在句界

`sentence.context` 在允许的两个字符窗口内用最近的句号、问号、叹号或换行划定上下文，始终包含实际命中或引文。窗口内没有相应边界的一侧沿用字符上限。数字后的点号可能属于列表序号，保留在原文中。该插件同时适用于组装前的 `span_context_chars` 和最终来源引用的 `cited_source_context_chars`。例如在上面的配置添加以下两条绑定，沿用已配置的扩展与区间选择器。

```toml
[bindings.sentence_context]
plugin_id = "sentence.context"

[bindings.recall.dependencies]
expanders = ["lineage"]
span_selector = "original_spans"
span_context = "sentence_context"
```

直接组装时可传入 `RecallPipeline(..., span_context=SentenceSpanContext())`。实现位于 `best_memory.plugins.retrieval.spans`。外部策略实现 `best_memory.ports.SpanContext.narrow(window, anchor)`，输入和输出坐标均相对于同一授权窗口。SDK 校验范围并从已核验正文切片。应用可以直接注入实例，或将工厂注册为 `span_context` 插件。

### 仅对长来源运行筛选器

将 `long_source.passages` 绑定到召回管线的 `passage_filters`，并给它指定一个具名 `delegate`。例如让 `linked.passages` 按词面和关联词筛选位置。

```toml
[bindings.links]
plugin_id = "linked.passages"

[bindings.long_sources]
plugin_id = "long_source.passages"
options = { min_chars = 2400 }
dependencies = { delegate = "links" }

[bindings.recall.dependencies]
passage_filters = ["long_sources"]
```

默认按本阶段的已核验原文区间计算阈值。后续阶段可配置 `length_basis = "source"`，按召回会话读取并核验的正文长度判定。这样前一阶段截短原文后，下一阶段仍能对长来源的剩余区间继续筛选。缺少已核验正文长度的来源直接保留。短来源和派生记忆保留原区间。委托只能读取本阶段提供的区间。委托没有找到可用片段时，沿用原来选材。返回的区间继续由引擎复核版本、原始出处、撤回状态与预算。如果委托调用模型，沿用原有的模型使用限制。该配置可用 [SDK 宿主工厂](../../examples/evaluation_candidate.py) 验证。

设置 `preserve_leading = 1` 时，跳过当前候选顺序中的第一条符合长来源筛选条件的输入，其余长来源继续交给委托。如果该来源在进入本阶段前已经被裁剪，只保留当前提供的区间。用于排序后筛选时，在每个连续的长来源筛选阶段设置相同值，可让这些靠前来源保留较宽的上下文。最终交付仍由普通组装预算决定。默认值为 0。

设置 `max_sources = 32` 时，最多把当前顺序中的 32 条符合条件的长来源交给委托，计数从 `preserve_leading` 跳过的条目之后开始。超过上限的来源保留当前区间并继续参与预算组装。省略该项时，所有符合条件的来源均参与筛选。限额可能改变候选被裁剪后的正文和最终入模，适合通过同题回放确定。


`linked.passages` 可通过 `nonterminal_abbreviations` 声明输入语种中的非断句缩写。英文头衔可使用下列配置。当配置中的缩写带句点，后面在同一行接大写词时，筛选器保留整个片段，例如 `Dr. Alex Morgan`。配置项写不带句点的词，大小写无关。缺省列表为空，换行仍断句。此选项只改变已获准正文内的分段，原文坐标、授权与预算检查仍由召回会话执行。

```toml
[bindings.links]
plugin_id = "linked.passages"
options.nonterminal_abbreviations = ["Mr", "Mrs", "Ms", "Dr", "Prof"]
```

`linked.passages` 可设置 `diversify_anchors=true`。每选中一个初始片段，后续片段中已经覆盖的查询词按覆盖次数降低权重。首个片段沿用原分数，起点数、关联扩展和预算沿用已有配置。只使用本次查询词和获准原文，重复说法或相互冲突的内容仍可在后续名额中入选。通过 `examples.evaluation_candidate:diverse_long_sources` 可在长来源配置上单独比较这一开关。
