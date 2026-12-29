import asyncio
import json
from argparse import Namespace
from hashlib import sha256
from unittest.mock import AsyncMock, patch

import answer_dialogue_memos as runner
import pytest


def test_strict_prefetch_rejects_legacy_query_provenance(tmp_path):
    receipt = tmp_path / 'retrieval.json'
    receipt.write_text('{}')
    with pytest.raises(ValueError, match='lacks verified outgoing query provenance'):
        runner.read_prefetch(receipt, {}, {}, {}, None, require_query_provenance=True)


def legacy_prefetch_fixture():
    planned = [(f"history-{i}", 0) for i in range(4)]
    parent = planned[1:]
    selected = planned[2:3]
    shared = {"kind": "longmemeval-s", "formal": False, "model": "qwen",
              "generation_gate_sha256": "original-gate"}
    native = dict(shared, history_offset=1, count=3, selected_units_sha256=runner.fingerprint(parent),
                  source_sha256="a" * 64, concurrency=4)
    record = {
        "protocol": native, "memos_recall_input": runner.MEMOS_RECALL_INPUT,
        "worker": {"storage_audit": runner.STORAGE_AUDIT, "environment": {"host": "T440-24"}},
        "rows": [{"case": case, "index": index} for case, index in parent],
        "histories": {case: {"history_sha256": case} for case, _ in parent},
    }
    expected = dict(shared, history_offset=2, count=1, selected_units_sha256=runner.fingerprint(selected),
                    frozen_candidate_protocol_sha256="b" * 64)
    return record, expected, planned, dict.fromkeys(selected)


def test_legacy_prefetch_scores_only_verified_slice_and_keeps_parent_bytes(tmp_path):
    record, protocol, planned, prepared = legacy_prefetch_fixture()
    receipt = tmp_path / "retrieval.json"
    receipt.write_text(json.dumps(record))
    with (patch.object(runner, "comparison_plan", return_value=(["pair"], [])) as compare,
          pytest.raises(ValueError, match="contract changed")):
        runner.read_prefetch(receipt, protocol, prepared, {}, None, reuse=True, require_query_provenance=True)
    compare.assert_not_called()

    case, index = next(iter(prepared))
    histories = {case: [("session", "message")]}
    with patch.object(runner, "comparison_plan", return_value=(["pair"], [])) as compare:
        raw, plan, excluded, host = runner.read_prefetch(
            receipt, protocol, prepared, histories, None, reuse=True, legacy_units=planned,
        )
    assert (raw, plan, excluded, host) == (receipt.read_bytes(), ["pair"], [], "T440-24")
    scoped, native_protocol, prepared_arg, histories_arg, _ = compare.call_args.args
    assert scoped["rows"] == [{"case": case, "index": index}]
    assert scoped["histories"] == {case: record["histories"][case]}
    assert native_protocol["history_offset"] == 2 and native_protocol["count"] == 1
    assert native_protocol["selected_units_sha256"] == protocol["selected_units_sha256"]
    assert "frozen_candidate_protocol_sha256" not in native_protocol
    assert prepared_arg == prepared and histories_arg == histories
    assert compare.call_args.kwargs["arm_order_units"] == planned
    assert json.loads(raw) == record


@pytest.mark.parametrize(("change", "expected_error"), [
    ("parent_digest", "declared frozen shard"),
    ("missing_history", "declared frozen shard"),
    ("wrong_order", "declared frozen shard"),
    ("noncontained", "do not match a slice"),
    ("query_contract", "lacks verified outgoing query provenance"),
    ("generation_gate", "differs from the frozen scoring contract"),
])
def test_legacy_prefetch_rejects_incompatible_parent(change, expected_error):
    record, expected, planned, prepared = legacy_prefetch_fixture()
    if change == "parent_digest":
        record["protocol"]["selected_units_sha256"] = "wrong"
    elif change == "missing_history":
        record["histories"].pop("history-2")
    elif change == "wrong_order":
        record["rows"].reverse()
    elif change == "noncontained":
        expected.update(history_offset=0, selected_units_sha256=runner.fingerprint(planned[:1]))
        prepared = dict.fromkeys(planned[:1])
    elif change == "query_contract":
        del record["memos_recall_input"]
    else:
        expected["generation_gate_sha256"] = "other-gate"
    with pytest.raises(ValueError, match=expected_error):
        runner.legacy_prefetch_slice(record, expected, planned, prepared)


