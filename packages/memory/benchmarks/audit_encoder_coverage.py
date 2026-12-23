"""离线核对冻结产品的 E5 输入。可对截断冲突重算查询向量，不运行检索、生成或裁判。"""

import argparse
import asyncio
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

from audit_delivery_order import DIALOGUES
from best_memory.models import Evidence, SpaceRef, TextChunk
from best_memory.plugins.retrieval.chunking import MeasuredQueryEmbedding, QueryEmbeddingConfig
from best_memory.plugins.retrieval.chunking import ContextualChunker, SlidingTextChunker
from evaluate import DIALOGUE, MAB, native
from full_protocol import verify_scope
from omni_dialogue import cases, history_source
from onnx_embedding import LocalE5
from product_baseline import E5_SHA, E5PassageMeter
from product_report import report, verify_protocol
from smoke import digest, read_personas

ONLINE = ("db", "os", "alfworld")


def query_counts(queries, tokenizer, prefix, *, measured=None):
    """按实际单次查询编码分组，只有不同完整 token 序列变成同一输入才算截断合并。"""
    groups = defaultdict(Counter)
    examples = {}
    counts = Counter(queries=0, truncated=0, omitted_tokens=0)
    for query in queries:
        encoded = tokenizer.encode(prefix + query)
        # E5 右截断、无步幅。溢出窗口各自带有首尾特殊 token，重建原序列时排除它们。
        tokens = tuple(token for window in (encoded, *encoded.overflowing)
                       for token, special in zip(window.ids, window.special_tokens_mask, strict=True) if not special)
        omitted = len(tokens) - encoded.special_tokens_mask.count(0)
        counts.update(queries=1, truncated=int(omitted > 0), omitted_tokens=omitted)
        groups[tuple(encoded.ids)][tokens] += 1
        if measured:
            examples.setdefault(tokens, query)
            parts = measured.meter.fit([TextChunk(0, len(query), query)], max_parts=measured.config.max_parts)
            if ("".join(part.text for part in parts) != query or (len(parts) > 1) != (omitted > 0)
                    or any(tokenizer.encode(prefix + part.text).overflowing for part in parts)):
                raise ValueError("Query was modified or truncated after segmentation")
            counts.update(query_parts=len(parts))
            counts["max_parts"] = max(counts["max_parts"], len(parts))
    collisions = [group for group in groups.values() if len(group) > 1]
    if measured:
        async def check_vectors():
            """仅复算原先合并的不同完整输入，各侧关闭查询缓存，结果只保留计数。"""
            counts["remaining_collision_groups"] = 0
            for group in collisions:
                left, right = set(), set()
                for tokens in group:
                    query = examples[tokens]
                    left.add(tuple(await measured.embedding.embed_query(query)))
                    right.add(tuple(await measured.embed_query(query)))
                if len(left) != 1:
                    raise ValueError("Different original vectors for identical truncated inputs")
                counts.update(collision_inputs=len(group), distinct_pooled_vectors=len(right),
                              remaining_collision_groups=int(len(right) != len(group)))
        asyncio.run(check_vectors())
    return dict(counts, distinct_texts=len(set(queries)), distinct_full_inputs=sum(map(len, groups.values())),
                distinct_inputs=len(groups), collision_groups=len(collisions),
                affected_queries=sum(sum(group.values()) for group in collisions))


def online_queries(panel, doc):
    """从已复核首轮注入的原生轨迹提取实际请求，排除后续助手动作和工具反馈。"""
    queries = []
    for row in doc["rows"]:
        history = row["traces"]["best_memory"] if panel == "os" else row["arms"]["best_memory"]["history"]
        end = next((i for i, m in enumerate(history) if m["role"] == "assistant"), len(history))
        # 冻结的 v1 只有一条未注入的用户消息。拒绝把已有记忆前缀或多轮历史当作原始查询。
        query, = (m["content"] for m in history[:end] if m["role"] == "user")
        if not query or query.startswith("Memories:\n\n"):
            raise ValueError("Expected the original online query")
        queries.append(query)
    return queries


