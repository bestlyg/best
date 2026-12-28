"""把原生分块形成有序经历，记录可逐次离线复核的摘要和来源链。"""

import json
from pathlib import Path

from best_memory import AccessContext, MemoryRef, Source, SourceRef, SpaceRef, create_memory
from best_memory.models import identity
from best_memory.plugins.consolidation import BalancedGrouping, SummaryConfig, TreeConsolidator
from best_memory.ports import Model
from omni_dialogue import atomic_json, digest
from ts_candidate import TsBestMemoryApp


DETAIL_TREE = "expanded-tree"
TS_TREE = "ts-ordered-tree"
TREE_PROFILES = {"ordered-tree": None, "balanced-tree": "balanced.groups", DETAIL_TREE: None, TS_TREE: None}
MEMORY_ROOT = Path(__file__).resolve().parents[1]


def tree_protocol(model, arms):
    """冻结聚合算法、模型和输入输出上限。"""
    protocol = {"grouping": {arm: TREE_PROFILES[arm] for arm in arms if arm in TREE_PROFILES},
            "expand_to_budget": {arm: arm == DETAIL_TREE for arm in arms if arm in TREE_PROFILES},
            "reuse": "case-request-sha256-v1", "generation": f"{model}:ordered-v1", "fanout": 12, "max_input_chars": 180000,
            "max_tokens": 1024, "adapter_sha": digest(Path(__file__))}
    if TS_TREE in arms:
        protocol["typescript"] = {
            "preset": "default",
            "text_retry_max_tokens": 2048,
            "bridge_sha": digest(MEMORY_ROOT / "typescript/src/eval-bridge.mts"),
            "consolidator_sha": digest(MEMORY_ROOT / "typescript/src/consolidation.mts"),
            "proxy_sha": digest(MEMORY_ROOT / "benchmarks/ts_candidate.py"),
        }
    if set(arms) & (TREE_PROFILES.keys() - {TS_TREE}):
        source = MEMORY_ROOT / "python/src/best_memory/plugins/consolidation.py"
        protocol["consolidator_sha"] = digest(source if source.is_file() else
                                              MEMORY_ROOT / "src/best_memory/plugins/consolidation.py")
    return protocol


class SummaryJournal(Model):
    """每臂顺序记录实际摘要，同一历史仅复用输入完全相同的生成。"""

    def __init__(self, protocol, case, shared, *, delegate=None, checkpoint=None, saved=None):
        self.delegate = delegate
        self.checkpoint = checkpoint
        self.cursor = 0
        self.binding = identity(case, json.dumps(protocol, sort_keys=True))
        self.entries = [] if saved is None else saved
        self.shared = shared
        if checkpoint is not None and not shared and checkpoint.exists():
            data = json.loads(checkpoint.read_bytes())
            if data["binding"] != self.binding:
                raise ValueError("Summary checkpoint differs from run")
            shared.update(data["requests"])

    async def complete(self, system, prompt):
        request = identity(system, prompt)
        if self.delegate is None:
            # 回放必须消费每臂自己的完整轨迹，不能用另一臂的响应补齐缺失记录。
            if self.cursor >= len(self.entries):
                raise ValueError("Missing summary generation")
            entry = self.entries[self.cursor]
            if self.shared.setdefault(request, entry) != entry:
                raise ValueError("Shared summary responses differ")
        else:
            if request not in self.shared:
                text = await self.delegate.complete(system, prompt)
                if not isinstance(text, str) or not text.strip():
                    raise ValueError("Empty summary generation")
                self.shared[request] = {"exchange": identity(request, text), "text": text}
                atomic_json(self.checkpoint, {"binding": self.binding, "requests": self.shared})
            entry = self.shared[request]
            self.entries.append(entry)
        text = entry["text"]
        if not isinstance(text, str) or not text.strip() or entry["exchange"] != identity(request, text):
            raise ValueError("Summary request or response differs")
        self.cursor += 1
        return text


async def build_tree(case, chunks, protocol, journal, profile):
    """只读官方原文，不接收问题、标准答案、关键点或判分。"""
    cfg = protocol["ordered_tree"]
    if cfg != tree_protocol(protocol["model"], protocol["arms"]):
        raise ValueError("Unexpected tree protocol")
    space = SpaceRef("evaluation", case)
    spaces = frozenset({space})
    access = AccessContext("evaluation", case, spaces, spaces)
    inputs = [Source(SourceRef(space, "inline", str(i), "1"), {"session": case, "ordinal": i}, "user", None, text)
              for i, text in enumerate(chunks)]
    limit = min(len(inputs), protocol["limit"])
    headers = sum(len(f"Memory {i + 1}:\n\n") + 1 for i in range(limit))
    budget = protocol["budget"] - headers
    if profile == TS_TREE:
        async with TsBestMemoryApp(packages_root=MEMORY_ROOT.parent, preset=cfg["typescript"]["preset"],
                                   model=journal) as app:
            await app.engine.observe(access, space, inputs)
            evidence = await app.engine.compact_frontier(
                access, [source.ref for source in inputs], generation=cfg["generation"], fanout=cfg["fanout"],
                max_input_chars=cfg["max_input_chars"], limit=limit, max_chars=budget,
            )
    else:
        tree = TreeConsolidator(
            SummaryConfig(cfg["generation"], cfg["fanout"], cfg["max_input_chars"],
                          expand_to_budget=cfg["expand_to_budget"][profile]),
            journal, grouping=BalancedGrouping() if cfg["grouping"][profile] == "balanced.groups" else None,
        )
        async with create_memory(formation=True) as engine:
            receipts = await engine.observe(access, space, inputs)
            refs = [receipt.ref for receipt in receipts if isinstance(receipt.ref, MemoryRef)]
            if len(refs) != len(inputs):
                raise ValueError("Incomplete episode formation")
            nodes = await tree.compact(engine, access, refs, limit=limit, budget=budget)
            evidence = [await engine.read_evidence(access, ref) for ref in nodes]
    if (journal.cursor != len(journal.entries) or len(evidence) > limit
            or sum(len(item.text) for item in evidence) > budget):
        raise ValueError("Summary generations or delivery budget differ")
    if [ref for item in evidence for ref in item.sources] != [source.ref for source in inputs]:
        raise ValueError("Summary lineage no longer covers ordered input")
    candidates = [(item.ref.memory_id if isinstance(item.ref, MemoryRef)
                   else f"source:{item.ref.source_id}", item.text) for item in evidence]
    lineage = {identifier: [source.source_id for source in item.sources]
               for (identifier, _), item in zip(candidates, evidence, strict=True)}
    return candidates, lineage
