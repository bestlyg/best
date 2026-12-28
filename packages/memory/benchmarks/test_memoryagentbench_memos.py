import json

import answer_dialogue_memos
import official_memoryagentbench
import pytest
from memoryagentbench_memos import read_reference, reference_inputs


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
    path.write_text(json.dumps(dict(receipt, memos_recall_input=answer_dialogue_memos.MEMOS_RECALL_INPUT)))
    ready, rejected, receipt_sha, host = read_reference(path, {}, {}, {}, None)
    assert ready == {("a", 0): row}
    assert not rejected
    assert host == "T440-24"
    path.write_text(path.read_text() + "\n")
    with pytest.raises(ValueError, match="differs"):
        read_reference(path, {}, {}, {}, None, expected_sha=receipt_sha)
