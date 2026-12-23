"""形成插件的具名配置和注册入口。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from ...models import Layer
from ...runtime import EmptyConfig
from ..support import BudgetedSupportSelector, SupportBudget
from .curators import BatchModelCurator, EvidenceCurator
from .processors import CurateProcessor, ReviewProcessor, WindowProcessor
from .request_criteria import RequestCriteriaReviewer
from .reviewers import BatchModelReviewer, EpisodeReviewer, ModelReviewer
from .semantic_episodes import SemanticEpisodeConfig, SemanticEpisodeReviewer, SemanticEpisodeWindowProcessor
from .semantic_scenes import SemanticSceneConfig, SemanticSceneCurator, SemanticSceneRepairProcessor


@dataclass(frozen=True, slots=True)
class BatchFormationConfig:
    """控制每次批量形成或巩固所见正文的字符数。"""

    batch_chars: int = 16000


@dataclass(frozen=True, slots=True)
class BatchReviewConfig(BatchFormationConfig):
    """配置批量经历的原文引文、区间保留与输出截断恢复。"""

    preserve_source_spans: bool = False
    citation_mode: Literal["quote", "segment"] = "quote"
    truncation_split_depth: int = 0


@dataclass(frozen=True, slots=True)
class RequestCriteriaConfig(BatchFormationConfig):
    """选择可形成历史请求的宿主角色与批处理限制。"""

    speakers: tuple[str, ...] = ("user",)
    truncation_split_depth: int = 0


@dataclass(frozen=True, slots=True)
class ReviewProcessorConfig:
    """控制单次消费提交的事件数量和可并发的独立分组。"""

    max_parallel_groups: int = 1
    max_events_per_commit: int | None = None


@dataclass(frozen=True, slots=True)
class EvidenceFormationConfig:
    """配置每一种可消费父记忆向哪一层提炼，遵守核心的跨层证据关系。"""

    transitions: dict[str, str] = field(default_factory=lambda: {
        Layer.EPISODE: Layer.KNOWLEDGE, Layer.KNOWLEDGE: Layer.SKILL,
    })
    outcome_claim: str | None = None
    failure_layer: str | None = None
    allow_revisions: bool = True
    include_related_support: bool = True
    max_revision_target_chars: int | None = None


@dataclass(frozen=True, slots=True)
class WindowFormationConfig:
    """窗口所覆盖的连续序号数量。序号按来源会话分组。"""

    size: int = 4


@dataclass(frozen=True, slots=True)
class SemanticWindowFormationConfig(WindowFormationConfig):
    """可选复核相邻窗口交界处的提议和回应。"""

    boundary_decisions: bool = False


def register_formation(registry):
    """登记可选形成策略及通用任务适配器。"""
    registry.add(
        "batch.model.review",
        "reviewer",
        BatchReviewConfig,
        lambda cfg, store, model: BatchModelReviewer(
            store, model, batch_chars=cfg.batch_chars, preserve_source_spans=cfg.preserve_source_spans,
            citation_mode=cfg.citation_mode, truncation_split_depth=cfg.truncation_split_depth,
        ),
        ("store", "model"),
    )
    registry.add(
        "episode.review",
        "reviewer",
        EmptyConfig,
        lambda cfg, store: EpisodeReviewer(store),
        ("store",),
    )
    registry.add("semantic.episode.review", "reviewer", SemanticEpisodeConfig,
                 SemanticEpisodeReviewer, ("store", "model"))
    registry.add(
        "request.criteria.review", "reviewer", RequestCriteriaConfig,
        lambda cfg, store, model: RequestCriteriaReviewer(
            store, model, speakers=cfg.speakers, batch_chars=cfg.batch_chars,
            truncation_split_depth=cfg.truncation_split_depth,
        ), ("store", "model"),
    )
    registry.add("semantic.scene.curate", "curator", SemanticSceneConfig, SemanticSceneCurator, ("model",))
    registry.add("semantic.scene.repair", "processor", EmptyConfig, lambda cfg: SemanticSceneRepairProcessor())
    registry.add(
        "model.review",
        "reviewer",
        EmptyConfig,
        lambda cfg, store, model: ModelReviewer(store, model),
        ("store", "model"),
    )
    registry.add("support.budget", "support_selector", SupportBudget, BudgetedSupportSelector)
    registry.add(
        "evidence.curate",
        "curator",
        EvidenceFormationConfig,
        lambda cfg, store, model, support_selector=None: EvidenceCurator(
            store, model, transitions=cfg.transitions, outcome_claim=cfg.outcome_claim,
            support_selector=support_selector, failure_layer=cfg.failure_layer,
            allow_revisions=cfg.allow_revisions, include_related_support=cfg.include_related_support,
            max_revision_target_chars=cfg.max_revision_target_chars),
        ("store", "model"), optional=("support_selector",),
    )
    registry.add(
        "batch.model.curate",
        "curator",
        BatchFormationConfig,
        lambda cfg, store, model: BatchModelCurator(store, model, batch_chars=cfg.batch_chars),
        ("store", "model"),
    )
    registry.add("window.processor", "processor", WindowFormationConfig,
                 lambda cfg: WindowProcessor(cfg.size))
    registry.add("semantic.window.processor", "processor", SemanticWindowFormationConfig,
                 lambda cfg, reviewer: SemanticEpisodeWindowProcessor(
                     reviewer, cfg.size, boundary_decisions=cfg.boundary_decisions), ("reviewer",))
    registry.add("review.processor", "processor", ReviewProcessorConfig,
                 lambda cfg, reviewer, routing=None: ReviewProcessor(reviewer, routing=routing,
                                                       max_parallel_groups=cfg.max_parallel_groups,
                                                       max_events_per_commit=cfg.max_events_per_commit),
                 ("reviewer",), optional=("routing",))
    registry.add("curate.processor", "processor", EmptyConfig,
                 lambda cfg, curator, **options: CurateProcessor(curator, **options),
                 ("curator",), optional=("related", "revision_selector"))
