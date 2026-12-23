"""原文分词与区间处理的公共实现。"""

from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from math import fsum, log
import json
import re

from dataclasses import replace

from .models import Evidence, JSON, SourceRef, SourceSelector, TextSpan


_TERM = re.compile(r"[a-z0-9]+|[\u3400-\u9fff]")
_SOURCE_BREAK = re.compile(r"\n|[。！？!?]|\.(?=\s)")
_SOURCE_INITIALLED_NAME = re.compile(
    r"\b(?:(?:[A-Z]\.[ \t]*)+[A-Z]\.[ \t]+[A-Z][a-z]+"
    r"|[A-Z]\.[ \t]+[A-Z][a-z]+[ \t]+[A-Z][a-z]+)\b"
)
_SOURCE_LIST_MARKER = re.compile(r"[ \t]*[0-9]+\.")
_SOURCE_INLINE_CONTENT = re.compile(r"[ \t]+[^ \t\r\n]")


def scoring_text(item: Evidence) -> str:
    """用相同格式向相关性评分器提供发言人、主体、时间与已核验正文。"""
    return "\n".join((item.speaker, item.subject, item.occurred_at.isoformat() if item.occurred_at else "", item.text))


def text_selector_span(locator: Mapping[str, object]) -> TextSpan | None:
    """识别采用标准绝对字符坐标的原文定位。"""
    if locator.keys() != {"start_char", "end_char"}:
        return None
    start, end = locator["start_char"], locator["end_char"]
    if type(start) is int and type(end) is int:
        return TextSpan(start, end)
    return None


def uncovered_text_citations(
    windows: Mapping[SourceRef, tuple[TextSpan, ...]], selectors: Sequence[SourceSelector],
) -> set[SourceRef]:
    """找出有可解释引文、但当前窗口未覆盖任何完整引文的来源。"""
    cited: set[SourceRef] = set()
    covered: set[SourceRef] = set()
    for selector in selectors:
        source = selector.source
        if source in windows and (span := text_selector_span(selector.locator)) is not None:
            cited.add(source)
            if any(window.start_char <= span.start_char and span.end_char <= window.end_char
                   for window in windows[source]):
                covered.add(source)
    return cited - covered


def _source_sentence_ends(
    text: str, start: int, stop: int, names: Iterable[tuple[int, int]],
) -> Iterator[int]:
    """原文句界保留人名缩写及同一行中紧跟编号的正文。"""
    name_periods = {
        offset + 1
        for left, right in names
        for offset in range(left, right)
        if text[offset] == "."
    }
    for boundary in _SOURCE_BREAK.finditer(text, start, stop):
        end = boundary.end()
        if end in name_periods:
            continue
        if (_SOURCE_LIST_MARKER.fullmatch(text, start, end)
                and _SOURCE_INLINE_CONTENT.match(text, end, stop)):
            continue
        yield end
        start = end


def source_window_cutter(text: str) -> Callable[[int, int], int]:
    """为同一原文重复切窗，优先沿编号正文和姓名完整的句界切分。"""
    names = tuple(name.span() for name in _SOURCE_INITIALLED_NAME.finditer(text))
    starts = tuple(start for start, _ in names)
    sentence_ends = tuple(_source_sentence_ends(text, 0, len(text), names))

    def allowed(position: int) -> bool:
        previous = bisect_left(starts, position) - 1
        return previous < 0 or position >= names[previous][1]

    def cut(lower: int, upper: int) -> int:
        sentence = bisect_right(sentence_ends, upper)
        if sentence and sentence_ends[sentence - 1] > lower:
            return sentence_ends[sentence - 1]
        space = text.rfind(" ", lower, upper)
        while space != -1:
            if allowed(space + 1):
                return space + 1
            space = text.rfind(" ", lower, space)
        # 人名比可切区间更长时，硬上限仍须生效，且切点必须向前推进。
        return next((end for end in range(upper, lower, -1) if allowed(end)), upper)

    return cut


def source_passage_spans(text: str, window: TextSpan | None = None) -> Iterator[TextSpan]:
    """按句界或换行编号，保留列表项、人名及其原始坐标。"""
    start, stop = (window.start_char, window.end_char) if window else (0, len(text))
    names = (name.span() for name in _SOURCE_INITIALLED_NAME.finditer(text, start, stop))
    for end in _source_sentence_ends(text, start, stop, names):
        if text[start:end].strip():
            yield TextSpan(start, end)
        start = end
    if text[start:stop].strip():
        yield TextSpan(start, stop)


def json_object_fields(text: str, names: Collection[str]) -> dict[str, tuple[JSON, TextSpan]]:
    """读取指定顶层字段的值及原文区间。任何顶层键重复时，整份对象无效。"""
    def skip_whitespace(offset: int) -> int:
        while offset < len(text) and text[offset] in " \t\r\n":
            offset += 1
        return offset

    start = skip_whitespace(0)
    if text[start:start + 1] != "{":
        raise ValueError("Expected a JSON object")
    decoder = json.JSONDecoder()
    seen: set[str] = set()
    fields: dict[str, tuple[JSON, TextSpan]] = {}
    cursor = skip_whitespace(start + 1)
    if text[cursor:cursor + 1] == "}" and skip_whitespace(cursor + 1) == len(text):
        return fields
    while True:
        key, key_end = decoder.raw_decode(text, cursor)
        colon = skip_whitespace(key_end)
        if not isinstance(key, str) or key in seen or text[colon:colon + 1] != ":":
            raise ValueError("Expected a distinct JSON object key")
        seen.add(key)
        value, value_end = decoder.raw_decode(text, skip_whitespace(colon + 1))
        if key in names:
            fields[key] = value, TextSpan(cursor, value_end)
        end = skip_whitespace(value_end)
        separator = text[end:end + 1]
        if separator == "}" and skip_whitespace(end + 1) == len(text):
            return fields
        if separator != ",":
            raise ValueError("Unexpected text after a JSON object field")
        cursor = skip_whitespace(end + 1)


