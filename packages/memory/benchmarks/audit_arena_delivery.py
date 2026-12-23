"""只读冻结开发轮中已共同完成的任务组，复原实际交付的历史，不重跑模型或发布分数。"""

import argparse
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

from memoryarena_backend import MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR
from product_report import verify_protocol
from smoke import digest


def delivery(body, history, budget, separator):
    """按完整来源逐段匹配。正文可嵌套任意标签和分隔符，不能直接 split。0 仅代表初始占位。"""
    remaining = "" if body == "None" else body
    positions = []
    while remaining:
        matches = [i for i, text in history.items()
                   if remaining == text or (len(text) < len(remaining) and remaining.startswith(text + separator))]
        if len(matches) != 1 or matches[0] in positions:
            raise ValueError("Ambiguous, duplicated or unknown delivered source")
        pos = matches[0]
        positions.append(pos)
        remaining = remaining[len(history[pos]) + len(separator):]
    if (separator.join(history[i] for i in positions) or "None") != body:
        raise ValueError("Incomplete memory delivery")
    # 每条完整证据由适配器额外计一个字符，含首条。
    costs = {i: len(s) + 1 for i, s in history.items()}
    if sum(costs[i] for i in positions) > budget:
        raise ValueError("Delivered sources exceed SDK budget")
    real = [i for i in positions if i]
    return {
        "history": len(history) - int(0 in history),
        "fits": [i for i, cost in costs.items() if i and cost <= budget],
        "max_pack": sum(n <= budget for n in accumulate(sorted(costs[i] for i in costs if i))),
        "delivered": real, "placeholder_index": positions.index(0) if 0 in positions else None,
        "body_chars": len(body) if positions else 0,
        "history_chars": sum(len(s) for i, s in history.items() if i),
    }


def search_body(native, question, format_query):
    """从官方模板和当前问题定位外层正文，逐次确认所有工具轮次仍携带相同的用户消息。"""
    from official_memoryarena_search import normalize_query

    marker = "\0"
    wrapped = MEMORY_CONTEXT_OPEN + marker + MEMORY_QUERY_SEPARATOR + question
    template = format_query(normalize_query(wrapped, question), "QUERY_TEMPLATE_NO_GET_DOCUMENT")
    prefix, suffix = template.split(marker)
    first, = native["api_calls"][0]["raw_request"]["messages"]
    prompt = first["content"]
    if (first["role"] != "user" or not prompt.startswith(prefix) or not prompt.endswith(suffix)
            or any(c["raw_request"]["messages"][0] != first for c in native["api_calls"])):
        raise ValueError("Native search request differs from the frozen question")
    return prompt[len(prefix):-len(suffix)]


