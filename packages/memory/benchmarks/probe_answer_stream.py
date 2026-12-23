"""单独测量已归档 Persona 答题请求的流式首输出，无评分或记忆写入。"""

import argparse
import asyncio
import getpass
import json
import os
from pathlib import Path
from time import perf_counter

from openai import AsyncOpenAI

from product_baseline import fingerprint
from product_report import timings


async def measure(client, settings, messages):
    """首个可见正文分片和完整流分别从同一次发起请求开始计时。"""
    first_content_ms = None
    finish_reason = None
    start = perf_counter()
    async with await client.chat.completions.create(
        model=settings["model"], messages=messages, temperature=settings["temperature"],
        max_tokens=settings["max_tokens"], stream=True,
        extra_body={"chat_template_kwargs": {"enable_thinking": settings["thinking"]}},
    ) as stream:
        async for chunk in stream:
            if chunk.model != settings["model"]:
                raise ValueError("Unexpected streaming response model")
            for choice in chunk.choices:
                if first_content_ms is None and choice.delta.content:
                    first_content_ms = (perf_counter() - start) * 1000
                if choice.finish_reason:
                    finish_reason = choice.finish_reason
    if finish_reason is None:
        raise ValueError("Incomplete answer stream")
    return {"first_content_ms": first_content_ms, "stream_complete_ms": (perf_counter() - start) * 1000,
            "finish_reason": finish_reason}


async def probe(paths, endpoint, key):
    requests = []
    for path in paths:
        document = json.loads(path.read_bytes())
        if ("requests" not in document or document["results"].get("bench") != "persona"
                or "error" in document["results"]["arms"]["best_memory"]):
            raise ValueError("Expected a retained, successful Persona candidate archive")
        request = document["requests"]
        settings = {name: request["settings"][name] for name in ("model", "temperature", "max_tokens", "thinking")}
        requests.append((settings, request["best_memory"]["messages"]))

    rows = []
    async with AsyncOpenAI(base_url=endpoint, api_key=key, timeout=180, max_retries=0) as client:
        for settings, messages in requests:
            row = {"input_sha256": fingerprint({"settings": settings, "messages": messages}), "settings": settings}
            try:
                row.update(await measure(client, settings, messages))
            except Exception as exc:
                row["error"] = type(exc).__name__
            rows.append(row)
    return {
        "protocol": "persona_archived_candidate_stream_v1", "attempted": len(rows),
        "failed": sum("error" in row for row in rows),
        "timings_ms": {name: timings([row[name] for row in rows if row.get(name) is not None])
                       for name in ("first_content_ms", "stream_complete_ms")},
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("questions", nargs="+", type=Path, help="允许留存的 Persona 逐题 JSON")
    parser.add_argument("--base-url", default=os.environ.get("MODEL_ENDPOINT"))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not args.base_url:
        parser.error("provide --base-url or MODEL_ENDPOINT")
    if args.output.exists():
        parser.error("output already exists")
    key = os.environ.get("BEST_MEMORY_API_KEY") or getpass.getpass("Model token: ")
    report = asyncio.run(probe(args.questions, args.base_url, key))
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
        out.write("\n")
    print(json.dumps({name: value for name, value in report.items() if name != "rows"}, ensure_ascii=False))
    return int(report["timings_ms"]["first_content_ms"] is None)


if __name__ == "__main__":
    raise SystemExit(main())
