"""为已冻结的 Persona 原生竞品批次补跑 BM25 和全历史基础参照。"""

import argparse
import asyncio
from dataclasses import replace
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from types import SimpleNamespace

from openai import APIError, AsyncOpenAI

from best_memory import AccessContext, BestMemory, Evidence, SourceRef, SpaceRef
from best_memory.openai_model import EmptyCompletionError
from best_memory.presets import default_config
from configured_candidate import CONFIGURED
from generation_gate import GenerationGate
from local_evaluation import write_json
from omni_delivery import render_context
from omni_dialogue import DialogueCall, digest, ingest
import omni_persona as persona
from omni_persona_matched_memos import GATEWAY_AUDIT, Gateway, batch_plan, verified_gateway_calls, verify_pair
from omni_persona_memos import MEMOS, verify_answer
from paired_round_report import paired
from product_report import group_interval, timings


BASELINES = ("bm25", "full_history")
ARMS = (CONFIGURED, MEMOS, *BASELINES)


async def source_only(identity, path, query, *, budget, limit):
    """在相同 SDK 初排上运行 BM25，另按原序交付每条可见消息。"""
    history = persona.history(path)
    space = SpaceRef("evaluation", identity["case"])
    access = AccessContext(space.tenant_id, identity["case"], {space}, {space})
    minimal = default_config()
    config = replace(minimal, bindings=tuple(
        replace(binding, plugin_id="lexical.bm25") if binding.name == "search" else binding
        for binding in minimal.bindings
    ))
    async with BestMemory(config=config, environ={}) as sdk:
        started = perf_counter()
        await ingest(sdk.engine, access, space, history, vectors=False)
        indexed = perf_counter()
        hits = await sdk.engine.recall(
            access, query, budget, limit=limit, overhead=lambda item, _: len(item.speaker) + 4,
        )
        recall_ms = (perf_counter() - indexed) * 1000
    lexical, selected = render_context(hits, budget, None)
    direct = [Evidence(ref=SourceRef(space, "inline", source_id, "1"), text=text, title="",
                       subject=speaker, speaker=speaker, occurred_at=at, score=0)
              for _, source_id, at, speaker, text in history]
    full, refs = render_context(direct, sum(len(item.text) + len(item.speaker) + 4 for item in direct), None)
    if refs != [row[1] for row in history]:
        raise ValueError("Full History dropped a visible source")
    if selected != [item.ref.source_id for item in hits] or len(lexical) > budget or len(selected) > limit:
        raise ValueError("BM25 rendering changed delivery or exceeded the shared budget")
    phases = {"formation_ms": (indexed - started) * 1000, "recall_ms": recall_ms}
    return {"bm25": (lexical, selected, phases), "full_history": (full, refs, {})}


def summarize(rows):
    """显式记录四臂共同分母及各配对分母。置信区间按完整历史重抽。"""
    common = [row for row in rows if all(type(row["arms"].get(name, {}).get("correct")) is bool for name in ARMS)]
    comparisons = {}
    for right, left in ((CONFIGURED, MEMOS), (CONFIGURED, "bm25"), (CONFIGURED, "full_history"),
                        (MEMOS, "bm25"), (MEMOS, "full_history"), ("bm25", "full_history")):
        comparison = paired(rows, left, right)
        deltas = {row["ordinal"]: [int(row["arms"][right]["correct"]) - int(row["arms"][left]["correct"])]
                  for row in rows if all(type(row["arms"].get(name, {}).get("correct")) is bool
                                        for name in (left, right))}
        comparison["paired_ci95"] = group_interval(deltas)
        comparisons[f"{right}_vs_{left}"] = comparison
    return {"attempted": len(rows), "common_valid": len(common),
            "common_correct": {name: sum(row["arms"][name]["correct"] for row in common) for name in ARMS},
            "comparisons": comparisons,
            "timings_ms": {name: {phase: timings([row["arms"][name][phase] for row in rows
                                                  if phase in row["arms"].get(name, {})])
                                  for phase in ("formation_ms", "recall_ms", "answer_ms")} for name in ARMS}}


def public_arms(receipt):
    """仅复用同环境核验通过的原生判分，保留两臂各自的耗时。"""
    if not receipt["shared_roles_verified"]:
        return {}
    return {name: {key: arm[key] for key in ("correct", "context_sha256", "formation_ms", "recall_ms")}
            for name, arm in receipt["rows"][0]["arms"].items()}


