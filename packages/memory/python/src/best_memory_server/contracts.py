"""HTTP 的严格输入契约和精确版本序列化。"""

from dataclasses import asdict
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue, StrictBool, StrictInt, StringConstraints

from best_memory import MemoryRef, ReadScope, Source, SourceQuery, SourceRef, SpaceRef, WaitFor
from best_memory.models import CommitReceipt, Evidence, Ref
from best_memory.plugins.experience.feedback import ExecutionFeedback, UsageStage
from best_memory.plugins.injection import ContextRequest


Identifier = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=512)]
AttributeValue = Annotated[str, StringConstraints(strict=True, min_length=1)]
Budget = Annotated[StrictInt, Field(gt=0)]


class Body(BaseModel):
    """在信任边界拒绝未声明的输入字段。"""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SourceIdentity(Body):
    """请求只指定租户内的来源版本，租户由认证主体提供。"""

    kind: Literal["source"]
    space_id: Identifier
    connection_id: Identifier
    source_id: Identifier
    source_version: Identifier

    def resolve(self, tenant: str) -> SourceRef:
        return SourceRef(SpaceRef(tenant, self.space_id), self.connection_id, self.source_id, self.source_version)


class MemoryIdentity(Body):
    """请求只指定租户内的记忆版本。"""

    kind: Literal["memory"]
    space_id: Identifier
    memory_id: Identifier
    version: Annotated[StrictInt, Field(gt=0)]

    def resolve(self, tenant: str) -> MemoryRef:
        return MemoryRef(SpaceRef(tenant, self.space_id), self.memory_id, self.version)


Identity = Annotated[SourceIdentity | MemoryIdentity, Field(discriminator="kind")]


class ScopedRead(Body):
    """空间集合与精确版本集合只能收窄认证插件给出的访问范围。"""

    spaces: list[Identifier] | None = None
    allowed_refs: list[Identity] | None = None

    def scope(self, access: ReadScope) -> ReadScope:
        if self.spaces is None:
            return access.narrow(access.read_spaces)
        selected = frozenset(SpaceRef(access.tenant_id, key) for key in self.spaces)
        if not selected <= access.read_spaces:
            raise HTTPException(403, "Requested space is outside the read grant")
        return access.narrow(selected)

    def refs(self, access: ReadScope) -> frozenset[Ref] | None:
        if self.allowed_refs is None:
            return None
        return frozenset(ref.resolve(access.tenant_id) for ref in self.allowed_refs)


class Observation(Body):
    """被观察的原始版本，正文是否留存由已注册连接决定。"""

    connection_id: Identifier = "inline"
    source_id: Identifier
    source_version: Identifier
    locator: dict[str, JsonValue] = Field(default_factory=dict)
    speaker: str = ""
    occurred_at: AwareDatetime | None = None
    text: str | None = None
    withdrawn: StrictBool = False
    expected_previous_version: Identifier | None = Field(
        default=None, description="省略时不指定前一版本；null 表示仅首次登记；字符串表示当前来源版本",
    )

    def resolve(self, space: SpaceRef) -> Source:
        ref = SourceRef(space, self.connection_id, self.source_id, self.source_version)
        return Source(ref, self.locator, self.speaker, self.occurred_at, self.text, self.withdrawn)


class ObservationBatch(Body):
    """批量写入的版本条件与来源记录。"""

    sources: list[Observation] = Field(min_length=1)
    wait_for: WaitFor = WaitFor.PUBLISHED

    def resolve_batch(self, space: SpaceRef):
        sources = [row.resolve(space) for row in self.sources]
        expectations = {}
        for row, source in zip(self.sources, sources, strict=True):
            if "expected_previous_version" in row.model_fields_set:
                previous = row.expected_previous_version
                if expectations.setdefault(source.ref, previous) != previous:
                    raise ValueError("Conflicting expectations for the same source version")
        return sources, expectations


class ObserveBody(ObservationBatch):
    """在一个授权写入空间内提交一批原始版本。"""

    space_id: Identifier


class LiveQuery(Body):
    """对经宿主注册的动态来源发起一次本次请求内的查询。"""

    space_id: Identifier
    connection_id: Identifier
    parameters: dict[str, JsonValue] = Field(default_factory=dict)

    def resolve(self, scope: ReadScope) -> SourceQuery:
        space = SpaceRef(scope.tenant_id, self.space_id)
        if space not in scope.read_spaces:
            raise HTTPException(403, "Live source is outside the read scope")
        return SourceQuery(space, self.connection_id, self.parameters)


class RecallBody(ScopedRead):
    """按 SDK 的正文字符预算和按条数限制召回证据。"""

    query: str
    budget: Budget
    limit: Budget = 40
    layout: Literal["body", "timestamped_lines"] = "body"
    include_trace: StrictBool = False
    include_composition: StrictBool = False
    at: AwareDatetime | None = None
    historical: StrictBool = False
    attributes: dict[Identifier, AttributeValue] | None = None
    source_queries: list[LiveQuery] = Field(default_factory=list)


