"""核验 MemoryAgentBench 分片覆盖及同环境协议，汇总原生逐题判分。"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter, defaultdict
from contextlib import closing
from functools import lru_cache
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
from random import Random
import re
from statistics import fmean
from unittest.mock import patch

from best_memory.text import SPAN_SEPARATOR
from benchmark_order import check_arm_order
from configured_candidate import CONFIGURED, assembly_stats
from local_evaluation import read_archived_question
from memoryagentbench_memos import checkpoint_slice, read_reference, reference_inputs, reference_protocol
from memoryagentbench_summary import SUMMARY_METRIC, SavedSummaryJudge
from memoryagentbench_tree import TREE_PROFILES, SummaryJournal, build_tree
from official_memoryagentbench import (
    AGENTMEMORY, AGENTMEMORY_FILES, CONTINUOUS_METRICS, OFFICIAL_FILES, RECOMMENDATION_METRIC, UPSTREAM_REVISION,
    context_shard, jointly_valid, load_inputs,
    ANSWER_EXCHANGE, PUBLIC_CANDIDATE_DELIVERY, RAG_AGENT, SDK_RECALL_INPUT, native_grade, recommendation_protocol,
    load_official, official_conversation, official_full_panel, primary_metric, render_context,
)
from omni_dialogue import atomic_json, dialogue_digest, digest
from product_baseline import fingerprint
from project_sota import MEMOS
from paired_round_report import paired
from replay_planning import SpanReplay, delivered


def completed_checkpoint_end(units, rows, window):
    """Require a nonempty, contiguous start of the original planned scoring window."""
    start, stop, _ = window.indices(len(units))
    end = start + len(rows)
    keys = [(row["case"], row["index"]) for row in rows]
    if not start < end <= stop or keys != list(map(tuple, units[start:end])):
        raise ValueError("Scored rows differ from the completed prefix of the frozen evaluation window")
    return end


def merge(paths, panel, split, *, development_screen=False, completed_prefix=False):
    """只接受完整分片，或显式指定的开发筛选及其原生检索前缀。"""
    selected = json.loads(panel.read_text())["panels"][split]
    if development_screen and (split != "dev" or len(paths) != 1):
        raise ValueError("A development screen requires one unsharded development receipt")
    if completed_prefix and not development_screen:
        raise ValueError("A completed prefix requires a frozen development screen")
    varying = {"shard_count", "shard_index", "assigned_cases", "questions", "answer_receipt_sha"}
    count = len(paths)
    baseline, rows, receipts = None, {}, {}
    candidate = None
    scored_units = selected
    for path in paths:
        receipt = json.loads(path.read_text())
        protocol = receipt["protocol"]
        index = protocol["shard_index"]
        memos = protocol.get("memos", {})
        prefix, offset = memos.get("prefix_questions"), memos.get("prefix_offset", 0)
        if development_screen:
            screen = protocol.get("screening", {})
            units = screen.get("units", [])
            keys = set(map(tuple, units))
            if (screen.get("formal") is not False or screen.get("evidence_only") or not units
                    or len(keys) != len(units) or [unit for unit in selected if tuple(unit) in keys] != units):
                raise ValueError("Development screen differs from its frozen panel")
            selected = units
            scored_units = units
        window = checkpoint_slice(prefix, offset, len(selected))
        if prefix is not None or (completed_prefix and MEMOS in protocol["arms"]):
            if not development_screen or MEMOS not in protocol["arms"] or screen.get("tier") != "dev-pool":
                raise ValueError("Native MemOS checkpoints require explicit development regrading")
            scored_units = selected[window]
        if completed_prefix:
            end = completed_checkpoint_end(selected, receipt["rows"], window)
            scored_units = selected[offset:end]
        expected = context_shard(selected, count, index)
        expected_ids = set(map(tuple, scored_units if completed_prefix or prefix is not None else expected))
        actual = {(row["case"], row["index"]): row for row in receipt["rows"]}
        if (protocol["split"] != split or protocol["smoke"] or protocol["panel_sha"] != digest(panel)
                or protocol["shard_count"] != count or index in receipts
                or protocol["assigned_cases"] != list(dict.fromkeys(case for case, _ in expected))
                or protocol["questions"] != len(expected) or set(actual) != expected_ids
                or len(actual) != len(receipt["rows"]) or set(actual) & set(rows)):
            raise ValueError(f"Incomplete or incompatible evaluation shard: {path}")
        if protocol.get("arm_order") is not None:
            check_arm_order(protocol["arm_order"], receipt["rows"], selected, protocol["arm_order_seed"], protocol["arms"])
        if CONFIGURED in protocol["arms"]:
            contract = protocol["evaluation"]
            settings = contract["config"]
            if (contract["track"] not in ("configured", "development") or contract["schema"] != 2
                    or contract["commit"] != protocol["engine_commit"] or contract["config_sha256"] != fingerprint(settings)
                    or (settings["model"], settings["budget_chars"], settings["limit"], settings["host_embedding_sha256"])
                    != (protocol["model"], protocol["budget"], protocol["limit"], protocol["embedding_manifest"])):
                raise ValueError("Configured candidate does not match the frozen native evaluation")
            actual_candidate = assembly_stats(receipt)
            if candidate is not None and candidate != actual_candidate:
                raise ValueError("Configured candidate assembly differs across shards")
            candidate = actual_candidate
        common = {key: value for key, value in protocol.items() if key not in varying}
        if baseline is None:
            baseline = common
        elif common != baseline:
            raise ValueError(f"Evaluation shard uses a different protocol: {path}")
        rows.update(actual)
        receipts[index] = {"index": index, "receipt": str(path), "sha256": digest(path)}
        if "answer_receipt_sha" in protocol:
            receipts[index]["answer_receipt_sha"] = protocol["answer_receipt_sha"]
    if set(receipts) != set(range(count)) or set(rows) != set(map(tuple, scored_units)):
        raise ValueError("Missing evaluation shard identities")
    protocol = {**baseline, "questions": len(selected), "shards": [receipts[i] for i in range(count)],
                "merge_runner_sha": digest(Path(__file__))}
    if candidate is not None:
        protocol.update(candidate)
    if completed_prefix:
        protocol["completed_prefix"] = True
    return protocol, [rows[tuple(key)] for key in scored_units]


def continuous_summary(rows, baseline, candidate, metric):
    """汇总官方逐题连续评分，同时报告确定性配对 bootstrap 区间。"""
    valid = [row for row in rows if jointly_valid(row, (baseline, candidate), metric)]
    if not valid:
        return {"attempted": len(rows), "valid": 0, "invalid": len(rows)}
    values = {arm: [row["arms"][arm]["score"] for row in valid] for arm in (baseline, candidate)}
    differences = [right - left for left, right in zip(values[baseline], values[candidate], strict=True)]
    by_context = defaultdict(list)
    for row, difference in zip(valid, differences, strict=True):
        by_context[row["case"].split(":", 1)[0]].append(difference)
    clusters = list(by_context.values())
    random = Random(0)
    samples = sorted(fmean(value for cluster in random.choices(clusters, k=len(clusters)) for value in cluster)
                     for _ in range(10000)) if len(clusters) > 1 else []
    return {"attempted": len(rows), "valid": len(valid), "invalid": len(rows) - len(valid),
            "mean_scores": {arm: fmean(scores) for arm, scores in values.items()},
            "mean_paired_difference": fmean(differences), "wins": sum(x > 0 for x in differences),
            "losses": sum(x < 0 for x in differences), "ties": sum(x == 0 for x in differences),
            "bootstrap_95pct_interval": [samples[250], samples[9749]] if samples else None, "bootstrap_seed": 0,
            "bootstrap_unit": "context"}


def verify_context(arm, chunks, budget, limit):
    """按交付顺序回放原始字符区间，不依赖召回模型或保存的证据正文。"""
    refs, ranges = arm["evidence"], arm["evidence_ranges"]
    if len(refs) > limit or len(set(refs)) != len(refs) or set(refs) != set(ranges):
        raise ValueError("Unexpected evidence identities")
    candidates = []
    for ref in refs:
        if not ref.isdecimal() or not 0 <= int(ref) < len(chunks) or str(int(ref)) != ref or not ranges[ref]:
            raise ValueError("Invalid evidence reference")
        source = chunks[int(ref)]
        parts = []
        previous = -1
        for start, end in ranges[ref]:
            if type(start) is not int or type(end) is not int or not previous < start < end <= len(source):
                raise ValueError("Invalid evidence interval")
            parts.append(source[start:end])
            previous = end
        candidates.append((ref, SPAN_SEPARATOR.join(parts)))
    context, selected = render_context(candidates, budget)
    if (selected != refs or len(context) != arm["context_chars"]
            or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]):
        raise ValueError("Replayed evidence differs from delivered context")
    return context


def count_reference_presence(stats, rows, chunks, questions, queries, normalize, passage_inputs, delivery=None):
    """按连续区间检查参考文本是否出现。只保留汇总，不把答案传给召回或作答。"""
    corpus = [normalize(text) for text in chunks]
    for row in rows:
        if not jointly_valid(row, tuple(stats)):
            continue
        _, gold, _ = questions[row["index"]]
        targets = {normalize(text) for text in gold} - {""}
        if not targets:
            continue
        available = any(t in text for text in corpus for t in targets)
        # 问题或选项已提供的字面内容不能证明检索命中。保留所有题的原生得分，只拆分事后诊断。
        query = normalize(queries[row["index"]])
        in_query = any(t in query for t in targets)
        history_only = available and not in_query
        stages = {}
        for name, counts in stats.items():
            arm = row["arms"][name]
            # 不拼接分隔符两侧片段，不计格式化标题。
            archived = None if delivery is None else delivery.get((row["index"], name))
            pieces = archived if archived is not None else (
                chunks[int(ref)][start:end] for ref, spans in arm["evidence_ranges"].items() for start, end in spans
            )
            first_offset = None
            evidence_chars = 0
            for piece in map(normalize, pieces):
                if first_offset is None:
                    first_match = min((piece.find(target) for target in targets if target in piece), default=None)
                    if first_match is not None:
                        first_offset = evidence_chars + first_match
                evidence_chars += len(piece)
            visible = first_offset is not None
            if archived is not None and history_only and visible:
                # 仅对按实际入模顺序重建的正文计位置。区间之间的文本不会拼在一起匹配。
                quartile = 1 + 4 * first_offset // evidence_chars
                counts[f"history_only_visible_quartile_{quartile}"] += 1
                if not arm["correct"]:
                    counts[f"history_only_errors_quartile_{quartile}"] += 1
                    if arm.get("finish_reason") == "length":
                        counts[f"history_only_length_errors_quartile_{quartile}"] += 1
            stages[name] = {"visible": visible}
            counts.update(checked=1, in_history=int(available), in_query=int(in_query), visible=int(visible),
                          incorrect_when_visible=int(visible and not arm["correct"]),
                          history_only=int(history_only), history_only_visible=int(history_only and visible))
            if history_only and not arm["correct"]:
                counts["history_only_errors_visible" if visible else "history_only_errors_missing"] += 1
                if arm.get("finish_reason") == "length":
                    counts["history_only_length_errors_visible" if visible else "history_only_length_errors_missing"] += 1
            if passage_inputs and (name, row["index"]) in passage_inputs:
                matches = [picked for text, picked in passage_inputs[name, row["index"]]
                           if any(t in normalize(text) for t in targets)]
                stages[name].update(pool=bool(matches), selection=any(matches))
                counts.update(selection_checked=1, in_pool=int(bool(matches)), in_selection=int(any(matches)),
                              pool_not_selected=int(bool(matches) and not any(matches)),
                              selected_not_visible=int(any(matches) and not visible),
                              visible_without_selection_match=int(visible and not any(matches)))

        # 某侧没有选择器或未调用时，没有该阶段的可比观测，不能记作未命中。
        left, right = stats
        for stage in stages[left].keys() & stages[right].keys():
            for counts in stats.values():
                counts[f"{stage}_paired"] += 1
            if stages[left][stage] == stages[right][stage]:
                continue
            hit, miss = (left, right) if stages[left][stage] else (right, left)
            counts = stats[hit]
            counts[f"{stage}_exclusive"] += 1
            if row["arms"][hit]["correct"] != row["arms"][miss]["correct"]:
                outcome = "wins" if row["arms"][hit]["correct"] else "losses"
                counts[f"{stage}_exclusive_{outcome}"] += 1


def verified_inputs(protocol, upstream, config_path, dataset):
    """离线证据和答题复核共用官方文件、分词资源与完整开发抽样的校验。"""
    for name, expected in protocol["dependencies"].items():
        installed = version(name)
        if installed != expected:
            raise ValueError(f"MemoryAgentBench replay requires {name}=={expected}, found {installed}")
    if protocol.get("sdk_recall_input") not in (None, SDK_RECALL_INPUT):
        raise ValueError("Unknown SDK recall input receipt protocol")
    metric = protocol["primary_metric"]
    if metric == RECOMMENDATION_METRIC and protocol["recommendation"] != recommendation_protocol(dataset):
        raise ValueError("Recommendation scorer differs from receipt")
    files = OFFICIAL_FILES
    if AGENTMEMORY in protocol["arms"]:
        if protocol["agentmemory"]["adapter"] != "native-fact-write-and-rank-v1":
            raise ValueError("Unknown agentmemory reference protocol")
        files += AGENTMEMORY_FILES
    if metric == SUMMARY_METRIC:
        files += ("llm_based_eval/summarization_evaluate.py",)
        if protocol.get("judge_exchanges") not in (None, "prompt-response-sha256-v1"):
            raise ValueError("Unknown summary judge exchange protocol")
    config, cases = load_inputs(upstream, config_path, dataset)
    if (protocol["upstream_commit"] != UPSTREAM_REVISION or protocol["config"] != digest(config_path)
            or protocol["dataset"] != digest(dataset) or protocol["source"] != config["sub_dataset"]
            or protocol["answer_exchange"] != ANSWER_EXCHANGE or protocol["thinking"] is not False
            or protocol["temperature"] != 0 or protocol["generation_max_length"] != config["generation_max_length"]
            or protocol["evidence_ranges"] != "source-chars-v1" or metric != primary_metric(config["sub_dataset"])
            or any(protocol["official_files"][name] != digest(upstream / name) for name in files)):
        raise ValueError("Native grading inputs differ from the frozen protocol")
    if "screening" in protocol:
        from screen_sampling_audit import verify_draw

        screen = protocol["screening"]
        population = [((case, i), config["sub_dataset"], len(cases[case]["context"]),
                       len(cases[case]["questions"][i])) for case, i in official_full_panel(cases, "dev")["dev"]]
        verify_draw(screen, screen["panel"], population)
    official = load_official(upstream)
    if official[-1] != protocol["nltk_resources"]:
        raise ValueError("Tokenizer resources differ from the frozen protocol")
    return config, cases, official


def reuse_recommendation_matches(score):
    """在同一份冻结目录内复用上游匹配，保持原解析、距离并列顺序和评分公式。"""
    namespace = score.__globals__
    official_match = namespace["find_nearest_movie"]
    catalog = None
    previous = None
    exact = {}

    @lru_cache(maxsize=8192)
    def nearest(title):
        match = exact.get(title.lower())
        if match is not None:
            return {"movie_name": title, "min_edit_distance": 0, "nearest_movie": match}
        return official_match(title, catalog)

    def match(title, candidates):
        nonlocal catalog, previous
        if candidates is not previous:
            if catalog is None:
                catalog = list(candidates)
                # 上游从去重后的集合迭代顺序中取最先达到最小编辑距离的电影。
                for name in list(set(catalog)):
                    exact.setdefault(name.lower(), name)
            elif candidates != catalog:
                raise ValueError("Recommendation catalog changed during replay")
            previous = candidates
        return nearest(title).copy()

    def replay(output, answer, config):
        with patch.dict(namespace, find_nearest_movie=match):
            return score(output, answer, config)

    return replay


def regrade(protocol, rows, upstream, config_path, dataset, *, planning_audit=None, presence=None, local_receipt=None,
            memos_reference=None, completed_prefix=False, verify_bm25_request=False):
    """按历史加载官方问题和评分器，核对所有有判分的原始回答，不再次请求模型。"""
    metric = protocol["primary_metric"]
    capture = protocol.get("configured_delivery")
    shared_native = bool(protocol.get("agentmemory", {}).get("shared_runtime"))
    verify_bm25_request = verify_bm25_request or "bm25_control" in protocol
    if verify_bm25_request and (local_receipt is None or "bm25" not in protocol["arms"]):
        raise ValueError("Shared BM25 regrading requires the original request archive")
    if "configured_delivery" in protocol and (
        capture != PUBLIC_CANDIDATE_DELIVERY or CONFIGURED not in protocol["arms"] or protocol["split"] != "dev"
    ):
        raise ValueError("Unexpected configured delivery capture protocol")
    archived_presence = presence is not None and local_receipt is not None and CONFIGURED in protocol["arms"]
    captured_memos_presence = (presence is not None and MEMOS in protocol["arms"]
                               and set(protocol["arms"]) == {MEMOS, CONFIGURED}
                               and capture == PUBLIC_CANDIDATE_DELIVERY)
    replayed_presence = archived_presence or captured_memos_presence
    if presence is not None and (protocol["split"] != "dev" or metric != "substring_exact_match"
                                 or protocol.get("evidence_ranges") != "source-chars-v1"
                                 or (MEMOS in protocol["arms"] and not captured_memos_presence)
                                 or (not replayed_presence and {CONFIGURED, AGENTMEMORY}.intersection(protocol["arms"]))):
        raise ValueError("Reference diagnostics require development substring scoring and replayable delivery")
    config, cases, official = verified_inputs(protocol, upstream, config_path, dataset)
    if completed_prefix:
        screen = protocol.get("screening", {})
        if protocol.get("split") != "dev" or screen.get("formal") is not False or screen.get("evidence_only"):
            raise ValueError("A completed prefix requires a frozen development screen")
        if MEMOS not in protocol["arms"]:
            units = screen["units"]
            completed_checkpoint_end(units, rows, slice(len(units)))
    if MEMOS in protocol["arms"]:
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH

        pairs = [(row["case"], row["index"]) for row in rows]
        present = set(pairs)
        metadata = protocol["memos"]
        prefix, offset = metadata.get("prefix_questions"), metadata.get("prefix_offset", 0)
        screening = protocol.get("screening", {})
        units = screening.get("units", pairs)
        window = checkpoint_slice(prefix, offset, len(units))
        if prefix is not None or completed_prefix:
            subset = units[window]
            if screening.get("tier") != "dev-pool" or protocol["questions"] != len(units):
                raise ValueError("Native scores do not cover the frozen MemOS checkpoint")
            if completed_prefix:
                completed_checkpoint_end(units, rows, window)
            elif len(pairs) != len(subset) or present != set(map(tuple, subset)):
                raise ValueError("Native scores do not cover the frozen MemOS checkpoint")
            check_arm_order(protocol["arm_order"], rows, units, protocol["arm_order_seed"], protocol["arms"])
            selection = units
        else:
            selection = [key for key in units if tuple(key) in present]
        histories, queries = reference_inputs(cases, selection, config, official)
        path = memos_reference or (local_receipt.with_suffix(".memos") / "retrieval.json" if local_receipt else None)
        if path is None or metadata["queries"] != fingerprint([list(key) for key in list(queries)[window]]):
            raise ValueError("Native MemOS replay requires the original retrieval receipt and query order")
        memos_ready, memos_rejected, _, host = read_reference(
            path, reference_protocol(protocol), histories, queries, AuxiliaryModels.load(DEFAULT_PATH),
            expected_sha=metadata["retrieval_sha256"], prefix=prefix, offset=offset,
        )
        if host != metadata["host"] or host != protocol["execution_environment"]["host"]:
            raise ValueError("Native MemOS worker host differs from the frozen evaluation")
    module, normalize, format_chat, score, get_template, _ = official
    if metric == RECOMMENDATION_METRIC:
        score = reuse_recommendation_matches(score)
    system = get_template(config["sub_dataset"], "system", RAG_AGENT)
    grouped = defaultdict(list)
    for row in rows:
        if set(row["arms"]) != set(protocol["arms"]):
            raise ValueError("Unexpected evaluation arms")
        grouped[row["case"]].append(row)
    verified = 0
    for case, group in grouped.items():
        chunks, questions, queries = official_conversation(module, normalize, config, cases[case])
        if AGENTMEMORY in protocol["arms"]:
            from methods.agentmemory import parse_fact_lines

            native_facts = len(parse_fact_lines("".join(chunks)))
        summary_requests = {}
        passage_inputs = {} if presence is not None and planning_audit and planning_audit.full else None
        delivery = {} if replayed_presence else None
        if planning_audit is not None:
            asyncio.run(planning_audit.verify(case, chunks, queries, group, passage_inputs=passage_inputs))
        if "bm25" in protocol["arms"]:
            from rank_bm25 import BM25Okapi

            baseline = BM25Okapi([text.split() for text in chunks])
        for row in group:
            query, gold, qa_id = questions[row["index"]]
            collect_delivery = replayed_presence and jointly_valid(row, protocol["arms"], metric)
            saved = None
            if local_receipt is not None:
                history, _, saved = read_archived_question(local_receipt.resolve(), case, row["index"], row)
                if saved["question"]["raw"] != queries[row["index"]] or saved["question"]["text"] != query:
                    raise ValueError("Archived recall query or answer question differs from the official inputs")
            for name, arm in row["arms"].items():
                if "error" in arm and ("correct" in arm or "score" in arm):
                    raise ValueError("Failed evaluation arm cannot have a grade")
                if "error" in arm and arm["error_stage"] != "judge" and any(
                    key in arm for key in ("answer", "answer_exchange", "finish_reason")
                ):
                    raise ValueError("Unexpected answer before successful generation")
                if name == MEMOS:
                    key = (case, row["index"])
                    if key in memos_rejected and arm.get("error") != memos_rejected[key]:
                        raise ValueError("Native MemOS exclusion differs from the retrieval receipt")
                    if key in memos_ready and not delivered(arm):
                        raise ValueError("Missing delivered native MemOS retrieval")
                if not delivered(arm):
                    continue
                if name == CONFIGURED and protocol.get("sdk_recall_input"):
                    expected_query = hashlib.sha256(queries[row["index"]].encode()).hexdigest()
                    if (arm.get("recall_query_sha256") != expected_query
                            or (saved is not None and saved["recall"].get("recall_query_sha256") != expected_query)):
                        raise ValueError("SDK recall input digest differs from the official raw query")
                if name == "bm25":
                    # 从原问题和完整分块重算，防止保存的片段与指纹一致却偏离冻结的参照方法。
                    ranked = baseline.get_top_n(queries[row["index"]].split(), range(len(chunks)), n=protocol["limit"])
                    context, refs = render_context([(i, chunks[i]) for i in ranked], protocol["budget"])
                    if (refs != arm["evidence"] or len(context) != arm["context_chars"]
                            or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]):
                        raise ValueError("Recomputed BM25 evidence differs from receipt")
                    if collect_delivery:
                        delivery[row["index"], name] = [chunks[int(ref)] for ref in refs]
                if name == AGENTMEMORY:
                    texts = arm["native_retrieval"]
                    formation = arm["native_formation"]
                    if (not isinstance(texts, list) or len(texts) > protocol["limit"]
                            or any(not isinstance(text, str) or not text for text in texts)
                            or formation["facts"] != native_facts
                            or not 0 <= formation["superseded"] <= native_facts):
                        raise ValueError("Invalid native agentmemory result or write count")
                    context, refs = render_context(enumerate(texts), protocol["budget"])
                    if (refs != arm["evidence"] or len(context) != arm["context_chars"]
                            or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]):
                        raise ValueError("Replayed native agentmemory evidence differs from receipt")
                    if collect_delivery:
                        delivery[row["index"], name] = [texts[int(ref)] for ref in refs]
                elif name == MEMOS:
                    native = memos_ready[case, row["index"]]
                    text = native["context"]
                    context, refs = render_context([(0, text)] if text else [], protocol["budget"])
                    if (refs != arm["evidence"] or len(context) != arm["context_chars"]
                            or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]
                            or native["recall_query_sha256"] != arm["native_memos_query_sha256"]
                            or native["context_sha256"] != arm["native_memos_context_sha256"]):
                        raise ValueError("Replayed native MemOS retrieval differs from model input")
                    if collect_delivery:
                        delivery[row["index"], name] = [text] if refs else []
                elif name in TREE_PROFILES:
                    journal = SummaryJournal(protocol, case, summary_requests, saved=arm["summary_generations"])
                    candidates, lineage = asyncio.run(build_tree(case, chunks, protocol, journal, name))
                    context, refs = render_context(candidates, protocol["budget"])
                    if (lineage != arm["summary_lineage"] or refs != arm["evidence"]
                            or len(context) != arm["context_chars"]
                            or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]):
                        raise ValueError("Replayed summaries differ from delivered context")
                elif name == CONFIGURED:
                    if not 0 <= arm["context_chars"] <= protocol["budget"] or not arm.get("selection_sha256"):
                        raise ValueError("Missing configured candidate delivery metadata")
                    if not capture and "configured_delivery" in arm:
                        raise ValueError("Configured delivery capture is missing its protocol")
                    context = None
                    if capture:
                        texts, refs = arm["configured_delivery"], arm["evidence"]
                        if (not isinstance(texts, list) or len(texts) != len(refs) or len(refs) > protocol["limit"]
                                or len(refs) != len(set(refs))
                                or any(not isinstance(text, str) for text in texts)):
                            raise ValueError("Invalid configured delivery capture")
                        context, rendered = render_context(zip(refs, texts, strict=True), protocol["budget"])
                        if rendered != refs:
                            raise ValueError("Captured candidate context differs from receipt")
                    if saved is not None:
                        if capture and saved["context"][name] != context:
                            raise ValueError("Archived MemoryAgentBench request differs from receipt")
                        context = saved["context"][name]
                    if context is not None and (len(context) != arm["context_chars"]
                                                or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]):
                        raise ValueError("Captured candidate context differs from receipt")
                    if collect_delivery and saved is not None:
                        from audit_local_archive import history_db_path, read_only, reopen_evidence, verify_delivery_groups

                        verify_delivery_groups(saved["evidence"])
                        candidates = []
                        with closing(read_only(history_db_path(history))) as db:
                            for item in saved["evidence"]:
                                ref = item["ref"]
                                if ref["space"] != {"tenant_id": "evaluation", "space_id": case}:
                                    raise ValueError("Archived evidence belongs to a different history")
                                kind = "SourceRef" if "source_id" in ref else "MemoryRef"
                                candidates.append((fingerprint([kind, ref]), reopen_evidence(db, history, item).text))
                        rebuilt, rendered = render_context(candidates, protocol["budget"])
                        if rebuilt != context or rendered != arm["evidence"] or len(rendered) != len(candidates):
                            raise ValueError("Reopened candidate evidence differs from model input")
                        texts = [text for _, text in candidates]
                    if collect_delivery:
                        delivery[row["index"], name] = [
                            part for text in texts for part in text.split(SPAN_SEPARATOR)
                        ]
                else:
                    context = verify_context(arm, chunks, protocol["budget"], protocol["limit"])
                    if "screening" in protocol:
                        from product_baseline import PRODUCT, verify_source_selection

                        if name == PRODUCT:
                            sources = {key: chunks[int(key)] for key in arm["evidence"]}
                            verify_source_selection(arm, case, sources, protocol["evaluation"]["config"])
                if "error" in arm and arm["error_stage"] == "answer":
                    continue
                response_model = arm.get("answer_response_model")
                verify_native_request = shared_native or (name == "bm25" and verify_bm25_request)
                if (verify_native_request or "answer_response_model" in arm) and response_model != protocol["model"]:
                    raise ValueError("MemoryAgentBench answer returned a different model identity")
                # 判分失败也有有效答题记录，仍须核对原始问题、实际证据和回答的对应关系。
                if context is not None:
                    request = dict(model=protocol["model"], temperature=0,
                                   messages=format_chat(message=context + "\n" + query, system_message=system))
                    if saved is not None and (name in (CONFIGURED, MEMOS) or verify_native_request):
                        archived = {key: value for key, value in saved["requests"][name].items() if key != "usage"}
                        if (saved["context"][name] != context or archived != {
                            **request, "thinking": protocol["thinking"], "max_tokens": protocol["generation_max_length"],
                        }):
                            raise ValueError("Archived MemoryAgentBench answer request differs from official template")
                    if arm.get("answer_exchange") != dialogue_digest(
                        request, False, config["generation_max_length"], [arm["answer"], arm["finish_reason"]]
                    ):
                        raise ValueError("Answer exchange differs from receipt")
                if "error" in arm:
                    continue
                if metric == SUMMARY_METRIC:
                    judge = SavedSummaryJudge(arm, verify_exchanges="judge_exchanges" in protocol)
                    result = judge.score(arm["answer"], gold, cases[case]["metadata"]["keypoints"], qa_id)
                    if arm["score"] != result["score"] or arm["metrics"] != result["metrics"]:
                        raise ValueError("Native summary metrics differ from receipt")
                else:
                    result = native_grade(score, arm["answer"], gold, config, dataset)
                    key = "score" if metric == RECOMMENDATION_METRIC else "correct"
                    if (type(result[key]) is not type(arm[key]) or result[key] != arm[key]
                            or result["metrics"] != arm["metrics"]):
                        raise ValueError("Native evaluation grade differs from receipt")
                verified += 1
        if presence is not None:
            from utils.eval_other_utils import normalize_answer

            count_reference_presence(presence, group, chunks, questions, queries, normalize_answer, passage_inputs,
                                     delivery)
    return verified


def compare_plans(protocol, rows):
    """分开统计规划输入变化、模型输出变化、区间变化及纯呈现顺序变化。"""
    if protocol["planning_exchanges"] != "request-response-sha256-v1":
        raise ValueError("Unknown planning exchange protocol")
    counts = dict(different_requests=0, different_responses=0, changed_ranges=0,
                  order_only=0, changed_contexts=0, unchanged=0)
    arms = protocol["arms"]
    for row in rows:
        if not jointly_valid(row, arms, protocol["primary_metric"]):
            continue
        left, right = (row["arms"][name] for name in arms)
        requests, responses = [], []
        for arm in (left, right):
            rounds = sum(stage == "resolved" for stage, _ in arm["recall_stages"])
            exchanges = arm["planning_exchanges"]
            maximum = protocol["planning"]["max_rounds"]
            if not 1 <= rounds <= maximum or len(exchanges) != min(rounds, maximum - 1):
                raise ValueError("Planning exchanges differ from retrieval rounds")
            for pair in exchanges:
                if set(pair) != {"request", "response"} or not all(
                    isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) for value in pair.values()
                ):
                    raise ValueError("Invalid planning exchange fingerprint")
            requests.append([pair["request"] for pair in exchanges])
            responses.append([pair["response"] for pair in exchanges])
        # 输入变化与输出、交付变化可同时发生。不能因为上游变化就跳过交付一致性检查。
        request_changed = requests[0] != requests[1]
        response_changed = responses[0] != responses[1]
        ranges_changed = left["evidence_ranges"] != right["evidence_ranges"]
        order_only = not ranges_changed and left["evidence"] != right["evidence"]
        context_changed = left["context_sha256"] != right["context_sha256"]
        if context_changed and not (ranges_changed or order_only):
            raise ValueError("Identical ordered evidence produced different contexts")
        counts["different_requests"] += request_changed
        counts["different_responses"] += response_changed
        counts["changed_ranges"] += ranges_changed
        counts["order_only"] += order_only
        counts["changed_contexts"] += context_changed
        counts["unchanged"] += not (request_changed or response_changed or ranges_changed or order_only)
    return counts


def completion_stats(protocol, rows):
    """在共同有效分母内统计网关报告的终止原因，不改变判分或重试条件。"""
    totals = {name: Counter() for name in protocol["arms"]}
    for row in rows:
        if not jointly_valid(row, protocol["arms"], protocol["primary_metric"]):
            continue
        for name, arm in row["arms"].items():
            reason = arm.get("finish_reason")
            if not isinstance(reason, str) or not reason:
                raise ValueError("Missing completion finish reason")
            totals[name][reason] += 1
    return totals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", required=True, type=Path)
    parser.add_argument("--split", choices=("dev", "holdout"), required=True)
    parser.add_argument("--receipt", action="append", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--development-screen", action="store_true",
                        help="Regrade every question selected by one frozen development screen")
    parser.add_argument("--completed-prefix", action="store_true",
                        help="Regrade only the contiguous scores already committed within the frozen scoring window")
    parser.add_argument("--regrade", nargs=3, type=Path, metavar=("UPSTREAM", "CONFIG", "DATASET"))
    parser.add_argument("--memos-reference", type=Path, help="Original native MemOS retrieval.json used by the pair")
    parser.add_argument("--selection-max-tokens", type=int, help="Expected passage selection output limit")
    parser.add_argument("--reference-coverage", action="store_true",
                        help="Aggregate reference substring presence on regraded development pairs only")
    replay = parser.add_mutually_exclusive_group()
    replay.add_argument("--verify-planning-inputs", type=Path, metavar="E5_DIR")
    replay.add_argument("--verify-retrieval", type=Path, metavar="E5_DIR")
    args = parser.parse_args()
    directory = args.verify_planning_inputs or args.verify_retrieval
    if args.development_screen and not args.regrade:
        parser.error("A development screen requires official regrading")
    if args.completed_prefix and not args.development_screen:
        parser.error("A completed prefix requires --development-screen")
    if args.selection_max_tokens is not None and not args.verify_retrieval:
        parser.error("Checking the selection budget requires retrieval replay")
    if args.reference_coverage and (args.split != "dev" or not args.regrade):
        parser.error("Reference coverage requires --split dev and --regrade")
    if directory and not args.regrade:
        parser.error("Retrieval and planning verification require --regrade")
    if args.memos_reference and not args.regrade:
        parser.error("A native MemOS reference requires --regrade")
    inputs = [args.panel, *args.receipt, *(args.regrade or [])]
    if args.memos_reference:
        inputs.append(args.memos_reference)
    if args.output.resolve() in {path.resolve() for path in inputs}:
        parser.error("Merged output must differ from frozen panel and shard receipts")
    protocol, rows = merge(
        args.receipt, args.panel, args.split, development_screen=args.development_screen,
        completed_prefix=args.completed_prefix,
    )
    if args.completed_prefix and MEMOS in protocol["arms"] and not args.memos_reference:
        parser.error("A native MemOS completed prefix requires --memos-reference")
    if AGENTMEMORY in protocol["arms"] and (args.reference_coverage or args.verify_planning_inputs):
        parser.error("Native agentmemory supports --regrade and full SDK retrieval replay")
    presence = {name: Counter() for name in protocol["arms"]} if args.reference_coverage else None
    if args.regrade:
        audit = None
        if directory:
            audit = SpanReplay(protocol, directory, full=bool(args.verify_retrieval),
                               selection_max_tokens=args.selection_max_tokens)
        sdk = (protocol.get("evaluation", {}).get("config", {}).get("candidate") or {})
        local_receipt = (
            args.receipt[0] if args.development_screen and sdk.get("storage") == "local-per-history-v1" else None
        )
        protocol["verified_native_grades"] = regrade(
            protocol, rows, *args.regrade, planning_audit=audit, presence=presence,
            memos_reference=args.memos_reference, local_receipt=local_receipt, completed_prefix=args.completed_prefix,
        )
        if protocol.get("configured_delivery"):
            protocol["verified_configured_reader_inputs"] = sum(
                delivered(row["arms"][CONFIGURED]) and "answer_exchange" in row["arms"][CONFIGURED] for row in rows
            )
        if local_receipt is not None and MEMOS in protocol["arms"]:
            protocol["verified_memos_answer_requests"] = sum(
                delivered(row["arms"][MEMOS]) and "answer_exchange" in row["arms"][MEMOS] for row in rows
            )
        if audit is not None:
            protocol["planning_audit_sha"] = digest(Path(__file__).with_name("replay_planning.py"))
            protocol["retrieval_replay" if audit.full else "planning_inputs"] = audit.totals
        if "bm25" in protocol["arms"]:
            protocol["verified_bm25_retrievals"] = sum(delivered(row["arms"]["bm25"]) for row in rows)
    baseline, candidate = protocol["arms"]
    summary = (continuous_summary(rows, baseline, candidate, protocol["primary_metric"])
               if protocol["primary_metric"] in CONTINUOUS_METRICS
               else paired(rows, baseline, candidate))
    if presence is not None:
        summary["reference_presence"] = presence
    summary["finish_reasons"] = completion_stats(protocol, rows)
    if protocol.get("planning_exchanges") and all(
        protocol["memory_profiles"].get(name) in protocol["planning"]["focus_matches"] for name in protocol["arms"]
    ):
        summary["planning"] = compare_plans(protocol, rows)
    atomic_json(args.output, {"protocol": protocol, "rows": rows, "summary": summary})
    print(json.dumps(summary), flush=True)
    if args.development_screen:
        if not summary["valid"]:
            raise RuntimeError("No jointly valid evaluations in the development screen")
    elif summary["valid"] < 100:
        raise RuntimeError("Fewer than 100 jointly valid evaluations across complete shards")


if __name__ == "__main__":
    main()
