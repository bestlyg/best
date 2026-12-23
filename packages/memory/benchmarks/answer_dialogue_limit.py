"""用 OmniMemEval 在冻结的原文交付上比较不同条数上限。"""

import argparse
import asyncio
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
import json
import os
from pathlib import Path
from time import monotonic

from openai import AsyncOpenAI

from benchmark_order import candidate_first_questions
from compare_dialogue_candidate import scores
from evaluation_tiers import calls_for, valid_arm
from generation_transport import Gateway
from omni_dialogue import OMNI_REVISION, DialogueCall, atomic_json, cases, load_omni
from product_baseline import BUDGET, LIMIT, MODEL, fingerprint
from product_report import timings
from replay_omni_contexts import from_history, verify_grade
from smoke import digest


def panel_inputs(frozen, manifest, dataset):
    """绑定完整开发清单和两份原文，只允许延长原交付前缀。"""
    record = json.loads(frozen.read_bytes())
    p = record["protocol"]
    panel = json.loads(manifest.read_bytes())
    units = tuple(map(tuple, panel["panels"]["dev"]))
    originals = {(row["case"], row["index"]): row["arms"] for row in record["rows"]}
    before, after = map(str, (LIMIT, 2 * LIMIT))
    if (p["formal"] or len(units) != 120 or len(set(units)) != len(units)
            or set(originals) != set(units) or len(record["rows"]) != len(units)
            or p["panel"] != digest(manifest) or p["ordered"] != fingerprint(sorted(units))
            or p["dataset"] != digest(dataset) or p["dataset"] != panel["dataset_sha256"]
            or p["budget"] != BUDGET or p["limits"] != [LIMIT, 2 * LIMIT]):
        raise ValueError("Expected the complete frozen dialogue development comparison")
    histories = {}
    questions = {}
    for case, history, group in cases("locomo", json.loads(dataset.read_bytes())):
        histories[case] = history
        questions.update(((case, question[0]), question) for question in group)
    larger_first = candidate_first_questions(units, panel["seed"])
    prepared = []
    for key in units:
        pools = originals[key]
        small, large = (pools[cap]["evidence"] for cap in (before, after))
        if (set(pools) != {before, after} or len(small) > LIMIT or len(large) > 2 * LIMIT
                or small != large[:len(small)]
                or any(pools[before]["evidence_ranges"][ref] != pools[after]["evidence_ranges"][ref] for ref in small)):
            raise ValueError("Extended delivery must preserve the original evidence")
        order = (after, before) if key in larger_first else (before, after)
        contexts = {}
        for name in order:
            selection = pools[name]
            context = from_history(selection, histories[key[0]], p["budget"], preserve_order=True)
            if (len(context) != selection["context_chars"]
                    or sha256(context.encode()).hexdigest() != selection["context_sha256"]):
                raise ValueError("Delivered dialogue context differs from the frozen selection")
            contexts[name] = context
        prepared.append((key, questions[key], contexts, pools))
    return prepared, {
        "kind": "locomo", "formal": False, "model": MODEL, "answer_thinking": True,
        "judge_thinking": False, "answer_max_tokens": 8192, "judge_max_tokens": 512,
        "omni_commit": OMNI_REVISION, "driver_sha256": digest(Path(__file__)),
        "offline_sha256": digest(frozen), "panel_sha256": digest(manifest), "dataset_sha256": p["dataset"],
        "seed": panel["seed"], "sdk_commit": p["commit"], "candidate_pool": p["candidate_pool"],
        "budget": p["budget"], "limits": p["limits"], "concurrency": 2,
    }


async def verify_exchange(protocol, official, question, context, arm, *, gateway_receipts):
    """有正文时复核原生交换，作答阶段失败且无正文时保留无效回执。"""
    if "answer_exchange" in arm:
        await verify_grade(protocol, official, question, context, arm, gateway_receipts=gateway_receipts)
        return True
    if arm.get("error_stage") == "answer" and "error" in arm and "correct" not in arm:
        return False
    raise ValueError("Missing official answer exchange")