@pytest.mark.parametrize('ready', [True, False])
@pytest.mark.parametrize('strict', [True, False])
def test_prefetch_check_does_not_create_scoring_output(tmp_path, monkeypatch, capsys, ready, strict):
    monkeypatch.delenv('MODEL_ENDPOINT', raising=False)
    (tmp_path / 'gate').mkdir()
    (tmp_path / 'gate' / 'limit').write_text('2\n')
    args = Namespace(audit_only=False, prefetch_retrieval=False, reuse_advanced_answer=False,
                     generation_gate=tmp_path / 'gate', check_prefetched_retrieval=True,
                     prefetched_retrieval=tmp_path / 'retrieval.json', reuse_prefetched_retrieval=True,
                     require_query_provenance=strict,
                     output=tmp_path / 'scoring')
    raw = json.dumps({'memos_recall_input': runner.MEMOS_RECALL_INPUT} if strict else {}).encode()
    with (patch.object(runner, 'frozen_inputs', AsyncMock(return_value=(
            {'a': 1, 'b': 2}, {}, {'model': 'qwen', 'source_sha256': 'source-digest'}, None, {}, 'host'))),
          patch.object(runner, 'read_prefetch', return_value=(
               raw, ['a'] if ready else [],
               [{'reason': 'missing_validated_advanced_context'}] * (1 if ready else 2), 'host')) as read_prefetch,
          patch.object(runner.platform, 'node', return_value='host'),
          patch.object(runner, 'shared_environment', return_value=True),
          patch.object(runner, 'run', AsyncMock()) as scoring):
        if ready:
            assert asyncio.run(runner.main(args)) == 0
            assert json.loads(capsys.readouterr().out) == {
                'planned': 2, 'ready': 1, 'excluded': 1, 'source_sha256': 'source-digest',
                 'generation_gate_limit_at_check': 2,
                 'memos_query_provenance_verified': strict,
                'excluded_by_reason': {'missing_validated_advanced_context': 1},
                 'retrieval_sha256': sha256(raw).hexdigest(),
            }
        else:
            with pytest.raises(ValueError, match='no eligible pairs'):
                asyncio.run(runner.main(args))
    scoring.assert_not_awaited()
    assert read_prefetch.call_args.kwargs == ({'reuse': True, 'require_query_provenance': True} if strict else {'reuse': True})
    assert not args.output.exists()


@pytest.mark.parametrize('endpoint', [None, '', '   '])
def test_online_launch_rejects_missing_endpoint_before_reconstruction(tmp_path, monkeypatch, endpoint):
    monkeypatch.setenv('BEST_MEMORY_API_KEY', 'fixture')
    if endpoint is None:
        monkeypatch.delenv('MODEL_ENDPOINT', raising=False)
    else:
        monkeypatch.setenv('MODEL_ENDPOINT', endpoint)
    args = Namespace(audit_only=False, output=tmp_path / 'scoring')
    with (patch.object(runner, 'frozen_inputs', AsyncMock()) as reconstruct,
          pytest.raises(ValueError, match='requires MODEL_ENDPOINT')):
        asyncio.run(runner.main(args))
    reconstruct.assert_not_awaited()
    assert not args.output.exists()


@pytest.mark.parametrize('key', [None, '', '   '])
def test_online_launch_rejects_missing_credentials_before_output(tmp_path, monkeypatch, key):
    endpoint = 'https://gateway.example.invalid/v1'
    monkeypatch.setenv('MODEL_ENDPOINT', endpoint)
    if key is None:
        monkeypatch.delenv('BEST_MEMORY_API_KEY', raising=False)
    else:
        monkeypatch.setenv('BEST_MEMORY_API_KEY', key)
    args = Namespace(audit_only=False, prefetch_retrieval=False, reuse_advanced_answer=False,
                     generation_gate=tmp_path / 'gate', output=tmp_path / 'scoring')
    with (patch.object(runner, 'frozen_inputs', AsyncMock()) as reconstruct,
          pytest.raises(ValueError, match='requires BEST_MEMORY_API_KEY')):
        asyncio.run(runner.main(args))
    reconstruct.assert_not_awaited()
    assert not args.output.exists()


