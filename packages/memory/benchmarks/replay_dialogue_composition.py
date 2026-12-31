"""固定 LoCoMo 或 LongMemEval-S 的开发候选，离线比较证据组装。"""

import argparse
import asyncio
from collections import Counter
from dataclasses import asdict, replace
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import islice, zip_longest
import json
import os
from pathlib import Path
import tomllib

from best_memory import SourceRef, SpaceRef, config_from_mapping
from best_memory.config import merge_engine_config
from best_memory.plugin_registry import builtin_registry
from best_memory.presets import advanced_config
from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig, EvidenceComposer
from best_memory.plugins.retrieval.session import RetainedNeighborComposer, RetainedNeighborConfig
from auxiliary_models import SharedAuxiliaryModels
from benchmark_order import candidate_first_questions
from configured_candidate import CONFIGURED, reference
from local_evaluation import write_json
from omni_delivery import render_context, span_text
from omni_dialogue import OMNI_REVISION, cases, digest, load_omni
from omni_evidence_diagnostics import marked_longmem_messages
from product_baseline import MODEL, fingerprint, selection_digest
from product_report import timings
from replay_composition_archive import compose
from replay_omni_contexts import local_dialogue_context


CONFIGURED_COMPOSER = "configured_composer"
INCREASED_LIMIT = "increased_limit"


def archived_sdk(document):
    """读取 SDK 快照，或从官方配置复算并核验共享 Advanced 的实际装配。"""
    original = document["protocol"]["evaluation"]["config"]
    selection = original["candidate"]
    if selection.get("storage") != "local-per-history-v1":
        raise ValueError("Expected a frozen persistent SDK candidate")
    if "sdk" in original:
        if original["preset_sdk_sha256"] != fingerprint(original["sdk"]):
            raise ValueError("Different archived SDK settings")
        return original["sdk"]
    if selection["toml_sha256"] is not None:
        raise ValueError("Offline composition requires the archived preset or an unmodified official factory")
    assembly = document["candidate_assembly"]
    factory = Path(__file__).resolve().parents[1] / "examples/evaluation_candidate.py"
    if assembly["factory_sha256"] != digest(factory):
        raise ValueError("Different official shared factory")
    match selection["factory"]:
        case "examples.evaluation_candidate:advanced_with_shared_reranker":
            config = advanced_config(host_ranker=True, storage_root=Path("."))
            if assembly["settings_sha256"] != fingerprint(asdict(config)):
                # 只允许复算先前冻结的来源覆盖策略，最终仍核对完整装配摘要。
                config = advanced_config(host_ranker=True, coverage_exempt_layers=(), storage_root=Path("."))
        case "examples.evaluation_candidate:complete_with_shared_reranker":
            location = spec_from_file_location("archived_evaluation_candidate", factory)
            module = module_from_spec(location)
            location.loader.exec_module(module)
            # 只读取配置。离线回放不会启动此实例或调用宿主模型。
            config = module.complete_with_shared_reranker(
                embedding=SharedAuxiliaryModels(None, None), model=None, config_file=None, storage_root=Path("."),
            ).config
        case _:
            raise ValueError("Offline composition requires the archived preset or an official shared factory")
    sdk = asdict(config)
    if assembly["settings_sha256"] != fingerprint(sdk):
        raise ValueError("Different effective SDK settings")
    return sdk


def archived_budget(sdk):
    """按已核验的 SDK 装配定位预算组装器。"""
    bindings = {binding["name"]: binding for binding in sdk["bindings"]}
    recall = bindings[sdk["recall"]]
    select = bindings[recall["dependencies"]["composer"]]
    if (recall["plugin_id"] != "recall.pipeline" or select["plugin_id"] != "budget.compose"
            or select["dependencies"]):
        raise ValueError("Expected the archived preset budget composer")
    return CompositionConfig(**select["options"])


