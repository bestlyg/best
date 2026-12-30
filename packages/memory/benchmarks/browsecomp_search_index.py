"""为 MemoryArena 的公共搜索工具准备由两臂共享的本地稠密索引。"""

from __future__ import annotations

import argparse
import asyncio
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import numpy as np

from onnx_embedding import LocalE5


CORPUS_REPO = "Tevatron/browsecomp-plus-corpus"
CORPUS_REVISION = "b27b02bc3e45511b8b82a13e6f90ce761df726f6"
SHARD_PATHS = tuple(f"data/train-{i:05d}-of-00007.parquet" for i in range(7))
INDEX_FILES = ("vectors.npy", "documents.sqlite3")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def corpus_manifest(directory: Path):
    """从已核验的下载清单读取固定版本和七个原始文件的指纹。"""
    sources = json.loads((directory / "asset-manifest.json").read_text())
    hashes = {
        item["rfilename"]: item["lfs"]["sha256"]
        for item in sources
        if item["repo"] == CORPUS_REPO and item["revision"] == CORPUS_REVISION
    }
    if set(hashes) != set(SHARD_PATHS):
        raise ValueError("Incomplete or unexpected BrowseComp-Plus corpus")
    return {name: hashes[name] for name in SHARD_PATHS}


async def build_shard(source: Path, destination: Path, expected: dict, encoder: LocalE5):
    """流式编码原始文档。只有向量、文档和回执均写完才发布分片。"""
    from pyarrow.parquet import ParquetFile

    if digest(source) != expected["source_sha256"]:
        raise ValueError(f"Unexpected corpus fingerprint: {source}")
    if destination.exists():
        load_shard(destination, expected)
        return
    parquet = ParquetFile(source)
    count = parquet.metadata.num_rows
    with TemporaryDirectory(dir=destination.parent, prefix=f".{destination.name}-") as temporary:
        stage = Path(temporary)
        with closing(sqlite3.connect(stage / INDEX_FILES[1])) as db:
            db.execute("CREATE TABLE documents (ordinal INTEGER PRIMARY KEY, docid TEXT UNIQUE, text TEXT)")
            vectors = None
            offset = 0
            for batch in parquet.iter_batches(batch_size=64, columns=["docid", "text"]):
                rows = batch.to_pylist()
                if any(not isinstance(row["docid"], str) or not row["docid"]
                       or not isinstance(row["text"], str) or not row["text"].strip() for row in rows):
                    raise ValueError("BrowseComp-Plus contains an empty or invalid document")
                values = np.asarray(await encoder.embed([row["text"] for row in rows]), dtype=np.float32)
                encoder.cache.clear()
                buffered = len(rows)
                if vectors is None:
                    vectors = np.lib.format.open_memmap(
                        stage / INDEX_FILES[0], mode="w+", dtype=np.float32, shape=(count, values.shape[1])
                    )
                vectors[offset : offset + buffered] = values
                db.executemany(
                    "INSERT INTO documents VALUES (?, ?, ?)",
                    ((offset + i, row["docid"], row["text"]) for i, row in enumerate(rows)),
                )
                offset += buffered
            if vectors is None or count != offset:
                raise ValueError("Unexpected BrowseComp-Plus document count")
            vectors.flush()
            db.commit()
        manifest = {**expected, "documents": count, "files": {name: digest(stage / name) for name in INDEX_FILES}}
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        stage.rename(destination)


def load_shard(directory: Path, expected: dict):
    """按原始数据及编码器指纹打开已发布的不可变分片。"""
    manifest = json.loads((directory / "manifest.json").read_text())
    if any(manifest[key] != value for key, value in expected.items()) or any(
        digest(directory / name) != manifest["files"][name] for name in INDEX_FILES
    ):
        raise ValueError(f"BrowseComp-Plus index fingerprint differs: {directory}")
    vectors = np.load(directory / INDEX_FILES[0], mmap_mode="r", allow_pickle=False)
    if vectors.ndim != 2 or len(vectors) != manifest["documents"]:
        raise ValueError("BrowseComp-Plus index shape differs")
    return vectors, (directory / INDEX_FILES[1]).resolve().as_uri() + "?mode=ro"


def ranked_ordinals(scores: np.ndarray, k: int) -> np.ndarray:
    """Select the exact top k, using original row order to break ties."""
    ranks = -scores
    if k >= len(ranks):
        return np.argsort(ranks, kind="stable")

    boundary = np.partition(ranks, k - 1)[k - 1]
    if np.isnan(boundary):
        return np.argsort(ranks, kind="stable")[:k]

    earlier = np.flatnonzero(ranks < boundary)
    needed = k - len(earlier)
    ties = np.flatnonzero(ranks == boundary)[:needed]
    selected = earlier[np.argsort(ranks[earlier], kind="stable")]
    return np.concatenate((selected, ties))


class BrowseCompSearchIndex:
    """在固定文档集合上以同一 E5 编码器执行精确余弦检索。"""

    def __init__(self, assets: Path, index: Path, embedding: Path):
        self.encoder = LocalE5(embedding)
        embedding_sha = digest(embedding / "manifest.json")
        self.shards = [
            load_shard(index / Path(name).stem, {"source_sha256": fingerprint, "embedding_sha256": embedding_sha})
            for name, fingerprint in corpus_manifest(assets).items()
        ]

    def get_document(self, docid: str):
        """返回公共语料的完整文档，工具可按原始文档 ID 精确回读。"""
        for _, database in self.shards:
            with closing(sqlite3.connect(database, uri=True)) as db:
                row = db.execute("SELECT docid, text FROM documents WHERE docid = ?", (docid,)).fetchone()
            if row:
                return {"docid": row[0], "text": row[1]}
        return None

    async def search(self, query: str, k: int = 5):
        """排序仅依赖查询和全量公共语料，按分片及行序稳定处理并列。"""
        if not query.strip() or k < 1:
            raise ValueError("A nonempty query and positive result count are required")
        query_embedding = np.asarray(await self.encoder.embed_query(query), dtype=np.float32)
        matches = []
        for shard, (vectors, _) in enumerate(self.shards):
            scores = vectors @ query_embedding
            matches.extend((-float(scores[i]), shard, int(i)) for i in ranked_ordinals(scores, k))
        results = []
        for score, shard, ordinal in sorted(matches)[:k]:
            with closing(sqlite3.connect(self.shards[shard][1], uri=True)) as db:
                docid, body = db.execute("SELECT docid, text FROM documents WHERE ordinal = ?", (ordinal,)).fetchone()
            results.append({"docid": docid, "score": -score, "text": body})
        return results


async def build(args):
    """按照数据集次序构建或复用已校验的分片。"""
    hashes = corpus_manifest(args.assets)
    model = LocalE5(args.embedding)
    embedding_sha = digest(args.embedding / "manifest.json")
    args.output.mkdir(parents=True, exist_ok=True)
    names = SHARD_PATHS if args.shard_index is None else (SHARD_PATHS[args.shard_index],)
    for name in names:
        await build_shard(args.assets / name, args.output / Path(name).stem,
                          {"source_sha256": hashes[name], "embedding_sha256": embedding_sha}, model)
        print(f"Verified index shard {name}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--embedding", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--shard-index", type=int, choices=range(len(SHARD_PATHS)))
    asyncio.run(build(parser.parse_args()))


if __name__ == "__main__":
    main()
