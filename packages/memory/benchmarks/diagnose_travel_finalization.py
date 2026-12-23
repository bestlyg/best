"""从冻结的 Travel 轨迹复核并消融终答请求。"""

import argparse
import json
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

from audit_travel_results import audit_external
from generation_gate import GenerationGate
from hy_memory_travel import METHOD as HY_MEMORY
from local_evaluation import write_json
from official_memoryarena_math import GatewayChatClient
from official_memoryarena_travel import CANDIDATE, EXTERNAL_CONTEXTS
from product_baseline import fingerprint
from replay_travel_screen import travel_inputs
from smoke import digest
from travel_constraints import (
    CONSTRAINT_REQUEST, PLAN_MAX_TOKENS, constraint_response_request, extraction_request, parse_targets,
)
from travel_final_step import final_response_request
from travel_slot_revision import SLOT_REVISION, apply_slot_revision, slot_revision_request


MEMORY_LOG = re.compile(
    r"\[Memory\] Context length: (\d+) chars\n\[Memory\] Content:\n(.*?)\n\[Memory\] === End Retrieved Context ===",
    re.S,
)
VARIANTS = ("auto", "none", "without_tools", "final_request")
COMPACT_FINAL_REQUEST = "compact_final_request"
REVIEW_FINAL_REQUEST = "review_final_request"
REVIEW_INSTRUCTION = (
    "Review the draft against the user's current request and the evidence above. Check each requested change, "
    "its scope, and any explicit constraints. Preserve supported details that should stay unchanged. "
    "Correct any conflict or missing requirement using the available evidence. "
    "Return only the revised final answer in the original requested format."
)
READ_ONLY_TOOLS = frozenset({
    "AccommodationSearch", "AttractionSearch", "CitySearch", "DistanceMatrix", "FlightSearch", "RestaurantSearch",
})


def compact_tool_history(messages):
    """只从末步开发回放移除字节等价的只读调用批次。不同结果或混合批次完整保留。"""
    compacted = []
    seen = set()
    removed = 0
    index = 0
    while index < len(messages):
        message = messages[index]
        index += 1
        calls = message.get("tool_calls", ()) if message["role"] == "assistant" else ()
        if not calls:
            if message["role"] == "user":
                seen.clear()
            compacted.append(message)
            continue
        results = messages[index:index + len(calls)]
        index += len(calls)
        ordinals = {call["id"]: i for i, call in enumerate(calls)}
        if (len(results) != len(calls) or len(ordinals) != len(calls)
                or {out["tool_call_id"] for out in results if out["role"] == "tool"} != ordinals.keys()):
            raise ValueError("Repeated-tool replay requires complete tool exchanges")
        read_only = all(call["function"]["name"] in READ_ONLY_TOOLS for call in calls)
        if not read_only:
            seen.clear()
        elif not message["content"]:
            batch = fingerprint([
                [call["function"] for call in calls],
                [(ordinals[out["tool_call_id"]], out["content"]) for out in results],
            ])
            if batch in seen:
                removed += len(calls)
                continue
            seen.add(batch)
        compacted.extend((message, *results))
    return compacted, removed


def review_final_request(request, draft):
    """给同一份只读上下文追加已提交的草稿，目标答案及判分细节均不进入模型。"""
    if not isinstance(draft, str) or not draft.strip():
        raise ValueError("Constraint review requires a recorded terminal answer")
    terminal = final_response_request(request)
    return {**terminal, "messages": [*terminal["messages"], {"role": "assistant", "content": draft},
                                    {"role": "user", "content": REVIEW_INSTRUCTION}]}


