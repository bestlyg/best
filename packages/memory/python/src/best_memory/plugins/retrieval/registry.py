"""官方检索、召回策略和配置绑定的注册入口。"""

from __future__ import annotations

from dataclasses import asdict

from ...runtime import EmptyConfig
from ..routing import AdaptiveRouting
from .chunking import (
    ContextualChunker,
    MeasuredChunker,
    MeasuredQueryEmbedding,
    QueryEmbeddingConfig,
    SlidingChunkConfig,
    SlidingTextChunker,
    WholeTextChunker,
)
from .composition import (
    BudgetComposer,
    CompositionConfig,
    DensityComposer,
    DensityConfig,
    ExcerptFallbackComposer,
    InteractionOrderComposer,
    LineageOrderComposer,
    MeasuredBudget,
    MeasuredComposer,
    OmitLayersComposer,
    OmitLayersConfig,
    OverflowConfig,
    OverflowExcerpt,
    PairComposer,
    PairConfig,
    PreferredRepresentationComposer,
    PreferredRepresentationConfig,
    RebalanceComposer,
    RebalanceConfig,
    RecencyOrderComposer,
    RecencyOrderConfig,
    RemainderComposer,
    RemainderConfig,
    SourceProjectionComposeConfig,
    SourceProjectionComposer,
    VerbatimCoverageComposer,
)
from .composition_policy import CoverageCompositionConfig, CoverageCompositionPolicy
from .evidence_utility import EvidenceUtilityComposer, EvidenceUtilityConfig
from .expansion import (
    AdjacentSourceConfig,
    AdjacentSourceExpander,
    RequestExpander,
    SourceLineageConfig,
    SourceLineageExpander,
)
from .fusion import BestRankFusion, InterleavedRankFusion, ReciprocalRankFusion, RRFFusionConfig
from .localization import SentenceWindowLocator, TermWindowLocator, WordWindowLocator
from .model_retrieval import EvidenceRankConfig, QueryExpansionConfig
from .observation import ObservationComposeConfig, ObservationComposer
from .paired_utility import PairedUtility, PairedUtilityComposer
from .passages import (
    BeforeSectionFilter,
    BigramFeatures,
    CrossEncoderPassageConfig,
    CrossEncoderPassageFilter,
    JsonFieldConfig,
    JsonFieldFilter,
    JsonFirstLineConfig,
    JsonFirstLineFilter,
    LexicalWindowConfig,
    LexicalWindowFilter,
    LinkedPassageConfig,
    LinkedPassageFilter,
    LongSourcePassageConfig,
    LongSourcePassageFilter,
    ModelPassageConfig,
    ModelPassageFilter,
    RelevantSectionConfig,
    RelevantSectionFilter,
    SourceFallbackPassageFilter,
    SectionBoundary,
    SupportingPassageConfig,
    SupportingPassageFilter,
    TermFeatures,
)
from .pipeline import IndexProcessor, RecallPipeline, RecallPipelineConfig
from .planning import (
    MatchExcerpt,
    ModelPlanner,
    PlanningConfig,
    ProximityConfig,
    ProximityPlanner,
    QueryExcerpt,
)
from .query_overlap import QueryOverlapComposer, QueryOverlapConfig
from .ranking import (
    BudgetRanker,
    ContextualCrossEncoderRankConfig,
    CrossEncoderRankConfig,
    CrossEncoderRanker,
    ModelEligibilityConfig,
    ModelEligibilityPolicy,
    NeighborhoodRankConfig,
    NeighborhoodRanker,
    SessionCrossEncoderRankConfig,
    SessionCrossEncoderRanker,
    SourceProjectionRankConfig,
    SourceProjectionRanker,
    WindowedPairScoreConfig,
    WindowedPairScorer,
)
from .retrievers import (
    IndexedSourceRetriever,
    LexicalRetriever,
    LexicalSearchConfig,
    MeasuredQueryRetriever,
    SemanticClaimRetriever,
    SQLiteFTSRetriever,
    VectorRetriever,
    VectorSearchConfig,
)
from .scoring import EmbeddingPairScorer, EmbeddingScoreConfig, RelativeScoreFusion
from .semantic_scenes import SceneRecallConfig, SemanticSceneExpander
from .session import (
    AdjacentSpeakersConfig,
    AdjacentSwapComposer,
    AnchorComposer,
    BoundaryComposer,
    NeighborComposer,
    NeighborConfig,
    RetainedNeighborComposer,
    RetainedNeighborConfig,
    ScoredNeighborComposer,
    ScoredNeighborConfig,
    SelectionProtectionConfig,
    SessionCohesionComposer,
    SessionCohesionConfig,
    SessionComposer,
    SessionConfig,
    SessionOrderedFilter,
    SessionPassageConfig,
    SpeakerPairRankComposer,
)
from .spans import (
    AllSpansSelector,
    AnchorSpanSelector,
    CompactSpanSelector,
    CoverageSpanSelector,
    CrossEncoderSpanConfig,
    CrossEncoderSpanSelector,
    SentenceSpanContext,
    SpanCoverageConfig,
    WholeFirstSpanSelector,
)
from .structured import JsonRecordComposeConfig, JsonRecordComposer
from .transitions import TransitionFields, TransitionOverlapFilter
from .vectors import InMemoryVectorIndex, SQLiteVectorConfig, SQLiteVectorIndex, VectorIndexConfig


