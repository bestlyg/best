"""将固定的 Hy-Memory SDK 接入原生 Travel 记忆协议。"""

import argparse
import asyncio
from contextlib import asynccontextmanager, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
from time import sleep
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel

from auxiliary_models import (
    AUXILIARY_RETRY_POLICY, RETRY_DELAY, TRANSPORT_ERRORS, AuxiliaryModels, DEFAULT_PATH,
    auxiliary_manifest, auxiliary_retry,
)
from generation_gate import GenerationGate
from local_evaluation import write_json
from product_baseline import BUDGET, LIMIT, MODEL


METHOD = "hy-memory"


def worker_url(value):
    """只接受本轮主机上的隔离 HTTP worker 地址。"""
    url = urlsplit(value)
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or url.path or url.username or url.password
            or url.query or url.fragment or not url.port):
        raise ValueError("Hy-Memory requires a local HTTP worker address with an explicit port")
    return value


def travel_messages(chunk):
    """还原已记录的原生工具交换，起始行程没有工具记录时走 Chat 写入。"""
    entry = json.loads(chunk)
    if "query" not in entry:
        entry = {"query": entry["task"], "final_plan": entry["action"]}
    messages = [{"role": "user", "content": entry["query"]}]
    for step in entry.get("scratchpad", ()):
        calls = step.get("tool_calls", ())
        results = step.get("tool_results", ())
        names = {call["id"]: call["name"] for call in calls}
        returned = {row["tool_call_id"]: row["name"] for row in results}
        if len(names) != len(calls) or len(returned) != len(results) or names != returned:
            raise ValueError("Native Travel tool receipts do not match their calls")
        if not calls:
            continue
        messages.append({"role": "assistant", "content": step.get("thought") or "", "tool_calls": [
            {"id": call["id"], "type": "function",
             "function": {"name": call["name"], "arguments": json.dumps(call["args"], ensure_ascii=False)}}
            for call in calls
        ]})
        messages.extend({
            "role": "tool", "tool_call_id": row["tool_call_id"], "name": row["name"],
            "content": row["result"] if isinstance(row["result"], str) else json.dumps(row["result"], ensure_ascii=False),
        } for row in results)
    scene = "working" if len(messages) > 1 else "chat"
    if entry["final_plan"]:
        messages.append({"role": "assistant", "content": entry["final_plan"]})
    return scene, messages


class HyModels:
    """对接 Hy-Memory 的向量接口和交叉编码器，保留共同服务的实际收件。"""

    device = "remote"
    load_error = ""

    def __init__(self, http, spec):
        self.http, self.spec = http, spec
        self.model_name = spec.reranker_model
        self.audit = []

    def get_embedding_dims(self):
        return self.spec.dimensions

    def _post(self, path, payload):
        attempt = {}
        try:
            response = self.http.post(path, json=payload)
        except TRANSPORT_ERRORS as error:
            attempt = auxiliary_retry(path, payload, error)
            sleep(RETRY_DELAY)
            response = self.http.post(path, json=payload)
        return response.raise_for_status().json(), attempt

    def _post_embeddings(self, texts):
        if not texts:
            return []
        body, attempt = self._post("embeddings", {"model": self.spec.embedding_model, "input": texts})
        vectors = self.spec.embeddings(body, len(texts))
        self.audit.append({"role": "embedding", "requested_model": self.spec.embedding_model,
                           "response_model": body["model"], "rows": len(vectors), **attempt})
        return vectors

    async def embed_batch(self, texts, use_cache=True):
        return await asyncio.to_thread(self._post_embeddings, list(texts))

    async def embed(self, text, use_cache=True):
        vector, = await self.embed_batch([text], use_cache)
        return vector

    async def embed_with_meta(self, text, use_cache=True):
        return await self.embed(text, use_cache), {}

    embed_queued = embed
    embed_queued_with_meta = embed_with_meta

    def initialize(self):
        # 服务清单已经在入口逐项核过。实际请求单独计入召回阶段。
        return {"load_ms": 0, "warmup_ms": 0}

    def score(self, query, documents):
        body, attempt = self._post("rerank", {"model": self.model_name, "query": query,
                                              "documents": documents, "top_n": len(documents)})
        scores = self.spec.scores(body, len(documents))
        self.audit.append({"role": "rerank", "requested_model": self.model_name,
                           "response_model": body.get("model"), "rows": len(scores), **attempt})
        return scores


