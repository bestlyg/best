"""从已核验的在线轨迹恢复技能形成和逐题交付，离线运行，不再调用答题或形成模型。"""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from unittest.mock import patch

import agentmemorybench_adapter as adapter
import benchmark_online
from best_memory import Layer, MemoryRef
from best_memory.models import identity
from smoke import digest


def inputs(args):
    """调用方须从评估时的检出加载引擎和适配器，原生复核与回放绑定同一份回执。"""
    raw = args.receipt.read_bytes()
    audit = json.loads(args.native_audit.read_bytes())
    state = benchmark_online.read_checkpoint(raw)
    p, rows = state["protocol"], state["rows"]
    if (audit["receipt_sha256"] != sha256(raw).hexdigest() or audit["attempted"] != len(rows)
            or audit["valid"] < (len(rows) if p["smoke"] else 100)
            or state["pending"] is not None or len(rows) != len(p["panel"])
            or p["memory_profile"] != "trajectory-feedback" or p["embedding"] is not None):
        raise ValueError("Expected a natively audited complete trajectory feedback receipt")
    engine = Path(adapter.__file__).resolve().parents[1] / "src/best_memory"
    code = "".join(digest(path) for path in sorted(engine.rglob("*.py")))
    if (sha256(code.encode()).hexdigest() != p["engine_sha"]
            or digest(Path(adapter.__file__)) != p["adapter_sha"]
            or digest(Path(benchmark_online.__file__)) != p["checkpoint_sha"]):
        raise ValueError("Load the frozen evaluation checkout on PYTHONPATH")
    if p["mode"] == "online" and not args.training_receipt:
        return p, rows, rows
    if p["mode"] != "frozen-holdout" or not args.training_receipt:
        raise ValueError("Only frozen holdout requires a training receipt")
    training = args.training_receipt.read_bytes()
    if sha256(training).hexdigest() != p["training_sha"] or any(r["formation_outputs"] for r in rows):
        raise ValueError("Frozen training receipt differs or holdout learned from its own tasks")
    return p, benchmark_online.read_checkpoint(training)["rows"], rows


async def inventory(memory, scope):
    """核对当前版本的技能能否通过正常证据读取路径。"""
    skills = []
    for ref in await memory.store.candidates(scope):
        if isinstance(ref, MemoryRef) and (await memory.store.record(ref)).layer == Layer.SKILL:
            if not await memory.read_evidence(scope, ref):
                raise ValueError("Current skill has no readable evidence")
            skills.append(ref.version)
    return Counter(skills)


def register_example(origins, space, row):
    """从成功轨迹的原生观察独立推导可交付内容，不调用待验证的提取策略。"""
    arm = row["arms"]["best_memory"]
    history = [m for m in arm["history"] if m["role"] in {"user", "assistant", "tool"}]
    calls = {}
    observed = set()
    for message in history:
        if message["role"] == "assistant":
            for call in message.get("tool_calls", ()):
                if call["id"] in calls:
                    raise ValueError("Ambiguous tool call identifier in native history")
                calls[call["id"]] = call["function"]
        elif message["role"] == "tool":
            key = message["tool_call_id"]
            if key not in calls:
                raise ValueError("Tool observation without a preceding call")
            observed.add(key)
    if not observed:
        return
    request = next(m["content"] for m in history if m["role"] == "user")
    actions = [action for key, action in calls.items() if key in observed]
    history.append({"role": "environment", "outcome": benchmark_online.task_feedback(arm)})
    body = "\n".join(json.dumps(m, sort_keys=True, ensure_ascii=False) for m in history)
    parent = MemoryRef(space, identity("trajectory", body), 1)
    ref = MemoryRef(space, identity("example", parent.memory_id), 1)
    origins[ref] = (row["index"], parent, {"request": request, "actions": actions})


