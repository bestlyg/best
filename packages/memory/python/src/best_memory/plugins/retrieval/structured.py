"""在保留结构化来源的主要字段后，用剩余预算交付完整记录。"""

from collections.abc import Sequence
from dataclasses import dataclass

from ...models import Evidence, Ref, SourceRef, TextSpan
from ...recall_session import RecallRequest
from ...text import json_array_item_spans, json_object_fields, project_spans, terms
from .composition import BudgetComposer, EvidenceComposer
from .passages import JsonFieldConfig


@dataclass(frozen=True, slots=True)
class JsonRecordComposeConfig(JsonFieldConfig):
    """指定优先保留的顶层字段、补充记录数组及每来源的最大补充数。"""

    records_field: str = "records"
    max_records_per_source: int = 4

    def __post_init__(self) -> None:
        JsonFieldConfig.__post_init__(self)
        if (not isinstance(self.records_field, str) or not self.records_field.strip()
                or self.records_field in (*self.fields, *self.optional)):
            raise ValueError("The records array requires a distinct JSON field name")
        if type(self.max_records_per_source) is not int or self.max_records_per_source <= 0:
            raise ValueError("The maximum number of records must be positive")


class JsonRecordComposer(EvidenceComposer):
    """按正常排名保留主要字段，再按查询匹配补充整个记录和原文坐标。"""

    def __init__(self, config: JsonRecordComposeConfig):
        self.config = config
        self.required = frozenset(config.fields)
        self.names = (*config.fields, *config.optional, config.records_field)
        self.connections = None if config.connection_ids is None else frozenset(config.connection_ids)
        self.delegate = BudgetComposer()

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> tuple[Evidence, ...]:
        fields = []
        records: dict[Ref, tuple[Evidence, TextSpan, int]] = {}
        array = self.config.records_field
        for item in ranked:
            if (isinstance(item.ref, SourceRef) and not item.spans and not item.delivery_group
                    and (self.connections is None or item.ref.connection_id in self.connections)):
                try:
                    parsed = json_object_fields(item.text, self.names)
                except (ValueError, RecursionError):
                    parsed = {}
                if self.required <= parsed.keys() and array in parsed:
                    values, span = parsed[array]
                    if isinstance(values, list):
                        records[item.ref] = (item, span, len(values))
                        item = project_spans(item, tuple(span for name, (_, span) in parsed.items() if name != array))
            fields.append(item)

        selected = list(await self.delegate.compose(request, fields))
        if not records:
            return tuple(selected)
        remaining = request.budget - sum(request.cost(item, i) for i, item in enumerate(selected))
        if remaining <= 0:
            return tuple(selected)

        query_terms = set(terms(request.query))
        proposals = []
        for index, item in enumerate(selected):
            if item.ref not in records:
                continue
            original, array_span, count = records[item.ref]
            spans = json_array_item_spans(original.text, array_span, count)
            scores = [
                (len(query_terms.intersection(terms(original.text, span=span))), index, span)
                for span in spans
            ]
            scores.sort(key=lambda option: -option[0])
            proposals.extend(scores[:self.config.max_records_per_source])

        # 固定来源顺序和主要字段。增量预算按宿主对该位置的实际序列化成本计算。
        proposals.sort(key=lambda option: -option[0])
        for _, index, span in proposals:
            previous = selected[index]
            original, _, _ = records[previous.ref]
            spans = tuple(sorted((*previous.spans, span), key=lambda part: part.start_char))
            updated = project_spans(original, spans)
            increment = request.cost(updated, index) - request.cost(previous, index)
            if increment <= remaining:
                selected[index] = updated
                remaining -= increment
        return tuple(selected)