class Request(BaseModel):
    """原生 MemoryArena 客户端的请求标识。"""

    user_id: str
    memory_system_name: str


class Ingest(Request):
    chunk: str


class Recall(Request):
    question: str


def make_app(manifest, receipt, endpoint, *, generation_gate=None):
    """沿用官方 MemoryClient 的三个 HTTP 入口，实际读写由 Hy-Memory 完成。"""
    from fastapi import FastAPI, HTTPException
    import hy_memory
    from hy_memory import HyMemoryClient
    from hy_memory.pipelines import reader_base
    from hy_memory.pipelines._retrieval import local_rerank
    from openai.resources.chat.completions import AsyncCompletions, Completions

    source = Path(hy_memory.__file__).parent
    implementation = {str(path.relative_to(source)): sha256(path.read_bytes()).hexdigest()
                      for path in sorted(source.rglob("*.py"))}
    implementation_sha256 = sha256(json.dumps(implementation, sort_keys=True).encode()).hexdigest()
    calls, histories = [], {}
    settled = {}
    state = {}

    def configure(resource, kwargs):
        if (kwargs["model"] != MODEL or str(resource._client.base_url).rstrip("/") != endpoint.rstrip("/")
                or kwargs.get("stream")):
            raise ValueError("Hy-Memory requested a different model, endpoint or transport")
        kwargs.pop("max_completion_tokens", None)
        body = dict(kwargs.get("extra_body") or {})
        body["chat_template_kwargs"] = {**body.get("chat_template_kwargs", {}), "enable_thinking": False}
        kwargs.update(temperature=0, top_p=1, max_tokens=2048, extra_body=body)
        record = {"model": MODEL, "temperature": 0, "top_p": 1, "max_tokens": 2048,
                  "thinking": False, "verified_response": False}
        calls.append(record)
        return record

    def verify(result, record):
        record["response_model"] = result.model
        if result.model != MODEL:
            raise ValueError("Unexpected Hy-Memory generation response model")
        record["verified_response"] = True
        return result

    sync, asynchronous = Completions.create, AsyncCompletions.create

    def create(resource, **kwargs):
        record = configure(resource, kwargs)
        with generation_gate.request() if generation_gate else nullcontext():
            return verify(sync(resource, **kwargs), record)

    async def create_async(resource, **kwargs):
        record = configure(resource, kwargs)
        async with generation_gate.request_async() if generation_gate else nullcontext():
            return verify(await asynchronous(resource, **kwargs), record)

    @asynccontextmanager
    async def lifespan(app):
        raw = manifest.read_bytes()
        frozen = json.loads(raw)
        spec = AuxiliaryModels(**frozen["configuration"])
        with httpx.Client(base_url=spec.base_url + "/", timeout=spec.timeout_seconds, trust_env=False) as http:
            if spec.verify_catalog(http.get("models").raise_for_status().json()) != frozen["registered"]:
                raise ValueError("Hy-Memory auxiliary catalog changed since planning")
            models = HyModels(http, spec)
            state.update(auxiliary=models, manifest_sha256=sha256(raw).hexdigest(), lock=asyncio.Lock())
            with (patch.object(local_rerank, "get_local_reranker", return_value=models),
                  patch.object(reader_base, "get_local_reranker", return_value=models),
                  patch.object(Completions, "create", create), patch.object(AsyncCompletions, "create", create_async)):
                client = HyMemoryClient(mode="pro", embedding_service=models)
                state["client"] = client
                try:
                    yield
                finally:
                    await asyncio.to_thread(client.close)

    app = FastAPI(lifespan=lifespan)

    def check(req):
        if req.memory_system_name != METHOD:
            raise HTTPException(400, "Mismatched memory method")

    def write_receipt():
        write_json(receipt, {"generation": calls, "auxiliary": state["auxiliary"].audit, "histories": settled})

    @app.get("/benchmark-contract")
    async def contract():
        return {"method": METHOD, "model": MODEL, "endpoint_sha256": sha256(endpoint.encode()).hexdigest(),
                "auxiliary_manifest": state["manifest_sha256"], "memory_chars": BUDGET, "limit": LIMIT,
                "histories": len(histories), "implementation_sha256": implementation_sha256,
                "auxiliary_transport": AUXILIARY_RETRY_POLICY,
                **({"generation_gate": generation_gate.identity} if generation_gate else {}),
                "generation": {"temperature": 0, "top_p": 1, "thinking": False, "max_tokens": 2048}}

    @app.get("/benchmark-receipt")
    async def saved_receipt():
        if not receipt.is_file():
            raise HTTPException(404, "No completed native memory operations")
        return json.loads(receipt.read_bytes())

    @app.post("/memory/initialize")
    async def initialize(req: Request):
        check(req)
        if req.user_id in histories:
            raise HTTPException(409, "User already initialized")
        histories[req.user_id] = 0
        settled[req.user_id] = []
        return {"status": "ok", "user_id": req.user_id, "memory_system_name": METHOD}

    @app.post("/memory/add")
    async def add(req: Ingest):
        check(req)
        scene, messages = travel_messages(req.chunk)
        async with state["lock"]:
            ordinal = histories[req.user_id]
            start = len(calls)
            result = await state["client"].async_add(messages, user_id=req.user_id, scene=scene,
                                                     session_id=str(ordinal), source="memoryarena")
            succeeded = result["success"] is True
            settled[req.user_id].append({"stage": "formation", "scene": scene, "messages": len(messages),
                                         "generation": [start, len(calls)], "success": succeeded})
            write_receipt()
            if not succeeded:
                raise HTTPException(502, "Hy-Memory rejected the native observation")
            histories[req.user_id] = ordinal + 1
        return {"status": "ok", "user_id": req.user_id, "response": None}

    @app.post("/memory/wrap_user_prompt")
    async def wrap(req: Recall):
        check(req)
        async with state["lock"]:
            ordinal = histories[req.user_id]
            start = len(calls)
            result = await state["client"].async_search(req.question, scene="all", user_ids=[req.user_id], limit=LIMIT)
            memories = result["memories"]
            lines, remaining = [], BUDGET
            for item in memories:
                content = item["content"]
                if len(content) + 1 <= remaining:
                    lines.append(content)
                    remaining -= len(content) + 1
            context = "\n".join(lines) or "None"
            settled[req.user_id].append({"stage": "recall", "history_size": ordinal, "items": len(memories),
                                         "generation": [start, len(calls)], "delivered": len(lines),
                                         "lanes": result["lanes"], "errors": result["errors"]})
            write_receipt()
        return {"status": "ok", "user_id": req.user_id,
                "prompt": f"<memory_context>\n{context}\n</memory_context>\nUser: {req.question}"}

    return app


