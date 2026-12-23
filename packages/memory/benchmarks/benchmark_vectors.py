"""可复现的本地 SQLite 精确检索对照。只用合成向量，不调用模型。"""

import argparse
import asyncio
from contextlib import closing
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

import numpy as np

from best_memory.models import MemoryRef, ReadScope, SpaceRef, VectorChunk
from best_memory.plugins.retrieval import vectors


async def measure(root, count, dimension, queries, seed):
    """三组共用相同输入，分别隔离计算方式和落库精度的影响。"""
    space = SpaceRef("bench", "data")
    scope = ReadScope("bench", "reader", frozenset({space}))
    result = {"vectors": count, "dimension": dimension, "queries": len(queries)}
    for precision in ("float64", "float32"):
        config = vectors.SQLiteVectorConfig(str(root / (precision + ".sqlite3")))
        if precision == "float64":
            # 模拟已有维度记录、尚无精度标记的旧索引。
            with closing(vectors.SQLiteVectorIndex(config)) as index:
                index.db.execute("DELETE FROM index_metadata WHERE key='precision'")
                index.db.execute("INSERT INTO index_metadata VALUES ('dimension', ?)", (dimension,))
        with closing(vectors.SQLiteVectorIndex(config)) as index:
            rng = np.random.default_rng(seed)
            for start in range(0, count, 128):
                batch = rng.standard_normal((min(128, count - start), dimension))
                await index.apply_change(None, [
                    VectorChunk(MemoryRef(space, str(i), 1), 0, 0, 1, tuple(row.tolist()))
                    for i, row in enumerate(batch, start)
                ])
            size = index.db.execute("SELECT sum(length(embedding)) FROM chunks").fetchone()[0]
            for backend in (["scalar", "numpy"] if precision == "float64" else ["numpy"]):
                elapsed, hits = [], []
                with patch.object(vectors, "np", np if backend == "numpy" else None):
                    await index.search(scope, queries[0], 160)
                    for query in queries:
                        started = perf_counter()
                        hits.append(await index.search(scope, query, 160))
                        elapsed.append((perf_counter() - started) * 1000)
                if backend == "scalar":
                    reference = hits
                stats = {"blob_bytes": size, "p50_ms": round(median(elapsed), 3),
                         "p95_ms": round(float(np.percentile(elapsed, 95)), 3)}
                for k in (10, 160):
                    stats[f"same_order_at_{k}"] = sum(
                        [v.ref for v in a[:k]] == [v.ref for v in b[:k]]
                        for a, b in zip(reference, hits, strict=True)
                    )
                errors = []
                for expected, actual in zip(reference, hits, strict=True):
                    scores = {item.ref: item.score for item in expected}
                    errors.extend(abs(item.score - scores[item.ref]) for item in actual if item.ref in scores)
                stats["max_common_score_error"] = max(errors, default=None)
                result[backend + "_" + precision] = stats
    return result


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[1000, 5000, 10000])
    parser.add_argument("--dimension", type=int, default=1792)
    parser.add_argument("--queries", type=int, default=5)
    args = parser.parse_args()
    if min(*args.sizes, args.queries, args.dimension) < 1:
        parser.error("Sizes, dimension and query count must be positive")
    queries = np.random.default_rng(42).standard_normal((args.queries, args.dimension)).tolist()
    for count in args.sizes:
        with TemporaryDirectory() as root:
            print(json.dumps(await measure(Path(root), count, args.dimension, queries, 43)), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
