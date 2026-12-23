"""冻结 PersonaMem-v2 原始历史与选项顺序，开发和官方整集分别生成台账。"""

from __future__ import annotations

import argparse
import ast
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import random


# 全量台账仅绑定历史与选项顺序，题面、用户对应关系和行序还须由官方题表锁定。
BENCHMARK_SHA = "95f2a8a324aab7baf2af937feae12731369e2abf7cad5ab3e170594cb25a3e52"
LEDGER_SHA = "b454a7006805483d33e3ccb1d43474cbc20e8b18bd8a68c62439c54dd07ee78b"


def load_benchmark(root: Path, ledger: Path) -> dict:
    """只接受已核实的官方 32K 题表和配套台账，开发子集不走此入口。"""
    questions = root / "benchmark/text/benchmark.csv"
    raw = ledger.read_bytes()
    if (hashlib.sha256(questions.read_bytes()).hexdigest() != BENCHMARK_SHA
            or hashlib.sha256(raw).hexdigest() != LEDGER_SHA):
        raise ValueError("Official Persona benchmark or ledger fingerprint differs")
    return json.loads(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--persona", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--split", choices=("val", "benchmark"), default="val")
    args = parser.parse_args()
    root = args.persona.resolve()
    grouped = defaultdict(list)
    with (root / f"benchmark/text/{args.split}.csv").open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            grouped[row["persona_id"]].append(row)
    with (root / "benchmark/text/benchmark.csv").open(newline="", encoding="utf-8") as stream:
        benchmark_users = {row["persona_id"] for row in csv.DictReader(stream)}
    manifest = {}
    for user, rows in grouped.items():
        if args.split == "val" and user in benchmark_users:
            continue
        references = {row["chat_history_32k_link"] for row in rows}
        if len(references) != 1:
            raise ValueError("Inconsistent persona history reference")
        path = (root / references.pop()).resolve()
        if not path.is_relative_to(root):
            raise ValueError("History must stay under the Persona dataset root")
        if not path.is_file():
            if args.split == "benchmark":
                raise ValueError("Incomplete official benchmark histories")
            continue
        data = path.read_bytes()
        options_sha = []
        for index, row in enumerate(rows):
            options = [row["correct_answer"], *ast.literal_eval(row["incorrect_answers"])]
            random.Random(f"personamem-v2/0/{user}/{index}").shuffle(options)
            options_sha.append(
                hashlib.sha256(json.dumps(options, ensure_ascii=False).encode()).hexdigest()
            )
        manifest[user] = {
            "history": str(path.relative_to(root)),
            "sha256": hashlib.sha256(data).hexdigest(),
            "turns": len(json.loads(data)["chat_history"]),
            "ordered_options_sha": options_sha,
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print(
        len(manifest),
        "validation-only personas," if args.split == "val" else "official benchmark personas,",
        sum(len(v["ordered_options_sha"]) for v in manifest.values()),
        "questions",
    )


if __name__ == "__main__":
    main()
