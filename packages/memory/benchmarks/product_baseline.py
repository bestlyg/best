"""产品评估唯一装配入口。冻结 SDK 实例、模型和检索预算，不接收题目元数据。"""

from contextlib import asynccontextmanager
from copy import copy
from dataclasses import asdict, dataclass, replace
from collections.abc import Callable
from functools import partial
import hashlib
import json
from pathlib import Path
import subprocess

from best_memory import BestMemory, builtin_registry, recommended_config
from best_memory.plugins.injection import resolve_injections
from best_memory.plugins.retrieval.chunking import MeasuredChunker, MeasuredQueryEmbedding, PassageMeter
from best_memory.plugins.retrieval.composition import (
    BudgetComposer, CompositionConfig, DensityComposer, ExcerptFallbackComposer, OverflowConfig,
    PairComposer, RebalanceComposer, RemainderComposer,
)
from best_memory.plugins.retrieval.localization import TermWindowLocator, WordWindowLocator
from best_memory.plugins.retrieval.passages import BigramFeatures, JsonFieldFilter
from best_memory.plugins.retrieval.planning import QueryExcerpt
from best_memory.plugins.retrieval.retrievers import MeasuredQueryRetriever
from best_memory.plugins.retrieval.scoring import RelativeScoreFusion
from best_memory.plugins.retrieval.expansion import AdjacentSourceExpander, RequestExpander
from best_memory.plugins.retrieval.spans import (
    AllSpansSelector,
    CompactSpanSelector,
    CoverageSpanSelector,
    WholeFirstSpanSelector,
)
from best_memory.plugins.retrieval.session import (
    AnchorComposer,
    NeighborComposer,
    BoundaryComposer,
    RetainedNeighborComposer,
    SessionComposer,
)
from best_memory.plugins.retrieval.fusion import BestRankFusion, ReciprocalRankFusion
from best_memory.plugins.retrieval.chunking import ContextualChunker
from best_memory.runtime import EmptyConfig, PluginBinding
from onnx_embedding import LocalE5


PRODUCT = "recommended"
SESSION_ORDER = "experimental/session-order"
SESSION_TIMELINE = "session.compose:time"
EXCERPT_FALLBACK = "excerpt_fallback.compose"
REBALANCE = "rebalance.compose"
SEGMENTED_QUERY = "measured_query.search"
PAIR_EVENTS = "experimental/pair-events"
PROTECTED_PAIRS = "pair.compose:preserve"
COMPLEMENTARY_NEIGHBORS = "neighbor.compose:complementary-terms"
RETAINED_NEIGHBORS = "retained_neighbor.compose"
TRAVEL_FIELDS = "travel.fields"
TRAVEL_ROLES = "travel.source-roles"
TRAVEL_FIELD_PROJECTIONS = (TRAVEL_FIELDS, TRAVEL_ROLES)
TRAVEL_FIELD_OPTIONS = {"fields": ("name", "query", "final_plan"), "optional": ("is_base_person",)}
TRAVEL_ROLE_LABELS = {
    "baseline": "[Source role: authoritative baseline]\n",
    "variant": "[Source role: historical variant]\n",
}
SESSION_COMPOSERS = {"session.compose": SessionComposer, SESSION_TIMELINE: SessionComposer, "neighbor.compose": NeighborComposer,
                     COMPLEMENTARY_NEIGHBORS: NeighborComposer,
                     "anchor.compose": AnchorComposer, "boundary.compose": BoundaryComposer}
PAIRED_EVIDENCE = {"experimental/density": "density.compose", "experimental/speaker-bm25-body-length": "speaker.bm25",
                   "experimental/preserve-tool-pairs": PROTECTED_PAIRS,
                   "experimental/measured-query": "measured.query", "experimental/best-rank": "best_rank.fusion",
                   "experimental/relative-score": "relative.fusion",
                   "experimental/lexical-bigrams": "bigram.features",
                   "experimental/contextual-index": "contextual.chunk",
                   "experimental/neighbor-pin-user": "neighbor.compose",
                   "experimental/neighbor-complementary-terms": COMPLEMENTARY_NEIGHBORS,
                   "experimental/retained-neighbors": RETAINED_NEIGHBORS,
                   "experimental/anchor-reserve-user": "anchor.compose",
                   "experimental/boundaries-protect-complete": "boundary.compose",
                   "experimental/lexical-window": "term.window",
                   "experimental/whole-first": "whole_first.spans",
                   "experimental/two-windows": "whole_first.spans:2",
                   "experimental/new-terms": "whole_first.spans:2:new-terms",
                   "experimental/compact-sources": "compact.spans",
                   "experimental/whole-first-words": "word.window",
                   "experimental/remainder": "remainder.compose",
                   "experimental/contiguous": "session.compose",
                   "experimental/session-timeline": SESSION_TIMELINE,
                   "experimental/travel-fields": TRAVEL_FIELDS, "experimental/travel-source-roles": TRAVEL_ROLES}