async def run(output, prepared, protocol, official, endpoint, *, generation_gate=None, reused=None,
              resume_from=None, checkpoint_drivers=(), resume_only=False):
    """每题按冻结顺序执行各臂，并发限于独立题目，逐题保存原生交换指纹。"""
    locomo_answer, locomo_grade, lme_answer, lme_grade = official
    locomo = protocol["kind"] == "locomo"
    grade = locomo_grade if locomo else lme_grade
    slots = asyncio.Semaphore(protocol["concurrency"])
    ordered = {}
    receipt = dict(protocol, endpoint_sha256=fingerprint(endpoint))
    reused = reused or {}
    resumed = {}
    previous_elapsed = 0.0
    if resume_from:
        checkpoints = (resume_from,) if isinstance(resume_from, Path) else resume_from
        positions = {key: i for i, (key, _, _, _) in enumerate(prepared)}
        sources = []
        elapsed_scope = None
        for checkpoint in checkpoints:
            raw = checkpoint.read_bytes()
            prior = json.loads(raw)
            saved_positions = [positions.get((row["case"], row["index"]), -1) for row in prior["rows"]]
            if -1 in saved_positions or saved_positions != sorted(set(saved_positions)):
                raise ValueError("Unexpected questions in the native dialogue checkpoint")
            if ordered.keys() & set(saved_positions):
                raise ValueError("Overlapping native dialogue checkpoints")
            check = protocol
            if checkpoint_drivers:
                # 独立波次共享原生协议和准入，允许已知评分入口的调度参数不同。
                saved_protocol = prior["protocol"]
                driver = saved_protocol["driver_sha256"]
                concurrency = saved_protocol["concurrency"]
                if (driver not in (*checkpoint_drivers, protocol["driver_sha256"])
                        or type(concurrency) is not int or concurrency < 1):
                    raise ValueError("Unexpected committed dialogue scorer or concurrency")
                check = dict(protocol, driver_sha256=driver, concurrency=concurrency)
            await audit_record(prior, [prepared[i] for i in saved_positions], check, official,
                               profiles=tuple(prepared[0][2]), endpoint_sha256=receipt["endpoint_sha256"],
                               reused=reused, verify_gateway=bool(protocol.get("shared_gateway")))
            ordered.update(zip(saved_positions, prior["rows"], strict=True))
            previous_elapsed += prior["elapsed_seconds"]
            elapsed_scope = prior.get("elapsed_scope") or elapsed_scope
            source = {"sha256": sha256(raw).hexdigest(), "completed_pairs": len(saved_positions)}
            if checkpoint_drivers:
                source.update(driver_sha256=driver, concurrency=concurrency)
            sources.append(source)
        if len(sources) == 1:
            resumed["resumed_from"] = sources[0]
        else:
            resumed["resumed_from"] = {"sources": sources, "completed_pairs": len(ordered)}
            elapsed_scope = "worker_seconds"
        if elapsed_scope:
            resumed["elapsed_scope"] = elapsed_scope
    # 先复核整批历史回答，模型调用开始后无需再判断历史能否复用。
    for key, question, contexts, pools in prepared:
        for name, saved in reused.get(key, {}).items():
            context_sha256 = sha256(contexts[name].encode()).hexdigest()
            if not context_sha256 == pools[name]["context_sha256"] == saved["context_sha256"]:
                raise ValueError("Reused answer context differs from the frozen one")
            await verify_exchange(protocol, official, question, contexts[name], saved, gateway_receipts=True)
    # 两臂均已核验的题可直接归档。整批都可复用时无需初始化生成客户端。
    for i, (key, _, contexts, _) in enumerate(prepared):
        saved = reused.get(key, {})
        if i not in ordered and saved.keys() == contexts.keys():
            ordered[i] = {"case": key[0], "index": key[1], "arm_order": list(contexts),
                          "arms": {name: dict(saved[name], reused_answer=True) for name in contexts}}
    started = monotonic()

    def save():
        atomic_json(output, {"protocol": receipt, "rows": [ordered[j] for j in sorted(ordered)],
                             "elapsed_seconds": previous_elapsed + monotonic() - started, **resumed})

    pending = [(i, key, question, contexts, pools) for i, (key, question, contexts, pools) in enumerate(prepared)
               if i not in ordered]
    if pending and resume_only:
        raise ValueError("An offline checkpoint audit cannot generate missing answers")
    if not pending:
        save()
        return
    if ordered:
        save()
    async with AsyncOpenAI(base_url=endpoint, api_key=os.environ["BEST_MEMORY_API_KEY"],
                          timeout=180, max_retries=0) as client:
        async def one(i, case, question, contexts, pools):
            async with slots:
                # 问题间共享连接池和总限额，审计列表按题隔离。题内始终依冻结顺序执行两臂。
                gateway = (Gateway(client, protocol["model"], generation_gate, measure=True)
                           if protocol.get("shared_gateway") else None)
                index, query, expected, _, date = question
                arms = {}
                for name, context in contexts.items():
                    saved = reused.get((case, index), {}).get(name)
                    if saved is not None:
                        arms[name] = dict(saved, reused_answer=True)
                        continue
                    arm = arms[name] = {"context_sha256": pools[name]["context_sha256"]}
                    stage = "answer"
                    start = len(gateway.audit) if gateway else 0
                    try:
                        request = DialogueCall(gateway or client, protocol, arm, stage,
                                               generation_gate=None if gateway else generation_gate)
                        answer, _ = (await locomo_answer(None, request, protocol["model"], context, query)
                                     if locomo else await lme_answer(request, protocol["model"], context, query, date))
                        arm["answer"] = answer
                        stage = "judge"
                        request = DialogueCall(gateway or client, protocol, arm, stage,
                                               generation_gate=None if gateway else generation_gate)
                        arm["correct"] = await grade(request, protocol["model"], query, expected, arm["answer"],
                                                     asyncio.Semaphore(1))
                    except Exception as error:
                        arm.update(error=type(error).__name__, error_stage=stage)
                    finally:
                        if gateway:
                            arm["generation_audit"] = gateway.audit[start:]
                ordered[i] = {"case": case, "index": index, "arm_order": list(contexts), "arms": arms}
                save()
                print(f"{len(ordered)}/{len(prepared)} pairs recorded", flush=True)

        await asyncio.gather(*(one(i, key[0], q, contexts, pools)
                               for i, key, q, contexts, pools in pending))