def search_groups(root, upstream, data, protocol, rows, *, inspect_source=None):
    """先复核原生双臂，再按时间记录推荐版已经看过的子题、模型输出和工具轨迹。"""
    from official_memoryarena_search import (
        NATIVE_SHA, QUERY_WHITESPACE, SEARCH_ROOT, memory_context_budget, verify_search_arm,
    )

    sys.path.insert(0, str(upstream / SEARCH_ROOT))
    from evaluate_with_openai import parse_judge_response
    from search_agent.prompts import format_query

    panels = root / "receipts/memoryarena-search-panels-v1"
    panel = panels / "panel.json"
    sequences = panels / "browsecomp_all_jsons.jsonl"
    if (digest(data / "progressive_search/data.jsonl") != protocol["dataset"]
            or digest(panel) != protocol["panel"] or digest(sequences) != NATIVE_SHA
            or digest(panels / "browsecomp_plus_decrypted.jsonl") != protocol["ground_truth_sha256"]):
        raise ValueError("Search data differs from frozen panel")
    counts = {g["native_id"]: g["questions"] for g in json.loads(panel.read_bytes())["panels"]["dev"]}
    if list(counts) != protocol["groups"]:
        raise ValueError("Search group order differs")
    wanted = {r["case"] for r in rows}
    questions = {q["id"]: q["question"] for q in map(json.loads, sequences.read_bytes().splitlines())
                 if q["id"] in wanted}
    baseline, candidate = protocol["arms"]
    budget = protocol["candidate_budget"]
    logs = Path(protocol["raw_logs"]).resolve()

    def frozen_v1_answer(native):
        """只重建已登记的 v1 写入。旧采集器在最后一轮仍有工具调用时写入空串。"""
        message = native["api_calls"][-1]["raw_response"]["choices"][0]["message"]
        return "" if message["tool_calls"] else message["content"] or ""

    for row in rows:
        case = row["case"]
        arms = row["arms"]
        if row["index"] != 0 or len(questions[case]) != counts[case]:
            raise ValueError("Search task identity differs")
        if not all(type(arms.get(n, {}).get("correct")) is bool for n in protocol["arms"]):
            continue
        history, sources, steps, control = {}, [], [], []

        def inspect_control(index, native, answer):
            body = search_body(native, questions[case][index - 1], format_query)
            control.append(0 if body == "None" else len(body))

        def inspect_candidate(index, native, answer):
            question = questions[case][index - 1]
            if memory_context_budget(question) < budget:
                raise ValueError("Search transport could truncate the SDK selection")
            body = search_body(native, question, format_query)
            steps.append(delivery(body, history, budget, " "))
            if index == counts[case]:
                return
            # 与上游 run_full 的写入一致。最后一个综合问题无需写入，裁判不参与记忆。
            entry = f"Subquery {index}: {question}\n\nPredicted Answer: {answer}"
            trace = json.dumps(native["result"], ensure_ascii=False) if native["result"] else ""
            if trace:
                entry += f"\n\nTrace: {trace}"
            if inspect_source:
                # 索引使用原始写入，空白归一化只发生在向 Agent 交付时。
                inspect_source(entry)
            history[index] = entry.translate(QUERY_WHITESPACE)
            sources.append({"chars": len(entry), "trace_chars": len(trace)})

        for name, inspect in ((baseline, inspect_control), (candidate, inspect_candidate)):
            verify_search_arm(case, name, arms[name], counts[case], logs, parse_judge_response,
                              input_budget=protocol["agent_input_budget"], inspect_step=inspect,
                              read_answer=frozen_v1_answer)
        for step, size in zip(steps, control, strict=True):
            step["control_body_chars"] = size
        yield {"case": case, "sources": sources, "steps": steps}


def math_groups(root, upstream, data, protocol, rows, *, inspect_source=None):
    """区分初始占位和旧解答。只重建可能进入后续请求的写入，工具观察不含裁判反馈。"""
    import tiktoken
    from merge_memoryarena_shards import METHODS, verified_math_arm

    sys.path.insert(0, str(upstream))
    import run_math as runner

    panel = root / "receipts/memoryarena-math-physics-panels-v1.json"
    if digest(panel) != protocol["panel"] or json.loads(panel.read_bytes())["dev"] != protocol["papers"]:
        raise ValueError("Reasoning paper order differs")
    wanted = {r["case"] for r in rows}
    papers = {}
    for kind, prefix, key in (("math", "", "dataset"), ("phys", "phys:", "physics_dataset")):
        path = data / f"formal_reasoning_{kind}/data.jsonl"
        if digest(path) != protocol[key]:
            raise ValueError("Reasoning dataset differs")
        for paper in map(json.loads, path.read_bytes().splitlines()):
            case = prefix + str(paper["id"])
            if case in wanted:
                papers[case] = paper
    tokenizer = tiktoken.encoding_for_model("gpt-4o-mini")
    for row in rows:
        case = row["case"]
        paper = papers[case]
        if row["sessions"] != len(paper["questions"]) or type(row["jointly_valid"]) is not bool:
            raise ValueError("Invalid reasoning paper")
        if not row["jointly_valid"]:
            continue
        history = {0: "Initial result: Empty\n"}
        steps, sources, control = [], [], []

        def inspect_control(body, question, action, tools):
            control.append(0 if body == "None" else len(body))

        def inspect_candidate(body, question, action, tools):
            steps.append(delivery(body, history, protocol["budget"], "\n"))
            if len(steps) == row["sessions"]:
                return
            entry = runner.MathAgent.build_memory_entry(
                None, task=question, action=action, observation={"tool_info": tools}, reward=None,
            )
            history[len(steps)] = entry
            if inspect_source:
                inspect_source(entry)
            sources.append({"chars": len(entry), "trace_chars": len(str(tools)) if tools else 0})

        for name, inspect in zip(METHODS, (inspect_control, inspect_candidate), strict=True):
            verified_math_arm(runner, protocol, row, name, paper, tokenizer, inspect_step=inspect)
        for step, size in zip(steps, control, strict=True):
            step["control_body_chars"] = size
        yield {"case": case, "sources": sources, "steps": steps}


