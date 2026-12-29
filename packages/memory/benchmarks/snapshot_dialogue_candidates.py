"""从同一冻结协议的候选归档创建整段开发历史的评分快照。"""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from answer_dialogue_memos import whole_history_slice
from audit_local_archive import archived_omni_question
from configured_candidate import CONFIGURED
from formation_snapshot import tree_digest
from local_evaluation import write_json
from product_baseline import fingerprint
from replay_omni_contexts import closed_history_rows, local_dialogue_context, supports_closed_history_replay


def snapshot_candidates(sources, output, *, history_offset, count):
    if not sources or history_offset < 0 or count < 1:
        raise ValueError("Expected candidate receipts and a positive whole-history slice")
    output = output.absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    files = [path.absolute() for path in sources]
    if len(set(files)) != len(files) or any(path.resolve() != path for path in files):
        raise ValueError("Expected distinct candidate receipts without symlinks")
    raw = [path.read_bytes() for path in files]
    documents = [json.loads(data) for data in raw]
    protocol = documents[0]["protocol"]
    assembly = documents[0].get("candidate_assembly")
    if not assembly or not supports_closed_history_replay(protocol) or protocol["profiles"] != [CONFIGURED]:
        raise ValueError("Expected a persistent frozen candidate development archive")
    planned = list(map(tuple, protocol["screening"]["units"]))
    units = whole_history_slice(planned, history_offset, count)
    by_case = defaultdict(list)
    for unit in units:
        by_case[unit[0]].append(unit)

    owners = {}
    rows = {}
    for number, document in enumerate(documents):
        if document["protocol"] != protocol or document.get("candidate_assembly") != assembly:
            raise ValueError("Candidate protocol or assembly differs across receipts")
        present = {(row["case"], row["index"]) for row in document["rows"]}
        for case, wanted in by_case.items():
            if present.isdisjoint(wanted):
                continue
            if case in owners:
                raise ValueError("Selected history occurs in more than one candidate receipt")
            selected = closed_history_rows(document, wanted)
            owners[case] = number
            rows.update(zip(wanted, selected, strict=True))
    if set(owners) != set(by_case):
        raise ValueError("Selected history is missing from the candidate receipts")

    manifest_paths = [path.parent / "auxiliary/manifest.json" for path in files]
    if any(path.resolve() != path for path in manifest_paths):
        raise ValueError("Unexpected link in a candidate auxiliary manifest")
    manifests = [path.read_bytes() for path in manifest_paths]
    if any(sha256(manifest).hexdigest() != protocol["auxiliary_manifest"] for manifest in manifests):
        raise ValueError("Candidate auxiliary manifest differs from its protocol")

    with TemporaryDirectory(prefix=".candidate-snapshot-", dir=output.parent) as temporary:
        root = Path(temporary)
        derived = root / f'{protocol["kind"]}.json'
        original = root / "input-receipts"
        histories = root / "tasks" / derived.stem
        auxiliary = root / "auxiliary"
        for path in (original, histories, auxiliary):
            path.mkdir(parents=True)
        (auxiliary / "manifest.json").write_bytes(manifests[0])
        inputs = []
        for number, (path, data) in enumerate(zip(files, raw, strict=True)):
            copy = original / f"{number + 1:03d}.json"
            copy.write_bytes(data)
            inputs.append({"source": str(path), "snapshot": str(copy.relative_to(root)),
                           "sha256": sha256(data).hexdigest()})

        copied = []
        for case, wanted in by_case.items():
            owner = owners[case]
            source = files[owner]
            directory, _ = archived_omni_question(source, *wanted[0])
            target = histories / directory.name
            digest = tree_digest(directory)
            shutil.copytree(directory, target, symlinks=True)
            if tree_digest(target) != digest:
                raise ValueError("Candidate history changed while being copied")

            for unit in wanted:
                row = rows[unit]
                _, saved = archived_omni_question(derived, *unit)
                arm = row["arms"][CONFIGURED]
                if arm.get("error_stage") == "recall":
                    if saved.get("results") != row:
                        raise ValueError("Recall failure differs from its archived question")
                    continue
                context = local_dialogue_context(derived, row, arm, protocol["budget"])
                if context is not None and sha256(context.encode()).hexdigest() != arm["context_sha256"]:
                    raise ValueError("Candidate context differs from its archived fingerprint")
            copied.append({"case": case, "input": owner + 1, "tree_sha256": tree_digest(target)})

        provenance = root / "provenance.json"
        write_json(provenance, {"history_offset": history_offset, "count": count,
                               "protocol_sha256": fingerprint(protocol), "inputs": inputs, "histories": copied})
        write_json(derived, {"protocol": protocol, "candidate_assembly": assembly,
                             "rows": [rows[unit] for unit in units],
                             "provenance_sha256": sha256(provenance.read_bytes()).hexdigest()})
        root.rename(output)
    return output / derived.name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--history-offset", type=int, required=True)
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    print(snapshot_candidates(args.source, args.output, history_offset=args.history_offset, count=args.count))