class EvidenceBody(ScopedRead):
    """读取一个精确版本，依旧经 SDK 的版本、撤回和来源策略核验。"""

    ref: Identity
    query: str = ""
    at: AwareDatetime | None = None
    historical: StrictBool = False



class EvidenceBatchBody(ScopedRead):
    """按宿主提交的精确引用顺序回读当前证据。"""

    ordered_refs: list[Identity]
    query: str = ""


class SummaryBody(Body):
    """后台调用方提供有序精确版本和本次摘要交付预算。"""

    ordered_refs: list[Identity] = Field(min_length=1)
    limit: Budget
    budget: Budget
    subject: Identifier | None = None


class ViewSelection(ScopedRead):
    """由宿主策略解释可选业务选择，范围来自同一请求。"""

    request_id: Identifier | None = None
    query: str = ""
    session_id: Identifier | None = None
    task: Identifier | None = None
    data: dict[str, JsonValue] | None = None
    attributes: dict[Identifier, AttributeValue] | None = None

    def request(self) -> ContextRequest:
        return ContextRequest(self.request_id or uuid4().hex, self.query, self.session_id, self.task, self.data,
                              attributes=self.attributes)


class ViewPath(ViewSelection):
    """指定虚拟路径；由视图提供方解释真实文件位置。"""

    path: str = "/"


class ViewSearch(ViewSelection):
    """省略路径时允许宿主按任务选取检索目录。"""

    path: str | None = None
    budget: Budget
    limit: Budget = 40


class ViewObserve(ViewSelection, ObservationBatch):
    """写入必须显式选择目录，目标空间只能来自服务端挂载。"""

    path: str


class ContextBody(ViewSelection):
    """按宿主独立的注入规则集组装一次请求的上下文，可选绑定视图限定范围。"""

    profile: Identifier | None = None
    view: Identifier | None = None
    budget: Annotated[StrictInt, Field(ge=0)]
    include_trace: StrictBool = False


class ProcessorBody(Body):
    """手动运行一个宿主已配置的具名处理器。"""

    space_id: Identifier
    processor: Identifier


class ProgressBody(ScopedRead):
    """在可读空间中查询指定提交和消费者偏移。"""

    space_id: Identifier
    operation_id: Identifier


class OutcomeBody(Body):
    """将宿主观察到的任务结果绑定到独立的结果证据版本。"""

    execution_id: Identifier
    succeeded: StrictBool
    observations: list[SourceIdentity] = Field(min_length=1)
    reward: float | None = Field(default=None, strict=True)
    environment_id: Identifier | None = None

    def outcome(self, tenant: str) -> ExecutionFeedback:
        return ExecutionFeedback(self.execution_id, self.succeeded,
                                 tuple(ref.resolve(tenant) for ref in self.observations), self.reward,
                                 environment_id=self.environment_id)


class FeedbackBody(OutcomeBody):
    """记录一次真实执行使用过的精确记忆版本和最终使用阶段。"""

    target: MemoryIdentity
    stage: UsageStage


class ExecutionBody(OutcomeBody):
    """在结果回执之外提交按事件顺序记录的原始动作和观察。"""

    messages: list[SourceIdentity] = Field(min_length=1)
    task_intent: Identifier | None = None
    execution_receipts: list[SourceIdentity] = Field(default_factory=list)

def ref_payload(ref: Ref) -> dict:
    """返回可原样用作后续请求的租户内引用。"""
    if isinstance(ref, SourceRef):
        return {"kind": "source", "space_id": ref.space.space_id, "connection_id": ref.connection_id,
                "source_id": ref.source_id, "source_version": ref.source_version}
    return {"kind": "memory", "space_id": ref.space.space_id, "memory_id": ref.memory_id, "version": ref.version}


def evidence_payload(item: Evidence) -> dict:
    """保留 SDK 的正文、区间、出处、交付组及请求内留存标志。"""
    return {
        "ref": ref_payload(item.ref), "text": item.text, "title": item.title, "subject": item.subject,
        "speaker": item.speaker, "occurred_at": item.occurred_at, "score": item.score, "layer": item.layer,
        "valid_from": item.valid_from, "valid_until": item.valid_until,
        "spans": [asdict(span) for span in item.spans], "request_only": item.request_only,
        "sources": [ref_payload(ref) for ref in item.sources],
        "source_selectors": [{"source": ref_payload(selector.source), "locator": dict(selector.locator)}
                             for selector in item.source_selectors],
        "delivery_group": [ref_payload(ref) for ref in item.delivery_group],
    }


def receipt_payload(item: CommitReceipt) -> dict:
    """版本引用与操作进度令牌通过同一 HTTP 契约返回。"""
    return {"ref": ref_payload(item.ref), "operation_id": item.operation_id, "seq": item.seq}
