"""直接构造 InMemory 实例，官方策略可按需启用。"""

from ..engine import MemoryEngine
from ..models import SourceConnection
from ..ports import EmbeddingModel, Model, Retriever, SpaceProcessor
from ..sources import InlineSourceProvider
from ..storage.memory import InMemorySemanticStore


def create_memory(
    *, model: Model | None = None, embedding: EmbeddingModel | None = None,
    max_chunks_per_ref: int = 1, vector_project_matches: bool = True, formation: bool = False,
) -> MemoryEngine:
    """默认只使用进程内存；formation 显式启用官方经历及可选模型整理。"""
    from ..plugins.retrieval.vectors import InMemoryVectorIndex
    from ..plugins.retrieval.ranking import ModelEligibilityPolicy
    from ..plugins.retrieval.pipeline import RecallPipeline
    from ..plugins.retrieval.retrievers import SQLiteFTSRetriever, VectorRetriever

    store = InMemorySemanticStore()
    processors: dict[str, SpaceProcessor] = {}
    if formation:
        from ..plugins.formation.processors import CurateProcessor, ReviewProcessor
        from ..plugins.formation.reviewers import EpisodeReviewer, ModelReviewer
        from ..plugins.formation.curators import EvidenceCurator

        reviewer = ModelReviewer(store, model) if model else EpisodeReviewer(store)
        processors["episode"] = ReviewProcessor(reviewer)
        if model:
            processors["evidence"] = CurateProcessor(EvidenceCurator(store, model))
    vectors = InMemoryVectorIndex(max_chunks_per_ref=max_chunks_per_ref) if embedding else None
    retrievers: list[Retriever] = [SQLiteFTSRetriever(store)]
    if vectors and embedding:
        retrievers.append(VectorRetriever(vectors, embedding, project_matches=vector_project_matches))
    return MemoryEngine(
        store,
        connections=(SourceConnection("inline", "inline"),),
        providers=(InlineSourceProvider(),),
        recall_strategy=RecallPipeline(retrievers, vectors=vectors, embedding=embedding),
        eligibility=ModelEligibilityPolicy(model) if model else None,
        processors=processors,
        eager_processors=("episode",) if formation else (),
        own_store=True,
    )
