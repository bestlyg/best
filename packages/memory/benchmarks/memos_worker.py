"""在隔离本地状态中启动 MemOS 的原生产品 API，适配统一模型网关。"""

from __future__ import annotations

import argparse
from asyncio import gather
from asyncio import sleep as async_sleep
from contextlib import nullcontext
import getpass
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
from threading import Lock
from time import sleep
from types import ModuleType
from uuid import uuid4

from openai import APIError, APIStatusError
from openai._utils import is_given

from auxiliary_models import AUXILIARY_RETRY_POLICY, AuxiliaryModels, DEFAULT_PATH, receive_auxiliary
from benchmark_env import execution_environment
from generation_gate import GenerationGate
from generation_transport import GENERATION_TRANSPORT, MODEL_ATTEMPTS, retryable_generation
from qdrant_readiness import GRAPH_STORAGE_AUDIT, collection_snapshot, neo4j_snapshot


def memos_runtime(package: ModuleType) -> dict[str, str]:
    """用已导入的代码和数据库客户端版本标识原生竞品运行时。"""
    root = Path(package.__file__).resolve().parent
    sources = {
        source.relative_to(root).as_posix(): sha256(source.read_bytes()).hexdigest()
        for source in root.rglob("*.py")
    }
    return {
        "version": package.__version__,
        "python_sources_sha256": sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest(),
        "neo4j_client": version("neo4j"),
        "qdrant_client": version("qdrant-client"),
    }


def audited_completion(options, resource, model, base_url):
    """固定 MemOS 生成请求的共享参数，发现意外的模型或网关时停止发送。"""
    if options.get("model") != model or str(resource._client.base_url).rstrip("/") != base_url.rstrip("/"):
        raise ValueError("Unexpected MemOS model or endpoint")
    if options.get("stream"):
        raise ValueError("Audited MemOS completions require a final response")
    options.pop("max_completion_tokens", None)
    options.update(temperature=0, max_tokens=2048, top_p=1, timeout=180)


