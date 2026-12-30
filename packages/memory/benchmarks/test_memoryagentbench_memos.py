import asyncio
from copy import deepcopy
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
import json
import sys
from types import SimpleNamespace

import answer_dialogue_memos
import configured_candidate as configured
import httpx
import merge_memoryagentbench_shards
import memoryagentbench_tree
import official_memoryagentbench
import pytest
from auxiliary_models import AUXILIARY_RETRY_POLICY, DEFAULT_PATH, AuxiliaryModels
from benchmark_order import ARM_ORDER, candidate_first_questions
from best_memory.models import identity
from best_memory.openai_model import TruncatedTextError
from generation_transport import GENERATION_TRANSPORT
from memoryagentbench_memos import prepare_reference, read_reference, reference_inputs, reference_protocol
from memoryagentbench_tree import TS_TREE, TS_TREE_EXCERPTS, SummaryJournal, SummaryModel, append_source_excerpts
from openai import APIConnectionError, APIStatusError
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
    receipt = {"protocol": {}, "worker": {"environment": {"host": "T440-24"}}, "rows": [row]}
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
    with pytest.raises(ValueError, match=r"history or model contract changed \(limit\)"):
        asyncio.run(prepare_reference(args, {**protocol, "limit": 8}, histories, queries))
    with pytest.raises(ValueError, match="same evaluation host"):
        asyncio.run(prepare_reference(
            args, {**protocol, "execution_environment": {"host": "other"}}, histories, queries,
        ))

    # A published history can be present before its first retrieval has finished.
    checkpoint = json.loads(raw)
    checkpoint["histories"]["next"] = {"cube": "next-cube"}
    receipt.write_text(json.dumps(checkpoint))
    larger_histories = {**histories, "next": [("session", "0", at, "user", "next source")]}
    larger_queries = {**queries, ("next", 0): ((None, "next question"), "")}
    args.memos_reference_prefix = 1
    ready, rejected = asyncio.run(prepare_reference(args, protocol, larger_histories, larger_queries))
    assert ready == {("case", 0): row} and not rejected
    assert protocol["memos"]["prefix_questions"] == 1
    assert protocol["memos"]["queries"] == fingerprint([["case", 0]])
    assert protocol["memos"]["retrieval_sha256"] == sha256(receipt.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="frozen question prefix"):
        read_reference(receipt, contract, larger_histories, larger_queries, spec, prefix=2)
    with pytest.raises(ValueError, match="frozen question prefix"):
        read_reference(receipt, contract, larger_histories, dict(reversed(list(larger_queries.items()))), spec, prefix=1)
    with pytest.raises(ValueError, match="frozen question prefix"):
        read_reference(receipt, contract, larger_histories, larger_queries, spec, offset=1)
    second = dict(row, index=1, recall_query_sha256=sha256(b"second question").hexdigest())
    checkpoint["rows"].append(second)
    window_queries = {**queries, ("case", 1): ((None, "second question"), ""),
                      ("next", 0): ((None, "next question"), "")}
    receipt.write_text(json.dumps(checkpoint))
    args.memos_reference_prefix, args.memos_reference_offset = 2, 1
    ready, rejected = asyncio.run(prepare_reference(args, protocol, larger_histories, window_queries))
    assert ready == {("case", 1): second} and not rejected
    assert protocol["memos"]["prefix_offset"] == 1
    assert protocol["memos"]["queries"] == fingerprint([["case", 1]])
    checkpoint["rows"].reverse()
    receipt.write_text(json.dumps(checkpoint))
    with pytest.raises(ValueError, match="frozen question prefix"):
        read_reference(receipt, contract, larger_histories, window_queries, spec, prefix=2, offset=1)
    checkpoint["rows"].reverse()
    checkpoint["histories"]["unassigned"] = {"cube": "unassigned-cube"}
    receipt.write_text(json.dumps(checkpoint))
    with pytest.raises(ValueError, match="published histories"):
        read_reference(receipt, contract, larger_histories, window_queries, spec, prefix=2, offset=1)

    with pytest.raises(FileNotFoundError):
        args.memos_reference = tmp_path / "missing.json"
        asyncio.run(prepare_reference(args, protocol, histories, queries))


