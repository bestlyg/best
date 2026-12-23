"""把原生商店已经交付的成交回执接到会话注入入口。"""

from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import re
from time import monotonic
from types import SimpleNamespace

from best_memory import SourceRef, TextSpan
from best_memory.plugins.injection import ContextRequest, InjectionRule, Lifetime, resolve_injections
from best_memory.text import SPAN_SEPARATOR
from memoryarena_backend import ArenaMemory, MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR


RECEIPT_ARM = "best-memory-receipts"
RECEIPT_BUDGET = 4_000
OBSERVATION = "\nEnv Observation: "
COMPLETE = "\nDone: True"
PURCHASE = re.compile(r"^[ \t]*Purchase #\d+: [A-Z0-9]{10} \(\$[0-9,.]+\)[ \t]*$", re.MULTILINE)


class ShoppingReceiptMemory(ArenaMemory):
    """用原始工具返回的版本和区间绑定会话回执。"""

    def __init__(self, user_id, embedding, budget, limit, *, assembly=None, deliveries=None, archive_attempt=None):
        super().__init__(user_id, embedding, budget, limit, vector_project_matches=False,
                         token_budget=120_000, logical_timestamps=True, product=assembly is None,
                         allow_host_reservation=True, assembly=assembly, deliveries=deliveries,
                         archive_attempt=archive_attempt)
        self.rules = []
        self.receipt_deliveries = []

    async def add(self, chunk):
        ordinal = str(self.ordinal)
        await super().add(chunk)
        if not chunk.endswith(COMPLETE) or chunk.count(OBSERVATION) != 1:
            return
        prefix, separator, observation = chunk.removesuffix(COMPLETE).partition(OBSERVATION)
        start = len(prefix) + len(separator)
        spans = tuple(TextSpan(start + span.start(), start + span.end()) for span in PURCHASE.finditer(observation))
        if spans:
            source = SourceRef(self.space, "inline", ordinal, "1")
            self.rules.append(InjectionRule(f"result-{ordinal}", source, Lifetime.SESSION,
                                            owner=self.space.space_id, source_spans=spans))

    async def wrap_user_prompt(self, question):
        start = monotonic()
        request = ContextRequest(str(self.ordinal), question, session_id=self.space.space_id)
        if self.product_context is None:
            resolved = await resolve_injections(self.engine, self.access, request, self.rules, RECEIPT_BUDGET)
        else:
            resolved = await self.engine.resolve_injections(self.access, request, self.rules, RECEIPT_BUDGET)
        # 原生 Agent 用换行分隔回执。保留 Evidence 的版本、区间和留存限制。
        reserved = tuple(replace(item.evidence, text=item.text.replace(SPAN_SEPARATOR, "\n"))
                         for item in resolved.items)
        wrapped = await super().wrap_user_prompt(question, reserved=reserved,
                                                 reservation_ms=(monotonic() - start) * 1000)
        context = wrapped[len(MEMORY_CONTEXT_OPEN):-len(MEMORY_QUERY_SEPARATOR + question)]
        self.receipt_deliveries.append({
            "available": len(self.rules), "delivered": [item.key for item in resolved.items],
            "missing": [item.key for item in resolved.missing],
            "reserved_chars": sum(len(item.text) + 1 for item in reserved), "context_chars": len(context),
            "context_sha256": sha256(context.encode()).hexdigest(),
        })
        return wrapped


@contextmanager
def receipt_backend(runtime, *args, **configuration):
    """保持原生 runner 的同步 MemoryClient 接口。"""
    backend = ShoppingReceiptMemory(*args, **configuration)
    runtime.run(backend.start())
    try:
        yield SimpleNamespace(add=lambda chunk: runtime.run(backend.add(chunk)),
                              wrap_user_prompt=lambda query: runtime.run(backend.wrap_user_prompt(query)),
                              recall_ms=backend.timings, receipt_deliveries=backend.receipt_deliveries,
                              assembly=backend.configured_assembly,
                              pending_formation=lambda: backend.formation_calls,
                              archive_directory=backend.archive_directory)
    finally:
        runtime.run(backend.close())
