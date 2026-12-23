"""记忆引擎的公共数据契约。"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, fields
from datetime import UTC, datetime
from enum import StrEnum
import hashlib
from math import isfinite
import re
import json
from typing import Mapping, TypeAlias

JSON: TypeAlias = "None | bool | int | float | str | list[JSON] | dict[str, JSON]"

RECALL_CONTEXT = "recall.context"


def utcnow() -> datetime:
    return datetime.now(UTC)


def identity(*parts: str) -> str:
    """将稳定的业务标识组成幂等操作或记忆版本标识。"""
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


class Layer(StrEnum):
    """内置类型名称。宿主可在依赖策略中注册其他字符串类型。"""

    EPISODE = "episode"
    KNOWLEDGE = "knowledge"
    SKILL = "skill"


class ReadStatus(StrEnum):
    """来源回读结果，区分该版本没有正文和提供方暂不可用。"""

    OK = "ok"
    DENIED = "denied"
    DELETED = "deleted"
    CHANGED = "changed"
    NO_CONTENT = "no_content"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class SpaceRef:
    """租户内的空间标识；空间与用户或项目的对应关系由宿主定义。"""

    tenant_id: str
    space_id: str

    def __post_init__(self) -> None:
        if not all(isinstance(value, str) and value for value in (self.tenant_id, self.space_id)):
            raise ValueError("Space identity must be nonempty")


@dataclass(frozen=True, slots=True)
class ReadScope:
    """可信入口解析出的本次有效读取范围，普通读取不依赖目录视图。"""

    tenant_id: str
    principal_id: str
    read_spaces: frozenset[SpaceRef]

    def __post_init__(self) -> None:
        if not all(
            isinstance(value, str) and value for value in (self.tenant_id, self.principal_id)
        ):
            raise ValueError("Access identity must be nonempty")
        object.__setattr__(self, "read_spaces", frozenset(self.read_spaces))
        if any(s.tenant_id != self.tenant_id for s in self.read_spaces):
            raise ValueError("Cross-tenant scope")

    def narrow(self, selected: Iterable[SpaceRef]) -> ReadScope:
        """与业务选择取交集，产生只读快照。空选择不继承上级范围。"""
        return ReadScope(self.tenant_id, self.principal_id, self.read_spaces.intersection(selected))

    def permits(self, ref: Ref, allowed_refs: frozenset[Ref] | None = None) -> bool:
        """精确版本白名单只能进一步缩小请求范围。"""
        return ref.space in self.read_spaces and (allowed_refs is None or ref in allowed_refs)


@dataclass(frozen=True, slots=True)
class AccessContext(ReadScope):
    """一次操作的授权上下文，可读与可写空间分别由宿主授予。"""

    write_spaces: frozenset[SpaceRef] = frozenset()

    def __post_init__(self) -> None:
        ReadScope.__post_init__(self)
        object.__setattr__(self, "write_spaces", frozenset(self.write_spaces))
        if any(s.tenant_id != self.tenant_id for s in self.write_spaces):
            raise ValueError("Cross-tenant scope")


@dataclass(frozen=True, slots=True)
class MemoryRef:
    """定位空间内一条记忆的具体版本，版本号从 1 开始。"""

    space: SpaceRef
    memory_id: str
    version: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.memory_id, str)
            or not self.memory_id
            or type(self.version) is not int
            or self.version < 1
        ):
            raise ValueError("Invalid memory reference")


@dataclass(frozen=True, slots=True)
class SourceRef:
    """通过空间、连接、来源 ID 和提供方版本定位一次原始观察。"""

    space: SpaceRef
    connection_id: str
    source_id: str
    source_version: str

    def __post_init__(self) -> None:
        if not all(
            isinstance(value, str) and value
            for value in (self.connection_id, self.source_id, self.source_version)
        ):
            raise ValueError("Invalid source reference")


Ref: TypeAlias = MemoryRef | SourceRef


@dataclass(frozen=True, slots=True)
class SourcePositionRange:
    """按会话内序号查询当前来源，采用左闭右开区间。"""

    space: SpaceRef
    connection_id: str
    session: str | int
    start: int
    stop: int

    def __post_init__(self) -> None:
        if (not isinstance(self.connection_id, str) or not self.connection_id.strip()
                or type(self.session) not in (str, int) or (isinstance(self.session, str) and not self.session.strip())
                or type(self.start) is not int or type(self.stop) is not int
                or self.start >= self.stop):
            raise ValueError("Invalid source position range")


@dataclass(frozen=True, slots=True)
class SourcePolicy:
    """按连接约束引用、正文、索引和派生数据的留存，以及使用时是否重新鉴权。"""

    persist_reference: bool = True
    persist_content: bool = True
    index_content: bool = True
    persist_derivations: bool = True
    recheck_access_on_use: bool = False

    def __post_init__(self) -> None:
        for option in fields(self):
            if type(getattr(self, option.name)) is not bool:
                raise ValueError(f"Source policy {option.name} must be a boolean")

    @property
    def allows_content_copy(self) -> bool:
        """保留原文或其中的字段，需要同时允许来源引用、正文和派生记录。"""
        return self.persist_reference and self.persist_content and self.persist_derivations


@dataclass(frozen=True, slots=True)
class SourceConnection:
    """将宿主的连接标识绑定到来源提供方，并携带其配置和数据使用策略。"""

    connection_id: str
    provider_id: str
    config: Mapping[str, JSON] = field(default_factory=dict)
    policy: SourcePolicy = field(default_factory=SourcePolicy)


@dataclass(frozen=True, slots=True)
class SourceQuery:
    """宿主为本次召回选择的空间、已注册连接及提供方查询参数。"""

    space: SpaceRef
    connection_id: str
    parameters: Mapping[str, JSON] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Source:
    """一次带版本的来源观察。locator 供提供方回读，text 可按策略省略。"""

    ref: SourceRef
    locator: Mapping[str, JSON]
    speaker: str
    occurred_at: datetime | None
    text: str | None = None
    withdrawn: bool = False
    recorded_at: datetime = field(default_factory=utcnow)

    def __post_init__(self) -> None:
        if (
            self.occurred_at is not None and self.occurred_at.utcoffset() is None
        ) or self.recorded_at.utcoffset() is None:
            raise ValueError("Source time must have a timezone")


@dataclass(frozen=True, slots=True)
class SourceWriteCondition:
    """来源写入前置条件。None 表示此前未登记过该对象。"""

    expected_previous_version: str | None

    def __post_init__(self) -> None:
        version = self.expected_previous_version
        if version is not None and (not isinstance(version, str) or not version):
            raise ValueError("Expected a nonempty previous source version")


@dataclass(frozen=True, slots=True)
class SourceReadResult:
    """一条来源的回读结果，ref 指向请求版本，actual_version 标识实际读取的版本。"""

    ref: SourceRef
    status: ReadStatus
    text: str | None = None
    actual_version: str | None = None


@dataclass(frozen=True, slots=True)
class Claim:
    """一条可查询的结构化断言，用谓词、JSON 值和限定条件表达。"""

    predicate: str
    value: JSON
    qualifiers: Mapping[str, JSON] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SourceSelector:
    """标明直接来源中被引用的一部分，同一来源可有多处引用。"""

    source: SourceRef
    locator: Mapping[str, JSON]


@dataclass(frozen=True, slots=True)
class SourceTimeWindow:
    """宿主声明同空间、同连接的来源记录时间范围，左闭右开。"""

    connection_id: str
    start: datetime | None = None
    stop: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.connection_id, str) or not self.connection_id.strip():
            raise ValueError("Source time window requires a connection")
        if self.start is None and self.stop is None:
            raise ValueError("Source time window requires a bound")
        if any(t is not None and (not isinstance(t, datetime) or t.utcoffset() is None)
               for t in (self.start, self.stop)):
            raise ValueError("Source time window bounds must have a timezone")
        if self.start is not None and self.stop is not None and self.start >= self.stop:
            raise ValueError("Invalid source time window")

    def contains(self, at: datetime | None) -> bool:
        """缺少来源时间时无法满足明确时间范围。"""
        return (at is not None and (self.start is None or self.start <= at)
                and (self.stop is None or at < self.stop))


@dataclass(frozen=True, slots=True)
class MemoryRecord:
    """记忆版本的正文、有效期及同空间的来源和父版本。"""

    ref: MemoryRef
    layer: str
    title: str
    subject: str
    speaker: str
    occurred_at: datetime | None
    content: str | None = None
    sources: tuple[SourceRef, ...] = ()
    parents: tuple[MemoryRef, ...] = ()
    claims: tuple[Claim, ...] = ()
    effective_from: datetime | None = None
    effective_until: datetime | None = None
    recorded_at: datetime = field(default_factory=utcnow)
    withdrawn: bool = False
    file_key: str | None = None
    content_hash: str | None = None
    use_restrictions: tuple[str | SourceTimeWindow, ...] = ()
    source_selectors: tuple[SourceSelector, ...] = ()

    def __post_init__(self) -> None:
        if not self.ref.memory_id or self.ref.version < 1:
            raise ValueError("Invalid memory reference")
        if not isinstance(self.layer, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*", self.layer):
            raise ValueError("Invalid memory layer")
        times = (self.occurred_at, self.recorded_at, self.effective_from, self.effective_until)
        if any(t is not None and t.utcoffset() is None for t in times):
            raise ValueError("Memory time must have a timezone")
        if (
            self.effective_from
            and self.effective_until
            and self.effective_from >= self.effective_until
        ):
            raise ValueError("Invalid effective interval")
        if self.withdrawn:
            if (
                self.content
                or self.file_key
                or self.claims
                or self.use_restrictions
                or self.sources
                or self.parents
                or self.source_selectors
            ):
                raise ValueError("Withdrawal cannot retain claim content")
            return
        if not self.title or not (self.content or self.file_key):
            raise ValueError("Memory requires title and content")
        if not (self.parents or self.sources):
            raise ValueError("Memory requires evidence")
        if any(s.space != self.ref.space for s in self.sources) or any(
            p.space != self.ref.space for p in self.parents
        ):
            raise ValueError("Evidence must belong to the same space")
        if any(item.source not in self.sources for item in self.source_selectors):
            raise ValueError("Source selector must identify a direct source")
        if self.content is not None and self.file_key is not None:
            raise ValueError("Choose one body authority")
        if any(not isinstance(rule, (str, SourceTimeWindow)) for rule in self.use_restrictions):
            raise ValueError("Invalid use restriction")

    def effective(self, at: datetime) -> bool:
        return (
            not self.withdrawn
            and (self.effective_from is None or self.effective_from <= at)
            and (self.effective_until is None or at < self.effective_until)
        )


@dataclass(frozen=True, slots=True)
class Revision:
    """一次发布请求，以 expected_version 检查并发修改，以 operation_id 识别重试。"""

    record: MemoryRecord
    expected_version: int
    operation_id: str


@dataclass(frozen=True, slots=True)
class CommitReceipt:
    """已提交操作的版本引用和空间内事件序号，可用于查询下游进度。"""

    operation_id: str
    ref: Ref
    seq: int


@dataclass(frozen=True, slots=True)
class OperationProgress:
    """将提交回执与各消费者的偏移对照，判断哪些消费者已处理到该事件。"""

    receipt: CommitReceipt
    consumer_offsets: Mapping[str, int]

    def reached(self, consumer: str) -> bool:
        return self.consumer_offsets.get(consumer, 0) >= self.receipt.seq


@dataclass(frozen=True, slots=True)
class ChangeEvent:
    """可按空间和序号重放的变更，记录本次版本、前一版本及触发它的事件。"""

    event_id: str
    event_type: str
    space: SpaceRef
    seq: int
    operation_id: str
    object_ref: Ref
    previous_ref: Ref | None
    occurred_at: datetime
    correlation_id: str
    causation_id: str | None = None
    schema_version: int = 1


@dataclass(frozen=True, slots=True)
class UseRestriction:
    """已生效的限制及其确切版本。自然语言部分的可入模性取决于全部原始来源。"""

    ref: MemoryRef
    speaker: str
    subject: str
    request: str | SourceTimeWindow
    model_eligible: bool


@dataclass(frozen=True, slots=True)
class ClaimQuery:
    """按谓词筛选结构化断言，可限定主体、限定字段及精确字符串值。"""

    predicate: str
    subject: str | None = None
    qualifiers: Mapping[str, JSON] = field(default_factory=dict)
    text_value: str | None = None


@dataclass(frozen=True, slots=True)
class Expansion:
    """绑定补充引用和锚点。指定中间记忆时，路径中每个版本的完整来源链须保持有效。

    同时要求来源定位符时，从已核验的中间链读取引文区间，缺失区间则跳过提案。
    """

    ref: Ref
    anchor: Ref
    use_source_selector: bool = False
    via: MemoryRef | tuple[MemoryRef, ...] | None = None

    @property
    def path(self) -> tuple[MemoryRef, ...]:
        """统一读取单个中间记忆和有序路径。"""
        if self.via is None:
            return ()
        return (self.via,) if isinstance(self.via, MemoryRef) else self.via


@dataclass(frozen=True, slots=True)
class TextChunk:
    """原文切片和可选向量上下文。召回会话可附已核验的来源属性。"""

    start_char: int
    end_char: int
    text: str
    embedding_context: str = ""
    covers_source: bool = False
    source_chars: int | None = None
    speaker: str | None = None

    @property
    def embedding_text(self) -> str:
        """宿主编码器收到的正文，模型自身的前缀与特殊 token 由编码器负责。"""
        return f"{self.embedding_context}\n{self.text}" if self.embedding_context else self.text


@dataclass(frozen=True, slots=True)
class VectorChunk:
    """某个证据版本中一个分块的向量及字符范围，chunk_no 在该版本内标识分块。"""

    ref: Ref
    chunk_no: int
    start_char: int
    end_char: int
    embedding: tuple[float, ...]

    def __post_init__(self) -> None:
        # 与余弦计算使用相同的平方和，拒绝分量有限但求模溢出的结果。零向量仍合法。
        if not self.embedding or not isfinite(sum(v * v for v in self.embedding)):
            raise ValueError("Expected a nonempty embedding with finite magnitude")


@dataclass(frozen=True, slots=True)
class TextSpan:
    """同一证据版本内的左闭右开字符区间。"""

    start_char: int
    end_char: int

    def __post_init__(self) -> None:
        if (
            type(self.start_char) is not int
            or type(self.end_char) is not int
            or not 0 <= self.start_char < self.end_char
        ):
            raise ValueError("Invalid text span")


@dataclass(frozen=True, slots=True)
class Candidate:
    """单个召回通道返回的版本引用、相关性分数及可选的多个原文命中区间。"""

    ref: Ref
    score: float
    channel: str
    spans: tuple[TextSpan, ...] = ()


@dataclass(frozen=True, slots=True)
class Evidence:
    """已核验证据；spans 为空表示全文，request_only 表示宿主仅可在本次请求内使用。"""

    ref: Ref
    text: str
    title: str
    subject: str
    speaker: str
    occurred_at: datetime | None
    score: float
    sources: tuple[SourceRef, ...] = ()
    layer: str | None = None
    spans: tuple[TextSpan, ...] = ()
    request_only: bool = False
    # spans 对应交付正文。此处定位的是直接来源中的原文，坐标系不可混用。
    source_selectors: tuple[SourceSelector, ...] = field(default=(), hash=False)
    # 本次必须一并交付的完整证据及组内顺序。分组仅属于本次交付。
    delivery_group: tuple[Ref, ...] = ()
    # 记忆版本的业务有效期为左闭右开，与来源的发生时间独立。
    valid_from: datetime | None = field(default=None, kw_only=True)
    valid_until: datetime | None = field(default=None, kw_only=True)
