"""配置对象描述绑定结构与宿主范围。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..models import SourceConnection
from ..runtime import PluginBinding, ProcessingSchedule


@dataclass(frozen=True, slots=True)
class EngineConfig:
    """描述一次装配所需的插件绑定，以及引擎各端口、来源连接、视图和调度配置。"""

    bindings: tuple[PluginBinding, ...]
    storage: str
    connections: tuple[SourceConnection, ...]
    providers: tuple[str, ...]
    processors: tuple[str, ...] = ()
    eager_processors: tuple[str, ...] = ()
    recall: str | None = None
    eligibility: str | None = None
    dependency_policy: str | None = None
    files: str | None = None
    access: str | None = None
    views: Mapping[str, str] = field(default_factory=dict)
    schedules: tuple[ProcessingSchedule, ...] = ()
    scheduler: str | None = None
    observers: tuple[str, ...] = ()
