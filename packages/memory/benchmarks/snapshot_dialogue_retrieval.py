"""在前置检索仍在运行时，为已完成检索的整份开发历史创建评分快照。"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from answer_dialogue_memos import (
    MEMOS_RECALL_INPUT,
    prefetch_protocol,
    validate_worker,
    whole_history_slice,
)
from configured_candidate import CONFIGURED
from local_evaluation import write_json
from product_baseline import fingerprint
from qdrant_readiness import STORAGE_AUDITS
from replay_omni_contexts import closed_history_rows


def snapshot_retrieval(candidate, retrieval, output, *, history_offset, count):
    if history_offset < 0 or count < 1:
        raise ValueError("Expected a positive whole-history slice")
    output = output.absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    candidate_raw, retrieval_raw = candidate.read_bytes(), retrieval.read_bytes()
    source, record = json.loads(candidate_raw), json.loads(retrieval_raw)
    frozen, native = source["protocol"], record["protocol"]
    planned = list(map(tuple, frozen["screening"]["units"]))
    chosen = whole_history_slice(planned, history_offset, count)
    closed_history_rows(source, chosen)

    worker = record["worker"]
    frozen_sha = fingerprint(frozen)
    if (frozen["profiles"] != [CONFIGURED] or native["kind"] != frozen["kind"]
            or native["frozen_candidate_protocol_sha256"] != frozen_sha
            or native["dataset_sha256"] != frozen["dataset"]
            or native["generation_gate_sha256"] != frozen["generation_gate"]
            or native != prefetch_protocol(native) or native["formal"] is not False
            or record.get("memos_recall_input") != MEMOS_RECALL_INPUT
            or worker.get("storage_audit") not in STORAGE_AUDITS):
        raise ValueError("MemOS prefetch differs from the frozen candidate protocol")
    validate_worker(worker, native)

    offset = native.get("history_offset", 0)
    if offset < 0 or native["count"] < 1:
        raise ValueError("MemOS prefetch has an invalid whole-history window")
    original = whole_history_slice(planned, offset, native["count"])
    if "history_offset" in native:
        expected_digest = fingerprint(original)
    else:
        if original != planned:
            raise ValueError("MemOS prefetch needs an offset for a partial window")
        expected_digest = None
    if native.get("selected_units_sha256") != expected_digest:
        raise ValueError("MemOS prefetch differs from its declared whole-history window")

    rows = {(row["case"], row["index"]): row for row in record["rows"]}
    if len(rows) != len(record["rows"]) or list(rows) != original[:len(rows)]:
        raise ValueError("MemOS rows are not an ordered prefix of the declared window")
    # The writer may publish the next history's formation before publishing its first recall row.
    observed = {case for case, _ in rows}
    available = set(record["histories"])
    in_progress = {case for case, _ in original[len(rows):len(rows) + 1]}
    if not observed <= available <= observed | in_progress:
        raise ValueError("MemOS history records differ from the retrieved prefix")
    if not set(chosen) <= rows.keys():
        raise ValueError("Selected histories have not completed MemOS retrieval")

    scoped = dict(native, history_offset=history_offset, count=count, selected_units_sha256=fingerprint(chosen))
    histories = {case: record["histories"][case] for case, _ in chosen}
    derived = dict(record, protocol=scoped, rows=[rows[key] for key in chosen], histories=histories)
    with TemporaryDirectory(prefix=".retrieval-snapshot-", dir=output.parent) as temporary:
        root = Path(temporary)
        (root / "retrieval-original.json").write_bytes(retrieval_raw)
        write_json(root / "retrieval.json", derived)
        write_json(root / "provenance.json", {
            "candidate_sha256": sha256(candidate_raw).hexdigest(),
            "candidate_protocol_sha256": frozen_sha,
            "original_retrieval_sha256": sha256(retrieval_raw).hexdigest(),
            "retrieval_sha256": sha256((root / "retrieval.json").read_bytes()).hexdigest(),
            "history_offset": history_offset, "count": count, "selected_units_sha256": fingerprint(chosen),
        })
        root.rename(output)
    return output / "retrieval.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--retrieval", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--history-offset", type=int, required=True)
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    print(snapshot_retrieval(args.candidate, args.retrieval, args.output,
                             history_offset=args.history_offset, count=args.count))
