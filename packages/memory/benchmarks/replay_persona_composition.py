"""用持久化的 Persona 开发回执固定候选，隔离比较一个组装插件。"""

import argparse
import asyncio
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path

from openai import APIError, AsyncOpenAI

from benchmark_order import candidate_first_questions
from best_memory import SpaceRef
from best_memory.openai_model import EmptyCompletionError
from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig, SourceProjectionComposer
from best_memory.plugins.retrieval.evidence_utility import EvidenceUtilityComposer, EvidenceUtilityConfig
from best_memory.plugins.retrieval.ranking import SourceProjectionRanker
from best_memory.plugins.retrieval.session import (
    RetainedNeighborComposer, RetainedNeighborConfig,
    SessionCohesionComposer, SessionCohesionConfig,
    SessionComposer, SessionConfig,
)
from configured_candidate import CONFIGURED, reference
from generation_gate import GenerationGate
from local_evaluation import write_json
import omni_dialogue as omni
from omni_delivery import delivery_recipe, render_context
import omni_persona as persona
from omni_persona_matched_memos import GATEWAY_AUDIT, Gateway, verified_gateway_calls
from omni_persona_memos import verify_answer
from paired_round_report import paired
from product_baseline import fingerprint
from replay_composition_archive import compose


BASELINE, UTILITY, PROJECTION = "budget.compose", "evidence_utility.compose", "source_projection.compose"
RANKED_EXCERPT = "ranked-excerpt"
COVERAGE_EXEMPT = "coverage-exempt"
SESSION_COHESION = "session_cohesion.compose"
PROJECTED_COHESION = "projected_session_cohesion"
RETAINED_ADJACENT = "retained_neighbor_adjacent"
UNIFIED_V2_DIALOGUE = "unified_v2_dialogue"
MEMOS_ARM = "memos-oss"
ANSWER_FIELDS = ("answer", "answer_exchange", "correct", "gateway", "requests")


def load_baseline_answers(path, protocol, questions):
    """复用同一冻结题单的基线响应，之后按本轮上下文重新核验每道题。"""
    plan_bytes = path.with_name("plan.json").read_bytes()
    answer_bytes = path.read_bytes()
    plan, saved = json.loads(plan_bytes), json.loads(answer_bytes)
    plan_sha = sha256(plan_bytes).hexdigest()
    expected = [(row["row_idx"], row["sha256"]) for row in questions]
    if (plan["scope"] != "composition-replay-development" or plan["protocol"] != protocol
            or saved["plan_sha256"] != plan_sha
            or [(row["row_idx"], row["sha256"]) for row in plan["questions"]] != expected
            or [row["row_idx"] for row in saved["rows"]] != [row_idx for row_idx, _ in expected]):
        raise ValueError("Baseline reuse requires a complete receipt for the same protocol and question archives")
    arms = [row["arms"][BASELINE] for row in saved["rows"]]
    if any(type(arm.get("correct")) is not bool or not arm.get("gateway") for arm in arms):
        raise ValueError("Baseline reuse requires valid grades and model receipts for all questions")
    proof = {"plan_sha256": plan_sha, "answers_sha256": sha256(answer_bytes).hexdigest(), "count": len(arms)}
    return {row["row_idx"]: arm for row, arm in zip(questions, arms, strict=True)}, proof


