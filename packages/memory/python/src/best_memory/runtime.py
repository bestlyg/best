"""类型化插件注册、配置校验、依赖装配及定时消费。"""

from __future__ import annotations

import asyncio
import inspect
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import AsyncExitStack, nullcontext
from dataclasses import dataclass, field
from math import isfinite
from typing import Any

from .engine import MemoryEngine
from .events import Notification
from .models import AccessContext, SpaceRef


@dataclass(frozen=True, slots=True)
class EmptyConfig:
    """无选项的插件使用同一配置契约。"""


@dataclass(frozen=True, slots=True)
class PluginSpec:
    """声明插件的标识、版本、端口、选项模型及必选、可选、集合依赖。"""

    plugin_id: str
    contract_version: int
    port: str
    config_model: type
    requires: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()
    many: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PluginBinding:
    """为一次插件实例化命名，指定选项并将工厂依赖映射到其他绑定名。"""

    name: str
    plugin_id: str
    options: Mapping[str, Any] = field(default_factory=dict)
    dependencies: Mapping[str, str | Sequence[str]] = field(default_factory=dict)


class PluginRegistry:
    """登记插件工厂，在实例化前校验配置、解析依赖并计算装配顺序。"""

    def __init__(self) -> None:
        self.plugins: dict[str, tuple[PluginSpec, Callable]] = {}

    def register(self, spec: PluginSpec, factory: Callable) -> None:
        if spec.plugin_id in self.plugins or spec.contract_version != 1:
            raise ValueError("Duplicate or incompatible plugin")
        self.plugins[spec.plugin_id] = spec, factory

    def add(
        self, plugin_id: str, port: str, config: type, factory: Callable,
        requires: tuple[str, ...] = (), *, optional: tuple[str, ...] = (),
        many: tuple[str, ...] = (),
    ) -> None:
        """登记官方和宿主工厂，支持可选依赖和有序实例集合。"""
        self.register(PluginSpec(plugin_id, 1, port, config, requires, optional, many), factory)

    def prepare(
        self, bindings: Sequence[PluginBinding]
    ) -> list[tuple[PluginBinding, PluginSpec, Callable, object]]:
        remaining = {b.name: b for b in bindings}
        if len(remaining) != len(bindings):
            raise ValueError("Duplicate plugin binding")
        prepared = {}
        for binding in bindings:
            spec, factory = self.plugins[binding.plugin_id]
            keys = set(binding.dependencies)
            if not set(spec.requires) <= keys <= set(spec.requires) | set(spec.optional):
                raise ValueError("Plugin dependencies do not match contract")
            for key, value in binding.dependencies.items():
                names: Sequence[str]
                if key in spec.many:
                    if not isinstance(value, (tuple, list)) or not all(isinstance(n, str) for n in value):
                        raise ValueError("Plugin dependency group must contain binding names")
                    names = value
                elif isinstance(value, str):
                    names = (value,)
                else:
                    raise ValueError("Plugin dependency must name one binding")
                if any(name not in remaining for name in names):
                    raise ValueError("Missing plugin dependency")
            options = (
                spec.config_model.model_validate(binding.options)
                if hasattr(spec.config_model, "model_validate")
                else spec.config_model(**binding.options)
            )
            prepared[binding.name] = (binding, spec, factory, options)
        order = []
        while remaining:
            ready = [
                b
                for b in remaining.values()
                if all(
                    dep not in remaining
                    for value in b.dependencies.values()
                    for dep in ((value,) if isinstance(value, str) else value)
                )
            ]
            if not ready:
                raise ValueError("Cyclic plugin dependency")
            for binding in ready:
                order.append(prepared[binding.name])
                remaining.pop(binding.name)
        return order


class PluginRuntime:
    """按依赖顺序创建具名插件实例，在退出或启动失败时逆序释放资源。"""

    def __init__(self, registry: PluginRegistry, bindings: Sequence[PluginBinding]) -> None:
        self.plan = registry.prepare(bindings)
        self.instances: dict[str, object] = {}
        self.ports: dict[str, list[str]] = {}
        self.stack = AsyncExitStack()

    async def __aenter__(self):
        try:
            for binding, spec, factory, options in self.plan:
                deps = {
                    port: self.instances[value] if isinstance(value, str)
                    else tuple(self.instances[name] for name in value)
                    for port, value in binding.dependencies.items()
                }
                instance = factory(options, **deps)
                if inspect.isawaitable(instance):
                    instance = await instance
                if hasattr(instance, "__aenter__"):
                    instance = await self.stack.enter_async_context(instance)
                elif hasattr(instance, "__enter__"):
                    instance = self.stack.enter_context(instance)
                elif hasattr(instance, "close"):
                    if inspect.iscoroutinefunction(instance.close):
                        self.stack.push_async_callback(instance.close)
                    else:
                        self.stack.callback(instance.close)
                self.instances[binding.name] = instance
                self.ports.setdefault(spec.port, []).append(binding.name)
            return self
        except BaseException:
            await self.stack.aclose()
            raise

    async def __aexit__(self, *exc):
        await self.stack.aclose()
        self.instances.clear()
        self.ports.clear()

    def get(self, name: str, contract: type):
        item = self.instances[name]
        if not isinstance(item, contract):
            raise TypeError("Plugin implementation does not satisfy port")
        return item

    def unique(self, port: str, contract: type):
        names = self.ports.get(port, ())
        if len(names) != 1:
            raise ValueError("Port requires one binding")
        return self.get(names[0], contract)