WINDOW_SELECTORS = {"term.window": ("coverage.spans", CoverageSpanSelector, "term.window", TermWindowLocator),
                    "whole_first.spans": ("whole_first.spans", WholeFirstSpanSelector, "term.window", TermWindowLocator),
                    "compact.spans": ("compact.spans", CompactSpanSelector, "term.window", TermWindowLocator),
                    "word.window": ("whole_first.spans", WholeFirstSpanSelector, "word.window", WordWindowLocator)}
TWO_WINDOWS = ("whole_first.spans:2", "whole_first.spans:2:new-terms")
WINDOW_SELECTORS.update(dict.fromkeys(TWO_WINDOWS, WINDOW_SELECTORS["whole_first.spans"]))
WINDOW_ABLATIONS = {("whole_first.spans", TWO_WINDOWS[0]), TWO_WINDOWS}
WHOLE_EVIDENCE = tuple(
    p for p in PAIRED_EVIDENCE.values()
    if p not in (*WINDOW_SELECTORS, "remainder.compose", SESSION_TIMELINE, *TRAVEL_FIELD_PROJECTIONS)
)
TRAVEL_EVIDENCE = (*WHOLE_EVIDENCE, *TRAVEL_FIELD_PROJECTIONS)
EVIDENCE_PROFILES = {
    "measured.chunk": "experimental/measure-passages",
    REBALANCE: "experimental/rebalance-evidence",
    SEGMENTED_QUERY: "experimental/segmented-query-search",
    "source.adjacent": "experimental/adjacent",
    **{plugin: profile for profile, plugin in PAIRED_EVIDENCE.items()},
}
MODEL = "qwen38_27b_junlian_tp4"
BUDGET = 48000
LIMIT = 160
WINDOW = OverflowConfig(max_chars=2048)
E5_SHA = "e51c1a45f7cee1e4e19627a610e4ed0ceebd330441aded260d1669a0f6005091"


def fingerprint(value):
    """对脱敏的 JSON 配置做稳定摘要，不受映射的插入顺序影响。"""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def selection_digest(hits):
    """绑定来源空间、版本、区间和实际正文，忽略交付顺序，不保存正文。"""
    return fingerprint(sorted(fingerprint([
        asdict(item.ref), [asdict(ref) for ref in item.sources],
        [(s.start_char, s.end_char) for s in item.spans], item.text,
    ]) for item in hits))


def verify_windows(spans, length, width, maximum):
    """冻结装配不允许重叠。相邻窗口会合并为整倍宽，离散区间仍须严格按原文排序。"""
    if (not spans or width is None or any(s.end_char > length or (s.end_char - s.start_char) % width for s in spans)
            or any(a.end_char >= b.start_char for a, b in zip(spans, spans[1:]))
            or sum(s.end_char - s.start_char for s in spans) > maximum * width
            or (len(spans) == 1 and spans[0].start_char == 0 and spans[0].end_char == length)):
        raise ValueError("Unexpected SDK source window")


def verify_source_selection(arm, case, sources, config):
    """原生渲染已验证来源身份和区间边界。再核对实际版本、可用窗口宽度与 SDK 选材摘要。"""
    from best_memory import Evidence, SourceRef, SpaceRef, TextSpan
    from best_memory.text import SPAN_SEPARATOR

    width, maximum = None, 1
    plugin = PAIRED_EVIDENCE.get(config["profile"])
    if plugin == "remainder.compose":
        width = next(b["options"]["width"] for b in config["sdk"]["bindings"] if b["name"] == "composer")
    elif config["profile"] == EVIDENCE_PROFILES[REBALANCE]:
        width = next(b["options"]["max_chars"] for b in config["sdk"]["bindings"] if b["name"] == "rebalance")
    elif plugin in WINDOW_SELECTORS:
        options = next(b["options"] for b in config["sdk"]["bindings"] if b["name"] == "search")
        width, maximum = options["span_chars"], options["max_spans_per_ref"]
    space = SpaceRef("evaluation", case)
    hits = []
    for key in arm["evidence"]:
        body = sources[key]
        ranges = arm["evidence_ranges"][key]
        spans = ()
        if ranges != [[0, len(body)]]:
            spans = tuple(TextSpan(start, end) for start, end in ranges)
            verify_windows(spans, len(body), width, maximum)
            body = SPAN_SEPARATOR.join(body[s.start_char:s.end_char] for s in spans)
        ref = SourceRef(space, "inline", key, "1")
        hits.append(Evidence(ref, body, "Source", "user", "user", None, 0, (ref,), spans=spans))
    if selection_digest(hits) != arm["selection_sha256"]:
        raise ValueError("Replayed native sources differ from SDK selection")


