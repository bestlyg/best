"""SDK 可直接装配的官方配置。"""

from __future__ import annotations

from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING

from ..config.schema import EngineConfig
from ..models import SourceConnection
from ..runtime import PluginBinding

if TYPE_CHECKING:
    from ..plugins.consolidation import SummaryConfig
    from ..plugins.facts.profile import ProfileConfig
    from ..plugins.retrieval.paired_utility import PairedUtility


PROFILE_PREDICATES = ("preference", "state", "relationship", "goal")
ADVANCED_COVERAGE_EXEMPT_LAYERS = ("fact",)


def default_config() -> EngineConfig:
    return EngineConfig(
        bindings=(
            PluginBinding("store", "memory.store"),
            PluginBinding("source", "inline.source"),
            PluginBinding("search", "sqlite.fts", dependencies={"store": "store"}),
            PluginBinding("ranker", "budget.rank"),
            PluginBinding("recall", "recall.pipeline", dependencies={"retrievers": ["search"], "ranker": "ranker"}),
        ),
        storage="store",
        connections=(SourceConnection("inline", "inline"),),
        providers=("source",),
        recall="recall",
    )


def _local_storage(config: EngineConfig, root: str | Path | None) -> EngineConfig:
    if root is None:
        return config
    root = Path(root)
    bindings = {binding.name: binding for binding in config.bindings}
    bindings["store"] = PluginBinding("store", "sqlite.store", {"path": str(root / "memory.sqlite3")})
    bindings["files"] = PluginBinding("files", "local.files", {"path": str(root / "bodies")})
    if "vectors" in bindings:
        vectors = bindings["vectors"]
        bindings["vectors"] = replace(vectors, plugin_id="sqlite.vector", options={
            **vectors.options, "path": str(root / "vectors.sqlite3"),
        })
    for name, binding in bindings.items():
        if binding.plugin_id in ("lexical.bm25", "speaker.bm25"):
            bindings[name] = replace(binding, dependencies={**binding.dependencies, "files": "files"})
    return replace(config, bindings=tuple(bindings.values()), files="files")


def recommended_config(*, storage_root: str | Path | None = None) -> EngineConfig:
    """固定通用召回装配。宿主提供 host.embedding，全文与向量通道都按来源版本交付。"""
    return _local_storage(EngineConfig(
        bindings=(
            PluginBinding("store", "memory.store"),
            PluginBinding("source", "inline.source"),
            PluginBinding("search", "lexical.bm25", dependencies={"store": "store"}),
            PluginBinding("embedding", "host.embedding"),
            PluginBinding("vectors", "memory.vector"),
            PluginBinding("vector", "vector.search", {"project_matches": False},
                          {"index": "vectors", "embedding": "embedding"}),
            PluginBinding("chunker", "sliding_text.chunk", {"max_chars": 800, "overlap": 160}),
            PluginBinding("fusion", "rrf.fusion"),
            PluginBinding("ranker", "budget.rank"),
            PluginBinding("composer", "budget.compose"),
            PluginBinding("recall", "recall.pipeline", dependencies={
                "retrievers": ["search", "vector"], "fusion": "fusion", "ranker": "ranker",
                "composer": "composer", "vectors": "vectors", "embedding": "embedding", "chunker": "chunker",
            }),
        ),
        storage="store",
        connections=(SourceConnection("inline", "inline"),),
        providers=("source",),
        recall="recall",
    ), storage_root)


