import asyncio
import json
from dataclasses import asdict
from hashlib import sha256
from types import SimpleNamespace

import answer_dialogue_memos as memos
import pytest
from answer_dialogue_memos import whole_history_slice
from omni_dialogue import NATIVE_ANSWER_ARCHIVE
from product_baseline import fingerprint
from replay_omni_contexts import closed_history_rows
from snapshot_dialogue_candidates import snapshot_candidates
from snapshot_dialogue_retrieval import snapshot_retrieval


def test_whole_history_slice_preserves_interleaved_frozen_order():
    units = [('a', '0'), ('b', '0'), ('c', '0'), ('a', '1'), ('b', '1')]
    assert whole_history_slice(units, 0, 2) == [units[0], units[3]]
    assert whole_history_slice(units, 1, 2) == [units[1], units[4]]
    assert whole_history_slice(units, 0, 4) == [units[i] for i in (0, 1, 3, 4)]
    with pytest.raises(ValueError, match='split a frozen history'):
        whole_history_slice(units, 0, 3)
    with pytest.raises(ValueError, match='slice exceeds'):
        whole_history_slice(units, 3, 1)



def test_closed_history_replay_keeps_the_frozen_draw_and_requires_every_selected_question():
    units = [("a", "0"), ("b", "0"), ("a", "1"), ("b", "1")]
    protocol = {"kind": "locomo", "split": "dev", "native_answer_archive": NATIVE_ANSWER_ARCHIVE, "questions": 4,
                "screening": {"all_development_histories": True, "formal": False, "units": units}}
    first, second, third, fourth = [{"case": case, "index": index} for case, index in units]
    partial = {"protocol": protocol, "rows": [first, third, second]}
    requested_a = whole_history_slice(units, 0, 2)
    requested_b = whole_history_slice(units, 1, 2)

    assert closed_history_rows(partial, requested_a) == [first, third]
    complete = {**partial, "rows": [first, third, second, fourth]}
    assert closed_history_rows(complete, requested_a) == [first, third]
    with pytest.raises(ValueError, match="completely archived"):
        closed_history_rows(partial, requested_b)
    with pytest.raises(ValueError, match="frozen question order"):
        closed_history_rows(partial, [units[0]])
    with pytest.raises(ValueError, match="frozen question order"):
        closed_history_rows(partial, [units[2], units[0]])
    with pytest.raises(ValueError, match="completely archived"):
        closed_history_rows({**partial, "rows": [first, first, third]}, requested_a)
    with pytest.raises(ValueError, match="frozen dialogue development archive"):
        closed_history_rows({**partial, "protocol": {**protocol, "split": "holdout"}}, requested_a)


