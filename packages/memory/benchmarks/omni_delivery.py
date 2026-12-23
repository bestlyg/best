"""用原始历史的坐标复现原生 Omni 上下文，回执不保存派生正文。"""

import json

from best_memory import Evidence, SourceRef
from best_memory.plugins.facts.contracts import MemoryAtom
from best_memory.plugins.facts.profile import profile_fact_ref
from best_memory.presets import PROFILE_PREDICATES
from best_memory.text import SPAN_SEPARATOR
from configured_candidate import reference


DELIVERY_RECIPE = "inline-profile-v2"
_CONDITION_SEPARATOR = "\nConditions: "


def render_context(items, budget, ordinal, *, ref_name=None):
    """按预算选取证据，再采用调用方指定的时序或 SDK 原有顺序。"""
    selected = []
    for item in items:
        line = f"{item.occurred_at.isoformat() if item.occurred_at else ''} {item.speaker}: {item.text}"
        if len(line) + 1 <= budget:
            selected.append((item, line))
            budget -= len(line) + 1
    ordered = selected if ordinal is None else sorted(selected, key=lambda pair: ordinal[pair[0].ref.source_id])
    refs = ([item.ref.source_id for item, _ in ordered] if ref_name is None
            else [ref_name(item.ref) for item, _ in ordered])
    return "\n".join(line for _, line in ordered), refs


def span_text(text, ranges):
    """使用同一半开区间和分隔符还原已交付片段。"""
    parts = []
    previous = -1
    for start, end in ranges:
        if type(start) is not int or type(end) is not int or not previous < start < end <= len(text):
            raise ValueError("Invalid evidence range")
        parts.append(text[start:end])
        previous = end
    if not parts:
        raise ValueError("Missing evidence range")
    return SPAN_SEPARATOR.join(parts)


def replay_evidence(recipe, space, history):
    """按原交付顺序还原已获准的原文区间和内置画像，供固定证据回放。"""
    items = []
    for index, (kind, source_id, ranges, *fact) in enumerate(recipe):
        _, _, occurred_at, speaker, text = history[source_id]
        source = SourceRef(space, "inline", source_id, "1")
        ref = source
        title = ""
        if kind in ("profile", "profile-span", "profile-span-conditioned"):
            category, quote, *scope = fact
            if (type(category) is not int or not 0 <= category < len(PROFILE_PREDICATES)
                    or (kind == "profile" and list(quote) != [0, len(text)])
                    or bool(scope) != (kind == "profile-span-conditioned")):
                raise ValueError("Invalid profile fact recipe")
            value = span_text(text, [quote])
            conditions = {}
            if scope:
                coordinates, = scope
                if not isinstance(coordinates, dict) or not coordinates:
                    raise ValueError("Invalid profile condition recipe")
                for key, interval in coordinates.items():
                    condition = span_text(text, [interval])
                    if not quote[0] <= interval[0] < interval[1] <= quote[1]:
                        raise ValueError("Profile condition is outside its confirmed quote")
                    conditions[key] = condition
            ref = profile_fact_ref(source, None if kind == "profile" else tuple(quote), conditions=conditions)
            title = PROFILE_PREDICATES[category]
            atom = MemoryAtom(ref, speaker, title, value, (source,), conditions=conditions)
            text = atom.revision("replay").record.content
        elif kind != "source" or fact:
            raise ValueError("Invalid source evidence recipe")
        items.append(Evidence(
            ref=ref, text=span_text(text, ranges), title=title, subject=speaker,
            speaker=speaker, occurred_at=occurred_at, score=-index,
            sources=(source,) if ref != source else (), layer="fact" if ref != source else None,
        ))
    return items


def replay_delivery(recipe, space, history, budget):
    """核对固定证据的最终顺序及实际交付预算。"""
    items = replay_evidence(recipe, space, history)
    context, refs = render_context(items, budget, None, ref_name=reference)
    if len(refs) != len(items) or len(set(refs)) != len(refs):
        raise ValueError("Delivered evidence order or budget differs")
    return context, refs


def delivery_recipe(hits, refs, context, space, history, budget):
    """仅登记可从冻结内联历史精确再现的交付。"""
    by_ref = {reference(hit.ref): hit for hit in hits}
    result = []
    for ref in refs:
        hit = by_ref[ref]
        if hit.request_only:
            return None
        ranges = ([(part.start_char, part.end_char) for part in hit.spans]
                  if hit.spans else [(0, len(hit.text))])
        scope = None
        if isinstance(hit.ref, SourceRef):
            source, kind, detail = hit.ref, "source", ()
        elif hit.layer == "fact" and hit.title in PROFILE_PREDICATES and len(hit.source_selectors) == 1:
            selector, = hit.source_selectors
            source = selector.source
            quote = selector.locator.get("start_char"), selector.locator.get("end_char")
            if hit.sources != (source,) or any(type(offset) is not int for offset in quote):
                return None
            if hit.ref == profile_fact_ref(source):
                kind = "profile"
            elif hit.ref == profile_fact_ref(source, quote):
                kind = "profile-span"
            else:
                # 只复放完整、可逐字核对条件的画像。部分正文继续走宿主已有的归档路径。
                if hit.spans or _CONDITION_SEPARATOR not in hit.text or source.source_id not in history:
                    return None
                try:
                    conditions = json.loads(hit.text.rsplit(_CONDITION_SEPARATOR, 1)[1])
                except json.JSONDecodeError:
                    return None
                if (not isinstance(conditions, dict) or not conditions
                        or any(not isinstance(value, str) or not value.strip() for value in conditions.values())
                        or hit.ref != profile_fact_ref(source, quote, conditions=conditions)):
                    return None
                original = history[source.source_id][4]
                scope = {}
                for key, value in conditions.items():
                    start = original.find(value, *quote)
                    if start == -1:
                        return None
                    scope[key] = [start, start + len(value)]
                kind = "profile-span-conditioned"
            detail = PROFILE_PREDICATES.index(hit.title), quote
        else:
            return None
        if (source != SourceRef(space, "inline", source.source_id, "1")
                or source.source_id not in history):
            return None
        if scope is not None:
            detail = (*detail, scope)
        result.append((kind, source.source_id, ranges, *detail))
    try:
        if replay_delivery(result, space, history, budget) == (context, refs):
            return result
    except ValueError:
        # 宿主可以用原引用交付改写或本次请求的正文，无法复原时继续只记摘要。
        pass
    return None
