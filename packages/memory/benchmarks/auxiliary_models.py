"""公开评估两侧共享的向量与重排服务契约。"""

from asyncio import sleep
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import logging
from math import isfinite
from pathlib import Path
from time import perf_counter, sleep as blocking_sleep
import tomllib
from urllib.parse import urlsplit

import httpx

from best_memory.ports import EmbeddingModel, PairScorer


DEFAULT_PATH = Path(__file__).with_name("askbi_auxiliary.toml")
logger = logging.getLogger(__name__)
AUXILIARY_RETRY_POLICY = "same-request-transport-retry-once-v1"
TRANSPORT_ERRORS = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)
RETRY_DELAY = 0.5


def auxiliary_retry(path, payload, error):
    """记录同一载荷的重试依据。正文仅用于计算摘要。"""
    request_sha = sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    logger.warning("Retrying auxiliary %s transport error %s for request %s",
                   path, type(error).__name__, request_sha)
    return {"transport_attempts": 2, "request_sha256": request_sha,
            "first_transport_error": type(error).__name__}


def receive_auxiliary(send, retryable, operation, payload, *, retry_transport):
    """关闭客户端自带重试后，按共享策略至多重发一次相同请求。"""
    try:
        return send(), {}
    except retryable as error:
        if not retry_transport:
            raise
        attempt = auxiliary_retry(operation, payload, error)
        blocking_sleep(RETRY_DELAY)
        return send(), attempt


@dataclass(frozen=True, slots=True)
class AuxiliaryModels:
    base_url: str
    embedding_model: str
    embedding_response_model: str
    dimensions: int
    embedding_max_tokens: int
    reranker_model: str
    timeout_seconds: int

    @classmethod
    def load(cls, path):
        with path.open("rb") as stream:
            spec = cls(**tomllib.load(stream))
        url = urlsplit(spec.base_url)
        if (url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password
                or url.query or url.fragment or spec.base_url.endswith("/")):
            raise ValueError("Invalid auxiliary service URL")
        if any(type(value) is not int or value < 1 for value in (
            spec.dimensions, spec.embedding_max_tokens, spec.timeout_seconds,
        )):
            raise ValueError("Invalid auxiliary model dimensions or budget")
        return spec

    def verify_catalog(self, body):
        models = {row["id"]: row for row in body["data"]}
        embedding, reranker = (models[name] for name in (self.embedding_model, self.reranker_model))
        if (embedding["model_type"], embedding["dimensions"], embedding["max_tokens"], reranker["model_type"]) != (
            "embedding", self.dimensions, self.embedding_max_tokens, "rerank",
        ):
            raise ValueError("The auxiliary service model catalog differs")
        keys = ("id", "model_name", "model_revision", "model_type", "dimensions", "max_tokens", "replica")
        return [{key: row[key] for key in keys if key in row} for row in (embedding, reranker)]

    def embeddings(self, body, count):
        rows = body["data"]
        if (body["model"] != self.embedding_response_model
                or [row["index"] for row in rows] != list(range(count))
                or any(len(row["embedding"]) != self.dimensions
                       or not all(isfinite(value) for value in row["embedding"]) for row in rows)):
            raise ValueError("Auxiliary embedding response differs from the verified contract")
        return [row["embedding"] for row in rows]

    def scores(self, body, count):
        rows = sorted(body["results"], key=lambda row: row["index"])
        if ([row["index"] for row in rows] != list(range(count))
                or any(not isfinite(row["relevance_score"]) for row in rows)):
            raise ValueError("Incomplete auxiliary reranker response")
        # 该服务的重排响应没有 model 字段。身份由请求模型和服务清单共同核对。
        if "model" in body and body["model"] != self.reranker_model:
            raise ValueError("Unexpected auxiliary reranker response model")
        return [row["relevance_score"] for row in rows]

    def verified_roles(self, records):
        """只认确实收到并核对过的服务角色，允许短历史未触发全部角色。"""
        models = {"embedding": (self.embedding_model, (self.embedding_response_model,)),
                  "rerank": (self.reranker_model, (None, self.reranker_model))}
        roles = set()
        for row in records:
            role = row["role"]
            if role not in models:
                raise ValueError("Unexpected auxiliary role")
            request, responses = models[role]
            if (not row.get("verified_response", True) or row.get("requested_model") != request
                    or "response_model" not in row or row["response_model"] not in responses
                    or type(row.get("rows")) is not int or row["rows"] < 1):
                raise ValueError("Invalid auxiliary receipt")
            roles.add(role)
        return roles

    def verify_receipts(self, records):
        """严格配对要求两种辅助角色均有可核验的收件。"""
        try:
            return self.verified_roles(records) == {"embedding", "rerank"}
        except ValueError:
            return False