def test_retrieval_snapshot_keeps_only_complete_histories_with_frozen_provenance(tmp_path):
    units = [("a", "0"), ("b", "0"), ("a", "1"), ("b", "1"), ("c", "0")]
    frozen = {
        "kind": "locomo", "split": "dev", "profiles": [memos.CONFIGURED], "questions": len(units),
        "native_answer_archive": NATIVE_ANSWER_ARCHIVE, "dataset": "dataset", "generation_gate": "gate",
        "screening": {"all_development_histories": True, "formal": False, "units": units},
    }
    rows = [{"case": case, "index": index, "recall_query_sha256": fingerprint(index)} for case, index in units]
    rows[2] = {"case": "a", "index": "1", "error": "recall:ReadTimeout"}
    candidate = tmp_path / "candidate.json"
    candidate.write_text(json.dumps({"protocol": frozen, "rows": rows}))
    native = {
        "kind": "locomo", "formal": False, "model": "fixture", "worker_endpoint_sha256": "endpoint",
        "auxiliary_config_sha256": "auxiliary", "dataset_sha256": "dataset", "generation_gate_sha256": "gate",
        "history_offset": 0, "count": len(units), "selected_units_sha256": fingerprint(units),
        "frozen_candidate_protocol_sha256": fingerprint(frozen),
    }
    worker = {
        "model": "fixture", "endpoint_sha256": "endpoint", "auxiliary_config_sha256": "auxiliary",
        "generation_gate": "gate", "generation_transport": memos.GENERATION_TRANSPORT,
        "auxiliary_transport": memos.AUXILIARY_RETRY_POLICY, "max_tokens": 2048, "temperature": 0,
        "top_p": 1, "thinking": False, "timeout_seconds": 180, "memos_runtime": "fixture",
        "storage_audit": memos.STORAGE_AUDIT,
    }
    histories = {case: {"cube": case} for case in ("a", "b")}
    record = {"protocol": native, "worker": worker, "memos_recall_input": memos.MEMOS_RECALL_INPUT,
              "rows": rows[:3], "histories": histories}
    retrieval = tmp_path / "live.json"
    raw = json.dumps(record).encode()
    retrieval.write_bytes(raw)

    output = tmp_path / "snapshot"
    derived = snapshot_retrieval(candidate, retrieval, output, history_offset=0, count=2)
    saved = json.loads(derived.read_bytes())
    assert saved == {**record, "rows": [rows[0], rows[2]], "histories": {"a": histories["a"]},
                     "protocol": {**native, "count": 2, "selected_units_sha256": fingerprint([units[0], units[2]])}}
    assert (output / "retrieval-original.json").read_bytes() == raw
    provenance = json.loads((output / "provenance.json").read_bytes())
    assert provenance["original_retrieval_sha256"] == sha256(raw).hexdigest()
    assert provenance["retrieval_sha256"] == sha256(derived.read_bytes()).hexdigest()
    assert provenance["candidate_sha256"] == sha256(candidate.read_bytes()).hexdigest()

    rejected = tmp_path / "rejected"
    with pytest.raises(ValueError, match="have not completed MemOS retrieval"):
        snapshot_retrieval(candidate, retrieval, rejected, history_offset=1, count=2)
    retrieval.write_text(json.dumps({**record, "rows": [rows[0], rows[2], rows[1]]}))
    with pytest.raises(ValueError, match="ordered prefix"):
        snapshot_retrieval(candidate, retrieval, rejected, history_offset=0, count=2)
    for key, message in (("selected_units_sha256", "whole-history window"),
                         ("frozen_candidate_protocol_sha256", "frozen candidate protocol")):
        retrieval.write_text(json.dumps({**record, "protocol": {**native, key: "wrong"}}))
        with pytest.raises(ValueError, match=message):
            snapshot_retrieval(candidate, retrieval, rejected, history_offset=0, count=2)
    assert not rejected.exists()


