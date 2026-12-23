"""固定可见旅行前史，配对比较逐条证据与整条事实路径的预算分配。"""

import argparse
import asyncio
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic
from unittest.mock import patch

from openai import OpenAIError

from best_memory import AccessContext, BestMemory, MemoryRef, Source, SourceRef, SpaceRef
from best_memory.plugins.facts.resolution import ExplicitCorrections
from best_memory.plugins.facts.reader import FactReader
from best_memory.plugins.facts.contracts import MemoryAtom
from benchmark_order import candidate_first_questions
from memoryarena_backend import MEMORY_CONTEXT_OPEN
from official_memoryarena_math import save
from official_memoryarena_travel import FLIGHTS_SHA
from product_baseline import fingerprint
from replay_travel_screen import travel_inputs
from smoke import digest
from travel_panels import DATA_PATH, LEGACY_SEED, freeze_panel, itinerary_ids

BUDGET = 512
ROUTE = ("day", "details")
ARMS = ("flat", "grouped")
SEED = "travel-path-budget-paired-v1"


def render(hit, index):
    """两侧用同一序号和换行计费，保留按事实版本提供的正文。"""
    return f"{index + 1}. {hit.text}\n"


async def contexts(group, history, query):
    """只按已经可见的计划版本和日期建立两跳事实，从同一份可见路径分配预算。"""
    from env.env_systems.travel_planner_env.combination import parse_plan_text

    space = SpaceRef("memoryarena", group)
    scopes = frozenset({space})
    access = AccessContext("memoryarena", "evaluation", scopes, scopes)
    async with BestMemory(environ={}) as app:
        engine = app.engine
        for ordinal, text in enumerate(history):
            version = str(ordinal)
            ref = SourceRef(space, "inline", version, "1")
            await engine.observe(access, space, [Source(ref, {}, "agent", None, text)])
            plan = json.loads(text)
            days = set()
            conditions = {"plan": version}
            for occurrence, data in enumerate(parse_plan_text(plan["final_plan"]) or ()):
                day = str(data["day"])
                if day not in days:
                    identifier = f"{version}/{day}/day"
                    edge = MemoryAtom(MemoryRef(space, identifier, 1), "trip", "day", day, (ref,),
                                      conditions=conditions)
                    await engine.publish(access, edge.revision(identifier))
                    days.add(day)
                identifier = f"{version}/{day}/details/{occurrence}"
                edge = MemoryAtom(MemoryRef(space, identifier, 1), day, "details",
                                  {"traveler": plan["name"], **data}, (ref,), conditions=conditions)
                await engine.publish(access, edge.revision(identifier))
        reader = FactReader(ExplicitCorrections())
        paths = await reader.paths(engine, access, "trip", ROUTE, query=query)
        flat = []
        remaining = BUDGET
        position = 0
        for path in paths:
            selected = []
            for hit in path:
                cost = len(render(hit, position))
                if cost <= remaining:
                    selected.append(hit)
                    remaining -= cost
                    position += 1
            if selected:
                flat.append(tuple(selected))
        grouped = await reader.paths(
            engine, access, "trip", ROUTE, query=query, budget=BUDGET,
            overhead=lambda hit, index: len(render(hit, index)) - len(hit.text),
        )
        result = {}
        for name, items in zip(ARMS, (flat, grouped), strict=True):
            text = "".join(render(hit, i) for i, hit in enumerate(hit for path in items for hit in path))
            if len(text) > BUDGET:
                raise ValueError("Travel path context exceeds the budget")
            receipt = dict(chars=len(text), context_sha256=fingerprint(text),
                           complete=sum(len(path) == len(ROUTE) for path in items),
                           partial=sum(len(path) != len(ROUTE) for path in items),
                           refs=[[hit.ref.memory_id for hit in path] for path in items])
            result[name] = (text, receipt)
        return result


