"""从原始对话区间与公开检索归档复原实际答题上下文，不调用模型或输出正文。"""

import argparse
import asyncio
from collections import Counter
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from best_memory import SourceRef, SpaceRef, TextChunk
from audit_local_archive import archived_omni_delivery, archived_omni_question
from configured_candidate import CONFIGURED, assembly_stats, full_dialogue_assembly, reference
import omni_delivery
from passage_choices import DeliverySelection
import omni_dialogue as runner
from paired_round_report import report
import published_contexts as published
from product_baseline import fingerprint


def from_history(arm, history, budget, *, preserve_order=False):
    """按原会话顺序和已记录区间组装正文，拒绝越界或不能复现的引用。"""
    refs = arm["evidence"]
    ranges = arm["evidence_ranges"]
    ordinal = {row[1]: i for i, row in enumerate(history)}
    if len(ordinal) != len(history) or len(refs) != len(set(refs)) or set(refs) != set(ranges):
        raise ValueError("Ambiguous source identities")
    items = []
    for ref in refs:
        _, _, at, speaker, text = history[ordinal[ref]]
        items.append(SimpleNamespace(ref=SimpleNamespace(source_id=ref), occurred_at=at,
                                     speaker=speaker, text=omni_delivery.span_text(text, ranges[ref])))
    context, selected = runner.render_context(items, budget, None if preserve_order else ordinal)
    if selected != refs:
        raise ValueError("Delivered source order or budget differs")
    return context


def check_delivery_subset(arms, name):
    """同一重排基线上的编号筛选只能移除证据，不能新增或改写原文。"""
    before = arms["hybrid-rerank"]["evidence_ranges"]
    after = arms[name]["evidence_ranges"]
    if any(before.get(ref) != spans for ref, spans in after.items()):
        raise ValueError("Delivery filter changed the original evidence")


class HistorySources:
    """会话排序只读取原始历史中本次候选的位置。"""

    def __init__(self, case, history, refs):
        space = SpaceRef("evaluation", case)
        self.sources = {row[1]: runner.history_source(space, i, row)
                        for i, row in enumerate(history) if row[1] in refs}

    async def source(self, ref):
        return self.sources[ref.source_id]


async def verify_delivery(protocol, case, history, query, name, arm):
    """从选择前的候选区间重建请求，在禁用模型的情况下核对交付区间。"""
    saved = arm["delivery"]
    if saved == {"calls": []} and not arm["evidence_ranges"]:
        return
    pool = saved["pool"]
    ranges = dict(pool)
    if not pool or len(pool) != len(ranges) or len(pool) > protocol["limit"]:
        raise ValueError("Invalid delivery pool")
    # 输入保留实际重排顺序，只有交给答题模型时才按时间排列。
    refs = [row[1] for row in history if row[1] in ranges]
    from_history({"evidence": refs, "evidence_ranges": ranges}, history, protocol["budget"])
    store = HistorySources(case, history, ranges)
    passages = {}
    for key, spans in pool:
        row = store.sources[key]
        passages[row.ref] = tuple(TextChunk(a, b, row.text[a:b]) for a, b in spans)
    policy = DeliverySelection(store, None, runner.DELIVERY_OPTIONS, runner.DELIVERY_PROFILES[name])
    with policy.bind({}, saved=saved):
        selected = await policy.select(query, passages)
    expected = ranges if selected is None else {
        ref.source_id: [[span.start_char, span.end_char] for span in spans] for ref, spans in selected.items()
    }
    if expected != arm["evidence_ranges"]:
        raise ValueError("Replayed delivery differs from presented evidence")