def session_config(plugin, *, group_adjacent=False):
    """在原有预算组装器外包一层会话插件，保留所有选材依赖和选项。"""
    config = recommended_config()
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, "composer": "ordered"}) if b.name == config.recall else b
        for b in config.bindings
    )
    order_by_time = plugin == SESSION_TIMELINE
    complementary_terms = plugin == COMPLEMENTARY_NEIGHBORS
    if order_by_time:
        plugin = "session.compose"
    if complementary_terms:
        plugin = "neighbor.compose"
    options = ({"group_adjacent": group_adjacent, "order_by_time": order_by_time} if plugin == "session.compose"
               else {"preserve_roles": ["user"]})
    if plugin == "boundary.compose":
        options["preserve_complete"] = True
    if complementary_terms:
        options["require_complementary_terms"] = True
    ordered = PluginBinding("ordered", plugin, options, {"store": config.storage, "delegate": "composer"})
    return replace(config, bindings=(*bindings, ordered))


def overflow_config(options=WINDOW, *, empty_only=False):
    """为推荐版增加相同的区间定位器，按实验选择在召回或空选材时使用。"""
    base = recommended_config()
    target = {"composer": "fallback"} if empty_only else {"overflow": "window"}
    bindings = tuple(
        replace(b, dependencies={**b.dependencies, **target}) if b.name == base.recall else b
        for b in base.bindings
    ) + (
        PluginBinding("locator", "query.excerpt"),
        PluginBinding("window", "overflow.excerpt", asdict(options), {"excerpt": "locator"}),
    )
    if empty_only:
        bindings += (PluginBinding("fallback", EXCERPT_FALLBACK,
                                   dependencies={"delegate": "composer", "overflow": "window"}),)
    return replace(base, bindings=bindings)


class E5PassageMeter(PassageMeter):
    """用同一 E5 分词器及对应入口的前缀计量输入，不能将正文前缀用于查询。"""

    def __init__(self, encoder, *, query=False):
        self.encoder = encoder
        self.query = query

    def fits(self, text):
        prefix = self.encoder.query_prefix if self.query else self.encoder.passage_prefix
        return not self.encoder.tokenizer.encode(prefix + text).overflowing


def experiment_registry(embedding):
    """预检与实际运行共享宿主插件定义。分块计量器绑定同一份编码器实例。"""
    registry = builtin_registry()
    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
    registry.add("host.e5_meter", "passage_meter", EmptyConfig,
                 lambda cfg, embedding: E5PassageMeter(embedding), ("embedding",))
    registry.add("host.e5_query_meter", "passage_meter", EmptyConfig,
                 lambda cfg, embedding: E5PassageMeter(embedding, query=True), ("embedding",))
    return registry