def native(model, max_steps, question, context, recorded=None):
    """沿用原生提示、请求和工具；审计时重放模型工具请求并重算工具返回。"""
    from agent.travel_planner import TravelPlannerAgent
    from env.env_systems.travel_planner_env.clients.base_client import ModelResponse, ToolCall

    agent = TravelPlannerAgent(model_name=model, max_steps=max_steps)
    agent.prepare_for_person(question["name"], question["round_idx"], include_previous_plans=False,
                             memory_context=f"{MEMORY_CONTEXT_OPEN}{context or 'None'}\n</memory_context>")
    calls = []
    original = agent.client.chat_with_tools

    def chat(messages, tools, temperature=0.0, max_tokens=32768):
        key = fingerprint([model, messages, tools, temperature, max_tokens])
        if recorded is not None:
            row = recorded["calls"][len(calls)]
            if row["request"] != key:
                raise ValueError("Changed native travel request")
            calls.append(row)
            tool_calls = [ToolCall(**call) for call in row["tool_calls"]] or None
            return ModelResponse(row["content"], tool_calls, None)
        response = original(messages, tools, temperature, max_tokens)
        calls.append(dict(request=key, content=response.content,
                          tool_calls=[asdict(call) for call in (response.tool_calls or ())]))
        return response

    try:
        with patch.object(agent.client, "chat_with_tools", side_effect=chat):
            answer = agent.act(question["query"])
    except (OpenAIError, json.JSONDecodeError) as exc:
        if recorded is not None:
            raise
        return dict(error=type(exc).__name__, calls=calls)
    result = dict(answer=answer, calls=calls, scratchpad=agent.get_scratchpad_dict(),
                  native_steps=agent.last_result.total_steps,
                  usage=agent.get_usage_stats() if recorded is None else recorded["usage"])
    if recorded is not None and result != recorded:
        raise ValueError("Changed native tool trajectory or travel plan")
    return result


def grade(group, question, arm):
    """只在候选输出完成后，将原生计划解析和评分应用于该题。"""
    from env.env_systems.travel_planner_env import eval as official
    from env.env_systems.travel_planner_env.combination import parse_plan_text

    key = (group["id"], question["round_idx"])
    answer, = [row for row in group["answers"] if row["round_idx"] == key[1]]
    truth = {key: answer["daily_plans"]}
    base = {key[0]: group["base_person"]["daily_plans"]}
    constraints = official.find_constraint_slots(truth, base, *key)
    plan = parse_plan_text(arm["answer"])
    return dict(ps=official.check_person_full_pass(truth[key], plan), constraints=len(constraints),
                met=sum(official.check_slot_pass(truth[key], plan, day, slot) for day, slot in constraints))