async def audit(path, prepared, protocol, official, *, profiles=None, endpoint_sha256=None, reused=None):
    """重建所有答题输入，通过官方裁判重放已收到的返回。"""
    raw = path.read_bytes()
    verified = await audit_record(json.loads(raw), prepared, protocol, official, profiles=profiles,
                                  endpoint_sha256=endpoint_sha256, reused=reused)
    return {**verified, "receipt_sha256": sha256(raw).hexdigest()}


async def audit_record(record, prepared, protocol, official, *, profiles=None, endpoint_sha256=None, reused=None,
                       verify_gateway=False):
    """使用同一个回执快照审计全部结果或已落盘的子集。"""
    saved = dict(record["protocol"])
    endpoint = saved.pop("endpoint_sha256")
    # SDK 选项可能包含元组，验证落盘 JSON 的实际语义和指纹。
    if (fingerprint(saved) != fingerprint(protocol) or len(endpoint) != 64
            or (endpoint_sha256 is not None and endpoint != endpoint_sha256)):
        raise ValueError("Unexpected dialogue answer protocol")
    arms = tuple(profiles if profiles is not None else protocol.get("profiles", ()))
    if not arms:
        arms = tuple(map(str, protocol["limits"]))
    arm_names = set(arms)
    if len(arms) < 2 or len(arm_names) != len(arms):
        raise ValueError("Expected at least two distinct dialogue profiles")
    verified = reused_arms = 0
    calls, errors, responses, avoided = Counter(), Counter(), Counter(), Counter()
    measured = defaultdict(list)
    reused = reused or {}
    for (key, question, contexts, pools), row in zip(prepared, record["rows"], strict=True):
        if (key != (row["case"], row["index"]) or row["arm_order"] != list(contexts)
                or set(row["arms"]) != arm_names or set(contexts) != arm_names):
            raise ValueError("Wrong question or answer order")
        for name, context in contexts.items():
            arm = row["arms"][name]
            if arm["context_sha256"] != pools[name]["context_sha256"]:
                raise ValueError("Answer context differs from the frozen one")
            saved = reused.get(key, {}).get(name)
            if (saved is not None and arm != dict(saved, reused_answer=True)
                    or saved is None and "reused_answer" in arm):
                raise ValueError("Answer reuse differs from the original receipt")
            verified += await verify_exchange(protocol, official, question, context, arm,
                                              gateway_receipts=saved is not None or verify_gateway)
            attempted = calls_for(arm)
            calls[name] += attempted
            if saved is not None:
                reused_arms += 1
                avoided[name] += attempted
            if protocol.get("shared_gateway"):
                requests = arm["generation_audit"]
                if len(requests) != attempted:
                    raise ValueError("Native dialogue call count differs from the shared gateway receipt")
                answer_calls = arm.get("answer_calls", 0)
                for index, request in enumerate(requests):
                    phase = "answer" if index < answer_calls else "judge"
                    if (request["model"] != protocol["model"] or request["temperature"] != 0
                            or request["top_p"] != 1 or request["thinking"] != protocol[phase + "_thinking"]
                            or request["max_tokens"] != protocol[phase + "_max_tokens"]
                            or (request["verified_response"] and request["response_model"] != protocol["model"])):
                        raise ValueError("Native dialogue generation differs from the frozen sampling contract")
                    responses[name] += request["verified_response"]
                    if saved is None and "http_ms" in request:
                        measured[name, phase].append(request)
            if "error" in arm:
                errors[f'{name}:{arm["error_stage"]}:{arm["error"]}'] += 1
    costs = {}
    for (name, phase), requests in measured.items():
        used = [entry["usage"] for entry in requests if "usage" in entry]
        costs.setdefault(name, {})[phase] = {
            "attempts_measured": len(requests),
            "http_ms": timings([entry["http_ms"] for entry in requests]),
            "queue_ms": timings([entry["queue_ms"] for entry in requests]),
            "usage_responses": len(used),
            "prompt_tokens": sum(u["prompt_tokens"] for u in used) if used else None,
            "completion_tokens": sum(u["completion_tokens"] for u in used) if used else None,
        }
    rows = record["rows"]
    if len(arms) == 2:
        summary = scores(rows, *arms)
    else:
        common = [row["arms"] for row in rows if all(valid_arm(row["arms"][name]) for name in arms)]
        summary = {
            "attempted": len(rows),
            "common_valid": len(common),
            "common_invalid": len(rows) - len(common),
            "common_correct": {name: sum(row[name]["correct"] is True for row in common) for name in arms},
            "comparisons": [{"profiles": [left, right], **scores(rows, left, right)}
                            for left, right in combinations(arms, 2)],
        }
    return {**summary,
            "verified_answer_exchanges": verified, "calls": calls, "errors": errors,
            **({"verified_generation_responses": responses} if protocol.get("shared_gateway") else {}),
            **({"generation_cost": costs} if costs else {}),
            **({"live_calls": {name: calls[name] - avoided[name] for name in arms},
                "reused_arms": reused_arms,
                "historical_calls": dict(avoided)}
               if reused or {"advanced_answer_reuse", "unchanged_answer_reuse"} & protocol.keys() else {}),
            "elapsed_seconds": record["elapsed_seconds"], "formal": False,
            **{key: record[key] for key in ("resumed_from", "elapsed_scope") if key in record}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "manifest", "dataset", "omni", "receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--audit-only", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--resume-native-from", type=Path, help="Read an interrupted native JSON receipt")
    args = parser.parse_args()
    if args.resume_native_from and not args.run:
        parser.error("A checkpoint requires --run and a new receipt")
    inputs, protocol = panel_inputs(args.frozen, args.manifest, args.dataset)
    official = load_omni(args.omni)
    if args.preflight:
        print(json.dumps({"questions": len(inputs), **protocol}))
    else:
        if args.run:
            if args.receipt.exists():
                parser.error("Expected a new receipt")
            asyncio.run(run(args.receipt, inputs, protocol, official, os.environ["MODEL_ENDPOINT"],
                            resume_from=args.resume_native_from))
        print(json.dumps(asyncio.run(audit(args.receipt, inputs, protocol, official)), indent=2))