class SavedCall:
    """只在官方请求和已保存响应联合指纹一致时向上游返回原响应。"""

    def __init__(self, protocol, arm, stage, receipt=None):
        self.chat = SimpleNamespace(completions=self)
        self.receipt = receipt
        self.output = arm["judge_output" if stage == "judge" else "answer"]
        self.expected = arm[stage + "_exchange"]
        self.thinking = protocol[stage + "_thinking"]
        self.max_tokens = protocol[stage + "_max_tokens"]
        self.verified = False

    async def create(self, **kwargs):
        if runner.dialogue_digest(kwargs, self.thinking, self.max_tokens, self.output) != self.expected:
            raise ValueError("Official dialogue exchange differs from receipt")
        if self.receipt is not None:
            request = dict(kwargs, max_tokens=self.max_tokens,
                           extra_body={"chat_template_kwargs": {"enable_thinking": self.thinking}})
            if (self.receipt["request_sha256"] != fingerprint(request)
                    or self.receipt["verified_response"] is not True
                    or self.receipt["response_model"] != kwargs["model"]):
                raise ValueError("Official dialogue request differs from the verified gateway receipt")
        self.verified = True
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.output))])


def answer_and_judge_receipts(arm):
    """读取答题和裁判最终一次请求，跳过先发生的召回调用以及重试。"""
    records = arm["generation_audit"]
    judge_calls = arm.get("judge_calls", 0)
    if not arm["answer_calls"] or len(records) < arm["answer_calls"] + judge_calls:
        raise ValueError("Incomplete native dialogue gateway receipts")
    return records[-judge_calls - 1], records[-1] if judge_calls else None


async def verify_grade(protocol, official, question, context, arm, *, gateway_receipts=False):
    """使用原始问题、重建的上下文及官方解析器核对答案和布尔判分。"""
    locomo_response, locomo_grade, lme_response, lme_grade = official
    _, query, gold, _, date = question
    model = protocol["model"]
    grade = locomo_grade if protocol["kind"] == "locomo" else lme_grade
    answer = arm["answer"]
    answer_receipt, judge_receipt = answer_and_judge_receipts(arm) if gateway_receipts else (None, None)
    if context is not None:
        client = SavedCall(protocol, arm, "answer", answer_receipt)
        actual, _ = (await locomo_response(None, client, model, context, query) if protocol["kind"] == "locomo"
                     else await lme_response(client, model, context, query, date))
        if not client.verified or actual != answer:
            raise ValueError("Official dialogue answer differs from receipt")
    # 请求超时没有裁判返回。已收到正文的失败必须重放官方解析，不能只信任错误标记。
    if "error" in arm and "judge_output" not in arm and "judge_exchange" not in arm:
        return
    judge = SavedCall(protocol, arm, "judge", judge_receipt)
    try:
        correct = await grade(judge, model, query, gold, answer, asyncio.Semaphore(1))
    except ValueError as error:
        if judge.verified and arm.get("error") == type(error).__name__:
            return
        raise ValueError("Official dialogue judge failure differs from receipt") from None
    if not judge.verified or "error" in arm or correct is not arm["correct"]:
        raise ValueError("Official dialogue grade differs from receipt")