@pytest.mark.parametrize(("statuses", "expected_backoff", "success"), [
    ([None, 503, 200], [1, 2], True),
    ([400], [], False),
    ([502, 503, 504], [1, 2], False),
])
def test_tree_summary_retries_only_transient_transport(tmp_path, monkeypatch, statuses, expected_backoff, success):
    calls, backoff = [], []
    request = httpx.Request("POST", "https://example.invalid")

    async def create(**kwargs):
        status = statuses[len(calls)]
        calls.append(kwargs)
        if status is None:
            raise APIConnectionError(request=request)
        if status != 200:
            raise APIStatusError("fixture", response=httpx.Response(status, request=request), body=None)
        return SimpleNamespace(model="fixture", choices=[
            SimpleNamespace(message=SimpleNamespace(content="complete summary"), finish_reason="stop"),
        ])

    async def sleep(seconds):
        backoff.append(seconds)

    monkeypatch.setattr(configured.asyncio, "sleep", sleep)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    tree = memoryagentbench_tree.tree_protocol("fixture", [TS_TREE])
    assert tree["generation_transport"] == GENERATION_TRANSPORT
    model = SummaryModel(client, "fixture", tree, TS_TREE)
    checkpoint = tmp_path / "summary.json"
    journal = SummaryJournal({"ordered_tree": tree}, "history", {}, delegate=model, checkpoint=checkpoint)
    if success:
        assert asyncio.run(journal.complete("summary system", "public source")) == "complete summary"
        assert len(json.loads(checkpoint.read_bytes())["requests"]) == 1
        resumed = SummaryJournal({"ordered_tree": tree}, "history", {}, delegate=model, checkpoint=checkpoint)
        assert asyncio.run(resumed.complete("summary system", "public source")) == "complete summary"
    else:
        with pytest.raises(APIStatusError):
            asyncio.run(journal.complete("summary system", "public source"))
        assert not checkpoint.exists()
        assert journal.entries == []
        assert journal.failure == {
            "request_sha256": identity("summary system", "public source"),
            "input_chars": len("summary system") + len("public source"),
            "completed_summary_requests": 0,
            "error_type": "APIStatusError",
            "http_status": statuses[-1],
        }
    assert model.calls == len(calls) == len(statuses)
    assert backoff == expected_backoff
    assert all(call == calls[0] for call in calls)
    assert calls[0]["max_tokens"] == 1024
    assert calls[0]["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}


@pytest.mark.parametrize(("enabled", "reasons", "limits"), [
    (False, ["length", "length"], [1024, 2048]),
    (True, ["stop"], [1024]),
    (True, ["length", "length", "stop"], [1024, 2048, 4096]),
    (True, ["length", "length", "length"], [1024, 2048, 4096]),
])
def test_tree_summary_retries_unchanged_text_after_both_limits_truncate(tmp_path, enabled, reasons, limits):
    calls = []

    async def create(**kwargs):
        reason = reasons[len(calls)]
        calls.append(kwargs)
        content = "complete source summary" if reason == "stop" else "unfinished source summary"
        return SimpleNamespace(model="fixture", choices=[
            SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=reason),
        ])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    settings = memoryagentbench_tree.tree_protocol("fixture", [TS_TREE_EXCERPTS], retry_truncated_text=enabled)
    assert settings["typescript"].get("truncated_text_retry_max_tokens") == (4096 if enabled else None)
    model = SummaryModel(client, "fixture", settings, TS_TREE_EXCERPTS)
    checkpoint = tmp_path / "summary.json"
    journal = SummaryJournal({"ordered_tree": settings}, "history", {}, delegate=model, checkpoint=checkpoint)
    if reasons[-1] == "stop":
        assert asyncio.run(journal.complete("summary system", "public source")) == "complete source summary"
        replay = SummaryJournal({"ordered_tree": settings}, "history", {}, delegate=model, checkpoint=checkpoint)
        assert asyncio.run(replay.complete("summary system", "public source")) == "complete source summary"
        assert len(json.loads(checkpoint.read_bytes())["requests"]) == 1
    else:
        with pytest.raises(TruncatedTextError):
            asyncio.run(journal.complete("summary system", "public source"))
        assert not checkpoint.exists()
        assert journal.entries == []
    assert model.calls == len(calls)
    assert [call["max_tokens"] for call in calls] == limits
    assert all({**call, "max_tokens": limits[0]} == calls[0] for call in calls)


