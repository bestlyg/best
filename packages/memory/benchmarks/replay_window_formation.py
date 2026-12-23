"""按完整开发历史逐会话形成经历，比较输出版本、正文、出处和定位读取开销。无生成、答题或打分。"""

import argparse
import asyncio
from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import subprocess
from time import perf_counter

from best_memory import AccessContext, BestMemory, SpaceRef
from evaluate import DIALOGUE, native
from omni_dialogue import cases, history_source
from product_baseline import fingerprint
from product_report import timings
from smoke import digest


async def replay(root, panel):
    """每条完整历史从空空间开始，不向 SDK 传入问题、标注或未来会话。"""
    cmd = native(panel, root)[0]
    dataset = Path(cmd[cmd.index("--dataset") + 1])
    frozen = Path(cmd[cmd.index("--panels") + 1])
    raw = dataset.read_bytes()
    manifest = json.loads(frozen.read_bytes())
    if manifest["kind"] != panel or manifest["dataset_sha256"] != sha256(raw).hexdigest():
        raise ValueError("Unexpected dialogue dataset")
    dev = manifest["panels"]["dev"]
    wanted = {case for case, _ in dev}
    config = {"bindings": {"windows": {"plugin_id": "window.processor", "options": {"size": 4}}},
              "processors": ["windows"]}
    elapsed, outputs = [], []
    sources = reads = unrelated = 0
    remaining = wanted.copy()
    for case, history, _ in cases(panel, json.loads(raw)):
        if case not in wanted:
            continue
        remaining.remove(case)
        space = SpaceRef("evaluation", case)
        access = AccessContext("evaluation", case, {space}, {space})
        async with BestMemory(config, environ={}) as app:
            engine = app.engine
            original = engine.store.source

            async def measured(ref):
                nonlocal reads, unrelated
                reads += 1
                unrelated += ref not in active
                return await original(ref)

            for _, group in groupby(enumerate(history), key=lambda item: item[1][0]):
                batch = [history_source(space, i, entry) for i, entry in group if entry[4]]
                active = {s.ref for s in batch}
                sources += len(batch)
                await engine.observe(access, space, batch, processors=())
                engine.store.source = measured
                start = perf_counter()
                receipts = await engine.run_processor(access, space, "windows")
                elapsed.append((perf_counter() - start) * 1000)
                engine.store.source = original
                # 按宿主提供的原始序号独立重建区间。不能遗漏窗口，也不能混入早先会话。
                buckets = defaultdict(list)
                for row in batch:
                    buckets[row.locator["ordinal"] // 4].append(row)
                expected = {tuple(s.ref for s in block): block for block in buckets.values() if len(block) >= 2}
                for receipt in receipts:
                    record = await engine.store.record(receipt.ref)
                    members = expected.pop(record.sources)
                    body = "\n".join(f"{s.occurred_at.isoformat()} {s.speaker}: {s.text}" for s in members)
                    if record.withdrawn or record.ref != receipt.ref or receipt.ref.version != 1 or record.content != body:
                        raise ValueError("Episode body or version differs from its original session")
                    outputs.append(fingerprint([asdict(record.ref), [asdict(r) for r in record.sources], body]))
                if expected:
                    raise ValueError("Missing episode")
            if await engine.run_processor(access, space, "windows"):
                raise ValueError("Repeated consumption without changes")
    if remaining or not outputs:
        raise ValueError("Incomplete development histories")
    return dict(formal=False, panel=panel, commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                driver_sha256=digest(Path(__file__)), dataset_sha256=manifest["dataset_sha256"], pool_sha256=digest(frozen),
                config_sha256=fingerprint(config), histories=len(wanted), sources=sources, episodes=len(outputs),
                output_sha256=fingerprint(outputs), body_reads=reads, other_session_reads=unrelated,
                formation_ms=timings(elapsed), total_formation_seconds=sum(elapsed) / 1000)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=DIALOGUE)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = asyncio.run(replay(args.root, args.panel))
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