def test_candidate_snapshot_combines_disjoint_closed_histories(tmp_path):
    units = [["first", "0"], ["second", "0"]]
    manifest = b"{}"
    protocol = {"kind": "longmemeval-s", "split": "dev", "profiles": [memos.CONFIGURED], "questions": 2,
                "native_answer_archive": NATIVE_ANSWER_ARCHIVE, "budget": 100,
                "auxiliary_manifest": sha256(manifest).hexdigest(),
                "screening": {"formal": False, "tier": "dev-pool", "units": units}}
    assembly = {"engine_runtime": "typescript"}
    inputs, rows = [], []
    for case, index in units:
        root = tmp_path / case
        directory = root / "tasks" / "longmemeval-s" / ("history-" + fingerprint(case)[:20])
        questions = directory / "questions"
        questions.mkdir(parents=True)
        (root / "auxiliary").mkdir()
        (root / "auxiliary/manifest.json").write_bytes(manifest)
        row = {"case": case, "index": index, "arms": {memos.CONFIGURED: {"error_stage": "recall"}}}
        (questions / (fingerprint(index)[:20] + ".json")).write_text(json.dumps({"results": row}))
        receipt = root / "longmemeval-s.json"
        receipt.write_text(json.dumps({"protocol": protocol, "candidate_assembly": assembly, "rows": [row]}))
        inputs.append(receipt)
        rows.append(row)

    output = tmp_path / "snapshot"
    snapshot = snapshot_candidates(inputs[::-1], output, history_offset=0, count=2)
    raw_proof = (output / "provenance.json").read_bytes()
    proof = json.loads(raw_proof)
    assert json.loads(snapshot.read_bytes()) == {
        "protocol": protocol, "candidate_assembly": assembly, "rows": rows,
        "provenance_sha256": sha256(raw_proof).hexdigest(),
    }
    assert [item["case"] for item in proof["histories"]] == ["first", "second"]
    assert [item["input"] for item in proof["histories"]] == [2, 1]
    assert [(output / item["snapshot"]).read_bytes() for item in proof["inputs"]] == [
        receipt.read_bytes() for receipt in inputs[::-1]
    ]
    with pytest.raises(FileExistsError):
        snapshot_candidates(inputs, output, history_offset=0, count=2)
    with pytest.raises(ValueError, match="history is missing"):
        snapshot_candidates(inputs[:1], tmp_path / "incomplete", history_offset=0, count=2)
    assert not (tmp_path / "incomplete").exists()

    other = json.loads(inputs[1].read_bytes())
    other["rows"].append(rows[0])
    inputs[1].write_text(json.dumps(other))
    with pytest.raises(ValueError, match="history occurs in more than one"):
        snapshot_candidates(inputs, tmp_path / "duplicate", history_offset=0, count=2)

    other["protocol"]["budget"] += 1
    inputs[1].write_text(json.dumps(other))
    with pytest.raises(ValueError, match="protocol or assembly differs"):
        snapshot_candidates(inputs, tmp_path / "changed", history_offset=0, count=2)


def test_candidate_snapshot_scores_the_same_complete_history_after_archive_growth(tmp_path, monkeypatch):
    units = [("a", "0"), ("b", "0"), ("a", "1"), ("b", "1")]
    source = tmp_path / "locomo.json"
    snapshot = tmp_path / "candidate-snapshot.json"
    dataset = tmp_path / "data.json"
    dataset.write_text("[]")
    manifest = tmp_path / "auxiliary" / "manifest.json"
    manifest.parent.mkdir()
    spec = memos.AuxiliaryModels.load(memos.DEFAULT_PATH)
    manifest.write_text(json.dumps({"configuration": asdict(spec)}))
    protocol = dict.fromkeys(("answer_thinking", "judge_thinking", "answer_max_tokens", "judge_max_tokens",
                              "omni_commit", "seed"), "fixture")
    protocol.update(
        kind="locomo", model=memos.MODEL, split="dev", profiles=[memos.CONFIGURED], arm_order="fixture",
        native_answer_archive=NATIVE_ANSWER_ARCHIVE, questions=len(units), budget=100, limit=3,
        screening={"all_development_histories": True, "formal": False, "units": units},
        dataset=memos.digest(dataset), evaluation={"config_sha256": "fixture"},
        environment={"host": "T440-24"}, base_url="http://localhost:9999/v1",
    )
    rows = [{"case": case, "index": index, "arms": {memos.CONFIGURED: {}}} for case, index in units]
    snapshot.write_text(json.dumps({"protocol": protocol, "rows": [rows[0], rows[2]]}))
    source.write_text(json.dumps({"protocol": protocol, "rows": rows}))
    args = SimpleNamespace(source=source, source_snapshot=snapshot, history_offset=0, count=2, panels=None,
                           dataset=dataset, omni=None, published_archive=None, auxiliary_config=memos.DEFAULT_PATH,
                           answer_jobs=1, prefetched_retrieval=tmp_path / "retrieval.json")
    monkeypatch.setattr(memos, "check_arm_order", lambda *_: None)
    monkeypatch.setattr(memos, "verify_shared_models", lambda *_: None)
    monkeypatch.setattr(memos, "assembly_stats", lambda *_: None)
    monkeypatch.setattr("omni_dialogue.all_development_dialogues",
                        lambda *_: ([("a", [], [("0", "first"), ("1", "second")]), ("b", [], [])], units, None))

    async def replay(document, *_, local_receipt, closed_units):
        assert local_receipt == source
        assert [row["index"] for row in closed_history_rows(document, closed_units)] == ["0", "1"]

    monkeypatch.setattr(memos, "replay_rows", replay)
    monkeypatch.setattr(memos, "verified_candidate_dialogue_context", lambda *_: "verified")
    prepared, _, contract, *_ = asyncio.run(memos.frozen_inputs(args))
    assert list(prepared) == [units[0], units[2]]
    assert contract["source_sha256"] == sha256(snapshot.read_bytes()).hexdigest()

    rows[2]["arms"][memos.CONFIGURED]["context_sha256"] = "different"
    source.write_text(json.dumps({"protocol": protocol, "rows": rows}))
    with pytest.raises(ValueError, match="snapshot differs"):
        asyncio.run(memos.frozen_inputs(args))


