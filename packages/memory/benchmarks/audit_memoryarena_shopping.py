"""从原生购物日志和已记录的属性判断离线复算奖励，不重新调用裁判。"""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import nullcontext
import json
from pathlib import Path
from statistics import fmean
import subprocess
import sys

from official_memoryarena_shopping import ARMS, NATIVE_CONFIG, UPSTREAM, digest, generation_counts, save, summarize
from prepare_memoryarena_shopping_panel import DATA_REVISION, DATASET_SHA, minimum_paired_steps, select_groups
from product_baseline import fingerprint
from replay_shopping_memory import ShoppingReplay
from shopping_assets import verify_asset_receipt
from shopping_receipts import RECEIPT_ARM, RECEIPT_BUDGET
from shopping_opening import matching_opening, opening_inputs


class RecordedAttributes:
    """复用该步原有的属性划分，属性和商品名必须与原生评分输入一致。"""

    def __init__(self, score, scorer):
        self.score = score
        self.scorer = scorer

    def judge(self, attributes, purchased_name, *, context):
        parts = self.score["components"]
        matched, missing = parts["matched_attributes"], parts["missing_attributes"]
        if (attributes != parts["attributes"] or purchased_name != self.score["purchased_name"]
                or Counter(matched + missing) != Counter(attributes) or set(matched) & set(missing)):
            raise ValueError("Recorded attribute decision differs from native step")
        return self.scorer.AttributeJudgeResult(
            matched, missing, raw_response=None, parsed_response=None, **parts["attribute_judge"],
        )


def verify_arm(arm, name, item, task, protocol, root, scorer, catalog, seen, replay, memory):
    """绑定任务、评估臂、六个购买日志和原生分数，拒绝重复使用其他组的轨迹。"""
    if protocol.get("generation_gate") and generation_counts(arm, name, protocol) != arm["generation_counts"]:
        raise ValueError("Shopping generation counts differ from the raw receipt")
    logs = arm["native_logs"]
    results = [path for path in logs if Path(path).parent.name == "step_results"]
    if len(logs) != 7 or len(results) != 1:
        raise ValueError("Incomplete shopping logs")
    for path, checksum in logs.items():
        source = Path(path).resolve()
        if (not source.is_relative_to(root) or source in seen
                or not any(part.startswith(f"{item['id']}-{name}-") for part in source.relative_to(root).parts)
                or digest(source) != checksum):
            raise ValueError("Changed or misassigned shopping log")
        seen.add(source)
    native = json.loads(Path(results[0]).read_bytes())
    if (native["task_id"] != task["task_id"] or native["completed_steps"] != 6
            or {s["log_file"] for s in native["steps"]} != set(logs) - set(results)
            or [s["step"] for s in native["steps"]] != list(range(1, 7))):
        raise ValueError("Shopping task or step order differs")
    valid = True
    opening = None
    bind_requests = protocol.get("generation_gate") and arm["valid"]
    agent_requests = []
    if bind_requests:
        import run_shopping as runner
        from agent.webshop import DEFAULT_SYSTEM_PROMPT

        extra = {"chat_template_kwargs": {"enable_thinking": False}}
    for step, truth, episode, score in zip(
        native["steps"], task["steps"], arm["episodes"], arm["scores"], strict=True,
    ):
        interaction = json.loads(Path(step["log_file"]).read_bytes())
        if (interaction["task_id"] != f"{task['task_id']}_step_{step['step']}"
                or interaction["model"] != protocol["model"] or interaction["max_tokens"] != protocol["agent_budget"]
                or step["step"] != truth["step"] or step["target_asin"] != truth["target_asin"]):
            raise ValueError("Unexpected shopping interaction")
        # 官方轨迹首条是固定的对话示例，下一条才是首次基于环境观察做出的动作。
        turns = interaction["experiences"][0]["turns"]
        if len(turns) != episode["turns"] + 1:
            raise ValueError("Shopping turn count differs from native log")
        if bind_requests and not episode.get("replayed"):
            for messages in opening_inputs(runner, turns[1:]):
                if not any(message["role"] == "system" for message in messages):
                    messages = [{"role": "system", "content": DEFAULT_SYSTEM_PROMPT}, *messages]
                payload = {
                    "model": protocol["model"], "temperature": protocol["temperature"],
                    "top_p": 1, "messages": messages,
                }
                agent_requests.append(fingerprint([payload, protocol["agent_budget"], extra]))
        if memory is not None:
            replay.verify_step(memory, interaction, episode, step["step"])
        if step["step"] == 1 and arm["valid"]:
            opening = turns[1]
            if not opening["input_messages"][-1]["content"].startswith("<memory_context>\nNone\n</memory_context>\n"):
                raise ValueError("Shopping group started with nonempty memory")
        verified = scorer.compute_reward_for_step(
            step, truth, catalog, attribute_judge=RecordedAttributes(score, scorer),
            judge_context={"task_id": task["task_id"], "step": step["step"]},
        )
        judge_error = bool(verified["components"]["attribute_judge"]["error"])
        if verified != score or judge_error != episode["judge_error"]:
            raise ValueError("Recomputed shopping reward differs")
        valid &= not episode["error"] and not judge_error and episode["turns"] > 0
    if valid != arm["valid"]:
        raise ValueError("Shopping arm validity differs")
    if memory is not None and name == RECEIPT_ARM and memory[0].receipt_deliveries != arm["receipt_deliveries"]:
        raise ValueError("Native shopping receipt deliveries differ from replay")
    if bind_requests:
        # 失败重试、空响应和复用开场都没有对应的新动作。
        received = [call["request_sha256"] for call in arm["generation_audit"]["agent"]
                    if call["verified_response"] and call["visible_chars"] > 0]
        if agent_requests != received:
            raise ValueError("Shopping action inputs differ from the recorded gateway requests")
    return opening, len(agent_requests)