@pytest.mark.parametrize(("sources", "valid"), [((1, 0), True), ((2, 0), False), ((1, 1), False)])
def test_tree_restores_input_order_with_mixed_direct_and_parent_evidence(monkeypatch, sources, valid):
    class ArchiveApp:
        def __init__(self, **kwargs):
            self.engine = self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

        async def observe(self, *_):
            pass

        async def compact_frontier(self, _access, refs, **kwargs):
            node = memoryagentbench_tree.MemoryRef(refs[0].space, "summary", 1)
            return [
                SimpleNamespace(ref=node, text="summary", sources=[refs[i] for i in sources]),
                SimpleNamespace(ref=refs[2], text="last", sources=[refs[2]]),
            ]

    monkeypatch.setattr(memoryagentbench_tree, "TsBestMemoryApp", ArchiveApp)
    protocol = {"model": "fixture", "arms": [TS_TREE], "limit": 2, "budget": 100}
    protocol["ordered_tree"] = memoryagentbench_tree.tree_protocol(protocol["model"], protocol["arms"])
    journal = SimpleNamespace(cursor=0, entries=[])
    formed = memoryagentbench_tree.build_tree("history", ["first", "second", "last"], protocol, journal, TS_TREE)
    if valid:
        _, lineage = asyncio.run(formed)
        assert lineage == {"summary": ["0", "1"], "source:2": ["2"]}
    else:
        with pytest.raises(ValueError, match="no longer covers ordered input"):
            asyncio.run(formed)


def test_source_excerpts_preserve_budget_and_delivered_references():
    chunks = ["甲话正文", "乙话正文", "原文已保留"]
    candidates = [("summary", "摘要"), ("source:2", chunks[2])]
    lineage = {"summary": ["0", "1"], "source:2": ["2"]}
    compact, refs = official_memoryagentbench.render_context(candidates, 100)

    budget = len(compact) + 8
    expanded = append_source_excerpts(candidates, lineage, chunks, budget)
    context, expanded_refs = official_memoryagentbench.render_context(expanded, budget)
    assert expanded_refs == refs
    assert expanded == [("summary", "摘要\n\n甲话\n\n乙"), candidates[1]]
    assert len(context) == budget - 1
    assert append_source_excerpts(candidates, lineage, chunks, len(compact) + 1) == candidates


@pytest.mark.parametrize("candidate", [TS_TREE, TS_TREE_EXCERPTS])
@pytest.mark.parametrize(("prefix", "offset", "group_by_budget"), [
    (None, 0, False), (2, 0, False), (2, 1, False), (2, 1, True),
])
def test_native_tree_pairs_on_the_frozen_development_draw(
    tmp_path, monkeypatch, prefix, offset, candidate, group_by_budget,
):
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
        "--screen", "dev-pool" if prefix else "l2-3", "--screen-panel", "infbench", "--rotation", "2026-W53",
        "--baseline", "memos-oss",
        "--candidate", candidate, "--generation-gate", str(gate.directory), "--shared-auxiliary",
        "--embedding-dir", str(tmp_path), "--model", "fixture", "--base-url", "http://localhost:9999/v1",
    ]
    if group_by_budget:
        arguments.append("--summary-group-by-character-budget")
    retry_truncated_text = candidate == TS_TREE_EXCERPTS and offset == 1
    if retry_truncated_text:
        arguments.append("--summary-retry-truncated-text")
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
        assert len(queries) == len(histories) == (100 if prefix else 3)
        assert args.memos_reference_prefix == prefix
        assert args.memos_reference_offset == offset
        return dict(list(queries.items())[offset:prefix]), {}

    async def score(args, _config, _cases, selected, protocol, _official, first, *, memos):
        full = protocol["screening"]["units"]
        assert selected == full[offset:prefix]
        assert first == runner.candidate_first_questions(full, protocol["arm_order_seed"])
        assert list(memos[0]) == [tuple(key) for key in selected]
        assert protocol["screening"]["formal"] is False
        assert protocol["arms"] == ["memos-oss", candidate]
        assert ("source_excerpts" in protocol["ordered_tree"]) == (candidate == TS_TREE_EXCERPTS)
        assert protocol["evaluation"] == {"track": "research"}
        assert protocol["ordered_tree"]["typescript"]["preset"] == "default"
        assert protocol["ordered_tree"]["typescript"].get("group_by_character_budget", False) is group_by_budget
        assert protocol["ordered_tree"]["typescript"].get("truncated_text_retry_max_tokens") == (
            4096 if retry_truncated_text else None)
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

    prefix_args = ["--memos-reference-prefix", str(prefix)] if prefix else []
    if offset:
        prefix_args += ["--memos-reference-offset", str(offset)]
    monkeypatch.setattr(sys, "argv", [*arguments, "--memos-reference", str(reference), *prefix_args])
    runner.main()
    assert len(calls) == 1


