import json
from hashlib import sha256

import pytest

from native_slice_ledger import ledger


def shard(path, case, control, candidate, *, formal=False, budget=48000):
    path.mkdir()
    retrieval = b'{}'
    raw = json.dumps(dict(protocol=dict(kind='longmemeval-s', source_sha256='source',
                                       dataset_sha256='dataset', model='model', budget=budget, limit=160,
                                       formal=formal, memos_receipt_sha256=sha256(retrieval).hexdigest()),
                          rows=[dict(case=case, index='0', arms={'memos-oss': {'correct': control},
                                                                'configured': {'correct': candidate}})])).encode()
    (path / 'native.json').write_bytes(raw)
    (path / 'retrieval.json').write_bytes(retrieval)
    (path / 'verification.json').write_text(json.dumps(dict(receipt_sha256=sha256(raw).hexdigest(),
                                                           planned=2, valid=1, formal=formal)))
    return path


def test_counts_unique_development_pairs(tmp_path):
    a = shard(tmp_path / 'a', 'a', True, False)
    b = shard(tmp_path / 'b', 'b', False, True)
    assert ledger([a, b]) == dict(planned=4, valid=2, control=1, candidate=1, wins=1, ties=0, losses=1)
    with pytest.raises(ValueError, match='Duplicate'):
        ledger([a, a])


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
