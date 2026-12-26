"""将宿主提供的完整 JSON 行按具名映射发布为独立事实。"""

from dataclasses import dataclass, field
from datetime import datetime

from ...models import ChangeEvent, MemoryRecord, MemoryRef, ReadScope, Revision, Source, SourceSelector, identity
from ...ports import SemanticStore
from ...text import json_object_fields
from .contracts import MemoryAtom, canonical_fact_conditions, validate_condition_aliases
from ..formation.contracts import Reviewer


@dataclass(frozen=True, slots=True)
class RowFactConfig:
    """一个连接提供一种行结构，字段名映射至同一主体下互不重复的谓词。"""

    connection_id: str
    subject_field: str
    predicates: dict[str, str]
    valid_from_field: str | None = None
    valid_until_field: str | None = None
    condition_fields: tuple[str, ...] = ()
    cite_fields: bool = False
    condition_aliases: dict[str, dict[str, str]] = field(default_factory=dict)

    def __post_init__(self):
        dates = [key for key in (self.valid_from_field, self.valid_until_field) if key is not None]
        if not isinstance(self.condition_fields, (tuple, list)) or any(
            not isinstance(name, str) or not name.strip() for name in self.condition_fields
        ) or len(set(self.condition_fields)) != len(self.condition_fields):
            raise ValueError("Expected distinct condition columns")
        if not self.predicates or any(
            not isinstance(name, str) or not name.strip()
            for name in (self.connection_id, self.subject_field, *self.predicates, *self.predicates.values(), *dates)
        ):
            raise ValueError("Invalid row fact mapping")
        if len(set(dates)) != len(dates):
            raise ValueError("Validity columns must be distinct")
        if len(set(self.predicates.values())) != len(self.predicates):
            raise ValueError("Duplicate predicate in row fact mapping")
        if type(self.cite_fields) is not bool:
            raise ValueError("Field citations require a boolean")
        object.__setattr__(self, "condition_fields", tuple(self.condition_fields))
        object.__setattr__(self, "condition_aliases", validate_condition_aliases(
            self.condition_aliases, self.condition_fields,
        ))


class RowFactReviewer(Reviewer):
    """只处理指定连接的完整行。行版本变化时连同未变字段一起换用新依据。"""

    copies_content = True
    produces_layers = ("fact",)

    def __init__(self, config: RowFactConfig, store: SemanticStore):
        self.config = config
        self.store = store
        self.context_fields = frozenset((config.subject_field, *config.condition_fields)).union(
            field for field in (config.valid_from_field, config.valid_until_field) if field is not None
        )
        self.fields = self.context_fields.union(config.predicates)

    @staticmethod
    def _time(row: dict, field: str | None) -> datetime | None:
        """不从入库时间推断有效期。显式 null 表示无界，配置了却缺失的列不能默认为无界。"""
        if field is None:
            return None
        if field not in row:
            raise ValueError("Missing fact validity column")
        value = row[field]
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Expected an ISO 8601 validity timestamp")
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            raise ValueError("Invalid fact validity timestamp") from None

    async def review(
        self, access: ReadScope, source: Source, event: ChangeEvent,
    ) -> tuple[Revision, ...]:
        cfg = self.config
        src = source.ref
        if src.connection_id != cfg.connection_id:
            return ()
        if not source.withdrawn:
            fields = json_object_fields(source.text or "", self.fields)
            row = {name: value for name, (value, _) in fields.items()}
            if not cfg.predicates.keys() <= fields.keys():
                raise ValueError("Expected a complete fact row")
            row_subject = row.get(cfg.subject_field)
            if not isinstance(row_subject, str) or not row_subject.strip():
                raise ValueError("Expected a nonempty fact row subject")
            subject = row_subject
            start = self._time(row, cfg.valid_from_field)
            end = self._time(row, cfg.valid_until_field)
            literal_conditions: dict[str, str] = {}
            for name in cfg.condition_fields:
                value = row.get(name)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError("Expected a nonempty string in each configured condition column")
                literal_conditions[name] = value
            conditions = canonical_fact_conditions(literal_conditions, cfg.condition_aliases)

        revisions: list[Revision] = []
        for column, predicate in cfg.predicates.items():
            key = identity("row-fact", src.connection_id, src.source_id, predicate)
            current = await self.store.current(MemoryRef(src.space, key, 1))
            version = current.version if current else 0
            prior = await self.store.record(current) if current else None
            ref = MemoryRef(src.space, key, version + 1)
            operation = identity("row-review", event.event_id, key)
            if source.withdrawn:
                if prior and not prior.withdrawn:
                    tombstone = MemoryRecord(ref, "fact", "", "", "", None, withdrawn=True)
                    revisions.append(Revision(tombstone, version, operation))
            elif not prior or prior.sources != (src,):
                selectors: tuple[SourceSelector, ...] = ()
                if cfg.cite_fields:
                    # 断言的上下文可能分布在多个列，引用覆盖能够核对整条断言的最短连续范围。
                    spans = [fields[name][1] for name in self.context_fields.union((column,))]
                    selectors = (SourceSelector(src, {
                        "start_char": min(span.start_char for span in spans),
                        "end_char": max(span.end_char for span in spans),
                    }),)
                atom = MemoryAtom(ref, subject, predicate, row[column], (src,), valid_from=start, valid_until=end,
                                  speaker=source.speaker, conditions=conditions, source_selectors=selectors,
                                  occurred_at=source.occurred_at)
                revisions.append(atom.revision(operation))
        return tuple(revisions)
