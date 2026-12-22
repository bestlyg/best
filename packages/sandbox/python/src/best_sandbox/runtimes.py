"""Built-in execution entry points selected by the host, in host configuration order."""

from collections.abc import Sequence
from typing import Literal, TypeAlias

RuntimeKind: TypeAlias = Literal["bash", "python", "js", "ts"]


def _runtime_names(items) -> tuple[RuntimeKind, ...]:
    if not isinstance(items, Sequence) or isinstance(items, (str, bytes)) or not items:
        raise ValueError("Expected a nonempty list of runtimes")
    names = []
    for item in items:
        if not isinstance(item, str) or item not in ("bash", "python", "js", "ts"):
            raise ValueError("Unknown runtime")
        if item in names:
            raise ValueError("Duplicate runtime")
        names.append(item)
    return tuple(names)