def experiment_config(*, session_order=False, overflow=None, pairs=False, reserve_unpaired=False, reserve_complete=False,
                      request_expansion=None, evidence_plugin=None):
    """开发对照一次只改变一个装配因素。"""
    if request_expansion not in (None, "weighted", "append"):
        raise ValueError("Unknown request expansion mode")
    if evidence_plugin not in (None, EXCERPT_FALLBACK) and evidence_plugin not in EVIDENCE_PROFILES:
        raise ValueError("Unknown evidence plugin")
    if (sum((session_order, overflow is not None, pairs, evidence_plugin is not None)) > 1
            or ((reserve_unpaired or reserve_complete or request_expansion) and not pairs)):
        raise ValueError("Cannot combine SDK experiments")
    replacements = {"density.compose": "composer", "speaker.bm25": "search", "best_rank.fusion": "fusion",
                    "relative.fusion": "fusion"}
    if evidence_plugin in replacements:
        base = recommended_config()
        target = replacements[evidence_plugin]
        return replace(base, bindings=tuple(
            replace(b, plugin_id=evidence_plugin) if b.name == target else b for b in base.bindings
        ))
    if evidence_plugin == RETAINED_NEIGHBORS:
        base = recommended_config()
        composer = PluginBinding("composer", RETAINED_NEIGHBORS, dependencies={"store": base.storage})
        return replace(base, bindings=tuple(composer if b.name == "composer" else b for b in base.bindings))
    if evidence_plugin in (*WINDOW_SELECTORS, "remainder.compose"):
        # 各实验统一用向量分块宽度。余量策略只在组装阶段定位，检索通道保留原装配。
        base = recommended_config()
        width = next(b.options["max_chars"] for b in base.bindings if b.name == "chunker")
        if evidence_plugin == "remainder.compose":
            composer = PluginBinding("composer", evidence_plugin, {"width": width}, {"locator": "locator"})
            bindings = tuple(composer if b.name == "composer" else b for b in base.bindings)
            return replace(base, bindings=(*bindings, PluginBinding("locator", "term.window")))
        bindings = []
        for b in base.bindings:
            if b.name == "search":
                options = {**b.options, "span_chars": width}
                if evidence_plugin in TWO_WINDOWS:
                    options["max_spans_per_ref"] = 2
                b = replace(b, options=options, dependencies={**b.dependencies, "locator": "locator"})
            elif b.name == base.recall:
                b = replace(b, dependencies={**b.dependencies, "span_selector": "coverage"})
            bindings.append(b)
        selector, _, locator, _ = WINDOW_SELECTORS[evidence_plugin]
        coverage = {"require_new_terms": True} if evidence_plugin == "whole_first.spans:2:new-terms" else {}
        return replace(base, bindings=(*bindings, PluginBinding("locator", locator),
                                       PluginBinding("coverage", selector, coverage)))
    if evidence_plugin in TRAVEL_FIELD_PROJECTIONS:
        base = recommended_config()
        bindings = tuple(
            replace(b, dependencies={**b.dependencies, "passage_filters": ["fields"], "span_selector": "all"})
            if b.name == base.recall else b for b in base.bindings
        )
        return replace(base, bindings=(*bindings, PluginBinding("fields", "json.fields", TRAVEL_FIELD_OPTIONS),
                                       PluginBinding("all", "all.spans")))
    if evidence_plugin == "bigram.features":
        base = recommended_config()
        bindings = tuple(
            replace(b, dependencies={**b.dependencies, "features": "phrases"}) if b.name == "search" else b
            for b in base.bindings
        )
        return replace(base, bindings=(*bindings, PluginBinding("phrases", evidence_plugin)))
    if evidence_plugin == "source.adjacent":
        base = recommended_config()
        bindings = tuple(
            replace(b, dependencies={**b.dependencies, "expanders": ["neighbors"]}) if b.name == base.recall else b
            for b in base.bindings
        )
        expander = PluginBinding("neighbors", evidence_plugin, dependencies={"store": base.storage})
        return replace(base, bindings=(*bindings, expander))
    if evidence_plugin == "measured.query":
        base = recommended_config()
        bindings = tuple(
            replace(b, dependencies={**b.dependencies, "embedding": "pooled"}) if b.name == "vector" else b
            for b in base.bindings
        )
        meter = PluginBinding("meter", "host.e5_query_meter", dependencies={"embedding": "embedding"})
        wrapper = PluginBinding("pooled", "measured.query", dependencies={"meter": "meter", "embedding": "embedding"})
        return replace(base, bindings=(*bindings, meter, wrapper))
    if evidence_plugin == SEGMENTED_QUERY:
        base = recommended_config()
        bindings = tuple(
            replace(b, dependencies={**b.dependencies, "retrievers": ["search", "segmented"]})
            if b.name == base.recall else b for b in base.bindings
        )
        meter = PluginBinding("meter", "host.e5_query_meter", dependencies={"embedding": "embedding"})
        fusion = PluginBinding("segment_fusion", "rrf.fusion", {"merge_channel_spans": True})
        wrapper = PluginBinding("segmented", SEGMENTED_QUERY, dependencies={
            "meter": "meter", "retriever": "vector", "fusion": "segment_fusion",
        })
        return replace(base, bindings=(*bindings, meter, fusion, wrapper))
    if evidence_plugin in ("measured.chunk", "contextual.chunk"):
        base = recommended_config()
        name = "contextual" if evidence_plugin == "contextual.chunk" else "measured"
        bindings = tuple(
            replace(b, dependencies={**b.dependencies, "chunker": name}) if b.name == base.recall else b
            for b in base.bindings
        )
        if evidence_plugin == "contextual.chunk":
            wrapper = PluginBinding(name, evidence_plugin, dependencies={"chunker": "chunker"})
            return replace(base, bindings=(*bindings, wrapper))
        meter = PluginBinding("meter", "host.e5_meter", dependencies={"embedding": "embedding"})
        wrapper = PluginBinding(name, evidence_plugin, dependencies={"meter": "meter", "delegate": "chunker"})
        return replace(base, bindings=(*bindings, meter, wrapper))
    if pairs or evidence_plugin == PROTECTED_PAIRS:
        base = recommended_config()
        preserve = evidence_plugin == PROTECTED_PAIRS
        options = dict(reserve_unpaired=reserve_unpaired or preserve, reserve_complete=reserve_complete or preserve)
        composer = PluginBinding("composer", "pair.compose", options, {"store": base.storage})
        bindings = tuple(composer if b.name == "composer" else b for b in base.bindings)
        if request_expansion:
            requests = PluginBinding("requests", "source.request", dependencies={"store": base.storage})
            # 推荐版 RRF 直接命中均为正分。零分补查只在成组时跟随响应，不抢独立证据的预留位置。
            weight = {"expansion_weight": 0.0} if request_expansion == "append" else {}
            bindings = tuple(
                replace(b, options={**b.options, **weight}, dependencies={**b.dependencies, "expanders": ["requests"]})
                if b.name == base.recall else b for b in bindings
            ) + (requests,)
        return replace(base, bindings=bindings)
    if evidence_plugin == REBALANCE:
        base = recommended_config()
        bindings = tuple(
            replace(b, dependencies={**b.dependencies, "composer": "rebalance"}) if b.name == base.recall else b
            for b in base.bindings
        )
        return replace(base, bindings=(*bindings, PluginBinding("locator", "query.excerpt"),
                                       PluginBinding("rebalance", REBALANCE, dependencies={
                                           "delegate": "composer", "excerpt": "locator",
                                       })))
    if evidence_plugin == EXCERPT_FALLBACK:
        return overflow_config(empty_only=True)
    if overflow:
        return overflow_config(overflow)
    if session_order or evidence_plugin in SESSION_COMPOSERS:
        return session_config("session.compose" if session_order else evidence_plugin,
                              group_adjacent=evidence_plugin == "session.compose")
    return recommended_config()


