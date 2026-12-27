"""核对购物原生回执中的最终页面、实际结账及共同 ASIN 指标。"""

import argparse
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import re
from statistics import fmean


CHECKOUT = re.compile(
    r'"GET /done/bundle_(\d+)_(\d+)_w([a-f0-9]{8})/([a-zA-Z0-9]{10})/[^ ]*'
    r' HTTP/1\.[01]" (\d{3})(?:\s|$)'
)
OPEN = re.compile(r'"GET /bundle_(\d+)_(\d+)_w([a-f0-9]{8}) HTTP/1\.[01]" 200(?:\s|$)')


PURCHASE = re.compile(
    r"^Observation: CURRENT WEB PAGE: \{\n"
    r"(?:(?!^Observation:)[^\n]*\n)*?"
    r"[^\n]+\nPrice: \$(?P<price>\d+(?:\.\d+)?) *\n"
    r"(?:(?!^(?:Observation:|Agent ))[^\n]*\n)*?"
    r"^\[Buy Now\] \}\n"
    # 原生 Store 只写记忆，页面仍停留在本次购买商品。
    r"(?:^Agent [^\n]+ takes \d+-step Action:\n\{\n\s*name: Store\n"
    r"\s*params: [^\n]*\n\}\nObservation: \[Step \d+\] Stored content:[^\n]*\n)*"
    r"Agent [^\n]+ takes \d+-step Action:\n\{\n\s*name: click\n"
    r"\s*params: \{'button': 'Buy Now'\}\n\}\nObservation: shopping is finished\.$",
    re.MULTILINE,
)


def read_json(path: Path, expected_digest: str | None = None):
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    if expected_digest is not None and digest != expected_digest:
        raise ValueError(f"Frozen shopping input differs: {path.name}")
    return json.loads(data), digest


def checkout_log(path: Path, task_id: int, step_count: int):
    """按时间保留商店成功完成的购买请求，不使用 Agent 的购后总结。"""
    raw = path.read_bytes()
    text = raw.decode()
    opened = {(int(group), int(step), session) for group, step, session in OPEN.findall(text)}
    if ({(group, step) for group, step, _ in opened} != {(task_id, i) for i in range(step_count)}
            or len({session for _, _, session in opened}) != 1):
        raise ValueError("Expected the complete native shopping session family")
    steps: list[list[str]] = [[] for _ in range(step_count)]
    events = []
    for group, step, session, asin, status in CHECKOUT.findall(text):
        index = int(step)
        if (int(group), index, session) not in opened:
            raise ValueError("Checkout trace contains another task or an invalid step")
        if status == "200":
            steps[index].append(asin)
            events.append((index, f"bundle_{group}_{step}_w{session}", asin))
    return steps, events, sha256(raw).hexdigest()


def checkout_prices(path, events, step_count):
    """只使用与 HTTP 成交逐笔一致的会话、商品和价格。回溯后的最后一次成交覆盖前次。"""
    raw = path.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    purchases = [{"step": i, "purchased_asin": None} for i in range(1, step_count + 1)]
    if len(rows) != len(events):
        raise ValueError("Checkout price count differs from the store transactions")
    for (index, session, asin), row in zip(events, rows, strict=True):
        price = row["price"]
        if ((row["session"], row["asin"]) != (session, asin)
                or type(price) not in (int, float) or not isfinite(price) or price < 0):
            raise ValueError("Checkout price does not match the store transaction")
        purchases[index].update(purchased_asin=asin, purchased_price=price)
    return purchases, sha256(raw).hexdigest()


def exact(values, expected) -> list[bool]:
    """共用冻结的参考商品，空结果按未匹配处理。"""
    return [purchased == target for purchased, target in zip(values, expected, strict=True)]


