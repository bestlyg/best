"""把原生分块形成有序经历，记录可逐次离线复核的摘要和来源链。"""

import json
from pathlib import Path

from best_memory import AccessContext, MemoryRef, Source, SourceRef, SpaceRef, create_memory
from best_memory.models import identity
from best_memory.openai_model import EmptyLengthLimitError, TruncatedTextError
from best_memory.plugins.consolidation import BalancedGrouping, SummaryConfig, TreeConsolidator
from best_memory.ports import Model
from configured_candidate import MeasuredModel
from generation_transport import GENERATION_TRANSPORT
from omni_dialogue import atomic_json, digest
from ts_candidate import TsBestMemoryApp


DETAIL_TREE = "expanded-tree"
TS_TREE = "ts-ordered-tree"
TS_TREE_EXCERPTS = "ts-ordered-tree-with-excerpts"
TS_TREE_PROFILES = (TS_TREE, TS_TREE_EXCERPTS)
TREE_PROFILES = {"ordered-tree": None, "balanced-tree": "balanced.groups", DETAIL_TREE: None,
                 **dict.fromkeys(TS_TREE_PROFILES)}
MEMORY_ROOT = Path(__file__).resolve().parents[1]


def tree_protocol(model, arms, *, group_by_character_budget=False, retry_truncated_text=False):
    """冻结聚合算法、模型和输入输出上限。"""
    protocol = {"grouping": {arm: TREE_PROFILES[arm] for arm in arms if arm in TREE_PROFILES},
            "expand_to_budget": {arm: arm == DETAIL_TREE for arm in arms if arm in TREE_PROFILES},
            "reuse": "case-request-sha256-v1", "generation": f"{model}:ordered-v1", "fanout": 12, "max_input_chars": 180000,
            "max_tokens": 1024, "generation_transport": GENERATION_TRANSPORT,
            "adapter_sha": digest(Path(__file__))}
    if set(arms).intersection(TS_TREE_PROFILES):
        protocol["typescript"] = {
            "preset": "default",
            "text_retry_max_tokens": 2048,
            "bridge_sha": digest(MEMORY_ROOT / "typescript/src/eval-bridge.mts"),
            "consolidator_sha": digest(MEMORY_ROOT / "typescript/src/consolidation.mts"),
            "proxy_sha": digest(MEMORY_ROOT / "benchmarks/ts_candidate.py"),
        }
        if group_by_character_budget:
            protocol["typescript"]["group_by_character_budget"] = True
        if retry_truncated_text:
            protocol["typescript"]["truncated_text_retry_max_tokens"] = 2 * protocol["typescript"]["text_retry_max_tokens"]
    if TS_TREE_EXCERPTS in arms:
        protocol["source_excerpts"] = "summary-lineage-equal-prefix-v1"
    if set(arms) & (TREE_PROFILES.keys() - set(TS_TREE_PROFILES)):
        source = MEMORY_ROOT / "python/src/best_memory/plugins/consolidation.py"
        protocol["consolidator_sha"] = digest(source if source.is_file() else
                                              MEMORY_ROOT / "src/best_memory/plugins/consolidation.py")
    return protocol


class SummaryModel(MeasuredModel):
    """只在两档常规摘要输出均因长度截断时，按原请求再生成一次。"""

    def __init__(self, client, model, settings, profile):
        typescript = settings["typescript"] if profile in TS_TREE_PROFILES else {}
        super().__init__(client, model, max_tokens=settings["max_tokens"],
                         text_retry_max_tokens=typescript.get("text_retry_max_tokens"))
        self.truncated_text_retry_max_tokens = typescript.get("truncated_text_retry_max_tokens")

    async def complete(self, system, prompt):
        try:
            return await super().complete(system, prompt)
        except (TruncatedTextError, EmptyLengthLimitError):
            if self.truncated_text_retry_max_tokens is None:
                raise
        return await self._complete_text(system, prompt, self.truncated_text_retry_max_tokens)


