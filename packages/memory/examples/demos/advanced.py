"""不访问外部服务，演示统一装配中的画像、真实反馈和请求级证据。"""

import asyncio
from dataclasses import replace
import json

from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, WaitFor
from best_memory.plugins.experience.actions import ActionTraceRecorder
from best_memory.plugins.facts.reader import FactReader
from best_memory.plugins.experience.feedback import ExecutionFeedback
from best_memory.ports import EmbeddingModel, Model


class ExampleEmbedding(EmbeddingModel):
    """仅为运行示例提供确定的二维向量。"""

    async def embed(self, texts):
        return [(float("invoice" in text), 1.0) for text in texts]


class ExampleModel(Model):
    """固定分类与提案供演示接口，真实应用由宿主传入模型。"""

    async def complete(self, system, prompt):
        data = json.loads(prompt)
        if "messages" in data:
            return json.dumps({"reports": [{"index": 0, "predicate": "preference"}]})
        if "reports" in data:
            return json.dumps({"pairs": [{"indices": [1, 0], "topic": "Invoice format", "relation": "exception"}]})
        return json.dumps({"lesson": {
            "condition": "When saving an export", "actions": [0],
            "procedure": "Use the export tool.", "check": "Verify the saved file.",
        }})


async def main():
    space = SpaceRef("demo", "one-user")
    access = AccessContext("demo", "alice", {space}, {space})
    async with BestMemory.advanced(ExampleEmbedding(), ExampleModel()) as app:
        engine = app.engine
        source = Source(SourceRef(space, "inline", "format", "1"),
                        {"session": "invoices", "ordinal": 1}, "user", None,
                        "I prefer PDF only for invoices.")
        await engine.observe(access, space, [source], wait_for=WaitFor.INDEXED)
        facts = app.runtime.get("facts", FactReader)
        previous, = await facts.query(engine, access, "user", "preference")
        update = replace(source, ref=replace(source.ref, source_version="2"), text="I now use CSV for invoices.")
        await engine.observe(access, space, [update])
        current, = await facts.query(engine, access, "user", "preference")
        assert current.value == update.text and not await engine.read_evidence(access, previous.ref)

        # 两次整理之间有新的发言。原始偏好仍可查，例外条件有自己的出处。
        assert not await engine.run_processor(access, space, "evolution")
        exception = Source(SourceRef(space, "inline", "exception", "1"),
                           {"session": "invoices", "ordinal": 2}, "user", None,
                           "For printed invoices, I still need PDF.")
        await engine.observe(access, space, [exception])
        change, = await engine.run_processor(access, space, "evolution")
        note = await engine.read_evidence(access, change.ref)
        assert set(note.sources) == {update.ref, exception.ref}
        assert json.loads(note.text)["earlier"] == update.text

        # 任务消息仍为原始来源。独立的执行回执由宿主确认，真实情况未知时不传 feedback。
        messages = [
            {"role": "user", "content": "Export this invoice"},
            {"role": "assistant", "tool_calls": [
                {"id": "c1", "function": {"name": "export", "arguments": "{}"}},
            ]},
            {"role": "tool", "tool_call_id": "c1", "content": "Export saved and verified"},
        ]
        rows = [Source(SourceRef(space, "inline", f"run-{i}", "1"), {}, "agent", None, json.dumps(msg))
                for i, msg in enumerate(messages)]
        result = Source(SourceRef(space, "inline", "receipt", "1"), {}, "service", None, "Export verified")
        await engine.observe(access, space, [*rows, result])
        actions = app.runtime.get("actions", ActionTraceRecorder)
        await actions.record(engine, access, [s.ref for s in rows],
                             feedback=ExecutionFeedback("run", True, (result.ref,)))
        skill, = await engine.run_processor(access, space, "lessons")
        await engine.sync_index(access, space)
        chosen = frozenset({skill.ref, change.ref})
        hits = await engine.recall(access, "invoice export", 1024, allowed_refs=chosen)
        assert {h.ref for h in hits} == chosen
        print([(h.layer, len(h.sources)) for h in hits])


if __name__ == "__main__":
    asyncio.run(main())
