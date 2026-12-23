"""对齐渐进搜索的两份官方数据，并按完整问题序列冻结开发和留出。"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from unicodedata import normalize


DATASET_SHA = "b445ee36fa3ccb9ad08eae9e7adda86bbc64f14f1e2a0682a8b2085cdb8e4c0e"
NATIVE_SHA = "6f6b1f6c40ae37196e23fe4053747568ed2031bffd3da3733748f99c6631b46f"


def sequence_identity(questions):
    """使用完整有序题干匹配两份发布数据，忽略编码和空白差异。"""
    return tuple(" ".join(normalize("NFC", question).split()) for question in questions)


def freeze(dataset: Path, native: Path, output: Path, seed: str):
    """冻结原生题号映射和分组，并生成原生运行器读取的最终题评分文件。"""
    dataset_bytes = dataset.read_bytes()
    native_bytes = native.read_bytes()
    if sha256(dataset_bytes).hexdigest() != DATASET_SHA or sha256(native_bytes).hexdigest() != NATIVE_SHA:
        raise ValueError("Unexpected MemoryArena progressive-search data fingerprints")
    raw = [json.loads(line) for line in dataset_bytes.splitlines()]
    published = [json.loads(line) for line in native_bytes.splitlines()]
    by_sequence = {sequence_identity(row["question"]): row for row in published}
    native_ids = {row["id"] for row in published}
    if (len(raw) != len(published) or len(by_sequence) != len(raw) or len(native_ids) != len(raw)
            or any(not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value) for value in native_ids)
            or len({row["id"] for row in raw}) != len(raw)):
        raise ValueError("Progressive-search group identities are missing or duplicated")
    groups, ground_truth = [], []
    for row in raw:
        official = by_sequence.pop(sequence_identity(row["questions"]))
        answers = official["answer"]
        if len(answers) < 2 or len(answers) != len(official["question"]) or answers != row["answers"]:
            raise ValueError("Progressive-search sequence scores do not align")
        groups.append({"dataset_id": row["id"], "native_id": official["id"], "questions": len(answers)})
        ground_truth.append({"query_id": official["id"], "query": official["question"][-1], "answer": answers[-1]})
    groups.sort(key=lambda row: sha256(f"{seed}:{row['dataset_id']}".encode()).digest())
    middle = len(groups) // 2
    panels = {"dev": groups[:middle], "holdout": groups[middle:]}
    if min(map(len, panels.values())) < 100:
        raise ValueError("Fewer than 100 independent final questions per panel")
    panel = {"dataset_sha256": DATASET_SHA, "native_sha256": NATIVE_SHA, "seed": seed, "panels": panels}
    artifacts = {
        "panel.json": (json.dumps(panel, indent=2) + "\n").encode(),
        "browsecomp_all_jsons.jsonl": native_bytes,
        "browsecomp_plus_decrypted.jsonl": "".join(
            json.dumps(row, ensure_ascii=False) + "\n" for row in ground_truth
        ).encode(),
    }
    if output.exists():
        if any((output / name).read_bytes() != blob for name, blob in artifacts.items()):
            raise ValueError("Frozen progressive-search inputs differ")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent, prefix=f".{output.name}-") as temporary:
            staged = Path(temporary)
            for name, blob in artifacts.items():
                (staged / name).write_bytes(blob)
            staged.rename(output)
    print(json.dumps({
        "panel_sha256": sha256(artifacts["panel.json"]).hexdigest(),
        "sequences": {name: len(rows) for name, rows in panels.items()},
        "questions_including_subqueries": {name: sum(row["questions"] for row in rows) for name, rows in panels.items()},
    }))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--native-sequences", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--seed", default="best-memory-arena-search-v1")
    args = parser.parse_args()
    freeze(args.dataset, args.native_sequences, args.output_dir, args.seed)


if __name__ == "__main__":
    main()
