"""评估入口加载的宿主工厂，复用与生产 SDK 相同的装配接口。"""

from dataclasses import asdict, replace
from hashlib import sha256
import tomllib

from best_memory import BestMemory, advanced_config, builtin_registry, recommended_config
from best_memory.config_sources import merge_engine_config
from best_memory.plugins.facts.profile import ProfileConfig
from best_memory.ports import PairScorer
from best_memory.runtime import EmptyConfig, PluginBinding


def build(*, embedding, model, config_file, long_passages=False, diversify_anchors=False):
    """在通用混合召回上按不同来源优先分配证据预算。"""
    base = recommended_config()
    bindings = tuple(
        replace(binding, options={"coverage": True}) if binding.name == "composer" else binding
        for binding in base.bindings
    )
    if long_passages:
        bindings = tuple(
            replace(binding, dependencies={**binding.dependencies, "passage_filters": ["long_sources"]})
            if binding.name == "recall" else binding for binding in bindings
        ) + (
            PluginBinding("links", "linked.passages", {"diversify_anchors": True} if diversify_anchors else {}),
            PluginBinding("long_sources", "long_source.passages", {"min_chars": 2400}, {"delegate": "links"}),
        )
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    return BestMemory(replace(base, bindings=bindings), registry, config_file=config_file)


def linked_long_sources(*, embedding, model, config_file):
    """只对长来源交付与查询相关的可定位片段。"""
    return build(embedding=embedding, model=model, config_file=config_file, long_passages=True)


def diverse_long_sources(*, embedding, model, config_file):
    """让长原文的首轮依据覆盖不同查询线索，再沿原有策略扩展。"""
    return build(embedding=embedding, model=model, config_file=config_file,
                 long_passages=True, diversify_anchors=True)


def session_evidence(*, embedding, model, config_file, storage_root=None):
    """全文和向量联合召回，补齐关联片段，再恢复已选证据的会话顺序。"""
    base = recommended_config(storage_root=storage_root)
    bindings = {binding.name: binding for binding in base.bindings}
    bindings["search"] = replace(bindings["search"], options={"scoring_unit": "document"})
    bindings["fusion"] = replace(bindings["fusion"], options={"merge_channel_spans": True})
    recall = bindings["recall"]
    bindings["recall"] = replace(recall, dependencies={
        **recall.dependencies, "chunker": "contextual", "composer": "session_context",
        "passage_filters": ["links", "session_shortlist"],
    })
    config = replace(base, bindings=(
        *bindings.values(),
        PluginBinding("contextual", "contextual.chunk", dependencies={"chunker": "chunker"}),
        PluginBinding("links", "linked.passages", {"anchors": 16, "links": 48, "hops": 2}),
        PluginBinding("model", "host.model"),
        PluginBinding("shortlist", "model.passages", {"max_chars": 16000, "max_batches": 1}, {"model": "model"}),
        PluginBinding("session_shortlist", "session.passages", dependencies={"store": "store", "delegate": "shortlist"}),
        PluginBinding("session_context", "session.compose", dependencies={"store": "store", "delegate": "composer"}),
    ))
    if config_file is not None:
        with config_file.open("rb") as stream:
            config = merge_engine_config(asdict(config), tomllib.load(stream))
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    if isinstance(embedding, PairScorer):
        registry.add("host.scorer", "scorer", EmptyConfig, lambda cfg: embedding)
    return BestMemory(config, registry, environ={})


def profile_updates(*, embedding, model, config_file):
    """评估生产 SDK 的同步画像更新与关系补查装配。"""
    if config_file is not None:
        raise ValueError("The profile updates example uses the SDK preset")
    return BestMemory.advanced(embedding, model, profile_updates=True)


def profile_source_updates(*, embedding, model, config_file):
    """从命中的原文版本补查同期形成的画像更新。"""
    if config_file is not None:
        raise ValueError("The profile source updates example uses the SDK preset")
    return BestMemory.advanced(embedding, model, profile_updates=True, profile_source_anchors=8)


