import json
from hashlib import sha256

import pytest

from native_slice_ledger import exact_paired_p, ledger, missing_pair_bounds


@pytest.mark.parametrize(('counts', 'expected'), [((65, 61, 52, 47), (100 / 65, 900 / 65)),
                                                   ((5, 5, 0, 1), (-20, -20)),
                                                   ((5, 0, 0, 0), (-100, 100))])
def test_missing_pair_bounds(counts, expected):
    totals = dict(zip(('planned', 'valid', 'candidate', 'control'), counts, strict=True))
    assert missing_pair_bounds(totals) == pytest.approx(expected)


def test_missing_pair_bounds_are_undefined_without_planned_pairs():
    assert missing_pair_bounds({'planned': 0}) is None


@pytest.mark.parametrize(('wins', 'losses', 'expected'), [(0, 0, 1), (3, 3, 1), (5, 3, 0.7265625),
                                                         (3, 5, 0.7265625), (5, 0, 0.0625)])
def test_exact_paired_p_uses_only_discordant_pairs(wins, losses, expected):
    assert exact_paired_p(wins, losses) == expected


def shard(path, case, control, candidate, *, formal=False, repeat_planned=False, **overrides):
    path.mkdir()
    planned = [{'case': case, 'index': '0'}, {'case': case + '-excluded', 'index': '0'}]
    if repeat_planned:
        planned.append(planned[-1])
    retrieval = json.dumps({'rows': planned}).encode()
    protocol = dict(kind='longmemeval-s', source_sha256='source', dataset_sha256='dataset', model='model',
                    budget=48000, limit=160, seed='dev', omni_commit='omni', advanced_configuration={},
                    auxiliary_config_sha256='aux', auxiliary_manifest_sha256='manifest',
                    answer_max_tokens=8192, answer_thinking=True, judge_max_tokens=512, judge_thinking=False,
                    endpoint_sha256='gateway', expected_endpoint_sha256='gateway',
                    worker_endpoint_sha256='worker-gateway', shared_gateway=True, generation_gate_sha256='gate',
                    formal=formal, memos_receipt_sha256=sha256(retrieval).hexdigest())
    protocol.update(overrides)
    raw = json.dumps(dict(protocol=protocol,
                          rows=[dict(case=case, index='0', arms={'memos-oss': {'correct': control},
                                                                'configured': {'correct': candidate}})])).encode()
    (path / 'native.json').write_bytes(raw)
    (path / 'retrieval.json').write_bytes(retrieval)
    (path / 'verification.json').write_text(json.dumps(dict(receipt_sha256=sha256(raw).hexdigest(),
                                                           baseline_correct=int(control), candidate_correct=int(candidate),
                                                           wins=int(candidate > control), losses=int(candidate < control),
                                                           planned=2, attempted=1, valid=1, invalid=0, formal=formal,
                                                           retrieval_excluded=planned[1:2])))
    return path