def opening_diagnostics(rows, openings, arms=ARMS):
    """首步没有历史可供召回。独立记录相同输入的动作差异，后续得分仍受首步轨迹影响。"""
    paired = [row for row in rows if all(a["valid"] for a in row["arms"].values())]
    identical = [pair for pair in openings if pair[0]["input_messages"] == pair[1]["input_messages"]]
    if len(paired) != len(openings):
        raise ValueError("Shopping opening count differs from paired groups")
    return {
        "same_input": len(identical),
        "same_action_given_same_input": sum(
            a["output_message"]["content"] == b["output_message"]["content"] for a, b in identical
        ),
        "arms": {
            name: {
                "step_1_ps": fmean(row["arms"][name]["scores"][0]["reward"] for row in paired),
                "steps_2_to_6_ps": fmean(s["reward"] for row in paired for s in row["arms"][name]["scores"][1:]),
                "successful_steps": sum(s["success"] for row in paired for s in row["arms"][name]["scores"]),
            } for name in arms
        },
    }


def audit(args, *, asset_verification_receipt: Path | None = None):
    """仅结算完整的正式面板，保留无效尝试和分类汇总的独立计数。"""
    raw = args.receipt.read_bytes()
    receipt = json.loads(raw)
    protocol = receipt["protocol"]
    base = Path(__file__).resolve().parent
    if protocol["memory_profile"] == "configured" and not args.native_scores_only:
        raise ValueError("Configured Shopping requires native-score auditing and its persisted SDK archive")
    comparison = protocol.get("receipt_comparison")
    arms = ARMS
    if comparison is not None:
        arms = (ARMS[1], RECEIPT_ARM)
        if (comparison != {"arms": list(arms), "receipt_budget": RECEIPT_BUDGET,
                           "adapter_sha256": digest(base / "shopping_receipts.py")}
                or protocol["evaluation"]["track"] != "development"
                or protocol["transition_fields"] is not None):
            raise ValueError("Unexpected shopping receipt experiment")
    panel = json.loads(args.panel.read_bytes())
    git = ["git", "-C", str(args.upstream)]
    if (subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != UPSTREAM
            or subprocess.check_output([*git, "diff", "HEAD", "--name-only"]).strip()
            or protocol["upstream"] != UPSTREAM or panel["upstream"] != UPSTREAM
            or panel["dataset_revision"] != DATA_REVISION or panel["dataset_sha256"] != DATASET_SHA
            or digest(args.panel) != protocol["panel_sha256"]
            or digest(args.upstream / NATIVE_CONFIG) != protocol["native_config_sha256"]):
        raise ValueError("Shopping evaluation inputs differ")
    dev, holdout = (panel["panels"][key] for key in ("dev", "holdout"))
    screen_groups = receipt.get("screen_groups")
    selected = select_groups(panel, receipt["split"], smoke=args.smoke, screen_groups=screen_groups)
    selection_sha = digest(base / "prepare_memoryarena_shopping_panel.py") if screen_groups is not None else None
    rows = receipt["rows"]
    if (args.smoke != receipt["smoke"] or len(dev) != 90 or len(holdout) != 60
            or (screen_groups is not None and protocol["evaluation"]["track"] == "product")
            or protocol.get("screen_selection_sha256") != selection_sha
            or len({item["id"] for item in dev + holdout}) != 150
            or {item["family"] for item in dev} & {item["family"] for item in holdout}
            or [r["id"] for r in rows] != [item["id"] for item in selected]):
        raise ValueError("Incomplete or overlapping shopping panel")
    if receipt["split"] == "holdout":
        if not args.development_receipt or digest(args.development_receipt) != receipt["development_sha256"]:
            raise ValueError("Missing frozen development run")
        training = json.loads(args.development_receipt.read_bytes())
        if (training["protocol"] != protocol or training["split"] != "dev" or training["smoke"]
                or training.get("screen_groups") is not None
                or [row["id"] for row in training["rows"]] != [item["id"] for item in dev]
                or summarize(training["rows"], arms)["steps_after_opening"] < 100):
            raise ValueError("Development run differs")
    from official_memoryarena_shopping import TRANSITION_FIELDS

    sources = {str(f.relative_to(base.parent)): digest(f) for f in (base.parent / "src").rglob("*.py")}
    adapters = ("official_memoryarena_math.py", "official_memoryarena_search.py", "memoryarena_backend.py",
                "shopping_opening.py", "onnx_embedding.py")
    if (protocol["opening"] != "shared-exact-episode-v1" or not protocol["logical_timestamps"]
            or protocol["transition_fields"] not in (None, TRANSITION_FIELDS)
            or sources != protocol["memory_engine"]
            or digest(base / "official_memoryarena_shopping.py") != protocol["harness_sha256"]
            or protocol["adapters"] != {name: digest(base / name) for name in adapters}
            or digest(args.embedding_dir / "manifest.json") != protocol["embedding_sha256"]):
        raise ValueError("Shopping memory replay requires the original code and embedding model")
    asset_check = verify_asset_receipt(args.assets.resolve(), protocol["assets_sha256"], asset_verification_receipt)
    sys.path.insert(0, str(args.upstream.resolve()))
    from env.env_systems.web_shopping_env import compute_reward as scorer

    catalog = scorer.load_catalog(args.assets / "product_catalog")
    replay = None if args.native_scores_only else ShoppingReplay(args.upstream.resolve(), args.embedding_dir, protocol)
    seen = set()
    attempts = 0
    verified_agent_requests = 0
    openings = []
    compression = []
    for row, item in zip(rows, selected, strict=True):
        task_file = args.panel.parent / f"tasks/{item['id']:03d}.json"
        if (digest(task_file) != item["sha256"] or row["family"] != item["family"]
                or set(row["arms"]) != set(arms) or set(row.get("previous_attempts", {})) - set(arms)):
            raise ValueError("Shopping task or arms differ")
        matching_opening(row)
        task = json.loads(task_file.read_bytes())
        pair = []
        if replay is not None:
            replay.compression.clear()
        for name in arms:
            previous = row.get("previous_attempts", {}).get(name, [])
            if any(a["valid"] for a in previous):
                raise ValueError("Valid shopping attempt was replaced")
            for arm in [*previous, row["arms"][name]]:
                context = replay.arm(name, row["id"]) if replay is not None and arm["valid"] else nullcontext()
                with context as memory:
                    opening, requests = verify_arm(arm, name, item, task, protocol, args.receipt.resolve().parent,
                                                   scorer, catalog, seen, replay, memory)
                verified_agent_requests += requests
                attempts += 1
            if opening is not None:
                pair.append(opening)
        if len(pair) == 2:
            openings.append(pair)
            if replay is not None:
                compression.extend(replay.compression)
    summary = summarize(rows, arms)
    paired_steps = summary["steps_after_opening"]
    if replay is not None and protocol["transition_fields"] and len(compression) != paired_steps:
        raise ValueError("Missing paired shopping context measurements")
    if (summary != receipt["summary"] or paired_steps < minimum_paired_steps(args.smoke, screen_groups)
            or args.receipt.read_bytes() != raw):
        raise ValueError("Invalid or changing shopping receipt")
    result = {"receipt_sha256": digest(args.receipt), "audit_sha256": digest(Path(__file__)),
              "split": receipt["split"], "verified_logs": len(seen), "recomputed_rewards": attempts * 6,
              "verified_agent_requests": verified_agent_requests,
              "previous_attempts": attempts - len(rows) * 2, "summary": summary,
              "opening": opening_diagnostics(rows, openings, arms), "smoke": args.smoke,
              **({"screen_groups": screen_groups} if screen_groups is not None else {})}
    if replay is None:
        result["scope"] = "native_scores_only"
    else:
        result["same_history"] = {"requests": len(compression), "shorter": sum(x > y for x, y in compression),
                                  "unfiltered_chars": sum(x for x, _ in compression),
                                  "delivered_chars": sum(y for _, y in compression)}
    result["steps_after_opening"] = paired_steps
    if asset_check is not None:
        result["asset_verification"] = asset_check
    if replay is not None:
        result.update(verified_memory_requests=replay.verified, verified_opening_actions=replay.opening_actions,
                      memory_replay_sha256=digest(base / "replay_shopping_memory.py"))
    result["families"] = {name: summarize([r for r in rows if r["family"] == name], arms)
                          for name in sorted({r["family"] for r in rows})}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("upstream", "panel", "assets", "receipt", "output", "embedding-dir"):
        parser.add_argument(f"--{argument}", required=True, type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--development-receipt", type=Path)
    parser.add_argument("--asset-verification-receipt", type=Path,
                        help="Reuse the full asset check while file identities and timestamps match")
    parser.add_argument("--native-scores-only", action="store_true",
                        help="Verify native rewards and logged opening without reconstructing SDK recall")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new audit output")
    if (args.asset_verification_receipt is not None
            and args.asset_verification_receipt.resolve() == args.output.resolve()):
        parser.error("Choose distinct audit and asset verification outputs")
    result = audit(args, asset_verification_receipt=args.asset_verification_receipt)
    save(args.output, result)
    print(json.dumps(result), digest(args.output))