def memory_contexts(directory, document, method, count, *, raw_logs=None):
    """候选读完整请求。外部对照仅使用原生日志未截断的记忆正文。"""
    if method == CANDIDATE:
        histories = list((directory / "tasks/travel").glob("history-*/questions"))
        history, = histories
        archives = [json.loads(file.read_bytes()) for file in history.glob("*.json")]
        if sorted(row["index"] for row in archives) != list(range(1, count + 1)):
            raise ValueError("Travel archive must cover each memory request exactly once")
        return {
            row["index"]: row["requests"]["memory_prompt"].split("</memory_context>", 1)[0] + "</memory_context>"
            for row in archives
        }
    if external := document.get("external_context_archives"):
        user, = external
        path = (raw_logs or directory / "travel-native-logs") / EXTERNAL_CONTEXTS / f"{fingerprint(user)}.json"
        record = json.loads(path.read_bytes())
        if digest(path) != external[user] or record["user_id"] != user or len(record["rounds"]) != count:
            raise ValueError("External Travel memory archive differs from its completed receipt")
        return {index: row["memory_prompt"].split("</memory_context>", 1)[0] + "</memory_context>"
                for index, row in enumerate(record["rounds"], 1)}
    slices = MEMORY_LOG.findall((directory / "travel.log").read_text())
    if len(slices) != count * 2:
        raise ValueError("Travel log does not cover both complete memory sequences")
    return {index: text for index, (size, text) in enumerate(slices[:count], 1) if len(text) == int(size)}


def reconstructed_requests(directory, document, method, case, *, raw_logs=None):
    """用原生模板和同一工具序列重建并核对每一步请求摘要。"""
    from env.env_systems.travel_planner_env.clients.base_client import ToolCall
    from env.env_systems.travel_planner_env.clients.openai_client import OpenAIClient
    from env.env_systems.travel_planner_env.prompts import AGENT_SYSTEM_PROMPT, AGENT_USER_PROMPT_TEMPLATE
    from env.env_systems.travel_planner_env.tool_schemas import TOOLS

    protocol = document["protocol"]
    group, = protocol["groups"]
    settings = protocol["generation"]["agent"]
    raw_logs = raw_logs or directory / "travel-native-logs"
    path = raw_logs / method / f"generated_plan_{group}.json"
    turns = json.loads(path.read_bytes())["scratchpads"]
    calls = iter(row for row in document["generation_audit"][method] if row["verified_response"])
    contexts = memory_contexts(directory, document, method, len(turns), raw_logs=raw_logs)
    fmt = OpenAIClient.__new__(OpenAIClient)
    for (_, question), turn in zip(travel_inputs(case, turns), turns, strict=True):
        index = turn["round"]
        consumed = [next(calls) for _ in turn["scratchpad"]]
        context = contexts.get(index)
        if context is None:
            yield index, {"unavailable": "memory_context_truncated"}, None
            continue
        messages = [
            {"role": "system", "content": AGENT_SYSTEM_PROMPT},
            {"role": "user", "content": "Here is relevant context from memory that may help with this planning task:\n\n"
             + context.strip()},
            {"role": "user", "content": AGENT_USER_PROMPT_TEMPLATE.format(name=question["name"], query=question["query"])},
        ]
        request = dict(model=protocol["model"], tools=TOOLS, tool_choice="auto",
                       temperature=float(settings["temperature"]), top_p=settings["top_p"])
        extra = {"chat_template_kwargs": {"enable_thinking": settings["thinking"]}}
        for step, call in zip(turn["scratchpad"], consumed, strict=True):
            request["messages"] = list(messages)
            actual = final_response_request(request) if call.get("final_response") else request
            if fingerprint([actual, settings["max_tokens"], extra]) != call["request_sha256"]:
                raise ValueError(f"Travel request differs for {method}, round {index}, step {step['step_idx'] + 1}")
            # 原生轨迹在最终正文步骤只记录输出，不再附带工具调用和结果。
            if step["final_output"] is not None:
                if step["step_idx"] != len(consumed) - 1 or call["tool_calls"] != 0:
                    raise ValueError("Travel answer does not terminate the tool trajectory")
                continue
            tool_calls = step["tool_calls"]
            if len(tool_calls) != call["tool_calls"]:
                raise ValueError("Travel tool calls differ from the gateway receipt")
            if tool_calls:
                tools = [ToolCall(id=t["id"], name=t["name"], arguments=t["args"]) for t in tool_calls]
                messages.append(fmt.format_assistant_tool_calls(tools))
                messages.extend(fmt.format_tool_result(row["tool_call_id"], row["result"], name=row["name"])
                                for row in step["tool_results"])
        yield index, {"verified_requests": len(consumed), "archived_request": consumed[-1]}, request
    if next(calls, None) is not None:
        raise ValueError("Unexpected requests after the last native turn")