def effective_config(config, plan, **experiment):
    """只序列化固定白名单装配的选项和依赖，不读取模型对象、宿主配置或环境变量。"""
    if config != experiment_config(**experiment):
        raise ValueError("Unexpected product bindings")
    data = asdict(config)
    data["bindings"] = [
        {**asdict(binding), "options": asdict(options), "contract_version": spec.contract_version}
        for binding, spec, _, options in plan
    ]
    return json.loads(json.dumps(data))


def frozen_config(**experiment):
    """用 SDK 同一份选项模型展开省略的默认值，脱离运行时即可校验回执。"""
    registry = experiment_registry(None)
    config = experiment_config(**experiment)
    return effective_config(config, registry.prepare(config.bindings), **experiment)


def frozen_settings(*, session_order=False, pairs=False, evidence_plugin=None):
    """生成完整、可复核的装配指纹输入，实验与产品共用同一模型和预算。"""
    sdk = frozen_config(session_order=session_order, pairs=pairs, evidence_plugin=evidence_plugin)
    profile = PAIR_EVENTS if pairs else SESSION_ORDER if session_order else PRODUCT
    if evidence_plugin == EXCERPT_FALLBACK:
        profile = "experimental/empty-excerpt-fallback"
    config = {"profile": EVIDENCE_PROFILES.get(evidence_plugin, profile), "sdk": sdk,
              "budget_chars": BUDGET, "limit": LIMIT, "model": MODEL, "embedding": "Xenova/multilingual-e5-small",
              "embedding_sha256": E5_SHA, "query_cache": False, "passage_cache_scope": "product-session",
              "retrieval_llm_calls": 0, "formation_llm_calls": 0}
    if evidence_plugin == TRAVEL_ROLES:
        config["source_role_labels"] = dict(TRAVEL_ROLE_LABELS)
    return config


