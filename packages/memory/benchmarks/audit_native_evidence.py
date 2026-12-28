"""从已复核的原生开发配对追踪实际交付的标注原话。"""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from answer_dialogue_memos import MEMOS_RECALL_INPUT, whole_history_slice
from audit_local_archive import history_db_path, read_only, reopen_evidence
from best_memory import MemoryRef, SourceRef, SpaceRef, TextSpan
from best_memory.text import contains_term
from configured_candidate import CONFIGURED
from evaluation_tiers import valid_arm
from omni_dialogue import cases
from omni_evidence_diagnostics import marked_longmem_messages
from paired_round_report import paired
from product_baseline import fingerprint
from replay_dialogue_composition import archived_misses, measure
from replay_omni_contexts import closed_history_rows, local_dialogue_context


SCORING_FIELDS = (
    "advanced_configuration", "dataset_sha256", "omni_commit", "seed", "endpoint_sha256", "shared_gateway",
    "auxiliary_config_sha256", "answer_thinking", "answer_max_tokens", "judge_thinking", "judge_max_tokens",
)


def covered_evidence(directory, saved):
    """以实际正文重建直接证据及其确切来源。"""
    items = []
    with closing(read_only(history_db_path(directory))) as db:
        for item in saved["evidence"]:
            stored = reopen_evidence(db, directory, item)
            fields = dict(stored.ref)
            fields["space"] = SpaceRef(**fields["space"])
            reference = (SourceRef if "source_id" in fields else MemoryRef)(**fields)
            sources = tuple(SourceRef(SpaceRef(**value["space"]), value["connection_id"],
                                      value["source_id"], value["source_version"]) for value in item["sources"])
            items.append(SimpleNamespace(ref=reference, sources=sources, text=stored.text,
                                         spans=tuple(TextSpan(**span) for span in item["spans"])))
    return items


def verify_closed_candidate(directory, snapshot_sha, contract, candidate_document):
    """允许候选归档追加其他历史，待解释的整段历史必须保持一致。"""
    if candidate_document is None or not snapshot_sha or snapshot_sha != contract["source_sha256"]:
        raise ValueError("Native scoring does not match the verified development receipt")
    raw = (directory / "candidate-snapshot.json").read_bytes()
    if sha256(raw).hexdigest() != snapshot_sha:
        raise ValueError("Native scoring's candidate snapshot differs from its digest")
    snapshot = json.loads(raw)
    protocol = candidate_document["protocol"]
    if (snapshot["protocol"] != protocol
            or snapshot.get("candidate_assembly") != candidate_document.get("candidate_assembly")
            or contract.get("frozen_candidate_protocol_sha256") != fingerprint(protocol)):
        raise ValueError("Candidate protocol or assembly changed after scoring")
    offset = contract.get("history_offset")
    if type(offset) is not int or offset < 0:
        raise ValueError("Native scoring requires a frozen whole-history selection")
    units = whole_history_slice(protocol["screening"]["units"], offset, contract["count"])
    if (fingerprint(units) != contract.get("selected_units_sha256")
            or closed_history_rows(snapshot, units) != closed_history_rows(candidate_document, units)):
        raise ValueError("Candidate history changed after scoring")


def native_rows(directory, source_digest, protocol, *, candidate_document=None):
    """把已有评分核验绑定到冻结候选版本及实际原生回执。"""
    raw = (directory / "native.json").read_bytes()
    proof = json.loads((directory / "verification.json").read_bytes())
    native = json.loads(raw)
    contract = native["protocol"]
    rows = native["rows"]
    source = contract.get("source_sha256")
    source_matches = source is None or source == source_digest
    frozen = contract.get("frozen_candidate_protocol_sha256")
    digest = sha256(raw).hexdigest()
    if proof.get("stage") == "retrieval":
        # 在途复核将答题证明附在完整检索快照下，两份实际归档须同时匹配原生请求。
        if (proof["formal"] or proof["retrieval_sha256"] != contract.get("memos_receipt_sha256")
                or not proof.get("scoring_snapshot")):
            raise ValueError("Missing or mismatched native scoring snapshot")
        snapshot = proof["scoring_snapshot"]
        if snapshot["native_sha256"] != digest or snapshot["formal"]:
            raise ValueError("Snapshot does not prove this development scoring receipt")
        if not source_matches:
            verify_closed_candidate(directory, proof.get("candidate_snapshot_sha256"), contract, candidate_document)
            source_matches = True
        proof = dict(snapshot, receipt_sha256=digest)
    if (proof["receipt_sha256"] != digest or proof["attempted"] != len(rows)
            or contract["formal"] or not (source or frozen)
            or not source_matches
            or (frozen is not None and frozen != fingerprint(protocol))
            or any(contract[name] != protocol[name] for name in ("kind", "model", "budget", "limit"))):
        raise ValueError("Native scoring does not match the verified development receipt")
    return rows, proof, contract