async def baseline_answer(client, gate, protocol, task, evidence):
    """实际调用原生答题模板。回执记录来源和联合摘要，不重复复制全文。"""
    from personamem_v2.pm_responses import extract_choice_answer, pm_response

    _, _, query, options, label, _ = task
    context, refs, phases = evidence
    arm = {"context_sha256": sha256(context.encode()).hexdigest(), "source_ids": refs,
           "context_chars": len(context), **phases}
    archive = {}
    gateway = Gateway(client, protocol["model"], gate=gate)
    started = perf_counter()
    try:
        answer, _ = await pm_response(DialogueCall(gateway, protocol, arm, "answer", archive),
                                      protocol["model"], context, query, options)
    except (APIError, EmptyCompletionError, RuntimeError) as exc:
        arm["error"] = type(exc).__name__
    else:
        arm.update(answer=answer, correct=extract_choice_answer(answer, label)[0],
                   usage=archive["answer"].get("usage"))
    arm.update(gateway=gateway.audit, answer_ms=(perf_counter() - started) * 1000)
    await check_answer(protocol, task, evidence, arm)
    return arm


async def check_answer(protocol, task, evidence, arm):
    """离线重建证据及上游原生答题交换，复算已保存的评分。"""
    _, _, query, options, label, _ = task
    context, refs, _ = evidence
    calls = arm["gateway"]
    if (arm["context_sha256"] != sha256(context.encode()).hexdigest()
            or arm["source_ids"] != refs or arm["context_chars"] != len(context)
            or arm["answer_calls"] != len(calls)
            or any((call["model"], call["thinking"], call["max_tokens"], call["temperature"], call["top_p"])
                   != (protocol["model"], protocol["answer_thinking"], protocol["answer_max_tokens"], 0, 1)
                   for call in calls)
            or ("error" in arm) == ("correct" in arm)):
        raise ValueError("Different Persona baseline evidence or generation contract")
    if "correct" in arm:
        if not calls or not verified_gateway_calls(calls, GATEWAY_AUDIT):
            raise ValueError("Unverified Persona baseline generation")
        await verify_answer(protocol, query, options, label, context, arm)


