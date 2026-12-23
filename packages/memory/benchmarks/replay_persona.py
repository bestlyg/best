"""按 PersonaMem-v2 官方选项映射和评分函数离线复核产品回执，不请求模型。"""

import argparse
import asyncio
from collections import defaultdict
from contextlib import closing
import csv
from dataclasses import asdict
import json
from pathlib import Path
from shutil import copytree
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from benchmark_order import check_arm_order
from best_memory import BestMemory, MemoryRef, ReadScope, SpaceRef, SourceRef
from best_memory.models import TextSpan
from best_memory.text import project_spans
from product_baseline import fingerprint, selection_digest
from smoke import digest, evidence_text, read_personas


def verify(receipt, persona, ledger, upstream):
    """先核对冻结历史、用户和选项，逐臂重算官方判分，包括非共同有效题中的已完成侧。"""
    doc = json.loads(receipt.read_bytes())
    p = doc["protocol"]
    suite = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())
    if fingerprint(p) != suite["panels"]["persona"]["protocol_sha256"]:
        raise ValueError("Different PersonaMem v1 protocol")
    grades = regrade(doc, persona, ledger, upstream, "val", p["count"])
    if grades["valid"] < 100:
        raise ValueError("Insufficient PersonaMem pairs")
    return {"receipt_sha256": digest(receipt), **grades}


def verify_run(directory, root, *, verify_archive=False):
    """只接受结算后的分级回执，按启动命令重建抽样前的完整用户池。"""
    from evaluate import native, verify_runtime
    from evaluation_tiers import TIERS, summarize
    from full_protocol import full_options, full_receipt

    summary = directory / "summary.json"
    run = json.loads(summary.read_bytes())
    receipt = directory / "persona.json"
    cmd, _, arms = native("persona", root)
    split = "val"
    if run["tier"] == "full":
        if (run["phase"] != "public" or run["failures"] or set(run["panels"]) != set(run["results"])
                or "persona" not in run["results"]):
            raise ValueError("Expected a settled public Full run")
        full_options(cmd, "persona", argparse.Namespace(root=root, validation_from=None, persona_ledger=None))
        stats = full_receipt(receipt, "persona", arms, run["commit"], cmd)
        if stats != {k: v for k, v in run["results"]["persona"].items() if k != "elapsed_seconds"}:
            raise ValueError("Different Full PersonaMem receipt")
        doc = json.loads(receipt.read_bytes())
        verify_runtime("persona", doc["protocol"], run["runtime"])
        split = "benchmark"
    elif run["runtime"]["evaluation"]["config"].get("candidate"):
        from configured_candidate import assembly_stats

        if run["phase"] != "development" or run["failures"] or run["panels"] != ["persona"]:
            raise ValueError("Expected a settled configured development run")
        doc = json.loads(receipt.read_bytes())
        verify_runtime("persona", doc["protocol"], run["runtime"])
        stats = {**summarize(receipt, *arms), **assembly_stats(doc)}
        if (stats != {k: v for k, v in run["results"]["persona"].items() if k != "elapsed_seconds"}
                or stats["attempted"] != TIERS[run["tier"]]["persona"] or stats["reused"]):
            raise ValueError("Different configured PersonaMem receipt")
    else:
        from compare_screens import load_run, read_panel

        run, _ = load_run(directory)
        doc, stats = read_panel(directory, run, "persona", arms)
        if stats["attempted"] != TIERS[run["tier"]]["persona"]:
            raise ValueError("Different PersonaMem development count")
    persona, ledger, upstream = (Path(cmd[cmd.index(flag) + 1]) for flag in ("--persona", "--ledger", "--upstream"))
    grades = regrade(doc, persona, ledger, upstream, split, int(cmd[cmd.index("--count") + 1]),
                     archive_dir=directory / "tasks/persona" if verify_archive else None)
    if grades["valid"] != stats["valid"]:
        raise ValueError("Different PersonaMem paired denominator")
    return {"tier": run["tier"], "split": split, "summary_sha256": digest(summary),
            "receipt_sha256": stats["receipt_sha256"], **grades}