def coverage(text, chunks, tokenizer, prefix, *, measured=None, kept=None):
    """取分词器实际保留及溢出 token 的字符区间并集。同一原文在任一窗口可见即算被覆盖。"""
    if kept is None:
        kept = bytearray(len(text))
    overflow = bytearray(len(text))
    if measured is not None:
        fitted = measured.fit(chunks)
        # 两次分块必须严格覆盖同一批原文，包括原窗口之间的重叠部分。
        pieces = iter(fitted)
        for original in chunks:
            start = original.start_char
            while start < original.end_char:
                part = next(pieces)
                if (part.start_char != start or not start < part.end_char <= original.end_char
                        or part.embedding_context != original.embedding_context
                        or part.text != text[start:part.end_char]):
                    raise ValueError("Measured window differs from its original passage")
                start = part.end_char
        if next(pieces, None) is not None:
            raise ValueError("Unexpected extra passage")
        chunks = fitted
    truncated = 0
    for part in chunks:
        # 每块的语境可能不同。模型前缀和语境都会占用 token，但两者都没有原文坐标。
        wire = prefix + part.embedding_text
        offset = len(wire) - len(part.text)
        encoded = tokenizer.encode(wire)
        extra = encoded.overflowing
        truncated += bool(extra)
        for segment, mask in [(encoded, kept), *((item, overflow) for item in extra)]:
            for a, b in segment.offsets:
                # 特殊 token 的位置为 (0, 0)。首个正文 token 也可能包含前缀末尾的空格。
                if b > offset:
                    start = part.start_char + max(0, a - offset)
                    end = part.start_char + b - offset
                    mask[start:end] = b"\x01" * (end - start)
    # 分词器归一化丢弃的字符不能归因于长度截断。重叠窗口中的空白也只作分隔符。
    nonspace = sum(not c.isspace() for c in text)
    clipped = recovered = 0
    if truncated:
        for i, flag in enumerate(overflow):
            if flag and not text[i].isspace():
                clipped += 1
                recovered += kept[i]
    return {"sources": 1, "windows": len(chunks), "truncated_windows": truncated,
            "truncated_sources": int(bool(truncated)), "affected_sources": int(clipped > recovered),
            "nonspace_chars": nonspace, "overflow_chars": clipped, "recovered_chars": recovered,
            "missed_chars": clipped - recovered}


async def contextual_inputs(root, directory, panel):
    """只用冻结开发题单定位完整历史。按真实语境检查改分块前后的覆盖，不读取题目参与选材。"""
    from evaluate import coverage as verify_draw, verify_runtime
    from product_baseline import frozen_settings

    path = directory / f"{panel}.json"
    summary = json.loads((directory / "summary.json").read_bytes())
    p = json.loads(path.read_bytes())["protocol"]
    verify_runtime(panel, p, summary["runtime"])
    cmd = native(panel, root)[0]
    data = Path(cmd[cmd.index("--dataset") + 1])
    checked = verify_draw(path, data, Path(cmd[cmd.index("--panels") + 1]))
    if (p["evaluation"]["config"] != frozen_settings() or summary["failures"]
            or checked != {k: v for k, v in summary["results"][panel].items() if k != "elapsed_seconds"}):
        raise ValueError("Expected complete recommended dialogue inputs")
    encoder = LocalE5(root / "models/multilingual-e5-small", cache_queries=False)
    if encoder.manifest_sha256 != E5_SHA:
        raise ValueError("Different tokenizer assets")
    binding, = (b for b in p["evaluation"]["config"]["sdk"]["bindings"] if b["name"] == "chunker")
    contextual = ContextualChunker(SlidingTextChunker(**binding["options"]))
    meter = E5PassageMeter(encoder)
    groups = {case for case, _ in p["screening"]["units"]}
    before, after = Counter(), Counter()
    for case, history, _ in cases(panel, json.loads(data.read_bytes())):
        if case not in groups:
            continue
        space = SpaceRef("evaluation", case)
        for index, record in enumerate(history):
            row = history_source(space, index, record)
            if not row.text:
                continue
            item = Evidence(row.ref, row.text, "Source", row.speaker, row.speaker, row.occurred_at, 0, (row.ref,))
            parts = await contextual.chunks(item)
            compare_inputs(row.text, parts, encoder, meter, before, after)
    return {"formal": False, "panel": panel, "groups": len(groups), "receipt_sha256": checked["receipt_sha256"],
            "auditor_sha256": digest(Path(__file__)), "embedding_sha256": E5_SHA, "tokenizers": version("tokenizers"),
            "truncation": encoder.tokenizer.truncation, "contextual": before, "measured_contextual": after}


