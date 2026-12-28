"""从已关闭的本地评估目录复算版本、原话、正文、向量归属和实际交付。"""

import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

from best_memory.models import TextSpan
from best_memory.text import merge_text_spans, text_selector_span
from evaluation_tiers import MAB
from benchmark_online import messages_digest
from memoryarena_backend import MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR
from omni_delivery import render_context, span_text
from product_baseline import fingerprint
from smoke import evidence_text


def read_only(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def history_db_path(directory):
    """优先读取 TS 引擎的 memory.node.sqlite3，兼容历史 Python 的 memory.sqlite3。"""
    ts_db = directory / "memory.node.sqlite3"
    selected = ts_db if ts_db.is_file() or ts_db.is_symlink() else directory / "memory.sqlite3"
    if selected.is_symlink():
        raise ValueError("Unexpected database symlink in the evaluation archive")
    return selected


def _has_table(db, name):
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def _reopen_ts_versions(db, directory, ref):
    space = json.dumps([ref["space"]["tenant_id"], ref["space"]["space_id"]], ensure_ascii=False, separators=(",", ":"))
    if "source_id" in ref:
        obj = json.dumps(["source", ref["connection_id"], ref["source_id"]], ensure_ascii=False, separators=(",", ":"))
        vid = json.dumps([space, obj, ref["source_version"]], ensure_ascii=False, separators=(",", ":"))
    else:
        obj = json.dumps(["memory", ref["memory_id"]], ensure_ascii=False, separators=(",", ":"))
        vid = json.dumps([space, obj, ref["version"]], ensure_ascii=False, separators=(",", ":"))
    row = db.execute(
        "SELECT data FROM versions WHERE space=? AND object=? AND id=? AND withdrawn=0",
        (space, obj, vid),
    ).fetchone()
    if row is None:
        raise ValueError("A delivered TS version is missing or withdrawn")
    payload = json.loads(row[0])
    if "source_id" in ref:
        content = payload.get("text")
        speaker = payload.get("speaker") or ""
        subject = speaker
        at = payload.get("occurredAt")
        ordinal = (payload.get("locator") or {}).get("ordinal")
        valid_from = valid_until = None
    else:
        content = payload.get("content")
        file_key = payload.get("fileKey")
        digest = payload.get("contentHash")
        if file_key:
            if (not isinstance(digest, str) or len(digest) != 64
                    or any(ch not in "0123456789abcdef" for ch in digest) or file_key != f"{digest}.md"):
                raise ValueError("Invalid body name")
            path = directory / "bodies" / file_key
            if path.is_symlink():
                raise ValueError("Unexpected body symlink")
            original = path.read_bytes()
            if sha256(original).hexdigest() != digest:
                raise ValueError("Body digest mismatch")
            content = original.decode("utf-8")
        subject = payload.get("subject") or ""
        speaker = payload.get("speaker") or ""
        at = payload.get("occurredAt")
        ordinal = None
        start, end = payload.get("effectiveFrom"), payload.get("effectiveUntil")
        valid_from = datetime.fromisoformat(start).isoformat() if start else None
        valid_until = datetime.fromisoformat(end).isoformat() if end else None
    if content is None:
        raise ValueError("A delivered version lacks retained content")
    return SimpleNamespace(
        text=content,
        subject=subject,
        speaker=speaker,
        occurred_at=datetime.fromisoformat(at.replace("Z", "+00:00")) if at else None,
        ordinal=ordinal,
        valid_from=valid_from,
        valid_until=valid_until,
    )


def reopen(db, directory, ref):
    if not _has_table(db, "source_versions") and _has_table(db, "versions"):
        return _reopen_ts_versions(db, directory, ref)
    scope = ref["space"]["tenant_id"], ref["space"]["space_id"]
    ordinal = None
    valid_from = valid_until = None
    if "source_id" in ref:
        content, speaker, at, locator = db.execute("""
            SELECT content, speaker, occurred_at, locator FROM source_versions
            WHERE tenant=? AND space=? AND connection=? AND source=? AND version=? AND withdrawn=0
            """, (*scope, ref["connection_id"], ref["source_id"], ref["source_version"])).fetchone()
        subject = speaker
        ordinal = json.loads(locator).get("ordinal")
    else:
        content, name, digest, subject, speaker, at, valid_from, valid_until = db.execute("""
            SELECT content, file_key, digest, subject, speaker, occurred_at, effective_from, effective_until
            FROM memory_versions
            WHERE tenant=? AND space=? AND memory=? AND version=? AND withdrawn=0
            """, (*scope, ref["memory_id"], ref["version"])).fetchone()
        if name:
            if name != digest + ".md" or len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
                raise ValueError("Invalid body name")
            path = directory / "bodies" / name
            if path.is_symlink():
                raise ValueError("Unexpected body symlink")
            original = path.read_bytes()
            if sha256(original).hexdigest() != digest:
                raise ValueError("Body digest mismatch")
            content = original.decode("utf-8")
    if content is None:
        raise ValueError("A delivered version lacks retained content")
    return SimpleNamespace(text=content, subject=subject, speaker=speaker,
                           occurred_at=datetime.fromisoformat(at) if at else None, ordinal=ordinal,
                           valid_from=valid_from, valid_until=valid_until)


def reopen_evidence(db, directory, item):
    """按归档中给出的精确版本与原文区间复原单条交付。"""
    exact = reopen(db, directory, item["ref"])
    exact.ref = item["ref"]
    # 用同一精确版本核对业务有效期，来源发言时间另行保留。
    if "valid_from" in item or "valid_until" in item:
        if (not {"valid_from", "valid_until"} <= item.keys()
                or (item["valid_from"], item["valid_until"]) != (exact.valid_from, exact.valid_until)):
            raise ValueError("Archived evidence validity differs from the stored version")
    if item["spans"]:
        exact.text = span_text(exact.text, [(part["start_char"], part["end_char"]) for part in item["spans"]])
    return exact


def verify_delivery_groups(evidence):
    """确认归档的整组证据仍按实际交付顺序相邻，且成员均为全文。"""
    verified = 0
    for order, members in groupby(evidence, key=lambda item: item.get("delivery_group", [])):
        if not order:
            continue
        rows = tuple(members)
        if (len(order) < 2 or len({fingerprint(ref) for ref in order}) != len(order)
                or [row["ref"] for row in rows] != order):
            raise ValueError("Invalid archived evidence delivery group")
        citations: dict[str, list[TextSpan]] = {}
        for row in rows:
            for selector in row.get("source_selectors", ()):
                if (selector["source"] in row["sources"] and "memory_id" in row["ref"]
                        and (span := text_selector_span(selector["locator"]))):
                    citations.setdefault(fingerprint(selector["source"]), []).append(span)
        for row in rows:
            if row["spans"] and ("source_id" not in row["ref"] or tuple(
                TextSpan(**span) for span in row["spans"]
            ) != merge_text_spans(citations.get(fingerprint(row["ref"]), ()))):
                raise ValueError("Invalid archived evidence delivery group")
        verified += 1
    return verified


def archived_omni_question(receipt, case, index):
    """定位评估真实写入的存储目录和逐题归档。"""
    root = receipt.resolve().parent
    directory = root / "tasks" / receipt.stem / ("history-" + fingerprint(case)[:20])
    question = directory / "questions" / (fingerprint(index)[:20] + ".json")
    database = history_db_path(directory)
    if any(path.resolve() != path for path in (directory, question, database)):
        raise ValueError("Unexpected symlink in the dialogue archive")
    return directory, json.loads(question.read_bytes())


def archived_omni_delivery(directory, evidence, case, budget):
    """只打开同一历史的精确证据版本，并重新执行原生渲染。"""
    scope = {"tenant_id": "evaluation", "space_id": case}
    verify_delivery_groups(evidence)
    with closing(read_only(history_db_path(directory))) as db:
        delivered = []
        for item in evidence:
            if item["ref"]["space"] != scope or any(origin["space"] != scope for origin in item["sources"]):
                raise ValueError("Archived evidence belongs to a different dialogue history")
            delivered.append(reopen_evidence(db, directory, item))
    context, refs = render_context(delivered, budget, None, ref_name=lambda ref: fingerprint([
        "SourceRef" if "source_id" in ref else "MemoryRef", ref,
    ]))
    if len(refs) != len(delivered) or len(set(refs)) != len(refs):
        raise ValueError("Archived evidence exceeds the recorded delivery budget or repeats a reference")
    return context, refs


def verify_trajectory(history, directory):
    index = history / "trajectory.json"
    if not index.is_file():
        return 0
    manifest = json.loads(index.read_bytes())
    receipt = (history / manifest["receipt"]).resolve()
    if not receipt.is_relative_to(directory) or not receipt.is_file():
        raise ValueError("Trajectory receipt is outside this run")
    native = manifest.get("native_logs")
    links = list(native.values()) if isinstance(native, dict) else manifest.get("steps", ())
    for link in links:
        path = (history / link["path"]).resolve()
        if not path.is_relative_to(directory) or sha256(path.read_bytes()).hexdigest() != link["sha256"]:
            raise ValueError("Native trajectory artifact differs from the archived fingerprint")
    return len(links)


def audit(directory):
    directory = directory.resolve()
    runtime = json.loads((directory / "configuration.json").read_bytes())
    config = runtime["evaluation"]["config"]
    storage = config["candidate"]["storage"]
    if storage != "local-per-history-v1":
        raise ValueError("Expected a persistent local evaluation")
    counts = Counter()
    for history in sorted((directory / "tasks").glob("*/history-*")):
        panel = history.parent.name
        arena = panel in {"travel", "search", "shopping"}
        online = panel in {"db", "alfworld"}
        if arena or online:
            counts["native_artifacts"] += verify_trajectory(history, directory)
        native_steps = {}
        if online and (history / "trajectory.json").is_file():
            manifest = json.loads((history / "trajectory.json").read_bytes())
            native = json.loads((history / manifest["receipt"]).read_bytes())
            rows = [*native["rows"], *([native["pending"]] if native.get("pending") else [])]
            native_steps = {row["index"]: row["arms"].get("best_memory", {}) for row in rows}
        with closing(read_only(history / "memory.sqlite3")) as db, closing(
            read_only(history / "vectors.sqlite3"),
        ) as vectors:
            counts["histories"] += 1
            scopes = db.execute("SELECT tenant,space FROM spaces").fetchall()
            if len(scopes) != 1 and not ((arena or online) and not scopes):
                raise ValueError("Expected one isolated space per history")
            for ref, tenant, space, count in vectors.execute("SELECT ref,tenant,space,count(*) FROM chunks GROUP BY ref"):
                ref = json.loads(ref)
                if (tenant, space) != scopes[0] or (ref["space"]["tenant_id"], ref["space"]["space_id"]) != scopes[0]:
                    raise ValueError("Vector belongs to a different history")
                reopen(db, history, ref)
                counts["vectors"] += count
            for question in sorted((history / "questions").glob("*.json")):
                row = json.loads(question.read_bytes())
                counts["questions"] += 1
                if row.get("archive_state") == "retention_blocked":
                    counts["retention_blocked"] += 1
                    continue
                counts["verified_delivery_groups"] += verify_delivery_groups(row["evidence"])
                delivered = []
                history_size = row["results"]["history_size"] if arena else None
                for item in row["evidence"]:
                    exact = reopen_evidence(db, history, item)
                    for origin in item["sources"]:
                        source = reopen(db, history, origin)
                        if arena and (type(source.ordinal) is not int or not 0 <= source.ordinal < history_size):
                            raise ValueError("An interactive prompt cites a source not yet observed")
                        counts["source_links"] += 1
                    delivered.append(exact)
                if arena:
                    context = "\n".join(item.text for item in delivered)
                    prompt = MEMORY_CONTEXT_OPEN + (context or "None") + MEMORY_QUERY_SEPARATOR + row["question"]["text"]
                    if (row["context"] != context or row["requests"]["memory_prompt"] != prompt
                            or row["results"]["context_sha256"] != fingerprint(context or "None")):
                        raise ValueError("Reconstructed memory prompt differs from the interactive request")
                    counts["contexts"] += 1
                    counts["delivered_versions"] += len(delivered)
                    continue
                if online:
                    rebuilt = evidence_text(delivered)
                    query = row["question"]["text"]
                    augmented = "Memories:\n\n" + rebuilt + "\n\n" + query if rebuilt else query
                    messages = row["requests"]["messages"]
                    expected = native_steps.get(row["results"]["episode"], {}).get("initial_messages_sha")
                    if row["context"] != rebuilt or messages[row["results"]["message_index"]]["content"] != augmented:
                        raise ValueError("Reconstructed memory differs from the interactive messages")
                    if expected:
                        if messages_digest(messages) != expected:
                            raise ValueError("Interactive memory messages differ from the native request fingerprint")
                        counts["native_message_fingerprints"] += 1
                    counts["contexts"] += 1
                    counts["delivered_versions"] += len(delivered)
                    continue
                if panel == "persona":
                    saved = row["context"]
                    rebuilt = evidence_text(delivered)
                    expected = row["results"]["delivery"]
                    digest = expected["context_sha256"] if expected else None
                    message = row["requests"]["best_memory"]["messages"][-1]["content"]
                    if not message.startswith("Memories:\n\n" + rebuilt + "\n\n"):
                        raise ValueError("Persona request does not contain the reconstructed context")
                else:
                    saved = row["context"].get("configured", "")
                    if panel in MAB:
                        from official_memoryagentbench import render_context as render_document

                        rebuilt, _ = render_document([(index, item.text) for index, item in enumerate(delivered)],
                                                     config["budget_chars"])
                    else:
                        rebuilt, _ = render_context(delivered, config["budget_chars"], None, ref_name=lambda _: "")
                    digest = row["results"]["arms"]["configured"].get("context_sha256")
                if saved != rebuilt or (digest is not None and sha256(rebuilt.encode()).hexdigest() != digest):
                    raise ValueError("Reconstructed delivery differs from evaluation")
                counts["contexts"] += int(digest is not None)
                counts["delivered_versions"] += len(delivered)
    if not counts["contexts"] or not counts["vectors"]:
        raise ValueError("No retained context or vector index to verify")
    return {"preset": config["candidate"]["preset"], "configuration_sha256": runtime["evaluation"]["config_sha256"],
            **counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(audit(parser.parse_args().directory), indent=2))
