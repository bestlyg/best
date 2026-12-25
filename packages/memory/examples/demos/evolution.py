"""无网络示例。用项目负责人查找交付信息，并记录实际执行结果。"""

import asyncio
import json

from best_memory import (
    AccessContext, BestMemory, MemoryRef, RecallTrace, Source, SourceRef, SpaceRef, builtin_registry,
)
from best_memory.plugins.consolidation import Consolidator
from best_memory.plugins.facts.contracts import FactHop, MemoryAtom
from best_memory.plugins.facts.reader import FactReader
from best_memory.plugins.experience.feedback import ExecutionFeedback, FeedbackRecorder, MemoryUsage, UsageStage
from best_memory.plugins.retrieval.planning import QueryPlanner
from best_memory.ports import Model
from best_memory.runtime import EmptyConfig


class BySubject(QueryPlanner):
    """第二轮检索原问题命中的负责人。"""

    async def next_query(self, queries, graph):
        return next((item.subject for item in graph.nodes if item.layer == "fact"), None)


class LocalDigest(Model):
    """演示模型依赖注入，保留原文以便离线检查。"""

    async def complete(self, system, prompt):
        return "\n".join(json.loads(prompt))


async def main():
    registry = builtin_registry()
    registry.add("host.subject", "planner", EmptyConfig, lambda cfg: BySubject())
    registry.add("host.local", "model", EmptyConfig, lambda cfg: LocalDigest())
    bindings = {
        "types": {"plugin_id": "types.policy", "options": {"parents": {
            "fact": [], "summary": ["fact", "summary"], "feedback": ["fact"],
        }}},
        "resolver": {"plugin_id": "fact.corrections"},
        "facts": {"plugin_id": "fact.reader", "dependencies": {"resolver": "resolver"}},
        "model": {"plugin_id": "host.local"},
        "summaries": {"plugin_id": "tree.summary", "options": {"generation": "demo-v1", "fanout": 2},
                      "dependencies": {"model": "model"}},
        "log": {"plugin_id": "evidence.feedback"},
        "follow": {"plugin_id": "host.subject"},
        "compose": {"plugin_id": "budget.compose", "options": {"coverage": True}},
        "recall": {"options": {"max_rounds": 2},
                   "dependencies": {"planner": "follow", "composer": "compose"}},
    }
    space = SpaceRef("demo", "reports")
    spaces = frozenset({space})
    access = AccessContext("demo", "operator", spaces, spaces)
    async with BestMemory({"dependency_policy": "types", "bindings": bindings}, registry, environ={}) as app:
        engine = app.engine
        rows = [Source(SourceRef(space, "inline", key, "1"), {}, "operator", None, text)
                for key, text in [("team", "Mira owns Atlas"), ("date", "Mira delivers Friday"),
                                  ("check", "Delivery confirmed")]]
        await engine.observe(access, space, rows)
        refs = []
        for i, (predicate, value) in enumerate([("project", "Atlas"), ("delivery", "Friday")]):
            atom = MemoryAtom(MemoryRef(space, predicate, 1), "Mira", predicate, value, (rows[i].ref,))
            await engine.publish(access, atom.revision(f"publish-{predicate}"))
            refs.append(atom.ref)

        facts = app.runtime.get("facts", FactReader)
        assert (await facts.query(engine, access, "Mira", "delivery"))[0].ref == refs[1]
        trace = RecallTrace()
        hits = await engine.recall(access, "Atlas", 240, allowed_refs=frozenset(refs),
                                   trace=trace, overhead=lambda item, i: len(f"[{i}] ") + 1)
        assert {item.ref for item in hits} == set(refs)
        print(trace.stages)

        owner = MemoryAtom(MemoryRef(space, "owner", 1), "Atlas", "owner", "Mira", (rows[0].ref,))
        await engine.publish(access, owner.revision("publish-owner"))
        path, = await facts.paths(engine, access, "Atlas", ("owner", "delivery"), max_paths=32)
        assert [hit.ref for hit in path] == [owner.ref, refs[1]]
        print([(hit.subject, hit.predicate, hit.value) for hit in path])
        reverse_path, = await facts.paths(
            engine, access, "Atlas", (FactHop("project", reverse=True), "delivery"), max_paths=32,
        )
        assert [hit.ref for hit in reverse_path] == refs

        root = await app.runtime.get("summaries", Consolidator).consolidate(engine, access, refs)
        print((await engine.read_evidence(access, root)).text)
        receipt = await app.runtime.get("log", FeedbackRecorder).record(
            engine, access, MemoryUsage(refs[1], UsageStage.APPLIED),
            ExecutionFeedback("run-1", True, (rows[2].ref,)),
        )
        assert await engine.read_evidence(access, receipt.ref)


if __name__ == "__main__":
    asyncio.run(main())
