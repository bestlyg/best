"""离线核对旧面板与官方公开复验的重合。只用身份、原始会话及题面，不判断答案或推荐策略。"""

import argparse
from collections import Counter
import json
from pathlib import Path

from prepare_persona_ledger import BENCHMARK_SHA, load_benchmark
from smoke import digest


def persona_overlap(root, frozen, excluded):
    """以完整用户为单位。旧台账和新台账摘要不同时，另行报告原历史文件是否一致。"""
    data = root / "data"
    official = data / "persona-full-ed956dea"
    ledger = official / "official-benchmark.json"
    people = load_benchmark(official, ledger)
    if BENCHMARK_SHA != frozen["persona_sha"]:
        raise ValueError("Unexpected PersonaMem snapshot")
    held = [(r["case"], r["index"]) for r in frozen["panel"] if r["bench"] == "persona"]
    cases = {key for key, _ in held}
    prior = {r["case"] for r in excluded if r["bench"] == "persona"} & people.keys()
    dev = json.loads((data / "official-val-ledger-v2.json").read_bytes())
    sizes = {key: len(value["ordered_options_sha"]) for key, value in people.items()}
    if (len(held) != len(set(held)) or any(not 0 <= i < sizes[key] for key, i in held)
            or cases & prior or cases & dev.keys()):
        raise ValueError("Invalid or overlapping frozen PersonaMem users")
    same = 0
    for info in people.values():
        if digest(official / info["history"]) != info["sha256"]:
            raise ValueError("Changed official history")
        same += digest(data / "persona-v1" / info["history"]) == info["sha256"]
    return {"users": len(people), "questions": sum(sizes.values()), "val_intersection": len(people.keys() & dev.keys()),
            "previous_users": len(prior), "questions_from_previous_users": sum(sizes[k] for k in prior),
            "frozen_users": len(cases), "frozen_questions": len(held),
            "all_questions_from_frozen_users": sum(sizes[k] for k in cases),
            "other_users": len(people.keys() - prior - cases), "matching_history_files": same,
            "csv_sha256": BENCHMARK_SHA, "ledger_sha256": digest(ledger),
            "old_ledger_sha256": frozen["ledger_sha"], "val_ledger_sha256": digest(data / "official-val-ledger-v2.json")}


def locomo_overlap(root, frozen, receipts):
    """两套分发的题号不同。先确认整段历史相同，再按同一历史中的题面精确匹配。"""
    upstream = root / "upstream"
    source = upstream / "OmniMemEval-ff13e4a5/data/locomo/locomo10.json"
    dataset = digest(source)
    cases = {r["sample_id"]: r for r in json.loads(source.read_bytes())}
    original = {}
    for path in sorted((upstream / "AgentMemoryBench/data/locomo").glob("locomo*.json")):
        if digest(path) != frozen["locomo_sha"][path.name]:
            raise ValueError("Different AgentMemoryBench dialogue")
        case, = json.loads(path.read_bytes())
        if case["conversation"] != cases[case["sample_id"]]["conversation"]:
            raise ValueError("Different dialogue history")
        original[path.stem] = case
    if len(original) != len(frozen["locomo_sha"]) or {v["sample_id"] for v in original.values()} != cases.keys():
        raise ValueError("Missing dialogue histories")
    keys = set()
    for row in frozen["panel"]:
        if row["bench"] == "locomo":
            case = original[row["case"]]
            keys.add((case["sample_id"], case["qa"][row["index"]]["question"]))
    frequency = Counter((k, q["question"]) for k, c in cases.items() for q in c["qa"] if q["category"] in (1, 2, 3, 4))
    full_histories = {key for key, _ in keys}
    observed = {}
    for path in receipts:
        doc = json.loads(path.read_bytes())
        p = doc["protocol"]
        identities = {(r["case"], int(r["index"])) for r in doc["rows"]}
        if (p["kind"] != "locomo" or p["dataset"] != dataset or len(identities) != len(doc["rows"])
                or len(identities) != p["questions"] or path.name in observed
                or any(i < 0 or i >= len(cases[key]["qa"]) for key, i in identities)):
            raise ValueError("Expected complete distinct Omni dialogue receipts")
        texts = {(key, cases[key]["qa"][i]["question"]) for key, i in identities}
        observed[path.name] = {"sha256": digest(path), "attempted": len(identities),
                               "distinct_texts": len(texts), "matching_texts": len(texts & keys),
                               "shared_histories": len(full_histories & {key for key, _ in texts})}
    return {"dataset_sha256": dataset, "shared_histories": len(full_histories), "frozen_texts": len(keys),
            "unique_matches": sum(frequency[k] == 1 for k in keys),
            "ambiguous": sum(frequency[k] > 1 for k in keys),
            "unmatched": sum(not frequency[k] for k in keys), "receipts": observed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--locomo-receipt", type=Path, action="append", required=True)
    args = parser.parse_args()
    panel = Path(__file__).with_name("holdout-panel-v1.json")
    exclusions = panel.with_name("holdout-exclusions-v1.json")
    frozen = json.loads(panel.read_bytes())["protocol"]
    if (digest(panel) != "e1d01a44bfdf49f66db3254c21df48390caf5351911db7e77c86ac3d1eb123ca"
            or digest(exclusions) != frozen["exclusions_sha"]):
        raise ValueError("Unexpected historical panel or exclusions")
    excluded = json.loads(exclusions.read_bytes())["protocol"]["panel"]
    print(json.dumps({"independence_verified": False, "panel_sha256": digest(panel),
                      "exclusions_sha256": digest(exclusions), "auditor_sha256": digest(Path(__file__)),
                      "persona": persona_overlap(args.root, frozen, excluded),
                      "locomo": locomo_overlap(args.root, frozen, args.locomo_receipt)}, indent=2))
