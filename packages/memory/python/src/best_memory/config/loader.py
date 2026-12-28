"""配置合并与 SDK 运行时装配。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import AsyncExitStack, nullcontext
from dataclasses import replace
import logging
import os
from pathlib import Path
import tomllib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..plugins.consolidation import SummaryConfig
    from ..plugins.injection import ContextRequest, ResolvedContext
    from ..plugins.facts.profile import ProfileConfig
    from ..plugins.retrieval.chunking import PassageMeter
    from ..plugins.retrieval.paired_utility import PairedUtility
    from ..plugins.views.planning import ViewStrategy
    from ..plugins.views.service import ViewService
    from ..recall_session import RecallTrace

from .schema import EngineConfig
from .sources import environment_config, merge_config, merge_engine_config
from .layer_graph import LayerContractReport, validate_layer_contracts
from ..engine import MemoryEngine
from ..events import EventBus, EventObserver, Notification
from ..models import AccessContext, ReadScope, Ref, SourceConnection, SourcePolicy, SpaceRef
from ..plugin_registry import builtin_registry
from ..ports import (
    AccessResolver, DependencyPolicy, EligibilityPolicy, EmbeddingModel, MemoryFileStore, Model, PairScorer, Ranker,
    RecallStrategy, SemanticStore, SourceProvider, SpaceProcessor,
)
from ..presets.catalog import Preset, describe_config, preset_chain, preset_settings
from ..presets.builtin import ADVANCED_COVERAGE_EXEMPT_LAYERS
from ..runtime import (
    EmptyConfig,
    IntervalSchedulerFactory,
    PluginBinding,
    PluginRegistry,
    PluginRuntime,
    ProcessingSchedule,
    SchedulerFactory,
)


logger = logging.getLogger(__name__)


class BestMemory:
    """按默认值、TOML、环境变量和显式配置的优先顺序装配一个记忆服务实例。"""

    def __init__(
        self,
        config: EngineConfig | Mapping | None = None,
        registry: PluginRegistry | None = None,
        *,
        files: MemoryFileStore | None = None,
        preset: str | None = None,
        presets: Sequence[Preset] = (),
        plugins: Sequence[Callable[[PluginRegistry], None]] = (),
        views: Mapping[str, ViewStrategy | ViewService] | None = None,
        injections: Mapping[str, Sequence[InjectionRule] | Callable] | None = None,
        embedding: EmbeddingModel | None = None,
        model: Model | None = None,
        reranker: Ranker | None = None,
        scorer: PairScorer | None = None,
        summary_model: Model | None = None,
        passage_meter: PassageMeter | None = None,
        storage_root: str | Path | None = None,
        advanced_options: Mapping | None = None,
        schedules: Sequence[ProcessingSchedule] | None = None,
        config_file: str | Path | None = None,
        environ: Mapping[str, str] | None = None,
        authorize: Callable[[SpaceRef], Awaitable[AccessContext]] | None = None,
        events: EventBus | None = None,
        external_layers: Sequence[str] = (),
        strict_layer_contracts: bool = False,
    ) -> None:
        from ..plugins.retrieval.chunking import PassageMeter

        # 复用宿主登记表时，每个实例的模型和视图绑定都应相互隔离。
        local = builtin_registry() if registry is None else PluginRegistry()
        if registry is not None:
            local.plugins.update(registry.plugins)
        for register in plugins:
            register(local)
        for name, port, value, expected in (
            ("embedding", "embedding", embedding, EmbeddingModel), ("model", "model", model, Model),
            ("ranker", "ranker", reranker, Ranker), ("summary_model", "model", summary_model, Model),
            ("scorer", "scorer", scorer, PairScorer),
            ("passage_meter", "passage_meter", passage_meter, PassageMeter),
        ):
            if value is not None:
                if not isinstance(value, expected):
                    raise TypeError(f"Expected {expected.__name__} for {name}")
                local.add(f"host.{name}", port, EmptyConfig, lambda cfg, value=value: value)
        if "host.scorer" not in local.plugins:
            inferred_scorer = getattr(reranker, "scorer", None)
            if isinstance(inferred_scorer, PairScorer):
                local.add("host.scorer", "scorer", EmptyConfig, lambda cfg, value=inferred_scorer: value)
        hosts = local.plugins.keys()
        self.config, self._chain, self._base = _resolve(
            config, config_file, environ, preset, presets, storage_root, hosts, advanced_options,
        )
        if files is not None:
            if not isinstance(files, MemoryFileStore):
                raise TypeError("Expected MemoryFileStore for files")
            local.add("host.files", "files", EmptyConfig, lambda _: files)
            name = self.config.files or "files"
            bindings = {b.name: b for b in self.config.bindings}
            if not self.config.files and name in bindings:
                raise ValueError("File store binding name already used")
            bindings[name] = PluginBinding(name, "host.files")
            for key, binding in bindings.items():
                if binding.plugin_id in ("lexical.bm25", "speaker.bm25"):
                    bindings[key] = replace(binding, dependencies={**binding.dependencies, "files": name})
            self.config = replace(self.config, bindings=tuple(bindings.values()), files=name)
        if schedules is not None:
            self.config = replace(self.config, schedules=tuple(schedules))
        if len({(s.space, s.processor) for s in self.config.schedules}) != len(self.config.schedules):
            raise ValueError("Duplicate processor schedule for the same space")
        if views:
            from ..plugins.views.registry import bind_views
            self.config = bind_views(local, self.config, views)
        for binding in self.config.bindings:
            if binding.plugin_id in ("host.model", "host.embedding") and binding.plugin_id not in hosts:
                raise TypeError(f"Missing required preset dependency: {binding.plugin_id}")
        self.runtime = PluginRuntime(local, self.config.bindings)
        self.scheduler = None
        if storage_root is not None:
            Path(storage_root).mkdir(parents=True, exist_ok=True, mode=0o700)
        self.authorize = authorize
        self.events = events
        self._injections = dict(injections or {})
        self.external_layers = tuple(external_layers)
        self.strict_layer_contracts = strict_layer_contracts
        self._layer_contracts: LayerContractReport | None = None
        self.stack = AsyncExitStack()
        self.engine: MemoryEngine | None = None

    @classmethod
    def recommended(cls, embedding: EmbeddingModel, *, storage_root: str | Path | None = None) -> "BestMemory":
        """以外部提供的向量模型构造固定配置，不从环境或文件隐式扩展插件。"""
        return cls(preset="recommended", embedding=embedding, storage_root=storage_root, environ={})

    def describe(self) -> dict:
        """查询预设版本及最终生效配置的脱敏摘要。"""
        info = describe_config(self._chain, self._base, self.config)
        model = self.runtime.instances.get("model")
        if model is not None:
            info["model_adapter"] = f"{type(model).__module__}.{type(model).__qualname__}"
            if isinstance(getattr(model, "model", None), str):
                info["model"] = model.model
        return info

    @classmethod
    def advanced(
        cls, embedding: EmbeddingModel | None = None, model: Model | None = None, *, reranker: Ranker | None = None,
        profile_updates: bool = False, execution_lessons: bool = False, execution_examples: int = 0,
        profile_source_anchors: int = 0, profile: ProfileConfig | None = None, profile_parallelism: int = 1,
        passage_meter: PassageMeter | None = None, storage_root: str | Path | None = None,
        coverage_exempt_layers: tuple[str, ...] = ADVANCED_COVERAGE_EXEMPT_LAYERS,
        paired_utility: PairedUtility | None = None,
        summary: SummaryConfig | None = None, summary_model: Model | None = None,
    ) -> "BestMemory":
        """默认本地形成和召回，可单独注入后台摘要模型，或成对注入模型以启用画像和向量。"""
        return cls(preset="advanced", embedding=embedding, model=model, reranker=reranker,
                   summary_model=summary_model, passage_meter=passage_meter, storage_root=storage_root,
                   environ={}, advanced_options={
                       "profile_updates": profile_updates, "execution_lessons": execution_lessons,
                       "execution_examples": execution_examples, "profile_source_anchors": profile_source_anchors,
                       "profile": profile, "profile_parallelism": profile_parallelism,
                       "coverage_exempt_layers": coverage_exempt_layers, "paired_utility": paired_utility,
                       "summary": summary,
                   })

    async def __aenter__(self):
        try:
            plugins = await self.stack.enter_async_context(self.runtime)
            cfg = self.config
            self.engine = MemoryEngine(
                plugins.get(cfg.storage, SemanticStore),
                connections=cfg.connections,
                providers=[plugins.get(n, SourceProvider) for n in cfg.providers],
                files=plugins.get(cfg.files, MemoryFileStore) if cfg.files else None,
                recall_strategy=plugins.get(cfg.recall, RecallStrategy) if cfg.recall else None,
                eligibility=plugins.get(cfg.eligibility, EligibilityPolicy) if cfg.eligibility else None,
                processors={n: plugins.get(n, SpaceProcessor) for n in cfg.processors},
                eager_processors=cfg.eager_processors,
                dependency_policy=plugins.get(cfg.dependency_policy, DependencyPolicy) if cfg.dependency_policy else None,
                events=self.events,
            )
            if cfg.access:
                plugins.get(cfg.access, AccessResolver)
            if cfg.views:
                from ..plugins.views.service import ViewService
                for binding in cfg.views.values():
                    plugins.get(binding, ViewService)
            if any(schedule.processor not in self.engine.processors for schedule in cfg.schedules):
                raise ValueError("Unknown scheduled processor")
            if cfg.schedules and self.authorize is None:
                raise ValueError("Background processing requires host authorization")
            self._layer_contracts = validate_layer_contracts(
                self.runtime,
                cfg,
                external_layers=self.external_layers,
                strict=self.strict_layer_contracts,
            )
            if not self._layer_contracts.ok:
                logger.warning("Memory layer contract mismatch: %s", self._layer_contracts.summary())
            for name in cfg.observers:
                observer = plugins.get(name, EventObserver)
                for event in observer.event_names:
                    self.stack.callback(self.engine.events.subscribe(event, observer.observe))
            factory = (
                plugins.get(cfg.scheduler, SchedulerFactory)
                if cfg.scheduler
                else IntervalSchedulerFactory()
            )
            await self.engine.start(notify_ready=False)
            self.stack.push_async_callback(self.engine.close)
            if cfg.schedules:
                self.scheduler = factory.create(self.engine, cfg.schedules, self.authorize)
                await self.scheduler.start()
                self.stack.push_async_callback(self.scheduler.close)
            await self.engine.events.emit(Notification("runtime.ready"))
            return self
        except BaseException:
            await self.stack.aclose()
            raise

    async def __aexit__(self, *exc):
        await self.stack.aclose()
        self.engine = None
        self.scheduler = None
        self._layer_contracts = None

    def layer_contracts(self) -> LayerContractReport:
        """返回当前运行实例的记忆层数据契约（消费/产出关系、缺失上游与拓扑顺序）。"""
        if self._layer_contracts is None:
            raise RuntimeError("Configured runtime is closed")
        return self._layer_contracts

    async def resolve_access(self, request: object) -> ReadScope:
        if not self.config.access:
            raise ValueError("No configured access resolver")
        return await self.runtime.get(self.config.access, AccessResolver).resolve(request)

    async def open_view(
        self, name: str, access: ReadScope, request: object, *, allowed_refs: frozenset[Ref] | None = None,
    ):
        """将可选的精确版本集合绑定到本次视图，目录和规则共享同一限制。"""
        if self.engine is None:
            raise RuntimeError("Configured runtime is closed")
        from ..plugins.views.service import ViewService
        service = self.runtime.get(self.config.views[name], ViewService)
        return await service.open(self.engine, access, request, allowed_refs=allowed_refs)

    async def resolve_context(
        self,
        access: ReadScope,
        request: ContextRequest,
        budget: int,
        *,
        rules: Sequence[InjectionRule] | None = None,
        profile: str | None = None,
        view: str | None = None,
        allowed_refs: frozenset[Ref] | None = None,
        trace: RecallTrace | None = None,
    ) -> ResolvedContext:
        """按独立注入规则（或具名规则集）解析上下文，可选叠加具名视图做目录范围限制。"""
        import inspect
        from ..plugins.injection import resolve_context

        if self.engine is None:
            raise RuntimeError("Configured runtime is closed")
        scoped = access.narrow(access.read_spaces)
        if rules is None:
            key = profile or view or "default"
            if key not in self._injections:
                raise KeyError(f"Unknown injection rule set: {key}")
            provider = self._injections[key]
            resolved = provider(request, scoped) if callable(provider) else provider
            rules = await resolved if inspect.isawaitable(resolved) else resolved
        opened_view = None
        if view is not None:
            with trace.measure("context.view") if trace is not None else nullcontext():
                opened_view = await self.open_view(view, scoped, request, allowed_refs=allowed_refs)
        return await resolve_context(
            self.engine, scoped, request, rules, budget,
            view=opened_view, allowed_refs=allowed_refs, trace=trace,
        )


def assemble(
    config: EngineConfig | Mapping | None = None, registry: PluginRegistry | None = None, **options
):
    return BestMemory(config, registry, **options)


def config_from_mapping(raw: Mapping) -> EngineConfig:
    """只解析通用配置，插件专属参数由其注册模型校验。"""
    values = dict(raw)
    values["bindings"] = tuple(PluginBinding(**binding) for binding in values["bindings"])
    values["connections"] = tuple(
        SourceConnection(**{**connection, "policy": SourcePolicy(**connection.get("policy", {}))})
        for connection in values["connections"]
    )
    values["schedules"] = tuple(
        ProcessingSchedule(**{**schedule, "space": SpaceRef(**schedule["space"])})
        for schedule in values.get("schedules", ())
    )
    for name in ("providers", "processors", "eager_processors", "observers"):
        if name in values:
            items = values[name]
            if not isinstance(items, (list, tuple)) or not all(
                isinstance(item, str) for item in items
            ):
                raise ValueError(f"{name} must be a sequence of binding names")
            values[name] = tuple(items)
    views = values.get("views", {})
    if not isinstance(views, Mapping) or not all(
        isinstance(name, str) and isinstance(binding, str)
        for name, binding in views.items()
    ):
        raise ValueError("Views must map names to service bindings")
    return EngineConfig(**values)


def load_config(path) -> EngineConfig:
    return resolve_config(config_file=path, environ={})


def resolve_config(
    config: EngineConfig | Mapping | None = None,
    *,
    config_file: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
    preset: str | None = None,
    presets: Sequence[Preset] = (),
    storage_root: str | Path | None = None,
    host_ranker: bool = False,
    host_scorer: bool = False,
) -> EngineConfig:
    """解析在线装配供部署预检，实际依赖由运行时登记。"""
    hosts = {"host.model", "host.embedding"}
    if host_ranker:
        hosts.add("host.ranker")
    if host_scorer:
        hosts.add("host.scorer")
    return _resolve(config, config_file, environ, preset, presets, storage_root, hosts, None)[0]


def _resolve(config, config_file, environ, preset, presets, storage_root, hosts, advanced_options):
    """先选择唯一预设，再按文件、环境和构造参数逐层覆盖。"""
    env = os.environ if environ is None else environ
    path = config_file if config_file is not None else env.get("BEST_MEMORY_CONFIG_FILE")
    file_values = {}
    if path is not None:
        with open(path, "rb") as stream:
            file_values = tomllib.load(stream)
    env_values = environment_config(env)
    typed = isinstance(config, EngineConfig)
    explicit = {} if typed else dict(config or {})
    name = file_values.pop("preset", "default")
    name = env_values.pop("preset", name)
    name = explicit.pop("preset", name)
    if typed and (preset is not None or storage_root is not None):
        raise ValueError("Use a mapping to override a preset or storage root")
    if preset is not None:
        name = preset
    chain = preset_chain("default" if typed else name, presets)
    online = {"host.model", "host.embedding"}.intersection(hosts)
    advanced = chain[0].name == "advanced"
    if not advanced and advanced_options:
        raise ValueError("Advanced options require an advanced preset")
    options = dict(advanced_options or {})
    options.update(host_passage_meter="host.passage_meter" in hosts, host_summary_model="host.summary_model" in hosts)
    base = preset_settings(chain, storage_root=storage_root, offline=not online,
                           host_ranker="host.ranker" in hosts, options=options,
                           host_scorer="host.scorer" in hosts)
    raw = merge_engine_config(merge_engine_config(base, file_values), env_values)
    if typed:
        # 类型化配置选定组件集合，已选组件仍可从环境或文件补齐插件选项。
        binding_rows = {b["name"]: b for b in raw["bindings"]}
        bindings = []
        for binding in config.bindings:
            row = binding_rows.get(binding.name, {})
            if row.get("plugin_id", binding.plugin_id) != binding.plugin_id:
                row = {}
            bindings.append(
                replace(
                    binding,
                    options=merge_config(row.get("options", {}), binding.options),
                    dependencies=merge_config(row.get("dependencies", {}), binding.dependencies),
                )
            )
        connection_rows = {c["connection_id"]: c for c in raw["connections"]}
        connections = []
        for connection in config.connections:
            row = connection_rows.get(connection.connection_id, {})
            options = (
                row.get("config", {})
                if row.get("provider_id", connection.provider_id) == connection.provider_id
                else {}
            )
            connections.append(replace(connection, config=merge_config(options, connection.config)))
        return replace(config, bindings=tuple(bindings), connections=tuple(connections)), (), base
    return config_from_mapping(merge_engine_config(raw, explicit)), chain, base
