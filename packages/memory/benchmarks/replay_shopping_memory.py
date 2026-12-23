"""从官方交互日志恢复操作和记忆，核对实际交付，不重新采样或读取目标商品。"""

import asyncio
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace

from memoryarena_backend import MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR
from official_memoryarena_math import native_long_context_client
from official_memoryarena_search import ARMS, memory_backend
from onnx_embedding import LocalE5
from shopping_opening import fingerprint, opening_inputs
from shopping_receipts import RECEIPT_ARM, receipt_backend


class ShoppingReplay:
    """每次重放只允许读取这一组、本臂、当前步骤之前的记忆。"""

    def __init__(self, upstream, embedding_dir, protocol):
        import run_shopping
        from agent import webshop

        self.runner = run_shopping
        self.agent = SimpleNamespace()
        self.webshop = webshop
        self.protocol = protocol
        self.reference = native_long_context_client(upstream, logical_timestamps=True)
        self.embedding = LocalE5(embedding_dir, cache_queries=False)
        self.verified = 0
        self.opening_actions = 0
        self.compression = []

    @contextmanager
    def arm(self, name, item_id):
        p = self.protocol
        self.embedding.cache.clear()
        # 仅在离线核验时对同一条历史额外关闭过滤器。两侧在线轨迹会分叉，不能直接相减。
        compare = name == ARMS[1] and p["transition_fields"] is not None
        with asyncio.Runner() as runtime:
            if name == RECEIPT_ARM:
                with receipt_backend(runtime, f"shopping-{item_id}", self.embedding,
                                     p["memory_budget"], p["memory_limit"]) as memory:
                    yield memory, None
                return
            args = (name, f"shopping-{item_id}", runtime, self.embedding, self.reference,
                    p["memory_budget"], p["memory_limit"])
            clock = p["logical_timestamps"]
            with (memory_backend(*args, profile=p["memory_profile"], transition_fields=p["transition_fields"],
                                 logical_timestamps=clock) as memory,
                  memory_backend(*args, logical_timestamps=clock) if compare else nullcontext() as full):
                yield memory, full

    def verify_step(self, memories, interaction, episode, number):
        """先用此前的记忆复现请求，再按原生动作和环境观察还原本步新增材料。"""
        memory, full = memories
        trace = interaction["experiences"][0]
        turns = trace["turns"][1:]
        conversation = trace["conversation"]
        prompt = turns[0]["input_messages"][-1]["content"]
        _, separator, question = prompt.rpartition(MEMORY_QUERY_SEPARATOR)
        if not separator or not prompt.startswith(MEMORY_CONTEXT_OPEN) or memory.wrap_user_prompt(question) != prompt:
            raise ValueError("Native shopping memory differs from replay")
        if full is not None and number > 1:
            plain = full.wrap_user_prompt(question)
            envelope = len(MEMORY_CONTEXT_OPEN) + len(MEMORY_QUERY_SEPARATOR) + len(question)
            self.compression.append((len(plain) - envelope, len(prompt) - envelope))
        inputs = opening_inputs(self.runner, turns) if number == 1 else []
        exchanges = []
        records = []
        for i, turn in enumerate(turns, 1):
            messages, response = turn["input_messages"], turn["output_message"]
            offset = turn["assistant_message_index"]
            if (messages != conversation[:offset] or response != conversation[offset]
                    or response["role"] != "assistant" or conversation[offset+1]["role"] != "user"):
                raise ValueError("Inconsistent native shopping conversation")
            if number == 1:
                p = self.protocol
                request = [p["model"], p["temperature"], p["agent_budget"], self.webshop.DEFAULT_SYSTEM_PROMPT, inputs[i - 1]]
                exchanges.append(fingerprint([request, response]))
            action = self.webshop.WebShopAgent._normalize_action(self.agent, response["content"])
            records.append({"turn_idx": i, "prompt_source": question if i == 1 else messages[-1]["content"],
                            "action": action, "observation": {"state": conversation[offset+1]["content"]},
                            "done": i == len(turns) and episode["done"]})
        if number == 1:
            if exchanges != episode["exchanges"]:
                raise ValueError("Shopping opening requests or responses differ")
            self.opening_actions += len(exchanges)
        entries = self.runner.build_memory_entries(self.agent, "", records)
        if episode["memory_sha"] != fingerprint(entries):
            raise ValueError("Native shopping memory entries differ")
        for entry in entries:
            memory.add(entry)
            if full is not None:
                full.add(entry)
        self.verified += 1