def test_prefetched_native_audit_checks_reuse_against_the_scoring_snapshot(tmp_path, monkeypatch):
    import audit_dialogue_retrieval as replay

    key = ("a", "0")
    receipt = tmp_path / "retrieval.json"
    native = tmp_path / "native.json"
    snapshot = tmp_path / "candidate-snapshot.json"
    target = tmp_path / "audit"
    args = SimpleNamespace(retrieval=receipt, native_prefix=native, source_snapshot=snapshot,
                           reuse_prefetched_retrieval=True, generation_gate=tmp_path, omni=tmp_path, output=target)
    snapshot.write_bytes(b"original-candidate-snapshot")
    protocol = {
        "frozen_candidate_protocol_sha256": "current",
        "source_sha256": sha256(snapshot.read_bytes()).hexdigest(),
        "expected_endpoint_sha256": "endpoint",
        "concurrency": 3,
        "generation_gate_sha256": "gate",
    }
    original = {**memos.prefetch_protocol(protocol), "frozen_candidate_protocol_sha256": "earlier"}
    worker = {"environment": {"host": "fixture"}, "storage_audit": memos.STORAGE_AUDIT}
    row = {"case": key[0], "index": key[1]}
    saved = {"protocol": original, "worker": worker, "memos_recall_input": memos.MEMOS_RECALL_INPUT,
             "rows": [row], "histories": {key[0]: {}}}
    receipt.write_text(json.dumps(saved))
    scored = {**protocol, "memos_prefetch_reused": True,
              "memos_receipt_sha256": sha256(receipt.read_bytes()).hexdigest()}
    native.write_text(json.dumps({"protocol": {**scored, "endpoint_sha256": "endpoint"}, "rows": [row]}))

    async def frozen(actual):
        assert actual.source_snapshot == snapshot
        assert actual.prefetched_retrieval == receipt
        assert actual.answer_jobs == 3
        base = {k: v for k, v in protocol.items() if k != "generation_gate_sha256"}
        return {key: "question"}, {"a": "history"}, base, None, {}, "fixture"

    def compare(record, contract, prefix, histories, spec):
        assert record["protocol"] == contract == original
        assert prefix == {key: "question"} and histories == {"a": "history"}
        return [(key, "question")], []

    async def regrade(checkpoint, plan, contract, official, **kwargs):
        assert checkpoint["rows"] == [row] and plan == [(key, "question")]
        assert contract == scored and kwargs["verify_gateway"]
        return {"valid": 1}

    monkeypatch.setattr(replay, "frozen_inputs", frozen)
    monkeypatch.setattr(replay, "comparison_plan", compare)
    monkeypatch.setattr(replay, "GenerationGate", lambda _: SimpleNamespace(identity="gate"))
    monkeypatch.setattr(replay, "load_omni", lambda _: None)
    monkeypatch.setattr(replay, "audit_record", regrade)
    report = asyncio.run(replay.audit(args))
    assert report["scoring_snapshot"]["valid"] == 1
    assert (target / "native.json").read_bytes() == native.read_bytes()
    assert (target / "candidate-snapshot.json").read_bytes() == snapshot.read_bytes()
    assert report["candidate_snapshot_sha256"] == protocol["source_sha256"]

    args.reuse_prefetched_retrieval = False
    with pytest.raises(ValueError, match="frozen_candidate_protocol_sha256"):
        asyncio.run(replay.audit(args))



