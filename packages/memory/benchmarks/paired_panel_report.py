"""Summarize fully evaluated receipts on their common valid question set."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys


def paired(left, right):
    counts = Counter(zip(left, right, strict=True))
    count = len(left)
    wins, losses = counts[True, False], counts[False, True]
    discordant = wins + losses
    return {
        "n": count,
        "candidate_correct": sum(left),
        "comparator_correct": sum(right),
        "candidate_accuracy": sum(left) / count,
        "comparator_accuracy": sum(right) / count,
        "delta_pp": 100 * (sum(left) - sum(right)) / count,
        "wins": wins,
        "losses": losses,
        "ties": count - discordant,
    }


def valid(arms, name):
    return type(arms.get(name, {}).get("correct")) is bool


def load(path, expected_panel):
    receipt = json.loads(path.read_text())
    if receipt["protocol"]["panel"] != expected_panel:
        raise ValueError(f"{path.name}: frozen panel mismatch")
    rows = {(r["bench"], r["case"], r["index"]): r["arms"] for r in receipt["rows"]}
    if len(rows) != len(receipt["rows"]):
        raise ValueError(f"{path.name}: duplicate rows")
    return receipt["protocol"], rows


def main():
    baseline, manifest, *candidates = map(Path, sys.argv[1:])
    expected_panel = json.loads(manifest.read_text())["protocol"]["panel"]
    original_protocol, original = load(baseline, expected_panel)
    result = {"panel_sha256": sha256(manifest.read_bytes()).hexdigest(), "profiles": []}
    for path in [baseline, *candidates]:
        protocol, rows = load(path, expected_panel)
        for name in (
            "seed",
            "model",
            "panel",
            "persona_sha",
            "ledger_sha",
            "locomo_sha",
            "answer_thinking",
            "answer_max_tokens",
            "budget",
            "limit",
            "engine_tree_sha",
            "harness_sha",
        ):
            if protocol[name] != original_protocol[name]:
                raise ValueError(f"{path.name}: protocol differs in {name}")
        record = {
            "profile": protocol["profile"],
            "receipt": path.name,
            "sha256": sha256(path.read_bytes()).hexdigest(),
            "benchmarks": {},
        }
        for bench in ("persona", "locomo"):
            keys = sorted(
                key
                for key in rows.keys() & original.keys()
                if key[0] == bench
                and all(
                    valid(rows[key], name) and valid(original[key], name)
                    for name in ("best_memory", "full_context")
                )
            )
            if len(keys) < 100:
                raise ValueError(f"{path.name}: {bench} has only {len(keys)} jointly valid rows")
            if any(rows[key]["full_context"] != original[key]["full_context"] for key in keys):
                raise ValueError(f"{path.name}: paired baseline differs")
            candidate = [rows[key]["best_memory"]["correct"] for key in keys]
            full = [original[key]["full_context"]["correct"] for key in keys]
            chunked = [original[key]["best_memory"]["correct"] for key in keys]
            record["benchmarks"][bench] = {
                "vs_full_context": paired(candidate, full),
                "vs_chunked_timeline": paired(candidate, chunked),
                "paired_key_sha256": sha256(
                    json.dumps(keys, separators=(",", ":")).encode()
                ).hexdigest(),
                "candidate_valid": sum(
                    1
                    for key, a in rows.items()
                    if key[0] == bench and valid(a, "best_memory") and valid(a, "full_context")
                ),
            }
        result["profiles"].append(record)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
