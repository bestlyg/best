"""从原始历史重建开发面板的规划请求或完整无模型检索，不调用答题或规划模型。"""

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from best_memory import AccessContext, Source, SourceRef, SpaceRef, WaitFor
from best_memory.ports import PassageFilter
from best_memory.recall_session import RecallTrace
import official_memoryagentbench
import omni_dialogue
from best_memory.text import terms
from official_memoryagentbench import AGENTMEMORY, evidence_ranges, jointly_valid, render_context
from passage_choices import replay_passage_choice
from omni_dialogue import (
    MODEL_PASSAGE_OPTIONS, selection_protocol, WHOLE_PASSAGE_INPUTS, PASSAGE_FILTERS, PLANNER_FOCUS, PROXIMITY, PROXIMITY_PROTOCOL, SPAN_PROFILES, TERM_WINDOWS, digest, planning_protocol, profile_memory,
)
from onnx_embedding import LocalE5


def delivered(arm):
    """答题和判分失败时上下文已经交付，仍须独立核验检索结果。"""
    return "error" not in arm or arm["error_stage"] in ("answer", "judge")


class RequestProbe:
    """只在本次内存中核对请求指纹和摘录，不保存原文、问题或模型响应。"""

    def expect(self, expected):
        self.expected = expected
        self.visible = None

    async def complete_json(self, system, prompt, *, schema):
        serialized = json.dumps([system, prompt, schema], sort_keys=True, ensure_ascii=False)
        if self.visible is not None or hashlib.sha256(serialized.encode()).hexdigest() != self.expected:
            raise ValueError("Replayed planning request differs from receipt")
        self.visible = {t for text in json.loads(prompt)["evidence"] for t in terms(text)}
        # 只重建首次模型输入，不用虚构的响应执行第二轮检索。
        return {"query": None}


class PassageReplay:
    """仅重用与本次请求及响应指纹完全匹配的局部编号。"""

    def __init__(self):
        self.pending = []
        self.capture = None

    async def complete_json(self, system, prompt, *, schema):
        reply = replay_passage_choice(self.pending, system, prompt, schema)
        if self.capture is not None:
            selected = set(reply["ids"])
            self.capture.extend((p["text"], p["id"] in selected) for p in json.loads(prompt)["passages"])
        return reply


class FinalSelectionProbe(PassageFilter):
    """只统计最终筛选输入。扩展前的选择也验签，但不能算入候选覆盖。"""

    uses_model = True

    def __init__(self, delegate, decisions):
        self.delegate = delegate
        self.decisions = decisions

    async def select(self, query, passages):
        self.decisions.capture = []
        return await self.delegate.select(query, passages)


def check_shared_selection(left, right):
    """同一次检索只允许改变呈现次序，禁止两次模型选择伪装成单变量实验。"""
    if not delivered(left) or not delivered(right):
        return
    if (left["evidence_ranges"] != right["evidence_ranges"]
            or left.get("passage_decisions") != right.get("passage_decisions")
            or left["recall_stages"] != right["recall_stages"] or left["recall_ms"] != right["recall_ms"]
            or left["context_chars"] != right["context_chars"]
            or sorted(left["evidence"], key=int) != right["evidence"]):
        raise ValueError("Presentation comparison changed shared evidence")