@pytest.mark.parametrize(("offset", "prefix"), [(0, 2), (1, 3), (0, None)])
def test_checkpoint_regrade_requires_the_original_full_draw_and_arm_order(tmp_path, monkeypatch, offset, prefix):
    merger = merge_memoryagentbench_shards
    units = [["a", 0], ["b", 0], ["c", 0]]
    arms = ["memos-oss", "ts-ordered-tree"]
    seed = "0"
    first = candidate_first_questions(units, seed)
    assert ("a", 0) in first and ("a", 0) not in candidate_first_questions(units[:2], seed)
    protocol = {"primary_metric": "substring_exact_match", "arms": arms, "questions": len(units),
                "arm_order": ARM_ORDER, "arm_order_seed": seed,
                "screening": {"tier": "dev-pool", "formal": False, "units": units},
                "memos": {"queries": fingerprint(units[offset:prefix]), "retrieval_sha256": "frozen"}}
    if prefix is not None:
        protocol["memos"]["prefix_questions"] = prefix
    if offset:
        protocol["memos"]["prefix_offset"] = offset
    rows = [{"case": case, "index": index, "arms": dict.fromkeys(arms),
             "arm_order": arms[::-1] if (case, index) in first else arms} for case, index in units[offset:prefix]]
    panel = tmp_path / "panel.json"
    panel.write_text(json.dumps({"panels": {"dev": units}}))
    protocol.update(split="dev", smoke=False, panel_sha=sha256(panel.read_bytes()).hexdigest(),
                    assigned_cases=["a", "b", "c"], shard_index=0, shard_count=1)
    receipt = tmp_path / "receipt.json"
    receipt.write_text(json.dumps({"protocol": protocol, "rows": rows}))
    if prefix is not None:
        with pytest.raises(ValueError, match="explicit development"):
            merger.merge([receipt], panel, "dev")
    merged, selected = merger.merge([receipt], panel, "dev", development_screen=True)
    assert selected == rows and merged["questions"] == 3
    trace = []
    monkeypatch.setattr(merger, "verified_inputs", lambda *_: ({}, {}, ()))
    monkeypatch.setattr(merger, "reference_inputs",
                        lambda _, selection, *__: ({}, dict.fromkeys(map(tuple, selection))))
    monkeypatch.setattr(merger, "reference_protocol", lambda _: {})

    class CheckedReference(Exception):
        pass

    def read_reference(_, _contract, _histories, queries, _spec, *, expected_sha, prefix, offset):
        trace.append((list(queries), expected_sha, prefix, offset))
        raise CheckedReference

    monkeypatch.setattr(merger, "read_reference", read_reference)
    reference = tmp_path / "checkpoint.json"
    with pytest.raises(CheckedReference):
        merger.regrade(protocol, rows, None, None, None, memos_reference=reference)
    assert trace == [(list(map(tuple, units)), "frozen", prefix, offset)]
    if prefix is not None:
        with pytest.raises(ValueError, match="frozen MemOS checkpoint"):
            merger.regrade(protocol, rows[:-1], None, None, None, memos_reference=reference)
    with pytest.raises(ValueError, match="frozen arm order"):
        wrong_order = [dict(rows[0], arm_order=rows[0]["arm_order"][::-1]), *rows[1:]]
        merger.regrade(protocol, wrong_order, None, None, None, memos_reference=reference, completed_prefix=True)

    receipt.write_text(json.dumps({"protocol": protocol, "rows": rows[:1]}))
    with pytest.raises(ValueError, match="Incomplete or incompatible"):
        merger.merge([receipt], panel, "dev", development_screen=True)
    merged, selected = merger.merge([receipt], panel, "dev", development_screen=True, completed_prefix=True)
    assert selected == rows[:1]
    assert merged["questions"] == len(units) and merged["memos"] == protocol["memos"]
    assert merged["completed_prefix"] is True
    with pytest.raises(CheckedReference):
        merger.regrade(merged, selected, None, None, None, memos_reference=reference, completed_prefix=True)
    assert trace[-1] == (list(map(tuple, units)), "frozen", prefix, offset)
    with pytest.raises(ValueError, match="completed prefix of the frozen"):
        merger.regrade(merged, rows[1:], None, None, None, memos_reference=reference, completed_prefix=True)
    with pytest.raises(ValueError, match="original retrieval receipt and query order"):
        altered = dict(merged, memos=dict(merged["memos"], queries=fingerprint(units[offset:offset + 1])))
        merger.regrade(altered, selected, None, None, None, memos_reference=reference, completed_prefix=True)