def delivery(instance, task, arm, origins):
    """仅使用首次模型调用之前的原生消息，核对交付后的全量首轮消息指纹。"""
    history = arm["history"]
    end = next((i for i, m in enumerate(history) if m["role"] == "assistant"), len(history))
    prompt = history[:end]
    pos = max(i for i, m in enumerate(prompt) if m["role"] == "user")
    hits = []
    examples = []
    indices = []
    recall = instance.memory.recall

    async def observe(*args, **kwargs):
        evidence = await recall(*args, **kwargs)
        for item in evidence:
            if item.layer not in (Layer.SKILL, "example") or item.request_only or not isinstance(item.ref, MemoryRef):
                raise ValueError("Unexpected evidence in trajectory delivery")
            if item.layer == "example":
                if item.ref not in origins:
                    raise ValueError("No successful prior trajectory for delivered example")
                index, parent, payload = origins[item.ref]
                record = await instance.memory.store.record(item.ref)
                if (record.parents != (parent,) or item.title != payload["request"]
                        or item.text != json.dumps(payload, ensure_ascii=False)):
                    raise ValueError("Delivered example differs from its native trajectory")
                indices.append(index)
            dest = examples if item.layer == "example" else hits
            dest.append([item.ref.memory_id, item.ref.version])
        if len(examples) > instance.example_limit:
            raise ValueError("Example delivery exceeds the configured limit")
        return evidence

    with patch.object(instance.memory, "recall", observe):
        result = instance.use_memory(task, prompt)
    if benchmark_online.messages_digest(result) != arm["initial_messages_sha"]:
        raise ValueError("First model input differs from reconstructed delivery")
    content = result[pos]["content"]
    original = prompt[pos]["content"]
    added = len(content) - len(original)
    if not content.endswith(original) or added > instance.budget or bool(hits or examples) != bool(added):
        raise ValueError("Invalid reconstructed memory delivery")
    return dict(chars=added, skills=hits, examples=examples, example_origins=indices,
                initial_messages_sha=arm["initial_messages_sha"])


def reconstruct(p, training, rows):
    """开发时严格先读后写，留出只读一次性恢复的开发状态，逐题核对形成请求边界。"""
    records = [item for row in training for item in row["formation_outputs"]]
    model = adapter.ReplayableFormationModel(None, records)
    instance = adapter.AgentMemoryBenchMemory(dict(
        profile=p["memory_profile"], budget=p["budget"], limit=p["limit"], curator_model=model,
        max_support_chars=p["max_support_chars"],
        include_related_support=p["include_related_support"], example_limit=p["example_limit"],
        allow_revisions=p["allow_revisions"], max_revision_target_chars=p["max_revision_target_chars"],
    ))
    task = p["bench"]
    trace = []
    origins = {}
    cursor = 0
    try:
        space, scope = instance._access(task)
        for row in training:
            arm = row["arms"]["best_memory"]
            if p["mode"] == "online":
                trace.append(dict(index=row["index"], **delivery(instance, task, arm, origins)))
            if type(arm["correct"]) is bool:
                instance.update_memory(task, arm["history"], benchmark_online.task_feedback(arm))
                if instance.example_limit and arm["correct"]:
                    register_example(origins, space, row)
            cursor += len(row["formation_outputs"])
            if model.cursor != cursor:
                raise ValueError("Formation replay crossed a task boundary")
        model.finish_replay()
        if p["mode"] == "frozen-holdout":
            for row in rows:
                arm = row["arms"]["best_memory"]
                trace.append(dict(index=row["index"], **delivery(instance, task, arm, origins)))
        versions = instance.runner.run(inventory(instance.memory, scope))
    finally:
        instance.close()
    return dict(
        formation_requests=cursor, proposals=Counter(
            m["operation"] for rec in records for m in rec["response"]["memories"]
        ), readable_versions=versions, queries=len(trace),
        hits=Counter(len(r["skills"]) for r in trace),
        examples=Counter(len(r["examples"]) for r in trace),
        distinct_examples=len({key for r in trace for key, _ in r["examples"]}),
        distinct_skills=len({key for r in trace for key, _ in r["skills"]}),
        median_chars=median(r["chars"] for r in trace), max_chars=max(r["chars"] for r in trace),
    ), trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("receipt", "native-audit", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--training-receipt", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Expected a new output")
    summary, trace = reconstruct(*inputs(args))
    with args.output.open("x") as stream:
        json.dump(dict(receipt_sha256=digest(args.receipt), native_audit_sha256=digest(args.native_audit),
                       script_sha256=digest(Path(__file__)), summary=summary, reconstructed=trace), stream)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
