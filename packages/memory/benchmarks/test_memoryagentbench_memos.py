import asyncio
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
import json
import sys
from types import SimpleNamespace

import answer_dialogue_memos
import official_memoryagentbench
import pytest
from auxiliary_models import AUXILIARY_RETRY_POLICY, DEFAULT_PATH, AuxiliaryModels
from generation_transport import GENERATION_TRANSPORT
from memoryagentbench_memos import prepare_reference, read_reference, reference_inputs, reference_protocol
from product_baseline import fingerprint
from qdrant_readiness import STORAGE_AUDIT


def test_native_memos_receives_only_original_passages_and_raw_queries(monkeypatch):
    def conversation(_module, _normalize, _config, raw):
        return raw, [("formatted", "grade-only", "qid")] * 2, ["first", "second"]

    monkeypatch.setattr(official_memoryagentbench, "official_conversation", conversation)
    selected = [("a", 0), ("b", 0), ("a", 1)]
    histories, queries = reference_inputs({"a": ["before", "after"], "b": ["other"]}, selected, {}, (None, None))
    assert [row[-1] for row in histories["a"]] == ["before", "after"]
    assert histories["a"][0][2] < histories["a"][1][2]
    assert [row[-1] for row in histories["b"]] == ["other"]
    assert list(queries.items()) == [
        (("a", 0), ((None, "first"), "")),
        (("b", 0), ((None, "first"), "")),
        (("a", 1), ((None, "second"), "")),
    ]


def test_native_memos_reference_requires_outgoing_query_proof_and_unchanged_receipt(tmp_path, monkeypatch):
    path = tmp_path / "retrieval.json"
    row = {"case": "a", "index": 0, "context": "memory"}
    receipt = {"worker": {"environment": {"host": "T440-24"}}, "rows": [row]}
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="outgoing query"):
        read_reference(path, {}, {}, {}, None)

    def comparison(record, *_):
        assert record["rows"] == [row]
        return [(("a", 0),)], []

    monkeypatch.setattr(answer_dialogue_memos, "comparison_plan", comparison)
    receipt["memos_recall_input"] = answer_dialogue_memos.MEMOS_RECALL_INPUT
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="storage receipts"):
        read_reference(path, {}, {}, {}, None)
    receipt["worker"]["storage_audit"] = STORAGE_AUDIT
    path.write_text(json.dumps(receipt))
    ready, rejected, receipt_sha, host = read_reference(path, {}, {}, {}, None)
    assert ready == {("a", 0): row}
    assert not rejected
    assert host == "T440-24"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="differs"):
        read_reference(path, {}, {}, {}, None, expected_sha=receipt_sha)


def test_memos_reference_can_be_reused_without_a_worker_only_for_the_frozen_inputs(tmp_path, monkeypatch):
    spec = AuxiliaryModels.load(DEFAULT_PATH)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"configuration": asdict(spec)}))
    protocol = dict.fromkeys(("source", "dataset", "config", "panel_sha", "official_files", "nltk_resources"), "fixture")
    protocol.update(model="shared", base_url="http://localhost:9999/v1", generation_gate="gate",
                    arm_order_seed="seed", budget=1000, limit=4, execution_environment={"host": "T440-24"})
    contract = reference_protocol(protocol)
    worker = {
        "model": contract["model"], "endpoint_sha256": contract["worker_endpoint_sha256"],
        "auxiliary_config_sha256": contract["auxiliary_config_sha256"], "generation_gate": contract["generation_gate"],
        "max_tokens": 2048, "temperature": 0, "top_p": 1, "thinking": False, "timeout_seconds": 180,
        "generation_transport": GENERATION_TRANSPORT, "auxiliary_transport": AUXILIARY_RETRY_POLICY,
        "memos_runtime": {"version": "fixture"}, "storage_audit": STORAGE_AUDIT, "environment": {"host": "T440-24"},
    }
    at = datetime(2026, 1, 1, tzinfo=UTC)
    histories = {"case": [("session", "0", at, "user", "visible source")]}
    queries = {("case", 0): ((None, "question"), "")}
    healthy = {"collections": [{"status": "green", "optimizer_ok": True}]}
    formation = {
        "cube": "isolated", "history_sha256": fingerprint([["session", "0", at.isoformat(), "user", "visible source"]]),
        "source_rows": 1, "generation": [{"verified_response": True}],
        "auxiliary": [{"role": "embedding", "requested_model": spec.embedding_model,
                       "response_model": spec.embedding_response_model, "rows": 1}],
        "storage_audit": {"before_formation": {"collections": []}, "after_formation": healthy},
    }
    row = {
        "case": "case", "index": 0, "context": "Memory", "context_sha256": sha256(b"Memory").hexdigest(),
        "recall_query_sha256": sha256(b"question").hexdigest(), "generation": [],
        "auxiliary": [{"role": "rerank", "requested_model": spec.reranker_model, "response_model": None, "rows": 1}],
        "storage_audit": {"after_recall": healthy},
    }
    receipt = tmp_path / "prefetched.json"
    raw = json.dumps({"protocol": contract, "worker": worker, "histories": {"case": formation}, "rows": [row],
                      "memos_recall_input": answer_dialogue_memos.MEMOS_RECALL_INPUT}).encode()
    receipt.write_bytes(raw)
    args = SimpleNamespace(output=tmp_path / "new-pair.json", embedding_dir=tmp_path, memos_reference=receipt)

    async def unexpected_retrieval(*_):
        pytest.fail("An explicit reference must never contact an online worker")

    monkeypatch.setattr(answer_dialogue_memos, "retrieve", unexpected_retrieval)
    ready, rejected = asyncio.run(prepare_reference(args, protocol, histories, queries))
    assert ready == {("case", 0): row}
    assert not rejected
    assert protocol["memos"]["retrieval_sha256"] == sha256(raw).hexdigest()
    assert protocol["memos"]["host"] == "T440-24"
    assert not args.output.with_suffix(".memos").exists()

    with pytest.raises(ValueError, match="original question"):
        asyncio.run(prepare_reference(args, protocol, histories, {("case", 0): ((None, "changed"), "")}))
    with pytest.raises(ValueError, match="history or model contract changed"):
        asyncio.run(prepare_reference(args, {**protocol, "limit": 8}, histories, queries))
    with pytest.raises(ValueError, match="same evaluation host"):
        asyncio.run(prepare_reference(
            args, {**protocol, "execution_environment": {"host": "other"}}, histories, queries,
        ))
    with pytest.raises(FileNotFoundError):
        args.memos_reference = tmp_path / "missing.json"
        asyncio.run(prepare_reference(args, protocol, histories, queries))


