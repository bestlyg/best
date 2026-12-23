"""观察 hook 与持久化事件分开管理。"""

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import logging

from .models import Ref, SpaceRef


@dataclass(frozen=True, slots=True)
class Notification:
    """进程内观察通知，可附带空间、版本引用及对应变更的序号。"""

    name: str
    space: SpaceRef | None = None
    refs: tuple[Ref, ...] = ()
    seq: int | None = None
    processor: str | None = None


Observer = Callable[[Notification], Awaitable[None]]
logger = logging.getLogger(__name__)


class EventObserver(ABC):
    """通过 event_names 声明订阅的通知，由运行时注册异步观察回调。"""

    event_names: tuple[str, ...]

    @abstractmethod
    async def observe(self, message: Notification) -> None:
        """处理一次进程内通知；需要可靠重放的消费者应读取存储中的变更事件。"""


class EventBus:
    """根据通知名称顺序调用订阅者，记录单个回调的异常并继续分发。"""

    def __init__(self) -> None:
        self.listeners: dict[str, list[Observer]] = {}

    def subscribe(self, name: str, observer: Observer) -> Callable[[], None]:
        self.listeners.setdefault(name, []).append(observer)

        def unsubscribe() -> None:
            self.listeners[name].remove(observer)

        return unsubscribe

    async def emit(self, message: Notification) -> None:
        for observer in tuple(self.listeners.get(message.name, ())):
            try:
                await observer(message)
            except Exception:
                logger.warning("Memory observer failed", extra={"event": message.name})
