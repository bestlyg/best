"""封存 DBBench 扩展题集中的新表迁移面板，选择过程只用模型可见输入。"""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import unicodedata

from official_dbbench import DATA_SHA256
from product_baseline import fingerprint


UPSTREAM = "9dfda8dede15bf16518524e4614ed89344795413"
ASSETS = {
    "standard.jsonl": DATA_SHA256,
    "dev.jsonl": "eb941c58a7a5651357b19e46aa05070f6cd5a7d83ce70cefd24aa3581e1e1130",
    "db_out_new.jsonl": "960e1208628302b123fb2709556cab9325bde1808e5e3e529749ac253331f6a0",
}
STRATA = ("read", "INSERT", "UPDATE")
SEED = "dbbench-table-transfer-v1"
PER_STRATUM = 50


def read_dataset(repo: Path, name: str) -> list[dict]:
    """直接读取已固定的上游对象，避免可编辑文件或稀疏检出影响选择。"""
    raw = subprocess.check_output(["git", "-C", str(repo), "show", f"{UPSTREAM}:data/dbbench/{name}"])
    if sha256(raw).hexdigest() != ASSETS[name]:
        raise ValueError(f"Unexpected DBBench source: {name}")
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def normalize(s: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def visible_keys(row: dict) -> tuple[str, str, str]:
    """核对表名、表中初始值和题面。表值键忽略表名、列名及行顺序，仍保留单元值和重复行。"""
    table = row["table"]
    info = table["table_info"]
    values = sorted(tuple(map(str, values)) for values in info["rows"])
    return normalize(table["table_name"]), fingerprint(values), normalize(row["description"])


def freeze(repo: Path) -> dict:
    """避开标准题与上游开发题的可见重合，每类固定选择 50 张不同的表。"""
    standard, upstream_dev, transfer = (read_dataset(repo, name) for name in ASSETS)
    seen = [set() for _ in range(3)]
    for row in (*standard, *upstream_dev):
        for previous, key in zip(seen, visible_keys(row), strict=True):
            previous.add(key)
    native_types = {row["type"][0] for row in standard}
    candidates = {kind: [] for kind in STRATA}
    excluded = Counter()
    for index, row in enumerate(transfer):
        kind = row["type"][0]
        if kind not in native_types or row.get("user_sqlite"):
            excluded["outside_standard_mysql_types"] += 1
            continue
        table = row["table"]
        identifiers = [table["table_name"], *(col["name"] for col in table["table_info"]["columns"])]
        # 原生 MySQL 初始化直接使用上游标识符，按实际约束排除无法建表的样本。
        if any(not 0 < len(name) <= 64 or name.endswith(" ") for name in identifiers):
            excluded["unsupported_mysql_identifier"] += 1
            continue
        keys = visible_keys(row)
        if not keys[0] or not keys[2] or any(key in existing for existing, key in zip(seen, keys, strict=True)):
            excluded["overlaps_standard_or_dev"] += 1
            continue
        stratum = kind if kind in STRATA else "read"
        candidates[stratum].append((index, kind, keys))
    eligible = {kind: len(items) for kind, items in candidates.items()}
    queues = {kind: iter(sorted(items, key=lambda item: fingerprint([SEED, kind, item[0], item[2][0]])))
              for kind, items in candidates.items()}
    selected = []
    for _ in range(PER_STRATUM):
        for stratum in STRATA:
            for index, kind, keys in queues[stratum]:
                if any(key in existing for existing, key in zip(seen, keys, strict=True)):
                    continue
                for existing, key in zip(seen, keys, strict=True):
                    existing.add(key)
                selected.append({"index": index, "type": kind, "stratum": stratum,
                                 "table_sha256": fingerprint(keys[0]), "values_sha256": keys[1],
                                 "question_sha256": fingerprint(keys[2])})
                break
            else:
                raise ValueError(f"Insufficient unseen DBBench tables for {stratum}")
    return {"scope": "public-env-train-transfer", "upstream": UPSTREAM, "source_sha256": ASSETS,
            "seed": SEED, "eligible": eligible, "excluded": dict(excluded),
            "per_stratum": PER_STRATUM, "selected": selected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agentbench", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = freeze(args.agentbench)
    with args.output.open("x") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(f"Frozen {len(result['selected'])} DBBench table transfer tasks")


if __name__ == "__main__":
    main()
