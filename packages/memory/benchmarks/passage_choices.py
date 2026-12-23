"""按实际请求和原文坐标记录片段选择，供两种评测器复用。"""

from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json

from best_memory.plugins.retrieval.passages import ModelPassageConfig, ModelPassageFilter
from best_memory.plugins.retrieval.session import SessionOrderedFilter
from best_memory.ports import PassageFilter


def exchange_digest(data):
    """按稳定 JSON 表示核验模型调用。"""
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def replay_passage_choice(pending, system, prompt, schema):
    """只有候选编号、原文顺序和约束都一致，才可复用同一份选择结果。"""
    if not pending:
        raise ValueError("Missing passage decision")
    entry = pending.pop(0)
    reply = {"ids": entry["ids"]}
    if (entry["request"] != exchange_digest([system, prompt, schema])
            or entry["response"] != exchange_digest(reply)):
        raise ValueError("Passage decision differs from receipt")
    return reply


def choice_record(system, prompt, schema, reply):
    """存储交互摘要。只记录局部编号，不保存第二份原文。"""
    entry = {"request": exchange_digest([system, prompt, schema]), "response": exchange_digest(reply)}
    if schema["required"] == ["ids"] and isinstance(reply, dict):
        entry["ids"] = reply.get("ids")
    return entry


class DeliverySelection(PassageFilter):
    """两臂独立重排，逐题共享同一批片段的选择编号；并发请求不能共用可变记录。"""

    uses_model = True

    def __init__(self, store, model, options, context):
        self.model = model
        self.state = ContextVar("delivery_selection")
        selector = ModelPassageFilter(ModelPassageConfig(**options), self)
        self.delegate = SessionOrderedFilter(store, selector, context=context)

    @contextmanager
    def bind(self, record, *, saved=None):
        """首次调用写入本臂回执，复用时拒绝输入、选择次数或输出指纹不一致。"""
        pending = None if saved is None else list(saved["calls"])
        record["calls"] = []
        token = self.state.set((record, pending))
        try:
            yield
            if saved is not None and (pending or record != saved):
                raise ValueError("Delivery selection differs across paired inputs")
        finally:
            self.state.reset(token)

    async def select(self, query, passages):
        record, _ = self.state.get()
        record["pool"] = [
            [ref.source_id, [[p.start_char, p.end_char] for p in parts]] for ref, parts in passages.items()
        ]
        return await self.delegate.select(query, passages)

    async def complete_json(self, system, prompt, *, schema):
        record, pending = self.state.get()
        if pending is None:
            reply = await self.model.complete_json(system, prompt, schema=schema)
        else:
            reply = replay_passage_choice(pending, system, prompt, schema)
        record["calls"].append(choice_record(system, prompt, schema, reply))
        return reply