def json_array_item_spans(text: str, field: TextSpan, count: int) -> Iterator[TextSpan]:
    """逐个定位已由 json_object_fields 核验的数组元素，区间不包含分隔符。"""
    decoder = json.JSONDecoder()
    _, key_end = decoder.raw_decode(text, field.start_char)
    cursor = text.index("[", key_end, field.end_char) + 1
    for index in range(count):
        while text[cursor] in " \t\r\n":
            cursor += 1
        _, end = decoder.raw_decode(text, cursor)
        yield TextSpan(cursor, end)
        if index + 1 < count:
            cursor = text.index(",", end, field.end_char) + 1


def is_term_boundary(text: str, offset: int) -> bool:
    """判断原文切点是否会拆开一个词。中文按单字计，折叠扩展只取切点两侧相邻的字符。"""
    if offset == 0 or offset == len(text):
        return True
    return _TERM.fullmatch(text[offset - 1].casefold()[-1] + text[offset].casefold()[0]) is None


def unique_quote_span(text: str, quote: str, *, window: TextSpan | None = None) -> TextSpan | None:
    """在给定窗口内定位唯一符合词界的逐字引文，坐标以完整原文为准。"""
    if not quote:
        return None
    lower, upper = (window.start_char, window.end_char) if window else (0, len(text))
    span = None
    while (start := text.find(quote, lower, upper)) >= 0:
        end = start + len(quote)
        if is_term_boundary(text, start) and is_term_boundary(text, end):
            if span is not None:
                return None
            span = TextSpan(start, end)
        lower = start + 1
    return span


def contains_term(text: str, literal: str, *, ignore_case: bool = False, window: TextSpan | None = None) -> bool:
    """判断逐字短语是否在原文中出现，且它的两端没有截断词法单位。"""
    flags = re.IGNORECASE if ignore_case else 0
    start, stop = (window.start_char, window.end_char) if window else (0, len(text))
    return any(is_term_boundary(text, match.start()) and is_term_boundary(text, match.end())
               for match in re.compile(re.escape(literal), flags).finditer(text, start, stop))


def inverse_frequency_query_scores(query: str, candidates: Iterable[str]) -> list[float]:
    """按本次候选内的查询词逆频率打分，重复出现的同一词只计一次。"""
    query_terms = set(terms(query))
    matches = [query_terms.intersection(terms(text)) for text in candidates]
    frequency = Counter(word for hit in matches for word in hit)
    weights = {word: log((len(matches) + 1) / (count + 1)) for word, count in frequency.items()}
    return [fsum(weights[word] for word in hit) for hit in matches]


def terms(text: str, *, span: TextSpan | None = None) -> list[str]:
    """按原文切词。指定区间时只接受完整落在区间中的词。"""
    if span is None:
        return _TERM.findall(text.casefold())
    start, end = span.start_char, span.end_char
    # 两侧各看一个原字符，避免把跨界的半个词计作命中。大小写折叠可能改变长度。
    left = text[max(0, start - 1):start].casefold()
    body = text[start:end].casefold()
    right = text[end:end + 1].casefold()
    return [m[0] for m in _TERM.finditer(left + body + right)
            if m.start() >= len(left) and m.end() <= len(left) + len(body)]


def term_positions(text: str, *, vocabulary: Collection[str] | None = None) -> Iterator[tuple[str, int, int]]:
    """沿用词法分词规则，只为调用方需要的词返回原文坐标。"""
    folded = text.casefold()
    if len(folded) == len(text):
        for match in _TERM.finditer(folded):
            token = match[0]
            if vocabulary is None or token in vocabulary:
                yield token, match.start(), match.end()
        return
    offsets = [i for i, char in enumerate(text) for _ in char.casefold()]
    for match in _TERM.finditer(folded):
        token = match[0]
        if vocabulary is None or token in vocabulary:
            yield token, offsets[match.start()], offsets[match.end() - 1] + 1


SPAN_SEPARATOR = "\n…\n"


def merge_text_spans(spans: Sequence[TextSpan]) -> tuple[TextSpan, ...]:
    """按原文顺序合并重叠和相邻区间，保证每个字符只出现一次。"""
    merged: list[TextSpan] = []
    for span in sorted(spans, key=lambda part: part.start_char):
        if merged and span.start_char <= merged[-1].end_char:
            prior = merged[-1]
            merged[-1] = TextSpan(prior.start_char, max(prior.end_char, span.end_char))
        else:
            merged.append(span)
    return tuple(merged)


def project_spans(item: Evidence, spans: Sequence[TextSpan]) -> Evidence:
    """选择阶段试算和最终交付使用相同的原文切片、分隔符与全文标记。"""
    merged = merge_text_spans(spans)
    if merged == (TextSpan(0, len(item.text)),):
        return item
    return replace(item, text=SPAN_SEPARATOR.join(
        item.text[s.start_char:s.end_char] for s in merged
    ), spans=merged)
