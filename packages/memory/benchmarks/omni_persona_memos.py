"""用 OmniMemEval 对比原生 MemOS OSS 和已审计的 PersonaMem-v2 推荐版回执。"""

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter

import httpx
from openai import APIError, AsyncOpenAI

from best_memory.openai_model import EmptyCompletionError
import omni_persona as persona
from omni_dialogue import DialogueCall, atomic_json, digest
from paired_round_report import paired
from product_compare import MemOSMemory
from product_report import group_interval, timings
from replay_omni_contexts import SavedCall


MEMOS = "memos-oss"
MEMOS_COMMIT = "3a16e5fe3048a209f722806f4123fa2e533588fd"
MEMOS_ARCHIVE_SHA = "b65dc4b17f4d45ee6973a215b0f1f1dccdb91d8270fd104d4c3316e7aa9481d1"


def prepare(args):
    """绑定原生题目和已经通过独立审计的参考臂，保持原参考臂的版本。"""
    original, tasks = persona.inputs(args.root)
    directory = args.reference / "run"
    report = json.loads((args.reference / "report.json").read_bytes())
    answers = json.loads((directory / "answers.json").read_bytes())
    reference = answers["protocol"]
    answer_sha = digest(directory / "answers.json")
    if (answer_sha != report["receipt_sha256"] or report["protocol"] != reference
            or original.keys() != reference.keys()
            or any(original[k] != reference[k] for k in original if k != "evaluation")
            or reference["evaluation"]["track"] != "development" or report["valid"] < 100
            or report["verified_retrievals"] != persona.COUNT or len(answers["rows"]) != persona.COUNT):
        raise ValueError("Expected an audited Persona reference with the same inputs and answer protocol")
    _, retrieval_sha, jobs = persona.restore(directory, reference, tasks)
    if retrieval_sha != report["retrieval_sha256"] or retrieval_sha != answers["retrieval_sha256"]:
        raise ValueError("Reference retrieval and answers differ")
    archive = args.runtime / f"memos-{MEMOS_COMMIT}.tar.gz"
    smoke_path = args.runtime / "product-pinned-smoke.json"
    smoke = json.loads(smoke_path.read_bytes())
    if (digest(archive) != MEMOS_ARCHIVE_SHA or smoke["health"] != "healthy"
            or not smoke["synchronous_write"] or not smoke["recall_matches"]):
        raise ValueError("Expected the pinned MemOS runtime and a completed write/recall smoke test")
    protocol = {
        "formal": False, "scope": "exposed-persona-omni-v1", "baseline": reference,
        "reference_answer_sha256": answer_sha, "reference_audit_sha256": digest(args.reference / "report.json"),
        "reference_retrieval_sha256": retrieval_sha, "endpoint_sha256": answers["endpoint_sha256"],
        "units_sha256": persona.fingerprint([task[0] for task in tasks[:args.count]]),
        "count": args.count, "runner_sha256": digest(Path(__file__)),
        "runtime": {"project": "MemOS OSS", "commit": MEMOS_COMMIT, "source_sha256": MEMOS_ARCHIVE_SHA,
                    "smoke_sha256": digest(smoke_path), "api_version": smoke["api"],
                    "worker_port": smoke["worker_port"], "tokenizer_revision": smoke["tokenizer_revision"],
                    "adapter_sha256": digest(Path(__file__).with_name("product_compare.py")),
                    "method": "fast", "budget": persona.BUDGET, "limit": persona.LIMIT,
                    "memory_timeout_seconds": args.memory_timeout, "concurrency": args.jobs},
    }
    return protocol, list(zip(tasks, jobs, answers["rows"], strict=True))[:args.count]


async def verify_answer(protocol, query, options, label, context, arm):
    """用原生模板和布尔判分复核已保存的交换，模型输出保持原件。"""
    from personamem_v2.pm_responses import extract_choice_answer, pm_response

    if "correct" not in arm:
        return 0
    client = SavedCall(protocol, arm, "answer")
    output, _ = await pm_response(client, protocol["model"], context, query, options)
    if not client.verified or extract_choice_answer(output, label)[0] is not arm["correct"]:
        raise ValueError("Official Persona answer differs from saved scoring")
    return 1


async def dispatch(task, protocol, server, model):
    from personamem_v2.pm_responses import extract_choice_answer, pm_response

    (identity, path, _, _, _, _), (_, query, options, label, _), old = task
    arm = {}
    memory = MemOSMemory(server, "fast", persona.LIMIT, persona.BUDGET)
    visible = persona.history(path)
    begun = perf_counter()
    stage = "formation"
    try:
        await memory.ingest([(source, role, time, text) for _, source, time, role, text in visible], 0)
        formed = perf_counter()
        arm["formation_ms"] = (formed - begun) * 1000
        stage = "recall"
        context = await memory.search(query)
        arm.update(recall_ms=(perf_counter() - formed) * 1000, context=context,
                   context_sha256=sha256(context.encode()).hexdigest(), context_chars=len(context))
        stage = "answer"
        output, _ = await pm_response(DialogueCall(model, protocol["baseline"], arm, "answer"),
                                      protocol["baseline"]["model"], context, query, options)
        arm.update(answer=output, correct=extract_choice_answer(output, label)[0])
    except (httpx.HTTPError, APIError, RuntimeError, EmptyCompletionError) as exc:
        arm.update(error=type(exc).__name__, error_stage=stage)
    arm.update(history_messages=len(visible), seconds=perf_counter() - begun)
    return {"case": identity["case"], "index": identity["index"], "row_idx": identity["row_idx"],
            "arms": {MEMOS: arm, persona.PRODUCT: old["arms"][persona.PRODUCT]}}


