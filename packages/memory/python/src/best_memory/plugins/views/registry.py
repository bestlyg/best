"""可选视图插件的配置对象和注册入口。"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from ...config.schema import EngineConfig
from ...models import SpaceRef
from ...runtime import EmptyConfig, PluginBinding, PluginRegistry
from .index import MarkdownIndexRenderer, SummaryIndexConfig, SummaryIndexRenderer
from .local_directory import LocalDirectoryProvider
from .merge import RecursiveUnion, SourceQualifiedName
from .planning import ViewStrategy
from .service import ViewService
from .sql_directory import SQLDirectoryProvider


@dataclass(frozen=True, slots=True)
class LocalDirectoryConfig:
    """将各空间映射到宿主目录，并设置单文件可读字节上限。"""

    roots: tuple[Mapping[str, str], ...]
    max_bytes: int = 1024 * 1024


def register_views(registry):
    """登记可选视图服务和各目录组件。"""
    registry.add(
        "sql.directory",
        "directory",
        EmptyConfig,
        lambda cfg, store: SQLDirectoryProvider(store),
        ("store",),
    )
    registry.add(
        "local.directory",
        "directory",
        LocalDirectoryConfig,
        lambda cfg: LocalDirectoryProvider(
            {SpaceRef(row["tenant_id"], row["space_id"]): Path(row["path"]) for row in cfg.roots},
            max_bytes=cfg.max_bytes,
        ),
    )
    registry.add("recursive.union", "merge", EmptyConfig, lambda cfg: RecursiveUnion())
    registry.add("source.qualified", "conflicts", EmptyConfig, lambda cfg: SourceQualifiedName())
    registry.add("summary.index", "renderer", SummaryIndexConfig, SummaryIndexRenderer, ("model",))
    registry.add("markdown.index", "renderer", EmptyConfig, lambda cfg: MarkdownIndexRenderer())
    registry.add(
        "view.service", "view", EmptyConfig,
        lambda cfg, **deps: ViewService(**deps), ("strategy", "providers"),
        optional=("merge", "conflicts", "renderer"), many=("providers",),
    )


def bind_views(registry: PluginRegistry, config: EngineConfig, views: Mapping[str, ViewStrategy | ViewService]) -> EngineConfig:
    """直接注入的策略默认投影本实例的语义库。完整服务可以自带其他目录和渲染器。"""
    bindings = list(config.bindings)
    selected = dict(config.views)
    for name, view in views.items():
        if not isinstance(name, str) or not name:
            raise ValueError("Invalid view name")
        key = f"host.view.{name}"
        if isinstance(view, ViewService):
            registry.add(key, "view", EmptyConfig, lambda cfg, value=view: value)
            bindings.append(PluginBinding(key, key))
        elif isinstance(view, ViewStrategy):
            registry.add(key, "view", EmptyConfig,
                         lambda cfg, store, value=view: ViewService(value, (SQLDirectoryProvider(store),)), ("store",))
            bindings.append(PluginBinding(key, key, dependencies={"store": config.storage}))
        else:
            raise TypeError("Expected ViewStrategy or ViewService")
        selected[name] = key
    return replace(config, bindings=tuple(bindings), views=selected)
