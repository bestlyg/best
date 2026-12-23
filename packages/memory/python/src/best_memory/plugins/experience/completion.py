"""将宿主确认的任务结果接到行动记录和具名整理流程。"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from ...models import AccessContext, CommitReceipt, SourceRef
from .actions import ActionTraceRecorder
from .feedback import ExecutionFeedback


class ExecutionMemory(ABC):
    """宿主在任务结束、登记原始轨迹及独立结果来源后调用的插件端口。"""

    @abstractmethod
    async def complete(
        self, engine, access: AccessContext, messages: Sequence[SourceRef], feedback: ExecutionFeedback,
        *, task_intent: str | None = None, execution_receipts: Sequence[SourceRef] = (),
    ) -> CommitReceipt | None:
        """使用可信结果形成执行记录，并可沿用宿主从原请求中指定的任务目标。"""


@dataclass(frozen=True, slots=True)
class ActionCompletionConfig:
    """控制任务完成后同步执行的具名处理器及其顺序。"""

    processors: tuple[str, ...] = ()

    def __post_init__(self):
        if (not isinstance(self.processors, (list, tuple))
                or any(not isinstance(name, str) or not name.strip() for name in self.processors)
                or len(self.processors) != len(set(self.processors))):
            raise ValueError("Completion processors must have distinct nonempty names")
        object.__setattr__(self, "processors", tuple(self.processors))


class ActionCompletion(ExecutionMemory):
    """复用有独立结果的行动记录，并运行宿主选定的消费流程。"""

    def __init__(self, config: ActionCompletionConfig, recorder: ActionTraceRecorder):
        self.config = config
        self.recorder = recorder

    async def complete(self, engine, access, messages, feedback, *, task_intent=None, execution_receipts=()):
        if not isinstance(feedback, ExecutionFeedback):
            raise TypeError("Execution completion requires host feedback")
        if not set(self.config.processors) <= engine.processors.keys():
            raise ValueError("Unknown execution completion processor")
        receipt = await self.recorder.record(
            engine, access, messages, feedback=feedback, task_intent=task_intent,
            execution_receipts=execution_receipts,
        )
        if receipt is not None:
            for name in self.config.processors:
                await engine.run_processor(access, receipt.ref.space, name)
        return receipt