def compare_inputs(text, chunks, encoder, measured, counts, candidate):
    """分块边界可能改变分词器归一化。按原文字位复核已有覆盖是否丢失。"""
    args = text, chunks, encoder.tokenizer, encoder.passage_prefix
    old = bytearray(len(text))
    counts.update(coverage(*args, kept=old))
    if measured:
        new = bytearray(len(text))
        candidate.update(coverage(*args, measured=measured, kept=new))
        candidate.update(gained_chars=sum(1 for i, b in enumerate(new) if b and not old[i] and not text[i].isspace()),
                         lost_chars=sum(1 for i, b in enumerate(old) if b and not new[i] and not text[i].isspace()))


def histories(root, panel, doc):
    """按原生输入单位重建每份开发历史一次，多个提问不重复计算同一份写入。"""
    p = doc["protocol"]
    selected = {row["case"] for row in doc["rows"]}
    if panel == "persona":
        data = root / "data/persona-v2"
        ledger = root / "data/official-val-ledger-v2.json"
        if digest(data / "benchmark/text/val.csv") != p["persona_sha"] or digest(ledger) != p["ledger_sha"]:
            raise ValueError("Different Persona development inputs")
        for user, history, questions in read_personas(data, ledger, p["count"], p["seed"], wide=True, split="val"):
            if user not in selected:
                raise ValueError("Unexpected Persona history")
            yield user, (row[-1] for row in history), {i: query for i, _, query, *_ in questions}
    elif panel in DIALOGUES:
        cmd, _, _ = native(DIALOGUES[panel], root)
        data = Path(cmd[cmd.index("--dataset") + 1]).read_bytes()
        if p["kind"] != DIALOGUES[panel] or sha256(data).hexdigest() != p["dataset"]:
            raise ValueError("Different dialogue inputs")
        for case, history, questions in cases(p["kind"], json.loads(data)):
            if case in selected:
                yield case, (row[-1] for row in history), {i: query for i, query, *_ in questions}
    else:
        from official_memoryagentbench import load_inputs, load_official, official_conversation

        cmd, _, _ = native(panel, root)
        verify_scope(doc, panel, cmd)
        upstream, config, data = (Path(cmd[cmd.index(k) + 1]) for k in ("--upstream", "--config", "--dataset"))
        options, records = load_inputs(upstream, config, data)
        official = load_official(upstream)
        if options["sub_dataset"] != p["source"] or official[-1] != p["nltk_resources"]:
            raise ValueError("Different native chunking inputs")
        for case in p["assigned_cases"]:
            chunks, _, queries = official_conversation(*official[:2], options, records[case])
            yield case, chunks, dict(enumerate(queries))


