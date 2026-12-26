"""由宿主报告一次执行中具体使用的记忆和可验证的观察结果。"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from ...models import JSON, AccessContext, Claim, CommitReceipt, MemoryRecord, MemoryRef, Revision, SourceRef, identity


FEEDBACK_LAYER = "feedback"
EXECUTION_OUTCOME = "execution.succeeded"
EXECUTION_ENVIRONMENT = "execution_environment"


class UsageStage(StrEnum):
    """记录实际到达的最远阶段，召回和注入均不能推断为执行。"""

    RETRIEVED = "retrieved"
    INJECTED = "injected"
    APPLIED = "applied"


@dataclass(frozen=True, slots=True)
class MemoryUsage:
    """一次执行对一个精确版本的最终使用情况。"""

    ref: MemoryRef
    stage: UsageStage

    def __post_init__(self):
        if not isinstance(self.ref, MemoryRef) or not isinstance(self.stage, UsageStage):
            raise ValueError("Invalid memory usage")


@dataclass(frozen=True, slots=True)
class ExecutionFeedback:
    """成功和奖励属于执行，不能直接归因于某条记忆。"""

    execution_id: str
    succeeded: bool
    observations: tuple[SourceRef, ...]
    reward: float | None = None
    environment_id: str | None = None

    def __post_init__(self):
        if not self.execution_id.strip() or type(self.succeeded) is not bool or not self.observations:
            raise ValueError("Execution feedback requires an outcome and observation")
        if self.reward is not None and (type(self.reward) not in (int, float) or not isfinite(self.reward)):
            raise ValueError("Invalid execution reward")
        if self.environment_id is not None and (
            not isinstance(self.environment_id, str) or not self.environment_id.strip()
        ):
            raise ValueError("Invalid execution environment")


class FeedbackRecorder(ABC):
    """宿主在执行完成后显式调用，评估标签不属于运行时反馈。"""

    @abstractmethod
    async def record(self, engine, access: AccessContext, usage: MemoryUsage,
                     feedback: ExecutionFeedback) -> CommitReceipt:
        """按执行和记忆版本记录一次最终结果。"""


class EvidenceFeedback(FeedbackRecorder):
    """复用证据链和修订幂等性，反馈不会自行改写原技能或重排权重。"""

    produces_layers = (FEEDBACK_LAYER,)
    async def record(self, engine, access, usage, feedback):
        ref = usage.ref
        if ref.space not in access.write_spaces or any(s.space != ref.space for s in feedback.observations):
            raise PermissionError("Feedback requires one writable space")
        item = await engine.read_evidence(access, ref)
        if not item or item.layer == FEEDBACK_LAYER:
            raise PermissionError("Ineligible feedback target")
        key = identity("feedback", feedback.execution_id, ref.memory_id, str(ref.version))
        qualifiers: dict[str, JSON] = {"stage": usage.stage.value, "reward": feedback.reward}
        if feedback.environment_id is not None:
            qualifiers[EXECUTION_ENVIRONMENT] = feedback.environment_id
        record = MemoryRecord(
            MemoryRef(ref.space, key, 1), FEEDBACK_LAYER, item.title, item.subject, access.principal_id, None,
            f"{item.title} [{usage.stage.value}] execution succeeded={feedback.succeeded}",
            feedback.observations, (ref,), claims=(Claim(EXECUTION_OUTCOME, feedback.succeeded, qualifiers),),
        )
        return await engine.publish(access, Revision(record, 0, key))
