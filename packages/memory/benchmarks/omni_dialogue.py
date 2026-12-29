"""OmniMemEval 对话任务配对运行器：冻结历史、样本及上游回答和判分流程。"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter, defaultdict
from contextlib import AsyncExitStack, nullcontext
from datetime import UTC, datetime
import getpass
import hashlib
import json
import os
from pathlib import Path

import evaluation_tiers as tiers
from formation_snapshot import formation_identity, freeze_sdk, restore_tree
import platform
import subprocess
import sys
from time import perf_counter
from types import SimpleNamespace

from openai import AsyncOpenAI

from auxiliary_models import AUXILIARY_RETRY_POLICY, open_shared_auxiliary
from product_baseline import (
    EVIDENCE_PROFILES, PAIRED_EVIDENCE, PRODUCT, evaluation, fingerprint, product_memory, selection_digest,
)
import configured_candidate as configured
from local_evaluation import RecallArchive, history_directory, restore_control_request, save_history, save_question

from best_memory import AccessContext, RecallTrace, Source, SourceRef, SpaceRef, WaitFor, create_memory
from best_memory.openai_model import OpenAIModel, completion_content
from best_memory.plugins.retrieval.localization import TermWindowLocator
from best_memory.plugins.retrieval.passages import (
    BigramFeatures, LinkedPassageConfig, LinkedPassageFilter, ModelPassageConfig, ModelPassageFilter,
    LexicalWindowConfig, LexicalWindowFilter, SupportingPassageConfig, SupportingPassageFilter,
)
from best_memory.plugins.retrieval.model_retrieval import ModelQueryRetriever
from best_memory.plugins.retrieval.planning import (
    MatchExcerpt, ModelPlanner, PlanningConfig, ProximityConfig, ProximityPlanner, QueryExcerpt,
)
from best_memory.plugins.retrieval.overview import OverviewConfig, OverviewRetriever
from best_memory.plugins.retrieval.scoring import EmbeddingPairScorer, EmbeddingScoreConfig
from best_memory.plugins.retrieval.expansion import AdjacentSourceExpander, SourceLineageExpander
from best_memory.plugins.retrieval.spans import (
    AnchorSpanSelector,
    CoverageSpanSelector,
    CrossEncoderSpanSelector,
)
from best_memory.plugins.retrieval.chunking import ContextualChunker, SlidingTextChunker
from best_memory.plugins.retrieval.ranking import (
    CrossEncoderRanker,
    NeighborhoodRanker,
    SourceProjectionRanker,
    WindowedPairScorer,
)
from best_memory.plugins.retrieval.fusion import InterleavedRankFusion, ReciprocalRankFusion
from best_memory.plugins.retrieval.retrievers import LexicalRetriever
from best_memory.plugins.retrieval.session import SessionComposer, SessionOrderedFilter
from benchmark_order import ARM_ORDER, candidate_first_questions, hash_key
from passage_choices import DeliverySelection
import omni_delivery
from omni_delivery import render_context
from onnx_embedding import LocalBgeReranker, LocalE5
from published_contexts import PUBLISHED_ARCHIVES, archive_protocol, load_contexts


OMNI_REVISION = "ff13e4a5b12e3c406a81c32bb0834c7e8d73f38e"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def cases(kind: str, data: list[dict]):
    """只从官方原始对话建立历史；评价标签不会传给形成或召回。"""
    for raw in data:
        history = []
        if kind == "locomo":
            case_id = raw["sample_id"]
            conversation = raw["conversation"]
            for number in sorted(int(k[8:]) for k in conversation if k.startswith("session_")
                                 and k[8:].isdigit()):
                session = f"session_{number}"
                at = datetime.strptime(conversation[session + "_date_time"],
                                       "%I:%M %p on %d %B, %Y").replace(tzinfo=UTC)
                for message in conversation[session]:
                    text = message["text"]
                    if message.get("blip_caption"):
                        text += " [Image: " + message["blip_caption"] + "]"
                    history.append((session, message["dia_id"], at, message["speaker"], text))
            questions = [(str(i), q["question"], str(q["answer"]), str(q["category"]), None)
                         for i, q in enumerate(raw["qa"]) if q["category"] in {1, 2, 3, 4}]
        else:
            case_id = raw["question_id"]
            for occurrence, (session, date, messages) in enumerate(zip(
                raw["haystack_session_ids"], raw["haystack_dates"], raw["haystack_sessions"], strict=True,
            )):
                at = datetime.strptime(date, "%Y/%m/%d (%a) %H:%M").replace(tzinfo=UTC)
                # 官方历史允许重复会话 ID。每次出现保持独立来源及顺序窗口。
                session_key = f"{session}:{occurrence}"
                for i, message in enumerate(messages):
                    if message["content"]:
                        history.append((session_key, f"{session_key}:{i}", at, message["role"], message["content"]))
            questions = [("0", raw["question"], str(raw["answer"]), raw["question_type"], raw["question_date"])]
        yield case_id, history, questions


def freeze_panel(kind, data, seed, count):
    """LoCoMo 按完整会话分隔；LongMemEval 按独立问题历史分隔。"""
    ordered = sorted(data, key=lambda row: hash_key(seed, row[0]))
    middle = len(ordered) // (5 if kind == "locomo" else 2)
    # LoCoMo 留出两个完整对话；LongMemEval 留出一半独立历史。
    holdout, dev = ordered[:middle], ordered[middle:]
    panel = {}
    for name, split in (("dev", dev), ("holdout", holdout)):
        rows = [(case_id, q[0]) for case_id, _, questions in split for q in questions]
        rows.sort(key=lambda row: hash_key(seed, ":".join(row)))
        if len(rows) < count:
            raise ValueError(f"Insufficient questions in {name}: {len(rows)}")
        panel[name] = rows[:count]
    return panel


def all_development_dialogues(raw, seed):
    """先按官方冻结边界选择历史，再读取公开开发历史的消息和合格问题。"""
    if seed != "best-memory-omni-v1":
        raise ValueError("Complete LoCoMo development histories require the frozen seed")
    ordered = sorted(raw, key=lambda row: hash_key(seed, row["sample_id"]))
    ids = [row["sample_id"] for row in ordered]
    if len(ids) < 5 or len(ids) != len(set(ids)):
        raise ValueError("Expected unique LoCoMo histories and a reserved partition")
    boundary = len(ids) // 5
    data = list(cases("locomo", ordered[boundary:]))
    units = sorted(((case, question[0]) for case, _, questions in data for question in questions),
                   key=lambda row: hash_key(seed, ":".join(row)))
    isolation = {"scope": "all-development-histories", "excluded_histories": boundary,
                 "excluded_histories_sha256": fingerprint(ids[:boundary])}
    return data, units, isolation


def freeze_longmem_reserve(raw, reference, seed, count):
    """从所有未用题中冻结新留出，排除与此前面板交叉出现的答案证据会话。"""
    cases_by_id = {row["question_id"]: row for row in raw}
    used = {case for group in reference.values() for case, _ in group}
    prior_sessions = set()
    prior_evidence = set()
    prior_questions = {cases_by_id[case]["question"] for case in used}

    def fingerprints(row):
        sessions = set()
        evidence = set()
        evidence_ids = set(row["answer_session_ids"])
        session_ids = row["haystack_session_ids"]
        if not evidence_ids <= set(session_ids):
            raise ValueError("Evidence session missing from LongMemEval history")
        for ref, messages in zip(session_ids, row["haystack_sessions"], strict=True):
            # has_answer 等标注不参与召回，同一段可见对话不能因标注不同逃过检查。
            visible = [(m["role"], m["content"]) for m in messages if m["content"]]
            fingerprint = hashlib.sha256(json.dumps(visible).encode()).hexdigest()
            sessions.add(fingerprint)
            if ref in evidence_ids:
                evidence.add(fingerprint)
        return sessions, evidence

    for case in used:
        sessions, evidence = fingerprints(cases_by_id[case])
        prior_sessions.update(sessions)
        prior_evidence.update(evidence)

    ordered = sorted(cases_by_id, key=lambda case: hash_key(seed, case))
    eligible = []
    for case in ordered:
        row = cases_by_id[case]
        if case in used or row["question"] in prior_questions:
            continue
        sessions, evidence = fingerprints(row)
        if not (evidence & prior_sessions or sessions & prior_evidence):
            eligible.append((case, "0"))
    eligible.sort(key=lambda row: hash_key(seed, ":".join(row)))
    if len(eligible) < count:
        raise ValueError("Insufficient unused LongMemEval questions with disjoint evidence")
    return {"dev": reference["dev"], "holdout": eligible[:count]}, len(eligible)


def atomic_json(path: Path, obj) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(obj, ensure_ascii=False, indent=2))
    temporary.replace(path)


def history_source(space, ordinal, row):
    """写入和离线重放都使用原始历史位置，空消息仍占用序号。"""
    session, source_id, at, speaker, text = row
    return Source(SourceRef(space, "inline", source_id, "1"),
                  {"session": session, "ordinal": ordinal}, speaker, at, text)


async def ingest(memory, access, space, history, *, vectors):
    records = [history_source(space, i, row) for i, row in enumerate(history) if row[4]]
    await memory.observe(access, space, records, wait_for=WaitFor.INDEXED if vectors else WaitFor.ACCEPTED)


def session_delivery_digest(context, refs):
    """把实际引用顺序与渲染正文绑定，即使两条原文相同也能区分来源。"""
    return fingerprint([refs, hashlib.sha256(context.encode()).hexdigest()])


def expected_dialogue_delivery(hits, history, ordinal, budget, *, order_by_time=False):
    """只在推荐版交付后按原始对话核算各会话占有的槽位，不调用待测插件。"""
    sessions = defaultdict(list)
    slots = []
    for hit in hits:
        index = ordinal[hit.ref.source_id]
        session = history[index][0]
        slots.append(session)
        sessions[session].append((index, hit))
    for group in sessions.values():
        group.sort(key=lambda pair: pair[0], reverse=True)
    ordered = [sessions[key].pop()[1] for key in slots]
    if order_by_time:
        # 从原始历史取可信时间，重复时间和会话内序号仍按上一步结果。
        ordered.sort(key=lambda item: history[ordinal[item.ref.source_id]][2])
    return session_delivery_digest(*render_context(ordered, budget, None))


def evidence_ranges(hits, refs, *, ref_name=lambda ref: ref.source_id):
    """只记录实际呈现的原文半开区间，便于区分重排与新增内容。"""
    by_id = {ref_name(item.ref): item for item in hits}
    result = {}
    for ref in refs:
        item = by_id[ref]
        result[ref] = ([(part.start_char, part.end_char) for part in item.spans]
                       if item.spans else [(0, len(item.text))])
    return result


class FixedClient:
    """只统一 API 模型、思考及输出预算；回答/评分消息由上游函数原样生成。"""

    def __init__(self, client, model, thinking, max_tokens, *, generation_gate=None):
        self.calls = 0
        self._client, self._model = client, model
        self._thinking, self._max_tokens = thinking, max_tokens
        self._generation_gate = generation_gate
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    async def create(self, **kwargs):
        for retry in range(3):
            try:
                self.calls += 1
                gate = self._generation_gate.request_async() if self._generation_gate else nullcontext()
                async with gate:
                    result = await self._client.chat.completions.create(
                        **kwargs, max_tokens=self._max_tokens,
                        extra_body={"chat_template_kwargs": {"enable_thinking": self._thinking}},
                    )
                    completion_content(result, self._model)
                return result
            except Exception:
                if retry == 2:
                    raise
                await asyncio.sleep(2**retry)


def dialogue_digest(request, thinking, max_tokens, output):
    """绑定官方消息、请求设置和实际返回正文，不保存提示或密钥。"""
    value = json.dumps([request, thinking, max_tokens, output], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(value.encode()).hexdigest()


class DialogueCall(FixedClient):
    """每题每侧独立记录一次上游调用，避免并发题目共用可变回执。"""

    def __init__(self, client, protocol, arm, stage, archive=None, *, generation_gate=None):
        super().__init__(client, protocol["model"], protocol[stage + "_thinking"], protocol[stage + "_max_tokens"],
                         generation_gate=generation_gate)
        self.arm = arm
        self.stage = stage
        self.archive = archive

    async def create(self, **kwargs):
        if self.archive is not None:
            self.archive[self.stage] = {"messages": kwargs["messages"], "model": kwargs.get("model"),
                                        "temperature": kwargs.get("temperature"),
                                        "max_tokens": self._max_tokens, "thinking": self._thinking}
        try:
            result = await super().create(**kwargs)
        finally:
            self.arm[self.stage + "_calls"] = self.calls
        output = result.choices[0].message.content
        if self.archive is not None:
            self.archive[self.stage]["response"] = output
            if result.usage:
                self.archive[self.stage]["usage"] = result.usage.model_dump()
        self.arm[self.stage + "_exchange"] = dialogue_digest(kwargs, self._thinking, self._max_tokens, output)
        if self.stage == "judge":
            self.arm["judge_output"] = output
        return result


def load_omni_sources(upstream: Path):
    """将已核验的上游代码加入导入路径。"""
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if revision != OMNI_REVISION:
        raise ValueError("Unexpected OmniMemEval checkout")
    if subprocess.check_output(["git", "-C", str(upstream), "diff", "HEAD", "--name-only"], text=True).strip():
        raise ValueError("OmniMemEval source is modified")
    sys.path[:0] = [str(upstream / "scripts"), str(upstream / "scripts/locomo")]


def load_omni(upstream: Path):
    """调用固定提交中的实际答题及准确率判分函数。"""
    load_omni_sources(upstream)
    from locomo.locomo_responses import locomo_response
    from locomo.locomo_eval import locomo_grader
    from longmemeval.lme_responses import lme_response
    from longmemeval.lme_eval import lme_grader

    return locomo_response, locomo_grader, lme_response, lme_grader


OVERVIEW = {"span_chars": 800, "max_spans_per_ref": 16}
MODEL_PASSAGES = "hybrid-model-passages"
SESSION_PASSAGES = "hybrid-session-passages"
SESSION_COMPOSE = "hybrid-session-compose"
BIGRAM_COMPOSE = "hybrid-bigram-compose"
DIVERSE_COMPOSE = "hybrid-diverse-compose"
GUIDED_COMPOSE = "hybrid-guided-compose"
EXPANDED_COMPOSE = "hybrid-expanded-compose"
SUPPORT_COMPOSE = "hybrid-support-compose"
REVIEWED_COMPOSE = "hybrid-reviewed-compose"
ADDITIONS_COMPOSE = "hybrid-additions-compose"
SUPPORT_REVIEW = {
    REVIEWED_COMPOSE: {"extra_per_anchor": 3, "review_scope": "all"},
    ADDITIONS_COMPOSE: {"extra_per_anchor": 3, "review_scope": "additions"},
}
FEEDBACK_COMPOSE = "hybrid-feedback-compose"
SEMANTIC_LINKS = "hybrid-semantic-links"
# 逐句编码使量化结果不依赖此前问题的批次成员，支持按失败题独立恢复。
LINK_EMBEDDING = {"batch_size": 1}
SESSION_COMPOSERS = (SESSION_COMPOSE, BIGRAM_COMPOSE, DIVERSE_COMPOSE, GUIDED_COMPOSE, EXPANDED_COMPOSE,
                     SUPPORT_COMPOSE, *SUPPORT_REVIEW, FEEDBACK_COMPOSE, SEMANTIC_LINKS)
SESSION_FILTERS = (SESSION_PASSAGES, *SESSION_COMPOSERS)
WIDE_PASSAGES = "hybrid-wide-passages"
PASSAGE_POOL = {"anchors": 16, "links": 48, "hops": 2}
MODEL_PASSAGE_OPTIONS = {
    **dict.fromkeys((MODEL_PASSAGES, *SESSION_FILTERS), {"max_chars": 16000, "max_batches": 1}),
    "hybrid-batched-passages": {"max_chars": 16000, "max_batches": 4},
}
WHOLE_PASSAGE_INPUTS = frozenset({"hybrid-linked-documents", "hybrid-multihop-documents", WIDE_PASSAGES, *MODEL_PASSAGE_OPTIONS})
PASSAGE_FILTERS = {
    WIDE_PASSAGES: PASSAGE_POOL,
    **dict.fromkeys(MODEL_PASSAGE_OPTIONS, PASSAGE_POOL),
    DIVERSE_COMPOSE: {**PASSAGE_POOL, "diversify_links": True},
    SEMANTIC_LINKS: {**PASSAGE_POOL, "rrf_k": 60},
    **dict.fromkeys((EXPANDED_COMPOSE, *SUPPORT_REVIEW), {**PASSAGE_POOL, "links": 2 * PASSAGE_POOL["links"]}),
    "hybrid-linked-documents": {"anchors": 8, "links": 16, "hops": 1},
    "hybrid-multihop-documents": {"anchors": 8, "links": 16, "hops": 2},
    "hybrid-direct-passages": {"anchors": 8, "links": 0},
    "hybrid-linked-passages": {"anchors": 8, "links": 16},
}
DELIVERY_PROFILES = {
    "hybrid-delivery-rerank": "none",
    "hybrid-delivery-neighbors": "neighbors",
    "hybrid-delivery-session": "session",
}
DELIVERY_OPTIONS = {"max_chars": 64000, "max_batches": 1}
LEXICAL_DELIVERY = "hybrid-lexical-delivery"
LEXICAL_DELIVERY_CONFIG = LexicalWindowConfig(max_chars=800)
PROFILES = (PRODUCT, *DELIVERY_PROFILES, *PASSAGE_FILTERS, "ordered-overview", "lexical", "hybrid", "hybrid-neighborhood", "hybrid-rerank", "hybrid-window",
            "hybrid-full-source", "hybrid-query-expanded", "hybrid-context-rerank",
            "hybrid-fused-rerank", "hybrid-span-coverage", "hybrid-lexical-spans", "hybrid-span-rerank",
            "hybrid-windowed-rerank", "hybrid-planned-rerank", "hybrid-planned-match-rerank",
            "hybrid-planned-spans", "hybrid-interleaved-spans", "hybrid-passage-spans",
            "hybrid-anchor-spans", "hybrid-query-excerpts", "hybrid-proximity-spans", "hybrid-term-windows", "everos")
QUERY_EXCERPTS = "hybrid-query-excerpts"
PLANNER_FOCUS = {
    "hybrid-planned-rerank": None,
    "hybrid-planned-match-rerank": MatchExcerpt,
    "hybrid-planned-spans": MatchExcerpt,
    "hybrid-interleaved-spans": MatchExcerpt,
    QUERY_EXCERPTS: QueryExcerpt,
}
INTERLEAVED = "hybrid-interleaved-spans"
SOURCE_RERANK_PROFILES = frozenset({
    *DELIVERY_PROFILES,
    "hybrid-rerank", "hybrid-context-rerank", "hybrid-fused-rerank",
    "hybrid-planned-rerank", "hybrid-planned-match-rerank",
})
PLANNING = {"max_rounds": 2, "max_items": 8, "item_chars": 512}
RERANK_PROFILES = SOURCE_RERANK_PROFILES | {"hybrid-span-rerank", "hybrid-windowed-rerank"}
RERANK_FUSION_K = 60
WINDOWED_RERANK = {"max_chars": 800, "overlap": 160, "max_windows_per_text": 32,
                   "max_candidates": 32, "rrf_k": RERANK_FUSION_K}
SPAN_COVERAGE = {"max_chunks_per_ref": 3, "span_context_chars": 1024}
LEXICAL_SPANS = {"span_chars": 800, "span_overlap": 160, "max_spans_per_ref": 3}
SPAN_RERANK = {"max_pairs": 160}
ANCHOR_SPANS = "hybrid-anchor-spans"
TERM_WINDOWS = "hybrid-term-windows"
PROXIMITY = "hybrid-proximity-spans"
PROXIMITY_CONFIG = {"max_items": 8, "radius": 8, "max_terms": 4}
PROXIMITY_PROTOCOL = {PROXIMITY: {**PROXIMITY_CONFIG, "max_rounds": 3}}
LEXICAL_SCORING = {
    **dict.fromkeys(PASSAGE_FILTERS, "document"),
    TERM_WINDOWS: "document",
    PROXIMITY: "document",
    ANCHOR_SPANS: "document",
    QUERY_EXCERPTS: "document",
    "hybrid-lexical-spans": "document",
    "hybrid-planned-spans": "document",
    INTERLEAVED: "document",
    "hybrid-span-rerank": "document",
    "hybrid-passage-spans": "passage",
}
SPAN_PROFILES = frozenset(LEXICAL_SCORING) | {"hybrid-span-coverage"}
QUERY_MODEL_RUNTIME = {"max_tokens": 512, "thinking": False, "max_queries": 4, "temperature": 0}


def selection_protocol(profiles, model, *, max_tokens=None):
    """两臂共用候选策略，单独冻结第二阶段的模型和输入规模。"""
    selected = {p: opts for p, opts in MODEL_PASSAGE_OPTIONS.items() if p in profiles}
    delivery = {p: context for p, context in DELIVERY_PROFILES.items() if p in profiles}
    selected.update(dict.fromkeys(delivery, DELIVERY_OPTIONS))
    if max_tokens is not None:
        if type(max_tokens) is not int or max_tokens < 1:
            raise ValueError("Invalid selection output budget")
        # 补查和编号筛选共用客户端，混合运行时不得把筛选预算隐式应用到补查。
        if not selected or PLANNER_FOCUS.keys() & profiles or "hybrid-query-expanded" in profiles:
            raise ValueError("A selection budget requires passage selection without planning or expansion")
    if not selected:
        return None
    return {"profiles": selected, "model": model,
            "session_order": [name for name in (*SESSION_FILTERS, *delivery) if name in selected],
            "delivery_filters": list(delivery), "delivery_context": delivery,
            "shared_delivery": len(delivery) == 2,
            "choice_sha": digest(Path(__file__).with_name("passage_choices.py")),
            "session_delivery": [name for name in SESSION_COMPOSERS if name in selected],
            "passage_features": {name: "bigram.features" if name == BIGRAM_COMPOSE else "terms.features"
                                 for name in selected if name in PASSAGE_FILTERS},
            "link_scorer": {SEMANTIC_LINKS: {"plugin_id": "embedding.scorer", **LINK_EMBEDDING}}
            if SEMANTIC_LINKS in selected else {},
            "anchor_selection": [GUIDED_COMPOSE] if GUIDED_COMPOSE in selected else [],
            "support_selection": [p for p in (SUPPORT_COMPOSE, *SUPPORT_REVIEW) if p in selected],
            "support_review": {p: opts for p, opts in SUPPORT_REVIEW.items() if p in selected},
            "feedback_selection": [FEEDBACK_COMPOSE] if FEEDBACK_COMPOSE in selected else [],
            "max_tokens": QUERY_MODEL_RUNTIME["max_tokens"] if max_tokens is None else max_tokens,
            **{k: QUERY_MODEL_RUNTIME[k] for k in ("temperature", "thinking")}}


def planning_protocol(profiles, model):
    """描述启用的规划策略及其模型配置，按策略记录证据截取方式。"""
    focus = {profile: PLANNER_FOCUS[profile] for profile in profiles if profile in PLANNER_FOCUS}
    if not focus:
        return None
    return {**PLANNING, "focus_matches": {p: policy is not None for p, policy in focus.items()},
            "excerpts": {p: policy.__name__ if policy else "prefix" for p, policy in focus.items()},
            "model": model,
            "fusion": {p: "interleave" if p == INTERLEAVED else "rrf" for p in focus},
            "max_tokens": QUERY_MODEL_RUNTIME["max_tokens"], "thinking": QUERY_MODEL_RUNTIME["thinking"],
            "temperature": QUERY_MODEL_RUNTIME["temperature"]}


def profile_memory(profile, embedding, reranker, retrieval_model=None, *, session_order=False, evidence_plugin=None):
    """在相同的来源粒度、融合规模和预算下替换通用召回组件。"""
    if profile == PRODUCT:
        return product_memory(embedding, session_order=session_order, evidence_plugin=evidence_plugin), True
    uses_vectors = profile not in ("lexical", "ordered-overview")
    span_coverage = profile in SPAN_PROFILES
    engine = create_memory(embedding=embedding if uses_vectors else None,
                           max_chunks_per_ref=SPAN_COVERAGE["max_chunks_per_ref"] if span_coverage else 1,
                           vector_project_matches=profile not in {"hybrid-full-source", "hybrid-windowed-rerank", *WHOLE_PASSAGE_INPUTS})
    if uses_vectors:
        engine.recall_strategy.chunker = ContextualChunker(SlidingTextChunker(max_chars=800, overlap=160))
    if profile == LEXICAL_DELIVERY:
        engine.recall_strategy.delivery_filters = (LexicalWindowFilter(LEXICAL_DELIVERY_CONFIG, TermWindowLocator()),)
    if profile == "ordered-overview":
        engine.recall_strategy.retrievers = (OverviewRetriever(OverviewConfig(**OVERVIEW), engine.store),)
        engine.recall_strategy.candidate_multiplier = 1
        engine.recall_strategy.span_selector = CoverageSpanSelector()
    if profile == "hybrid-neighborhood":
        engine.recall_strategy.expanders = (AdjacentSourceExpander(engine.store, radius=2, anchors=40),)
        engine.recall_strategy.ranker = NeighborhoodRanker(engine.store, radius=2)
    if span_coverage:
        engine.recall_strategy.span_context_chars = SPAN_COVERAGE["span_context_chars"]
        engine.recall_strategy.span_selector = AnchorSpanSelector() if profile == ANCHOR_SPANS else CoverageSpanSelector()
    if profile in PASSAGE_FILTERS:
        strategy = engine.recall_strategy
        selector = None
        if profile in MODEL_PASSAGE_OPTIONS:
            if retrieval_model is None:
                raise ValueError("Passage selection requires a retrieval model")
            selector = ModelPassageFilter(ModelPassageConfig(**MODEL_PASSAGE_OPTIONS[profile]), retrieval_model)
            if profile == SUPPORT_COMPOSE:
                selector = SupportingPassageFilter(selector)
            elif profile in SUPPORT_REVIEW:
                selector = SupportingPassageFilter(
                    selector, config=SupportingPassageConfig(**SUPPORT_REVIEW[profile]), review_filter=selector,
                )
            if profile in SESSION_FILTERS:
                selector = SessionOrderedFilter(engine.store, selector)
        linked = LinkedPassageFilter(
            LinkedPassageConfig(**PASSAGE_FILTERS[profile]),
            features=BigramFeatures() if profile == BIGRAM_COMPOSE else None,
            link_scorer=EmbeddingPairScorer(EmbeddingScoreConfig(**LINK_EMBEDDING), embedding)
            if profile == SEMANTIC_LINKS else None,
            anchor_filter=selector if profile == GUIDED_COMPOSE else None,
            feedback_filter=selector if profile == FEEDBACK_COMPOSE else None,
        )
        strategy.passage_filters = (linked, selector) if selector is not None else (linked,)
        if profile in SESSION_COMPOSERS:
            strategy.composer = SessionComposer(engine.store, strategy.composer)
    if profile in LEXICAL_SCORING:
        _, vector = engine.recall_strategy.retrievers
        locator = TermWindowLocator() if profile == TERM_WINDOWS else None
        lexical = LexicalRetriever(engine.store, scoring_unit=LEXICAL_SCORING[profile],
                                   locator=locator, **({} if profile in WHOLE_PASSAGE_INPUTS else LEXICAL_SPANS))
        engine.recall_strategy.retrievers = (lexical, vector)
        fusion = InterleavedRankFusion if profile == INTERLEAVED else ReciprocalRankFusion
        engine.recall_strategy.fusion = fusion(merge_channel_spans=True)
    if profile == "hybrid-span-rerank":
        engine.recall_strategy.span_selector = CrossEncoderSpanSelector(reranker, **SPAN_RERANK)
    if profile == "hybrid-window":
        from best_memory.plugins.formation.processors import WindowProcessor

        engine.processors["window"] = WindowProcessor(size=4)
        engine.eager_processors = ("window",)
        engine.recall_strategy.expanders = (SourceLineageExpander(limit=80),)
        engine.recall_strategy.ranker = SourceProjectionRanker()
    if profile in SOURCE_RERANK_PROFILES:
        engine.recall_strategy.ranker = CrossEncoderRanker(
            reranker, max_candidates=320,
            context_store=engine.store if profile == "hybrid-context-rerank" else None,
            rrf_k=RERANK_FUSION_K if profile == "hybrid-fused-rerank" else None,
        )
    if profile in DELIVERY_PROFILES:
        if retrieval_model is None:
            raise ValueError("Delivery selection requires a retrieval model")
        engine.recall_strategy.delivery_filters = (
            DeliverySelection(engine.store, retrieval_model, DELIVERY_OPTIONS, DELIVERY_PROFILES[profile]),
        )
    if profile == "hybrid-windowed-rerank":
        scorer = WindowedPairScorer(
            reranker, max_chars=WINDOWED_RERANK["max_chars"], overlap=WINDOWED_RERANK["overlap"],
            max_windows_per_text=WINDOWED_RERANK["max_windows_per_text"],
        )
        engine.recall_strategy.ranker = CrossEncoderRanker(
            scorer, max_candidates=WINDOWED_RERANK["max_candidates"], rrf_k=WINDOWED_RERANK["rrf_k"],
        )
    if profile == PROXIMITY:
        engine.recall_strategy.planner = ProximityPlanner(ProximityConfig(**PROXIMITY_CONFIG))
        engine.recall_strategy.max_rounds = PROXIMITY_PROTOCOL[profile]["max_rounds"]
    if profile in PLANNER_FOCUS:
        if retrieval_model is None:
            raise ValueError("Follow-up retrieval requires a planning model")
        policy = PLANNER_FOCUS[profile]
        engine.recall_strategy.planner = ModelPlanner(
            PlanningConfig(max_items=PLANNING["max_items"], item_chars=PLANNING["item_chars"]),
            retrieval_model, excerpt=policy() if policy else None,
        )
        engine.recall_strategy.max_rounds = PLANNING["max_rounds"]
    if profile == "hybrid-query-expanded":
        if retrieval_model is None:
            raise ValueError("Query expansion profile requires a retrieval model")
        lexical, vector = engine.recall_strategy.retrievers
        engine.recall_strategy.retrievers = (
            ModelQueryRetriever(lexical, retrieval_model, max_queries=QUERY_MODEL_RUNTIME["max_queries"]),
            vector,
        )
    return engine, uses_vectors


def jointly_valid(row, profiles):
    """只有预定的两臂均获得布尔判分时，题目才计入正式分母。"""
    arms = row["arms"]
    return set(arms) == set(profiles) and all(type(arm.get("correct")) is bool for arm in arms.values())


def published_control(release, archive, data, selected, budget, *, case_order=None):
    """核对发布原件中的每道题和共同的上下文预算。"""
    from locomo.locomo_responses import _dedup_shared_context

    contexts = load_contexts(release, archive, data, _dedup_shared_context, case_order=case_order)
    if any(len(contexts[tuple(key)]) > budget for key in selected):
        raise ValueError("Recall budget is smaller than an original published search context")
    return contexts


NATIVE_ANSWER_ARCHIVE = "configured-context-v1"


async def run(args, data, selected, protocol):
    selection = configured.request(args)
    native_archive = protocol.get("native_answer_archive") == NATIVE_ANSWER_ARCHIVE
    locomo_response, locomo_grader, lme_response, lme_grader = load_omni(args.omni)
    published = (published_control(protocol["published_replay"], args.published_archive, data, selected, args.budget,
                                   case_order=getattr(args, "published_case_order", None))
                 if protocol["published_replay"] else None)
    existing = {}
    snapshots = {}
    comparing = getattr(args, "compare_from", None)
    exporting = getattr(args, "save_snapshots", False)
    assembly = None
    if args.output.exists():
        receipt = json.loads(args.output.read_text())
        # 开发清单中的 (case, index) 落盘后为 JSON 数组。按完整协议指纹比较，仍绑定题序与配置。
        if fingerprint(receipt["protocol"]) != fingerprint(protocol):
            raise ValueError("Cannot resume a different protocol")
        existing = {(r["case"], r["index"]): r for r in receipt["rows"]}
        assembly = receipt.get("candidate_assembly")
        snapshots = receipt.get("snapshots", {})
        if len(existing) != len(receipt["rows"]) or not set(existing) <= set(map(tuple, selected)):
            raise ValueError("Evaluation receipt contains invalid question identities")
    profiles = protocol["profiles"]
    candidate_first = candidate_first_questions(selected, args.seed)
    groups = defaultdict(list)
    by_case = {case_id: (history, qs) for case_id, history, qs in data}
    for case_id, index in selected:
        prior = existing.get((case_id, index))
        ready = prior is not None and (
            "error" not in prior["arms"][configured.CONFIGURED] if native_archive else jointly_valid(prior, profiles)
        )
        if not ready:
            _, questions = by_case[case_id]
            groups[case_id].append(next(q for q in questions if q[0] == index))

    needs_embedding = bool({PRODUCT, configured.CONFIGURED}.intersection(profiles)) or any(
        p.startswith("hybrid") for p in profiles
    )
    reranker = LocalBgeReranker(args.reranker_dir) if RERANK_PROFILES.intersection(profiles) else None
    pending = iter(groups.items())
    history_jobs = protocol.get("history_jobs", 1)
    order = list(map(tuple, selected))
    if not args.evidence_only:
        secret = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model API key: ")

    async def worker(resources):
        # 两次 await 之间从同一个迭代器领取完整历史。模型审计、形成统计和 SDK 均限于本 worker。
        nonlocal assembly
        client = None
        if not args.evidence_only:
            client = await resources.enter_async_context(
                AsyncOpenAI(base_url=args.base_url, api_key=secret, timeout=180, max_retries=0)
            )
        shared_auxiliary = protocol.get("auxiliary_manifest") is not None
        if shared_auxiliary:
            embedding = await resources.enter_async_context(
                open_shared_auxiliary(args.embedding_dir / "manifest.json", retry_transport=True)
            )
        else:
            embedding = LocalE5(args.embedding_dir, cache_queries=False) if needs_embedding else None
            if args.passage_cache:
                embedding.passage_cache = args.passage_cache
        gate_path = getattr(args, "generation_gate", None)
        gateway = None
        if shared_auxiliary or gate_path is not None:
            from generation_gate import GenerationGate
            from generation_transport import Gateway

            # 归档入口也记录准入等待和 HTTP 耗时，便于定位后台形成的重试。
            gateway = Gateway(client, args.model, GenerationGate(gate_path) if gate_path is not None else None,
                              measure=native_archive)
            client = gateway
        retrieval_settings = protocol["passage_selection"] or protocol["planning"] or protocol["query_expansion"]
        retrieval_model = None
        if retrieval_settings:
            retrieval_model = OpenAIModel(
                client, args.model, max_tokens=retrieval_settings["max_tokens"],
                extra_body={"chat_template_kwargs": {"enable_thinking": retrieval_settings["thinking"]}},
            )
        judge_slots = asyncio.Semaphore(args.concurrency)
        question_slots = asyncio.Semaphore(args.concurrency)

        async def evaluate(case_id, question, engines, access, ordinal, originals, model, formation_error,
                           directory, archive):
            nonlocal formation_calls, formation_processors, preparation_ms, formation_auxiliary, formation_generation
            index, query, gold, category, date = question
            async with question_slots:
                row = {"case": case_id, "index": index, "category": category, "arms": {}}
                if preparation_ms is not None:
                    row["preparation_ms"] = preparation_ms
                    row["formation_processors"] = formation_processors
                    if formation_error is not None:
                        row["formation_error"] = formation_error
                    preparation_ms = None
                if (prior := existing.get((case_id, index))) is not None:
                    row["previous_attempts"] = [*prior.get("previous_attempts", []), prior["arms"]]
                arms = engines[::-1] if (case_id, index) in candidate_first else engines
                row["arm_order"] = [name for name, _ in arms]
                requests, contexts, recall_state, delivered = {}, {}, {}, ()
                for name, memory in arms:
                    if name == args.baseline and (case_id, index) in args.control:
                        prior_control = args.control[case_id, index]
                        if directory and args.fast_from:
                            restore_control_request(args.fast_from, case_id, index, name, prior_control, contexts, requests)
                        row["arms"][name] = prior_control["arms"][name]
                        continue
                    trace = RecallTrace(timing=name == configured.CONFIGURED)
                    stage = "recall"
                    result = {}
                    row["arms"][name] = result
                    start = perf_counter()
                    starting_calls = model.calls if model else 0
                    if gateway:
                        generation_start = len(gateway.audit)
                    audit_recall = shared_auxiliary and name == configured.CONFIGURED
                    if audit_recall:
                        auxiliary_start = len(embedding.audit)
                        failure_start = len(embedding.transport_failures)
                    try:
                        if name in PUBLISHED_ARCHIVES:
                            context, refs = memory[case_id, index], []
                        elif name == "everos":
                            context, refs = await memory.search(query), []
                        elif name == configured.CONFIGURED:
                            if formation_error:
                                result.update(error=formation_error, error_stage="recall")
                                if args.split == "full":
                                    result.update(formation_calls=formation_calls, recall_calls=0)
                                row.update(formation_calls=formation_calls, recall_calls=0)
                                formation_calls = 0
                                continue
                            with (archive.capture() if archive else nullcontext((trace, {}))) as (trace, recall_state):
                                hits = await memory.recall(
                                    access, query, args.budget, limit=args.limit, trace=trace,
                                    overhead=lambda item, _: len(item.occurred_at.isoformat() if item.occurred_at else "")
                                    + len(item.speaker) + 4,
                                )
                            context, refs = render_context(hits, args.budget, None, ref_name=configured.reference)
                            by_ref = {configured.reference(hit.ref): hit for hit in hits}
                            delivered = [by_ref[ref] for ref in refs]
                            result["delivered_layers"] = dict(Counter(item.layer or "source" for item in delivered))
                            recipe = omni_delivery.delivery_recipe(hits, refs, context, space, originals, args.budget)
                            if recipe is not None:
                                result["candidate_delivery"] = recipe
                        else:
                            selection = nullcontext()
                            if name in DELIVERY_PROFILES:
                                policy, = memory.recall_strategy.delivery_filters
                                saved = None
                                if name != arms[0][0] and retrieval_settings["shared_delivery"]:
                                    first = row["arms"][arms[0][0]]
                                    if first.get("error_stage") == "recall":
                                        raise ValueError("Shared selection unavailable")
                                    saved = first["delivery"]
                                result["delivery"] = {}
                                selection = policy.bind(result["delivery"], saved=saved)
                            with selection:
                                hits = await memory.recall(
                                    access, query, args.budget, limit=args.limit, trace=trace,
                                    overhead=lambda item, _: len(item.occurred_at.isoformat() if item.occurred_at else "")
                                    + len(item.speaker) + 4,
                                )
                            context, refs = render_context(hits, args.budget, None if name == PRODUCT else ordinal)
                        recall_ms = None if name in PUBLISHED_ARCHIVES else (perf_counter() - start) * 1000
                        result.update(evidence=refs, context_chars=len(context), recall_ms=recall_ms,
                                      context_sha256=hashlib.sha256(context.encode()).hexdigest())
                        if name == configured.CONFIGURED:
                            result["selection_sha256"] = selection_digest(hits)
                        elif trace.stages:
                            result["evidence_ranges"] = evidence_ranges(hits, refs)
                        if args.screen and name == PRODUCT:
                            result["selection_sha256"] = selection_digest(hits)
                            if not args.session_order:
                                result["session_delivery_sha256"] = expected_dialogue_delivery(
                                    hits, by_case[case_id][0], ordinal, args.budget)
                            if not args.session_order and args.evidence_plugin is None:
                                result["timeline_delivery_sha256"] = expected_dialogue_delivery(
                                    hits, by_case[case_id][0], ordinal, args.budget, order_by_time=True)
                        start = perf_counter()
                        if args.evidence_only:
                            continue
                        if directory:
                            contexts[name] = context
                        if not native_archive:
                            stage = "answer"
                            request_archive = None
                            if directory:
                                request_archive = requests.setdefault(name, {})
                            answer_client = DialogueCall(client, protocol, result, stage, request_archive)
                            if args.kind == "locomo":
                                answer, _ = await locomo_response(None, answer_client, args.model, context, query)
                                grade = locomo_grader
                            else:
                                answer, _ = await lme_response(answer_client, args.model, context, query, date)
                                grade = lme_grader
                            result["answer"] = answer
                            result["answer_ms"] = (perf_counter() - start) * 1000
                            stage = "judge"
                            judge_client = DialogueCall(client, protocol, result, stage, request_archive)
                            result["correct"] = await grade(judge_client, args.model, query, gold, answer, judge_slots)
                            result["answer_judge_ms"] = (perf_counter() - start) * 1000
                    except Exception as error:
                        # 异常文本可能包含原文或请求内容。只保留失败阶段、类型及此前已完成的结果。
                        result.update(error=type(error).__name__, error_stage=stage)
                    finally:
                        if gateway:
                            result["generation_audit"] = gateway.audit[generation_start:]
                            if name == configured.CONFIGURED:
                                result["formation_generation_audit"] = formation_generation
                                formation_generation = []
                        if audit_recall:
                            # 同一历史只入库一次，多道题不能重复计入该轮的形成调用。
                            result["auxiliary_audit"] = formation_auxiliary[0] + embedding.audit[auxiliary_start:]
                            result["auxiliary_transport_failures"] = (
                                formation_auxiliary[1] + embedding.transport_failures[failure_start:]
                            )
                            formation_auxiliary = ([], [])
                    if trace.stages:
                        result["recall_stages"] = trace.stages
                    if trace.timings_ms:
                        result["recall_timing_ms"] = trace.timings_ms
                    if name == configured.CONFIGURED:
                        usage = {"formation_calls": formation_calls, "recall_calls": model.calls - starting_calls}
                        if args.split == "full":
                            result.update(usage)
                        row.update(usage)
                        formation_calls = 0
                if directory:
                    save_question(directory, index, question={"text": query, "reference": gold, "date": date},
                                  context=contexts, selected=delivered, recall=recall_state,
                                  requests=requests, results=row)
                existing[(case_id, index)] = row
                # 单个事件循环内同步替换回执，题序由冻结清单确定，不能取决于哪段历史先返回。
                rows = [existing[key] for key in order if key in existing] if history_jobs > 1 else list(existing.values())
                receipt = {"protocol": protocol, "rows": rows}
                if assembly is not None:
                    receipt["candidate_assembly"] = assembly
                if exporting:
                    receipt["snapshots"] = snapshots
                atomic_json(args.output, receipt)
                print(len(existing), "/", len(selected), case_id, index,
                      {k: v.get("correct", v.get("error")) for k, v in row["arms"].items()}, flush=True)

        for case_id, questions in pending:
            # 量化结果受同批文本影响。恢复时会跳过已完成的历史，不能复用那些历史的编码缓存。
            if embedding is not None and not shared_auxiliary:
                embedding.cache.clear()
            space = SpaceRef("evaluation", case_id)
            access = AccessContext("evaluation", case_id, frozenset({space}), frozenset({space}))
            directory = history_directory(args, case_id)
            archive = None
            async with AsyncExitStack() as stack:
                history = by_case[case_id][0]
                ordinal = {row[1]: i for i, row in enumerate(history)}
                if len(ordinal) != len(history):
                    raise ValueError("Duplicate source identity in evaluation history")
                engines = []
                candidate_model, formation_error, formation_calls, preparation_ms = None, None, 0, None
                formation_processors = {}
                formation_auxiliary = ([], [])
                formation_generation = []
                for profile in profiles:
                    if profile == args.baseline and getattr(args, "fast_from", None):
                        # 复用仅允许完整对照，逐题读取已核验的交付，不再创建对照引擎。
                        memory = None
                    elif profile in PUBLISHED_ARCHIVES:
                        memory = published
                    elif profile == "everos":
                        import httpx
                        from product_compare import EverOSMemory

                        product_client = await stack.enter_async_context(
                            httpx.AsyncClient(base_url=args.everos_url, timeout=600)
                        )
                        memory = EverOSMemory(product_client, args.everos_method, args.everos_limit, args.budget)
                        await memory.ingest(
                            [(f"{session}:{source_id}", speaker, at, text)
                             for session, source_id, at, speaker, text in history], 0
                        )
                    elif profile == configured.CONFIGURED:
                        if comparing:
                            saved = args.snapshots[case_id]["sdk"]
                            restore_tree(comparing, case_id, "sdk", saved["sha256"], directory)
                        transport = None
                        if args.candidate_http:
                            from dialogue_http import DialogueHTTP

                            transport = DialogueHTTP(access)
                        app, candidate_model, actual = await stack.enter_async_context(
                            configured.open_candidate(args, selection, embedding, client, checkpointed=not args.screen,
                                                      lifecycle=transport.open if transport else None,
                                                      storage_root=directory)
                        )
                        memory = transport or app.engine
                        if assembly is not None and fingerprint(actual) != fingerprint(assembly):
                            raise ValueError("Candidate assembly differs across histories or retries")
                        assembly = actual
                        if comparing and formation_identity(actual) != saved["writer"]:
                            raise ValueError("Different SDK formation configuration")
                        if comparing and native_archive and (
                            fingerprint(actual) != protocol["screening"]["source_candidate_assembly_sha256"]
                        ):
                            raise ValueError("Different SDK assembly from the verified native snapshot")
                        async def record_completion(event):
                            stats = formation_processors.setdefault(event.processor, {"runs": 0, "published": 0})
                            stats["runs"] += 1
                            stats["published"] += len(event.refs)

                        unsubscribe = app.engine.events.subscribe("processor.completed", record_completion)
                        preparing = perf_counter()
                        if gateway:
                            generation_start = len(gateway.audit)
                        if shared_auxiliary:
                            auxiliary_start = len(embedding.audit)
                            failure_start = len(embedding.transport_failures)
                        try:
                            if not comparing:
                                await ingest(memory, access, space, history, vectors=True)
                        except Exception as error:
                            formation_error = type(error).__name__
                        finally:
                            unsubscribe()
                        preparation_ms = (perf_counter() - preparing) * 1000
                        if exporting and formation_error is None:
                            snapshots[case_id] = {"sdk": freeze_sdk(args.output, case_id, directory, actual)}
                        formation_calls = candidate_model.calls
                        if gateway:
                            formation_generation = gateway.audit[generation_start:]
                        if shared_auxiliary:
                            formation_auxiliary = (embedding.audit[auxiliary_start:],
                                                   embedding.transport_failures[failure_start:])
                        if directory and formation_error is None:
                            archive = RecallArchive(app.engine.recall_strategy)
                            await save_history(directory, case_id, app.engine, access)
                    else:
                        engine, uses_vectors = profile_memory(profile, embedding, reranker, retrieval_model,
                                                              session_order=args.session_order,
                                                              evidence_plugin=args.evidence_plugin)
                        memory = await stack.enter_async_context(engine)
                        await ingest(memory, access, space, history, vectors=uses_vectors)
                    engines.append((profile, memory))
                originals = {row[1]: row for row in history} if selection else {}
                calls = (evaluate(case_id, q, engines, access, ordinal, originals,
                                  candidate_model, formation_error, directory, archive) for q in questions)
                if args.concurrency == 1:
                    for call in calls:
                        await call
                else:
                    await asyncio.gather(*calls)
            # 回执已持有按题切出的记录，及时释放该历史的客户端审计缓冲。
            if gateway:
                gateway.audit.clear()
            if shared_auxiliary:
                embedding.audit.clear()
                embedding.transport_failures.clear()

    async with AsyncExitStack() as resources:
        if history_jobs == 1:
            await worker(resources)
        else:
            async with asyncio.TaskGroup() as tasks:
                for _ in range(min(history_jobs, len(groups))):
                    tasks.create_task(worker(resources))
    if args.evidence_only:
        if len(existing) != len(selected) or any("error" in r["arms"][PRODUCT] for r in existing.values()):
            raise ValueError("Incomplete offline recall")
        return
    if native_archive:
        print(json.dumps({"attempted": len(existing), "context_ready": sum(
            "error" not in row["arms"][configured.CONFIGURED] for row in existing.values()),
            "planned": len(selected)}, ensure_ascii=False), flush=True)
        return
    valid = [row for row in existing.values() if jointly_valid(row, profiles)]
    print(json.dumps({"attempted": len(existing), "jointly_valid": len(valid),
                      "scores": {name: sum(row["arms"][name]["correct"] for row in valid)
                                 for name in profiles}}, ensure_ascii=False), flush=True)
    if not args.screen and len(valid) < 100:
        raise RuntimeError("Fewer than 100 jointly valid evaluations")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=("locomo", "longmemeval-s"), required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--omni", type=Path, required=True)
    parser.add_argument("--panels", type=Path, required=True)
    parser.add_argument("--split", choices=("dev", "holdout", "full"), default="dev")
    parser.add_argument("--freeze-only", action="store_true")
    parser.add_argument("--all-development-histories", action="store_true",
                        help="Run every eligible question from the original LoCoMo development histories")
    parser.add_argument("--reserve-from-panel", type=Path)
    parser.add_argument("--exclude-prefix", nargs=2, metavar=("PANEL", "COUNT"),
                        help="Also isolate against the attempted prefix of an interrupted holdout")
    parser.add_argument("--seed", default="best-memory-omni-v1")
    parser.add_argument("--count", type=int)
    parser.add_argument("--budget", type=int, default=48000)
    parser.add_argument("--limit", type=int, default=160)
    parser.add_argument("--selection-max-tokens", type=int, help="Shared passage selection output limit")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--history-jobs", type=int, default=1, help="Independent dialogue histories per process")
    parser.add_argument("--embedding-dir", type=Path)
    parser.add_argument("--shared-auxiliary", action="store_true",
                        help="Use the verified remote embedding and reranker manifest")
    parser.add_argument("--generation-gate", type=Path, help="Share the host's Qwen admission limit")
    parser.add_argument("--reranker-dir", type=Path)
    parser.add_argument("--everos-url")
    parser.add_argument("--everos-upstream", type=Path)
    parser.add_argument("--everos-method", choices=("hybrid", "agentic"), default="agentic")
    parser.add_argument("--everos-limit", type=int, default=20)
    parser.add_argument("--everos-embedding-dir", type=Path)
    parser.add_argument("--everos-reranker-dir", type=Path)
    parser.add_argument("--baseline", choices=(*PROFILES, *PUBLISHED_ARCHIVES), default="lexical")
    parser.add_argument("--published-archive", type=Path)
    parser.add_argument("--candidate", choices=(*PROFILES, configured.CONFIGURED), default="hybrid")
    parser.add_argument("--candidate-http", action="store_true", help="Call the configured SDK through loopback HTTP")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--base-url")
    parser.add_argument("--model")
    parser.add_argument("--evidence-only", action="store_true")
    parser.add_argument("--archive-for-native-answers", action="store_true",
                        help="Persist configured SDK contexts for a separate native product comparison")
    parser.add_argument("--development-prefix", type=int,
                        help="Archive only this many initial units of the frozen development pool")
    parser.add_argument("--evidence-plugin", choices=EVIDENCE_PROFILES)
    tiers.arguments(parser, passages=True)
    configured.arguments(parser)
    configured.add_json_retry_argument(parser)
    tiers.development_modes(parser)
    args = parser.parse_args()
    selection = configured.request(args)
    if bool(selection) != (args.candidate == configured.CONFIGURED):
        parser.error("Configured dialogue profile requires a candidate assembly")
    if args.candidate_http and not selection:
        parser.error("--candidate-http requires a configured SDK assembly")
    full_candidate = selection and args.split == "full" and not args.screen and args.baseline in PUBLISHED_ARCHIVES
    dev_candidate = args.split == "dev" and args.screen
    if args.archive_for_native_answers and (
        not dev_candidate or not selection or not args.local_archive or not args.shared_auxiliary
        or args.baseline != "lexical" or args.published_archive or args.evidence_only
        or args.reuse_control or args.fast_from
    ):
        parser.error("Native answer preparation requires a persistent shared-model development candidate")
    if args.candidate_json_retry_max_tokens is not None and (
        not args.archive_for_native_answers or args.compare_from
    ):
        parser.error("Candidate JSON retries require live development dialogue context archiving")
    if args.development_prefix is not None and (
        not args.archive_for_native_answers or args.screen != "dev-pool" or args.all_development_histories
        or not 1 <= args.development_prefix <= tiers.TIERS["dev-pool"][args.kind]
    ):
        parser.error("A dialogue prefix requires native context archiving from the frozen development pool")
    if selection and (args.evidence_only or args.concurrency != 1 or not (full_candidate or dev_candidate)):
        parser.error("Configured dialogue candidates require concurrency 1 and either a development screen "
                     "or a full run against a registered published archive")
    if args.shared_auxiliary and (not selection or not args.embedding_dir or args.passage_cache
                                  or args.baseline not in ("lexical", *PUBLISHED_ARCHIVES)):
        parser.error("Shared auxiliary evaluation requires a configured SDK and lexical or published control, "
                     "without E5 passage caching")
    if args.generation_gate and (not selection or not (args.generation_gate / "limit").is_file()):
        parser.error("A generation gate requires a configured online SDK candidate and an initialized gate")
    if args.history_jobs < 1 or (args.history_jobs > 1 and not (
            dev_candidate and args.shared_auxiliary and args.generation_gate and not args.candidate_http)):
        parser.error("Parallel histories require a gated development SDK run with shared auxiliary models")
    if args.evidence_plugin and (not args.screen or args.session_order or args.split != "dev"
                                 or args.candidate != PRODUCT or (not args.evidence_only
                                 and args.evidence_plugin not in PAIRED_EVIDENCE.values())):
        parser.error("Expected one supported SDK evidence experiment on the development split")
    if args.all_development_histories and (
        args.kind != "locomo" or args.split != "dev" or args.screen != "dev-pool"
        or args.count is not None or args.reserve_from_panel
    ):
        parser.error("Complete development histories require the original LoCoMo dev-pool without a question count")
    raw = json.loads(args.dataset.read_bytes())
    isolation = None
    if args.all_development_histories:
        data, keys, isolation = all_development_dialogues(raw, args.seed)
        args.count, splits = len(keys), {"dev": keys}
        args.published_case_order = [row["sample_id"] for row in raw]
    else:
        data = list(cases(args.kind, raw))
    if args.split == "full":
        if args.count is not None or args.reserve_from_panel:
            parser.error("Full replay uses all original questions without sampling or reserve exclusions")
        # 与抽样面板分离，保留官方历史、问题顺序和原始问题编号。
        keys = [(case, q[0]) for case, _, questions in data for q in questions]
        if len(keys) != len(set(keys)) or len(data) != len({case for case, _, _ in data}):
            raise ValueError("Ambiguous official history or question identity")
        args.count = len(keys)
        splits = {"full": keys}
    elif not args.all_development_histories:
        if args.count is None:
            args.count = 120
        splits = freeze_panel(args.kind, data, args.seed, args.count)
    if args.count < 100:
        raise ValueError("Panel must have at least 100 questions")
    panels = {"kind": args.kind, "dataset_sha256": digest(args.dataset), "seed": args.seed,
              "count": args.count, "panels": splits}
    if isolation is not None:
        panels["evidence_isolation"] = isolation
    if args.exclude_prefix and not args.reserve_from_panel:
        parser.error("Excluding a prefix requires a reserve panel")
    if args.reserve_from_panel:
        if args.kind != "longmemeval-s" or (args.split != "holdout" and not args.freeze_only):
            parser.error("The reserved panel is for LongMemEval-S holdout")
        previous = json.loads(args.reserve_from_panel.read_bytes())
        expected = dict(panels, count=previous["count"],
                        panels=freeze_panel(args.kind, data, args.seed, previous["count"]))
        if previous != json.loads(json.dumps(expected)):
            raise ValueError("Prior LongMemEval-S panel differs from the original protocol")
        reference = dict(previous["panels"])
        isolation = {"reference_panel_sha256": digest(args.reserve_from_panel),
                     "fingerprint": "nonempty-role-content-v1", "pool": "all-unused"}
        if args.exclude_prefix:
            path, count = Path(args.exclude_prefix[0]), int(args.exclude_prefix[1])
            interrupted = json.loads(path.read_bytes())
            if (interrupted["dataset_sha256"] != panels["dataset_sha256"]
                    or interrupted["evidence_isolation"]["reference_panel_sha256"] != isolation["reference_panel_sha256"]
                    or not 1 <= count <= len(interrupted["panels"]["holdout"])):
                raise ValueError("Invalid interrupted holdout prefix")
            reference["interrupted"] = interrupted["panels"]["holdout"][:count]
            isolation.update(excluded_panel_sha256=digest(path), excluded_prefix=count)
        panels["panels"], remaining = freeze_longmem_reserve(raw, reference, args.seed, args.count)
        panels["evidence_isolation"] = dict(isolation, eligible_holdout_questions=remaining)
    published_replay = None
    if (not args.freeze_only or full_candidate) and not args.evidence_only:
        if args.baseline in PUBLISHED_ARCHIVES:
            if not args.published_archive:
                parser.error("Published context replay requires the original release archive")
            published_replay = archive_protocol(args.baseline, args.published_archive, args.kind, panels["dataset_sha256"])
            published_replay["adapter_sha"] = digest(Path(__file__).with_name("published_contexts.py"))
        elif args.published_archive:
            parser.error("--published-archive requires a published replay baseline")
    if args.freeze_only and full_candidate:
        load_omni(args.omni)
        published_control(published_replay, args.published_archive, data, panels["panels"]["full"], args.budget)
    if args.panels.exists():
        if json.loads(args.panels.read_text()) != json.loads(json.dumps(panels)):
            raise ValueError("Frozen panel differs")
    else:
        atomic_json(args.panels, panels)
    if args.freeze_only:
        print(args.panels, digest(args.panels))
        return
    if not args.output or not args.model or (not args.evidence_only and not args.base_url):
        raise ValueError("Evaluation requires output and model configuration")
    if args.evidence_only and (not args.screen or args.reuse_control or args.candidate != PRODUCT):
        parser.error("Offline evidence diagnostics require a fresh SDK development screen")
    profiles = (args.candidate,) if args.evidence_only or args.archive_for_native_answers else (args.baseline, args.candidate)
    if args.baseline == PRODUCT:
        parser.error("Use recommended as the candidate")
    if args.baseline == args.candidate:
        raise ValueError("Choose distinct recall profiles")
    if ({PRODUCT, configured.CONFIGURED}.intersection(profiles)
            or any(p.startswith("hybrid") for p in profiles)) and args.embedding_dir is None:
        raise ValueError("Hybrid recall requires embedding")
    if RERANK_PROFILES.intersection(profiles) and args.reranker_dir is None:
        raise ValueError("Reranking requires reranker assets")
    everos = None
    if "everos" in profiles:
        if not all((args.everos_url, args.everos_upstream, args.everos_embedding_dir,
                    args.everos_reranker_dir)):
            raise ValueError("EverOS requires a native service and frozen asset paths")
        revision = subprocess.check_output(
            ["git", "-C", str(args.everos_upstream), "rev-parse", "HEAD"], text=True
        ).strip()
        if revision != "1406d94c90975cc8b97dc32695f68ac1f76ad68e":
            raise ValueError("Unexpected EverOS revision")
        if subprocess.check_output(
            ["git", "-C", str(args.everos_upstream), "diff", "--name-only"], text=True
        ).strip():
            raise ValueError("EverOS source is modified")
        everos = {
            "revision": revision, "url": args.everos_url, "method": args.everos_method,
            "limit": args.everos_limit,
            "embedding_manifest": digest(args.everos_embedding_dir / "manifest.json"),
            "reranker_manifest": digest(args.everos_reranker_dir / "manifest.json"),
            "adapter_sha": digest(Path(__file__).with_name("product_compare.py")),
        }
    selected = panels["panels"][args.split]
    if args.screen:
        features = {}
        for case_id, history, questions in data:
            length = sum(len(message[-1]) for message in history)
            for index, question, _, category, _ in questions:
                features[case_id, index] = (category, length, len(question))
        selected = tiers.sample(args, args.kind, [(tuple(k), *features[tuple(k)]) for k in selected])
        args.count = len(selected)
    protocol = {
        "evaluation": configured.evaluation(args, selection) if selection else evaluation(
                                 args.candidate, args.model, args.embedding_dir, args.budget, args.limit,
                                 overrides=(args.reranker_dir, args.selection_max_tokens,
                                            args.baseline not in PUBLISHED_ARCHIVES and args.baseline != "lexical")),
        "dataset": panels["dataset_sha256"], "panel": digest(args.panels), "split": args.split,
        "kind": args.kind, "seed": args.seed, "questions": args.count,
        "evidence_isolation": panels.get("evidence_isolation"),
        "engine_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "omni_commit": OMNI_REVISION, "runner_sha256": digest(Path(__file__)),
        "environment": {"host": platform.node(), "system": platform.system(), "python": platform.python_version()},
        "arm_order": ARM_ORDER, "cache_queries": False,
        "passage_cache_scope": "history" if PRODUCT in profiles or any(name.startswith("hybrid") for name in profiles) else None,
        "profiles": list(profiles), "everos": everos, "published_replay": published_replay,
        "planning": planning_protocol(profiles, args.model),
        "passage_selection": selection_protocol(profiles, args.model, max_tokens=args.selection_max_tokens),
        "term_windows": [name for name in profiles if name == TERM_WINDOWS],
        "passage_filters": {p: PASSAGE_FILTERS[p] for p in profiles if p in PASSAGE_FILTERS},
        "whole_passage_inputs": [p for p in profiles if p in WHOLE_PASSAGE_INPUTS],
        "proximity_planning": PROXIMITY_PROTOCOL if PROXIMITY in profiles else None,
        "ordered_overview": OVERVIEW if "ordered-overview" in profiles else None,
        "query_expansion": ({**QUERY_MODEL_RUNTIME, "model": args.model, "base_url": args.base_url}
                            if "hybrid-query-expanded" in profiles else None),
        "embedding_manifest": digest(args.embedding_dir / "manifest.json") if args.embedding_dir else None,
        "reranker_manifest": digest(args.reranker_dir / "manifest.json") if args.reranker_dir else None,
        "reranker_fusion_k": RERANK_FUSION_K if "hybrid-fused-rerank" in profiles else None,
        "span_coverage": SPAN_COVERAGE if SPAN_PROFILES.intersection(profiles) else None,
        "anchor_spans": [p for p in profiles if p == ANCHOR_SPANS],
        "lexical_spans": LEXICAL_SPANS if LEXICAL_SCORING.keys() & set(profiles) else None,
        "lexical_scoring": {p: LEXICAL_SCORING[p] for p in profiles if p in LEXICAL_SCORING},
        "span_rerank": SPAN_RERANK if "hybrid-span-rerank" in profiles else None,
        "windowed_rerank": WINDOWED_RERANK if "hybrid-windowed-rerank" in profiles else None,
        "model": args.model,
        "base_url": None if args.evidence_only else args.base_url, "answer_thinking": True, "answer_max_tokens": 8192,
        "judge_thinking": False, "judge_max_tokens": 512,
        "dialogue_exchanges": "request-runtime-output-sha256-v1",
        "budget": args.budget, "limit": args.limit, "concurrency": args.concurrency,
    }
    if args.history_jobs > 1:
        protocol["history_jobs"] = args.history_jobs
    if args.shared_auxiliary and args.screen and args.split == "dev":
        args.structured_timeout = configured.STRUCTURED_TIMEOUT
        protocol["structured_timeout_seconds"] = args.structured_timeout
    if args.shared_auxiliary:
        protocol["auxiliary_manifest"] = protocol["embedding_manifest"]
        protocol["auxiliary_transport"] = AUXILIARY_RETRY_POLICY
    if args.generation_gate:
        from generation_gate import GenerationGate

        protocol["generation_gate"] = GenerationGate(args.generation_gate).identity
    if args.candidate_http:
        protocol["candidate_transport"] = {"mode": "loopback-http", "layout": "timestamped_lines",
                                           "adapter_sha256": digest(Path(__file__).with_name("dialogue_http.py"))}
    if selection:
        protocol["candidate_delivery_recipe"] = {"format": omni_delivery.DELIVERY_RECIPE,
                                                  "adapter_sha256": digest(Path(omni_delivery.__file__))}
    if args.archive_for_native_answers:
        protocol["native_answer_archive"] = NATIVE_ANSWER_ARCHIVE
    args.control = tiers.bind(args, protocol, args.baseline)
    if args.evidence_only:
        protocol["screening"]["evidence_only"] = True
    asyncio.run(run(args, data, selected, protocol))
    if args.passage_cache:
        args.passage_cache.finish(args.output)


if __name__ == "__main__":
    main()
