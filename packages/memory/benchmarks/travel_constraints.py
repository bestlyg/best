"""从当前请求绑定行程目标的位置，保留包含比较条件的完整原话。"""

import json
import re

from travel_final_step import final_response_request


CONSTRAINT_REQUEST = "constraint_request"
PLAN_MAX_TOKENS = 2048
FIELDS = {
    "breakfast": ("breakfast",),
    "lunch": ("lunch",),
    "dinner": ("dinner",),
    "accommodation": ("accommodation", "stay", "lodging", "hotel"),
    "attraction": ("attraction", "attractions", "sightseeing"),
    "transportation": ("transportation", "flight", "flights", "driving", "transport"),
    "current_city": ("city", "cities"),
}
ORDINALS = {word: index for index, word in enumerate(
    ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"), 1,
)}
DAY_MARKER = re.compile(
    r"\bday\s+([1-9][0-9]*)\b|\b(" + "|".join(ORDINALS) + r")[ -]+day\b",
    re.IGNORECASE,
)
PLAN_INSTRUCTION = (
    'Find the current traveler’s explicit day-by-day instructions. Return only {"targets": '
    '[{"day": 1, "field": "lunch", "scope": "verbatim words from the request"}]}. '
    "Use only the current request, never expand references to other travelers into new targets. "
    "The quote must start at the beginning of a line and end once it identifies the "
    "target day and field, before any description of another traveler or another day. "
    f"Use these field names: {', '.join(FIELDS)}. "
    'If no explicit day and field can be located, return {"targets": []}.'
)
PLAN_USE = (
    "This index identifies the current user's explicit day and field requests. Check each complete quote in "
    "its original context. Resolve any references to earlier travelers using the evidence already provided. "
    "Apply the user's instructions to the named day and field and keep other details where appropriate."
)
PLAN_SCHEMA = {
    "type": "object", "required": ["targets"], "additionalProperties": False,
    "properties": {"targets": {"type": "array", "items": {
        "type": "object", "required": ["day", "field", "scope"], "additionalProperties": False,
        "properties": {"day": {"type": "integer", "minimum": 1},
                       "field": {"type": "string", "enum": list(FIELDS)}, "scope": {"type": "string"}},
    }}},
}


def extraction_request(query, model):
    """首阶段只接收当前请求，没有工具上下文、底稿和评估标签。"""
    return {
        "model": model, "temperature": 0.0, "top_p": 1,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "travel_constraint_targets", "strict": True, "schema": PLAN_SCHEMA,
        }},
        "messages": [{"role": "system", "content": PLAN_INSTRUCTION}, {"role": "user", "content": query}],
    }


def parse_targets(query, response):
    """仅接受能绑定到唯一原文开头的、显式有日期及字段的提案。"""
    try:
        decoded = json.loads(response)
    except json.JSONDecodeError:
        return [], {"status": "invalid_json"}
    if not isinstance(decoded, dict) or decoded.keys() != {"targets"} or not isinstance(decoded["targets"], list):
        return [], {"status": "invalid_shape"}
    paragraphs = tuple(part.strip() for part in re.split(r"\r?\n[ \t]*\r?\n", query) if part.strip())
    retained = {}
    for item in decoded["targets"]:
        if not isinstance(item, dict) or item.keys() != {"day", "field", "scope"}:
            continue
        day, field, scope = item["day"], item["field"], item["scope"]
        if type(day) is not int or not isinstance(field, str) or field not in FIELDS or not isinstance(scope, str):
            continue
        if not scope or not scope.strip():
            continue
        starts = re.compile(r"^[ \t]*" + re.escape(scope), re.MULTILINE)
        matches = [paragraph[m.start():].lstrip() for paragraph in paragraphs for m in starts.finditer(paragraph)]
        when = DAY_MARKER.search(scope)
        # 只接受首个日期的数值，避免把比较对象中的日期倒填成当前目标。
        if len(matches) != 1 or not when or (int(when[1]) if when[1] else ORDINALS[when[2].lower()]) != day:
            continue
        if not any(re.search(rf"(?<!\w){name}(?!\w)", scope, re.I) for name in FIELDS[field]):
            continue
        retained[day, field, matches[0]] = {"day": day, "field": field, "requirement": matches[0]}
    targets = list(retained.values())
    return targets, {"status": "verified", "proposed": len(decoded["targets"]), "retained": len(targets)}


def constraint_response_request(request, targets):
    """只用核验过的完整要求索引提示原终答，其余原生证据保持原样。"""
    original = final_response_request(request)
    if not targets:
        return original
    material = f"{PLAN_USE}\n{json.dumps(targets, ensure_ascii=False)}"
    return {**original, "messages": [*original["messages"][:-1], {"role": "user", "content": material},
                                    original["messages"][-1]]}
