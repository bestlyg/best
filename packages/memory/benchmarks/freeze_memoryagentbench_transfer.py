"""在答题前标记跨配置重复的历史和问题，保留官方全量面板不变。"""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import unicodedata

from official_memoryagentbench import DATA_SHA256, DATA_REVISION
from omni_dialogue import digest


def transfer_manifest(rows, sources):
    """以完整历史检查包含关系，仅将全数据文件中唯一的问题列入额外分析。"""
    questions = Counter()
    by_source = defaultdict(list)
    for row in rows:
        normalized = [" ".join(unicodedata.normalize("NFKC", q).casefold().split()) for q in row["questions"]]
        questions.update(normalized)
        by_source[row["metadata"]["source"]].append((row["context"], normalized))
    if len(set(sources)) != len(sources) or not set(sources) < by_source.keys():
        raise ValueError("Expected distinct target sources and a nonempty reference pool")
    other = {text for name in by_source.keys() - set(sources) for text, _ in by_source[name]}
    histories = set()
    groups = {}
    for name in sources:
        series = {}
        for i, (text, queries) in enumerate(by_source[name]):
            if not text or any(text in ref or ref in text for ref in other):
                raise ValueError("A full evaluation history is shared with another configuration")
            identity = sha256(text.encode()).hexdigest()
            histories.add(identity)
            series[f"{identity}:{i}"] = {
                "total": len(queries),
                "unique_indices": [j for j, q in enumerate(queries) if q and questions[q] == 1],
            }
        groups[name] = series
    return {"sources": groups, "distinct_histories": len(histories),
            "reference_sources": sorted(by_source.keys() - set(sources)),
            "normalization": "nfkc-casefold-whitespace-v1"}


def main():
    import pyarrow.parquet as pq

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--source", action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    checksum = digest(args.dataset)
    if checksum not in DATA_SHA256.values():
        raise ValueError("Unknown dataset snapshot")
    rows = pq.read_table(args.dataset, columns=["metadata", "context", "questions"]).to_pylist()
    manifest = transfer_manifest(rows, args.source)
    manifest.update(dataset=checksum, revision=DATA_REVISION, runner_sha=digest(Path(__file__)))
    with args.output.open("x") as stream:
        json.dump(manifest, stream, sort_keys=True)
    print(digest(args.output), manifest["distinct_histories"])
    for source, series in manifest["sources"].items():
        print(source, sum(len(row["unique_indices"]) for row in series.values()),
              "of", sum(row["total"] for row in series.values()))


if __name__ == "__main__":
    main()