async def audit(receipt, panels, dataset, omni, archive, selection_max_tokens=None, published_development=False,
                configured_development=False):
    """验证整份配对回执的面板、运行器和输入指纹，只输出共同有效计数。"""
    doc = json.loads(receipt.read_bytes())
    protocol = doc["protocol"]
    assembly_sha = None
    if published_development or configured_development:
        from benchmark_order import check_arm_order

        screen = protocol.get("screening", {})
        if (protocol["split"] != "dev" or not screen or screen["formal"] or screen.get("evidence_only")
                or screen["initial_state"] != ("pre-recall-snapshot" if screen.get("development_mode") == "compare"
                                               else "empty")):
            raise ValueError("Expected a fresh online development screen")
        if published_development and (not protocol["published_replay"] or not archive):
            raise ValueError("Expected a published-context development screen")
        if configured_development:
            contract = protocol["evaluation"]
            config = contract["config"]
            if screen.get("development_mode") == "fast":
                from evaluation_tiers import verify_reuse
                verify_reuse(protocol, doc["rows"], protocol["profiles"][0], {})
                if (screen.get("reused") != len(doc["rows"])
                        or screen.get("control_receipt_sha256") != screen["source_receipt_sha256"]):
                    raise ValueError("Incomplete cached dialogue control")
            elif screen.get("reused"):
                raise ValueError("Unexpected cached dialogue control")
            candidate_profiles = protocol["profiles"] if protocol.get("native_answer_archive") else protocol["profiles"][1:]
            if (candidate_profiles != [CONFIGURED] or contract["track"] != "development"
                    or contract["config_sha256"] != fingerprint(config) or contract["commit"] != protocol["engine_commit"]
                    or config["candidate"].get("storage") != "local-per-history-v1"
                    or (config["model"], config["budget_chars"], config["limit"], config["host_embedding_sha256"])
                    != (protocol["model"], protocol["budget"], protocol["limit"], protocol["embedding_manifest"])):
                raise ValueError("Expected a persistent SDK development candidate")
            assembly_sha = assembly_stats(doc)["candidate_assembly_sha256"]
            if protocol.get("native_answer_archive") and screen.get("development_mode") == "compare":
                if (screen.get("source_candidate_assembly_sha256") != assembly_sha
                        or any(row["formation_calls"] for row in doc["rows"])):
                    raise ValueError("Native snapshot replay changed assembly or repeated formation")
        check_arm_order(protocol["arm_order"], doc["rows"], screen["units"], protocol["seed"], protocol["profiles"])
    else:
        if "screening" in protocol:
            raise ValueError("Development screens require their own audit")
        report(receipt, *protocol["profiles"], panels)
        if CONFIGURED in protocol["profiles"]:
            assembly_sha = full_dialogue_assembly(doc)["candidate_assembly_sha256"]
    counts = await replay_rows(doc, panels, dataset, omni, archive, selection_max_tokens, local_receipt=receipt)
    if not configured_development and counts["valid"] < 100:
        raise ValueError("Fewer than 100 jointly valid dialogue pairs")
    result = {"receipt_sha256": runner.digest(receipt), "auditor_sha256": runner.digest(Path(__file__)), **counts}
    if assembly_sha is not None:
        result["candidate_assembly_sha256"] = assembly_sha
    if configured_development and protocol.get("auxiliary_manifest"):
        result.update(verify_shared_models(receipt.parent / "auxiliary/manifest.json", doc))
    return result


def verify_shared_models(manifest, document):
    """按归档的实际请求与收件核验共享辅助模型及生成网关。"""
    from auxiliary_models import AUXILIARY_RETRY_POLICY, AuxiliaryModels

    protocol = document["protocol"]
    if (runner.digest(manifest) != protocol["auxiliary_manifest"]
            or protocol["auxiliary_manifest"] != protocol["embedding_manifest"]
            or protocol["auxiliary_transport"] != AUXILIARY_RETRY_POLICY):
        raise ValueError("Shared auxiliary model manifest differs from the recorded protocol")
    spec = AuxiliaryModels(**json.loads(manifest.read_bytes())["configuration"])
    candidates = [row["arms"][CONFIGURED] for row in document["rows"]]
    received = [record for arm in candidates for record in arm["auxiliary_audit"]]
    roles = spec.verified_roles(received)
    formation, online = [], []
    for row in document["rows"]:
        for name, arm in row["arms"].items():
            calls = arm["generation_audit"]
            expected = arm.get("answer_calls", 0) + arm.get("judge_calls", 0)
            if name == CONFIGURED:
                prepared = arm["formation_generation_audit"]
                if len(prepared) != row["formation_calls"]:
                    raise ValueError("Different number of background requests")
                formation.extend(prepared)
                expected += row["recall_calls"]
            if len(calls) != expected and "error" not in arm:
                raise ValueError("Different number of online requests")
            if name == CONFIGURED or protocol.get("screening", {}).get("development_mode") != "fast":
                online.extend(calls)
    if any(call["model"] != protocol["model"] or call["temperature"] != 0 or call["top_p"] != 1
           or (call["verified_response"] and call["response_model"] != protocol["model"])
           for records in (formation, online) for call in records):
        raise ValueError("Different shared generation contract")
    return {
        "auxiliary_requests": dict(Counter(call["role"] for call in received)),
        "auxiliary_verified_roles": sorted(roles),
        "auxiliary_transport_failures": sum(len(arm["auxiliary_transport_failures"]) for arm in candidates),
        "formation_generation_requests": len(formation),
        "verified_formation_generation": sum(call["verified_response"] for call in formation),
        "online_generation_requests": len(online),
        "verified_online_generation": sum(call["verified_response"] for call in online),
    }