def audit_auxiliary(location, spec, record, *, retry_transport=False):
    """在原生客户端收到响应后核对模型、请求位置及形状，纳入超时和降级证据。"""
    import requests
    from openai import APIConnectionError
    from openai.resources.embeddings import Embeddings
    from memos.reranker import http_bge, http_bge_strategy
    embed = Embeddings.create

    def audited_embed(resource, **options):
        try:
            if options["model"] != spec.embedding_model or str(resource._client.base_url).rstrip("/") != spec.base_url:
                raise ValueError("Unexpected MemOS embedding model or endpoint")
            options["timeout"] = spec.timeout_seconds
            # 使用已登记的原生向量维度，避免 OpenAI 兼容客户端请求降维。
            options.pop("dimensions", None)
            inputs = options["input"]
            size = 1 if isinstance(inputs, str) else len(inputs)
            if retry_transport:
                resource = resource._client.with_options(max_retries=0).embeddings
            response, attempt = receive_auxiliary(lambda: embed(resource, **options), APIConnectionError,
                                                  "embeddings", {"model": options["model"], "input": inputs},
                                                  retry_transport=retry_transport)
            spec.embeddings(response.model_dump(), size)
        except Exception as exc:
            record(location, {"role": "embedding", "verified_response": False, "error": type(exc).__name__})
            raise
        record(location, {"role": "embedding", "verified_response": True, "requested_model": spec.embedding_model,
                          "response_model": response.model, "rows": size, **attempt})
        return response

    class AuditedRerankRequests:
        def post(self, url, **options):
            try:
                request = options["json"]
                if url != spec.base_url + "/rerank" or request["model"] != spec.reranker_model:
                    raise ValueError("Unexpected MemOS reranker model or endpoint")
                request["top_n"] = len(request["documents"])
                options["timeout"] = spec.timeout_seconds
                response, attempt = receive_auxiliary(
                    lambda: requests.post(url, **options), (requests.Timeout, requests.ConnectionError),
                    "rerank", request, retry_transport=retry_transport,
                )
                response.raise_for_status()
                body = response.json()
                scores = spec.scores(body, request["top_n"])
            except Exception as exc:
                record(location, {"role": "rerank", "verified_response": False, "error": type(exc).__name__})
                raise
            record(location, {"role": "rerank", "verified_response": True, "requested_model": spec.reranker_model,
                              "response_model": body.get("model"), "rows": len(scores), **attempt})
            return response

        def __getattr__(self, name):
            return getattr(requests, name)

    Embeddings.create = audited_embed
    http_bge.requests = http_bge_strategy.requests = AuditedRerankRequests()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--neo4j-password-file", required=True, type=Path)
    parser.add_argument("--neo4j-port", default=18741, type=int)
    parser.add_argument("--qdrant-port", default=18742, type=int)
    parser.add_argument("--qdrant-timeout", type=int)
    parser.add_argument("--local-model-url", default="http://127.0.0.1:18739/v1")
    parser.add_argument("--port", default=18743, type=int)
    parser.add_argument("--llm-audit", type=Path, help="Require the shared Qwen settings and audit confirmed responses")
    parser.add_argument("--auxiliary-config", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--auxiliary-transport-retry", action="store_true")
    parser.add_argument("--generation-gate", type=Path)
    args = parser.parse_args()
    if args.qdrant_timeout is not None and args.qdrant_timeout < 1:
        parser.error("Qdrant timeout must be positive")
    if args.generation_gate is not None and args.llm_audit is None:
        parser.error("The shared generation gate requires an audited worker")
    if args.auxiliary_transport_retry and args.llm_audit is None:
        parser.error("Auxiliary transport recovery requires an audited worker")
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    password = args.neo4j_password_file.read_text().strip()
    audit = args.llm_audit.resolve() if args.llm_audit else None
    spec = AuxiliaryModels.load(args.auxiliary_config) if audit else None
    aux_digest = sha256(args.auxiliary_config.read_bytes()).hexdigest() if spec else None
    state = args.state.resolve()
    for name in ("cubes", "files"):
        (state / name).mkdir(parents=True, exist_ok=True)
    os.chdir(state)
    for name in tuple(os.environ):
        if name.casefold() in ("http_proxy", "https_proxy", "all_proxy"):
            del os.environ[name]
    os.environ.update(
        {
            "OPENAI_API_KEY": key,
            "OPENAI_API_BASE": args.base_url,
            "QWEN_API_KEY": key,
            "QWEN_API_BASE": args.base_url,
            "MEMRADER_API_KEY": key,
            "MEMRADER_API_BASE": args.base_url,
            "MOS_CHAT_MODEL": args.model,
            "MEMRADER_MODEL": args.model,
            "MEMREADER_GENERAL_MODEL": args.model,
            "QWEN_MODEL": args.model,
            "MOS_CHAT_MODEL_PROVIDER": "openai",
            "MEMREADER_ENABLE_BACKUP": "false",
            "MEMRADER_MAX_TOKENS": "4096",
            "MOS_CUBE_PATH": str(state / "cubes"),
            "MEMOS_BASE_PATH": str(state),
            "FILE_LOCAL_PATH": str(state / "files"),
            "MOS_EMBEDDER_BACKEND": "universal_api",
            "MOS_EMBEDDER_PROVIDER": "openai",
            "MOS_EMBEDDER_MODEL": spec.embedding_model if spec else "BAAI/bge-m3",
            "MOS_EMBEDDER_API_BASE": spec.base_url if spec else args.local_model_url,
            "MOS_EMBEDDER_API_KEY": "local-only",
            "EMBEDDING_DIMENSION": str(spec.dimensions) if spec else "1024",
            "MOS_RERANKER_BACKEND": "http_bge",
            "MOS_RERANKER_MODEL": spec.reranker_model if spec else "BAAI/bge-reranker-base",
            "MOS_RERANKER_URL": (spec.base_url if spec else args.local_model_url.rstrip("/")) + "/rerank",
            "GRAPH_DB_BACKEND": "neo4j-community",
            "NEO4J_URI": f"bolt://127.0.0.1:{args.neo4j_port}",
            "NEO4J_USER": "neo4j",
            "NEO4J_PASSWORD": password,
            "NEO4J_DB_NAME": "neo4j",
            "QDRANT_HOST": "127.0.0.1",
            "QDRANT_PORT": str(args.qdrant_port),
            "MEMSCHEDULER_USE_REDIS_QUEUE": "false",
            "MOS_ENABLE_SCHEDULER": "false",
            "ENABLE_CHAT_API": "false",
            "ASYNC_MODE": "sync",
        }
    )

    from openai.resources.chat.completions import AsyncCompletions, Completions
    import uvicorn

    def configure(kwargs):
        # 保留产品的原始消息、模型参数以及工具，仅设置目标网关的原生推理开关。
        if kwargs.get("model") == args.model:
            body = dict(kwargs.get("extra_body") or {})
            body.pop("enable_thinking", None)
            body["chat_template_kwargs"] = {
                **body.get("chat_template_kwargs", {}),
                "enable_thinking": False,
            }
            kwargs["extra_body"] = body
        return kwargs

    synchronous = Completions.create
    asynchronous = AsyncCompletions.create
    lock = Lock()
    auxiliary_audit = audit.with_suffix(".auxiliary.jsonl") if audit else None
    if audit:
        audit.touch(mode=0o600, exist_ok=False)
        auxiliary_audit.touch(mode=0o600, exist_ok=False)
    endpoint_sha = sha256(args.base_url.encode()).hexdigest()

    def append(path, row):
        with lock, path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row) + "\n")

    def record(call, *, result=None, error=None):
        verified = result is not None and result.model == args.model
        row = {**call, "model": args.model, "endpoint_sha256": endpoint_sha,
               "verified_response": verified, "temperature": 0, "max_tokens": 2048,
               "top_p": 1, "thinking": False, "timeout_seconds": 180,
               "error": type(error).__name__ if error is not None else None}
        if result is not None:
            row["response_model"] = result.model
        if error is not None:
            row["retryable_transport"] = retryable_generation(error)
            if isinstance(error, APIStatusError):
                row["http_status"] = error.status_code
        append(audit, row)
        if result is not None and not verified:
            raise ValueError("Unexpected MemOS response model")
        return result

    def audited_request(resource, kwargs):
        audited_completion(kwargs, resource, args.model, args.base_url)
        configure(kwargs)
        # MemOS 用 SDK 的 NOT_GIVEN 表示省略 tools 等参数，摘要应同样视为未传入。
        request = {name: value for name, value in kwargs.items() if is_given(value)}
        signature = sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        call = {"request_sha256": signature, "operation_id": uuid4().hex}
        return resource._client.with_options(max_retries=0).chat.completions, call

    def create(self, **kwargs):
        if audit is None:
            return synchronous(self, **configure(kwargs))
        resource, call = audited_request(self, kwargs)
        for attempt in range(MODEL_ATTEMPTS):
            try:
                with (gate.request() if gate else nullcontext()):
                    result = synchronous(resource, **kwargs)
            except APIError as error:
                record(call, error=error)
                if not retryable_generation(error) or attempt + 1 == MODEL_ATTEMPTS:
                    raise
                sleep(2 ** attempt)
            else:
                return record(call, result=result)

    async def create_async(self, **kwargs):
        if audit is None:
            return await asynchronous(self, **configure(kwargs))
        resource, call = audited_request(self, kwargs)
        for attempt in range(MODEL_ATTEMPTS):
            try:
                async with (gate.request_async() if gate else nullcontext()):
                    result = await asynchronous(resource, **kwargs)
            except APIError as error:
                record(call, error=error)
                if not retryable_generation(error) or attempt + 1 == MODEL_ATTEMPTS:
                    raise
                await async_sleep(2 ** attempt)
            else:
                return record(call, result=result)

    Completions.create = create
    AsyncCompletions.create = create_async
    if auxiliary_audit:
        audit_auxiliary(auxiliary_audit, spec, append, retry_transport=args.auxiliary_transport_retry)
    if args.qdrant_timeout is not None:
        from qdrant_client import QdrantClient

        init = QdrantClient.__init__

        def local_qdrant(client, *positional, **options):
            if options.get("host") == "127.0.0.1" and options.get("port") == args.qdrant_port:
                options.setdefault("timeout", args.qdrant_timeout)
            init(client, *positional, **options)

        QdrantClient.__init__ = local_qdrant
    from memos.api.server_api import app

    if audit:
        import memos

        runtime = memos_runtime(memos)

        @app.get("/benchmark-contract")
        async def benchmark_contract():
            return {
                "model": args.model, "endpoint_sha256": endpoint_sha,
                "auxiliary_config_sha256": aux_digest,
                "max_tokens": 2048, "temperature": 0, "top_p": 1, "thinking": False,
                "timeout_seconds": 180, "audit_file": audit.name, "environment": execution_environment(),
                "memos_runtime": runtime, "generation_transport": GENERATION_TRANSPORT,
                "auxiliary_audit_file": auxiliary_audit.name,
                "storage_audit": GRAPH_STORAGE_AUDIT,
                **({"auxiliary_transport": AUXILIARY_RETRY_POLICY} if args.auxiliary_transport_retry else {}),
                **({"generation_gate": gate.identity} if gate else {}),
                **({"qdrant_timeout_seconds": args.qdrant_timeout} if args.qdrant_timeout else {}),
            }

        @app.get("/benchmark-storage")
        async def benchmark_storage():
            vector, graph = await gather(collection_snapshot(args.qdrant_port),
                                         neo4j_snapshot(args.neo4j_port, password))
            return {**vector, "neo4j": graph}

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
