"""核对 Shopping 原生输入与已落盘的 SDK 交付，并按步骤定位购买结果。"""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

from audit_local_archive import audit as audit_archive
from best_memory.text import contains_term
from local_evaluation import write_json
from memoryarena_backend import MEMORY_CONTEXT_OPEN, MEMORY_QUERY_SEPARATOR
from official_memoryarena_shopping import ARMS
from product_baseline import fingerprint


def verified_logs(arm, directory):
    """只读取当前运行中 SHA-256 已登记的原生总表及六份交互。"""
    logs = {}
    for name, expected in arm["native_logs"].items():
        path = Path(name)
        if path.resolve() != path or not path.is_relative_to(directory):
            raise ValueError("Unexpected path in native Shopping receipt")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError("Changed native Shopping log")
        logs[name] = json.loads(raw)
    result_path, = (Path(name) for name in logs if Path(name).parent.name == "step_results")
    steps = logs[str(result_path)]["steps"]
    if [row["step"] for row in steps] != list(range(1, 7)) or set(logs) != {
        str(result_path), *(row["log_file"] for row in steps),
    }:
        raise ValueError("Unexpected Shopping episode order or incomplete native logs")
    return result_path, [(row, logs[row["log_file"]]["experiences"][0]) for row in steps]


def verify_prompt(packet, delivery, prompt):
    """把同一步的 SQLite 交付归档、候选收件和原生 Agent 请求绑定。"""
    if packet.get("archive_state") == "retention_blocked":
        return False
    context = packet["context"]
    results = packet["results"]
    if (packet["requests"]["memory_prompt"] != prompt
            or results["history_size"] != delivery["history_size"]
            or fingerprint(packet["question"]["text"]) != delivery["question_sha256"]
            or results["context_sha256"] != delivery["context_sha256"]
            or len(context) + bool(packet["evidence"]) != delivery["chars"]):
        raise ValueError("Native Shopping prompt differs from the archived SDK delivery")
    order = [fingerprint(["SourceRef" if "source_id" in item["ref"] else "MemoryRef", item["ref"]])
             for item in packet["evidence"]]
    if order != delivery["order"]:
        raise ValueError("Native Shopping delivery order differs from the archive")
    return True


def diagnose_arm(arm, name, group, directory, receipt):
    _, candidate = ARMS
    result, native = verified_logs(arm, directory)
    prior_purchases = set()
    history = None
    if name == candidate:
        attempt, = (path.name for path in result.parents if path.name.startswith(f"{group}-{name}-"))
        key = fingerprint([f"shopping-{group}", attempt])[:20]
        history = directory / "tasks" / receipt.stem / ("history-" + key)
        if len(arm["deliveries"]) != len(native):
            raise ValueError("Each Shopping episode must have one configured SDK delivery")

    decisions = []
    for (step, trace), score in zip(native, arm["scores"], strict=True):
        index = step["step"]
        purchased = score["purchased_asin"]
        if (index != score["step"] or purchased != step["purchased_asin"]
                or score["target_asin"] != step["target_asin"]):
            raise ValueError("Shopping decision does not match the native reward input")
        turns = trace["turns"][1:]
        prompt = turns[0]["input_messages"][-1]["content"]
        before, separator, _ = prompt.rpartition(MEMORY_QUERY_SEPARATOR)
        if not separator or not before.startswith(MEMORY_CONTEXT_OPEN):
            raise ValueError("Unexpected native Shopping memory prompt")
        memory = before[len(MEMORY_CONTEXT_OPEN):]
        checked = None
        if history is not None:
            packet = json.loads((history / "questions" / (fingerprint(index)[:20] + ".json")).read_bytes())
            if packet["index"] != index:
                raise ValueError("Shopping delivery packet belongs to another episode")
            checked = verify_prompt(packet, arm["deliveries"][index - 1], prompt)
        target = score["target_asin"].casefold()
        observations = [trace["conversation"][turn["assistant_message_index"] + 1] for turn in turns]
        if any(message["role"] != "user" for message in observations):
            raise ValueError("Unexpected native Shopping observation")
        decisions.append({
            "step": index,
            "sdk_prompt_verified": checked,
            "history_checkout_ids": len(prior_purchases),
            "history_checkout_ids_delivered": (sum(contains_term(memory.casefold(), item) for item in prior_purchases)
                                              if checked is not False else None),
            "target_id_in_memory": contains_term(memory.casefold(), target) if checked is not False else None,
            "target_id_in_observations": any(contains_term(message["content"].casefold(), target)
                                             for message in observations),
            "checkout": bool(purchased),
            "exact_checkout": bool(purchased and purchased.casefold() == target),
            "score": score["reward"],
            "success": score["success"],
        })
        if purchased:
            prior_purchases.add(purchased.casefold())
    return decisions


def audit(receipt):
    """只检查已结算的公开开发组，原生分数由原评分核验程序独立复算。"""
    receipt = receipt.resolve()
    raw = receipt.read_bytes()
    document = json.loads(raw)
    protocol = document["protocol"]
    rows = document["rows"]
    if (document["split"] != "dev" or protocol["memory_profile"] != "configured"
            or protocol["evaluation"]["config"]["candidate"]["storage"] != "local-per-history-v1"
            or len(rows) != document["screen_groups"] or any(set(row["arms"]) != set(ARMS) for row in rows)):
        raise ValueError("Expected closed configured Shopping development groups and their SDK archive")
    archive = audit_archive(receipt.parent)
    grouped = []
    for row in rows:
        grouped.append({"group": row["id"], "arms": {
            name: diagnose_arm(row["arms"][name], name, row["id"], receipt.parent, receipt)
            for name in ARMS
        }} if all(arm["valid"] for arm in row["arms"].values()) else {"group": row["id"], "valid": False})
    arms = {}
    for name in ARMS:
        steps = [s for group in grouped if "arms" in group for s in group["arms"][name]]
        counts = Counter({"steps": len(steps)})
        for row in steps:
            counts.update({key: int(row[key] is True) for key in (
                "sdk_prompt_verified", "checkout", "exact_checkout", "target_id_in_observations", "success",
            )})
            counts.update({"history_checkout_ids": row["history_checkout_ids"],
                           "history_checkout_ids_delivered": row["history_checkout_ids_delivered"] or 0})
        arms[name] = dict(counts)
    if receipt.read_bytes() != raw:
        raise ValueError("Shopping receipt changed during delivery audit")
    return {"receipt_sha256": sha256(raw).hexdigest(), "sdk_archive": archive, "arms": arms, "groups": grouped}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--receipt", type=Path, required=True)
    cli.add_argument("--output", required=True, type=Path)
    args = cli.parse_args()
    if args.output.exists():
        cli.error("Choose a new delivery audit path")
    write_json(args.output, audit(args.receipt))