def test_native_attribution_accepts_appended_histories_and_rejects_changed_evidence(tmp_path):
    from audit_native_evidence import native_rows
    from product_baseline import fingerprint

    units = [["a", "0"], ["b", "0"], ["a", "1"]]
    protocol = {"kind": "locomo", "split": "dev", "model": "fixture", "budget": 100, "limit": 3,
                "native_answer_archive": NATIVE_ANSWER_ARCHIVE, "questions": len(units),
                "screening": {"all_development_histories": True, "formal": False, "units": units}}
    rows = [{"case": case, "index": index, "evidence": f"{case}-{index}"} for case, index in units]
    candidate = {"protocol": protocol, "candidate_assembly": {"runtime": "typescript"}, "rows": rows}
    initial = {**candidate, "rows": [rows[0], rows[2]]}
    snapshot = tmp_path / "candidate-snapshot.json"
    snapshot.write_text(json.dumps(initial))
    source_sha = sha256(snapshot.read_bytes()).hexdigest()
    contract = {**protocol, "formal": False, "source_sha256": source_sha,
                "frozen_candidate_protocol_sha256": fingerprint(protocol),
                "memos_receipt_sha256": "retrieval", "history_offset": 0, "count": 2,
                "selected_units_sha256": fingerprint([units[0], units[2]])}
    native = tmp_path / "native.json"
    native.write_text(json.dumps({"protocol": contract, "rows": [{"case": "a", "index": "1"}]}))
    proof = {"stage": "retrieval", "formal": False, "retrieval_sha256": "retrieval",
             "candidate_snapshot_sha256": source_sha,
             "scoring_snapshot": {"formal": False, "native_sha256": sha256(native.read_bytes()).hexdigest(),
                                  "attempted": 1, "valid": 1}}
    (tmp_path / "verification.json").write_text(json.dumps(proof))

    assert native_rows(tmp_path, "grown-candidate", protocol, candidate_document=candidate)[1]["valid"] == 1
    modified = {**candidate, "rows": [*rows[:2], {**rows[2], "evidence": "changed"}]}
    with pytest.raises(ValueError, match="Candidate history changed"):
        native_rows(tmp_path, "grown-candidate", protocol, candidate_document=modified)
    snapshot.write_text("{}")
    with pytest.raises(ValueError, match="snapshot differs from its digest"):
        native_rows(tmp_path, "grown-candidate", protocol, candidate_document=candidate)



def test_longmemeval_history_slice_can_skip_a_history_still_being_archived():
    units = [("a", "0"), ("b", "0"), ("c", "0"), ("d", "0")]
    protocol = {"kind": "longmemeval-s", "split": "dev", "native_answer_archive": NATIVE_ANSWER_ARCHIVE,
                "questions": len(units), "screening": {"formal": False, "tier": "dev-pool", "units": units}}
    rows = [{"case": case, "index": index} for case, index in units]
    archive = {"protocol": protocol, "rows": [rows[0], rows[2], rows[3]]}
    assert closed_history_rows(archive, whole_history_slice(units, 2, 2)) == rows[2:]
    with pytest.raises(ValueError, match="completely archived"):
        closed_history_rows(archive, whole_history_slice(units, 1, 2))
    protocol["screening"]["units"] = [*units[:3], ("c", "1")]
    with pytest.raises(ValueError, match="one question per frozen history"):
        closed_history_rows(archive, units[2:])