class SharedAuxiliaryModels(EmbeddingModel, PairScorer):
    """按配置访问同一远程服务，只在客户端核对响应后记录成功。"""

    def __init__(self, client, spec, *, retry_transport=False):
        self.client, self.spec = client, spec
        self.retry_transport = retry_transport
        self.audit = []
        self.transport_failures = []

    async def _post(self, path, payload, rows):
        attempt = {}
        started = perf_counter()
        try:
            try:
                response = await self.client.post(path, json=payload)
            except TRANSPORT_ERRORS as error:
                if not self.retry_transport:
                    raise
                attempt = auxiliary_retry(path, payload, error)
                await sleep(RETRY_DELAY)
                response = await self.client.post(path, json=payload)
        except TRANSPORT_ERRORS as error:
            # 终止失败与已确认收件分开，保留批大小及耗时，无需记录请求正文。
            failure = {"operation": path, "requested_model": payload["model"], "rows": rows,
                       "transport_attempts": 1, "error": type(error).__name__,
                       "elapsed_ms": (perf_counter() - started) * 1000, **attempt}
            self.transport_failures.append(failure)
            logger.warning("Auxiliary transport stopped: %s", failure)
            raise
        return response.raise_for_status().json(), attempt

    async def embed(self, texts):
        spec = self.spec
        body, attempt = await self._post("embeddings", {"model": spec.embedding_model, "input": list(texts)},
                                         len(texts))
        vectors = spec.embeddings(body, len(texts))
        self.audit.append({"role": "embedding", "requested_model": spec.embedding_model,
                           "response_model": spec.embedding_response_model, "rows": len(vectors), **attempt})
        return vectors

    async def score(self, query, texts):
        spec = self.spec
        body, attempt = await self._post("rerank", {
            "model": spec.reranker_model, "query": query, "documents": list(texts), "top_n": len(texts),
        }, len(texts))
        scores = spec.scores(body, len(texts))
        self.audit.append({"role": "rerank", "requested_model": spec.reranker_model,
                           "response_model": body.get("model"), "rows": len(scores), **attempt})
        return scores


def auxiliary_manifest(path):
    """核对当前服务并冻结实际模型清单，供同环境原生评估共用。"""
    spec = AuxiliaryModels.load(path)
    with httpx.Client(base_url=spec.base_url + "/", timeout=spec.timeout_seconds, trust_env=False) as client:
        catalog = spec.verify_catalog(client.get("models").raise_for_status().json())
    return (json.dumps({"configuration": asdict(spec), "registered": catalog}, ensure_ascii=False, indent=2)
            + "\n").encode()


def auxiliary_receipt_summary(manifest, document, candidate, *, travel=False):
    """从冻结清单和实际收件复算汇总，供运行与离线复核共用。"""
    raw = manifest.read_bytes()
    if document["protocol"]["auxiliary_manifest"] != sha256(raw).hexdigest():
        raise ValueError("Different shared auxiliary manifest")
    spec = AuxiliaryModels(**json.loads(raw)["configuration"])
    records = document["auxiliary_audit"] if travel else [
        call for row in document["rows"] for call in (
            *row["arms"][candidate].get("auxiliary_audit", ()), *row.get("formation_auxiliary_audit", ()),
        )
    ]
    verified = spec.verified_roles(records)
    return spec, {name: {"requests": sum(call["role"] == name for call in records), "verified": name in verified}
                  for name in ("embedding", "rerank")}


@asynccontextmanager
async def open_shared_auxiliary(manifest, *, retry_transport=False):
    """只在当前清单与启动时指纹一致时开放请求和客户端收件。"""
    frozen = json.loads(manifest.read_bytes())
    spec = AuxiliaryModels(**frozen["configuration"])
    async with httpx.AsyncClient(base_url=spec.base_url + "/", timeout=spec.timeout_seconds, trust_env=False) as client:
        catalog = spec.verify_catalog((await client.get("models")).raise_for_status().json())
        if catalog != frozen["registered"]:
            raise ValueError("The auxiliary catalog changed since the comparison was planned")
        yield SharedAuxiliaryModels(client, spec, retry_transport=retry_transport)