def development_entry(group, anchor, panel, panel_sha):
    """核对竞品启动组属于已完成的开发回执或正式入口冻结的开发派发。"""
    protocol = anchor["protocol"]
    if (anchor["split"] != "dev" or protocol["memory_profile"] != "configured"
            or protocol["panel_sha256"] != panel_sha):
        raise ValueError("MAGE requires frozen Advanced development inputs")
    if anchor.get("stage") == "shopping-dispatch":
        from prepare_memoryarena_shopping_panel import select_groups

        selected = select_groups(panel, "dev", smoke=anchor["smoke"], screen_groups=anchor.get("screen_groups"))
        if (anchor["rows"] or "candidate_freeze_sha256" not in protocol["evaluation"]
                or anchor["selected_groups"] != [item["id"] for item in selected]
                or group not in anchor["selected_groups"]):
            raise ValueError("MAGE group differs from the frozen Shopping dispatch")
        return next(item for item in selected if item["id"] == group)
    entries = [item for item in panel["panels"]["dev"] if item["id"] == group]
    runs = [row for row in anchor["rows"] if row["id"] == group]
    if len(entries) != 1 or len(runs) != 1 or not runs[0]["arms"]["best-memory-hybrid"]["valid"]:
        raise ValueError("MAGE requires a completed frozen Advanced development group")
    return entries[0]


