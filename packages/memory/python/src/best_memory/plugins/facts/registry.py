"""事实和画像插件的配置注册。"""

from ...runtime import EmptyConfig
from .contracts import FactPredicates
from .correction_formation import CorrectionFormationConfig, FactCorrectionCurator
from .evidence_chain import ChainConfig, EvidenceChainReader
from .model_review import ModelFactConfig, ModelFactReviewer, SpeakerSubjectConfig, SpeakerSubjects
from .path_index import FactPathIndexConfig, IndexedFactPaths
from .path_recall import FactPathRecall, FactPathRecallConfig
from .planning import FactQuestionConfig, FactQuestionPlanner
from .profile import ProfileConfig, ProfileEvolutionConfig, ProfileEvolutionCurator, ProfileReviewer
from .profile_recall import ProfileUpdateExpander, ProfileUpdateRecallConfig
from .profile_selection import ProfileRelationSelector
from .ranked_path import RankedFactPathFallback, RankedFactPathFallbackConfig
from .reader import FactReader
from .recall import FactCorrectionExpander, FactCorrectionRecallConfig, FactResolutionComposer
from .resolution import ExplicitCorrections, LatestEffective, LatestFactConfig
from .row_review import RowFactConfig, RowFactReviewer
from .scene_profile import SceneProfileConfig, SceneProfileCurator


def register_facts(registry):
    """登记事实查询、来源映射、画像形成以及证据链。"""
    registry.add("fact.speaker.subject", "fact_subject", SpeakerSubjectConfig, SpeakerSubjects)
    registry.add("fact.model.review", "reviewer", ModelFactConfig, ModelFactReviewer, ("model",), optional=("subjects",))
    registry.add("profile.evolution", "curator", ProfileEvolutionConfig, ProfileEvolutionCurator, ("model",))
    registry.add("semantic.scene.profile", "curator", SceneProfileConfig, SceneProfileCurator, ("store", "model"))
    registry.add("profile.updates.expand", "expander", ProfileUpdateRecallConfig, ProfileUpdateExpander, ("store",))
    registry.add("profile.relation.review", "revision_selector", EmptyConfig,
                 lambda cfg, model: ProfileRelationSelector(model), ("model",))
    registry.add("profile.review", "reviewer", ProfileConfig, ProfileReviewer, ("model",))
    registry.add("profile.span.review", "reviewer", ProfileConfig,
                 lambda cfg, model: ProfileReviewer(cfg, model, extract_spans=True), ("model",))
    registry.add("fact.row.review", "reviewer", RowFactConfig, RowFactReviewer, ("store",))
    registry.add("evidence.chain", "chain_reader", ChainConfig, EvidenceChainReader, ("model",))
    registry.add("fact.predicates", "fact_predicates", FactPredicates, lambda cfg: cfg)
    registry.add("fact.corrections.expand", "expander", FactCorrectionRecallConfig, FactCorrectionExpander, ("store",),
                 optional=("predicates",))
    registry.add("fact.corrections.curate", "curator", CorrectionFormationConfig, FactCorrectionCurator, ("store", "model"))
    registry.add("fact.corrections", "resolver", EmptyConfig, lambda cfg: ExplicitCorrections())
    registry.add("fact.latest", "resolver", LatestFactConfig, LatestEffective)
    registry.add("fact.reader", "facts", EmptyConfig, lambda cfg, **deps: FactReader(**deps), ("resolver",),
                 optional=("predicates",))
    registry.add("fact.question", "fact_question", FactQuestionConfig, FactQuestionPlanner, ("model",))
    registry.add("fact.path.index", "processor", FactPathIndexConfig, IndexedFactPaths, ("store",))
    registry.add("fact.path.rank_fallback", "fact_path_fallback", RankedFactPathFallbackConfig,
                 RankedFactPathFallback, ("proposals", "scorer"))
    registry.add("fact.path.recall", "recall", FactPathRecallConfig, FactPathRecall,
                 ("planner", "reader", "delegate"), optional=("anchors", "continuation", "fallback"))
    registry.add("fact.resolve.compose", "composer", EmptyConfig,
                 lambda cfg, **deps: FactResolutionComposer(**deps), ("store", "resolver", "delegate"),
                 optional=("predicates",))