def test_memos_regrade_checks_the_archived_answer_request(tmp_path, monkeypatch):
    merger = merge_memoryagentbench_shards
    native, candidate = "memos-oss", "configured"
    metric = "substring_exact_match"
    unit = ("history", 0)
    raw_query, question, system = "raw query", "formatted question", "official system"
    retrieved = "example retrieval"
    context, refs = merger.render_context([(0, retrieved)], 48000)
    config = {"sub_dataset": "fixture", "generation_max_length": 40}
    protocol = {
        "primary_metric": metric, "arms": [native, candidate], "split": "dev",
        "model": "shared-model", "budget": 48000, "thinking": False, "generation_max_length": 40,
        "execution_environment": {"host": "T440-24"},
        "memos": {"queries": fingerprint([list(unit)]), "retrieval_sha256": "frozen", "host": "T440-24"},
    }

    def format_chat(*, message, system_message):
        return [{"role": "system", "content": system_message}, {"role": "user", "content": message}]

    request = {"model": protocol["model"], "temperature": 0,
               "messages": format_chat(message=context + "\n" + question, system_message=system)}
    result = {"evidence": refs, "context_chars": len(context), "context_sha256": sha256(context.encode()).hexdigest(),
              "native_memos_query_sha256": "query", "native_memos_context_sha256": "retrieved",
              "answer": "sample", "finish_reason": "stop", "answer_response_model": protocol["model"],
              "correct": True, "metrics": {metric: 1.0}}
    result["answer_exchange"] = merger.dialogue_digest(request, False, 40, [result["answer"], result["finish_reason"]])
    row = {"case": unit[0], "index": unit[1], "arms": {
        native: result, candidate: {"error": "fixture failure", "error_stage": "recall"},
    }}
    saved = {"question": {"raw": raw_query, "text": question}, "context": {native: context},
             "requests": {native: {**deepcopy(request), "thinking": False, "max_tokens": 40, "usage": {}}}}
    monkeypatch.setattr(merger, "verified_inputs", lambda *_: (
        config, {unit[0]: {}}, (None, None, format_chat, None, lambda *_: system, None),
    ))
    monkeypatch.setattr(merger, "official_conversation", lambda *_: ([], [(question, "gold", "id")], [raw_query]))
    monkeypatch.setattr(merger, "reference_inputs", lambda *_: ({}, {unit: raw_query}))
    monkeypatch.setattr(merger, "reference_protocol", lambda _: {})
    monkeypatch.setattr(merger, "read_reference", lambda *_, **__: ({unit: {
        "context": retrieved, "recall_query_sha256": "query", "context_sha256": "retrieved",
    }}, {}, {}, "T440-24"))
    monkeypatch.setattr(merger, "native_grade", lambda *_: {"correct": True, "metrics": {metric: 1.0}})
    monkeypatch.setattr(merger, "read_archived_question", lambda *_: (tmp_path, b"", saved))

    def regrade():
        return merger.regrade(protocol, [row], None, None, None, memos_reference=tmp_path / "retrieval.json",
                              local_receipt=tmp_path / "result.json")

    assert regrade() == 1
    saved["requests"][native]["messages"][0]["content"] = "different archived system"
    with pytest.raises(ValueError, match="answer request differs from official template"):
        regrade()
