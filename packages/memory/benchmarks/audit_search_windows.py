"""从原始开发轨迹复核一轮窗口交付，允许按完整任务组顺序合并分片。"""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess

from audit_arena_delivery import audit
from best_memory import Evidence, SourceRef, SpaceRef, TextSpan
from best_memory.text import SPAN_SEPARATOR, terms
from paired_round_report import ranges_covered
from product_baseline import BUDGET, E5_SHA, LIMIT, WINDOW_SELECTORS, fingerprint, frozen_config, selection_digest, verify_windows
from product_report import group_interval, timings
from smoke import digest


def verify_delivery(record, space, history, width, maximum=1):
    """按本步可见的原始版本重建选材。不能使用未来步骤、相同 ID 的其他版本或伪造窗口。"""
    order = record["order"]
    if (len(order) != len(set(order)) or record["sources"] != len(order) or len(order) > LIMIT
            or any(type(i) is not int or not 0 <= i < len(history) for i in order)
            or not math.isfinite(record["ms"]) or record["ms"] < 0):
        raise ValueError("Invalid source order or timing")
    windows = {}
    for key, start, end in record["offsets"]:
        windows.setdefault(key, []).append(TextSpan(start, end))
    expected_keys = [str(i) for i in order for _ in windows.get(str(i), ())]
    if len(expected_keys) != record["ranges"] or [r[0] for r in record["offsets"]] != expected_keys:
        raise ValueError("Unknown or reordered excerpt")
    items = []
    for index in order:
        ref = SourceRef(space, "inline", str(index), "1")
        text = history[index]
        spans = tuple(windows.get(ref.source_id, ()))
        if spans:
            verify_windows(spans, len(text), width, maximum)
            text = SPAN_SEPARATOR.join(text[s.start_char:s.end_char] for s in spans)
        items.append(Evidence(ref, text, "Source", "agent", "agent", None, 0, (ref,), spans=spans))
    cost = sum(len(item.text) + 1 for item in items)
    if cost > BUDGET or cost != record["cost"] or selection_digest(items) != record["selection"]:
        raise ValueError("Changed source version, text or delivery cost")
    return {int(item.ref.source_id) for item in items if item.spans}


def query_coverage(record, history, query_terms):
    """原始计数仅含摘录。逐区间复算后再纳入完整来源，同一请求内每个词只算一次。"""
    partial = set()
    excerpt = set()
    headers = 0
    for key, start, end in record["offsets"]:
        raw = history[int(key)]
        span = TextSpan(start, end)
        if key not in partial:
            headers += start == 0 and 0 < raw.find("\n") <= end
        partial.add(key)
        excerpt.update(query_terms.intersection(terms(raw, span=span)))
    if (len(excerpt) != record["matched_terms"] or len(query_terms) != record["query_terms"]
            or headers != record["headers"]):
        raise ValueError("Incorrect query or header coverage")
    covered = excerpt.copy()
    for i in record["order"]:
        if str(i) not in partial:
            covered.update(query_terms.intersection(terms(history[i])))
    return excerpt, covered


