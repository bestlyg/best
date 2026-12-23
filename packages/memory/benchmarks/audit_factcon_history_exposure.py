"""用官方题面与执行回执核对 FactCon 各版本的历史接触范围。"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import pyarrow.parquet as pq

from official_memoryagentbench import DATA_SHA256
from smoke import digest


def audit(dataset: Path, receipts: list[Path]) -> dict:
    """任一历史已用于作答后，共用该完整历史的其他题亦不属于历史隔离留出。"""
    dataset_sha = digest(dataset)
    if dataset_sha != DATA_SHA256["Conflict_Resolution"]:
        raise ValueError("Unexpected Conflict Resolution dataset")
    variants = {}
    for row in pq.read_table(dataset, columns=["metadata", "context", "questions"]).to_pylist():
        source = row["metadata"]["source"]
        if not source.startswith("factconsolidation_"):
            continue
        text = row["context"]
        key = sha256(text.encode()).hexdigest()
        queries = tuple(" ".join(text.casefold().split()) for text in row["questions"])
        if source in variants:
            raise ValueError(f"Unexpected multiple histories in {source}")
        variants[source] = (key, text, queries)

    observed: dict[str, list[str]] = {}
    checked = {}
    for path in receipts:
        raw = path.read_bytes()
        receipt = json.loads(raw)
        protocol = receipt["protocol"]
        source = protocol["source"]
        history, _, queries = variants[source]
        pairs = receipt["rows"]
        indexes = {row["index"] for row in pairs}
        if (path.name in checked or protocol["dataset"] != dataset_sha or not pairs
                or len(indexes) != len(pairs) or not indexes <= set(range(len(queries)))
                or any(row["case"] != f"{history}:0" for row in pairs)):
            raise ValueError(f"Unexpected FactCon receipt {path.name}")
        checked[path.name] = {"sha256": sha256(raw).hexdigest(), "source": source, "attempted": len(pairs)}
        observed.setdefault(history, []).append(path.name)

    development = [variants[key] for key in ("factconsolidation_mh_32k", "factconsolidation_sh_32k")]
    development_questions = set().union(*(queries for _, _, queries in development))
    scopes = {}
    for name, (history, text, queries) in sorted(variants.items()):
        scopes[name] = {
            "history_sha256": history,
            "history_chars": len(text),
            "official_questions": len(queries),
            "attempted_history_receipts": observed.get(history, []),
            "contains_or_is_contained_in_32k": any(text in other or other in text for _, other, _ in development),
            "normalized_questions_shared_with_32k": len(set(queries) & development_questions),
        }
    return {
        "dataset_sha256": dataset_sha,
        "receipts": checked,
        "official_factcon_histories": len({item[0] for item in variants.values()}),
        "histories_attempted_in_receipts": len(observed),
        "scopes": scopes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, action="append", required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.dataset, args.receipt), ensure_ascii=False, indent=2, sort_keys=True))
