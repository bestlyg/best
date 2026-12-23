"""从已授权候选补交与当前观察或宿主指定证据缺口有关的原文。"""

from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import fsum, log1p

from ...models import Evidence, SourceRef
from ...ports import SemanticStore
from ...recall_session import CompositionDecision, RecallRequest
from ...text import contains_term, project_spans, terms, text_selector_span
from .composition import EvidenceComposer


def _content_terms(text: str) -> set[str]:
    """长词和汉字可作线索，纯数字位置和短拉丁功能词的区分度不足。"""
    return {term for term in terms(text) if not term.isdecimal() and (len(term) >= 3 or not term.isascii())}


class ObservationApplicability(ABC):
    """根据本次可见状态判断历史观察是否适合参与补证。"""

    @abstractmethod
    def allows(self, request: RecallRequest, locator: Mapping[str, object]) -> bool:
        """只检查当前请求和已授权来源的定位元数据。在线判断应为本地计算。"""


@dataclass(frozen=True, slots=True)
class ObservationComposeConfig:
    """选择补证的请求属性和允许替换时的保护前缀。"""

    state_attribute: str = "current_observation"
    baseline_attribute: str = "initial_observation"
    goal_attribute: str = "observation_goal"
    protected_chars: int | None = None
    need_attribute: str | None = None
    applicability_attribute: str | None = None

    def __post_init__(self) -> None:
        keys = (self.state_attribute, self.baseline_attribute, self.goal_attribute)
        if self.need_attribute is not None:
            keys = (*keys, self.need_attribute)
        if self.applicability_attribute is not None:
            keys = (*keys, self.applicability_attribute)
        if any(not isinstance(key, str) or not key.strip() for key in keys):
            raise ValueError("Observation attributes require nonempty names")
        if len(set(keys)) != len(keys):
            raise ValueError("Observation attributes must be distinct")
        if self.protected_chars is not None and (type(self.protected_chars) is not int or self.protected_chars < 0):
            raise ValueError("Protected observation prefix must be a nonnegative integer")


