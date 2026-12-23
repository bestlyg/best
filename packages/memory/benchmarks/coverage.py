"""评估结束后在开发面板计算证据覆盖；不参与生成、记忆形成或召回。"""

from __future__ import annotations

import argparse
import ast
from collections import defaultdict
import csv
import json
from pathlib import Path

from smoke import digest, read_locomo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--persona", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--agentbench", required=True, type=Path)
    args = parser.parse_args()
    data = json.loads(args.receipt.read_text())
    if data["protocol"].get("persona_split") != "val":
        raise ValueError("Coverage diagnostics only run on the development split")
    if (
        digest(args.persona / "benchmark/text/val.csv") != data["protocol"]["persona_sha"]
        or digest(args.ledger) != data["protocol"]["ledger_sha"]
    ):
        raise ValueError("Validation fixtures differ from receipt")
    rows = defaultdict(list)
    with (args.persona / "benchmark/text/val.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            rows[row["persona_id"]].append(row)
    ledger = json.loads(args.ledger.read_text())
    histories = {}
    source_lengths = {}
    locomo = {}
    groups = defaultdict(list)
    for result in data["rows"]:
        if "source_refs" not in result:
            raise ValueError("Receipt lacks source references")
        bench, case, index = result["bench"], result["case"], result["index"]
        if bench == "persona":
            if case not in histories:
                path = args.persona / ledger[case]["history"]
                if digest(path) != ledger[case]["sha256"]:
                    raise ValueError("History fingerprint differs")
                raw = json.loads(path.read_text())["chat_history"]
                by_text = defaultdict(list)
                for i, item in enumerate(raw[1:], 1):
                    by_text[item["role"], item["content"]].append(f"turn-{i}")
                histories[case] = by_text
                source_lengths[(bench, case)] = {
                    f"turn-{i}": len(item["content"])
                    for i, item in enumerate(raw[1:], 1)
                    if item["content"]
                }
            snippet = ast.literal_eval(rows[case][index]["related_conversation_snippet"])
            expected = {
                matches[0]
                for item in snippet
                if len(matches := histories[case].get((item["role"], item["content"]), [])) == 1
            }
        else:
            if case not in locomo:
                path = args.agentbench / "data/locomo" / f"{case}.json"
                if digest(path) != data["protocol"]["locomo_sha"][path.name]:
                    raise ValueError("LoCoMo fixture differs from receipt")
                locomo[case] = json.loads(path.read_text())[0]["qa"]
                source_lengths[(bench, case)] = {
                    source_id: len(text)
                    for _, _, history, _ in read_locomo(path, 10000)
                    for source_id, _, _, text in history
                }
            expected = set(locomo[case][index]["evidence"])
        if not expected:
            continue
        matches = expected & set(result["source_refs"])
        direct = expected & set(result["direct_source_refs"])
        lengths = source_lengths[(bench, case)]
        spans = defaultdict(list)
        for item in result.get("direct_source_spans", ()):
            spans[item["source_id"]].append((item["start_char"], item["end_char"]))
        coverage = []
        for ref in expected:
            if ref not in lengths or not lengths[ref]:
                continue
            size = lengths[ref]
            if ref not in direct:
                coverage.append(0.0)
            elif ref not in spans:
                coverage.append(1.0)
            else:
                # 计算实际返回的原文覆盖，重叠分块不重复计数。
                covered = end = 0
                for start, stop in sorted(spans[ref]):
                    if not 0 <= start < stop <= size:
                        raise ValueError("Receipt span exceeds source body")
                    covered += max(0, stop - max(end, start))
                    end = max(end, stop)
                coverage.append(covered / size)
        groups[bench].append(
            {
                "any": bool(matches),
                "all": matches == expected,
                "fraction": len(matches) / len(expected),
                "direct_fraction": len(direct) / len(expected),
                "direct_char_fraction": sum(coverage) / len(coverage) if coverage else None,
                "correct": result["arms"]["best_memory"].get("correct"),
            }
        )
    for bench, scores in sorted(groups.items()):
        print(
            bench,
            "mapped",
            len(scores),
            {
                key: round(sum(row[key] for row in scores) / len(scores), 4)
                for key in ("any", "all", "fraction", "direct_fraction")
            },
        )
        char_scores = [
            row["direct_char_fraction"] for row in scores if row["direct_char_fraction"] is not None
        ]
        print(
            "direct source character coverage",
            len(char_scores),
            round(sum(char_scores) / len(char_scores), 4) if char_scores else None,
        )
        for matched in (False, True):
            relevant = [
                row for row in scores if row["all"] is matched and isinstance(row["correct"], bool)
            ]
            print(
                "all evidence covered",
                matched,
                len(relevant),
                sum(row["correct"] for row in relevant),
            )


if __name__ == "__main__":
    main()