def offline_composer(sdk, config_bytes):
    """从正常 SDK 配置补丁中装配选材子图，数据层固定为本轮快照。"""
    patch = tomllib.loads(config_bytes.decode()) if config_bytes else {}
    config = config_from_mapping(merge_engine_config(sdk, patch))
    bindings = {binding.name: binding for binding in config.bindings}
    if len(bindings) != len(config.bindings):
        raise ValueError("Duplicate plugin binding")
    pipeline = bindings[config.recall]
    if pipeline.plugin_id != "recall.pipeline":
        raise ValueError("Offline composition requires a recall pipeline")
    name = pipeline.dependencies["composer"]
    composition_filters = tuple(pipeline.dependencies.get("composition_filters", ()))
    archived_config = config_from_mapping(sdk)
    archived_bindings = {binding.name: binding for binding in archived_config.bindings}
    archived_filters = tuple(archived_bindings[archived_config.recall].dependencies.get("composition_filters", ()))
    if archived_filters:
        # 归档起点在历史筛选之后。现有筛选可原样继承，但不能用裁剪后的候选复验策略替换。
        roots = set(archived_filters)
        checked = set()
        if archived_filters != composition_filters:
            raise ValueError("Archived candidates already passed different composition filters")
        while roots:
            key = roots.pop()
            before = archived_bindings[key]
            if bindings.get(key) != before:
                raise ValueError("Archived candidates already passed different composition filters")
            checked.add(key)
            for value in before.dependencies.values():
                roots.update(set((value,) if isinstance(value, str) else value) - checked)
        composition_filters = ()
    registry = builtin_registry()
    selected = {}

    def visit(key):
        if key == config.storage or key in selected:
            return
        binding = bindings[key]
        registered = registry.plugins.get(binding.plugin_id)
        if registered is None or registered[0].port not in {
            "composer", "excerpt", "locator", "overflow", "passage_filter", "passage_features",
        }:
            raise ValueError(f"Plugin {binding.plugin_id} cannot run in offline composition replay")
        selected[key] = binding
        for value in binding.dependencies.values():
            for dependency in (value,) if isinstance(value, str) else value:
                visit(dependency)

    for root in (name, *composition_filters):
        visit(root)
    if name == config.storage or {"replay_files", "replay_inline"} & (selected.keys() | {config.storage}):
        raise ValueError("Invalid offline composer or reserved archive binding")
    return name, tuple(selected.values()), config.storage, composition_filters


def measure(selected, refs, history, marks, *, uncovered=None):
    """组装后分别统计原文交付及带确切来源的派生证据中的逐字原话。"""
    visible = tuple(row for row in selected if reference(row.ref) in refs)
    delivered = {row.ref.source_id: row for row in visible if isinstance(row.ref, SourceRef)
                 and row.ref.connection_id == "inline" and row.ref.source_version == "1"}
    derived = [row for row in visible if not isinstance(row.ref, SourceRef)]
    counts = Counter()
    if marks - history.keys():
        counts["unresolved_questions"] = 1
    elif marks:
        for key in marks:
            item = delivered.get(key)
            raw = history[key][4]
            if item is None:
                counts["missing"] += 1
            else:
                ranges = [(span.start_char, span.end_char) for span in item.spans]
                if item.text != (span_text(raw, ranges) if ranges else raw):
                    raise ValueError("Delivered evidence differs from the official source version")
                if not ranges:
                    counts["full"] += 1
                    continue
                counts["partial"] += 1
            encoded = json.dumps(raw, ensure_ascii=False)
            if any(SourceRef(row.ref.space, "inline", key, "1") in row.sources
                   and (raw in row.text or encoded in row.text) for row in derived):
                counts["full_text_via_derived"] += 1
            elif uncovered is not None:
                uncovered.add(key)
        counts["marked_messages"] = len(marks)
        counts["annotated_questions"] = 1
        counts["questions_with_all_full"] = int(counts["full"] == len(marks))
        counts["full_text_available"] = counts["full"] + counts["full_text_via_derived"]
        counts["questions_with_all_full_text"] = int(counts["full_text_available"] == len(marks))
    else:
        counts["unannotated_questions"] = 1
    return dict(counts)