def conversation_profiles(*, embedding, model, config_file):
    """用同一角色策略处理具名对话和常见消息角色。"""
    if config_file is not None:
        raise ValueError("The conversation profiles example uses a fixed participant policy")
    binding = next(binding for binding in advanced_config().bindings if binding.name == "statements")
    profile = replace(
        ProfileConfig(**binding.options), speaker=None, excluded_speakers=("assistant", "system", "tool", "developer"),
    )
    return BestMemory.advanced(embedding, model, profile=profile)



def joint_evidence_ranking(*, embedding, model, config_file):
    """按同一请求对召回证据联合重排，保留未获模型提名的原排序作为后备。"""
    ranker = PluginBinding("ranker", "model.rank", {
        "batch_chars": 192000, "max_candidates": 640, "max_items": 48, "max_parallel_batches": 1,
    }, {"model": "model"})
    return _advanced_with_ranker(embedding, model, config_file, ranker)


def preformed_source_projection(*, embedding, model, config_file):
    """让已经形成的派生证据参与排名，交付时返回其直接相关的原文候选。"""
    return _advanced_with_ranker(embedding, model, config_file, PluginBinding("ranker", "source.projection"))


def _advanced_with_ranker(embedding, model, config_file, ranker):
    base = advanced_config()
    config = replace(base, bindings=tuple(ranker if b.name == "ranker" else b for b in base.bindings))
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    return BestMemory(config, registry, config_file=config_file, environ={})


def semantic_scenes(*, embedding, model, config_file):
    """在 Advanced 上启用语义事件、场景形成与召回，可由宿主逐项配置。"""
    return _scene_app(asdict(advanced_config()), embedding, model, config_file)


def complete_advanced(*, embedding, model, config_file, storage_root=None, reranker=None):
    """完整通用候选。所有形成、扩展和重排只消费获准的可见证据。"""
    profile = ProfileConfig(connection_id="inline", speaker=None,
                            predicates=("preference", "state", "relationship", "goal"),
                            excluded_speakers=("assistant", "system", "tool", "developer"))
    base = asdict(advanced_config(profile=profile, profile_updates=True, profile_source_anchors=8,
                                 execution_lessons=True, execution_examples=3, storage_root=storage_root))
    base = merge_engine_config(base, {
        "bindings": {
            "statements": {"plugin_id": "profile.span.review", "options": asdict(profile),
                           "dependencies": {"model": "model"}},
            "fact_extractor": {"plugin_id": "fact.model.review", "dependencies": {"model": "model"},
                               "options": {"connection_id": "inline", "quote_predicate": True, "batch_chars": 8000,
                                           "source_window_chars": 1600, "truncation_split_depth": 2}},
            "fact_formation": {"plugin_id": "review.processor", "dependencies": {"reviewer": "fact_extractor"}},
            "fact_lineage": {"plugin_id": "source.lineage", "options": {"text_connections": ["inline"]}},
            "contextual_index": {"plugin_id": "contextual.chunk", "dependencies": {"chunker": "chunker"}},
            "ranker": ({"plugin_id": "host.ranker"} if reranker is not None else
                       {"plugin_id": "model.rank", "dependencies": {"model": "model"},
                        "options": {"batch_chars": 64000, "max_candidates": 160, "max_items": 32}}),
            "composer": {"plugin_id": "evidence_utility.compose", "options": {"coverage": True,
                         "coverage_by_interval": True, "layer_limits": {"example": 3}}},
            "recall": {"dependencies": {"chunker": "contextual_index", "expanders": ["updates", "fact_lineage"]}},
        },
        "processors": [*base["processors"], "fact_formation"],
        "eager_processors": [*base["eager_processors"], "fact_formation"],
    })
    return _scene_app(base, embedding, model, config_file, infer_profiles=True, reranker=reranker)


