"""用两个仓库的受控拣货任务演示成对学习。两种固定模板仅验证机制。"""

import asyncio
import json
from dataclasses import asdict, replace

from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, advanced_config
from best_memory.plugins.experience.feedback import ExecutionFeedback
from best_memory.plugins.retrieval.paired_utility import ExecutionPair, PairedUtility

SPACE = SpaceRef("demo", "assembly")
ACCESS = AccessContext("demo", "operator", {SPACE}, {SPACE})


def source(key, text):
    return Source(SourceRef(SPACE, "inline", key, "1"), {}, "service", None, text)


def order(index, warehouses, parts):
    """按仓库优先级取两种不同的零件。同一仓库可能重复登记了同一件物料。"""
    first, second = (f"{name}{index}" for name in warehouses)
    stock = [parts[0], parts[0] if index % 2 == 0 else parts[1], parts[2], parts[3]]
    rows = [source(f"{index}-{i}", f"{first if i < 2 else second} {part}")
            for i, part in enumerate(stock)]
    return f"{first} {second}", rows, set(list(dict.fromkeys(stock))[:2])


async def pick(engine, task):
    """执行器只能使用交付的两条记录。完整库存仅用于核对结果。"""
    query, rows, expected = task
    receipts = await engine.observe(ACCESS, SPACE, rows, processors=())
    evidence = await engine.recall(ACCESS, query, 256, limit=2, allowed_refs=frozenset(r.ref for r in rows))
    return evidence, {item.text.split()[1] for item in evidence} == expected, receipts[-1].seq


def alternative():
    """另一臂只替换组装插件，保留相同的召回、来源覆盖和预算。"""
    preset = advanced_config(offline=True)
    bindings = tuple(replace(b, plugin_id="evidence_utility.compose") if b.name == "composer" else b
                     for b in preset.bindings)
    return BestMemory(replace(preset, bindings=bindings), environ={})


async def train():
    async with BestMemory.advanced() as baseline, alternative() as other:
        pairs = []
        for index in range(32):
            task = order(index, ("east", "west"), ("spring", "valve", "cap", "seal"))
            left, right = await pick(baseline.engine, task), await pick(other.engine, task)
            receipts = [source(f"run-{index}-{arm}", str(success))
                        for arm, (_, success, _) in enumerate((left, right))]
            await baseline.engine.observe(ACCESS, SPACE, receipts, processors=())
            outcomes = [ExecutionFeedback(row.ref.source_id, success, (row.ref,), environment_id="packing")
                        for row, (_, success, _) in zip(receipts, (left, right), strict=True)]
            pairs.append(ExecutionPair(task[0], left[0], right[0], *outcomes, input_offsets={SPACE: left[2]}))
        return await PairedUtility.fit(baseline.engine, ACCESS, pairs)


async def main():
    # 冻结参数，重新启动三个空库。验证库存与执行结果不参与拟合。
    frozen = json.dumps(asdict(await train()), allow_nan=False)
    model = PairedUtility(**json.loads(frozen))
    async with BestMemory.advanced() as baseline, alternative() as other, BestMemory.advanced(
        paired_utility=model,
    ) as learned:
        scores = [0, 0, 0]
        for index in range(128):
            task = order(index, ("coast", "harbor"), ("hinge", "clip", "panel", "hook"))
            for arm, app in enumerate((baseline, other, learned)):
                _, success, _ = await pick(app.engine, task)
                scores[arm] += success
        print("Two synthetic templates, 128 orders. Advanced / alternative / paired:", *scores)


if __name__ == "__main__":
    asyncio.run(main())
