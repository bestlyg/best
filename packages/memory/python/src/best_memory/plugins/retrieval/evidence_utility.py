"""在固定预算内优先加入与当前任务相关、能补充已选内容的证据。"""

from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import islice
from math import fsum, isfinite, log

from ...models import Evidence, SourceRef
from ...recall_session import RecallRequest
from ...text import terms
from .composition import BudgetComposer, CompositionConfig


@dataclass(frozen=True)
class EvidenceUtilityConfig(CompositionConfig):
    """限制重选窗口，控制新增查询词、内容重合及正文费用的相对权重。"""

    lookahead: int = 24
    novelty_weight: float = 0.35
    overlap_weight: float = 0.15
    cost_weight: float = 0.10
    provenance_weight: float = 0.05
    query_specificity: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.lookahead) is not int or self.lookahead < 1:
            raise ValueError("Evidence utility lookahead must be positive")
        weights = (self.novelty_weight, self.overlap_weight, self.cost_weight, self.provenance_weight)
        if any(type(weight) not in (int, float) or not isfinite(weight) or weight < 0 for weight in weights):
            raise ValueError("Evidence utility weights must be finite and nonnegative")
        if self.balance_layers:
            raise ValueError("Evidence utility cannot be combined with layer balancing")
        if type(self.query_specificity) is not bool:
            raise ValueError("Query specificity requires a boolean")


class EvidenceUtilityComposer(BudgetComposer):
    """在小窗口内按相关性及边际信息重选，复用预算、来源覆盖和决策追踪。"""

    def __init__(self, config: EvidenceUtilityConfig):
        super().__init__(config)
        self.utility = config

    def _first_pass(
        self, request: RecallRequest, ranked: Sequence[Evidence], selected: Sequence[Evidence],
    ) -> Iterator[Evidence]:
        query = set(terms(request.query))
        # 保留显式交付组的既定候选顺序。授权、使用限制与交付完整性继续由核心核验。
        if not query or any(item.delivery_group for item in ranked):
            yield from ranked
            return

        cfg = self.utility

        def features():
            for rank, item in enumerate(ranked):
                body, title = frozenset(terms(item.text)), frozenset(terms(item.title))
                hits = query.intersection(body) | query.intersection(title)
                # 每条候选的字符费用和出处在进入窗口后不会变化。
                cost = cfg.cost_weight * min(len(item.text) / request.budget, 1.0)
                provenance = cfg.provenance_weight * (isinstance(item.ref, SourceRef) or bool(item.sources))
                yield rank, item, body, title, hits, max(len(body), 1), cost, provenance

        candidates = features()
        weights = dict.fromkeys(query, 1.0)
        if cfg.query_specificity:
            available = tuple(candidates)
            counts = Counter(term for _, _, _, _, hits, _, _, _ in available for term in hits)
            weights = {term: 1.0 + log((len(available) + 1) / (frequency + 1))
                       for term, frequency in counts.items()}
            candidates = iter(available)
        total_weight = fsum(weights.values()) or 1.0
        window = list(islice(candidates, cfg.lookahead))
        covered: set[str] = set()
        while window:
            first = window[0][0]
            missing = query.difference(covered)

            def score(entry):
                rank, _, body, _, hits, body_size, cost, provenance = entry
                prior = 1.0 / (1 + (rank - first) / cfg.lookahead)
                new_query = fsum(weights[term] for term in missing.intersection(hits)) / total_weight
                overlap = len(body.intersection(covered)) / body_size
                value = prior + cfg.novelty_weight * new_query - cfg.overlap_weight * overlap - cost + provenance
                return value, -rank

            chosen = max(window, key=score)
            window.remove(chosen)
            window.extend(islice(candidates, 1))
            _, item, body, title, _, _, _, _ = chosen
            accepted = len(selected)
            yield item
            # 补窗按追加顺序交付。只把实际保留的正文计为覆盖，不能把裁去的词排除在后续选材之外。
            if len(selected) > accepted:
                covered.update(terms(selected[-1].text) if cfg.fit_min_chars and selected[-1] is not item else body)
                covered.update(title)
