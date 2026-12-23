"""定位来源变化影响的会话窗口。正文仍由处理器按来源策略读取。"""

from ...models import SourcePositionRange, SourceRef
from ..retrieval.transitions import session_locator


async def affected_windows(store, scope, events, size, *, include_next: bool = False):
    """查找受影响位置，并标记只需更新跨界决定的窗口。"""
    def locate(ref, locator):
        position = session_locator(ref, locator)
        if position is None or position[1] is None:
            return None
        (_, connection, session), ordinal = position
        return (connection, session, ordinal // size), ordinal

    changes = [ref for event in events for ref in (event.object_ref, event.previous_ref)
               if isinstance(ref, SourceRef)]
    positions = await store.source_locators(scope, changes)
    changed = set()
    boundaries = set()
    for ref, loc in positions.items():
        if (position := locate(ref, loc)) is not None:
            key, ordinal = position
            changed.add(key)
            if include_next and ordinal % size == 0:
                connection, session, bucket = key
                boundaries.add((connection, session, bucket - 1))
    boundary_only = boundaries - changed
    windows = {key: [] for key in changed | boundaries}
    if not windows:
        return windows, boundary_only
    space, = scope.read_spaces
    ranges = []
    for key in windows:
        connection, session, bucket = key
        end = (bucket + 1) * size
        start = end - 1 if key in boundary_only else bucket * size
        ranges.append(SourcePositionRange(space, connection, session, start, end + int(include_next)))
    for ref, locator in (await store.sources_at_positions(scope, ranges)).items():
        if (position := locate(ref, locator)) is not None:
            key, ordinal = position
            if key in windows and (key not in boundary_only or ordinal % size == size - 1):
                windows[key].append((ordinal, ref))
            if include_next and ordinal % size == 0:
                connection, session, bucket = key
                previous = (connection, session, bucket - 1)
                if previous in windows:
                    windows[previous].append((ordinal, ref))
    return windows, boundary_only