def main():
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--auxiliary-config", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--generation-gate", type=Path)
    args = parser.parse_args()
    if args.generation_gate and not (args.generation_gate / "limit").is_file():
        parser.error("The shared generation gate is not initialized")
    endpoint = os.environ["MODEL_ENDPOINT"]
    key = os.environ["BEST_MEMORY_API_KEY"]
    state = args.state.resolve()
    state.mkdir(mode=0o700, parents=True, exist_ok=False)
    manifest = state / "auxiliary.json"
    manifest.write_bytes(auxiliary_manifest(args.auxiliary_config))
    spec = json.loads(manifest.read_bytes())["configuration"]
    os.environ.update(MEMORY_DATA_DIR=str(state / "hy-state"), MEMORY_LLM_PROVIDER="openai",
                      MEMORY_LLM_API_KEY=key, MEMORY_LLM_BASE_URL=endpoint, MEMORY_LLM_MODEL=MODEL,
                      MEMORY_LLM_TEMPERATURE="0", MEMORY_LLM_TIMEOUT="180",
                      MEMORY_EMBEDDER_API_KEY="local-only", MEMORY_EMBEDDER_BASE_URL=spec["base_url"],
                      MEMORY_EMBEDDER_MODEL=spec["embedding_model"], MEMORY_EMBEDDING_DIMS=str(spec["dimensions"]),
                      MEMORY_LOCAL_RERANK_ENABLED="true", MEMORY_LOCAL_RERANK_MODEL=spec["reranker_model"],
                      MEMORY_LOCAL_RERANK_DEVICE="remote")
    gate = GenerationGate(args.generation_gate) if args.generation_gate else None
    app = make_app(manifest, state / "receipt.json", endpoint, generation_gate=gate)
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