def advanced_config(
    *, offline: bool = False, host_ranker: bool = False, profile_updates: bool = False, execution_lessons: bool = False,
    execution_examples: int = 0, profile_source_anchors: int = 0, profile: ProfileConfig | None = None,
    profile_parallelism: int = 1, host_passage_meter: bool = False,
    coverage_exempt_layers: tuple[str, ...] = ADVANCED_COVERAGE_EXEMPT_LAYERS,
    paired_utility: PairedUtility | None = None,
    summary: SummaryConfig | None = None, host_summary_model: bool = False,
    storage_root: str | Path | None = None,
) -> EngineConfig:
    """按能力装配对话形成和检索。离线使用经历与全文，有模型时提取画像并启用混合检索。"""
    from ..plugins.experience.feedback import EXECUTION_OUTCOME, FEEDBACK_LAYER

    if type(execution_examples) is not int or execution_examples < 0:
        raise ValueError("Execution example limit must be a nonnegative integer")
    if type(profile_parallelism) is not int or profile_parallelism < 1:
        raise ValueError("Expected a positive profile group concurrency")
    if type(host_passage_meter) is not bool:
        raise ValueError("Expected a boolean host passage meter option")
    if type(profile_source_anchors) is not int or profile_source_anchors < 0:
        raise ValueError("Profile source anchor limit must be a nonnegative integer")
    if profile_source_anchors and not profile_updates:
        raise ValueError("Profile source anchors require profile updates")
    if host_summary_model and summary is None:
        raise ValueError("A separate summary model requires summary configuration")
    if offline and summary is not None and not host_summary_model:
        raise ValueError("Summary configuration requires a model or a separate summary model")
    if offline and (profile_updates or execution_lessons or execution_examples or profile is not None
                    or profile_parallelism != 1 or host_passage_meter):
        raise ValueError("Profile, execution and passage options require embedding and model")
    base = default_config() if offline else recommended_config()
    bindings = {b.name: b for b in base.bindings}
    processors: tuple[str, ...] = ("profile", "evolution", "episodes", "skills", "lessons")
    if host_ranker:
        bindings["ranker"] = PluginBinding("ranker", "host.ranker")
    # 结构化事实保留原有选材优先级，其来源仍按实际交付的证据计算覆盖。
    composition: dict = {"coverage": True}
    if coverage_exempt_layers:
        composition["coverage_exempt_layers"] = coverage_exempt_layers
    if execution_examples:
        composition["layer_limits"] = {"example": execution_examples}
    if paired_utility is None:
        bindings["composer"] = PluginBinding("composer", "budget.compose", composition)
    else:
        bindings["baseline"] = PluginBinding("baseline", "budget.compose", composition)
        bindings["alternative"] = PluginBinding("alternative", "evidence_utility.compose", composition)
        bindings["composer"] = PluginBinding(
            "composer", "paired_utility.compose", asdict(paired_utility),
            {"baseline": "baseline", "alternative": "alternative"},
        )
    bindings["query_window"] = PluginBinding("query_window", "query.excerpt")
    bindings["long_source"] = PluginBinding("long_source", "overflow.excerpt", dependencies={"excerpt": "query_window"})
    bindings["routing"] = PluginBinding("routing", "adaptive.routing", dependencies={
        "overflow": "long_source", **({} if offline else {"vector": "vector"}),
    })
    recall = bindings["recall"]
    bindings["recall"] = replace(recall, dependencies={**recall.dependencies, "routing": "routing",
                                                       "composer": "composer"})
    bindings["episode"] = PluginBinding("episode", "episode.review", dependencies={"store": "store"})
    bindings["episodes"] = PluginBinding("episodes", "review.processor", dependencies={
        "reviewer": "episode", **({"routing": "routing"} if offline else {}),
    })
    if summary is not None:
        if host_summary_model:
            bindings["summary_model"] = PluginBinding("summary_model", "host.summary_model")
        bindings["summaries"] = PluginBinding(
            "summaries", "tree.summary", asdict(summary),
            {"model": "summary_model" if host_summary_model else "model"},
        )
    if offline:
        bindings["search"] = PluginBinding("search", "lexical.bm25", dependencies={"store": "store"})
        return _local_storage(replace(base, bindings=tuple(bindings.values()), processors=("episodes",),
                                      eager_processors=("episodes",)), storage_root)
    vector = bindings["vector"]
    bindings["vector"] = replace(vector, options={**vector.options, "query_timeout_seconds": 4.0})
    if profile_updates:
        recall = bindings["recall"]
        bindings["recall"] = replace(recall, dependencies={**recall.dependencies, "expanders": ["updates"]})
        bindings["updates"] = PluginBinding(
            "updates", "profile.updates.expand",
            {"source_anchors": profile_source_anchors} if profile_source_anchors else {},
            {"store": "store"},
        )
    completion = ["lessons"] if execution_lessons else []
    if execution_examples:
        recall = bindings["recall"]
        bindings["recall"] = replace(recall, dependencies={**recall.dependencies,
                                                           "retrievers": ["search", "vector", "example_search"]})
        bindings["example_search"] = PluginBinding("example_search", "lexical.bm25", {
            "layers": ("example",), "include_sources": False, "memory_title_only": True,
        }, {"store": "store"})
        bindings["action_examples"] = PluginBinding("action_examples", "action.example.curate", {
            "outcome_claim": EXECUTION_OUTCOME, "from_trace": True,
        }, {"store": "store"})
        bindings["examples"] = PluginBinding("examples", "curate.processor", dependencies={"curator": "action_examples"})
        completion.append("examples")
        processors += ("examples",)
    scoped_profile = profile is not None and bool(profile.condition_keys)
    if scoped_profile:
        recall = bindings["recall"]
        bindings["profile_scope"] = PluginBinding(
            "profile_scope", "fact.resolve.compose",
            dependencies={"store": "store", "resolver": "resolver", "delegate": "composer"},
        )
        bindings["recall"] = replace(recall, dependencies={**recall.dependencies, "composer": "profile_scope"})
    if completion:
        bindings["execution"] = PluginBinding("execution", "action.complete", {"processors": tuple(completion)},
                                              {"recorder": "actions"})
    if host_passage_meter:
        recall = bindings["recall"]
        bindings["passage_meter"] = PluginBinding("passage_meter", "host.passage_meter")
        bindings["measured_chunker"] = PluginBinding(
            "measured_chunker", "measured.chunk", dependencies={"delegate": "chunker", "meter": "passage_meter"},
        )
        bindings["recall"] = replace(recall, dependencies={**recall.dependencies, "chunker": "measured_chunker"})
    return _local_storage(replace(
        base,
        bindings=(
            *bindings.values(),
            PluginBinding("model", "host.model"),
            PluginBinding("statements", "profile.span.review" if scoped_profile else "profile.review",
                          asdict(profile) if profile is not None else {
                "connection_id": "inline", "speaker": "user",
                "predicates": PROFILE_PREDICATES,
            }, {"model": "model"}),
            PluginBinding("profile", "review.processor",
                          {"max_parallel_groups": profile_parallelism} if profile_parallelism != 1 else {},
                          {"reviewer": "statements", "routing": "routing"}),
            PluginBinding("changes", "profile.evolution", {"index_parent_links": True} if profile_updates else {},
                          {"model": "model"}),
            PluginBinding("evolution", "curate.processor", dependencies={"curator": "changes"}),
            PluginBinding("resolver", "fact.corrections"),
            PluginBinding("facts", "fact.reader", dependencies={"resolver": "resolver"}),
            PluginBinding("actions", "action.trace"),
            PluginBinding("feedback", "evidence.feedback"),
            PluginBinding("outcomes", "evidence.curate", {
                "transitions": {FEEDBACK_LAYER: "skill", "action_trace": "skill"}, "outcome_claim": EXECUTION_OUTCOME,
                "failure_layer": "caution",
            }, {"store": "store", "model": "model"}),
            PluginBinding("skills", "curate.processor", dependencies={"curator": "outcomes"}),
            PluginBinding("lesson", "action.lesson", dependencies={"model": "model"}),
            PluginBinding("lessons", "curate.processor", dependencies={"curator": "lesson"}),
        ),
        processors=processors,
        eager_processors=("profile", "evolution") if profile_updates else ("profile",),
    ), storage_root)
