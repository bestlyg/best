"""本机评估的可回读产物。候选与原生评分仍由各自入口执行。"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from best_memory import RecallTrace, SourceRef
from product_baseline import fingerprint


def write_json(path, value):
    """保存已经完成的一个单元，避免进程中止留下半份 JSON。"""
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, indent=2, default=str, allow_nan=False)
            stream.write("\n")
            stream.flush()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def history_directory(args, case):
    if not getattr(args, "local_archive", False):
        return None
    root = args.output.parent / "tasks" / args.output.stem / ("history-" + fingerprint(case)[:20])
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root


def _hit(item):
    return {"ref": asdict(item.ref), "score": item.score, "spans": [asdict(span) for span in item.spans]}


class ArchiveRecallTrace(RecallTrace):
    """评估进程专用的桥接回执，SDK 召回诊断只保留匿名计数。"""

    def __init__(self):
        super().__init__(composition=True, timing=True)
        self.typescript = None


class RecallArchive:
    """每次请求保存通道、融合、组装及最终交付的版本和分数。原始正文只随允许落库的交付保存。"""

    def __init__(self, pipeline, *, public_recall_input=False):
        self.active = ContextVar("local_evaluation_recall", default=None)
        fuse, compose = pipeline.fusion.fuse_rounds, pipeline.composer.compose

        async def capture_fusion(rounds):
            ranked = await fuse(rounds)
            if (active := self.active.get()) is not None and not active[0].has_request_only_candidates:
                _, state = active
                state["rounds"].append({
                    "channels": [[[{**_hit(row), "channel": row.channel} for row in channel] for channel in channels]
                                 for _, channels in rounds],
                    "fused": [_hit(row) for row in ranked],
                })
            return ranked

        async def capture_composition(request, ranked):
            chosen = await compose(request, ranked)
            if (active := self.active.get()) is not None and not active[0].has_request_only_candidates:
                _, state = active
                state["composition_at"] = request.at.isoformat()
                state["composition_candidates"] = [{**_hit(row), "layer": row.layer} for row in ranked]
            return chosen

        pipeline.fusion.fuse_rounds = capture_fusion
        pipeline.composer.compose = capture_composition
        if public_recall_input:
            recall = pipeline.recall

            async def capture_recall(session):
                if (active := self.active.get()) is not None:
                    _, state = active
                    state["recall_query_sha256"] = sha256(session.request.query.encode()).hexdigest()
                return await recall(session)

            pipeline.recall = capture_recall

    @contextmanager
    def capture(self):
        trace = ArchiveRecallTrace()
        state = {"rounds": []}
        token = self.active.set((trace, state))
        try:
            yield trace, state
        finally:
            self.active.reset(token)
            if trace.has_request_only_candidates:
                state.clear()
                state["archive_state"] = "retention_blocked"
                state["reason"] = "request_only_candidates"
            else:
                state["composition_decisions"] = [asdict(decision) for decision in trace.composition]
                if trace.typescript is not None:
                    state["typescript"] = trace.typescript
            state["stages"] = trace.stages
            state["timings_ms"] = trace.timings_ms


async def save_history(directory, case, engine, access, original=None):
    """从 SDK 正在使用的存储建立按版本追索的目录。"""
    layers = {"source": [], "fact": [], "profile_state": [], "episode": [], "scene": [],
              "skill": [], "caution": [], "example": []}
    for ref in await engine.store.candidates(access):
        if isinstance(ref, SourceRef):
            source = await engine.store.source(ref)
            layers["source"].append({"ref": asdict(ref), "locator": source.locator,
                                     "speaker": source.speaker, "time": source.occurred_at})
        else:
            record = await engine.store.record(ref)
            layers.setdefault(record.layer, []).append({
                "ref": asdict(ref), "title": record.title, "sources": [asdict(row) for row in record.sources],
                "parents": [asdict(row) for row in record.parents],
                "body": "bodies/" + record.file_key if record.file_key else None,
            })
    write_json(directory / "layers.json", {name: {"count": len(rows), "entries": rows} for name, rows in layers.items()})
    if original is not None:
        write_json(directory / "history.json", original)
    lines = [f"# 历史 {case}", "", "- [版本与各层记忆](layers.json)", "- [语义库与原话](memory.sqlite3)",
             "- [向量索引](vectors.sqlite3)", "- [逐题文件](questions/)", "",
             "各层条数为零时，查看本轮实际启用的处理器及形成请求数。"]
    if original is not None:
        lines.insert(2, "- [基准原始会话](history.json)")
    (directory / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_archived_question(source, case, index, row):
    """按历史和题号读取归档，并与原生逐题回执绑定。"""
    directory = source.parent / "tasks" / source.stem / ("history-" + fingerprint(case)[:20])
    path = directory / "questions" / (fingerprint(index)[:20] + ".json")
    if path.resolve() != path.absolute():
        raise ValueError("Unexpected link in archived question")
    raw = path.read_bytes()
    saved = json.loads(raw)
    if saved.get("results") != row or saved["index"] != index:
        raise ValueError("Archived question differs from the verified receipt")
    return directory, raw, saved


def restore_control_request(source, case, index, name, row, contexts, requests):
    """保留对照的真实请求和送达文本，使新目录能独立复核同一份官方判分。"""
    _, _, saved = read_archived_question(source, case, index, row)
    contexts[name] = saved["context"][name]
    requests[name] = saved["requests"][name]


def save_question(directory, index, *, question, context, selected, recall, requests, results):
    questions = directory / "questions"
    questions.mkdir(exist_ok=True, mode=0o700)
    path = questions / (fingerprint(index)[:20] + ".json")
    if any(row.request_only for row in selected):
        write_json(path, {"index": index, "archive_state": "retention_blocked", "reason": "request_only_evidence"})
        return
    evidence = []
    for row in selected:
        item = {**_hit(row), "layer": row.layer, "sources": [asdict(ref) for ref in row.sources],
                "delivery_group": [asdict(ref) for ref in row.delivery_group]}
        if row.valid_from is not None or row.valid_until is not None:
            item["valid_from"] = row.valid_from.isoformat() if row.valid_from is not None else None
            item["valid_until"] = row.valid_until.isoformat() if row.valid_until is not None else None
        if row.delivery_group and row.source_selectors:
            item["source_selectors"] = [
                {"source": asdict(selector.source), "locator": dict(selector.locator)}
                for selector in row.source_selectors
            ]
        evidence.append(item)
    write_json(path, {
        "index": index, "question": question, "context": context, "requests": requests,
        "evidence": evidence, "recall": recall, "results": results,
    })