def archived_misses(archive, space, uncovered):
    """定位原版未完整交付的原话，仅使用候选名次与实际记录的选择原因。"""
    if not uncovered:
        return []
    stages = (archive.get("typescript") or {}).get("evidence_stages")
    if stages is not None:
        refs = {key: SourceRef(space, "inline", key, "1") for key in sorted(uncovered)}
        by_ref = {ref: [] for ref in refs.values()}
        for stage in stages:
            for item in stage["items"]:
                raw = item["ref"]
                if "source_id" not in raw:
                    continue
                ref = SourceRef(SpaceRef(**raw["space"]), raw["connection_id"], raw["source_id"],
                                raw["source_version"])
                if ref in by_ref:
                    by_ref[ref].append({
                        "stage": stage["name"], "rank": item["rank"],
                        "text_utf16_units": item["text_utf16_units"], "span_count": item["span_count"],
                    })
        return [{"reference": reference(ref), "stages": by_ref[ref]} for ref in refs.values()]
    candidates = archive.get("composition_candidates")
    if candidates is None:
        return [{"reference": reference(SourceRef(space, "inline", key, "1")), "candidates": None}
                for key in sorted(uncovered)]
    scope = asdict(space)
    rows = {key: [] for key in sorted(uncovered)}
    ranks = {}
    for rank, item in enumerate(candidates, 1):
        ref = item["ref"]
        key = ref.get("source_id")
        if (key in rows and ref["space"] == scope
                and ref["connection_id"] == "inline" and ref["source_version"] == "1"):
            decisions = []
            ranks[rank] = decisions
            rows[key].append({"input_rank": rank, "decisions": decisions})
    for decision in archive.get("composition_decisions", ()):
        if decision["input_rank"] in ranks:
            ranks[decision["input_rank"]].append({
                key: decision[key] for key in ("attempt", "selection_pass", "reason", "remaining", "delivered")
            })
    return [{"reference": reference(SourceRef(space, "inline", key, "1")), "candidates": candidates}
            for key, candidates in rows.items()]


def frozen_rows(document, prefix, *, allow_parallel=False):
    """验证已落盘的开发题序，按需接受多段历史分别推进。"""
    protocol = document["protocol"]
    rows = document["rows"]
    if prefix is None:
        if len(rows) != protocol["questions"]:
            raise ValueError("Expected a complete frozen dialogue development receipt")
        return rows
    screen = protocol.get("screening")
    if not screen or screen["formal"] or not 1 <= prefix <= len(rows) <= protocol["questions"]:
        raise ValueError("Expected a nonempty archived development prefix")
    planned = list(map(tuple, screen["units"]))
    groups = {}
    for key in planned:
        groups.setdefault(key[0], []).append(key)
    actual = [(row["case"], row["index"]) for row in rows]
    if allow_parallel and protocol.get("history_jobs", 1) > 1:
        # 并发写入按冻结题单排序，允许缺少其他历史的尾部题目。历史内部仍须逐题推进。
        counts = Counter(case for case, _ in actual)
        completed = {key for case, group in groups.items() for key in group[:counts[case]]}
        expected = [key for key in planned if key in completed]
    else:
        expected = [key for group in groups.values() for key in group][:len(rows)]
    if len(planned) != protocol["questions"] or len(set(planned)) != len(planned) or actual != expected:
        raise ValueError("The archived questions differ from the frozen execution prefix")
    return rows[:prefix]