def test_native_tree_pairs_on_the_frozen_development_draw(tmp_path, monkeypatch):
    runner = official_memoryagentbench
    cases = {f"document-{i}": {"context": "visible history", "questions": ["original request"]}
             for i in range(100)}
    config = {"sub_dataset": "infbench_sum_eng_shots2", "generation_max_length": 1024, "chunk_size": 512}
    local_config, dataset, panel, manifest, reference, output = (
        tmp_path / name for name in ("config.yaml", "dataset.parquet", "panel.json", "manifest.json",
                                      "retrieval.json", "result.json")
    )
    for path in (local_config, dataset, manifest, reference):
        path.write_text(path.name)
    for name in (*runner.OFFICIAL_FILES, "llm_based_eval/summarization_evaluate.py"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(name)
    gate = runner.GenerationGate(tmp_path / "gate")
    gate.set_limit(1)
    arguments = [
        "official_memoryagentbench.py", "--upstream", str(tmp_path), "--config", str(local_config),
        "--dataset", str(dataset), "--panels", str(panel), "--output", str(output), "--official-full",
        "--screen", "l2-3", "--screen-panel", "infbench", "--rotation", "2026-W53", "--baseline", "memos-oss",
        "--candidate", "ts-ordered-tree", "--generation-gate", str(gate.directory), "--shared-auxiliary",
        "--embedding-dir", str(tmp_path), "--model", "fixture", "--base-url", "http://localhost:9999/v1",
    ]
    monkeypatch.delenv("BEST_MEMORY_EVAL_CANDIDATE_FREEZE", raising=False)
    monkeypatch.delenv("BEST_MEMORY_CANDIDATE_RUNTIME", raising=False)
    monkeypatch.setattr(runner, "load_inputs", lambda *_: (config, cases))
    monkeypatch.setattr(runner, "load_official", lambda _: (None, None, "tokenizer-hash"))
    monkeypatch.setattr(runner, "version", lambda _: "fixture")
    monkeypatch.setattr(runner, "official_conversation",
                        lambda *_: (["visible history"], [("formatted", "judge only", "id")], ["original request"]))
    calls = []

    async def prepare(args, protocol, histories, queries):
        assert args.memos_reference == reference
        assert not args.memos_worker and not args.memos_worker_audit
        assert list(queries) == [tuple(key) for key in protocol["screening"]["units"]]
        assert len(queries) == len(histories) == 3
        return queries, {}

    async def score(args, _config, _cases, selected, protocol, _official, _first, *, memos):
        assert list(memos[0]) == [tuple(key) for key in selected]
        assert protocol["screening"]["formal"] is False
        assert protocol["arms"] == ["memos-oss", "ts-ordered-tree"]
        assert protocol["evaluation"] == {"track": "research"}
        assert protocol["ordered_tree"]["typescript"]["preset"] == "default"
        assert protocol["embedding_manifest"] is None
        assert protocol["auxiliary_manifest"] == sha256(manifest.read_bytes()).hexdigest()
        assert args.control == {}
        calls.append(protocol)

    monkeypatch.setattr(runner, "prepare_reference", prepare)
    monkeypatch.setattr(runner, "run", score)

    monkeypatch.setattr(sys, "argv", arguments)
    with pytest.raises(SystemExit) as error:
        runner.main()
    assert error.value.code == 2
    assert not calls

    monkeypatch.setattr(sys, "argv", [*arguments, "--memos-reference", str(reference)])
    runner.main()
    assert len(calls) == 1