class SpanReplay:
    """逐臂重建已交付的检索。规划输入对照只统计共同有效配对。"""

    def __init__(self, protocol, directory, *, full, selection_max_tokens=None):
        profiles = set(protocol["memory_profiles"].values())
        # 原生判分复核器重建 BM25 结果和 agentmemory 已保存的服务交付。
        expected = set(protocol["arms"]) - ({"bm25", AGENTMEMORY} if full else set())
        self.source_order = protocol.get("source_order_arm")
        bindings = {name: name for name in expected}
        if self.source_order is not None:
            left, right = protocol["arms"]
            if not full or self.source_order != right or right != left + "-source-order":
                raise ValueError("Invalid source order comparison")
            bindings[right] = left
        if (protocol["split"] not in (("dev", "holdout") if full else ("dev",))
                or protocol["shared_passage_prefix"] != official_memoryagentbench.shared_passage_prefix(profiles)
                or not expected or expected != set(protocol["memory_profiles"])
                or not profiles <= SPAN_PROFILES | {omni_dialogue.PRODUCT}
                or protocol["passage_selection"] != selection_protocol(
                    profiles, protocol["model"], max_tokens=selection_max_tokens
                )
                or protocol["whole_passage_inputs"] != sorted(profiles & WHOLE_PASSAGE_INPUTS)
                or protocol["passage_filters"] != {p: PASSAGE_FILTERS[p] for p in profiles if p in PASSAGE_FILTERS}
                or protocol["runner_sha"] != digest(Path(official_memoryagentbench.__file__))
                or protocol["omni_adapter_sha"] != digest(Path(omni_dialogue.__file__))
                or protocol["embedding_manifest"] != digest(directory / "manifest.json")):
            raise ValueError("Replay requires matching profiles, runner and E5 assets")
        if full:
            # 审计脚本可独立升级，实际导入的引擎必须来自运行时的冻结检出。
            import best_memory

            source = Path(best_memory.__file__).resolve().parent
            git = ["git", "-C", str(source)]
            if (protocol["memory_profiles"] != bindings or protocol["planning"] or protocol["reranker_manifest"]
                    or profiles & PLANNER_FOCUS.keys()
                    or protocol["term_windows"] != [name for name in profiles if name == TERM_WINDOWS]
                    or protocol.get("proximity_planning") != (PROXIMITY_PROTOCOL if PROXIMITY in profiles else None)
                    or subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != protocol["engine_commit"]
                    or subprocess.check_output([*git, "status", "--porcelain", "--", "."])):
                raise ValueError("Retrieval replay requires the frozen engine and deterministic span profiles")
        elif (not profiles <= PLANNER_FOCUS.keys()
              or protocol["planning_exchanges"] != "request-response-sha256-v1"
              or protocol["planning"] != planning_protocol(profiles, protocol["model"])
              or protocol["planning"]["max_rounds"] != 2):
            raise ValueError("Planning audit requires first-request planning profiles")
        self.sdk_options = {}
        if omni_dialogue.PRODUCT in profiles:
            expected_contract = omni_dialogue.evaluation(
                omni_dialogue.PRODUCT, protocol["model"], directory, protocol["budget"], protocol["limit"]
            )
            if "screening" in protocol:
                from product_baseline import PAIRED_EVIDENCE, SESSION_ORDER, development

                if not full or protocol["split"] != "dev" or protocol["screening"]["formal"]:
                    raise ValueError("SDK screening replay requires the development split")
                profile = protocol["evaluation"]["config"]["profile"]
                self.sdk_options = dict(session_order=profile == SESSION_ORDER,
                                        evidence_plugin=PAIRED_EVIDENCE.get(profile))
                expected_contract = development(expected_contract, **self.sdk_options)
            if protocol["evaluation"] != expected_contract:
                raise ValueError("Product evaluation fingerprint differs")
        self.full = full
        self.protocol = protocol
        self.embedding = LocalE5(directory, cache_queries=False)
        self.totals = {name: Counter() for name in protocol["memory_profiles"]}

    async def verify(self, case, chunks, queries, rows, *, passage_inputs=None):
        protocol = self.protocol
        if passage_inputs is not None and (not self.full or protocol["split"] != "dev"):
            raise ValueError("Passage diagnostics require full development replay")
        counts = Counter(t for text in chunks for t in terms(text)) if not self.full else Counter()
        space = SpaceRef("evaluation", case)
        scope = frozenset({space})
        access = AccessContext("evaluation", case, scope, scope)
        records = [Source(SourceRef(space, "inline", str(i), "1"), {"session": case, "ordinal": i},
                          "user", None, text) for i, text in enumerate(chunks)]
        if self.source_order is not None:
            left, right = protocol["arms"]
            for row in rows:
                check_shared_selection(row["arms"][left], row["arms"][right])
        if shared := protocol["shared_passage_prefix"]:
            for row in rows:
                a, b = (row["arms"][k] for k in protocol["arms"])
                if (delivered(a) and delivered(b)
                        and a["passage_decisions"][:shared] != b["passage_decisions"][:shared]):
                    raise ValueError("Paired passage decisions differ")
        for name, profile in protocol["memory_profiles"].items():
            probe = None if self.full else RequestProbe()
            decisions = PassageReplay() if profile in MODEL_PASSAGE_OPTIONS else None
            engine, _ = profile_memory(profile, self.embedding, None, decisions or probe, **self.sdk_options)
            if passage_inputs is not None and decisions is not None:
                *prefix, final = engine.recall_strategy.passage_filters
                engine.recall_strategy.passage_filters = (*prefix, FinalSelectionProbe(final, decisions))
                if profile in omni_dialogue.SUPPORT_REVIEW:
                    # 有补充才会复核。进入复核时重置统计，不能把两次选择的并集算作最终入选。
                    support = final.delegate
                    support.review_filter = FinalSelectionProbe(support.review_filter, decisions)
            if name == self.source_order:
                # 原生呈现按分块序号排序。独立用 SDK 的会话组装插件重建同一交付结果。
                from best_memory.plugins.retrieval.session import SessionComposer

                strategy = engine.recall_strategy
                strategy.composer = SessionComposer(engine.store, strategy.composer)
            async with engine as memory:
                await memory.observe(access, space, records, wait_for=WaitFor.INDEXED)
                for row in rows:
                    arm = row["arms"][name]
                    if self.full:
                        if not delivered(arm):
                            continue
                    elif not jointly_valid(row, protocol["arms"], protocol["primary_metric"]):
                        continue
                    query = queries[row["index"]]
                    if probe is not None:
                        exchange, = arm["planning_exchanges"]
                        probe.expect(exchange["request"])
                    if decisions is not None:
                        decisions.pending = list(arm["passage_decisions"])
                        decisions.capture = None
                    trace = RecallTrace()
                    hits = await memory.recall(access, query, protocol["budget"], limit=protocol["limit"], trace=trace,
                                               overhead=lambda _, i: len(f"Memory {i + 1}:\n\n") + 1)
                    if self.full:
                        if decisions is not None:
                            if decisions.pending:
                                raise ValueError("Unused passage decision")
                            self.totals[name].update(model_calls=len(arm["passage_decisions"]))
                        self.verify_delivery(arm, hits, trace)
                        if passage_inputs is not None and decisions is not None and decisions.capture:
                            # 只保留本段历史的临时材料，等官方评分复核完成后在检索之外统计。
                            passage_inputs[name, row["index"]] = decisions.capture
                        self.totals[name].update(verified=1)
                        continue
                    if probe.visible is None:
                        raise ValueError("Expected planning request was not made")
                    present = {t for t in terms(query) if counts[t]}
                    minimum = min((counts[t] for t in present), default=0)
                    rare = {t for t in present if counts[t] == minimum}
                    self.totals[name].update(
                        verified=1, with_terms=int(bool(present)), rare_visible=int(bool(rare & probe.visible)),
                        terms=len(present), visible_terms=len(present & probe.visible),
                    )
        self.embedding.cache.clear()

    def verify_delivery(self, arm, hits, trace):
        """同时核验检索阶段、引用顺序、原文区间和最终交付正文。"""
        if self.sdk_options and omni_dialogue.selection_digest(hits) != arm["selection_sha256"]:
            raise ValueError("Replayed SDK source versions differ from recorded selection")
        context, refs = render_context([(hit.ref.source_id, hit.text) for hit in hits], self.protocol["budget"])
        if (refs != arm["evidence"] or len(context) != arm["context_chars"]
                or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]
                or json.loads(json.dumps(evidence_ranges(hits, refs))) != arm["evidence_ranges"]
                or [list(stage) for stage in trace.stages] != arm["recall_stages"]):
            raise ValueError("Replayed retrieval differs from recorded delivery")


