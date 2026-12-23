"""对同一模型做小规模分档吞吐实测，不读取评测题目或生成正式成绩。"""

import asyncio
from math import ceil
import os
from pathlib import Path
from time import perf_counter
import argparse
import json

from openai import AsyncOpenAI, APIError

from product_baseline import MODEL


async def probe(client, level, count):
    """固定总请求数和输出上限，统计成功吞吐与实际请求 P95。"""
    slots = asyncio.Semaphore(level)

    async def send(index):
        async with slots:
            start = perf_counter()
            try:
                result = await client.chat.completions.create(
                    model=MODEL, temperature=0, top_p=1, max_tokens=128,
                    messages=[{"role": "user", "content": f"从 {1000 + index} 开始，依次写出连续的二十个整数，只用空格分隔。"}],
                    extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                )
                ok = (result.model == MODEL and bool(result.choices)
                      and result.choices[0].finish_reason == "stop"
                      and result.choices[0].message.content.split() ==
                      [str(n) for n in range(1000 + index, 1020 + index)])
            except (APIError, AttributeError):
                ok = False
            return ok, perf_counter() - start

    started = perf_counter()
    samples = await asyncio.gather(*(send(i) for i in range(count)))
    elapsed = perf_counter() - started
    good = sum(ok for ok, _ in samples)
    return {"limit": level, "requests": count, "valid": good, "seconds": elapsed,
            "valid_per_second": good / elapsed, "p95_seconds": sorted(t for _, t in samples)[ceil(.95 * count) - 1]}


async def main(output):
    """失败时停止升档，报告仅建议下一轮可试的容量，不替换正在运行的控制器。"""
    report = {"model": MODEL, "synthetic": True, "levels": [], "recommended_limit": None}
    with output.open("x", encoding="utf-8") as stream:
        async with AsyncOpenAI(base_url=os.environ["MODEL_ENDPOINT"], api_key=os.environ["BEST_MEMORY_API_KEY"],
                               timeout=180, max_retries=0) as client:
            best = None
            for level in (2, 4, 8, 16):
                row = await probe(client, level, 16)
                report["levels"].append(row)
                print(json.dumps(row), flush=True)
                if row["valid"] != row["requests"]:
                    break
                if best is None or (row["valid_per_second"] >= 1.1 * best["valid_per_second"]
                                    and row["p95_seconds"] <= 1.5 * best["p95_seconds"]):
                    report["recommended_limit"] = level
                    best = row
        json.dump(report, stream, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(main(parser.parse_args().output))
