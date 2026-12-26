"""外部实现遵循的窄接口。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
import json
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, ClassVar, overload

if TYPE_CHECKING:
    from .engine import MemoryEngine
    from .recall_session import RecallSession

from .models import (
    AccessContext,
    ReadScope,
    Candidate,
    ClaimQuery,
    Expansion,
    ChangeEvent,
    CommitReceipt,
    Evidence,
    JSON,
    MemoryRecord,
    MemoryRef,
    ReadStatus,
    Ref,
    Revision,
    Source,
    SourceConnection,
    SourcePositionRange,
    SourceQuery,
    SourceReadResult,
    SourceRef,
    SourceWriteCondition,
    TextChunk,
    TextSpan,
    VectorChunk,
    SpaceRef,
    UseRestriction,
)


class DependencyPolicy(ABC):
    """宿主按记忆类型约束派生关系，事务层独立拒绝版本失效和循环。"""

    @abstractmethod
    def validate(self, record: MemoryRecord, parents: Sequence[MemoryRecord]) -> None:
        """类型、内容或依赖不合法时抛出 ValueError。"""


class VersionConflict(RuntimeError):
    """预期版本、幂等操作或消费偏移与存储状态冲突。"""


class SemanticStore(ABC):
    """来源与记忆版本的权威存储，负责当前版本、结构化断言、变更事件和消费偏移。"""

    @abstractmethod
    async def observe(
        self, source: Source, operation_id: str, *, index_content: bool = True,
        condition: SourceWriteCondition | None = None,
    ) -> CommitReceipt:
        """按写入事务中的当前版本校验条件并提交；恢复撤回版本须明确指定该撤回版本。

        相同操作的幂等回执先于条件校验。同一事务更新版本头、变更日志及全文索引。
        """

    @abstractmethod
    async def publish(
        self, revision: Revision, *, cause: ChangeEvent | None = None, index_text: str | None = None
    ) -> CommitReceipt:
        """原子提交修订和变更事件。预期版本或幂等操作冲突时抛出 VersionConflict。"""

    @abstractmethod
    async def publish_batch(
        self,
        revisions: Sequence[tuple[Revision, str | None]],
        *,
        cause: ChangeEvent,
        consumer_id: str,
        expected_offset: int,
    ) -> Sequence[CommitReceipt]:
        """核对 expected_offset 后，将单次或批量处理的所有修订与 cause.seq 消费偏移一起提交或回滚。"""

    @abstractmethod
    async def source(self, ref: SourceRef, *, current_only: bool = False) -> Source | None:
        """读精确来源，调用方负责鉴权。current_only 在同一快照排除旧版和撤回版本。"""

    async def indexed_source_terms(
        self, access: ReadScope, refs: Sequence[SourceRef],
    ) -> Mapping[SourceRef, str]:
        """返回可读精确版本的原文分词，与 `text.terms` 一致并以单个空格分隔。跳过未索引版本。"""
        return {}

    @abstractmethod
    async def source_locators(
        self, access: ReadScope, refs: Sequence[SourceRef], *, current_only: bool = False,
    ) -> Mapping[SourceRef, Mapping[str, JSON]]:
        """范围内按精确版本查定位，跳过缺失和撤回项。current_only 另要求当前头匹配。禁止读正文或请求外部来源。"""

    async def sources_at_positions(
        self, access: ReadScope, ranges: Sequence[SourcePositionRange],
    ) -> Mapping[SourceRef, Mapping[str, JSON]]:
        """返回授权区间内未撤回的当前来源版本及定位字段。后端可通过索引实现。"""
        bounds = defaultdict(list)
        for row in ranges:
            if row.space in access.read_spaces:
                bounds[row.space, row.connection_id, row.session].append((row.start, row.stop))
        if not bounds:
            return {}
        connections = {(space, connection) for space, connection, _ in bounds}
        scope = access.narrow(space for space, _ in connections)
        refs = [ref for ref in await self.candidates(scope)
                if isinstance(ref, SourceRef) and (ref.space, ref.connection_id) in connections]
        result = {}
        for ref, locator in (await self.source_locators(scope, refs, current_only=True)).items():
            session, ordinal = locator.get("session"), locator.get("ordinal")
            if type(session) in (str, int) and type(ordinal) is int and any(
                start <= ordinal < stop for start, stop in bounds.get((ref.space, ref.connection_id, session), ())
            ):
                result[ref] = locator
        return result

    @abstractmethod
    async def record(self, ref: MemoryRef) -> MemoryRecord | None:
        """按精确版本读取记忆记录，缺失时返回 None；调用方负责鉴权。"""

    @overload
    async def current(self, ref: MemoryRef) -> MemoryRef | None: ...
    @overload
    async def current(self, ref: SourceRef) -> SourceRef | None: ...
    @abstractmethod
    async def current(self, ref: Ref) -> Ref | None:
        """按对象标识查找当前版本，含撤回版本；对象不存在时返回 None。"""

    @abstractmethod
    async def resolve_active(
        self, access: ReadScope, refs: Sequence[Ref], *, historical: bool = False,
        unregistered: frozenset[SourceRef] = frozenset(),
    ) -> Sequence[Ref]:
        """同一快照内检查空间、指定版本和当前头。历史模式仅允许最近一次撤回之后的版本。

        unregistered 仅标记本次外部回读时未登记的临时来源，要求在快照中仍无当前头。
        """

    @abstractmethod
    async def restriction_refs(self, access: ReadScope) -> Sequence[MemoryRef]:
        """仅返回有效空间中声明使用限制的当前未撤回版本，不能按候选白名单截断。"""

    @abstractmethod
    async def candidates(self, access: ReadScope, *, allowed_refs: frozenset[Ref] | None = None) -> Sequence[Ref]:
        """枚举当前版本引用。指定精确引用时只返回其中当前可读、未撤回的版本。"""

    async def memory_headers(
        self, access: ReadScope, *, layer: str = "", allowed_refs: frozenset[Ref] | None = None,
    ) -> Sequence[tuple[MemoryRef, str, str]]:
        """读取目录所需的当前记忆头。标题交付前仍须通过引擎的来源和使用限制检查。"""
        rows = []
        for ref in await self.candidates(access, allowed_refs=allowed_refs):
            if not isinstance(ref, MemoryRef):
                continue
            record = await self.record(ref)
            if record and not record.withdrawn and (not layer or layer == record.layer):
                rows.append((ref, str(record.layer), record.title))
        return rows

    @abstractmethod
    async def search_claims(
        self, access: ReadScope, query: ClaimQuery, limit: int = 40
    ) -> Sequence[MemoryRef]:
        """查询指定谓词的当前未撤回记忆，最多返回 limit 个版本引用。

        subject、qualifiers 和 text_value 在截断前应用。text_value 只匹配同值的 JSON 字符串。
        """

    @abstractmethod
    async def facts_from_source(
        self, access: ReadScope, source: SourceRef, limit: int, *, allowed_refs: frozenset[Ref] | None = None,
    ) -> Sequence[MemoryRef]:
        """按直接引用的精确来源版本查找当前单断言事实。先检查范围和白名单，再按提交时间截断。"""

    @abstractmethod
    async def changes(self, space: SpaceRef, after: int, limit: int) -> Sequence[ChangeEvent]:
        """按序号升序读取指定空间中严格晚于 after 的事件，最多返回 limit 条。"""

    @abstractmethod
    async def changes_before(self, space: SpaceRef, before: int, limit: int) -> Sequence[ChangeEvent]:
        """返回本空间严格早于 before 的最近 limit 条变更，按序号倒序，不移动消费进度。"""

    @abstractmethod
    async def receipt(self, space: SpaceRef, operation_id: str) -> CommitReceipt | None:
        """按空间与操作标识查询已提交回执，尚未提交时返回 None。"""

    @abstractmethod
    async def offset(self, space: SpaceRef, consumer_id: str) -> int:
        """返回该消费者在指定空间最后提交的序号，首次消费从 0 开始。"""

    @abstractmethod
    async def advance(self, space: SpaceRef, consumer_id: str, expected: int, seq: int) -> None:
        """仅当现有偏移等于 expected 时推进至 seq，冲突或回退时拒绝写入。"""

    @abstractmethod
    async def close(self) -> None:
        """释放此存储持有的连接和其他资源。"""


class MemoryFileStore(ABC):
    """保存不可变记忆正文；语义记录持有该存储返回的对象键和内容摘要。"""

    @abstractmethod
    async def put_immutable(self, content: str) -> tuple[str, str]:
        """保存不可变正文，返回可用于回读的 (对象键, 内容摘要)。"""

    @abstractmethod
    async def read(self, key: str, digest: str) -> str:
        """根据对象键回读正文，并在返回前核对预期摘要。"""


class SourceProvider(ABC):
    """由宿主实现的来源适配器，可声明连接、对象定位和证据片段的参数模型。"""

    provider_id: ClassVar[str]
    config_model: ClassVar[type | None] = None
    locator_model: ClassVar[type | None] = None
    selector_model: ClassVar[type | None] = None

    @staticmethod
    def _validate(model: type | None, value: dict[str, JSON]) -> None:
        if model is None:
            return
        if hasattr(model, "model_validate"):
            model.model_validate(value)
        else:
            model(**value)

    def validate_connection(self, config: dict[str, JSON]) -> None:
        """校验插件自己的连接配置。"""
        self._validate(self.config_model, config)

    def validate_locator(self, locator: dict[str, JSON]) -> None:
        """校验插件自己的对象定位参数。"""
        self._validate(self.locator_model, locator)

    def validate_selector(self, selector: dict[str, JSON]) -> None:
        """按插件声明的片段定位模型校验参数，未声明时拒绝片段定位。"""
        if self.selector_model is None:
            raise ValueError("This source provider has no selector contract")
        self._validate(self.selector_model, selector)

    @abstractmethod
    async def read_many(
        self,
        connection: SourceConnection,
        refs: Sequence[Source],
        access: ReadScope,
    ) -> Sequence[SourceReadResult]:
        """同一连接、同一只读空间内批量回读。每个请求引用恰有一个结果，顺序不限。

        每项单独返回读取状态。成功时附正文和实际版本。
        """


class QueryableSourceProvider(SourceProvider):
    """可直接在来源侧发现证据；普通按键读取的提供方继续实现 SourceProvider。"""

    query_model: ClassVar[type | None] = None

    def validate_query(self, parameters: Mapping[str, JSON]) -> None:
        """具名参数由适配器声明；无参数模型的提供方只接收自然语言查询。"""
        if parameters and self.query_model is None:
            raise ValueError("Source provider does not accept query parameters")
        self._validate(self.query_model, dict(parameters))

    async def read_many(
        self, connection: SourceConnection, refs: Sequence[Source], access: ReadScope,
    ) -> Sequence[SourceReadResult]:
        """仅支持当场查询的来源无法按旧引用重读；支持版本读取的适配器覆盖此方法。"""
        return [SourceReadResult(source.ref, ReadStatus.UNAVAILABLE) for source in refs]

    @abstractmethod
    async def search(
        self, connection: SourceConnection, request: SourceQuery, access: ReadScope,
        query: str, limit: int,
    ) -> Sequence[Source]:
        """按当前主体在来源端授权并排序，返回至多 limit 条带定位信息的结果。"""


class EmbeddingModel(ABC):
    """将正文分块和查询转换到同一向量空间，供索引与检索共用。"""

    @abstractmethod
    async def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        """依次返回非空、模长有限的向量，同一索引的维度须一致。"""

    async def embed_query(self, text: str) -> Sequence[float]:
        """编码查询；使用不同查询前缀的嵌入模型可专门实现。"""
        (vector,) = await self.embed([text])
        return vector


class VectorIndex(ABC):
    """保存按证据版本分块的向量，并在已授权空间中检索候选。"""

    # 已知索引维度时提供给引擎，在替换旧版本前核对整批编码。后端仍须约束并发写入。
    dimension: int | None = None

    @property
    def consumer_id(self) -> str:
        """持久索引实现应绑定实际对应的索引代际。"""
        return "vector:index"

    async def has_chunks(self, access: ReadScope) -> bool:
        """利用低成本的探测跳过空空间检索。只有能确认请求范围为空时才返回 False。"""
        return True

    @abstractmethod
    async def upsert(self, chunk: VectorChunk) -> None:
        """按版本引用和块序号写入或替换向量，使同一分块可重复同步。"""

    @abstractmethod
    async def remove(self, ref: Ref) -> None:
        """删除指定版本的全部分块，保留同一对象其他版本的数据。"""

    async def apply_change(self, previous: Ref | None, chunks: Sequence[VectorChunk]) -> None:
        """应用单条变更的全部分块。持久后端可将删旧和写新合并成一个事务。"""
        if previous is not None:
            await self.remove(previous)
        for chunk in chunks:
            await self.upsert(chunk)

    @abstractmethod
    async def search(
        self, access: ReadScope, embedding: Sequence[float], limit: int,
        *, allowed: frozenset[Ref] | None = None,
    ) -> Sequence[Candidate]:
        """先取可读空间与 allowed 的交集，再按相关性取至多 limit 个版本。None 表示不限制版本。"""


class Retriever(ABC):
    """一条召回通道，返回待引擎回读和核验的候选引用。"""

    @abstractmethod
    async def search(self, access: ReadScope, query: str, limit: int) -> Sequence[Candidate]:
        """在可读空间内按本通道的相关性顺序返回至多 limit 个候选。"""


    async def search_scoped(
        self, access: ReadScope, query: str, limit: int, allowed: frozenset[Ref] | None,
    ) -> Sequence[Candidate]:
        """后端可直接下推可见集。仅有 Top-K 接口时，逐步扩大窗口直到填满或耗尽。"""
        if allowed is None:
            return await self.search(access, query, limit)
        if not allowed:
            return ()
        size = limit
        while True:
            rows = await self.search(access, query, size)
            visible = [row for row in rows if row.ref in allowed]
            if len(rows) < size or len(visible) >= min(limit, len(allowed)):
                return visible[:limit]
            size *= 2


class Chunker(ABC):
    """定义证据写入向量索引之前的分块方式。"""

    @abstractmethod
    async def chunks(self, evidence: Evidence) -> Sequence[TextChunk]:
        """返回原文非空切片，正文须等于原文区间；可提供独立的向量检索上下文。"""


class CandidateFusion(ABC):
    """把多个召回通道各自的排名合并为带分数的候选引用。"""

    @abstractmethod
    async def fuse(
        self, query: str, channels: Sequence[Sequence[Candidate]]
    ) -> Sequence[Candidate]:
        """引用去重、分数有限，区间须来自同版本输入。仅已有全文候选的版本可返回空区间元组。"""

    async def fuse_rounds(
        self, rounds: Sequence[tuple[str, Sequence[Sequence[Candidate]]]],
    ) -> Sequence[Candidate]:
        """每轮包含查询及其可见通道。默认对所有通道做一次融合，插件可改为按轮组合。"""
        return await self.fuse(rounds[0][0], tuple(channel for _, group in rounds for channel in group))


class PassageFilter(ABC):
    """在通过使用限制的原文区间内筛选片段。调用模型的策略必须声明 uses_model。"""

    uses_model = False

    @abstractmethod
    async def select(
        self, query: str, passages: Mapping[Ref, tuple[TextChunk, ...]],
    ) -> Mapping[Ref, tuple[TextSpan, ...]] | None:
        """返回原文绝对坐标。省略引用即丢弃，空映射不交付，None 保留原候选。

        covers_source 表示切片覆盖召回会话已核验的整份正文。source_chars 如有设置，
        提供该正文长度，供分阶段筛选沿用同一来源尺度。可选区间仍以输入切片为准。
        """


class SpanContext(ABC):
    """在授权的周边文本窗口内保留原引文，按合适的边界收窄上下文。"""

    @abstractmethod
    def narrow(self, window: str, anchor: TextSpan) -> TextSpan:
        """同步返回窗口内的字符坐标，完整包含 anchor。"""


class SpanSelector(ABC):
    """在已命中的原文区间分配预算。使用模型的策略须声明 uses_model。"""

    uses_model = False

    @abstractmethod
    async def select(
        self,
        query: str,
        candidates: Sequence[Evidence],
        matches: Mapping[Ref, tuple[TextSpan, ...]],
        budget: int,
        limit: int,
        *, cost: Callable[[Evidence, int], int],
    ) -> Mapping[Ref, tuple[TextSpan, ...]]:
        """为每个已有区间的引用返回非空子集。cost 按投影证据与零基位置计算交付成本。"""


class PairScorer(ABC):
    """对查询与候选正文逐对计算相关性分数，适配预训练重排模型。"""

    @abstractmethod
    async def score(self, query: str, texts: Sequence[str]) -> Sequence[float]:
        """按输入顺序返回有限实数，越大表示相关性越高。"""


class Ranker(ABC):
    """使用模型时声明 uses_model。include_unranked 决定模型不可用时能否交付初排。"""

    uses_model = False
    include_unranked = False

    @abstractmethod
    async def rank(
        self, query: str, candidates: Sequence[Evidence], budget: int
    ) -> Sequence[Evidence]:
        """按优先级从输入证据中选取结果，正文总长度受 budget 字符数约束。"""

    async def rank_scoped(
        self, access: ReadScope, query: str, candidates: Sequence[Evidence], budget: int,
    ) -> Sequence[Evidence]:
        """需要批量回读定位信息的重排器可使用本次请求的只读范围。"""
        return await self.rank(query, candidates, budget)


class ClaimQueryPlanner(ABC):
    """将自然语言问题转换为语义存储可执行的结构化断言条件。"""

    @abstractmethod
    async def plan(self, access: ReadScope, query: str) -> Sequence[ClaimQuery]:
        """为本次请求生成结构化查询条件，无适用条件时返回空序列。"""


class EvidenceExpander(ABC):
    """根据已通过使用限制的证据提出补充引用，交由引擎回读并复核。"""

    @abstractmethod
    async def expand(
        self, access: ReadScope, query: str, candidates: Sequence[Evidence], *, allowed_refs: frozenset[Ref] | None,
    ) -> Sequence[Expansion]:
        """补充本次可见引用。每项指定输入锚点，可声明需要保持有效的有序中间版本。"""


class EligibilityPolicy(ABC):
    """按已生效的自然语言限制筛选证据。调用模型的实现必须声明 uses_model。"""

    uses_model = False

    @abstractmethod
    async def filter(
        self,
        access: ReadScope,
        query: str,
        candidates: Sequence[Evidence],
        restrictions: Sequence[UseRestriction],
    ) -> Sequence[Evidence]:
        """从输入证据中返回符合使用限制的子集，保留原始版本引用。"""


class SpaceProcessor(ABC):
    """在一个已授权空间中执行具名任务，任务逻辑由插件实现。"""

    event_names: tuple[str, ...] = ()
    consumes_layers: tuple[str, ...] = ()
    produces_layers: tuple[str, ...] = ()

    def consumer_id(self, name: str) -> str:
        """返回该实例持久化消费进度的稳定标识。"""
        return "processor:" + name

    @abstractmethod
    async def run(
        self, engine: MemoryEngine, access: AccessContext, space: SpaceRef, name: str
    ) -> Sequence[CommitReceipt]:
        """在核心事务和授权接口上运行，返回本次提交的修订。"""


class RecallStrategy(ABC):
    """召回策略负责组织候选；核心会话执行权限、证据和结果校验。"""

    @abstractmethod
    async def recall(self, session: RecallSession) -> Sequence[Evidence]:
        """使用当前召回会话读取并排列证据。"""

    @property
    def consumer_ids(self) -> tuple[str, ...]:
        """声明召回策略所维护的持久索引消费标识。"""
        return ()

    async def sync_index(
        self, engine: MemoryEngine, access: AccessContext, space: SpaceRef, *, through_seq: int | None = None,
    ) -> None:
        """同步空间索引。指定序号时消费至该事件，空值允许追赶全部待处理变更。"""


class AccessResolver(ABC):
    """由宿主把请求映射为可信主体和获准读写的空间集合。"""

    @abstractmethod
    async def resolve(self, request: object) -> ReadScope:
        """在可信入口取授权与业务选择的交集。写请求可返回 AccessContext。"""


class ModelOutputLimitError(ValueError):
    """模型触及输出上限，未能返回可用的完整响应。"""


class Model(ABC):
    """为提炼和策略插件提供异步文本生成能力，模型及客户端由宿主选择。"""

    def is_temporarily_unavailable(self, error: Exception) -> bool:
        """识别调用模型时的短暂故障，供可选在线步骤决定是否降级。"""
        return isinstance(error, (ConnectionError, TimeoutError))

    @abstractmethod
    async def complete(self, system: str, prompt: str) -> str:
        """按系统指令和用户提示生成完整响应文本，输出结构由调用插件解释。"""

    async def complete_json(self, system: str, prompt: str, *, schema: dict[str, object]) -> JSON:
        """生成声明的 JSON 结构。适配器确认响应因输出上限无法使用时可抛出 ModelOutputLimitError。"""
        return json.loads(await self.complete(system, prompt))