async def run(args):
    baseline_exempt = tuple(getattr(args, "baseline_coverage_exempt_layer", ()))
    baseline = BudgetComposer(CompositionConfig(coverage=True, coverage_exempt_layers=baseline_exempt))
    layer_coverage = CompositionConfig(
        coverage=True,
        coverage_exempt_layers=tuple(args.coverage_exempt_layer) or baseline_exempt,
    )
    if args.candidate == UTILITY:
        candidate = EvidenceUtilityComposer(EvidenceUtilityConfig(coverage=True))
        candidate_config = asdict(candidate.config)
        make_candidate = lambda app: candidate
    elif args.candidate == RANKED_EXCERPT:
        candidate = BudgetComposer(CompositionConfig(coverage=True, fit_min_chars=args.fit_min_chars))
        candidate_config = {**asdict(candidate.config), "locator": "term.window"}
        make_candidate = lambda app: candidate
    elif args.candidate == COVERAGE_EXEMPT:
        candidate = BudgetComposer(layer_coverage)
        candidate_config = asdict(layer_coverage)
        make_candidate = lambda app: candidate
    elif args.candidate == RETAINED_ADJACENT:
        rn_cfg = RetainedNeighborConfig(retain_percent=args.retain_percent)
        sess_cfg = SessionConfig(group_adjacent=True)
        delegate = BudgetComposer(layer_coverage) if (args.coverage_exempt_layer or baseline_exempt) else baseline
        candidate_config = {
            "retained_neighbor": asdict(rn_cfg),
            "session": asdict(sess_cfg),
            "delegate_config": asdict(delegate.config),
        }
        make_candidate = lambda app: SessionComposer(
            app.engine.store,
            RetainedNeighborComposer(app.engine.store, config=rn_cfg, delegate=delegate),
            config=sess_cfg,
        )
    elif args.candidate == UNIFIED_V2_DIALOGUE:
        cohesion_cfg = SessionCohesionConfig(
            max_sessions=args.cohesion_max_sessions,
            max_followups=args.cohesion_max_followups,
            max_session_chars=args.cohesion_max_session_chars,
            require_tool_result=True,
        )
        projector = SourceProjectionRanker(k=60)
        rn_cfg = RetainedNeighborConfig(retain_percent=args.retain_percent)
        sess_cfg = SessionConfig(group_adjacent=True)
        delegate = BudgetComposer(layer_coverage) if (args.coverage_exempt_layer or baseline_exempt) else baseline
        candidate_config = {
            "cohesion": asdict(cohesion_cfg),
            "source_projection": {"k": projector.k, "retain_derived": True, "restore_source_rank": True},
            "retained_neighbor": asdict(rn_cfg),
            "session": asdict(sess_cfg),
            "delegate_config": asdict(delegate.config),
        }
        make_candidate = lambda app: SessionComposer(
            app.engine.store,
            RetainedNeighborComposer(
                app.engine.store,
                config=rn_cfg,
                delegate=SourceProjectionComposer(
                    projector,
                    SessionCohesionComposer(app.engine.store, delegate, config=cohesion_cfg),
                    retain_derived=True,
                    restore_source_rank=True,
                ),
            ),
            config=sess_cfg,
        )
    elif args.candidate in (SESSION_COHESION, PROJECTED_COHESION):
        cohesion_cfg = SessionCohesionConfig(
            max_sessions=args.cohesion_max_sessions,
            max_followups=args.cohesion_max_followups,
            max_session_chars=args.cohesion_max_session_chars,
        )
        delegate = BudgetComposer(layer_coverage) if (args.coverage_exempt_layer or baseline_exempt) else baseline
        if args.candidate == SESSION_COHESION:
            candidate_config = {"cohesion": asdict(cohesion_cfg), "delegate_config": asdict(delegate.config)}
            make_candidate = lambda app: SessionCohesionComposer(app.engine.store, delegate, config=cohesion_cfg)
        else:
            projector = SourceProjectionRanker(k=60)
            candidate_config = {
                "k": projector.k, "retain_derived": True,
                "cohesion": asdict(cohesion_cfg), "delegate_config": asdict(delegate.config),
            }
            make_candidate = lambda app: SourceProjectionComposer(
                projector,
                SessionCohesionComposer(app.engine.store, delegate, config=cohesion_cfg),
                retain_derived=True,
            )
    else:
        delegate = BudgetComposer(layer_coverage) if (args.coverage_exempt_layer or baseline_exempt) else baseline
        candidate = SourceProjectionComposer(
            SourceProjectionRanker(), delegate,
            retain_derived=args.retain_derived,
            restore_source_rank=args.restore_source_rank,
        )
        candidate_config = {"k": candidate.projector.k, "delegate_config": asdict(delegate.config)}
        if args.retain_derived:
            candidate_config["retain_derived"] = True
        if args.restore_source_rank:
            candidate_config["restore_source_rank"] = True
        make_candidate = lambda app: candidate
    build_composers = lambda app: {BASELINE: baseline, args.candidate: make_candidate(app)}
    original = json.loads(args.contract.read_bytes())["protocol"]
    native_only = original.get("task_inputs") == persona.NATIVE_TASKS
    native, tasks = persona.inputs(args.root, published_contexts=not native_only)
    by_row = {task[0]["row_idx"]: task for task in tasks}
    archives = [(path, json.loads(path.read_bytes())) for path in args.questions]
    rows = [data["results"] for _, data in archives]
    keys = [(row["case"], row["index"]) for row in rows]
    if not archives or len({case for case, _ in keys}) != len(keys):
        raise ValueError("Replay expects a single frozen question per independent Persona history")
    fields = ("model", "answer_max_tokens", "omni_revision", "csv_sha256", "units_sha256")
    if (original["formal"] or type(original["answer_thinking"]) is not bool
            or any(original[field] != native[field] for field in fields)):
        raise ValueError("Replay requires the frozen Omni development and model protocol")
    protocol = {field: original[field] for field in (*fields, "answer_thinking", "budget", "limit", "endpoint_sha256")}
    seed = fingerprint(["frozen-composition-v1", sorted(keys)])
    first = candidate_first_questions(keys, seed)
    plan = {"scope": "composition-replay-development", "protocol": protocol, "seed": seed,
            "contract_sha256": omni.digest(args.contract),
            "composer_config": {BASELINE: asdict(baseline.config), args.candidate: candidate_config},
            "questions": [{"row_idx": row["row_idx"], "sha256": omni.digest(path),
                           "order": [args.candidate, BASELINE] if key in first else [BASELINE, args.candidate]}
                          for (path, _), row, key in zip(archives, rows, keys, strict=True)]}
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    if gate:
        if not (gate.directory / "limit").is_file():
            raise ValueError("The shared generation gate is not initialized")
        gate.metrics = args.output / "generation.jsonl"
        plan["generation_gate_sha256"] = gate.identity
    reused = {}
    if args.reuse_baseline:
        reused, plan["baseline_reuse"] = load_baseline_answers(args.reuse_baseline, protocol, plan["questions"])
    compare_memos = bool(getattr(args, "compare_memos", False))
    baseline_arm = MEMOS_ARM if compare_memos else BASELINE
    if compare_memos:
        if args.reuse_baseline:
            raise ValueError("--compare-memos cannot be combined with --reuse-baseline")
        plan["comparator"] = MEMOS_ARM
        plan["questions"] = [
            {"row_idx": row["row_idx"], "sha256": omni.digest(path),
             "order": [args.candidate, MEMOS_ARM] if key in first else [MEMOS_ARM, args.candidate]}
            for (path, _), row, key in zip(archives, rows, keys, strict=True)
        ]
    plan_file = args.output / "plan.json"
    if args.resume:
        if fingerprint(json.loads(plan_file.read_bytes())) != fingerprint(plan):
            raise ValueError("Resume plan differs from the frozen composition experiment")
    else:
        args.output.mkdir(mode=0o700)
        write_json(plan_file, plan)
    plan_sha = omni.digest(plan_file)
    records = []
    contexts = []
    for (path, data), archived in zip(archives, rows, strict=True):
        identity, history, query, options, label, _ = by_row[archived["row_idx"]]
        if (any(archived[k] != v for k, v in identity.items())
                or data["question"] != {"text": query, "options": options, "reference": label}):
            raise ValueError("Archived question differs from the frozen native inputs")
        original_arm = archived["arms"][CONFIGURED]
        space = SpaceRef("evaluation", identity["case"])
        deliveries = await compose(path, data, query, space, protocol, build_composers,
                                   overhead=lambda evidence, _: len(evidence.speaker) + 4)
        originals = {row[1]: row for row in persona.history(history)}
        arms, texts = {}, {}
        for name, (selected, ms) in deliveries.items():
            text, refs = render_context(selected, protocol["budget"], None, ref_name=reference)
            recipe = delivery_recipe(selected, refs, text, space, originals, protocol["budget"])
            if recipe is None:
                raise ValueError("Composed evidence cannot be independently rebuilt")
            arms[name] = {"context_sha256": sha256(text.encode()).hexdigest(), "candidate_delivery": recipe,
                          "context_chars": len(text), "composition_ms": ms,
                          "delivered": dict(Counter(row[0] for row in recipe))}
            texts[name] = text
        if (fingerprint(arms[BASELINE]["candidate_delivery"]) != fingerprint(original_arm["candidate_delivery"])
                or arms[BASELINE]["context_sha256"] != original_arm["context_sha256"]
                or texts[BASELINE] != data["context"]):
            raise ValueError("Baseline failed to reproduce the original SDK delivery")
        if not await verify_answer(protocol, query, options, label, texts[BASELINE], original_arm):
            raise ValueError("Original delivery lacks a validated native grade")
        if compare_memos:
            memos_saved = archived["arms"].get(MEMOS_ARM)
            if memos_saved is None:
                paired_file = path.parents[4] / "paired.json"
                if paired_file.is_file():
                    paired_doc = json.loads(paired_file.read_bytes())
                    matched = next(
                        (r for r in paired_doc.get("rows", ())
                         if r.get("row_idx") == identity["row_idx"] and r.get("case") == identity["case"]),
                        None,
                    )
                    if matched is not None:
                        memos_saved = matched.get("arms", {}).get(MEMOS_ARM)
            if (not isinstance(memos_saved, dict) or not isinstance(memos_saved.get("context"), str)
                    or not memos_saved["context"]
                    or sha256(memos_saved["context"].encode()).hexdigest() != memos_saved.get("context_sha256")):
                raise ValueError("Archived MemOS OSS delivery is missing or digest-mismatched")
            arms.pop(BASELINE)
            texts.pop(BASELINE)
            arms[MEMOS_ARM] = {
                "context_sha256": memos_saved["context_sha256"],
                "context_chars": len(memos_saved["context"]),
                "archived_correct": memos_saved.get("correct"),
            }
            texts[MEMOS_ARM] = memos_saved["context"]
        if reused:
            receipt = reused[identity["row_idx"]]
            if (receipt["context_sha256"] != arms[BASELINE]["context_sha256"]
                    or fingerprint(receipt["candidate_delivery"]) != fingerprint(arms[BASELINE]["candidate_delivery"])
                    or not verified_gateway_calls(receipt["gateway"], GATEWAY_AUDIT)
                    or not await verify_answer(protocol, query, options, label, texts[BASELINE], receipt)):
                raise ValueError("Reused baseline differs from the actual context or native grade")
            arms[BASELINE].update({key: receipt[key] for key in ANSWER_FIELDS})
            arms[BASELINE]["reused_baseline"] = True
        records.append({**identity, "arms": arms})
        contexts.append(texts)
    if not args.resume:
        write_json(args.output / "deliveries.json", {"plan_sha256": plan_sha, "rows": records})
    if not args.answer:
        return

    endpoint = os.environ["MODEL_ENDPOINT"]
    if sha256(endpoint.encode()).hexdigest() != protocol["endpoint_sha256"]:
        raise ValueError("Model endpoint differs from the archived contract")
    from personamem_v2.pm_responses import extract_choice_answer, pm_response

    finished = []
    answer_file = args.output / "answers.json"
    if args.resume:
        saved = json.loads(answer_file.read_bytes())
        finished = saved["rows"]
        if (saved["plan_sha256"] != plan_sha or len(finished) > len(records)
                or saved["summary"] != paired(finished, baseline_arm, args.candidate)):
            raise ValueError("Saved composition answers differ from the frozen checkpoint")
        for current, prior, texts in zip(records[:len(finished)], finished, contexts[:len(finished)], strict=True):
            _, _, query, options, label, _ = by_row[current["row_idx"]]
            if prior["row_idx"] != current["row_idx"] or prior["arms"].keys() != current["arms"].keys():
                raise ValueError("Saved composition answers are not a prefix of the frozen panel")
            for name, arm in prior["arms"].items():
                expected_arm = current["arms"][name]
                changed_reuse = expected_arm.get("reused_baseline") and (
                    arm.get("reused_baseline") is not True
                    or any(arm.get(key) != expected_arm[key] for key in ANSWER_FIELDS)
                )
                if (arm["context_sha256"] != expected_arm["context_sha256"]
                        or changed_reuse
                        or (type(arm.get("correct")) is bool) == ("error" in arm)):
                    raise ValueError("Saved composition answer differs from the replayed evidence")
                if "correct" in arm and (not arm["gateway"] or not verified_gateway_calls(arm["gateway"], GATEWAY_AUDIT)
                                         or not await verify_answer(protocol, query, options, label, texts[name], arm)):
                    raise ValueError("Saved composition grade or gateway response cannot be verified")

    async with AsyncOpenAI(base_url=endpoint, api_key=os.environ["BEST_MEMORY_API_KEY"],
                           timeout=180, max_retries=0) as client:
        for row, texts, entry in list(zip(records, contexts, plan["questions"], strict=True))[len(finished):]:
            _, _, query, options, label, _ = by_row[row["row_idx"]]
            for name in entry["order"]:
                if name == BASELINE and reused:
                    continue
                gateway = Gateway(client, protocol["model"], gate=gate)
                arm = row["arms"][name]
                requests = {}
                try:
                    answer, _ = await pm_response(omni.DialogueCall(gateway, protocol, arm, "answer", requests),
                                                   protocol["model"], texts[name], query, options)
                except (APIError, EmptyCompletionError, RuntimeError) as error:
                    arm["error"] = type(error).__name__
                else:
                    if not gateway.audit or not verified_gateway_calls(gateway.audit, GATEWAY_AUDIT):
                        raise ValueError("Composition answer lacks a verified model response")
                    arm.update(answer=answer, correct=extract_choice_answer(answer, label)[0])
                    await verify_answer(protocol, query, options, label, texts[name], arm)
                arm.update(gateway=gateway.audit, requests=requests)
            finished.append(row)
            write_json(answer_file, {"plan_sha256": plan_sha,
                       "summary": paired(finished, baseline_arm, args.candidate), "rows": finished})
            print(f"Native answer pairs {len(finished)}/{len(records)}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "contract", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--answer", action="store_true")
    parser.add_argument("--resume", action="store_true", help="Verify and resume a native answer checkpoint")
    parser.add_argument("--generation-gate", type=Path, help="Use the shared Qwen admission limit")
    parser.add_argument("--reuse-baseline", type=Path, help="Verify and reuse a completed baseline answer receipt")
    parser.add_argument("--compare-memos", action="store_true",
                        help="Pair candidate directly against the archived MemOS OSS delivery in the same native run")
    parser.add_argument(
        "--candidate",
        choices=(
            UTILITY, PROJECTION, RANKED_EXCERPT, COVERAGE_EXEMPT,
            SESSION_COHESION, PROJECTED_COHESION, RETAINED_ADJACENT, UNIFIED_V2_DIALOGUE,
        ),
        default=UTILITY,
    )
    parser.add_argument("--retain-derived", action="store_true", help="Keep derived candidates during source projection")
    parser.add_argument("--restore-source-rank", action="store_true",
                        help="Restore original cross-encoder source order after source projection")
    parser.add_argument("--coverage-exempt-layer", action="append", default=[],
                        help="Keep this layer independent of source coverage; may be repeated")
    parser.add_argument("--baseline-coverage-exempt-layer", action="append", default=[],
                        help="Match archived baseline coverage_exempt_layers (e.g. fact for qwen38-27b)")
    parser.add_argument("--fit-min-chars", type=int, default=256, help="Minimum for ranked excerpt candidates")
    parser.add_argument("--retain-percent", type=int, default=85, help="Retained prefix percentage for neighbor completion")
    parser.add_argument("--cohesion-max-sessions", type=int, default=8)
    parser.add_argument("--cohesion-max-followups", type=int, default=6)
    parser.add_argument("--cohesion-max-session-chars", type=int, default=4096)
    parser.add_argument("questions", nargs="+", type=Path)
    args = parser.parse_args()
    if args.resume and not args.answer:
        parser.error("Resume requires --answer")
    if args.candidate == RANKED_EXCERPT and args.fit_min_chars <= 0:
        parser.error("Ranked excerpts require a positive minimum")
    if args.retain_derived and args.candidate != PROJECTION:
        parser.error("Retaining derived candidates requires source projection")
    if args.restore_source_rank and args.candidate != PROJECTION:
        parser.error("Restoring source rank requires source projection")
    if args.candidate == COVERAGE_EXEMPT and not args.coverage_exempt_layer:
        parser.error("Select at least one layer to exempt from source coverage")
    if args.coverage_exempt_layer and not (
        args.candidate in (COVERAGE_EXEMPT, SESSION_COHESION, PROJECTED_COHESION, RETAINED_ADJACENT, UNIFIED_V2_DIALOGUE)
        or args.retain_derived
    ):
        parser.error("Layer exemptions require coverage-exempt or source projection with retained candidates")
    asyncio.run(run(args))
