"""基于宿主声明的会话顺序处理连续操作中的重复状态。"""

from collections.abc import Mapping
from dataclasses import dataclass
import re

from ...models import JSON, Ref, Source, SourceRef, TextChunk, TextSpan
from ...ports import PassageFilter, SemanticStore


def session_locator(ref: SourceRef, locator: Mapping[str, JSON]) -> tuple[tuple, int | None] | None:
    """区分会话未知与已知会话内的顺序缺失，不能让其他证据跨过顺序不明的消息。"""
    session = locator.get("session")
    if type(session) not in (str, int) or (isinstance(session, str) and not session.strip()):
        return None
    ordinal = locator.get("ordinal")
    return (ref.space, ref.connection_id, session), ordinal if type(ordinal) is int else None


def source_position(row: Source | None) -> tuple | None:
    """只向窗口和相邻关系计算提供有效整数位置。"""
    if row is None or row.withdrawn:
        return None
    locator = session_locator(row.ref, row.locator)
    if locator is None or locator[1] is None:
        return None
    return (*locator[0], locator[1])


def request_ids(locator: Mapping[str, JSON]) -> tuple[str, ...]:
    """请求声明一次调用或一批不同的调用。冲突、缺失或重复标识不能用来建立关联。"""
    if locator.get("pair_role") != "request":
        return ()
    if "pair_ids" not in locator:
        key = locator.get("pair_id")
        return (key,) if isinstance(key, str) and key.strip() else ()
    keys = locator["pair_ids"]
    if "pair_id" in locator or not isinstance(keys, list) or len(keys) < 2:
        return ()
    valid = tuple(key for key in keys if isinstance(key, str) and key.strip())
    return valid if len(set(valid)) == len(keys) else ()


def request_reference(ref: SourceRef, locator: Mapping[str, JSON]) -> SourceRef | None:
    """响应只可显式引用同空间、同连接的一条精确请求版本。"""
    link = locator.get("request_ref")
    if not isinstance(link, Mapping) or link.keys() != {"source_id", "source_version"}:
        return None
    source_id, version = link["source_id"], link["source_version"]
    if not isinstance(source_id, str) or not source_id or not isinstance(version, str) or not version:
        return None
    return SourceRef(ref.space, ref.connection_id, source_id, version)


@dataclass(frozen=True, slots=True)
class TransitionFields:
    """一次操作中四个字段的行首前缀。字段值可以跨行，分隔符由宿主指定。"""

    input_heading: str
    action_heading: str
    output_heading: str
    status_heading: str

    def __post_init__(self):
        headings = (self.input_heading, self.action_heading, self.output_heading, self.status_heading)
        if any(not isinstance(h, str) or not h.strip() or "\n" in h or "\r" in h for h in headings):
            raise ValueError("Transition headings must be nonblank single-line strings")
        if any(h.startswith(other) for i, h in enumerate(headings) for j, other in enumerate(headings) if i != j):
            raise ValueError("Transition headings must be unambiguous")


class TransitionOverlapFilter(PassageFilter):
    """只有下一步完整复述了上一步输出时才省略前一份，保留调用、状态和后续输入。"""

    def __init__(self, config: TransitionFields, store: SemanticStore):
        self.store = store
        self.headings = (config.input_heading, config.action_heading, config.output_heading, config.status_heading)
        self.fields = re.compile("^(?:" + "|".join(map(re.escape, self.headings)) + ")", re.MULTILINE)

    async def select(
        self, query: str, passages: Mapping[Ref, tuple[TextChunk, ...]],
    ) -> Mapping[Ref, tuple[TextSpan, ...]] | None:
        positions: dict[tuple, list[SourceRef]] = {}
        for ref in passages:
            if isinstance(ref, SourceRef) and (pos := source_position(await self.store.source(ref))) is not None:
                positions.setdefault(pos, []).append(ref)
        # 不跨过未交付的原文。位置冲突或正文里出现同名字段时，无法唯一确认操作边界。
        steps = {}
        for pos, refs in positions.items():
            if len(refs) != 1:
                continue
            ref = refs[0]
            parts = passages[ref]
            if len(parts) != 1 or parts[0].start_char:
                continue
            text = parts[0].text
            matches = tuple(self.fields.finditer(text))
            if tuple(m.group() for m in matches) != self.headings:
                continue
            initial, action, result, status = matches
            steps[pos] = (ref, text[initial.end():action.start()], text[result.end():status.start()],
                          result.start(), status.start())
        cuts: dict[Ref, tuple[TextSpan, ...]] = {}
        for pos, (ref, _, output, start, end) in steps.items():
            following = steps.get((*pos[:-1], pos[-1] + 1))
            if following and output.strip() and output == following[1]:
                cuts[ref] = (TextSpan(0, start), TextSpan(end, passages[ref][0].end_char))
        if not cuts:
            return None
        return {
            ref: cuts[ref] if ref in cuts else tuple(TextSpan(p.start_char, p.end_char) for p in parts)
            for ref, parts in passages.items()
        }