async def verify_deliveries(archive_dir, pending, protocol):
    """用隔离的 SQLite 与正文副本回读版本，再复算每条证据和实际交付。"""
    from official_persona import delivery_fingerprints

    counts = {"archived_evidence": 0, "archived_vector_chunks": 0}
    for user, questions in pending.items():
        history = archive_dir / ("history-" + fingerprint(user)[:20])
        space = SpaceRef("evaluation", f"persona:{user}")
        access = ReadScope(space.tenant_id, user, {space})
        with TemporaryDirectory() as temporary:
            snapshot = Path(temporary) / "history"
            copytree(history, snapshot, ignore=lambda _, names: set(names) & {"questions"})
            with closing(sqlite3.connect((snapshot / "vectors.sqlite3").as_uri() + "?mode=ro", uri=True)) as index:
                total, scoped = index.execute(
                    "SELECT COUNT(*), COUNT(CASE WHEN tenant=? AND space=? THEN 1 END) FROM chunks",
                    (space.tenant_id, space.space_id),
                ).fetchone()
            if total != scoped:
                raise ValueError("Archived Persona vector index contains another history")
            counts["archived_vector_chunks"] += scoped
            config = {"bindings": {
                "store": {"plugin_id": "sqlite.store", "options": {"path": str(snapshot / "memory.sqlite3")}},
                "files": {"plugin_id": "local.files", "options": {"path": str(snapshot / "bodies")}},
            }, "files": "files"}
            async with BestMemory(config, environ={}) as app:
                for saved, original, suffix in questions:
                    hits = []
                    for entry in saved["evidence"]:
                        fields = dict(entry["ref"])
                        ref_type = SourceRef if "source_id" in fields else MemoryRef
                        ref = ref_type(SpaceRef(**fields.pop("space")), **fields)
                        item = await app.engine.read_evidence(access, ref, query=saved["question"]["text"])
                        if (item is None or item.request_only or item.layer != entry["layer"]
                                or [asdict(source) for source in item.sources] != entry["sources"]):
                            raise ValueError("Archived Persona evidence differs from the authorized snapshot")
                        spans = tuple(TextSpan(**value) for value in entry["spans"])
                        if any(span.end_char > len(item.text) for span in spans):
                            raise ValueError("Archived Persona span exceeds the stored text")
                        projected = project_spans(item, spans) if spans else item
                        if projected.spans != spans:
                            raise ValueError("Archived Persona span differs from the SDK projection")
                        hits.append(projected)
                    context = evidence_text(hits)
                    row = saved["results"]
                    if (context != saved["context"] or len(hits) > protocol["limit"]
                            or len(context) > protocol["budget"] or len(hits) != row["evidence_count"]
                            or (row["delivery"] is not None and (
                                delivery_fingerprints(hits, context) != row["delivery"]
                                or selection_digest(hits) != row["selection_sha256"]
                            )) or (row["delivery"] is None and hits)):
                        raise ValueError("Archived Persona delivery differs from the SDK evidence")
                    request = [original[0], {"role": "user", "content": "Memories:\n\n" + context + "\n\n" + suffix}]
                    if saved["requests"]["best_memory"]["messages"] != request:
                        raise ValueError("Archived Persona model input differs from the reconstructed delivery")
                    counts["archived_evidence"] += len(hits)
    return counts


