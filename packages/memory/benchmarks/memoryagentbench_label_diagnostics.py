"""核对 ICL 官方模板声明的 label 格式和严格 exact match 的差异。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from official_memoryagentbench import load_inputs, load_official, official_conversation, jointly_valid
from omni_dialogue import atomic_json, digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text())
    protocol = receipt["protocol"]
    config, cases = load_inputs(args.upstream, args.config, args.dataset)
    if (not config["sub_dataset"].startswith("icl_") or protocol["source"] != config["sub_dataset"]
            or protocol["dataset"] != digest(args.dataset) or protocol["config"] != digest(args.config)
            or protocol["panel_sha"] != digest(args.panel) or protocol["primary_metric"] != "exact_match"
            or any(digest(args.upstream / name) != fingerprint
                   for name, fingerprint in protocol["official_files"].items())):
        raise ValueError("ICL diagnostic inputs differ from the original protocol")
    panel = json.loads(args.panel.read_text())["panels"][protocol["split"]]
    arms = protocol["arms"]
    if (len(panel) != len(receipt["rows"])
            or set(map(tuple, panel)) != {(row["case"], row["index"]) for row in receipt["rows"]}):
        raise ValueError("Incomplete ICL evaluation receipt")
    if any(not jointly_valid(row, arms, protocol["primary_metric"]) for row in receipt["rows"]):
        raise ValueError("ICL diagnostic requires jointly valid rows")
    official = load_official(args.upstream)
    from utils.eval_other_utils import calculate_metrics

    answers = {}
    for case in {case for case, _ in panel}:
        _, qas, _ = official_conversation(official[0], official[1], config, cases[case])
        answers[case] = [answer for _, answer, _ in qas]
    rows = []
    for row in receipt["rows"]:
        gold = answers[row["case"]][row["index"]]
        values = {}
        for arm in arms:
            original = row["arms"][arm]
            # 仅接受官方声明的单一数值标签语法，禁止从任意解释文本中挑选数字。
            match = re.fullmatch(r"\s*(?:label\s*:\s*)?([0-9]+)\s*", original["answer"], flags=re.IGNORECASE)
            normalized = bool(calculate_metrics(match[1], gold)["exact_match"]) if match else False
            values[arm] = {"official_correct": original["correct"], "declared_format_correct": normalized,
                           "valid_label_format": match is not None}
        rows.append({"case": row["case"], "index": row["index"], "arms": values})
    stats = {arm: {name: sum(row["arms"][arm][name] for row in rows)
                   for name in ("official_correct", "declared_format_correct", "valid_label_format")}
             for arm in arms}
    payload = {"original_receipt_sha256": digest(args.receipt), "diagnostic_only": True,
               "runner_sha256": digest(Path(__file__)), "questions": len(rows), "summary": stats, "rows": rows}
    atomic_json(args.output, payload)
    print(json.dumps({"questions": len(rows), "summary": stats}), flush=True)


if __name__ == "__main__":
    main()