def complete_with_shared_reranker(*, embedding, model, config_file, storage_root=None):
    """用同一宿主重排器运行完整候选，并应用调用方指定的 SDK 插件覆盖。"""
    return complete_advanced(embedding=embedding, model=model, config_file=config_file, storage_root=storage_root,
                             reranker=_shared_cross_encoder(embedding))


def advanced_with_shared_reranker(*, embedding, model, config_file, storage_root=None):
    """以全基准统一预设接入共享向量及重排，隔离评估进程的环境配置。"""
    if config_file is not None:
        raise ValueError("The official shared Advanced factory uses its fixed SDK configuration")
    return BestMemory(preset="qwen38-27b", embedding=embedding, model=model, environ={},
                      reranker=_shared_cross_encoder(embedding), storage_root=storage_root)


def preset_with_recency_order(*, embedding, model, config_file, storage_root=None):
    """按同层同主体最新时间交付，对照统一预设只多一层组装策略。"""
    if config_file is not None:
        raise ValueError("The shared Advanced factory uses its fixed SDK configuration")
    base = advanced_config(offline=False, storage_root=storage_root)
    bindings = {binding.name: binding for binding in base.bindings}
    bindings["recency"] = PluginBinding("recency", "recency_order.compose", dependencies={"delegate": "composer"})
    recall = bindings["recall"]
    bindings["recall"] = replace(recall, dependencies={**recall.dependencies, "composer": "recency"})
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    return BestMemory(replace(base, bindings=tuple(bindings.values())), registry, environ={})


def shared_advanced_from_config(*, embedding, model, config_file, storage_root=None, execution_examples=0):
    """以共享重排的 Advanced 为基础，应用宿主明确指定的插件覆盖。"""
    reranker = _shared_cross_encoder(embedding)
    if config_file is None:
        return BestMemory.advanced(embedding, model, reranker=reranker, storage_root=storage_root,
                                   execution_examples=execution_examples)
    base = advanced_config(host_ranker=True, storage_root=storage_root, execution_examples=execution_examples)
    with config_file.open("rb") as stream:
        config = merge_engine_config(asdict(base), tomllib.load(stream))
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    registry.add("host.ranker", "ranker", EmptyConfig, lambda cfg: reranker)
    registry.add("host.scorer", "scorer", EmptyConfig, lambda cfg: embedding)
    return BestMemory(config, registry, environ={})


class HistoryPairScorer(PairScorer):
    """仅同一历史的最后一次查询复用精确匹配的打分。只缓存摘要，保留所有候选的位置。"""

    def __init__(self, delegate):
        self.delegate = delegate
        self.query_hash = None
        self.scores = {}

    async def score(self, query, texts):
        query_hash = sha256(query.encode()).digest()
        prior = self.scores if self.query_hash == query_hash else {}
        keys = [sha256(text.encode()).digest() for text in texts]
        missing = {key: text for key, text in zip(keys, texts) if key not in prior}
        values = {key: prior[key] for key in keys if key in prior}
        if missing:
            batch = await self.delegate.score(query, list(missing.values()))
            values.update(zip(missing, batch, strict=True))
        self.query_hash, self.scores = query_hash, values
        return [values[key] for key in keys]


def parallel_advanced_with_shared_reranker(*, embedding, model, config_file, storage_root=None):
    """共享模型开发轮并行提取独立画像分组，仍按原始顺序发布。每个 SDK 实例独占重排缓存。"""
    if config_file is not None or not isinstance(embedding, PairScorer):
        raise ValueError("Expected shared scoring and the fixed Advanced configuration")
    return BestMemory.advanced(embedding, model, profile_parallelism=2, storage_root=storage_root,
                               reranker=_shared_cross_encoder(HistoryPairScorer(embedding)))


def advanced_with_shared_execution_examples(*, embedding, model, config_file, storage_root=None):
    """在共享重排的 Advanced 上开启成功示例，允许宿主明确覆盖插件配置。"""
    return shared_advanced_from_config(embedding=embedding, model=model, config_file=config_file,
                                       storage_root=storage_root, execution_examples=3)


