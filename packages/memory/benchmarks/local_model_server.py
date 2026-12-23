"""为本地对标服务提供经核验的 CPU 向量与重排模型 HTTP 接口。"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from math import exp
from pathlib import Path

from onnx_embedding import LocalBgeM3, LocalBgeReranker

EMBEDDING_MODEL = "BAAI/bge-m3"
RERANK_MODEL = "BAAI/bge-reranker-base"


def texts(value):
    """验证服务收到的正文批次，保留请求顺序。"""
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not 1 <= len(value) <= 256:
        raise ValueError("Expected a nonempty text batch")
    if not all(isinstance(item, str) for item in value):
        raise ValueError("Expected text inputs")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--embedding-dir", required=True, type=Path)
    parser.add_argument("--reranker-dir", required=True, type=Path)
    parser.add_argument("--port", type=int, default=18739)
    parser.add_argument("--no-cross-request-cache", action="store_true")
    args = parser.parse_args()
    embedding = LocalBgeM3(args.embedding_dir)
    reranker = LocalBgeReranker(args.reranker_dir)
    reranker_manifest = sha256((args.reranker_dir / "manifest.json").read_bytes()).hexdigest()
    calls = Counter()
    with asyncio.Runner() as runner:

        class Handler(BaseHTTPRequestHandler):
            """只监听本机，接收标准向量与重排请求；不记录正文。"""

            def log_message(self, format, *values):
                pass

            def reply(self, status, body):
                raw = json.dumps(body, ensure_ascii=False).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                if self.path != "/health":
                    self.reply(404, {"error": "Unknown model endpoint"})
                    return
                self.reply(200, {
                    "embedding": EMBEDDING_MODEL, "embedding_manifest": embedding.manifest_sha256,
                    "reranker": RERANK_MODEL,
                    "reranker_manifest": reranker_manifest,
                    "cross_request_cache": not args.no_cross_request_cache,
                    "calls": dict(calls),
                })

            def do_POST(self):
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 4 * 1024 * 1024:
                        raise ValueError("Invalid request size")
                    body = json.loads(self.rfile.read(length))
                    if not isinstance(body, dict):
                        raise ValueError("Expected an object")
                    if self.path == "/v1/embeddings" and body.get("model") == EMBEDDING_MODEL:
                        batch = texts(body.get("input"))
                        if args.no_cross_request_cache:
                            embedding.cache.clear()
                        vectors = runner.run(embedding.embed(batch))
                        if body.get("dimensions", len(vectors[0])) != len(vectors[0]):
                            raise ValueError("Unsupported embedding dimension")
                        tokens = sum(
                            sum(item.attention_mask)
                            for item in embedding.tokenizer.encode_batch(batch)
                        )
                        result = {
                            "object": "list",
                            "model": EMBEDDING_MODEL,
                            "data": [
                                {"object": "embedding", "index": i, "embedding": v}
                                for i, v in enumerate(vectors)
                            ],
                            "usage": {"prompt_tokens": tokens, "total_tokens": tokens},
                        }
                        calls["embedding"] += 1
                    elif self.path == "/v1/rerank" and body.get("model") == RERANK_MODEL:
                        query = body.get("query")
                        if not isinstance(query, str):
                            raise ValueError("Expected query text")
                        batch = texts(body.get("documents"))
                        scores = runner.run(reranker.score(query, batch))
                        result = {
                            "results": [
                                {"index": i, "relevance_score": 1 / (1 + exp(-score))}
                                for i, score in sorted(enumerate(scores), key=lambda row: -row[1])
                            ]
                        }
                        calls["rerank"] += 1
                    else:
                        self.reply(404, {"error": "Unknown model endpoint"})
                        return
                    self.reply(200, result)
                except (ValueError, TypeError):
                    self.reply(400, {"error": "Invalid model request"})
                except Exception:
                    self.reply(500, {"error": "Local model inference failed"})

        with HTTPServer(("127.0.0.1", args.port), Handler) as server:
            print(f"Local model server listening on 127.0.0.1:{args.port}", flush=True)
            server.serve_forever()


if __name__ == "__main__":
    main()