def development(contract, *, session_order, pairs=False, evidence_plugin=None):
    """从已核验的推荐版生成开发回执。正式产品入口无法选择实验插件。"""
    if contract["track"] != "product":
        raise ValueError("Development tiers require the product SDK")
    result = dict(contract, track="development")
    if session_order or pairs or evidence_plugin:
        if contract["config"] != frozen_settings() or fingerprint(contract["config"]) != contract["config_sha256"]:
            raise ValueError("SDK experiments require an unchanged product baseline")
        config = frozen_settings(session_order=session_order, pairs=pairs, evidence_plugin=evidence_plugin)
        result.update(config=config, config_sha256=fingerprint(config))
    return result


def evaluation(profile, model, embedding_dir, budget, limit, *, overrides=()):
    """仅固定推荐版可进入产品表。外部服务地址、凭据及业务正文不进入配置。"""
    if profile != PRODUCT:
        return {"track": "research"}
    if (model != MODEL or not embedding_dir or (budget, limit) != (BUDGET, LIMIT)
            or any(overrides) or hashlib.sha256((Path(embedding_dir) / "manifest.json").read_bytes()).hexdigest() != E5_SHA):
        raise ValueError("Product baseline requires the frozen model, E5, budget, limit and no strategy overrides")
    root = Path(__file__).resolve().parents[1]
    git = ["git", "-C", str(root)]
    if subprocess.check_output([*git, "status", "--porcelain", "--", "src", "benchmarks"]):
        raise ValueError("Product evaluation requires a clean SDK and runner checkout")
    config = frozen_settings()
    return {"track": "product", "schema": 1, "config": config, "config_sha256": fingerprint(config),
            "commit": subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()}


@dataclass(frozen=True, slots=True)
class ProductSession:
    """限制评测入口的读写操作。会话注入仅在显式启用宿主预算保留时提供。"""

    observe: Callable
    sync_index: Callable
    recall: Callable
    resolve_injections: Callable | None = None