def memos_archives(paths, expected):
    """按原生评分绑定的字节摘要关联检索原件，避免将其他配置的上下文接入。"""
    archives = {}
    for path in paths:
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        if digest in archives or digest not in expected:
            raise ValueError("Unexpected or duplicate MemOS retrieval receipt")
        document = json.loads(raw)
        recall_input = document.get("memos_recall_input")
        if recall_input not in (None, MEMOS_RECALL_INPUT):
            raise ValueError("Unknown MemOS recall input receipt protocol")
        rows = document["rows"]
        index = {(row["case"], row["index"]): row for row in rows}
        if len(index) != len(rows):
            raise ValueError("Duplicate MemOS retrieval question")
        archives[digest] = (recall_input, index)
    if archives.keys() != set(expected):
        raise ValueError("Missing native scoring's MemOS retrieval receipt")
    return archives


def paired_literals(advanced, comparison, history, marks, answer, *, comparison_label="memos"):
    """按相同词界和空白规则统计两侧原文、答案字面的出现，不推定语义等价。"""
    advanced, comparison = (" ".join(text.casefold().split()) for text in (advanced, comparison))

    def status(literal):
        phrase = " ".join(literal.casefold().split())
        a, b = (contains_term(context, phrase) for context in (advanced, comparison))
        return {(True, True): "both", (True, False): "advanced_only",
                (False, True): f"{comparison_label}_only", (False, False): "neither"}[a, b]

    result = Counter()
    if not marks - history.keys():
        for key in marks:
            text = history[key][4]
            if text.strip():
                result["marked_" + status(text)] += 1
    if answer.strip():
        result["answer_" + status(answer)] += 1
    return dict(result)


def counterparts_contexts(directory, rows, comparator):
    """按题目关联原生答题目录中的 Counterparts 实际交付。"""
    trace = json.loads((directory / "contexts.json").read_bytes())
    by_unit = {tuple(entry["unit"]): entry["arms"][comparator] for entry in trace}
    if len(trace) != len(rows) or by_unit.keys() != {(row["case"], row["index"]) for row in rows}:
        raise ValueError("Counterparts contexts differ from the scored questions")
    return by_unit


