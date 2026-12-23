"""存储、来源、调度及官方可选插件组的注册入口。"""

from dataclasses import dataclass
from pathlib import Path

from .runtime import EmptyConfig, IntervalSchedulerConfig, IntervalSchedulerFactory, PluginRegistry
from .sources import InlineSourceProvider
from .storage import InMemoryFileStore, InMemorySemanticStore, LocalMemoryFileStore, SQLiteSemanticStore


@dataclass(frozen=True, slots=True)
class PathConfig:
    """为基于路径的存储插件提供数据库文件位置或正文根目录。"""

    path: str

    def __post_init__(self):
        if not isinstance(self.path, str) or not self.path:
            raise ValueError("Path configuration requires a nonempty path")


def core_registry() -> PluginRegistry:
    """仅登记语义库、正文、来源及通用调度的基础实现。"""
    registry = PluginRegistry()

    registry.add("memory.store", "storage", EmptyConfig, lambda cfg: InMemorySemanticStore())
    registry.add("sqlite.store", "storage", PathConfig, lambda cfg: SQLiteSemanticStore(cfg.path))
    registry.add("memory.files", "files", EmptyConfig, lambda cfg: InMemoryFileStore())
    registry.add("local.files", "files", PathConfig, lambda cfg: LocalMemoryFileStore(Path(cfg.path)))
    registry.add("inline.source", "source", EmptyConfig, lambda cfg: InlineSourceProvider())
    registry.add("interval.scheduler", "scheduler", IntervalSchedulerConfig, IntervalSchedulerFactory)
    return registry


def builtin_registry() -> PluginRegistry:
    """登记官方插件，实例化由宿主选定的绑定决定。"""
    from .plugins.consolidation import BalancedGrouping, SummaryConfig, TreeConsolidator
    from .plugins.dependencies import TypePolicy
    from .plugins.experience.registry import register_experience
    from .plugins.facts.registry import register_facts
    from .plugins.formation.registry import register_formation
    from .plugins.retrieval.registry import register_retrieval
    from .plugins.views.registry import register_views

    registry = core_registry()
    registry.add("balanced.groups", "summary_grouping", EmptyConfig, lambda cfg: BalancedGrouping())
    registry.add("tree.summary", "consolidator", SummaryConfig, TreeConsolidator, ("model",), optional=("grouping",))
    registry.add("types.policy", "dependency_policy", TypePolicy, lambda cfg: cfg)
    register_experience(registry)
    register_facts(registry)
    register_formation(registry)
    register_retrieval(registry)
    register_views(registry)
    return registry
