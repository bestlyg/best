"""实际 Mem0 OSS 的评测适配；保留其默认记忆形成及检索算法。"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
from unittest.mock import patch

from onnx_embedding import LocalE5


_FACTORY_LOCK = Lock()


class Mem0LocalE5:
    """将同一冻结的 E5 模型适配给 Mem0 的同步嵌入端口。"""

    def __init__(self, directory: Path):
        self.encoder = LocalE5(directory)
        self.manifest = self.encoder.manifest
        self.lock = Lock()

    def embed_batch(self, texts: Sequence[str], memory_action="add"):
        prefix = "query: " if memory_action == "search" else "passage: "
        prepared = [prefix + text for text in texts]
        with self.lock:
            missing = sorted(
                set(text for text in prepared if text not in self.encoder.cache), key=len
            )
            if missing:
                self.encoder._calculate(missing)
            return [list(self.encoder.cache[text]) for text in prepared]

    def embed(self, text, memory_action="add"):
        return self.embed_batch([text], memory_action)[0]


class ConfiguredCompletions:
    """仅补上现有模型网关的统一生成设置，Mem0 的请求正文与工具协议原样转发。"""

    def __init__(self, client):
        self.client = client

    def create(self, **kwargs):
        extra = dict(kwargs.pop("extra_body", {}) or {})
        extra["chat_template_kwargs"] = {
            **extra.get("chat_template_kwargs", {}),
            "enable_thinking": False,
        }
        return self.client.chat.completions.create(**kwargs, extra_body=extra)


class Mem0BenchmarkMemory:
    """单个会话的实际 Mem0 检索实例，所有向量与历史记录均为内存后端。"""

    def __init__(self, embedding, *, base_url: str, api_key: str, model: str):
        from mem0 import Memory
        from mem0.utils.factory import EmbedderFactory
        from openai import OpenAI
        from qdrant_client import QdrantClient

        self.vector_client = QdrantClient(":memory:")
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=90, max_retries=1)
        config = {
            "vector_store": {
                "provider": "qdrant",
                "config": {
                    "client": self.vector_client,
                    "collection_name": "mem0_benchmark",
                    "embedding_model_dims": 384,
                },
            },
            "llm": {
                "provider": "openai",
                "config": {
                    "model": model,
                    "openai_base_url": base_url,
                    "api_key": api_key,
                    "temperature": 0,
                    "max_tokens": 4096,
                    "top_p": 1.0,
                },
            },
            "embedder": {
                "provider": "huggingface",
                "config": {
                    "model": "multilingual-e5-small",
                    "embedding_dims": 384,
                },
            },
            "history_db_path": ":memory:",
        }
        # Mem0 2.2.1 的嵌入配置枚举不接受外部类，工厂依赖由宿主注入冻结本地模型。
        with _FACTORY_LOCK, patch.object(EmbedderFactory, "create", return_value=embedding):
            self.memory = Memory.from_config(config)
        original = self.memory.llm.client
        original.close()
        self.memory.llm.client = SimpleNamespace(
            chat=SimpleNamespace(completions=ConfiguredCompletions(self.client))
        )
        self.user_id = "benchmark-user"

    def add(self, messages):
        return self.memory.add(messages, user_id=self.user_id, infer=True)

    def search(self, query: str, budget: int, limit: int):
        response = self.memory.search(query, filters={"user_id": self.user_id}, top_k=limit)
        lines = []
        remaining = budget
        for row in response["results"]:
            text = row["memory"]
            if len(text) <= remaining:
                lines.append(text)
                remaining -= len(text)
        return "\n".join(lines)

    def close(self):
        self.memory.db.close()
        self.vector_client.close()
        self.client.close()