def regrade(doc, persona, ledger, upstream, split, population, *, archive_dir=None):
    """核对题目、选项与官方判分。开发筛选还需由原始用户池重现本批题单。"""
    p = doc["protocol"]
    source = persona / "benchmark/text" / f"{split}.csv"
    if (p["persona_split"] != split or digest(source) != p["persona_sha"] or digest(ledger) != p["ledger_sha"]
            or digest(upstream / "inference.py") != p["official_inference_sha"]
            or subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"],
                                       text=True).strip() != p["upstream_commit"]):
        raise ValueError("Different PersonaMem evaluation inputs")
    sys.path.insert(0, str(upstream.resolve()))
    from inference import PersonaBenchmarkEvaluator

    evaluator = PersonaBenchmarkEvaluator.__new__(PersonaBenchmarkEvaluator)
    evaluator.chat_history_cache = {}
    users = defaultdict(list)
    with source.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            users[row["persona_id"]].append(row)
    actual = {(r["case"], r["index"]): r for r in doc["rows"]}
    options, features, queries = {}, [], {}
    for user, history, questions in read_personas(persona, ledger, population, p["seed"], wide=True, split=split):
        size = sum(len(message[-1]) for message in history)
        for i, category, query, choices, _ in questions:
            if "screening" in p:
                features.append(((user, i), category, size, len(query)))
            if (user, i) in actual:
                options[user, i] = choices
                queries[user, i] = query
    if "screening" in p:
        from screen_sampling_audit import verify_draw

        verify_draw(p["screening"], "persona", features)
    if (len(actual) != len(doc["rows"]) or len(actual) != p["count"] or set(actual) != set(options)
            or list(options) != [(r["case"], r["index"]) for r in p["panel"]]):
        raise ValueError("Incomplete or duplicate PersonaMem questions")
    if "arm_order" in p or split == "benchmark":
        if digest(Path(__file__).with_name("benchmark_order.py")) != p["order_helper_sha"]:
            raise ValueError("Different PersonaMem order protocol")
        check_arm_order(p["arm_order"], doc["rows"], list(options), p["seed"], ["full_context", "best_memory"])
        # 复用的对照不会发起请求。召回失败时，候选也不会发起答题请求。
        reused = 0
        for row in doc["rows"]:
            requested = row["requested_arms"]
            reused += "full_context" not in requested
            if (list(row["arms"]) != row["arm_order"]
                    or requested != [name for name in row["arm_order"] if name in requested]
                    or ("best_memory" in requested) != (row["delivery"] is not None)
                    or any(row["arms"][name].get("answer_calls", 0) < 1 for name in requested)):
                raise ValueError("Different PersonaMem answer dispatch")
        if reused != p.get("screening", {}).get("reused", 0):
            raise ValueError("Different PersonaMem control reuse count")
    valid = grades = 0
    history_manifest = json.loads(ledger.read_bytes()) if archive_dir is not None else {}
    pending, originals = defaultdict(list), {}
    for (user, index), row in actual.items():
        raw = users[user][index]
        instruction, mapping = evaluator.create_mcq_options(raw["correct_answer"], json.loads(raw["incorrect_answers"]),
                                                            seed=f"personamem-v2/0/{user}/{index}")
        if list(mapping.values()) != options[user, index] or set(row["arms"]) != {"full_context", "best_memory"}:
            raise ValueError("Different PersonaMem options or arms")
        valid += all(type(arm.get("correct")) is bool for arm in row["arms"].values())
        for arm in row["arms"].values():
            if "error" in arm and "correct" not in arm:
                continue
            if (type(arm.get("correct")) is not bool or
                    evaluator.check_mcq_correctness(arm["answer"], raw["correct_answer"], mapping) != arm["correct"]):
                raise ValueError("Official PersonaMem grade differs")
            if archive_dir is not None and evaluator.extract_final_answer(arm["response_text"]) != arm["answer"]:
                raise ValueError("Archived Persona model response differs from the parsed answer")
            grades += 1
        if archive_dir is not None:
            history = archive_dir / ("history-" + fingerprint(user)[:20])
            if user not in originals:
                original = evaluator.load_chat_history(str(persona / history_manifest[user]["history"]), size="32k")
                if json.loads((history / "history.json").read_bytes()) != original:
                    raise ValueError("Archived Persona input history differs from the official history")
                originals[user] = original
            saved = json.loads((history / "questions" / (fingerprint(index)[:20] + ".json")).read_bytes())
            query = queries[user, index]
            suffix = query + "\n\n" + instruction
            if (saved["index"] != index or saved["results"] != row
                    or saved["question"] != {"text": query, "options": mapping, "reference": raw["correct_answer"]}
                    or saved["requests"]["settings"] != {"model": p["model"], "temperature": 0,
                                                         "max_tokens": p["answer_max_tokens"],
                                                         "thinking": p["answer_thinking"]}
                    or saved["requests"]["full_context"] != {"history": "../history.json",
                                                               "append": [{"role": "user", "content": suffix}]}):
                raise ValueError("Archived Persona question or control input differs from the official input")
            pending[user].append((saved, originals[user], suffix))
    archive = {}
    if archive_dir is not None:
        archive = asyncio.run(verify_deliveries(archive_dir, pending, p))
        archive["archived_inputs"] = sum(len(row["requested_arms"]) for row in actual.values())
    return {"auditor_sha256": digest(Path(__file__)),
            "valid": valid, "verified_grades": grades, "users": len({user for user, _ in options}), **archive}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--receipt", type=Path, help="Frozen v1 product receipt")
    source.add_argument("--run-dir", type=Path, help="Completed evaluate.py output directory")
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-archive", action="store_true", help="Also reconstruct archived model inputs and evidence")
    for argument in ("persona", "ledger", "upstream"):
        parser.add_argument("--" + argument, type=Path)
    args = parser.parse_args()
    paths = (args.persona, args.ledger, args.upstream)
    if args.run_dir:
        if any(paths):
            parser.error("Tiered runs use their registered inputs under --root")
        audit = verify_run(args.run_dir, args.root, verify_archive=args.verify_archive)
    else:
        if args.verify_archive or not all(paths):
            parser.error("The v1 audit requires --persona, --ledger and --upstream")
        audit = verify(args.receipt, *paths)
    with args.output.open("x") as stream:
        json.dump(audit, stream, indent=2)
    print(json.dumps(audit))