def audit(root, panel, snapshot, *, queries=False, measure_passages=False, measure_queries=False):
    """只输出聚合计数及输入摘要。未结算的 Arena 只核对双臂已完成的任务链。"""
    suite = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())
    path = snapshot or root / f"receipts/product-v1-{panel}-dev.json"
    raw = path.read_bytes()
    doc = json.loads(raw)
    spec = verify_protocol(panel, doc["protocol"], suite)
    config = doc["protocol"]["evaluation"]["config"]
    binding, = (b for b in config["sdk"]["bindings"] if b["name"] == "chunker")
    if binding["plugin_id"] != "sliding_text.chunk" or config["embedding_sha256"] != E5_SHA:
        raise ValueError("Expected frozen SDK windows and E5 snapshot")
    chunker = SlidingTextChunker(**binding["options"])
    encoder = LocalE5(root / "models/multilingual-e5-small", cache_queries=False)
    if encoder.manifest_sha256 != E5_SHA:
        raise ValueError("Different tokenizer assets")
    counts = Counter()
    candidate = Counter()
    measured = E5PassageMeter(encoder) if measure_passages else None
    started = monotonic()

    def observe(text):
        compare_inputs(text, chunker.split(text), encoder, measured, counts, candidate)

    if panel in ("search", "math"):
        import audit_arena_delivery

        proof = audit_arena_delivery.audit(root, panel, path, inspect_source=observe)
        if counts["sources"] != proof["summary"]["sources"]:
            raise ValueError("Different number of Arena sources")
        details = {"groups": proof["summary"]["groups"], "partial": proof["partial"],
                   "reader_sha256": proof["auditor_sha256"]}
    else:
        proof = report(panel, path, path.with_name(path.stem + "-audit.json"), suite, root=root)
        details = {"partial": False, "audit_sha256": proof["audit_sha256"]}
        if panel in ONLINE:
            inputs = online_queries(panel, doc)
            details["groups"] = 1
        else:
            by_case = {}
            for group, records, questions in histories(root, panel, doc):
                if group in by_case:
                    raise ValueError("Duplicate history")
                by_case[group] = questions
                if not queries:
                    for text in records:
                        observe(text)
            if by_case.keys() != {row["case"] for row in doc["rows"]}:
                raise ValueError("Missing history")
            details["groups"] = len(by_case)
            if queries:
                inputs = [by_case[row["case"]][row["index"]] for row in doc["rows"]]
        if queries:
            truncation = encoder.tokenizer.truncation
            if truncation["stride"] or truncation["direction"] != "right":
                raise ValueError("Expected nonoverlapping right truncation")
            wrapper = None
            if measure_queries:
                wrapper = MeasuredQueryEmbedding(QueryEmbeddingConfig(), encoder, E5PassageMeter(encoder, query=True))
            counts = query_counts(inputs, encoder.tokenizer, encoder.query_prefix, measured=wrapper)
            if wrapper:
                details["measured"] = {
                    "plugin": "measured.query", "max_parts": wrapper.config.max_parts, "formal": False,
                    "commit": subprocess.check_output(["git", "-C", Path(__file__).parent, "rev-parse", "HEAD"],
                                                      text=True).strip(),
                    "diagnostic_seconds": monotonic() - started,
                }
    if sha256(raw).hexdigest() != proof["receipt_sha256"]:
        raise ValueError("Receipt changed while auditing")
    if measured:
        details["measured"] = {
            "plugin": "measured.chunk", "counts": dict(candidate), "formal": False,
            "commit": subprocess.check_output(["git", "-C", Path(__file__).parent, "rev-parse", "HEAD"], text=True).strip(),
            "diagnostic_seconds": monotonic() - started,
        }
    return {"panel": panel, "track": "input-diagnostic", "commit": suite["commit"],
            "config_sha256": suite["config_sha256"], "protocol_sha256": spec["protocol_sha256"],
            "receipt_sha256": proof["receipt_sha256"], "auditor_sha256": digest(Path(__file__)),
            "encoder_sha256": digest(Path(__file__).with_name("onnx_embedding.py")),
            "embedding_sha256": E5_SHA, "tokenizers": version("tokenizers"),
            "truncation": encoder.tokenizer.truncation,
            **({"unit": "query"} if queries else {"windows": binding["options"]}),
            **details, "counts": counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    panels = (*DIALOGUES, *DIALOGUE, "persona", *MAB, "math", "search", *ONLINE)
    parser.add_argument("panel", choices=sorted(set(panels)))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--queries", action="store_true", help="Measure original retrieval queries only")
    mode.add_argument("--measure-queries", action="store_true", help="Audit measured.query and re-encode collisions")
    mode.add_argument("--measure-passages", action="store_true", help="Compare with SDK measured.chunk on the same inputs")
    mode.add_argument("--contextual-dev", type=Path, help="Audit contextual.chunk with a recommended offline dialogue run")
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    args.queries = args.queries or args.measure_queries
    if (args.panel in ONLINE and not args.queries) or (args.queries and args.panel in ("math", "search")):
        parser.error("Online panels require --queries. Arena snapshots support passage coverage only")
    if args.contextual_dev and (args.snapshot or args.panel not in DIALOGUE):
        parser.error("Contextual input audit requires a development dialogue panel without --snapshot")
    if not args.contextual_dev and args.panel in DIALOGUE and args.panel not in DIALOGUES:
        parser.error("Use longmemeval-s-lexical for the v1 snapshot")
    if (args.panel in ("math", "search")) != bool(args.snapshot):
        parser.error("Supply a fixed --snapshot only for Arena delivery diagnostics")
    with redirect_stdout(sys.stderr):
        if args.contextual_dev:
            result = asyncio.run(contextual_inputs(args.root, args.contextual_dev, args.panel))
        else:
            result = audit(args.root, args.panel, args.snapshot, queries=args.queries,
                           measure_passages=args.measure_passages, measure_queries=args.measure_queries)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
