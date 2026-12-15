"""Built-in execution entry points selected by the host, in host configuration order."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class BashRuntime:
    """Select non-interactive Bash without profile or rc files."""

    kind: Literal["bash"] = field(default="bash", init=False)


@dataclass(frozen=True)
class PythonRuntime:
    """Select a fresh, isolated Python 3 interpreter."""

    kind: Literal["python"] = field(default="python", init=False)


@dataclass(frozen=True)
class NodeRuntime:
    """Select Node.js ES modules. Use 'ts' for type stripping or 'js' for plain JavaScript."""

    kind: Literal["js", "ts"] = "ts"

    def __post_init__(self):
        if self.kind not in ("js", "ts"):
            raise ValueError("Unknown Node runtime")


def _runtime_names(items, *, names_only=False):
    if not isinstance(items, Sequence) or isinstance(items, (str, bytes)) or not items:
        raise ValueError("Expected a nonempty list of runtimes")
    names = []
    for item in items:
        if not names_only and isinstance(
            item, (BashRuntime, PythonRuntime, NodeRuntime)
        ):
            item = item.kind
        if not isinstance(item, str) or item not in ("bash", "python", "js", "ts"):
            raise ValueError("Unknown runtime")
        if item in names:
            raise ValueError("Duplicate runtime")
        names.append(item)
    return tuple(names)