def plan_metrics(text, case, index):
    """只为独立开发回放调用官方解析器和槽位判定。"""
    from env.env_systems.travel_planner_env import eval as official
    from env.env_systems.travel_planner_env.combination import parse_plan_text
    from env.env_systems.travel_planner_env.data_loader import _convert_row

    parsed = parse_plan_text(text)
    official_case = _convert_row(case)
    group = official_case["id"]
    with patch.object(official, "load_travel_data", return_value=[official_case]):
        gold, base, _ = official.load_ground_truth()
    expected = gold[(group, index)]
    slots = official.find_constraint_slots(gold, base, group, index)
    return {
        "parsed_days": len(parsed or []), "expected_days": len(expected),
        "matched_constraints": sum(official.check_slot_pass(expected, parsed, day, slot) for day, slot in slots),
        "constraints": len(slots), "full_pass": official.check_person_full_pass(expected, parsed),
    }


def run(args):
    audit = audit_external(args.root, args.run_dir)
    if len(audit["groups"]) != 1:
        raise ValueError("Expected one audited Travel group")
    group, = audit["groups"]
    doc = json.loads((args.run_dir / "travel.json").read_bytes())
    protocol = doc["protocol"]
    has_final_step = bool(protocol.get("agent_final_response"))
    review = bool({REVIEW_FINAL_REQUEST, SLOT_REVISION}.intersection(args.variants))
    constraints = CONSTRAINT_REQUEST in args.variants
    if (review or constraints) and (not has_final_step or protocol["split"] != "dev"):
        raise ValueError("Constraint experiments require an already exposed development terminal-response run")
    terminal_variants = {"final_request", COMPACT_FINAL_REQUEST, REVIEW_FINAL_REQUEST,
                         SLOT_REVISION, CONSTRAINT_REQUEST}
    if args.live_rounds and has_final_step and set(args.variants) - terminal_variants:
        raise ValueError("Live replay of recorded terminal requests must keep the final-response policy")
    dataset = args.root / "data/memoryarena-da1a37c8/group_travel_planner/data.jsonl"
    if digest(dataset) != protocol["dataset"] or protocol["use_step_memory"]:
        raise ValueError("Expected one audited single-group run with fixed per-round memory")
    case, = (row for line in dataset.read_text().splitlines() if str((row := json.loads(line))["id"]) == group)
    report = {"scope": "frozen_final_request_diagnostic", "group": group,
              "run_sha256": audit["receipt_sha256"], "generation": protocol["generation"]["agent"], "arms": {}}
    work = []
    for method in (HY_MEMORY, CANDIDATE):
        report["arms"][method] = turns = {}
        drafts = {}
        if review:
            plan = args.run_dir / "travel-native-logs" / method / f"generated_plan_{group}.json"
            if digest(plan) != audit["activities"][method]["plans"][group]:
                raise ValueError("Travel draft differs from the audited submission")
            drafts = {turn["round"]: turn["scratchpad"][-1]["final_output"]
                      for turn in json.loads(plan.read_bytes())["scratchpads"]}
        for index, record, request in reconstructed_requests(args.run_dir, doc, method, case):
            turns[str(index)] = record
            if request and COMPACT_FINAL_REQUEST in args.variants:
                original = request["messages"]
                compacted, removed = compact_tool_history(original)
                record["tool_history"] = {"removed_calls": removed, "messages_before": len(original),
                                          "messages_after": len(compacted),
                                          "chars_before": len(json.dumps(original, ensure_ascii=False)),
                                          "chars_after": len(json.dumps(compacted, ensure_ascii=False))}
            if request and index in args.live_rounds:
                if has_final_step and not record["archived_request"].get("final_response"):
                    raise ValueError("Selected round did not use the recorded final-response policy")
                draft = drafts.get(index)
                if review:
                    if not isinstance(draft, str) or len(draft.strip()) != record["archived_request"]["visible_chars"]:
                        raise ValueError("Recorded draft differs from the terminal gateway response")
                    record["draft_sha256"] = fingerprint(draft)
                    record["draft_score"] = plan_metrics(draft, case, index)
                work.append((index, record, request, draft))
    if args.live_rounds and not work:
        raise ValueError("No exact archived request for the selected rounds")
    if not work:
        return report

    from openai import APIConnectionError, APIStatusError, OpenAI

    gate = GenerationGate(args.generation_gate)
    endpoint = os.environ["MODEL_ENDPOINT"]
    if gate.identity != protocol["generation_gate"] or endpoint != protocol["endpoint"]:
        raise ValueError("Replay requires the same generation gate and model endpoint")
    settings = report["generation"]
    with OpenAI(base_url=endpoint, api_key=os.environ["BEST_MEMORY_API_KEY"], max_retries=0) as client:
        indexes = {}
        if constraints:
            # 同一原生问题在两臂的输入相同，索引生成一次并共享。原生计划与评分数据不参与生成。
            for index in sorted({item[0] for item in work}):
                query = case["questions"][index - 1]
                calls = []
                planner = GatewayChatClient(client, protocol["model"], PLAN_MAX_TOKENS, False,
                                            timeout=settings["timeout_seconds"], audit=calls, generation_gate=gate)
                raw = planner.create(final_response=True, **extraction_request(query, protocol["model"]))
                response = raw.choices[0].message.content or ""
                targets, validation = parse_targets(query, response)
                indexes[str(index)] = {"calls": calls, "response": response, "targets": targets,
                                       "validation": validation, "query_sha256": fingerprint(query)}
            report["constraint_indexes"] = indexes
            write_json(args.output, report)
        for ordinal, (index, record, request, draft) in enumerate(work):
            record["replay"] = results = {}
            names = args.variants
            offset = ordinal % len(names)
            for choice in (*names[offset:], *names[:offset]):
                calls = []
                gateway = GatewayChatClient(client, protocol["model"], settings["max_tokens"], settings["thinking"],
                                            timeout=settings["timeout_seconds"], audit=calls, generation_gate=gate)
                payload = {**request, "tool_choice": choice}
                if choice == "without_tools":
                    payload.update(tools=None, tool_choice=None)
                if choice in ("final_request", COMPACT_FINAL_REQUEST):
                    messages = (compact_tool_history(request["messages"])[0]
                                if choice == COMPACT_FINAL_REQUEST else request["messages"])
                    payload = final_response_request({**request, "messages": messages})
                elif choice == REVIEW_FINAL_REQUEST:
                    payload = review_final_request(request, draft)
                elif choice == SLOT_REVISION:
                    payload = slot_revision_request(request, draft)
                elif choice == CONSTRAINT_REQUEST:
                    payload = constraint_response_request(request, indexes[str(index)]["targets"])
                error = None
                text = ""
                tools = 0
                try:
                    output = gateway.create(final_response=choice in terminal_variants, **payload).choices[0].message
                    text, tools = output.content or "", len(output.tool_calls or ())
                except (APIConnectionError, APIStatusError) as exc:
                    error = type(exc).__name__
                except RuntimeError:
                    latest = calls[-1]
                    if not latest["verified_response"] or latest["visible_chars"] or latest["tool_calls"]:
                        raise
                    error = "empty_completion"
                same_request = choice == ("final_request" if has_final_step else "auto")
                if same_request and calls[0]["request_sha256"] != record["archived_request"]["request_sha256"]:
                    raise ValueError("Replayed unchanged request differs from the archive")
                results[choice] = {"calls": calls, "output": text, "tools": tools, "error": error}
                scored = text if not tools else ""
                if choice == SLOT_REVISION and error is None and not tools:
                    from env.env_systems.travel_planner_env.combination import parse_plan_text

                    scored, result = apply_slot_revision(draft, text, request["messages"], parse_plan_text)
                    results[choice].update(revised_output=scored, patch=result)
                results[choice].update(plan_metrics(scored, case, index))
                write_json(args.output, report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--live-rounds", nargs="*", type=int, default=[])
    parser.add_argument("--variants", nargs="+",
                        choices=(*VARIANTS, COMPACT_FINAL_REQUEST, REVIEW_FINAL_REQUEST, SLOT_REVISION,
                                 CONSTRAINT_REQUEST),
                        default=VARIANTS)
    parser.add_argument("--generation-gate", type=Path)
    args = parser.parse_args()
    if args.output.exists() or (args.live_rounds and args.generation_gate is None):
        parser.error("Use a new output path and provide the original generation gate for live calls")
    if len(set(args.variants)) != len(args.variants):
        parser.error("Replay variants must be distinct")
    sys.path.insert(0, str(args.root / "upstream/MemoryArena"))
    write_json(args.output, run(args))


if __name__ == "__main__":
    main()
