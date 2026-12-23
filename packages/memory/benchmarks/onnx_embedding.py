"""本地 E5 和 BGE 评测适配器；模型资产由宿主提供。"""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path

from best_memory.ports import EmbeddingModel, PairScorer


def load_local_onnx(directory: Path, expected_repo: str, max_length: int):
    """校验已提供的模型快照并创建 CPU 会话。"""
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["repo"] != expected_repo:
        raise ValueError("Unexpected ONNX artifact")
    for name, receipt in manifest["files"].items():
        path = directory / Path(name).name
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if path.stat().st_size != receipt["bytes"] or digest != receipt["sha256"]:
            raise ValueError("ONNX artifact differs from manifest")
    tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=max_length)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(directory / "model_quantized.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    return np, tokenizer, session, manifest


class LocalDenseEncoder(EmbeddingModel):
    """复用本地 ONNX 编码和运行期文本缓存，池化与前缀由模型协议确定。"""

    def __init__(
        self,
        directory: Path,
        repo: str,
        max_length: int,
        *,
        pooling: str,
        passage_prefix: str,
        query_prefix: str,
        batch_size: int,
        cache_queries: bool = True,
    ):
        self.np, self.tokenizer, self.session, self.manifest = load_local_onnx(
            directory, repo, max_length
        )
        self.manifest_sha256 = hashlib.sha256((directory / "manifest.json").read_bytes()).hexdigest()
        self.pooling = pooling
        self.passage_prefix = passage_prefix
        self.query_prefix = query_prefix
        self.batch_size = batch_size
        self.cache_queries = cache_queries
        self.passage_cache = None
        self.inputs = {item.name for item in self.session.get_inputs()}
        self.cache: dict[str, tuple[float, ...]] = {}
        self.lock = asyncio.Lock()

    def _calculate(self, texts):
        np = self.np
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            encoded = self.tokenizer.encode_batch(batch)
            ids = np.asarray([item.ids for item in encoded], dtype=np.int64)
            mask = np.asarray([item.attention_mask for item in encoded], dtype=np.int64)
            inputs = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.inputs:
                inputs["token_type_ids"] = np.zeros_like(ids)
            if "position_ids" in self.inputs:
                inputs["position_ids"] = np.maximum(np.cumsum(mask, axis=1) - 1, 0).astype(np.int64)
            for model_input in self.session.get_inputs():
                if model_input.name.startswith("past_key_values."):
                    inputs[model_input.name] = np.empty(
                        (len(batch), model_input.shape[1], 0, model_input.shape[3]),
                        dtype=np.float32,
                    )
            hidden = self.session.run(["last_hidden_state"], inputs)[0]
            if self.pooling == "cls":
                vectors = hidden[:, 0, :].copy()
            elif self.pooling == "last_token":
                vectors = hidden[:, -1, :].copy()
            else:
                vectors = (hidden * mask[..., None]).sum(axis=1) / np.maximum(
                    mask.sum(axis=1, keepdims=True), 1
                )
            vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
            for text, vector in zip(batch, vectors, strict=True):
                self.cache[text] = tuple(float(v) for v in vector)

    async def _encode(self, texts, *, passages=False):
        async with self.lock:
            # 量化模型受同批文本影响，等长分块也要有确定顺序。
            missing = sorted(set(texts).difference(self.cache), key=lambda text: (len(text), text))
            if missing:
                if passages and self.passage_cache is not None:
                    await asyncio.to_thread(self.passage_cache.encode, self, missing)
                else:
                    await asyncio.to_thread(self._calculate, missing)
            return [self.cache[text] for text in texts]

    async def embed(self, texts: Sequence[str]):
        return await self._encode([self.passage_prefix + text for text in texts], passages=True)

    async def embed_query(self, text: str):
        key = self.query_prefix + text
        if self.cache_queries:
            (vector,) = await self._encode([key])
            return vector
        # 计时的两臂可共用原文编码，但每次查询都独立计算，避免后运行的一臂命中缓存。
        async with self.lock:
            await asyncio.to_thread(self._calculate, [key])
            return self.cache.pop(key)


class LocalE5(LocalDenseEncoder):
    """E5 的平均池化及查询、正文前缀。"""

    def __init__(self, directory: Path, *, cache_queries: bool = True):
        super().__init__(
            directory,
            "Xenova/multilingual-e5-small",
            256,
            pooling="mean",
            passage_prefix="passage: ",
            query_prefix="query: ",
            batch_size=16,
            cache_queries=cache_queries,
        )


class LocalBgeM3(LocalDenseEncoder):
    """BGE-M3 官方稠密向量的首 token 池化和 L2 归一化。"""

    def __init__(self, directory: Path):
        super().__init__(
            directory,
            "onnx-community/bge-m3-ONNX",
            512,
            pooling="cls",
            passage_prefix="",
            query_prefix="",
            batch_size=8,
        )


class LocalQwen3Embedding(LocalDenseEncoder):
    """Qwen3 Embedding 的模型卡通用检索指令、左填充及最后 token 池化。"""

    def __init__(self, directory: Path):
        super().__init__(
            directory,
            "onnx-community/Qwen3-Embedding-0.6B-ONNX",
            1024,
            pooling="last_token",
            passage_prefix="",
            query_prefix="Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:",
            batch_size=4,
        )
        padding = json.loads((directory / "tokenizer_config.json").read_text())
        self.tokenizer.enable_padding(
            direction=padding["padding_side"],
            pad_token=padding["pad_token"],
            pad_id=self.tokenizer.token_to_id(padding["pad_token"]),
        )


class LocalBgeReranker(PairScorer):
    """冻结 BGE 交叉编码器权重，直接计算查询与正文相关性。"""

    def __init__(self, directory: Path):
        self.np, self.tokenizer, self.session, self.manifest = load_local_onnx(
            directory, "Xenova/bge-reranker-base", 384
        )
        self.inputs = {item.name for item in self.session.get_inputs()}
        self.lock = asyncio.Lock()

    def _score(self, query, texts):
        np = self.np
        ordered = sorted(enumerate(texts), key=lambda row: len(row[1]))
        scores = [0.0] * len(texts)
        for start in range(0, len(ordered), 16):
            batch = ordered[start : start + 16]
            encoded = self.tokenizer.encode_batch([(query, text) for _, text in batch])
            values = {
                "input_ids": np.asarray([item.ids for item in encoded], dtype=np.int64),
                "attention_mask": np.asarray(
                    [item.attention_mask for item in encoded], dtype=np.int64
                ),
            }
            if "token_type_ids" in self.inputs:
                values["token_type_ids"] = np.asarray(
                    [item.type_ids for item in encoded], dtype=np.int64
                )
            logits = self.session.run(["logits"], values)[0].reshape(-1)
            for (index, _), score in zip(batch, logits, strict=True):
                scores[index] = float(score)
        return scores

    async def score(self, query: str, texts: Sequence[str]) -> Sequence[float]:
        async with self.lock:
            return await asyncio.to_thread(self._score, query, texts)