@pytest.mark.parametrize(('source', 'validator'), [('prefetched_retrieval', 'read_prefetch'),
                                                    ('reuse_memos_from', 'archived_competitor')])
def test_online_archived_input_mismatch_does_not_create_receipt(tmp_path, monkeypatch, source, validator):
    endpoint = 'https://gateway.example.invalid/v1'
    monkeypatch.setenv('MODEL_ENDPOINT', endpoint)
    monkeypatch.setenv('BEST_MEMORY_API_KEY', 'fixture')
    gate = runner.GenerationGate(tmp_path / 'gate')
    gate.set_limit(1)
    args = Namespace(audit_only=False, prefetch_retrieval=False, reuse_advanced_answer=False,
                     generation_gate=gate.directory, output=tmp_path / 'scoring', prefetched_retrieval=None,
                     reuse_memos_from=None, reanswer_incomplete_from=None, reuse_prefetched_retrieval=False)
    setattr(args, source, tmp_path / 'archived-retrieval')
    protocol = {'expected_endpoint_sha256': runner.fingerprint(endpoint)}
    with (patch.object(runner, 'frozen_inputs', AsyncMock(return_value=({}, {}, protocol, None, {}, 'host'))),
          patch.object(runner, validator, side_effect=ValueError('archived input mismatch')),
          pytest.raises(ValueError, match='archived input mismatch')):
        asyncio.run(runner.main(args))
    assert not args.output.exists()


def test_strict_online_launch_rejects_real_legacy_receipt_before_output(tmp_path, monkeypatch):
    endpoint = 'https://gateway.example.invalid/v1'
    monkeypatch.setenv('MODEL_ENDPOINT', endpoint)
    monkeypatch.setenv('BEST_MEMORY_API_KEY', 'fixture')
    gate = runner.GenerationGate(tmp_path / 'gate')
    gate.set_limit(1)
    receipt = tmp_path / 'retrieval.json'
    receipt.write_text(json.dumps({'protocol': {}, 'rows': []}))
    args = Namespace(audit_only=False, prefetch_retrieval=False, reuse_advanced_answer=False,
                     generation_gate=gate.directory, output=tmp_path / 'scoring', prefetched_retrieval=receipt,
                     reuse_memos_from=None, reanswer_incomplete_from=None, reuse_prefetched_retrieval=True,
                     require_query_provenance=True)
    protocol = {'expected_endpoint_sha256': runner.fingerprint(endpoint)}
    with (patch.object(runner, 'frozen_inputs', AsyncMock(return_value=({}, {}, protocol, None, {}, 'host'))),
          patch.object(runner, 'run', AsyncMock()) as scoring,
          pytest.raises(ValueError, match='lacks verified outgoing query provenance')):
        asyncio.run(runner.main(args))
    scoring.assert_not_awaited()
    assert not args.output.exists()


@pytest.mark.parametrize('limit', [None, '', 'garbled', '0', '-1'])
def test_generation_gate_rejects_unusable_capacity(tmp_path, limit):
    if limit is not None:
        (tmp_path / 'limit').write_text(limit)
    with pytest.raises(ValueError, match='shared generation gate'):
        runner.verify_generation_gate(runner.GenerationGate(tmp_path))


@pytest.mark.parametrize(('worker', 'source', 'shared'), [('other', 'host', True), ('other', 'other', True),
                                                         ('host', 'host', False)])
def test_prefetch_host_rejects_incompatible_environments(worker, source, shared):
    with (patch.object(runner.platform, 'node', return_value='host'),
          patch.object(runner, 'shared_environment', return_value=shared),
          pytest.raises(ValueError, match='matching native worker and scoring host')):
        runner.verify_prefetch_host(worker, source, 'qwen')