def test_failed_arm_is_not_a_loss_or_valid_pair(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    native, proof = a / 'native.json', a / 'verification.json'
    receipt = json.loads(native.read_bytes())
    receipt['rows'][0]['arms']['configured'] = {'error': 'EmptyLengthLimitError', 'error_stage': 'answer'}
    raw = json.dumps(receipt).encode()
    native.write_bytes(raw)
    audit = json.loads(proof.read_bytes())
    audit.update(receipt_sha256=sha256(raw).hexdigest(), valid=0, invalid=1, baseline_correct=0, losses=0)
    proof.write_text(json.dumps(audit))
    assert ledger([a]) == dict(planned=2, valid=0, control=0, candidate=0, wins=0, ties=0, losses=0)
    totals = ledger([a], include_coverage=True)
    assert (totals['attempted'], totals['retrieval_excluded'], totals['scoring_invalid']) == (1, 1, 1)


@pytest.mark.parametrize('field,value', [('attempted', 2), ('invalid', 1), ('attempted', True)])
def test_rejects_inconsistent_attempt_counts(tmp_path, field, value):
    a = shard(tmp_path / 'a', 'a', True, False)
    proof = a / 'verification.json'
    audit = json.loads(proof.read_bytes())
    audit[field] = value
    proof.write_text(json.dumps(audit))
    with pytest.raises(ValueError, match='Unverified'):
        ledger([a])


def test_rejects_exclusion_for_attempted_question(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    proof = a / 'verification.json'
    audit = json.loads(proof.read_bytes())
    audit['retrieval_excluded'] = [{'case': 'a', 'index': '0'}]
    proof.write_text(json.dumps(audit))
    with pytest.raises(ValueError, match='exclusions differ'):
        ledger([a])


def test_rejects_duplicate_retrieval_row_even_when_unique_count_matches(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False, repeat_planned=True)
    with pytest.raises(ValueError, match='Duplicate or inconsistent planned pairs'):
        ledger([a])


def test_rejects_overlap_between_excluded_and_scored_questions(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    b = shard(tmp_path / 'b', 'a-excluded', False, True)
    with pytest.raises(ValueError, match='Duplicate or inconsistent planned pairs'):
        ledger([a, b])


def test_rejects_verification_score_disagreement(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    proof = a / 'verification.json'
    data = json.loads(proof.read_bytes())
    data['candidate_correct'] = 1
    proof.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='Verification totals differ'):
        ledger([a])


def test_counts_unique_development_pairs(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    b = shard(tmp_path / 'b', 'b', False, True)
    assert ledger([a, b]) == dict(planned=4, valid=2, control=1, candidate=1, wins=1, ties=0, losses=1)
    with pytest.raises(ValueError, match='Duplicate shard'):
        ledger([a, a])


def test_rejects_same_question_across_distinct_receipts(tmp_path):
    a = shard(tmp_path / 'a', 'same-case', True, False)
    b = shard(tmp_path / 'b', 'same-case', False, True)
    with pytest.raises(ValueError, match='Duplicate or inconsistent planned pairs'):
        ledger([a, b])


def test_rejects_boolean_denominator(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    proof = a / 'verification.json'
    data = json.loads(proof.read_bytes())
    data['valid'] = True
    proof.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='Unverified'):
        ledger([a])


@pytest.mark.parametrize('filename', ['native.json', 'retrieval.json'])
def test_rejects_modified_artifact(tmp_path, filename):
    a = shard(tmp_path / 'a', 'a', True, False)
    p = a / filename
    p.write_bytes(p.read_bytes() + b' ')
    with pytest.raises(ValueError, match='Unverified'):
        ledger([a])


def test_rejects_formal_and_mixed_cohorts(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    b = shard(tmp_path / 'b', 'b', True, False, budget=60000)
    c = shard(tmp_path / 'c', 'c', True, False, formal=True)
    with pytest.raises(ValueError, match='Different development cohort'):
        ledger([a, b])
    with pytest.raises(ValueError, match='Unverified'):
        ledger([c])


@pytest.mark.parametrize('overrides', [dict(shared_gateway=False), dict(endpoint_sha256='other'),
                                        dict(expected_endpoint_sha256='other')])
def test_rejects_unshared_or_unexpected_gateway_even_for_one_shard(tmp_path, overrides):
    a = shard(tmp_path / 'a', 'a', True, False, **overrides)
    with pytest.raises(ValueError, match='Unverified'):
        ledger([a])


@pytest.mark.parametrize('overrides', [dict(judge_thinking=True),
                                        dict(endpoint_sha256='other', expected_endpoint_sha256='other'),
                                        dict(generation_gate_sha256='other'),
                                        dict(auxiliary_manifest_sha256='other'),
                                        dict(advanced_configuration={'preset_version': 'other'})])
def test_rejects_changed_generation_or_assembly(tmp_path, overrides):
    a = shard(tmp_path / 'a', 'a', True, False)
    b = shard(tmp_path / 'b', 'b', True, False, **overrides)
    with pytest.raises(ValueError, match='Different development cohort'):
        ledger([a, b])
