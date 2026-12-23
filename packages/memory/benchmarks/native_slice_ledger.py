"""Summarize explicitly selected, verified native development shards offline."""

import json
from argparse import ArgumentParser
from hashlib import sha256
from math import comb

COHORT_FIELDS = (
    "kind", "source_sha256", "dataset_sha256", "model", "budget", "limit", "seed", "omni_commit",
    "advanced_configuration", "auxiliary_config_sha256", "auxiliary_manifest_sha256",
    "answer_max_tokens", "answer_thinking", "judge_max_tokens", "judge_thinking",
    "endpoint_sha256", "expected_endpoint_sha256", "worker_endpoint_sha256", "shared_gateway",
    "generation_gate_sha256",
)


def ledger(shards, *, include_coverage=False):
    planned_seen = set()
    identity = None
    receipts = set()
    counts = dict(planned=0, valid=0, control=0, candidate=0, wins=0, ties=0, losses=0)
    attempted = 0
    for directory in shards:
        raw = (directory / "native.json").read_bytes()
        receipt = json.loads(raw)
        proof = json.loads((directory / "verification.json").read_bytes())
        protocol = receipt["protocol"]
        rows = receipt["rows"]
        retrieval = (directory / "retrieval.json").read_bytes()
        digest = sha256(raw).hexdigest()
        if (proof["receipt_sha256"] != digest
                or protocol["memos_receipt_sha256"] != sha256(retrieval).hexdigest()
                or proof["formal"] is not False or protocol["formal"] is not False
                or protocol["shared_gateway"] is not True
                or protocol["endpoint_sha256"] != protocol["expected_endpoint_sha256"]
                or type(proof["valid"]) is not int or type(proof["planned"]) is not int
                or type(proof["attempted"]) is not int or proof["attempted"] != len(rows)
                or type(proof["invalid"]) is not int or proof["invalid"] != len(rows) - proof["valid"]
                or not 0 <= proof["valid"] <= len(rows) <= proof["planned"]):
            raise ValueError(f"Unverified development shard: {directory}")
        if digest in receipts:
            raise ValueError(f"Duplicate shard receipt: {directory}")
        receipts.add(digest)
        current = tuple(protocol[k] for k in COHORT_FIELDS)
        if identity is not None and current != identity:
            raise ValueError(f"Different development cohort: {directory}")
        identity = current
        planned_rows = json.loads(retrieval)["rows"]
        planned_keys = {(row["case"], str(row["index"])) for row in planned_rows}
        if len(planned_rows) != len(planned_keys) or len(planned_keys) != proof["planned"] or planned_seen & planned_keys:
            raise ValueError(f"Duplicate or inconsistent planned pairs: {directory}")
        planned_seen.update(planned_keys)
        counts["planned"] += proof["planned"]
        attempted += len(rows)
        score_fields = {"control": "baseline_correct", "candidate": "candidate_correct", "wins": "wins", "losses": "losses"}
        before = {key: counts[key] for key in score_fields}
        previous_valid = counts["valid"]
        seen = set()
        for row in rows:
            key = row["case"], str(row["index"])
            if key not in planned_keys or key in seen:
                raise ValueError(f"Duplicate or invalid pair: {key}")
            seen.add(key)
            arms = [row["arms"][name] for name in ("memos-oss", "configured")]
            if any("error" in arm for arm in arms):
                continue
            control, candidate = (arm.get("correct") for arm in arms)
            if type(control) is not bool or type(candidate) is not bool:
                raise ValueError(f"Missing Boolean verdict for successful pair: {key}")
            counts["valid"] += 1
            counts["control"] += control
            counts["candidate"] += candidate
            counts["wins"] += candidate > control
            counts["ties"] += candidate == control
            counts["losses"] += candidate < control
        exclusions = proof["retrieval_excluded"]
        excluded_keys = {(row["case"], str(row["index"])) for row in exclusions}
        if len(excluded_keys) != len(exclusions) or excluded_keys != planned_keys - seen:
            raise ValueError(f"Verification exclusions differ from unattempted pairs: {directory}")
        if (proof["valid"] != counts["valid"] - previous_valid
                or any(type(proof[field]) is not int or proof[field] != counts[key] - before[key]
                       for key, field in score_fields.items())):
            raise ValueError(f"Verification totals differ from paired rows: {directory}")
    if include_coverage:
        counts.update(attempted=attempted, retrieval_excluded=counts["planned"] - attempted,
                      scoring_invalid=attempted - counts["valid"])
    return counts


def exact_paired_p(wins, losses):
    """Two-sided exact McNemar p-value; ties are not trials."""
    discordant = wins + losses
    return min(1.0, (2 * sum(comb(discordant, i) for i in range(min(wins, losses) + 1))) / (2 ** discordant))


def missing_pair_bounds(totals):
    """Worst and best score differences in percentage points over all planned pairs."""
    planned = totals["planned"]
    if not planned:
        return None
    missing = planned - totals["valid"]
    difference = totals["candidate"] - totals["control"]
    return [100 * (difference - missing) / planned, 100 * (difference + missing) / planned]


if __name__ == "__main__":
    from pathlib import Path

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("shards", type=Path, nargs="+", help="Explicitly audited pilot directories")
    parser.add_argument("--paired-test", action="store_true", help="Include the exploratory exact McNemar p-value")
    parser.add_argument("--missing-pair-bounds", action="store_true", help="Include worst/best planned-pair score differences")
    parser.add_argument("--coverage", action="store_true", help="Separate retrieval exclusions from scoring failures")
    args = parser.parse_args()
    totals = ledger(args.shards, include_coverage=args.coverage)
    if args.paired_test:
        totals["mcnemar_exact_p"] = exact_paired_p(totals["wins"], totals["losses"])
    if args.missing_pair_bounds:
        totals["missing_pair_bounds_pp"] = missing_pair_bounds(totals)
    print(json.dumps(totals, sort_keys=True))