def local_dialogue_context(receipt, row, arm, budget):
    """从运行时实际使用的 SQLite 和文件正文重建派生证据与答题上下文。"""
    directory, saved = archived_omni_question(receipt, row["case"], row["index"])
    if saved.get("archive_state") == "retention_blocked":
        if saved != {"index": row["index"], "archive_state": "retention_blocked", "reason": "request_only_evidence"}:
            raise ValueError("Unexpected blocked dialogue archive")
        return None
    if saved["results"] != row:
        raise ValueError("Archived question differs from the dialogue receipt")
    context, refs = archived_omni_delivery(directory, saved["evidence"], row["case"], budget)
    if refs != arm["evidence"] or context != saved["context"][CONFIGURED]:
        raise ValueError("Stored dialogue evidence differs from the actual delivery")
    return context


def verified_candidate_dialogue_context(receipt, row, spec, budget):
    """核验实际触发的辅助服务，并从运行时存储重建可用于原生重答的上下文。"""
    arm = row["arms"][CONFIGURED]
    if (arm.get("error_stage") == "recall" or arm["auxiliary_transport_failures"]
            or any(count and stage in ("model_ranker_timed_out", "vector_query_timed_out")
                   for stage, count in arm.get("recall_stages", ()))):
        return None
    spec.verified_roles(arm["auxiliary_audit"])
    context = local_dialogue_context(receipt, row, arm, budget)
    if context is not None and hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]:
        raise ValueError("Archived candidate delivery differs from its digest")
    return context


def supports_closed_history_replay(protocol):
    """冻结的开发归档可在其他历史尚未完成时独立复核整份历史。"""
    screen = protocol.get("screening", {})
    if (protocol["split"] != "dev" or screen.get("formal") is not False
            or protocol.get("native_answer_archive") != runner.NATIVE_ANSWER_ARCHIVE):
        return False
    if protocol["kind"] == "locomo":
        return screen.get("all_development_histories") is True
    return protocol["kind"] == "longmemeval-s" and screen.get("tier") == "dev-pool"


def closed_history_rows(document, units):
    """只读取冻结开发题单中已经完整落盘的历史。"""
    protocol = document["protocol"]
    if not supports_closed_history_replay(protocol):
        raise ValueError("History replay requires a frozen dialogue development archive")
    planned = list(map(tuple, protocol["screening"]["units"]))
    if protocol["kind"] == "longmemeval-s" and len({case for case, _ in planned}) != len(planned):
        raise ValueError("LongMemEval-S requires one question per frozen history")
    units = list(map(tuple, units))
    cases = {case for case, _ in units}
    if (not units or len(set(planned)) != len(planned) or len(planned) != protocol["questions"]
            or units != [key for key in planned if key[0] in cases]):
        raise ValueError("History replay requires entire histories in the frozen question order")
    recorded = {(row["case"], row["index"]): row for row in document["rows"]}
    if (len(recorded) != len(document["rows"]) or not recorded.keys() <= set(planned)
            or not set(units) <= recorded.keys()):
        raise ValueError("Selected history has not been completely archived")
    return [recorded[key] for key in units]