async def run(receipt, dataset, min_chars, *, candidate="ranked_excerpt", retain_percent=90,
              composer_config=None, native_inputs=None, prefix=None, candidate_limit=None):
    """在原版交付逐字复现后，按实际入模预算比较候选，并保留异常分母。"""
    receipt_bytes = receipt.read_bytes()
    data = json.loads(receipt_bytes)
    protocol = data["protocol"]
    kind = protocol["kind"]
    if kind not in {"locomo", "longmemeval-s"} or protocol["split"] != "dev" or protocol["dataset"] != digest(dataset):
        raise ValueError("Expected a frozen dialogue development receipt")
    inputs = frozen_rows(data, prefix)
    sdk = archived_sdk(data)
    limits = {}
    if candidate_limit is not None and (candidate != INCREASED_LIMIT or type(candidate_limit) is not int
                                        or candidate_limit <= protocol["limit"]):
        raise ValueError("Expected a candidate item limit greater than the archived limit")
    if candidate == CONFIGURED_COMPOSER:
        graphs = {"baseline": offline_composer(sdk, None), candidate: offline_composer(sdk, composer_config)}
        options = {
            arm: {"root": name, "bindings": [asdict(binding) for binding in bindings], "store": store,
                  **({"composition_filters": list(filters)} if filters else {})}
            for arm, (name, bindings, store, filters) in graphs.items()
        }
        options[candidate]["config_sha256"] = sha256(composer_config).hexdigest()
    else:
        graphs = {}
        baseline = archived_budget(sdk)
        options = {"baseline": asdict(baseline)}
        if candidate == INCREASED_LIMIT:
            if candidate_limit is None:
                raise ValueError("Increased item limit requires a candidate limit")
            limits[candidate] = candidate_limit
            options["baseline"]["limit"] = protocol["limit"]
            options[candidate] = {**asdict(baseline), "limit": candidate_limit}

            def build_composers(app):
                composer = BudgetComposer(baseline)
                return {"baseline": composer, candidate: composer}
        elif candidate == "ranked_excerpt":
            if baseline.fit_min_chars or min_chars <= 0:
                raise ValueError("Ranked excerpts require an unmodified baseline and a positive minimum")
            excerpt = replace(baseline, fit_min_chars=min_chars)
            options[candidate] = asdict(excerpt)

            def build_composers(app):
                return {"baseline": BudgetComposer(baseline), candidate: BudgetComposer(excerpt)}
        elif candidate == "retained_neighbor":
            neighbor = RetainedNeighborConfig(retain_percent=retain_percent)
            options[candidate] = {**asdict(neighbor), "delegate": asdict(baseline)}

            def build_composers(app):
                return {"baseline": BudgetComposer(baseline),
                        candidate: RetainedNeighborComposer(app.engine.store, config=neighbor,
                                                            delegate=BudgetComposer(baseline))}
        else:
            raise ValueError("Unsupported composition candidate")
    raw = json.loads(dataset.read_bytes())
    originals = {entry["sample_id" if kind == "locomo" else "question_id"]: entry for entry in raw}
    histories = {case: (history, {q[0]: q for q in questions})
                 for case, history, questions in cases(kind, raw)}
    root = receipt.resolve().parent
    budget = protocol["budget"]
    rows = []
    seen = set()
    for row in inputs:
        case, index = row["case"], row["index"]
        identity = case, index
        if identity in seen:
            raise ValueError("Duplicate archived dialogue question")
        seen.add(identity)
        history, questions = histories[case]
        _, query, label, category, date = questions[index]
        if row["category"] != category:
            raise ValueError("Original question category differs")
        arm = row["arms"][CONFIGURED]
        summary = {"case": case, "index": index}
        rows.append(summary)
        if "error" in arm:
            summary["unavailable"] = "original_" + arm["error_stage"]
            continue
        expected = local_dialogue_context(receipt, row, arm, budget)
        if expected is None:
            summary["unavailable"] = "retention_blocked"
            continue
        path = root / "tasks" / receipt.stem / ("history-" + fingerprint(case)[:20]) / "questions" / (
            fingerprint(index)[:20] + ".json"
        )
        saved = json.loads(path.read_bytes())
        if saved["question"] != {"text": query, "reference": label, "date": date}:
            raise ValueError("Frozen source question differs from the archived request")
        if saved["recall"].get("archive_state") == "retention_blocked":
            summary["unavailable"] = "request_only_candidates"
            continue
        # 每个配置使用各自的插件子图，避免重名绑定或不同依赖互相覆盖。
        space = SpaceRef("evaluation", case)
        replay_args = (path, saved, query, space, protocol)

        def overhead(item, _):
            return (len(item.occurred_at.isoformat()) if item.occurred_at else 0) + len(item.speaker) + 4

        if graphs:
            deliveries = {}
            for variant, (binding, bindings, store, filters) in graphs.items():
                deliveries.update(await compose(
                    *replay_args, lambda app: {variant: app.runtime.get(binding, EvidenceComposer)}, overhead,
                    bindings=bindings, store_name=store, composition_filters={variant: filters},
                ))
        else:
            deliveries = await compose(*replay_args, build_composers, overhead, limits=limits)
        marks = (set(originals[case]["qa"][int(index)]["evidence"]) if kind == "locomo"
                 else marked_longmem_messages(originals[case], history))
        available = {entry[1]: entry for entry in history if entry[4]}
        arms = summary["arms"] = {}
        contexts = {}
        uncovered = set()
        for name, (selected, ms) in deliveries.items():
            context, refs = render_context(selected, budget, None, ref_name=reference)
            if native_inputs is not None:
                if any(item.request_only for item in selected):
                    raise ValueError("Temporary evidence cannot enter a frozen native replay")
                contexts[name] = context
            context_hash = sha256(context.encode()).hexdigest()
            if name == "baseline" and (context != expected or context_hash != arm["context_sha256"]
                                       or refs != arm["evidence"] or selection_digest(selected) != arm["selection_sha256"]):
                raise ValueError("Replayed baseline differs from the original dialogue delivery")
            delivered_refs = set(refs)
            coverage = measure(selected, delivered_refs, available, marks,
                               uncovered=uncovered if name == "baseline" else None)
            arms[name] = {"context_sha256": context_hash, "context_chars": len(context), "refs": refs,
                          "composition_ms": ms, "coverage": coverage,
                          "delivered_layers": dict(Counter(item.layer or "source" for item in selected
                                                           if reference(item.ref) in delivered_refs))}
        if (native_inputs is not None
                and arms["baseline"]["context_sha256"] != arms[candidate]["context_sha256"]):
            native_inputs.append((identity, questions[index], contexts,
                                  {name: {"context_sha256": arm["context_sha256"]} for name, arm in arms.items()}))
        before, after = (set(arms[key]["refs"]) for key in options)
        summary.update(added_refs=len(after - before), removed_refs=len(before - after),
                       baseline_uncovered=archived_misses(saved["recall"], space, uncovered))
    usable = [row["arms"] for row in rows if "arms" in row]
    coverage = {}
    for name in options:
        counts = Counter()
        for arms in usable:
            counts.update(arms[name]["coverage"])
        coverage[name] = {"messages": dict(counts), "composition_ms": timings(
            [arms[name]["composition_ms"] for arms in usable]
        )}
    return {"panel": kind, "scope": "frozen-development-prefix" if prefix is not None else "frozen-development-evidence",
            "answer_calls": 0, "receipt_sha256": sha256(receipt_bytes).hexdigest(), "dataset_sha256": protocol["dataset"],
            "planned": protocol["questions"], "replayed": len(rows),
            "valid": len(usable), "histories": len({row["case"] for row in rows if "arms" in row}),
            "changed": sum(arms["baseline"]["context_sha256"] != arms[candidate]["context_sha256"]
                           for arms in usable),
            "options": options,
            "coverage": coverage, "rows": rows}