def _shared_cross_encoder(embedding):
    from best_memory.plugins.retrieval.ranking import CrossEncoderRanker

    if not isinstance(embedding, PairScorer):
        raise ValueError("Shared auxiliary evaluation requires an embedding adapter with pair scores")
    return CrossEncoderRanker(embedding, max_candidates=160)


def _scene_app(base, embedding, model, config_file, *, infer_profiles=False, reranker=None):
    recall = next(binding for binding in base["bindings"] if binding["name"] == "recall")
    config = merge_engine_config(base, {
        "bindings": {
            "semantic": {"plugin_id": "semantic.episode.review", "dependencies": {"store": "store", "model": "model"}},
            "semantic_events": {"plugin_id": "review.processor", "dependencies": {"reviewer": "semantic"}},
            "clusters": {"plugin_id": "semantic.scene.curate", "dependencies": {"model": "model"}},
            "scenes": {"plugin_id": "curate.processor", "dependencies": {"curator": "clusters"}},
            "scene_repair": {"plugin_id": "semantic.scene.repair"},
            "scene_assessment": {"plugin_id": "semantic.scene.profile",
                                 "dependencies": {"store": "store", "model": "model"}},
            "scene_profile": {"plugin_id": "curate.processor", "dependencies": {"curator": "scene_assessment"}},
            "related_events": {"plugin_id": "semantic.scene.expand", "dependencies": {"store": "store"}},
            "recall": {"dependencies": {
                "expanders": [*recall["dependencies"].get("expanders", ()), "related_events"],
            }},
        },
        "processors": [*base["processors"], "semantic_events", "scene_repair", "scenes", "scene_profile"],
        "eager_processors": [*base["eager_processors"], "semantic_events", "scene_repair", "scenes",
                             *(["scene_profile"] if infer_profiles else [])],
    })
    if config_file is not None:
        with config_file.open("rb") as stream:
            config = merge_engine_config(config, tomllib.load(stream))
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    if reranker is not None:
        registry.add("host.ranker", "ranker", EmptyConfig, lambda cfg: reranker)
    return BestMemory(config, registry, environ={})


def execution_lessons(*, embedding, model, config_file):
    """评估生产 SDK 的有回执经验形成装配。"""
    if config_file is not None:
        raise ValueError("The execution lesson example uses the SDK preset")
    return BestMemory.advanced(embedding, model, execution_lessons=True)


def execution_examples(*, embedding, model, config_file, storage_root=None):
    """在同一 SDK 的经验装配上增加有可核验结果的成功操作示例。"""
    if config_file is not None:
        raise ValueError("The execution example uses the SDK preset")
    return BestMemory.advanced(embedding, model, execution_lessons=True, execution_examples=3,
                               storage_root=storage_root)


def execution_examples_selective(*, embedding, model, config_file, storage_root=None):
    """保留行动记录用于形成和回读，召回交付使用原文、技能及示例。"""
    if config_file is not None:
        raise ValueError("The selective execution example uses a fixed assembly")
    overrides = {"bindings": {"composer": {"options": {"layer_limits": {"action_trace": 0}}}}}
    return _execution_examples_app(embedding, model, overrides, storage_root=storage_root)


def execution_examples_ablation(*, embedding, model, config_file, storage_root=None):
    """在完整执行经验装配上显式应用宿主 TOML，便于分别调节形成、召回和交付。"""
    if config_file is None:
        raise ValueError("An execution ablation requires SDK configuration overrides")
    with config_file.open("rb") as stream:
        overrides = tomllib.load(stream)
    return _execution_examples_app(embedding, model, overrides, storage_root=storage_root)


def _execution_examples_app(embedding, model, overrides, *, storage_root=None):
    base = asdict(advanced_config(execution_lessons=True, execution_examples=3, storage_root=storage_root))
    config = merge_engine_config(base, overrides)
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
    return BestMemory(config, registry, environ={})
