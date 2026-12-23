"""以真实来源引用发布重叠会话窗口，验证角色语境对召回的作用。"""

from best_memory import Layer, MemoryRecord, MemoryRef, Revision, SourceRef
from best_memory.models import identity


async def publish_windows(memory, access, space, history, *, width=6, stride=4):
    """由宿主定义窗口分组，保留每一条原始消息的版本引用。"""
    if width < 1 or not 1 <= stride <= width:
        raise ValueError("Invalid window size")
    for start in range(0, len(history), stride):
        rows = history[start : start + width]
        if not rows:
            break
        refs = tuple(SourceRef(space, "inline", source, "1") for source, *_ in rows)
        items = [await memory.read_evidence(access, ref) for ref in refs]
        if any(item is None for item in items):
            continue
        body = "\n".join(
            f"{item.occurred_at.isoformat() + ' ' if item.occurred_at else ''}"
            f"{item.subject}: {item.text}"
            for item in items
        )
        # 来源引用与原文共同保存，源撤回时整个窗口退出当前召回。
        memory_id = identity("conversation-window", *[ref.source_id for ref in refs])
        record = MemoryRecord(
            MemoryRef(space, memory_id, 1),
            Layer.EPISODE,
            "Conversation window",
            "Conversation participants",
            "Conversation participants",
            items[-1].occurred_at,
            body,
            sources=refs,
        )
        await memory.publish(access, Revision(record, 0, identity("window", memory_id)))
        if start + width >= len(history):
            break