async def replay_rows(doc, panels, dataset, omni, archive, selection_max_tokens=None, *, local_receipt=None,
                      closed_units=None):
    """在各自入口完成面板核对后，共用原文重建、官方请求指纹和判分重放。"""
    protocol = doc["protocol"]
    names = protocol["profiles"]
    mode = protocol.get("native_answer_archive")
    if mode is not None and (
        mode != runner.NATIVE_ANSWER_ARCHIVE or names != [CONFIGURED]
        or protocol["split"] != "dev" or not protocol.get("auxiliary_manifest")
        or protocol.get("published_replay")
        or protocol["evaluation"]["config"]["candidate"].get("storage") != "local-per-history-v1"
    ):
        raise ValueError("Unexpected SDK context-only archive contract")
    recipe_protocol = protocol.get("candidate_delivery_recipe")
    if recipe_protocol is not None and (CONFIGURED not in names or recipe_protocol != {
        "format": omni_delivery.DELIVERY_RECIPE, "adapter_sha256": runner.digest(Path(omni_delivery.__file__)),
    }):
        raise ValueError("Different configured delivery recipe protocol")
    if "candidate_transport" in protocol and (
        CONFIGURED not in names or protocol["candidate_transport"] != {
            "mode": "loopback-http", "layout": "timestamped_lines",
            "adapter_sha256": runner.digest(Path(__file__).with_name("dialogue_http.py")),
        }
    ):
        raise ValueError("Different configured HTTP transport")
    delivery = runner.DELIVERY_PROFILES.keys() & set(names)
    if (protocol["runner_sha256"] != runner.digest(Path(runner.__file__))
            or protocol["passage_selection"] != runner.selection_protocol(
                set(names), protocol["model"], max_tokens=selection_max_tokens,
            )
            or protocol["omni_commit"] != runner.OMNI_REVISION or protocol["everos"]
            or protocol["dataset"] != runner.digest(dataset)
            or (closed_units is None and len(doc["rows"]) != protocol["questions"])):
        raise ValueError("Expected a complete panel and matching frozen dialogue runner and dataset")
    rows = doc["rows"] if closed_units is None else closed_history_rows(doc, closed_units)
    raw = json.loads(dataset.read_bytes())
    case_order = None
    if protocol.get("screening", {}).get("all_development_histories"):
        data, units, isolation = runner.all_development_dialogues(raw, protocol["seed"])
        case_order = [row["sample_id"] for row in raw]
        panel = json.loads(panels.read_bytes())
        if (protocol["kind"] != "locomo" or protocol["split"] != "dev"
                or protocol["evidence_isolation"] != isolation or panel.get("evidence_isolation") != isolation
                or list(map(tuple, panel["panels"]["dev"])) != units):
            raise ValueError("Complete dialogue development histories differ from the original split")
    elif closed_units is not None and protocol["kind"] == "longmemeval-s":
        dev_cases = {case for case, _ in json.loads(panels.read_bytes())["panels"]["dev"]}
        data = list(runner.cases(protocol["kind"], [row for row in raw if row["question_id"] in dev_cases]))
    else:
        data = list(runner.cases(protocol["kind"], raw))
    if "screening" in protocol:
        from screen_sampling_audit import verify_dialogue_draw

        verify_dialogue_draw(protocol, panels, data)
    histories = {case: history for case, history, _ in data}
    originals = {case: {row[1]: row for row in history} for case, history in histories.items()} if recipe_protocol else {}
    official = runner.load_omni(omni)
    questions = {(case, q[0]): q for case, _, qs in data for q in qs}
    if protocol["split"] == "full":
        frozen = json.loads(panels.read_bytes())["panels"]["full"]
        if list(map(tuple, frozen)) != list(questions):
            raise ValueError("Frozen panel differs from the official question sequence")
    if protocol["dialogue_exchanges"] != "request-runtime-output-sha256-v1":
        raise ValueError("Unexpected dialogue exchange protocol")
    release = protocol["published_replay"]
    if release:
        from locomo.locomo_responses import _dedup_shared_context

        if archive is None or release["profile"] not in names:
            raise ValueError("Missing published arm or archive")
        expected = published.archive_protocol(release["profile"], archive, protocol["kind"], protocol["dataset"])
        if release != dict(expected, adapter_sha=runner.digest(Path(published.__file__))):
            raise ValueError("Published context adapter differs from receipt")
        contexts = published.load_contexts(release, archive, data, _dedup_shared_context, case_order=case_order)
    valid = contexts_checked = grades = judge_failures = selections = calls = digest_only = 0
    archive_contexts = 0
    local_storage = protocol.get("evaluation", {}).get("config", {}).get("candidate", {}).get("storage")
    for row in rows:
        question = questions[row["case"], row["index"]]
        if mode and any(
            key in row["arms"][CONFIGURED]
            for key in ("answer", "correct", "answer_calls", "judge_calls", "answer_exchange", "judge_exchange")
        ):
            raise ValueError("Prepared context unexpectedly contains generation grades")
        if row["category"] != question[3] or set(row["arms"]) != set(names):
            raise ValueError("Unexpected category or dialogue arms")
        valid += runner.jointly_valid(row, names)
        if "hybrid-rerank" in names and runner.jointly_valid(row, names):
            for name in delivery:
                check_delivery_subset(row["arms"], name)
        if len(delivery) == 2:
            first, second = (row["arms"][name] for name in row["arm_order"])
            if second.get("error_stage") != "recall" and (
                first.get("error_stage") == "recall" or first["delivery"] != second["delivery"]
            ):
                raise ValueError("Paired dialogue selections differ")
        for name, arm in row["arms"].items():
            if "error" in arm:
                if ("correct" in arm or arm["error_stage"] not in ("recall", "answer", "judge")
                        or (arm["error_stage"] != "judge" and ("judge_output" in arm or "judge_exchange" in arm))
                        or ("judge_output" in arm) != ("judge_exchange" in arm)):
                    raise ValueError("Inconsistent dialogue failure record")
                if arm["error_stage"] == "recall":
                    continue
            if name in delivery:
                await verify_delivery(protocol, row["case"], histories[row["case"]], question[1], name, arm)
                selections += 1
                if len(delivery) == 1 or name == row["arm_order"][0]:
                    calls += len(arm["delivery"]["calls"])
            if release and name == release["profile"]:
                context = contexts[row["case"], row["index"]]
            elif name == CONFIGURED:
                # 临时证据及无法从官方历史复原的派生内容只存摘要。
                if not 0 <= arm["context_chars"] <= protocol["budget"] or not arm.get("selection_sha256"):
                    raise ValueError("Missing configured candidate delivery metadata")
                context = None
                if "candidate_delivery" in arm:
                    if not recipe_protocol or "source_delivery" in arm:
                        raise ValueError("Unexpected configured delivery recipe")
                    scope = SpaceRef("evaluation", row["case"])
                    context, refs = omni_delivery.replay_delivery(
                        arm["candidate_delivery"], scope, originals[row["case"]], protocol["budget"],
                    )
                    if refs != arm["evidence"]:
                        raise ValueError("Candidate delivery differs from the recorded references")
                elif "source_delivery" in arm:
                    if recipe_protocol:
                        raise ValueError("Legacy source delivery in a versioned receipt")
                    delivery_recipe = arm["source_delivery"]
                    refs = [ref for ref, _ in delivery_recipe]
                    scope = SpaceRef("evaluation", row["case"])
                    if [reference(SourceRef(scope, "inline", ref, "1")) for ref in refs] != arm["evidence"]:
                        raise ValueError("Source delivery differs from the candidate references")
                    context = from_history({"evidence": refs, "evidence_ranges": dict(delivery_recipe)},
                                           histories[row["case"]], protocol["budget"], preserve_order=True)
                if local_storage == "local-per-history-v1":
                    if local_receipt is None:
                        raise ValueError("Persistent dialogue review requires the original receipt path")
                    restored = local_dialogue_context(local_receipt, row, arm, protocol["budget"])
                    if context is not None and restored != context:
                        raise ValueError("Dialogue recipe and persistent archive disagree")
                    context = restored
                    archive_contexts += restored is not None
                if context is None and (protocol["split"] == "full" or recipe_protocol):
                    digest_only += 1
            else:
                context = from_history(arm, histories[row["case"]], protocol["budget"], preserve_order=name == runner.PRODUCT)
                if "screening" in protocol and name == runner.PRODUCT:
                    from product_baseline import verify_source_selection

                    sources = {item[1]: item[4] for item in histories[row["case"]]}
                    verify_source_selection(arm, row["case"], sources, protocol["evaluation"]["config"])
            if context is not None:
                if (len(context) != arm["context_chars"] or len(context) > protocol["budget"]
                        or hashlib.sha256(context.encode()).hexdigest() != arm["context_sha256"]):
                    raise ValueError("Delivered context fingerprint differs")
                contexts_checked += 1
            if not mode and ("error" not in arm or arm["error_stage"] == "judge"):
                await verify_grade(protocol, official, question, context, arm,
                                   gateway_receipts=bool(protocol.get("auxiliary_manifest") and CONFIGURED in names))
                grades += "error" not in arm
                judge_failures += "error" in arm and "judge_output" in arm
    counts = {"valid": valid, "verified_contexts": contexts_checked, "verified_grades": grades,
              "verified_judge_failures": judge_failures, "verified_selections": selections, "selection_calls": calls}
    if CONFIGURED in names and (protocol["split"] == "full" or recipe_protocol):
        counts["digest_only_contexts"] = digest_only
    if local_storage == "local-per-history-v1":
        counts["verified_archived_contexts"] = archive_contexts
    return counts