async def native_comparison(args, inputs, result, candidate):
    """在完全相同的原生协议下重答所有实际交付改变的开发题。"""
    from answer_dialogue_limit import audit, run as answer
    from generation_gate import GenerationGate

    raw = args.receipt.read_bytes()
    source = json.loads(raw)["protocol"]
    if (not inputs or result["changed"] != len(inputs) or result["receipt_sha256"] != sha256(raw).hexdigest()
            or source["omni_commit"] != OMNI_REVISION or source["model"] != MODEL or not source.get("base_url")
            or not source.get("auxiliary_manifest")):
        raise ValueError("Expected changed inputs and the original shared native dialogue protocol")
    sampling = None
    if args.native_count is not None or args.native_exclude_receipt is not None:
        histories = set()
        exclude_sha = None
        if args.native_exclude_receipt is not None:
            raw_excluded = args.native_exclude_receipt.read_bytes()
            prior = json.loads(raw_excluded)
            if (prior["protocol"]["dataset"] != source["dataset"] or prior["protocol"]["kind"] != source["kind"]
                    or prior["protocol"]["split"] != "dev"):
                raise ValueError("Excluded histories must come from the same development dataset")
            histories = {row["case"] for row in prior["rows"]}
            exclude_sha = sha256(raw_excluded).hexdigest()
        groups = {}
        for item in inputs:
            case, _ = item[0]
            if case not in histories:
                groups.setdefault(case, []).append(item)
        eligible = sum(map(len, groups.values()))
        count = eligible if args.native_count is None else args.native_count
        if not 1 <= count <= eligible:
            raise ValueError("Native count must fit the eligible changed inputs")
        # 按历史轮流抽取。只读取已核验的请求及交付变化，成绩和题型不参与选择。
        spread = (item for wave in zip_longest(*groups.values()) for item in wave if item is not None)
        inputs = list(islice(spread, count))
        sampling = {"method": "changed-context-history-round-robin-v1", "eligible": eligible, "count": count,
                    "excluded_receipt_sha256": exclude_sha, "ordered_units_sha256": fingerprint([item[0] for item in inputs])}
    profiles = ("baseline", candidate)
    first = candidate_first_questions([unit for unit, *_ in inputs], source["seed"])
    ordered = [(unit, question, {name: contexts[name] for name in (profiles[::-1] if unit in first else profiles)}, pools)
               for unit, question, contexts, pools in inputs]
    protocol = {key: source[key] for key in ("kind", "model", "omni_commit", "budget", "limit",
                                           "answer_thinking", "judge_thinking", "answer_max_tokens", "judge_max_tokens")}
    endpoint_sha256 = fingerprint(source["base_url"])
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    protocol.update(formal=False, shared_gateway=True, concurrency=1, profiles=list(profiles),
                    artifact_sha256=result["receipt_sha256"], dataset_sha256=source["dataset"],
                    original_auxiliary_manifest=source["auxiliary_manifest"], frozen_cases=result["planned"],
                    replayed_cases=result["replayed"], driver_sha256=digest(Path(__file__)), options=result["options"],
                    generation_gate_sha256=gate.identity if gate else None)
    if sampling is not None:
        protocol["sampling"] = sampling
    memos_paths = getattr(args, "memos_retrieval", None) or ()
    if memos_paths:
        memos_contexts = {}
        memos_sources = []
        for path in memos_paths:
            raw_memos = path.read_bytes()
            doc = json.loads(raw_memos)
            mproto = doc.get("protocol", {})
            if (mproto.get("kind") != source["kind"] or mproto.get("dataset_sha256") != source["dataset"]
                    or mproto.get("budget") != source["budget"]):
                raise ValueError(f"MemOS retrieval protocol differs: {path}")
            memos_sources.append({"path": path.name, "sha256": sha256(raw_memos).hexdigest()})
            for row in doc.get("rows", ()):
                key = (row.get("case"), row.get("index"))
                ctx = row.get("context")
                if (not isinstance(ctx, str) or not ctx or len(ctx) > source["budget"]
                        or sha256(ctx.encode()).hexdigest() != row.get("context_sha256")):
                    continue
                if key in memos_contexts:
                    raise ValueError(f"Duplicate verified MemOS retrieval unit: {key}")
                memos_contexts[key] = (ctx, row["context_sha256"])
        matched = []
        for unit, question, contexts, pools in inputs:
            if unit not in memos_contexts:
                continue
            mctx, msha = memos_contexts[unit]
            matched.append((
                unit,
                question,
                {"memos-oss": mctx, candidate: contexts[candidate]},
                {"memos-oss": {"context_sha256": msha}, candidate: pools[candidate]},
            ))
        if not matched:
            raise ValueError("No verified MemOS retrieval contexts matched the replayed inputs")
        profiles = ("memos-oss", candidate)
        first = candidate_first_questions([unit for unit, *_ in matched], source["seed"])
        ordered = [(unit, question, {name: contexts[name] for name in (profiles[::-1] if unit in first else profiles)}, pools)
                   for unit, question, contexts, pools in matched]
        protocol.update(profiles=list(profiles), comparator="memos-oss", memos_retrievals=memos_sources,
                        matched_memos_cases=len(matched))
    official = load_omni(args.omni)
    if args.answer_native:
        endpoint = os.environ["MODEL_ENDPOINT"]
        if fingerprint(endpoint) != endpoint_sha256:
            raise ValueError("The model endpoint differs from the original dialogue protocol")
        if gate is not None:
            if not (gate.directory / "limit").is_file():
                raise ValueError("The shared generation gate is not initialized")
            gate.metrics = args.native_receipt.with_suffix(".generation.jsonl")
        await answer(args.native_receipt, ordered, protocol, official, endpoint, generation_gate=gate)
    return await audit(args.native_receipt, ordered, protocol, official, profiles=profiles,
                       endpoint_sha256=endpoint_sha256)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("receipt", "dataset", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--candidate", choices=("ranked_excerpt", "retained_neighbor"))
    profile.add_argument("--composer-config", type=Path)
    profile.add_argument("--candidate-limit", type=int, help="Only increase the candidate item limit")
    parser.add_argument("--fit-min-chars", type=int, default=256)
    parser.add_argument("--retain-percent", type=int, default=90)
    parser.add_argument("--prefix", type=int, help="Replay a completed development prefix from a copied receipt")
    native = parser.add_mutually_exclusive_group()
    native.add_argument("--answer-native", action="store_true")
    native.add_argument("--audit-native", action="store_true")
    parser.add_argument("--native-count", type=int, help="Select changed requests round-robin by history")
    parser.add_argument("--native-exclude-receipt", type=Path, help="Exclude entire histories from a prior development receipt")
    parser.add_argument("--native-receipt", type=Path)
    parser.add_argument("--omni", type=Path)
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--memos-retrieval", type=Path, action="append", default=[],
                        help="Verified MemOS OSS retrieval.json file(s) to pair directly against candidate")
    args = parser.parse_args()
    native_enabled = args.answer_native or args.audit_native
    if native_enabled and (args.native_receipt is None or args.omni is None):
        parser.error("Native replay requires --native-receipt and --omni")
    if args.memos_retrieval and not native_enabled:
        parser.error("--memos-retrieval requires --answer-native or --audit-native")
    if not native_enabled and (args.native_count is not None or args.native_exclude_receipt is not None):
        parser.error("Native sampling requires --answer-native or --audit-native")
    if (args.output.exists() or (native_enabled and args.output.resolve() == args.native_receipt.resolve())
            or (args.answer_native and args.native_receipt.exists())):
        parser.error("Expected a new output path")
    candidate = (INCREASED_LIMIT if args.candidate_limit is not None else CONFIGURED_COMPOSER if args.composer_config
                 else (args.candidate or "ranked_excerpt"))
    config = args.composer_config.read_bytes() if args.composer_config else None
    inputs = [] if native_enabled else None
    result = asyncio.run(run(args.receipt, args.dataset, args.fit_min_chars, candidate=candidate,
                             retain_percent=args.retain_percent, composer_config=config, native_inputs=inputs,
                             prefix=args.prefix, candidate_limit=args.candidate_limit))
    write_json(args.output, result)
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, ensure_ascii=False))
    if native_enabled:
        proof = asyncio.run(native_comparison(args, inputs, result, candidate))
        print(json.dumps(proof, ensure_ascii=False))