def run(receipt, dataset, native_directories, *, memos_retrieval=()):
    """统计双方得失，按候选阶段解释 Advanced 的逐字覆盖。"""
    raw = receipt.read_bytes()
    document = json.loads(raw)
    protocol = document["protocol"]
    screen = protocol["screening"]
    kind = protocol["kind"]
    dataset_raw = dataset.read_bytes()
    source_digest = sha256(raw).hexdigest()
    if (kind not in {"locomo", "longmemeval-s"} or protocol["split"] != "dev"
            or screen["formal"] or CONFIGURED not in protocol["profiles"]
            or protocol["dataset"] != sha256(dataset_raw).hexdigest()):
        raise ValueError("Expected an archived development dialogue candidate and matching dataset")
    allowed = set(map(tuple, screen["units"]))
    candidate_rows = {(row["case"], row["index"]): row for row in document["rows"]}
    if len(candidate_rows) != len(document["rows"]) or not candidate_rows.keys() <= allowed:
        raise ValueError("Archived SDK results differ from the frozen development questions")
    native_receipts = [
        native_rows(directory, source_digest, protocol, candidate_document=document)
        for directory in native_directories
    ]
    comparators = {contract.get("comparator", "memos-oss") for _, _, contract in native_receipts}
    if len(comparators) != 1 or not comparators <= {"memos-oss", "counterparts-conan"}:
        raise ValueError("Expected a single native comparator")
    comparator, = comparators
    # 允许独立历史和调度差异。原生作答、判分及模型设置必须一致才能合并胜负。
    first_contract = native_receipts[0][2]
    for _, _, contract in native_receipts[1:]:
        for name in SCORING_FIELDS:
            if contract.get(name) != first_contract.get(name):
                raise ValueError(f"Native dialogue scoring contract changed: {name}")
    embedded_contexts = comparator == "counterparts-conan"
    label = comparator.split("-", 1)[0]
    if memos_retrieval and comparator != "memos-oss":
        raise ValueError("MemOS retrieval receipts require the MemOS comparator")
    archives = (memos_archives(memos_retrieval, {c.get("memos_receipt_sha256") for _, _, c in native_receipts})
                if memos_retrieval else {})
    score_rows = []
    for directory, (rows, _, contract) in zip(native_directories, native_receipts, strict=True):
        recall_input, archive = archives.get(contract.get("memos_receipt_sha256"), (None, {}))
        contexts = (counterparts_contexts(directory, rows, comparator) if embedded_contexts
                    else archive)
        score_rows.extend((row, contexts.get((row["case"], row["index"])), recall_input) for row in rows)
    keys = {(row["case"], row["index"]) for row, _, _ in score_rows}
    if len(keys) != len(score_rows) or not keys <= candidate_rows.keys():
        raise ValueError("Duplicate or out-of-scope scoring receipts")
    selected_cases = {case for case, _ in keys}
    field = "sample_id" if kind == "locomo" else "question_id"
    originals = {item[field]: item for item in json.loads(dataset_raw) if item[field] in selected_cases}
    histories = {case: ({item[1]: item for item in history}, {q[0]: q for q in questions}, history)
                 for case, history, questions in cases(kind, list(originals.values()))}
    counts, coverage, comparison = Counter(), defaultdict(Counter), defaultdict(Counter)
    recall_queries = Counter(verified=0, legacy=0)
    units, joint_scores = [], []
    outcomes = {(True, True): "both_correct", (True, False): "advanced_only",
                (False, True): f"{label}_only", (False, False): "both_incorrect"}
    for row, retrieved, recall_input in score_rows:
        case, index = row["case"], row["index"]
        advanced, other = (row["arms"][name] for name in (CONFIGURED, comparator))
        grade = (advanced.get("correct"), other.get("correct"))
        valid = all(type(value) is bool for value in grade) and valid_arm(advanced) and valid_arm(other)
        text = None
        if embedded_contexts or (archives and valid):
            retrieved = retrieved or {}
            text = retrieved.get("context")
            if (not isinstance(text, str) or len(text) > protocol["budget"]
                    or sha256(text.encode()).hexdigest() != retrieved.get("context_sha256")
                    or retrieved["context_sha256"] != other["context_sha256"]):
                raise ValueError("Comparator model input differs from the bound retrieval context")
        if not valid:
            counts["invalid"] += 1
            continue
        joint_scores.append(row)
        outcome = outcomes[grade]
        counts[outcome] += 1
        original_row = candidate_rows[case, index]
        arm = original_row["arms"][CONFIGURED]
        context = local_dialogue_context(receipt, original_row, arm, protocol["budget"])
        if context is None or sha256(context.encode()).hexdigest() != advanced["context_sha256"]:
            raise ValueError("Native model input differs from the original SDK context")
        directory = receipt.parent / "tasks" / receipt.stem / ("history-" + fingerprint(case)[:20])
        question_path = directory / "questions" / (fingerprint(index)[:20] + ".json")
        saved = json.loads(question_path.read_bytes())
        sources, questions, history = histories[case]
        _, query, answer, *_ = questions[index]
        if archives:
            if recall_input == MEMOS_RECALL_INPUT:
                if retrieved.get("recall_query_sha256") != sha256(query.encode()).hexdigest():
                    raise ValueError("MemOS retrieval query differs from the original question")
                recall_queries["verified"] += 1
            else:
                recall_queries["legacy"] += 1
        marks = (set(originals[case]["qa"][int(index)]["evidence"]) if kind == "locomo"
                 else marked_longmem_messages(originals[case], history))
        uncovered = set()
        statistics = measure(covered_evidence(directory, saved), set(arm["evidence"]),
                             sources, marks, uncovered=uncovered)
        coverage[outcome].update(statistics)
        result = {"unit_sha256": fingerprint([case, index]), "outcome": outcome, "coverage": statistics,
                  "uncovered": archived_misses(saved["recall"], SpaceRef("evaluation", case), uncovered)}
        if text is not None:
            stats = paired_literals(context, text, sources, marks, answer, comparison_label=label)
            comparison[outcome].update(stats)
            result["literal_comparison"] = stats
        units.append(result)
    if len(units) != sum(proof["valid"] for _, proof, _ in native_receipts):
        raise ValueError("The original native review has a different shared denominator")
    result = paired(joint_scores, comparator, CONFIGURED)
    result.update(attempted=len(score_rows), invalid=len(score_rows) - len(joint_scores))
    return {"scope": "public development", "kind": kind, "comparator": comparator, "source_sha256": source_digest,
            "native_sha256": [proof["receipt_sha256"] for _, proof, _ in native_receipts],
            "attempted": len(score_rows), "valid": len(units), "paired": result, "outcomes": counts, "coverage": coverage,
            "units": units, **({"memos_retrieval_sha256": sorted(archives),
                                "memos_recall_queries": recall_queries} if archives else {}),
            **({"literal_comparison": comparison} if comparison else {})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--native", type=Path, action="append", required=True)
    parser.add_argument("--memos-retrieval", type=Path, action="append", default=[],
                        help="Original MemOS retrieval receipt bound by its native scoring digest")
    args = parser.parse_args()
    print(json.dumps(run(args.receipt, args.dataset, args.native, memos_retrieval=args.memos_retrieval),
                     ensure_ascii=False, indent=2))
