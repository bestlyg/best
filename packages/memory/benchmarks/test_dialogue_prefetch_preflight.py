import asyncio
from argparse import Namespace
from unittest.mock import AsyncMock, patch

import answer_dialogue_memos as runner
import pytest


def test_prefetch_check_does_not_create_scoring_output(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv('MODEL_ENDPOINT', raising=False)
    args = Namespace(audit_only=False, prefetch_retrieval=False, reuse_advanced_answer=False,
                     generation_gate=tmp_path / 'gate', check_prefetched_retrieval=True,
                     prefetched_retrieval=tmp_path / 'retrieval.json', reuse_prefetched_retrieval=True,
                     output=tmp_path / 'scoring')
    with (patch.object(runner, 'frozen_inputs', AsyncMock(return_value=(
            {'a': 1, 'b': 2}, {}, {'model': 'qwen'}, None, {}, 'host'))),
          patch.object(runner, 'read_prefetch', return_value=(b'', ['a'], ['b'], 'host')),
          patch.object(runner.platform, 'node', return_value='host'),
          patch.object(runner, 'shared_environment', return_value=True),
          patch.object(runner, 'run', AsyncMock()) as scoring):
        assert asyncio.run(runner.main(args)) == 0
    scoring.assert_not_awaited()
    assert not args.output.exists()
    assert '"ready": 1' in capsys.readouterr().out


@pytest.mark.parametrize(('worker', 'source', 'shared'), [('other', 'host', True), ('other', 'other', True),
                                                         ('host', 'host', False)])
def test_prefetch_host_rejects_incompatible_environments(worker, source, shared):
    with (patch.object(runner.platform, 'node', return_value='host'),
          patch.object(runner, 'shared_environment', return_value=shared),
          pytest.raises(ValueError, match='matching native worker and scoring host')):
        runner.verify_prefetch_host(worker, source, 'qwen')