async def run(root, output, prepare, verify):
    started = monotonic()
    upstream = root / "upstream/MemoryArena"
    official_rev = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(["git", "-C", str(upstream), "diff", "HEAD", "--name-only"]):
        raise ValueError("Official source is modified")
    sys.path.insert(0, str(upstream))
    from env.env_systems.travel_planner_env.data_loader import _convert_row

    base = root / "receipts/product-v1-travel-dev.json"
    verified = root / "receipts/travel-fields-empty-source-YfSBwCN1/replay.json"
    p = json.loads(base.read_bytes())["protocol"]
    historical = json.loads(verified.read_bytes())
    if (digest(base) != historical["receipt_sha256"] or official_rev != p["upstream"]
            or p["judgement_mode"] != "none" or p["use_step_memory"]):
        raise ValueError("Unexpected travel source protocol")
    database = upstream / "env/env_systems/travel_planner_env/database"
    if digest(database / "flights/clean_Flights_2022.csv") != FLIGHTS_SHA:
        raise ValueError("Unexpected official flight database")
    files = {str(f.relative_to(database)): digest(f) for f in sorted(database.rglob("*")) if f.is_file()}
    if files != p["database"]:
        raise ValueError("Changed native travel tool assets")
    dataset = root / DATA_PATH
    panel = root / "receipts/memoryarena-travel-panels-v1.json"
    cases, split = freeze_panel(dataset, panel, LEGACY_SEED)
    if p["groups"] != split["dev"] or p["panel"] != digest(panel):
        raise ValueError("Expected the frozen development panel")
    origins = itinerary_ids({key: cases[key] for key in p["groups"]})
    chosen = list(dict.fromkeys(origins.values()))[:3]
    selections, ordered, plan_digests = [], [], {}
    for key in p["groups"]:
        source = Path(p["raw_logs"]) / "best-memory-hybrid" / f"generated_plan_{key}.json"
        plan_digests[key] = digest(source)
        if origins[key] not in chosen:
            continue
        chosen.remove(origins[key])
        rounds = json.loads(source.read_bytes())["scratchpads"]
        inputs = tuple(travel_inputs(cases[key], rounds))
        question = inputs[-1][1]
        history = [body for body, _ in inputs]
        selections.append((key, question, history))
        ordered.append((key, question["round_idx"]))
    if chosen or len(selections) != 3 or fingerprint(plan_digests) != historical["plans_sha256"]:
        raise ValueError("Incomplete or changed travel source histories")
    first = candidate_first_questions(ordered, SEED)
    protocol = dict(formal=False, fixed_history=True, budget=BUDGET, seed=SEED, targets=ordered,
                    official=official_rev, model=p["model"], max_steps=p["max_steps"],
                    original_sha256=digest(base), plans_sha256=fingerprint(plan_digests),
                    database_sha256=fingerprint(files), harness_sha256=digest(Path(__file__)))
    expected = json.loads(output.read_bytes()) if verify else None
    if expected is not None and (not expected["done"] or expected["protocol_sha256"] != fingerprint(protocol)):
        raise ValueError("Incomplete or changed fixed-history protocol")
    state = dict(protocol=protocol, protocol_sha256=fingerprint(protocol), rows=[], done=False)
    if not prepare:
        os.environ["OPENAI_API_BASE"] = "http://127.0.0.1:1/v1" if verify else p["endpoint"]
        os.environ["OPENAI_API_KEY"] = "offline" if verify else os.environ["BEST_MEMORY_API_KEY"]
    for i, (key, question, history) in enumerate(selections):
        row = dict(case=key, index=question["round_idx"], history_size=len(history),
                   history_sha256=fingerprint(history), question_sha256=fingerprint(question["query"]),
                   arm_order=list(reversed(ARMS)) if ordered[i] in first else list(ARMS), arms={})
        deliveries = await contexts(key, history, question["query"])
        state["rows"].append(row)
        for name in row["arm_order"]:
            text, delivery = deliveries[name]
            result = dict(delivery=delivery)
            if not prepare:
                original = expected["rows"][i]["arms"][name]["native"] if verify else None
                first_arm = row["arm_order"][0]
                prior = row["arms"].get(first_arm)
                reused = prior is not None and text == deliveries[first_arm][0] and "error" not in prior["native"]
                # 单侧失败保留在原件中，只复核已有交付和后续可复算的判分。
                if original and "error" in original:
                    trial = original
                elif reused:
                    trial = prior["native"]
                else:
                    trial = await asyncio.to_thread(native, p["model"], p["max_steps"], question, text, original)
                result.update(native=trial, reused=reused)
                if "error" not in trial:
                    result["score"] = grade(_convert_row(cases[key]), question, trial)
            row["arms"][name] = result
            if not verify and not prepare:
                save(output, state)
    state["done"] = True
    if expected is not None and state["rows"] != expected["rows"]:
        raise ValueError("Fixed-history paired replay differs")
    if not verify:
        state["elapsed_seconds"] = monotonic() - started
        save(output, state)
    print(json.dumps({"verified": verify, "prepared": prepare, "cases": len(selections),
                      "scores": [{name: arm.get("score") for name, arm in row["arms"].items()}
                                 for row in state["rows"]]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--prepare", action="store_true")
    modes.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.output.exists() != args.verify:
        parser.error("Use a new receipt path for execution and an existing receipt for verification")
    asyncio.run(run(args.root, args.output, args.prepare, args.verify))