class ObservationComposer(EvidenceComposer):
    """追加一条精确历史观察，必要时仅替换一条宿主明确标记的尾部原文。"""

    def __init__(
        self, config: ObservationComposeConfig, store: SemanticStore, delegate: EvidenceComposer,
        applicability: ObservationApplicability | None = None,
    ) -> None:
        self.config = config
        self.store = store
        self.delegate = delegate
        self.applicability = applicability

    async def compose(self, request: RecallRequest, ranked: Sequence[Evidence]) -> Sequence[Evidence]:
        selected = tuple(await self.delegate.compose(request, ranked))
        attributes = request.attributes or {}
        applicability_key = self.config.applicability_attribute
        applicability = attributes.get(applicability_key) if applicability_key is not None else None
        if applicability_key is not None and applicability is None:
            return selected
        need = None
        if self.config.need_attribute is not None:
            need = attributes.get(self.config.need_attribute)
            if not need:
                return selected
        else:
            state = attributes.get(self.config.state_attribute)
            if not state:
                return selected
            novel = _content_terms(state) - _content_terms(attributes.get(self.config.baseline_attribute, request.query))
            goal = _content_terms(attributes.get(self.config.goal_attribute, request.query))
            if not novel or not goal:
                return selected

        retained = {item.ref for item in selected}
        candidates = {
            item.ref: (pos, item) for pos, item in enumerate(ranked, 1)
            if item.ref not in retained and isinstance(item.ref, SourceRef)
            and not (item.spans or item.delivery_group or item.request_only)
            and request.access.permits(item.ref, request.allowed_refs)
        }
        if not candidates:
            return selected
        cited = {source for item in selected for source in item.sources if source != item.ref}
        cited.update(link.source for item in selected for link in item.source_selectors if link.source != item.ref)
        costs = [request.cost(item, i) for i, item in enumerate(selected)]
        removable = {}
        offset = 0
        for i, (item, cost) in enumerate(zip(selected, costs, strict=True)):
            if (self.config.protected_chars is not None and offset >= self.config.protected_chars
                    and isinstance(item.ref, SourceRef) and item.ref not in cited
                    and not (item.spans or item.delivery_group or item.request_only)):
                removable[i] = item.ref
            offset += cost
        locators = await self.store.source_locators(
            request.access, (*candidates, *removable.values()), current_only=not request.historical,
        )

        frequency: Counter[str] = Counter()
        supporting = 0
        matches = []
        for ref, (rank, item) in candidates.items():
            locator = locators.get(ref, {})
            if applicability_key is not None and locator.get(applicability_key) != applicability:
                continue
            if self.applicability is not None and not self.applicability.allows(request, locator):
                continue
            declared = locator.get("observation_spans", (locator.get("observation_span"),))
            if not isinstance(declared, (list, tuple)):
                continue
            for span_data in declared:
                try:
                    span = text_selector_span(span_data) if isinstance(span_data, Mapping) else None
                except ValueError:
                    continue
                if span is None or span.end_char > len(item.text):
                    continue
                excerpt = item.text[span.start_char:span.end_char]
                if need:
                    if contains_term(excerpt, need, ignore_case=True):
                        matches.append((rank, item, span, set(), set()))
                    continue
                words = _content_terms(excerpt)
                relevant = goal & words
                if not relevant:
                    continue
                supporting += 1
                frequency.update(words)
                if shared := novel & words:
                    matches.append((rank, item, span, relevant, shared))
        if not matches:
            return selected

        def weight(words: set[str]) -> float:
            return fsum(log1p(supporting / frequency[word]) for word in words)

        # 删除一个条目会改变其后各项的实际布局费用。每个位置的费用可供所有候选复用。
        replaceable = {index for index, ref in removable.items() if (
            (locator := locators.get(ref, {})).get("observation_displaceable") is True
            and not {"pair_role", "observation_span", "observation_spans"}.intersection(locator)
        )}
        replacement_budgets = []
        if replaceable and len(selected) <= request.limit:
            shifted = 0
            for i in range(len(selected) - 1, min(replaceable) - 1, -1):
                if i in replaceable:
                    replacement_budgets.append((i, request.budget - offset + costs[i] - shifted))
                if i:
                    shifted += request.cost(selected[i], i - 1) - costs[i]

        # 同分沿用原排序。较高分的摘录超预算时，继续检查下一条。
        if not need:
            matches.sort(key=lambda match: weight(match[3]) * weight(match[4]), reverse=True)
        for rank, item, span, _, _ in matches:
            quote = project_spans(item, (span,))
            quote_cost = request.cost(quote, len(selected))
            remaining = request.budget - offset - quote_cost
            if len(selected) < request.limit and remaining >= 0:
                proposed, removed_at = (*selected, quote), None
                break
            if replacement_budgets:
                replacement_cost = request.cost(quote, len(selected) - 1)
                if replacement := next(((index, budget) for index, budget in replacement_budgets
                                        if replacement_cost <= budget), None):
                    removed_at, budget = replacement
                    remaining = budget - replacement_cost
                    proposed = (*selected[:removed_at], *selected[removed_at + 1:], quote)
                    break
        else:
            return selected
        if observe := request.composition:
            attempt = request.next_composition_attempt() if request.next_composition_attempt else None
            if removed_at is not None:
                dropped = selected[removed_at]
                observe(CompositionDecision(removed_at + 1, dropped.layer, 1, "observation_replaced_source", remaining,
                                            costs[removed_at], attempt=attempt), dropped.ref)
            observe(CompositionDecision(rank, quote.layer, 1, "observation_supplemented", remaining,
                                        request.cost(quote, len(proposed) - 1), attempt=attempt), quote.ref)
        return proposed
