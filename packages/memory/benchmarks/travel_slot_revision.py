"""在冻结行程上验证日期和字段明确的最小补丁。"""

import json
import re

from travel_final_step import final_response_request


SLOT_REVISION = "slot_revision"
EDITABLE_FIELDS = frozenset({
    "current_city", "transportation", "breakfast", "attraction", "lunch", "dinner", "accommodation",
})
INSTRUCTION = (
    'Return only a JSON object {"edits": [{"day": 1, "field": "lunch", "value": "...", "evidence": "..."}]}. '
    "Use this shape to correct the draft for the current user's request. "
    "For each correction choose the existing day and field, and give the complete replacement text for that field. "
    "Briefly quote the exact identifying text copied from one user message or tool result as evidence. "
    "The quote may contain a complete tool row if it includes the exact name at the start of the replacement. "
    "Keep all other fields unchanged. "
    'Return {"edits": []} if no correction is supported.'
)


def slot_revision_request(request, draft):
    """同一原文证据及终答草稿，要求模型只提出已指定位置的变更。"""
    terminal = final_response_request(request)
    return {**terminal, "messages": [*terminal["messages"], {"role": "assistant", "content": draft},
                                    {"role": "user", "content": INSTRUCTION}]}


def normalized(text):
    """将表格对齐空白与大小写差异从字面证据核对中排除。"""
    return " ".join(text.casefold().split())


def apply_slot_revision(draft, response, messages, parse):
    """只应用有原文依据且能无歧义回读的补丁。失败时保留已提交的草稿。"""
    try:
        payload = json.loads(response)
    except json.JSONDecodeError:
        return draft, {"status": "invalid_json"}
    if not isinstance(payload, dict) or payload.keys() != {"edits"} or not isinstance(payload["edits"], list):
        return draft, {"status": "invalid_shape"}
    edits = payload["edits"]
    days = parse(draft)
    if not days or len(days) != len({day["day"] for day in days}):
        return draft, {"status": "ambiguous_draft", "proposed": len(edits)}
    original = {day["day"]: day for day in days}
    changes = {}
    evidence = [normalized(m["content"]) for m in messages if m["role"] in {"user", "tool"}]
    for edit in edits:
        if not isinstance(edit, dict) or edit.keys() != {"day", "field", "value", "evidence"}:
            return draft, {"status": "invalid_edit", "proposed": len(edits)}
        day, field, value, quote = (edit[k] for k in ("day", "field", "value", "evidence"))
        if (type(day) is not int or day not in original or not isinstance(field, str) or field not in EDITABLE_FIELDS
                or not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value
                or not isinstance(quote, str) or not any(c.isalnum() for c in quote)):
            return draft, {"status": "invalid_edit", "proposed": len(edits)}
        if (day, field) in changes:
            return draft, {"status": "duplicate_target", "proposed": len(edits)}
        quoted = normalized(quote)
        match = re.compile(rf"(?<!\w){re.escape(quoted)}(?!\w)")
        label, separator, _ = normalized(value).partition(",")
        # 替换正文可能带地点，工具依据往往还带评分和价格。先核验整段引文，再核验名称交叉出现。
        label_in_row = (separator and any(c.isalnum() for c in label) and
                        re.search(rf"(?<!\w){re.escape(label.rstrip())}(?!\w)", quoted))
        if not (match.search(normalized(value)) or label_in_row) or not any(match.search(text) for text in evidence):
            return draft, {"status": "unsupported_edit", "proposed": len(edits)}
        changes[day, field] = value.strip()
    revised = [dict(day, **{field: value for (idx, field), value in changes.items() if idx == day["day"]})
               for day in days]
    applied = sum(original[day].get(field) != value for (day, field), value in changes.items())
    if not applied:
        return draft, {"status": "unchanged", "proposed": len(edits), "applied": 0}
    text = "\n\n".join("\n".join(
        [f"Day {day['day']}:", *(f"{key}: {value}" for key, value in day.items() if key != "day")],
    ) for day in revised)
    if parse(text) != revised:
        return draft, {"status": "changed_structure", "proposed": len(edits)}
    return text, {"status": "applied", "proposed": len(edits), "applied": applied}