@dataclass(frozen=True, slots=True)
class ProcessingSchedule:
    """指定空间的具名处理器、触发方式和轮询间隔。"""

    space: SpaceRef
    processor: str
    interval_seconds: float
    trigger: str = "interval"

    def __post_init__(self):
        if (
            not self.processor
            or type(self.interval_seconds) not in (int, float)
            or not isfinite(self.interval_seconds)
            or self.interval_seconds <= 0
            or self.trigger not in ("interval", "on_change")
        ):
            raise ValueError("Invalid processing schedule")


class Scheduler(ABC):
    """管理后台任务的启动和排空，生命周期由宿主运行时驱动。"""

    @abstractmethod
    async def start(self) -> None:
        """启动已配置的后台任务，使引擎可继续接受前台调用。"""

    @abstractmethod
    async def close(self) -> None:
        """停止后续触发并等待进行中的任务结束，以便安全释放引擎依赖。"""


class SchedulerFactory(ABC):
    """将引擎、任务计划和宿主授权函数装配为调度器。"""

    @abstractmethod
    def create(
        self,
        engine: MemoryEngine,
        schedules: Sequence[ProcessingSchedule],
        authorize: Callable[[SpaceRef], Awaitable[AccessContext]],
    ) -> Scheduler:
        """为给定计划创建尚待启动的调度器，任务执行时通过 authorize 取得空间授权。"""


@dataclass(frozen=True, slots=True)
class IntervalSchedulerConfig:
    """配置后台并发，以及宿主退出时的在途任务处理方式。"""

    max_concurrent_runs: int | None = None
    cancel_on_close: bool = False

    def __post_init__(self):
        limit = self.max_concurrent_runs
        if limit is not None and (type(limit) is not int or limit < 1):
            raise ValueError("max_concurrent_runs must be a positive integer")
        if type(self.cancel_on_close) is not bool:
            raise ValueError("cancel_on_close must be a boolean")


class IntervalScheduler(Scheduler):
    """每次运行重新取得宿主授予的 access，停止触发后排空已有处理。"""

    def __init__(
        self,
        engine: MemoryEngine,
        schedules: Sequence[ProcessingSchedule],
        authorize: Callable[[SpaceRef], Awaitable[AccessContext]],
        config: IntervalSchedulerConfig = IntervalSchedulerConfig(),
    ) -> None:
        self.engine = engine
        self.schedules = schedules
        self.authorize = authorize
        self.cancel_on_close = config.cancel_on_close
        self.stop = asyncio.Event()
        self.tasks: list[asyncio.Task] = []
        self.states: dict[ProcessingSchedule, str] = {}
        self.wake = {schedule: asyncio.Event() for schedule in schedules}
        self._subscriptions: list[Callable[[], None]] = []
        limit = config.max_concurrent_runs
        self._slots = asyncio.Semaphore(limit) if limit is not None else nullcontext()

    async def _notify(self, event: Notification) -> None:
        for schedule in self.schedules:
            if schedule.trigger != "on_change" or schedule.space != event.space:
                continue
            if event.name not in self.engine.processors[schedule.processor].event_names:
                continue
            self.wake[schedule].set()

    async def _run(self, schedule: ProcessingSchedule) -> None:
        while not self.stop.is_set():
            self.wake[schedule].clear()
            self.states[schedule] = "queued"
            async with self._slots:
                if self.stop.is_set():
                    return
                self.states[schedule] = "running"
                # 排队结束之后再授权，避免使用等待期间已失效的身份或权限。
                try:
                    access = await self.authorize(schedule.space)
                    await self.engine.run_processor(access, schedule.space, schedule.processor)
                    self.states[schedule] = "committed"
                except PermissionError:
                    self.states[schedule] = "blocked"
                except Exception:
                    self.states[schedule] = "retry"
            try:
                await asyncio.wait_for(self.wake[schedule].wait(), schedule.interval_seconds)
            except TimeoutError:
                continue

    async def start(self) -> None:
        if self.tasks:
            raise RuntimeError("Scheduler is already running")
        for event in dict.fromkeys(
            event for schedule in self.schedules
            for event in self.engine.processors[schedule.processor].event_names
        ):
            self._subscriptions.append(self.engine.events.subscribe(event, self._notify))
        self.tasks = [asyncio.create_task(self._run(s)) for s in self.schedules]

    async def close(self) -> None:
        self.stop.set()
        for unsubscribe in self._subscriptions:
            unsubscribe()
        self._subscriptions.clear()
        for signal in self.wake.values():
            signal.set()
        if self.cancel_on_close:
            for task in self.tasks:
                task.cancel()
        outcomes = await asyncio.gather(*self.tasks, return_exceptions=self.cancel_on_close)
        for outcome in outcomes:
            if isinstance(outcome, BaseException) and not isinstance(outcome, asyncio.CancelledError):
                raise outcome


class IntervalSchedulerFactory(SchedulerFactory):
    """为本次运行创建兼容定时轮询和变更唤醒的进程内调度器。"""

    def __init__(self, config: IntervalSchedulerConfig = IntervalSchedulerConfig()) -> None:
        self.config = config

    def create(self, engine, schedules, authorize):
        return IntervalScheduler(engine, schedules, authorize, self.config)