def compare_requests(before, after):
    """在已原生复核的同一开发题单上按最早分叉的阶段统计得分变化。"""
    a, b = (document["protocol"] for document in (before, after))
    settings = ("kind", "dataset", "panel", "omni_commit", "runner_sha256", "profiles", "published_replay",
                "base_url", "model", "answer_thinking", "answer_max_tokens", "judge_thinking", "judge_max_tokens",
                "budget", "limit", "auxiliary_manifest", "auxiliary_transport", "arm_order")
    if (not a.get("auxiliary_manifest") or any(a[key] != b[key] for key in settings)
            or a["screening"]["units"] != b["screening"]["units"]):
        raise ValueError("Different shared models, native protocol, or selected questions")
    results = {}
    for previous, current in zip(before["rows"], after["rows"], strict=True):
        key = previous["case"], previous["index"]
        if key != (current["case"], current["index"]):
            raise ValueError("Different native dialogue question order")
        old, new = (row["arms"][CONFIGURED] for row in (previous, current))
        if "error" in old or "error" in new:
            stage = "incomplete"
        elif old["context_sha256"] != new["context_sha256"]:
            stage = "context"
        else:
            (old_answer, old_judge), (new_answer, new_judge) = map(answer_and_judge_receipts, (old, new))
            if old_answer["request_sha256"] != new_answer["request_sha256"]:
                stage = "answer_request"
            elif old["answer"] != new["answer"]:
                stage = "answer"
            elif old_judge["request_sha256"] != new_judge["request_sha256"]:
                stage = "judge_request"
            elif old["judge_output"] != new["judge_output"]:
                stage = "judge"
            else:
                stage = "unchanged"
        counts = results.setdefault(stage, Counter())
        counts["pairs"] += 1
        if stage != "incomplete":
            counts.update(improved=int(new["correct"] and not old["correct"]),
                          regressed=int(old["correct"] and not new["correct"]))
    return results