class SummaryJournal(Model):
    """每臂顺序记录实际摘要，同一历史仅复用输入完全相同的生成。"""

    def __init__(self, protocol, case, shared, *, delegate=None, checkpoint=None, saved=None):
        self.delegate = delegate
        self.checkpoint = checkpoint
        self.cursor = 0
        self.binding = identity(case, json.dumps(protocol, sort_keys=True))
        self.entries = [] if saved is None else saved
        self.shared = shared
        self.failure: dict[str, str | int] | None = None
        if checkpoint is not None and not shared and checkpoint.exists():
            data = json.loads(checkpoint.read_bytes())
            if data["binding"] != self.binding:
                raise ValueError("Summary checkpoint differs from run")
            shared.update(data["requests"])

    async def complete(self, system, prompt):
        request = identity(system, prompt)
        self.failure = None
        if self.delegate is None:
            # 回放必须消费每臂自己的完整轨迹，不能用另一臂的响应补齐缺失记录。
            if self.cursor >= len(self.entries):
                raise ValueError("Missing summary generation")
            entry = self.entries[self.cursor]
            if self.shared.setdefault(request, entry) != entry:
                raise ValueError("Shared summary responses differ")
        else:
            if request not in self.shared:
                try:
                    text = await self.delegate.complete(system, prompt)
                    if not isinstance(text, str) or not text.strip():
                        raise ValueError("Empty summary generation")
                except Exception as error:
                    self.failure = {
                        "request_sha256": request,
                        "input_chars": len(system) + len(prompt),
                        "completed_summary_requests": self.cursor,
                        "error_type": type(error).__name__,
                    }
                    status = getattr(error, "status_code", None)
                    if type(status) is int:
                        self.failure["http_status"] = status
                    raise
                self.shared[request] = {"exchange": identity(request, text), "text": text}
                atomic_json(self.checkpoint, {"binding": self.binding, "requests": self.shared})
            entry = self.shared[request]
            self.entries.append(entry)
        text = entry["text"]
        if not isinstance(text, str) or not text.strip() or entry["exchange"] != identity(request, text):
            raise ValueError("Summary request or response differs")
        self.cursor += 1
        return text


def append_source_excerpts(candidates, lineage, chunks, budget):
    """在摘要覆盖的原文之间均分预算，维持交付引用和原始顺序。"""
    remaining = budget - sum(len(f"Memory {i}:\n{text}\n") + 1 for i, (_, text) in enumerate(candidates, 1))
    covered = sum(len(lineage[ref]) for ref, _ in candidates if not ref.startswith("source:"))
    if not covered:
        return candidates
    share = (remaining + 1) // covered - 2
    if share <= 0:
        return candidates

    expanded = []
    for ref, text in candidates:
        if not ref.startswith("source:"):
            for source in lineage[ref]:
                length = min(share, remaining - 2)
                if length <= 0:
                    break
                excerpt = chunks[int(source)][:length]
                if excerpt and excerpt not in text:
                    text += "\n\n" + excerpt
                    remaining -= len(excerpt) + 2
        expanded.append((ref, text))
    return expanded


async def build_tree(case, chunks, protocol, journal, profile):
    """只读官方原文，不接收问题、标准答案、关键点或判分。"""
    cfg = protocol["ordered_tree"]
    group_by_character_budget = cfg.get("typescript", {}).get("group_by_character_budget") is True
    retry_truncated_text = "truncated_text_retry_max_tokens" in cfg.get("typescript", {})
    if cfg != tree_protocol(protocol["model"], protocol["arms"], group_by_character_budget=group_by_character_budget,
                            retry_truncated_text=retry_truncated_text):
        raise ValueError("Unexpected tree protocol")
    space = SpaceRef("evaluation", case)
    spaces = frozenset({space})
    access = AccessContext("evaluation", case, spaces, spaces)
    inputs = [Source(SourceRef(space, "inline", str(i), "1"), {"session": case, "ordinal": i}, "user", None, text)
              for i, text in enumerate(chunks)]
    limit = min(len(inputs), protocol["limit"])
    headers = sum(len(f"Memory {i + 1}:\n\n") + 1 for i in range(limit))
    budget = protocol["budget"] - headers
    if profile in TS_TREE_PROFILES:
        async with TsBestMemoryApp(packages_root=MEMORY_ROOT.parent, preset=cfg["typescript"]["preset"],
                                   model=journal) as app:
            await app.engine.observe(access, space, inputs)
            evidence = await app.engine.compact_frontier(
                access, [source.ref for source in inputs], generation=cfg["generation"], fanout=cfg["fanout"],
                max_input_chars=cfg["max_input_chars"], limit=limit, max_chars=budget,
                group_by_character_budget=group_by_character_budget,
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
    original_refs = [source.ref for source in inputs]
    ordinals = {ref: index for index, ref in enumerate(original_refs)}
    # The reader lists direct sources before parent sources. Reconstruct the original order within each node.
    ordered_sources = [sorted(item.sources, key=lambda ref: ordinals.get(ref, -1)) for item in evidence]
    if [ref for sources in ordered_sources for ref in sources] != original_refs:
        raise ValueError("Summary lineage no longer covers ordered input")
    candidates = [(item.ref.memory_id if isinstance(item.ref, MemoryRef)
                   else f"source:{item.ref.source_id}", item.text) for item in evidence]
    lineage = {identifier: [source.source_id for source in sources]
               for (identifier, _), sources in zip(candidates, ordered_sources, strict=True)}
    if profile == TS_TREE_EXCERPTS:
        candidates = append_source_excerpts(candidates, lineage, chunks, protocol["budget"])
    return candidates, lineage