def register_retrieval(registry):
    """登记官方召回编排、向量与各阶段策略。"""
    from .model_retrieval import ModelEvidenceRanker, ModelQueryRetriever
    from .ordered_evidence import OrderedEvidenceConfig, OrderedEvidenceRecall
    from .overview import OverviewConfig, OverviewRetriever

    registry.add("ordered_evidence.recall", "recall", OrderedEvidenceConfig, OrderedEvidenceRecall,
                 ("provider", "delegate"))
    registry.add("overview.ordered", "retriever", OverviewConfig, OverviewRetriever, ("store",))

    registry.add("term.window", "locator", EmptyConfig, lambda cfg: TermWindowLocator())
    registry.add("word.window", "locator", EmptyConfig, lambda cfg: WordWindowLocator())
    registry.add("sentence.window", "locator", EmptyConfig, lambda cfg: SentenceWindowLocator())
    registry.add(
        "lexical.bm25", "retriever", LexicalSearchConfig,
        lambda cfg, store, files=None, locator=None, features=None: LexicalRetriever(
            store, files=files, locator=locator, features=features, **asdict(cfg)),
        ("store",), optional=("files", "locator", "features"),
    )
    registry.add(
        "speaker.bm25", "retriever", LexicalSearchConfig,
        lambda cfg, store, files=None, locator=None: LexicalRetriever(
            store, files=files, locator=locator, include_speaker=True, **asdict(cfg)),
        ("store",), optional=("files", "locator"),
    )
    registry.add(
        "sqlite.fts",
        "retriever",
        EmptyConfig,
        lambda cfg, store: SQLiteFTSRetriever(store),
        ("store",),
    )
    registry.add(
        "sqlite.timeline",
        "retriever",
        EmptyConfig,
        lambda cfg, store: IndexedSourceRetriever(store),
        ("store",),
    )
    registry.add(
        "memory.vector",
        "vectors",
        VectorIndexConfig,
        lambda cfg: InMemoryVectorIndex(max_chunks_per_ref=cfg.max_chunks_per_ref),
    )
    registry.add("sqlite.vector", "vectors", SQLiteVectorConfig, SQLiteVectorIndex)
    registry.add(
        "vector.search",
        "retriever",
        VectorSearchConfig,
        lambda cfg, index, embedding: VectorRetriever(index, embedding, **asdict(cfg)),
        ("index", "embedding"),
    )
    registry.add("rrf.fusion", "fusion", RRFFusionConfig, lambda cfg: ReciprocalRankFusion(**asdict(cfg)))
    registry.add("relative.fusion", "fusion", EmptyConfig, lambda cfg: RelativeScoreFusion())
    registry.add("best_rank.fusion", "fusion", RRFFusionConfig, lambda cfg: BestRankFusion(**asdict(cfg)))
    registry.add("interleave.fusion", "fusion", RRFFusionConfig, lambda cfg: InterleavedRankFusion(**asdict(cfg)))
    registry.add("whole_text.chunk", "chunker", EmptyConfig, lambda cfg: WholeTextChunker())
    registry.add("measured.chunk", "chunker", EmptyConfig,
                 lambda cfg, delegate, meter: MeasuredChunker(delegate, meter), ("delegate", "meter"))
    registry.add("measured.query", "embedding", QueryEmbeddingConfig,
                 MeasuredQueryEmbedding, ("embedding", "meter"))
    registry.add("measured_query.search", "retriever", QueryEmbeddingConfig,
                 MeasuredQueryRetriever, ("retriever", "meter"), optional=("fusion",))
    registry.add(
        "sliding_text.chunk",
        "chunker",
        SlidingChunkConfig,
        lambda cfg: SlidingTextChunker(max_chars=cfg.max_chars, overlap=cfg.overlap),
    )
    registry.add(
        "contextual.chunk",
        "chunker",
        EmptyConfig,
        lambda cfg, chunker: ContextualChunker(chunker),
        ("chunker",),
    )
    registry.add("transition.overlap", "passage_filter", TransitionFields, TransitionOverlapFilter, ("store",))
    registry.add("before.section", "passage_filter", SectionBoundary, BeforeSectionFilter)
    registry.add("lexical_window.passages", "passage_filter", LexicalWindowConfig, LexicalWindowFilter, ("locator",))
    registry.add("relevant.section", "passage_filter", RelevantSectionConfig, RelevantSectionFilter)
    registry.add("source_fallback.passages", "passage_filter", EmptyConfig,
                 lambda cfg, primary, fallback: SourceFallbackPassageFilter(primary, fallback),
                 ("primary", "fallback"))
    registry.add("json.fields", "passage_filter", JsonFieldConfig, JsonFieldFilter)
    registry.add("json.first_line", "passage_filter", JsonFirstLineConfig, JsonFirstLineFilter)
    registry.add("all.spans", "span_selector", EmptyConfig, lambda cfg: AllSpansSelector())
    registry.add("cross_encoder.passages", "passage_filter", CrossEncoderPassageConfig, CrossEncoderPassageFilter,
                 ("scorer",), optional=("candidate_filter",))
    registry.add("model.passages", "passage_filter", ModelPassageConfig, ModelPassageFilter, ("model",))
    registry.add("terms.features", "passage_features", EmptyConfig, lambda cfg: TermFeatures())
    registry.add("bigram.features", "passage_features", EmptyConfig, lambda cfg: BigramFeatures())
    registry.add("long_source.passages", "passage_filter", LongSourcePassageConfig, LongSourcePassageFilter,
                 ("delegate",))
    registry.add("linked.passages", "passage_filter", LinkedPassageConfig, LinkedPassageFilter,
                 optional=("anchor_filter", "feedback_filter", "features", "link_scorer", "path_scorer"))
    registry.add("support.passages", "passage_filter", SupportingPassageConfig,
                 lambda cfg, **deps: SupportingPassageFilter(config=cfg, **deps),
                 ("anchor_filter",), optional=("features", "review_filter"))
    registry.add("session.passages", "passage_filter", SessionPassageConfig,
                 lambda cfg, store, delegate: SessionOrderedFilter(store, delegate, **asdict(cfg)), ("store", "delegate"))
    registry.add("coverage.spans", "span_selector", SpanCoverageConfig, CoverageSpanSelector)
    registry.add("whole_first.spans", "span_selector", SpanCoverageConfig, WholeFirstSpanSelector)
    registry.add("compact.spans", "span_selector", EmptyConfig, lambda cfg: CompactSpanSelector())
    registry.add("anchor.spans", "span_selector", EmptyConfig, lambda cfg: AnchorSpanSelector())
    registry.add("cross_encoder.spans", "span_selector", CrossEncoderSpanConfig,
                 lambda cfg, scorer: CrossEncoderSpanSelector(scorer, max_pairs=cfg.max_pairs), ("scorer",))
    registry.add("proximity.planner", "planner", ProximityConfig, ProximityPlanner)
    registry.add("adaptive.routing", "routing", EmptyConfig,
                 lambda cfg, **deps: AdaptiveRouting(**deps), ("overflow",), optional=("vector",))
    registry.add("match.excerpt", "excerpt", EmptyConfig, lambda cfg: MatchExcerpt())
    registry.add("query.excerpt", "excerpt", EmptyConfig, lambda cfg: QueryExcerpt())
    registry.add("model.planner", "planner", PlanningConfig, ModelPlanner, ("model",), optional=("excerpt",))
    registry.add("budget.compose", "composer", CompositionConfig, BudgetComposer, optional=("locator",))
    registry.add("verbatim_coverage.compose", "composer", EmptyConfig,
                 lambda _, delegate: VerbatimCoverageComposer(delegate), requires=("delegate",))
    registry.add("json.records.compose", "composer", JsonRecordComposeConfig, JsonRecordComposer)
    registry.add("source_projection.compose", "composer", SourceProjectionComposeConfig,
                 lambda cfg, delegate: SourceProjectionComposer(
                     SourceProjectionRanker(k=cfg.k), delegate, retain_derived=cfg.retain_derived,
                     restore_source_rank=cfg.restore_source_rank),
                 ("delegate",))
    registry.add("evidence_utility.compose", "composer", EvidenceUtilityConfig, EvidenceUtilityComposer)
    registry.add("paired_utility.compose", "composer", PairedUtility, PairedUtilityComposer,
                 ("baseline", "alternative"))
    registry.add("query_overlap.compose", "composer", QueryOverlapConfig, QueryOverlapComposer,
                 ("delegate",), optional=("store",))
    registry.add("observation.compose", "composer", ObservationComposeConfig, ObservationComposer,
                 ("store", "delegate"), optional=("applicability",))
    registry.add("lineage_order.compose", "composer", EmptyConfig,
                 lambda cfg, delegate: LineageOrderComposer(delegate), ("delegate",))
    registry.add("recency_order.compose", "composer", RecencyOrderConfig,
                 lambda cfg, delegate: RecencyOrderComposer(cfg, delegate), ("delegate",))
    registry.add("omit_layers.compose", "composer", OmitLayersConfig, OmitLayersComposer, ("delegate",))
    registry.add("representation.compose", "composer", PreferredRepresentationConfig,
                 PreferredRepresentationComposer, ("delegate",))
    registry.add("remainder.compose", "composer", RemainderConfig, RemainderComposer, ("locator",))
    registry.add("density.compose", "composer", DensityConfig, DensityComposer)
    registry.add("pair.compose", "composer", PairConfig, PairComposer, ("store",))
    registry.add("interaction_order.compose", "composer", EmptyConfig,
                 lambda cfg, store, delegate: InteractionOrderComposer(store, delegate), ("store", "delegate"))
    registry.add("overflow.excerpt", "overflow", OverflowConfig, OverflowExcerpt, ("excerpt",))
    registry.add("excerpt_fallback.compose", "composer", EmptyConfig,
                 lambda cfg, delegate, overflow: ExcerptFallbackComposer(delegate, overflow), ("delegate", "overflow"))
    registry.add("rebalance.compose", "composer", RebalanceConfig, RebalanceComposer,
                 ("delegate", "excerpt"))
    registry.add("measured.compose", "composer", MeasuredBudget, MeasuredComposer, ("delegate", "meter"))
    registry.add("session.compose", "composer", SessionConfig,
                 lambda cfg, store, delegate: SessionComposer(store, delegate, config=cfg), ("store", "delegate"))
    registry.add("session_cohesion.compose", "composer", SessionCohesionConfig,
                 lambda cfg, store, delegate, passthrough=None: SessionCohesionComposer(
                     store, delegate, config=cfg, passthrough=passthrough,
                 ),
                 ("store", "delegate"), optional=("passthrough",))
    registry.add("anchor.compose", "composer", SelectionProtectionConfig,
                 lambda cfg, store, delegate: AnchorComposer(store, delegate, config=cfg), ("store", "delegate"))
    registry.add("boundary.compose", "composer", SelectionProtectionConfig,
                 lambda cfg, store, delegate: BoundaryComposer(store, delegate, config=cfg), ("store", "delegate"))
    registry.add("neighbor.compose", "composer", NeighborConfig,
                 lambda cfg, store, delegate: NeighborComposer(store, delegate, config=cfg), ("store", "delegate"))
    registry.add("adjacent_swap.compose", "composer", AdjacentSpeakersConfig, AdjacentSwapComposer,
                 ("store", "delegate"))
    registry.add("speaker_pair_rank.compose", "composer", AdjacentSpeakersConfig, SpeakerPairRankComposer,
                 ("store", "delegate"))
    registry.add("atomic_speaker_pair.compose", "composer", AdjacentSpeakersConfig, SpeakerPairRankComposer,
                 ("store",))
    registry.add("retained_neighbor.compose", "composer", RetainedNeighborConfig,
                 lambda cfg, store, **deps: RetainedNeighborComposer(store, config=cfg, **deps),
                 ("store",), optional=("delegate",))
    registry.add("scored_neighbor.compose", "composer", ScoredNeighborConfig, ScoredNeighborComposer,
                 ("store", "delegate", "scorer"))
    registry.add("budget.rank", "ranker", EmptyConfig, lambda cfg: BudgetRanker())
    registry.add(
        "source.projection",
        "ranker",
        SourceProjectionRankConfig,
        lambda cfg: SourceProjectionRanker(k=cfg.k),
    )
    registry.add(
        "neighborhood.rank",
        "ranker",
        NeighborhoodRankConfig,
        lambda cfg, store: NeighborhoodRanker(store, radius=cfg.radius),
        ("store",),
    )
    registry.add(
        "cross_encoder.rank",
        "ranker",
        CrossEncoderRankConfig,
        lambda cfg, scorer: CrossEncoderRanker(scorer, **asdict(cfg)),
        ("scorer",),
    )
    registry.add("embedding.scorer", "scorer", EmbeddingScoreConfig, EmbeddingPairScorer, ("embedding",))
    registry.add(
        "windowed.scorer", "scorer", WindowedPairScoreConfig,
        lambda cfg, scorer: WindowedPairScorer(scorer, **asdict(cfg)), ("scorer",),
    )
    registry.add(
        "contextual_cross_encoder.rank", "ranker", ContextualCrossEncoderRankConfig,
        lambda cfg, scorer, store: CrossEncoderRanker(scorer, context_store=store, **asdict(cfg)),
        ("scorer", "store"),
    )
    registry.add("session_cross_encoder.rank", "ranker", SessionCrossEncoderRankConfig,
                 SessionCrossEncoderRanker, ("scorer", "store"))
    registry.add(
        "model.query",
        "retriever",
        QueryExpansionConfig,
        lambda cfg, retriever, model: ModelQueryRetriever(retriever, model, **asdict(cfg)),
        ("retriever", "model"),
    )
    registry.add(
        "model.rank",
        "ranker",
        EvidenceRankConfig,
        lambda cfg, model: ModelEvidenceRanker(model, **asdict(cfg)),
        ("model",),
    )
    registry.add(
        "semantic.claim",
        "retriever",
        EmptyConfig,
        lambda cfg, store, planner: SemanticClaimRetriever(store, planner),
        ("store", "planner"),
    )
    registry.add("source.lineage", "expander", SourceLineageConfig,
                 lambda cfg, **deps: SourceLineageExpander(**asdict(cfg), **deps), optional=("retriever",))
    registry.add("source.request", "expander", EmptyConfig, lambda cfg, store: RequestExpander(store), ("store",))
    registry.add(
        "source.adjacent",
        "expander",
        AdjacentSourceConfig,
        lambda cfg, store: AdjacentSourceExpander(store, **asdict(cfg)),
        ("store",),
    )
    registry.add("semantic.scene.expand", "expander", SceneRecallConfig, SemanticSceneExpander, ("store",))
    registry.add(
        "model.eligibility",
        "eligibility",
        ModelEligibilityConfig,
        lambda cfg, model: ModelEligibilityPolicy(model, **asdict(cfg)),
        ("model",),
    )
    registry.add("sentence.context", "span_context", EmptyConfig, lambda cfg: SentenceSpanContext())
    registry.add("coverage.composition_policy", "composition_policy", CoverageCompositionConfig,
                 CoverageCompositionPolicy, ("composer",), optional=("filters", "broad_composer", "broad_filters"),
                 many=("filters", "broad_filters"))
    registry.add(
        "recall.pipeline", "recall", RecallPipelineConfig,
        lambda cfg, **deps: RecallPipeline(**deps, **asdict(cfg)),
        ("retrievers",),
        optional=("routing", "ranker", "composer", "planner", "fusion", "expanders", "passage_filters", "composition_filters",
                  "composition_policy", "delivery_filters",
                  "span_selector", "span_context", "vectors", "embedding", "chunker", "overflow", "delivery_expander",
                  "supplement_filters", "supplement_ranker"),
        many=("retrievers", "expanders", "passage_filters", "composition_filters", "delivery_filters", "supplement_filters"),
    )
    registry.add("index.processor", "processor", EmptyConfig,
                 lambda cfg, recall: IndexProcessor(recall), ("recall",))