async def compare_audited(receipt, compare_receipt, **kwargs):
    """两轮均须按当前原生验证器重建，不使用预先计算的比较分组。"""
    reviews = [await audit(item, **kwargs) for item in (compare_receipt, receipt)]
    if any(review.get("digest_only_contexts") for review in reviews):
        raise ValueError("Request comparison requires reconstructible dialogue contexts")
    docs = []
    for path, review in zip((compare_receipt, receipt), reviews, strict=True):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != review["receipt_sha256"]:
            raise ValueError("Dialogue receipt changed after native review")
        docs.append(json.loads(raw))
    return {"before": reviews[0], "after": reviews[1], "candidate_requests": compare_requests(*docs)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("receipt", "panels", "dataset", "omni"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--archive", type=Path)
    screens = parser.add_mutually_exclusive_group()
    screens.add_argument("--published-development", action="store_true",
                         help="Audit a direct development run paired with a registered published archive")
    screens.add_argument("--configured-development", action="store_true",
                         help="Audit a persistent SDK development screen, including shared model receipts")
    parser.add_argument("--selection-max-tokens", type=int, help="Expected passage selection output limit")
    parser.add_argument("--compare-receipt", type=Path, help="Compare a second audited shared-model development receipt")
    args = vars(parser.parse_args())
    other = args.pop("compare_receipt")
    if other is not None and not args["configured_development"]:
        parser.error("--compare-receipt requires --configured-development")
    result = compare_audited(compare_receipt=other, **args) if other is not None else audit(**args)
    print(json.dumps(asyncio.run(result)))