def audit_gateway(directory, protocol, group, best_sha, native_calls):
    """核对 MAGE 原生调用与同一冻结任务的网关收件，失败重试单列。"""
    from official_memoryarena_math import EMPTY_STOP_RESPONSE
    from product_baseline import fingerprint

    contract, contract_sha = read_json(directory / "contract.json")
    expected = {
        "group": group, "model": protocol["model"], "endpoint_sha256": fingerprint(protocol["endpoint"]),
        "temperature": protocol["temperature"], "top_p": 1, "thinking": False,
        "output_tokens": protocol["agent_budget"], "panel_sha256": protocol["panel_sha256"],
        "gate": protocol["generation_gate"], "original_shopping_receipt_sha256": best_sha,
    }
    if any(contract[key] != value for key, value in expected.items()):
        raise ValueError("MAGE gateway contract differs from frozen Shopping")
    raw = (directory / "qwen.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    request = {key: expected[key] for key in ("model", "temperature", "top_p", "thinking")}
    request.update(max_tokens=expected["output_tokens"], timeout_seconds=contract["timeout"])
    empty_stop_retries = 0
    for index, row in enumerate(rows):
        if (any(row[key] != value for key, value in request.items())
                or not re.fullmatch(r"[0-9a-f]{64}", row["request_sha256"])):
            raise ValueError("MAGE sent a different gateway request")
        if row["verified_response"]:
            if row["response_model"] != expected["model"] or row["visible_chars"] <= 0:
                raise ValueError("Unexpected MAGE gateway response")
        elif row.get("error") == EMPTY_STOP_RESPONSE:
            following = rows[index + 1] if index + 1 < len(rows) else {}
            if (contract.get("retry_empty_stop") is not True or row.get("response_model") != expected["model"]
                    or row.get("attempt") != 1 or row.get("finish_reason") != "stop"
                    or row.get("visible_chars") != 0 or row.get("tool_calls") != 0
                    or following.get("attempt") != 2 or following.get("request_sha256") != row["request_sha256"]
                    or following.get("verified_response") is not True):
                raise ValueError("Unverified retry of an empty MAGE response")
            empty_stop_retries += 1
        elif "error" not in row:
            raise ValueError("Unverified MAGE response without a recorded failure")
    verified = sum(row["verified_response"] for row in rows)
    if not native_calls or verified != native_calls:
        raise ValueError("MAGE gateway receipts differ from native model calls")
    result = {"contract_sha256": contract_sha, "requests_sha256": sha256(raw).hexdigest(),
              "attempts": len(rows), "verified_responses": verified,
              "transport_errors": len(rows) - verified - empty_stop_retries}
    if contract.get("retry_empty_stop") is True:
        result["empty_stop_retries"] = empty_stop_retries
    return result


def audit(dataset: Path, panel: Path, mage_run: Path, best_memory_receipt: Path,
          *, upstream: Path | None = None, assets: Path | None = None, output: Path | None = None,
          generation_gate: Path | None = None, mage_gateway_audit: Path | None = None,
          asset_verification_receipt: Path | None = None, mage_checkout_prices: Path | None = None,
          mage_source_best_memory_receipt: Path | None = None):
    """分别复核双方的原生交付，以共同的 ASIN 定义核对同一任务。"""
    if mage_source_best_memory_receipt is not None and mage_gateway_audit is None:
        raise ValueError("A MAGE source reference requires its gateway audit")
    frozen, panel_sha = read_json(panel)
    result, mage_sha = read_json(mage_run / "result.json")
    own, best_sha = read_json(best_memory_receipt)
    group, = [item for item in frozen["panels"]["dev"] if item["id"] == result["task_id"]]
    task, _ = read_json(panel.parent / group["task_file"], group["sha256"])
    data = dataset.read_bytes()
    if sha256(data).hexdigest() != frozen["dataset_sha256"]:
        raise ValueError("MAGE and BestMemory must use the same frozen shopping dataset")
    bundle, = (item for line in data.splitlines() if (item := json.loads(line))["id"] == group["id"])
    expected = [answer["target_asin"] for answer in bundle["answers"]]
    if (expected != [step["target_asin"] for step in task["steps"]]
            or result["panels_sha256"] != panel_sha or own["protocol"]["panel_sha256"] != panel_sha
            or own["protocol"]["model"] != result["model"]
            or result["max_judge_retries"] != 0):
        raise ValueError("Shopping task, reference answers or model differ")

    mage_selected = [asin for reference, asin in result["answer_pairs"] if reference == ""]
    mage_exact = exact(mage_selected, expected)
    if (mage_exact != result["exact"] or sum(mage_exact) != result["exact_steps"]
            or all(mage_exact) != result["exact_success"]
            or len(result["sub_scores"]) != len(expected)
            or not all(score in (0, 1) for score in result["sub_scores"])
            or all(result["sub_scores"]) != result["task_success"]):
        raise ValueError("Unexpected native MAGE results")
    checkouts, events, store_sha = checkout_log(mage_run / "store.log", group["id"], len(expected))
    observed = [choices[-1] if choices else None for choices in checkouts]

    best, = [row["arms"]["best-memory-hybrid"] for row in own["rows"] if row["id"] == group["id"]]
    logs = best["native_logs"]
    steps_log, = [path for path in logs if Path(path).parent.name == "step_results"]
    native, native_sha = read_json(Path(steps_log), logs[steps_log])
    best_asins = [step["purchased_asin"] for step in native["steps"]]
    if (not best["valid"] or native["task_id"] != task["task_id"]
            or native["completed_steps"] != len(expected)
            or [step["step"] for step in native["steps"]] != list(range(1, len(expected) + 1))
            or [step["target_asin"] for step in native["steps"]] != expected
            or [score["purchased_asin"] for score in best["scores"]] != best_asins):
        raise ValueError("Unexpected BestMemory native checkout results")

    usage, usage_sha = read_json(mage_run / f"task_{group['id']}_token_usage.json")
    calls = usage["calls"]
    if (usage["llm_name"] != result["model"] or usage["num_calls"] != len(calls)
            or any(sum(call[key] for call in calls) != usage[f"total_{key}"]
                   for key in ("prompt_tokens", "completion_tokens"))):
        raise ValueError("Unexpected MAGE call or token accounting")

    receipt = {
        "group": group["id"], "steps": len(expected), "model": result["model"], "panel_sha256": panel_sha,
        "mage_receipt_sha256": mage_sha, "mage_store_log_sha256": store_sha, "mage_usage_sha256": usage_sha,
        "best_memory_receipt_sha256": best_sha, "best_memory_native_steps_sha256": native_sha,
        "mage": {
            "reported_asin_exact": sum(mage_exact), "observed_checkouts": sum(map(len, checkouts)),
            "last_checkout_asin_exact": sum(exact(observed, expected)),
            "reported_asin_differs_from_last_checkout_steps": [
                index for index, (a, b) in enumerate(zip(mage_selected, observed, strict=True), 1)
                if (a or None) != b
            ],
            "steps_with_multiple_checkouts": sum(len(steps) > 1 for steps in checkouts),
            "native_pass_steps": sum(result["sub_scores"]), "native_group_success": result["task_success"],
            "model_calls": usage["num_calls"], "input_tokens": usage["total_prompt_tokens"],
            "output_tokens": usage["total_completion_tokens"], "elapsed_seconds": result["elapsed_seconds"],
        },
        "best_memory": {
            "checkout_asin_exact": sum(exact(best_asins, expected)),
            "native_group_success": all(score["success"] for score in best["scores"]),
            "native_ps": fmean(score["reward"] for score in best["scores"]),
        },
    }

    if mage_gateway_audit is not None:
        anchor, anchor_sha = own, best_sha
        if mage_source_best_memory_receipt is not None:
            anchor, anchor_sha = read_json(mage_source_best_memory_receipt)
            # 每个购物组从独立会话启动。扩大开发组数不改变同一组内的历史。
            candidate_fields = {"adapters", "evaluation", "harness_sha256", "memory_engine"}
            def _comparable_protocol(proto):
                cleaned = {key: value for key, value in proto.items() if key not in candidate_fields}
                if isinstance(cleaned.get("auxiliary_transport"), dict):
                    cleaned["auxiliary_transport"] = {
                        k: v for k, v in cleaned["auxiliary_transport"].items() if k != "adapter_sha256"
                    }
                return cleaned
            own_protocol = _comparable_protocol(own["protocol"])
            anchor_protocol = _comparable_protocol(anchor["protocol"])
            if own_protocol != anchor_protocol or own["smoke"] != anchor["smoke"]:
                raise ValueError("MAGE source receipt differs from the current Shopping protocol or group")
            development_entry(group["id"], own, frozen, panel_sha)
            development_entry(group["id"], anchor, frozen, panel_sha)
        receipt["mage"]["gateway"] = audit_gateway(
            mage_gateway_audit, anchor["protocol"], group["id"], anchor_sha, len(calls),
        )
        if mage_source_best_memory_receipt is not None:
            receipt["mage"]["gateway"]["source_best_memory_receipt_sha256"] = anchor_sha
    purchases = []
    if mage_checkout_prices is not None:
        purchases, price_sha = checkout_prices(mage_checkout_prices, events, len(expected))
        receipt["mage"]["checkout_prices_sha256"] = price_sha
    if upstream is not None:
        logs = {}
        for index, choices in enumerate(checkouts):
            path = mage_run / f"task_{group['id']}_subtask_{index}.log"
            raw = path.read_bytes()
            logs[path.name] = sha256(raw).hexdigest()
            if mage_checkout_prices is None:
                purchases.append(purchased_step(raw.decode(), choices, index + 1))
        receipt["common_rescore"] = rescore(
            upstream, assets, output, own["protocol"], task, purchases, native["steps"], logs,
            generation_gate=generation_gate, asset_verification_receipt=asset_verification_receipt,
        )
    return receipt


def purchased_step(trace: str, checkouts: list[str], step: int):
    """关联商店结账与对应的购买前页面。缺少价格或次数不一致时拒绝复评。"""
    pages = list(PURCHASE.finditer(trace))
    if len(pages) != len(checkouts) or trace.count("\nObservation: shopping is finished.\n") != len(checkouts):
        raise ValueError(f"Unable to reconcile checkout pages and store transactions for step {step}")
    if not checkouts:
        return {"step": step, "purchased_asin": None}
    page = pages[-1]
    return {"step": step, "purchased_asin": checkouts[-1], "purchased_price": float(page["price"])}


def rescore(upstream, assets, output, protocol, task, purchases, best_steps, logs,
            *, generation_gate=None, asset_verification_receipt=None):
    """用冻结的发布方评分器和同一裁判复评，保留原生执行的差异。"""
    import subprocess
    import sys

    from generation_gate import GenerationGate
    from official_memoryarena_math import GatewayChatClient
    from shopping_assets import verify_asset_receipt
    from openai import OpenAI

    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    scorer_path = "env/env_systems/web_shopping_env/compute_reward.py"
    helpers_path = "env/env_systems/web_shopping_env/runtime/reward_helpers.py"
    changed_files = subprocess.check_output(
        ["git", "-C", str(upstream), "status", "--porcelain", "--", scorer_path, helpers_path], text=True,
    )
    if revision != protocol["upstream"] or changed_files:
        raise ValueError("Official scorer does not match the frozen Shopping receipt")
    assets = assets.resolve()
    asset_proof = verify_asset_receipt(assets, protocol["assets_sha256"], asset_verification_receipt)
    sys.path.insert(0, str(upstream))
    from env.env_systems.web_shopping_env import compute_reward as scorer

    output.parent.mkdir(parents=True, exist_ok=True)
    attempts_path = output.with_suffix(".qwen.jsonl")
    with attempts_path.open("x", encoding="utf-8"):
        pass
    model = protocol["model"]
    endpoint = os.environ["MODEL_ENDPOINT"]
    if endpoint.rstrip("/") != protocol["endpoint"].rstrip("/"):
        raise ValueError("Rescore requires the same judge endpoint as the frozen Shopping receipt")
    client = OpenAI(api_key=os.environ["BEST_MEMORY_API_KEY"], base_url=endpoint, max_retries=0)
    attempts = []
    gate = GenerationGate(generation_gate) if generation_gate is not None else None
    gateway = GatewayChatClient(client, model, protocol["judge_budget"], protocol.get("judge_thinking", False),
                                timeout=300, audit=attempts, receipt=attempts_path, generation_gate=gate)
    catalog = scorer.load_catalog(assets / "product_catalog")
    judge = scorer.AttributeJudge(gateway, model)
    scores = {}
    for arm, steps in (("mage", purchases), ("best_memory", best_steps)):
        scores[arm] = []
        for step, truth in zip(steps, task["steps"], strict=True):
            purchased_asin = step["purchased_asin"]
            asins = (truth["target_asin"], purchased_asin)
            if any(asin and not catalog.name_by_asin.get(asin.upper()) for asin in asins):
                raise ValueError(f"Official catalog title unavailable for step {step['step']}")
            # 原生回执可能用 Product N 占位。在评分端按 ASIN 查找共同标题，保留实际支付价格。
            transaction = {
                "step": step["step"], "purchased_asin": purchased_asin,
                "purchased_price": step.get("purchased_price"),
            }
            scores[arm].append(scorer.compute_reward_for_step(
                transaction, truth, catalog, attribute_judge=judge,
                judge_context={"arm": arm, "task_id": task["task_id"], "step": step["step"]},
            ))
    valid = all(not step["components"]["attribute_judge"]["error"]
                for arm in scores.values() for step in arm)
    deltas = [a["reward"] - b["reward"] for a, b in zip(scores["best_memory"], scores["mage"], strict=True)]
    return {
        "track": "official-scorer-regrade-of-separate-native-runs", "titles": "shared-catalog", "groups": int(valid), "valid": valid,
        "common_steps": len(deltas) if valid else 0, "scorer_commit": revision,
        "assets_sha256": protocol["assets_sha256"], "asset_verification": asset_proof,
        "endpoint": endpoint, "model": model,
        "judge_budget": protocol["judge_budget"], "judge_response_count": sum(r["verified_response"] for r in attempts),
        "generation_gate": gate.identity if gate else None,
        "judge_attempt_count": len(attempts),
        "judge_cache_hits": sum(s["components"]["attribute_judge"]["from_cache"]
                                for arm in scores.values() for s in arm), "judge_receipts": attempts_path.name, "mage_page_log_sha256": logs,
        "scores": scores,
        "ps": {arm: fmean(s["reward"] for s in steps) for arm, steps in scores.items()} if valid else {},
        "sr": {arm: int(all(s["success"] for s in steps)) for arm, steps in scores.items()} if valid else {},
        "best_memory_step_outcomes": {"wins": sum(delta > 0 for delta in deltas),
                                     "losses": sum(delta < 0 for delta in deltas),
                                     "ties": sum(delta == 0 for delta in deltas)} if valid else {},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dataset", "panel", "mage-run", "best-memory-receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("upstream", "assets", "output", "generation-gate", "mage-gateway-audit", "asset-verification-receipt",
                 "mage-checkout-prices", "mage-source-best-memory-receipt"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if 0 < sum(path is not None for path in (args.upstream, args.assets, args.output)) < 3:
        parser.error("--upstream, --assets and --output are required together for official rescoring")
    if args.generation_gate and (args.upstream is None or not (args.generation_gate / "limit").is_file()):
        parser.error("--generation-gate requires live rescoring and an initialized gate")
    if args.asset_verification_receipt and args.upstream is None:
        parser.error("--asset-verification-receipt requires official rescoring")
    result = audit(**vars(args))
    document = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(document, end="")
    else:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(document)
        if not result["common_rescore"]["valid"]:
            raise SystemExit(1)