def replay_screen(root, directory, panel, *, references=False):
    """在原检出重算已结算的开发问答。每份历史独立建库，复核实际执行的 SDK 选材。"""
    from benchmark_order import check_arm_order
    from compare_screens import load_run, read_panel
    from development_passages import PassageCache
    from evaluate import native
    from merge_memoryagentbench_shards import regrade

    run, summary_sha = load_run(directory)
    cmd, _, arms = native(panel, root)
    doc, stats = read_panel(directory, run, panel, arms)
    p, rows = doc["protocol"], doc["rows"]
    if p["arms"] != list(arms) or p["memory_profiles"] != {omni_dialogue.PRODUCT: omni_dialogue.PRODUCT}:
        raise ValueError("Expected a paired MemoryAgentBench SDK run")
    check_arm_order(p["arm_order"], rows, p["screening"]["units"], p["arm_order_seed"], p["arms"])
    replay = SpanReplay(p, root / "models/multilingual-e5-small", full=True)
    if namespace := p["screening"].get("passage_cache"):
        cache = PassageCache(root / "receipts/development-passages")
        if cache.namespace != namespace:
            raise ValueError("Different development passage environment")
        replay.embedding.passage_cache = cache
    # 只向检索重放传入原始问题与官方分块，字面覆盖在交付和原生评分核对后统计。
    presence = {name: Counter() for name in arms} if references else None
    files = (Path(cmd[cmd.index(flag) + 1]) for flag in ("--upstream", "--config", "--dataset"))
    grades = regrade(p, rows, *files, planning_audit=replay, presence=presence)
    if (grades != sum("error" not in arm for row in rows for arm in row["arms"].values())
            or replay.totals[omni_dialogue.PRODUCT]["verified"] != sum(
                delivered(row["arms"][omni_dialogue.PRODUCT]) for row in rows)):
        raise ValueError("Incomplete retrieval or grade replay")
    return {"formal": False, "panel": panel, "commit": run["commit"], "summary_sha256": summary_sha,
            "receipt_sha256": stats["receipt_sha256"], "auditor_sha256": digest(Path(__file__)),
            "config_sha256": p["evaluation"]["config_sha256"], "retrieval": replay.totals,
            "verified_grades": grades, "reference_presence": presence}


if __name__ == "__main__":
    import argparse
    from evaluate import MAB

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--panel", choices=MAB, required=True)
    parser.add_argument("--reference-coverage", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = replay_screen(args.root, args.run_dir, args.panel, references=args.reference_coverage)
    with args.output.open("x") as stream:
        json.dump(result, stream, allow_nan=False, indent=2)