def write_bytes(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def reusable_receipts(directory, plan):
    """选取同一原生批次内入模顺序一致、两条基础参照均有判分的旧回执。"""
    previous = json.loads((directory / "plan.json").read_bytes())
    summary = json.loads((directory / "summary.json").read_bytes())
    if (summary["plan_sha256"] != digest(directory / "plan.json")
            or any(previous[key] != plan[key] for key in (
                "batch_plan_sha256", "reference_commit", "endpoint_sha256", "task_inputs",
                "bm25_budget", "full_history_budget",
            ))):
        raise ValueError("Previous Persona baseline plan differs from this matched batch")
    usable = {}
    for entry in plan["entries"]:
        ordinal = str(entry["ordinal"])
        if ordinal not in summary["receipts"]:
            continue
        path = directory / f'{entry["ordinal"]:03}.json'
        raw = path.read_bytes()
        saved = json.loads(raw)
        receipt_sha = sha256(raw).hexdigest()
        if receipt_sha != summary["receipts"][ordinal]:
            raise ValueError("Previous Persona baseline receipt changed")
        if saved["entry"] == entry and all(type(saved["arms"][name].get("correct")) is bool for name in BASELINES):
            usable[ordinal] = receipt_sha
    return usable


async def execute(args):
    """冻结已完成集合并逐题归档，使用同一题单离线验收或恢复。"""
    batch = args.batch.resolve()
    output = args.output.resolve()
    if output == batch or output.is_relative_to(batch):
        raise ValueError("Expected a separate baseline results directory")
    original = json.loads((batch / "batch.plan.json").read_bytes())
    native, candidates = persona.inputs(args.root, published_contexts=False)
    native["answer_thinking"] = original.get("answer_thinking", True)
    expected, tasks = batch_plan(native, candidates, len(original["entries"]), original.get("skip", 0))
    if {key: value for key, value in original.items() if key != "scheduler"} != expected:
        raise ValueError("Different frozen Persona task order")
    path, combined = output / "plan.json", output / "summary.json"
    frozen = json.loads(path.read_bytes()) if path.exists() or args.verify else None
    completed = ([entry["ordinal"] for entry in frozen["entries"]] if frozen else [
        i for i in range(1, len(tasks) + 1) if (batch / "tasks" / f"{i:03}" / "paired.json").is_file()
    ])
    if not completed or completed != sorted(set(completed)) or not all(1 <= i <= len(tasks) for i in completed):
        raise ValueError("Expected a nonempty ordered snapshot of completed histories")
    entries, units = [], []
    batch_runtime = json.loads((batch / "batch.runtime.json").read_bytes())
    for ordinal in completed:
        task = tasks[ordinal - 1]
        receipt_path = batch / "tasks" / f"{ordinal:03}" / "paired.json"
        reference_sha = digest(receipt_path)
        receipt = await verify_pair(SimpleNamespace(output=receipt_path), native, task)
        protocol = receipt["protocol"]
        if (digest(receipt_path) != reference_sha
                or protocol["endpoint_sha256"] != batch_runtime["endpoint_sha256"]
                or protocol["execution_order"] != expected["entries"][ordinal - 1]["execution_order"]):
            raise ValueError("Changed Persona reference receipt or model contract")
        entries.append({"ordinal": ordinal, "reference_sha256": reference_sha,
                        "answer_order": list(BASELINES if len(entries) % 2 == 0 else reversed(BASELINES))})
        units.append((task, receipt))
    plan = {"formal": False, "scope": "completed-public-persona-development", "batch_plan_sha256": digest(batch / "batch.plan.json"),
            "reference_commit": batch_runtime["commit"], "runner_sha256": digest(Path(__file__)),
            "endpoint_sha256": batch_runtime["endpoint_sha256"], "task_inputs": native["task_inputs"],
            "bm25_budget": "reference-char-and-count", "full_history_budget": "all-visible-messages", "entries": entries}
    reuse_from = args.reuse_from.resolve() if args.reuse_from else None
    if reuse_from == output:
        raise ValueError("Expected a separate directory for reused baseline receipts")
    reused = (frozen["reused_receipts"] if frozen is not None else
              reusable_receipts(reuse_from, plan) if reuse_from else {})
    plan["reused_receipts"] = reused
    if frozen is not None and frozen != plan:
        raise ValueError("Frozen baseline plan or reference receipts changed")
    if frozen is None:
        write_json(path, plan)

    gate = client = None
    if not args.verify and any(
        str(i) not in reused and not (output / f"{i:03}.json").exists() for i in completed
    ):
        endpoint = os.environ["MODEL_ENDPOINT"]
        if sha256(endpoint.encode()).hexdigest() != plan["endpoint_sha256"]:
            raise ValueError("Expected the frozen Qwen gateway")
        if scheduler := original.get("scheduler"):
            gate = GenerationGate(args.gate)
            if gate.identity != scheduler["generation_gate"]:
                raise ValueError("Expected the original shared generation gate")
            gate.metrics = output / "generation.jsonl"
        client = AsyncOpenAI(base_url=endpoint, api_key=os.environ["BEST_MEMORY_API_KEY"], timeout=180, max_retries=0)

    rows = []
    try:
        for entry, (task, receipt) in zip(entries, units, strict=True):
            protocol = receipt["protocol"]
            evidence = await source_only(*task[:3], budget=protocol["budget"], limit=protocol["limit"])
            target = output / f'{entry["ordinal"]:03}.json'
            arms = public_arms(receipt)
            prior_sha = reused.get(str(entry["ordinal"]))
            if target.exists() or args.verify or prior_sha:
                source = target
                copying = prior_sha is not None and not target.exists() and not args.verify
                if copying:
                    if reuse_from is None:
                        raise ValueError("Supply the original baseline directory to resume copying frozen receipts")
                    source = reuse_from / target.name
                raw = source.read_bytes()
                if prior_sha and sha256(raw).hexdigest() != prior_sha:
                    raise ValueError("Reused Persona baseline receipt differs from the frozen plan")
                saved = json.loads(raw)
                if saved["entry"] != entry or saved["identity"] != task[0]:
                    raise ValueError("Saved Persona baseline task differs")
                for name in BASELINES:
                    arm = saved["arms"][name]
                    await check_answer(protocol, task, evidence[name], arm)
                    arms[name] = arm
                if saved["arms"] != arms:
                    raise ValueError("Saved Persona reference arms differ")
                if copying:
                    # 本轮引用旧回执的字节摘要，复制时保留原件的编码和格式。
                    write_bytes(target, raw)
            else:
                for name in entry["answer_order"]:
                    arms[name] = await baseline_answer(client, gate, protocol, task, evidence[name])
                write_json(target, {"entry": entry, "identity": task[0], "arms": arms})
            rows.append({"ordinal": entry["ordinal"], "arms": arms})
            if not args.verify:
                print(f"Baseline receipts {len(rows)}/{len(entries)}", flush=True)
    finally:
        if client is not None:
            await client.close()
    summary = {"plan_sha256": digest(path), "receipts": {str(i): digest(output / f"{i:03}.json") for i in completed},
               "reused": len(reused), **summarize(rows)}
    if args.verify:
        if json.loads(combined.read_bytes()) != summary:
            raise ValueError("Saved Persona baseline summary differs")
    else:
        write_json(combined, summary)
    print(json.dumps(summary, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Persona 原生运行资产根目录")
    parser.add_argument("--batch", type=Path, required=True, help="原生匹配批次的 result 目录")
    parser.add_argument("--output", type=Path, required=True, help="独立的基础参照归档目录")
    parser.add_argument("--gate", type=Path, help="正在共享的生成限流目录")
    parser.add_argument("--reuse-from", type=Path, help="复用同一匹配批次已复核的基础参照目录")
    parser.add_argument("--verify", action="store_true", help="离线重建两条基础参照并核验原生判分")
    args = parser.parse_args()
    if args.verify:
        asyncio.run(execute(args))
    else:
        args.output.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (args.output / ".lock").open("a+b") as lock:
            flock(lock, LOCK_EX | LOCK_NB)
            asyncio.run(execute(args))


if __name__ == "__main__":
    main()