@asynccontextmanager
async def product_memory(embedding, *, session_order=False, overflow=None, pairs=False, reserve_unpaired=False,
                         reserve_complete=False, request_expansion=None, evidence_plugin=None,
                         allow_host_reservation=False):
    """只通过公开 SDK 构造。禁止适配器替换通道、选材、扩展、形成或交付策略。"""
    if type(embedding) is not LocalE5 or embedding.cache_queries or embedding.manifest_sha256 != E5_SHA:
        raise ValueError("Unexpected product embedding implementation or query cache")
    # 共享模型、推理锁和精确批次复用，但按独立历史隔离文本缓存。
    # 量化向量受同批正文影响，跨用户命中会改变其余正文的分批，清空共享字典也会干扰并发会话。
    embedding = copy(embedding)
    embedding.cache = {}
    experiment = dict(session_order=session_order, overflow=overflow, pairs=pairs, reserve_unpaired=reserve_unpaired,
                      reserve_complete=reserve_complete, request_expansion=request_expansion, evidence_plugin=evidence_plugin)
    if session_order or overflow or pairs or evidence_plugin:
        registry = experiment_registry(embedding)
        memory = BestMemory(experiment_config(**experiment), registry, environ={})
    else:
        memory = BestMemory.recommended(embedding)
    async with memory as app:
        expected = frozen_config(**experiment)
        if effective_config(app.config, app.runtime.plan, **experiment) != expected:
            raise ValueError("Product SDK options differ from the frozen configuration")
        engine = app.engine
        parts = app.runtime.instances
        pipeline = parts["recall"]
        options = {item["name"]: item["options"] for item in expected["bindings"]}

        def matches_options(name, config):
            # 冻结快照使用 JSON 数组，运行时的等价元组也必须经过同一份序列化。
            return fingerprint(asdict(config)) == fingerprint(options[name])

        def check():
            expected_fusion = {"best_rank.fusion": BestRankFusion, "relative.fusion": RelativeScoreFusion}.get(
                evidence_plugin, ReciprocalRankFusion)
            if type(parts["fusion"]) is not expected_fusion:
                raise ValueError("Changed SDK fusion policy")
            features = parts["phrases"] if evidence_plugin == "bigram.features" else None
            if (parts["search"].features is not features
                    or (evidence_plugin == "bigram.features" and type(features) is not BigramFeatures)):
                raise ValueError("Changed lexical features")
            search = parts["search"]
            filters = ()
            if evidence_plugin in WINDOW_SELECTORS:
                _, selector_type, _, locator_type = WINDOW_SELECTORS[evidence_plugin]
                if (search.locator is not parts["locator"] or type(search.locator) is not locator_type
                        or pipeline.span_selector is not parts["coverage"]
                        or type(pipeline.span_selector) is not selector_type
                        or any(getattr(pipeline.span_selector.config, k) != v for k, v in options["coverage"].items())
                        or search.span_chunker.max_chars != options["search"]["span_chars"]
                        or search.span_chunker.overlap != options["search"]["span_overlap"]):
                    raise ValueError("Changed lexical window or span selection")
            elif evidence_plugin in TRAVEL_FIELD_PROJECTIONS:
                fields = parts["fields"]
                required = frozenset(options["fields"]["fields"])
                if (search.locator is not None or search.span_chunker is not None
                        or pipeline.span_selector is not parts["all"] or type(pipeline.span_selector) is not AllSpansSelector
                        or type(fields) is not JsonFieldFilter or fields.required != required
                        or fields.names != required.union(options["fields"]["optional"])):
                    raise ValueError("Changed authorized field projection")
                filters = (fields,)
            elif search.locator is not None or search.span_chunker is not None or pipeline.span_selector is not None:
                raise ValueError("Unexpected source projection")
            wrapped = SESSION_COMPOSERS.get("session.compose" if session_order else evidence_plugin)
            fallback = evidence_plugin == EXCERPT_FALLBACK
            composer = parts["ordered" if wrapped else "fallback" if fallback else "composer"]
            if fallback and (type(composer) is not ExcerptFallbackComposer or composer.delegate is not parts["composer"]
                             or composer.overflow is not parts["window"]):
                raise ValueError("Changed empty selection fallback or delegate")
            if evidence_plugin == REBALANCE:
                composer = parts["rebalance"]
                if (type(composer) is not RebalanceComposer or composer.delegate is not parts["composer"]
                        or composer.excerpt is not parts["locator"] or type(composer.excerpt) is not QueryExcerpt
                        or not matches_options("rebalance", composer.config)):
                    raise ValueError("Changed rebalance composer or locator")
            if isinstance(composer, (NeighborComposer, AnchorComposer)) and (
                    list(composer.config.preserve_roles) != options["ordered"]["preserve_roles"]
                    or composer.config.preserve_complete != options["ordered"]["preserve_complete"]):
                raise ValueError("Changed source selection protection")
            if type(composer) is NeighborComposer and (
                    composer.require_complementary_terms != options["ordered"]["require_complementary_terms"]):
                raise ValueError("Changed complementary terms policy")
            if evidence_plugin == "remainder.compose" and (
                    type(composer) is not RemainderComposer or composer.locator is not parts["locator"]
                    or type(composer.locator) is not TermWindowLocator):
                raise ValueError("Changed remainder composer or locator")
            if evidence_plugin == "density.compose":
                if type(composer) is not DensityComposer:
                    raise ValueError("Changed density composer")
            elif evidence_plugin == RETAINED_NEIGHBORS:
                if (type(composer) is not RetainedNeighborComposer or composer.store is not engine.store
                        or not matches_options("composer", composer.config) or type(composer.budget) is not BudgetComposer
                        or composer.budget.config != CompositionConfig()):
                    raise ValueError("Changed retained neighbor composer, store or budget")
            elif not matches_options("composer", parts["composer"].config):
                raise ValueError("Changed composer options")
            measured = evidence_plugin == "measured.chunk"
            query_model = embedding
            if evidence_plugin == "measured.query":
                query_model = parts["pooled"]
                if (type(query_model) is not MeasuredQueryEmbedding or query_model.embedding is not embedding
                        or not matches_options("pooled", query_model.config) or query_model.meter is not parts["meter"]
                        or type(query_model.meter) is not E5PassageMeter or query_model.meter.encoder is not embedding
                        or not query_model.meter.query):
                    raise ValueError("Changed query meter, limit or embedding")
            vector_channel = parts["vector"]
            if evidence_plugin == SEGMENTED_QUERY:
                vector_channel = parts["segmented"]
                segment_fusion = parts["segment_fusion"]
                if (type(vector_channel) is not MeasuredQueryRetriever or vector_channel.retriever is not parts["vector"]
                        or vector_channel.fusion is not segment_fusion or type(segment_fusion) is not ReciprocalRankFusion
                        or any(getattr(segment_fusion, k) != v for k, v in options["segment_fusion"].items())
                        or not matches_options("segmented", vector_channel.config) or vector_channel.meter is not parts["meter"]
                        or type(vector_channel.meter) is not E5PassageMeter or vector_channel.meter.encoder is not embedding
                        or not vector_channel.meter.query):
                    raise ValueError("Changed query segment retriever, fusion or meter")
            chunker = parts["measured" if measured else "chunker"]
            if evidence_plugin == "contextual.chunk":
                chunker = parts["contextual"]
                if type(chunker) is not ContextualChunker or chunker.chunker is not parts["chunker"]:
                    raise ValueError("Changed contextual embedding input or source chunker")
            if measured and (type(chunker) is not MeasuredChunker or chunker.delegate is not parts["chunker"]
                             or chunker.meter is not parts["meter"] or type(chunker.meter) is not E5PassageMeter
                             or chunker.meter.encoder is not embedding or chunker.meter.query):
                raise ValueError("Changed chunk meter, delegate or embedding")
            expanders = (parts["requests"],) if request_expansion else ()
            if evidence_plugin == "source.adjacent":
                neighbors = parts["neighbors"]
                if (type(neighbors) is not AdjacentSourceExpander or neighbors.store is not engine.store
                        or any(getattr(neighbors, k) != v for k, v in options["neighbors"].items())):
                    raise ValueError("Changed neighbor expansion or storage")
                expanders = (neighbors,)
            if (pairs or evidence_plugin == PROTECTED_PAIRS) and (
                    type(composer) is not PairComposer or composer.store is not engine.store):
                raise ValueError("Changed pair composer or storage")
            if request_expansion and (type(parts["requests"]) is not RequestExpander
                                      or parts["requests"].store is not engine.store):
                raise ValueError("Changed request expansion or storage")
            if wrapped and (type(composer) is not wrapped
                            or composer.store is not engine.store or composer.delegate is not parts["composer"]):
                raise ValueError("Session plugin changed the store or budget composer")
            if isinstance(composer, SessionComposer) and not matches_options("ordered", composer.config):
                raise ValueError("Changed session ordering policy")
            if overflow and pipeline.overflow is not parts["window"]:
                raise ValueError("Changed pipeline overflow policy")
            if (overflow or fallback) and (parts["window"].excerpt is not parts["locator"]
                                           or not matches_options("window", parts["window"].config)):
                raise ValueError("Changed overflow window or excerpt policy")
            if (engine.recall_strategy is not pipeline or engine.store is not parts["store"]
                    or engine.processors or engine.eager_processors or engine.eligibility is not None
                    or pipeline.retrievers != (parts["search"], vector_channel)
                    or pipeline.composer is not composer or pipeline.chunker is not chunker
                    or any(getattr(pipeline, k) is not parts[k] for k in ("fusion", "ranker", "embedding", "vectors"))
                    or pipeline.expanders != expanders or pipeline.delivery_expander is not None
                    or pipeline.planner or pipeline.passage_filters != filters or pipeline.delivery_filters
                    or (not overflow and pipeline.overflow is not None)
                    or parts["embedding"] is not embedding or embedding.cache_queries
                    or parts["vector"].model is not query_model or parts["vector"].index is not parts["vectors"]
                    or parts["search"].store is not parts["store"]
                    or parts["search"].include_speaker != (evidence_plugin == "speaker.bm25")
                    or any(getattr(parts[name], key) != value
                           for name in ("recall", "fusion", "vector", "vectors", "chunker", "search")
                           for key, value in options[name].items() if key not in ("span_chars", "span_overlap"))):
                raise ValueError("Product memory was overridden by the adapter")

        async def recall(access, query, budget, *, limit, overhead=None, trace=None):
            if (budget, limit) != (BUDGET, LIMIT) and not (
                allow_host_reservation and 0 < budget <= BUDGET and 0 < limit <= LIMIT
            ):
                raise ValueError("Product recall budget differs")
            check()
            return await engine.recall(access, query, budget, limit=limit, overhead=overhead, trace=trace)

        check()
        context = partial(resolve_injections, engine) if allow_host_reservation else None
        yield ProductSession(engine.observe, engine.sync_index, recall, context)
        check()