async def verify(protocol, units, rows):
    """先核对固定参考原件，再核对已完成的 MemOS 上下文、失败和官方判分。"""
    if not rows.keys() <= {t[0][0]["row_idx"] for t in units}:
        raise ValueError("Unexpected question in MemOS checkpoint")
    graded = Counter()
    for task, (_, query, options, label, contexts), old in units:
        identity = task[0]
        if any(old[k] != v for k, v in identity.items()):
            raise ValueError("Reference question differs")
        reference = old["arms"][persona.PRODUCT]
        graded[persona.PRODUCT] += await verify_answer(protocol["baseline"], query, options, label,
                                                       contexts[persona.PRODUCT], reference)
        if (row := rows.get(identity["row_idx"])) is None:
            continue
        arm = row["arms"][MEMOS]
        if ((row["case"], row["index"]) != (identity["case"], identity["index"])
                or row["arms"][persona.PRODUCT] != reference or set(row["arms"]) != {MEMOS, persona.PRODUCT}
                or ("error" in arm) == ("correct" in arm)
                or ("context" in arm and (len(arm["context"]) != arm["context_chars"]
                                         or sha256(arm["context"].encode()).hexdigest() != arm["context_sha256"]))):
            raise ValueError("Stored Persona product row differs from original evidence")
        if "correct" in arm:
            graded[MEMOS] += await verify_answer(protocol["baseline"], query, options, label, arm["context"], arm)
    return graded


def summarize(rows, count, graded):
    stats = paired(list(rows.values()), MEMOS, persona.PRODUCT)
    arms = [r["arms"][MEMOS] for r in rows.values()]
    deltas = {r["case"]: [int(r["arms"][persona.PRODUCT]["correct"]) - int(r["arms"][MEMOS]["correct"])]
              for r in rows.values() if all("correct" in arm for arm in r["arms"].values())}
    return {**stats, "groups": len(deltas), "intended": count, "verified_grades": graded,
            "group_bootstrap_95": group_interval(deltas), "memos_failures": Counter(
                f"{a['error_stage']}:{a['error']}" for a in arms if "error" in a),
            "memos_answer_calls": sum(a.get("answer_calls", 0) for a in arms),
            "memos_formation_ms": timings([a["formation_ms"] for a in arms if "formation_ms" in a]),
            "memos_recall_ms": timings([a["recall_ms"] for a in arms if "recall_ms" in a])}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("run", "verify"))
    for name in ("root", "reference", "runtime", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--count", type=int, default=persona.COUNT)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--memory-timeout", type=int, default=900)
    args = parser.parse_args()
    if not 1 <= args.count <= persona.COUNT or args.jobs < 1 or args.memory_timeout < 1:
        parser.error("Invalid question count, concurrency or memory timeout")
    protocol, units = prepare(args)
    receipt = args.output
    rows = {}
    if receipt.is_file():
        doc = json.loads(receipt.read_bytes())
        if doc["protocol"] != protocol:
            raise ValueError("Checkpoint protocol differs")
        rows = {r["row_idx"]: r for r in doc["rows"]}
        if len(rows) != len(doc["rows"]):
            raise ValueError("Duplicate question in checkpoint")
    elif args.phase == "verify":
        raise FileNotFoundError(receipt)
    graded = await verify(protocol, units, rows)
    if args.phase == "verify":
        print(json.dumps({"receipt_sha256": digest(receipt), **summarize(rows, args.count, graded)}, indent=2))
        return
    endpoint = os.environ["MODEL_ENDPOINT"]
    if sha256(endpoint.encode()).hexdigest() != protocol["endpoint_sha256"]:
        raise ValueError("Expected the reference answer endpoint")
    async with (
        httpx.AsyncClient(base_url=f"http://127.0.0.1:{protocol['runtime']['worker_port']}",
                          timeout=args.memory_timeout, trust_env=False) as server,
        AsyncOpenAI(base_url=endpoint, api_key=os.environ["BEST_MEMORY_API_KEY"], timeout=180, max_retries=0) as model,
    ):
        health = await server.get("/health", timeout=10)
        health.raise_for_status()
        state = health.json()
        if (state["service"], state["status"], state["version"]) != (
                "memos", "healthy", protocol["runtime"]["api_version"]):
            raise ValueError("Different MemOS service")
        slots = asyncio.Semaphore(args.jobs)

        async def execute(task):
            async with slots:
                row = await dispatch(task, protocol, server, model)
                rows[row["row_idx"]] = row
                atomic_json(receipt, {"protocol": protocol, "rows": [rows[k] for k in sorted(rows)]})
                print("paired", len(rows), flush=True)

        receipt.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        await asyncio.gather(*(execute(u) for u in units if u[0][0]["row_idx"] not in rows))


if __name__ == "__main__":
    asyncio.run(main())