def summarize(groups, budget):
    """首步没有真实前史。可单独放入和可以同时放入的来源数分别统计。"""
    sources = [s for g in groups for s in g["sources"]]
    steps = [s for g in groups for s in g["steps"]]
    later = [s for s in steps if s["history"]]
    if not later:
        raise ValueError("No complete paired history to audit")
    # SDK 会给原生初始占位分配序号。单独移动它并未改变真实解答之间的次序。
    inverted = sum(s["delivered"] != sorted(s["delivered"]) for s in later)
    only_placeholder = sum(s["delivered"] == sorted(s["delivered"]) for s in later if s["placeholder_index"])
    return {
        "groups": len(groups), "steps": len(steps), "initial": len(steps) - len(later),
        "later": len(later), "sources": len(sources),
        "source_chars": sum(s["chars"] for s in sources),
        "source_chars_p50": median(s["chars"] for s in sources),
        "source_chars_max": max(s["chars"] for s in sources),
        "trace_chars": sum(s["trace_chars"] for s in sources),
        "oversize_sources": sum(s["chars"] + 1 > budget for s in sources),
        "oversize_without_trace_payload": sum(s["chars"] - s["trace_chars"] + 1 > budget for s in sources),
        "all_oversize": sum(not s["fits"] for s in later),
        "empty_despite_fit": sum(bool(s["fits"]) and not s["delivered"] for s in later),
        "empty": sum(not s["body_chars"] for s in later),
        "placeholder_only": sum(s["placeholder_index"] == 0 and not s["delivered"] for s in later),
        "latest_fits": sum(s["history"] in s["fits"] for s in later),
        "latest_delivered": sum(s["history"] in s["delivered"] for s in later),
        "multiple": sum(len(s["delivered"]) > 1 for s in later),
        "inverted": inverted, "only_placeholder_inverted": only_placeholder,
        "delivered": sum(len(s["delivered"]) for s in later),
        "max_pack": sum(s["max_pack"] for s in later),
        "below_max_pack": sum(len(s["delivered"]) < s["max_pack"] for s in later),
        "body_chars_p50": median(s["body_chars"] for s in later),
        "control_body_chars_p50": median(s["control_body_chars"] for s in later),
        "control_empty": sum(not s["control_body_chars"] for s in later),
        "final_without_history": sum(not g["steps"][-1]["delivered"] for g in groups),
    }


def audit(root, task, receipt, *, inspect_source=None):
    """只接受登记的开发协议和有序检查点。未结算组保留在原快照，不参与交付诊断。"""
    suite = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())
    raw = receipt.read_bytes()
    doc = json.loads(raw)
    protocol = doc["protocol"]
    spec = verify_protocol(task, protocol, suite)
    upstream = root / "upstream/MemoryArena"
    git = ["git", "-C", str(upstream)]
    if (subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != protocol["upstream"]
            or subprocess.check_output([*git, "diff", "HEAD", "--name-only"])):
        raise ValueError("Unexpected MemoryArena checkout")
    data = root / "data/memoryarena-da1a37c8"
    rows = doc["rows"]
    key, reader = ("groups", search_groups) if task == "search" else ("papers", math_groups)
    if [r["case"] for r in rows] != protocol[key][:len(rows)]:
        raise ValueError("Unexpected checkpoint order")
    groups = list(reader(root, upstream, data, protocol, rows, inspect_source=inspect_source))
    budget = protocol["evaluation"]["config"]["budget_chars"]
    return {
        "track": "delivery-diagnostic", "panel": task, "expected_groups": spec["expected"],
        "partial": len(groups) != spec["expected"], "checkpoint_rows": len(rows),
        "commit": suite["commit"], "config_sha256": suite["config_sha256"],
        "protocol_sha256": spec["protocol_sha256"], "receipt_sha256": sha256(raw).hexdigest(),
        "auditor_sha256": digest(Path(__file__)), "budget": budget,
        "summary": summarize(groups, budget), "groups": groups,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("search", "math"))
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    args = parser.parse_args()
    print(json.dumps(audit(args.root, args.task, args.receipt), indent=2, allow_nan=False))