def verify(root, files, plugin, *, deliveries_by_step=None):
    """按原清单连续覆盖全批，保留未共同完成的组，逐个重算差异和费用。"""
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    receipt = root / "receipts/product-v1-search-dev.json"
    original = json.loads(receipt.read_bytes())
    groups = original["protocol"]["groups"]
    config = frozen_config(evidence_plugin=plugin)
    search = next(b["options"] for b in config["bindings"] if b["name"] == "search")
    expected = dict(commit=commit, formal=False, evidence_plugin=plugin, budget=BUDGET, limit=LIMIT,
                    receipt_sha256=digest(receipt), before=fingerprint(frozen_config()), after=fingerprint(config),
                    embedding=E5_SHA, answer_calls=0, options=[None, None])
    ordered = {}
    offset = 0
    inputs = []
    for path in files:
        raw = path.read_bytes()
        doc = json.loads(raw)
        end = offset + doc["attempted_groups"]
        steps = doc["steps"]
        if (any(doc[k] != value for k, value in expected.items()) or doc["offset"] != offset
                or not offset < end <= len(groups) or not steps or not steps.keys() <= set(groups[offset:end])
                or len(steps) != doc["completed_groups"] or doc["paired_requests"] != sum(map(len, steps.values()))):
            raise ValueError("Different replay configuration or incomplete shard")
        inputs.append(sha256(raw).hexdigest())
        ordered.update(steps)
        offset = end
    if offset != len(groups):
        raise ValueError("Missing search groups")
    raw_sources = []
    frozen = audit(root, "search", receipt, inspect_source=raw_sources.append)
    if (frozen["receipt_sha256"] != expected["receipt_sha256"] or frozen["checkpoint_rows"] != len(groups)
            or list(ordered) != [group["case"] for group in frozen["groups"]]):
        raise ValueError("Missing or reordered completed history")
    path = root / "receipts/memoryarena-search-panels-v1/browsecomp_all_jsons.jsonl"
    questions = {q["id"]: q["question"] for q in map(json.loads, path.read_bytes().splitlines()) if q["id"] in ordered}
    sources = iter(raw_sources)
    counts = Counter()
    latency = {"before": [], "after": []}
    deliveries = []
    for group in frozen["groups"]:
        key = group["case"]
        space = SpaceRef("replay", key)
        history = []
        for q, native, step in zip(questions[key][1:], group["steps"][1:], ordered[key], strict=True):
            history.append(next(sources))
            if step["source_sha256"] != fingerprint(history[-1]) or step["query_sha256"] != fingerprint(q):
                raise ValueError("Different search query or previous observation")
            a, b = step["before"], step["after"]
            if [i + 1 for i in a["order"]] != native["delivered"] or a["offsets"]:
                raise ValueError("Baseline differs from the original request")
            verify_delivery(a, space, history, search["span_chars"])
            partial = verify_delivery(b, space, history, search["span_chars"], search["max_spans_per_ref"])
            words = set(terms(q))
            previous, left = query_coverage(a, history, words)
            current, right = query_coverage(b, history, words)
            old, new = set(a["order"]), set(b["order"])
            changes = dict(added=len(new - old), removed=len(old - new), shortened=len(old & partial),
                           gained=len(current - previous), lost=len(previous - current))
            if any(step[k] != v for k, v in changes.items()):
                raise ValueError("Incorrect source change counts")
            counts.update(changes)
            counts.update(query_terms=len(words), before_covered=len(left), after_covered=len(right),
                          gained_in_delivery=len(right - left), lost_in_delivery=len(left - right),
                          requests_gaining=bool(right - left), requests_losing=bool(left - right))
            counts.update(requests=1, before_empty=not old, after_empty=not new, restored=not old and bool(new),
                          before_sources=len(old), after_sources=len(new), windows=b["ranges"],
                          before_cost=a["cost"], after_cost=b["cost"], changed=a["order"] != b["order"] or bool(partial))
            if deliveries_by_step is not None:
                # 全文也映射到原文区间，防止把同一引用从全文缩为摘要误报为完整保留。
                spans = {i: [] if i in partial else [(0, len(history[i]))] for i in new}
                for index, start, end in b["offsets"]:
                    spans[int(index)].append((start, end))
                identity = (key, len(history), step["query_sha256"], step["source_sha256"], a["selection"])
                deliveries_by_step[identity] = (b, spans, words, right)
            for name in latency:
                latency[name].append(step[name]["ms"])
            deliveries.append([step["query_sha256"], step["source_sha256"], a["selection"], b["selection"],
                               a["order"], b["order"]])
    if len(raw_sources) != len(deliveries):
        raise ValueError("Unmatched visible observations")
    return dict(expected, inputs=inputs, attempted_groups=len(groups), completed_groups=len(ordered),
                counts=counts, delivery_sha256=fingerprint(deliveries), auditor_sha256=digest(Path(__file__)),
                recall_ms={k: timings(v) for k, v in latency.items()})


def compare(root, first_files, second_files, plugin):
    """同一检出逐步配对两个实验。只有选材发生后才统计全交付的查询词并集。"""
    baseline = json.loads(first_files[0].read_bytes())["evidence_plugin"]
    if baseline not in WINDOW_SELECTORS or baseline == plugin:
        raise ValueError("Expected two distinct registered window configurations")
    left, right = {}, {}
    before = verify(root, first_files, baseline, deliveries_by_step=left)
    after = verify(root, second_files, plugin, deliveries_by_step=right)
    if before["receipt_sha256"] != after["receipt_sha256"] or list(left) != list(right):
        raise ValueError("Different query, history or baseline delivery")
    totals = Counter()
    deltas = {}
    for identity, (a, previous, words, old) in left.items():
        b, current, _, new = right[identity]
        changed = a["selection"] != b["selection"]
        gained, lost = len(new - old), len(old - new)
        totals.update(requests=1, changed=changed, order_changed=a["order"] != b["order"],
                      lost_evidence=not ranges_covered(previous, current),
                      gained_terms=gained, lost_terms=lost, requests_gaining=gained > 0, requests_losing=lost > 0,
                      changed_without_gain=changed and not gained, extra_cost=b["cost"] - a["cost"])
        # 每个请求中的不同查询词计一次。按完整任务组重抽，保留每组原有的词数权重。
        deltas.setdefault(identity[0], []).extend(int(t in new) - int(t in old) for t in words)
    return dict(formal=False, before=before, after=after, paired=totals,
                groups_gaining=sum(sum(v) > 0 for v in deltas.values()),
                coverage_delta_95=group_interval({k: v for k, v in deltas.items() if v}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--evidence-plugin", choices=WINDOW_SELECTORS, required=True)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--compare-from", type=Path, nargs="+", help="Ordered earlier window receipts from the same checkout")
    args = parser.parse_args()
    result = (compare(args.root, args.compare_from, args.files, args.evidence_plugin) if args.compare_from
              else verify(args.root, args.files, args.evidence_plugin))
    print(json.dumps(result, indent=2, allow_nan=False))
