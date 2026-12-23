"""Summarize explicitly selected, verified native development shards offline."""

import json
from argparse import ArgumentParser
from hashlib import sha256

COHORT_FIELDS = (
    "kind", "source_sha256", "dataset_sha256", "model", "budget", "limit", "seed", "omni_commit",
    "advanced_configuration", "auxiliary_config_sha256", "auxiliary_manifest_sha256",
    "answer_max_tokens", "answer_thinking", "judge_max_tokens", "judge_thinking",
    "endpoint_sha256", "worker_endpoint_sha256", "shared_gateway",
)


def ledger(shards):
    seen = set()
    identity = None
    receipts = set()
    counts = dict(planned=0, valid=0, control=0, candidate=0, wins=0, ties=0, losses=0)
    for directory in shards:
        raw = (directory / "native.json").read_bytes()
        receipt = json.loads(raw)
        proof = json.loads((directory / "verification.json").read_bytes())
        protocol = receipt["protocol"]
        rows = receipt["rows"]
        digest = sha256(raw).hexdigest()
        if (proof["receipt_sha256"] != digest
                or protocol["memos_receipt_sha256"] != sha256((directory / "retrieval.json").read_bytes()).hexdigest()
                or proof["formal"] is not False or protocol["formal"] is not False
                or type(proof["valid"]) is not int or type(proof["planned"]) is not int
                or proof["valid"] != len(rows) or proof["planned"] < len(rows)):
            raise ValueError(f"Unverified development shard: {directory}")
        if digest in receipts:
            raise ValueError(f"Duplicate shard receipt: {directory}")
        receipts.add(digest)
        current = tuple(protocol[k] for k in COHORT_FIELDS)
        if identity is not None and current != identity:
            raise ValueError(f"Different development cohort: {directory}")
        identity = current
        counts["planned"] += proof["planned"]
        for row in rows:
            key = row["case"], str(row["index"])
            control, candidate = (row["arms"][arm]["correct"] for arm in ("memos-oss", "configured"))
            if key in seen or type(control) is not bool or type(candidate) is not bool:
                raise ValueError(f"Duplicate or invalid pair: {key}")
            seen.add(key)
            counts["valid"] += 1
            counts["control"] += control
            counts["candidate"] += candidate
            counts["wins"] += candidate > control
            counts["ties"] += candidate == control
            counts["losses"] += candidate < control
    return counts


if __name__ == "__main__":
    from pathlib import Path

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("shards", type=Path, nargs="+", help="Explicitly audited pilot directories")
    print(json.dumps(ledger(parser.parse_args().shards), sort_keys=True))
