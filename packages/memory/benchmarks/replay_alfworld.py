"""在官方 ALFWorld 环境逐步重放两臂的历史动作，无需模型和记忆后端。"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from agentmemorybench_adapter import AgentMemoryBenchMemory, TrajectoryModel
from benchmark_online import messages_digest, read_checkpoint
import configured_candidate as candidate
from native_stream_icl import NativeStreamICL, stream_icl_protocol
from official_alfworld import (
    FEEDBACK_PROTOCOL, OfficialWorker, alfworld_scenes, answer_generation_report, executed_tool_calls, load_alfworld_training,
    load_scene_panel, native_worker, order_tasks,
)
from paired_round_report import paired
from product_baseline import fingerprint
from product_report import group_interval
from smoke import digest


class ReplaySession:
    """官方环境提供观察，回执只提供当时的助手输出。二者按原始消息顺序逐条比对。"""

    def __init__(self, history):
        self.messages = iter(history)
        self.actions = 0

    def inject(self, items):
        for message in items:
            if message != next(self.messages, None):
                raise ValueError("ALFWorld observation differs from recorded history")

    def sync_action(self):
        message = next(self.messages, None)
        if not isinstance(message, dict) or message.get("role") != "assistant":
            raise ValueError("Missing recorded ALFWorld action")
        self.actions += 1
        return SimpleNamespace(messages=[message])


def replay_arm(worker, index, arm):
    """原生状态可能保留先前的无效动作。是否成功只按任务最终 result 判断。"""
    session = ReplaySession(arm["history"])
    execution = worker.run(index, session)
    if list(session.messages):
        raise ValueError("Unused ALFWorld history after game end")
    result = execution["result"]
    if (not isinstance(result, dict) or result.get("result") not in (0, 1)
            or result != arm["native"] or execution["status"] != arm["status"]
            or arm["correct"] is not (result["result"] == 1) or len(result["log"]) != arm["steps"]):
        raise ValueError("ALFWorld replay differs from recorded native result")
    if "environment_reward" in arm and execution["environment_reward"] != arm["environment_reward"]:
        raise ValueError("ALFWorld replay differs from recorded environment reward")
    return {"correct": arm["correct"], "actions": session.actions, "steps": len(result["log"])}


def summarize_action_grounding(rows):
    """汇总原生动作提议与实际执行的差异，保留原生终局判分。"""
    totals = defaultdict(Counter)
    for row in rows:
        for name, arm in row["arms"].items():
            counts = totals[name]
            counts["episodes"] += 1
            counts["model_turns"] += sum(message["role"] == "assistant" for message in arm["history"])
            log = arm["native"]["log"]
            counts["logged_actions"] += len(log)
            substituted = False
            for step in log:
                # 与官方 process_action 使用同样的大小写及首行规范化。
                proposal = step["output"].strip().lower().split("\n")[0]
                menu = step["admissible_commands"]
                executed = step["action"]
                outside = proposal not in menu
                selected = outside and executed in menu
                changed_verb = selected and proposal.split(maxsplit=1)[:1] != executed.split(maxsplit=1)[:1]
                counts["proposals_outside_menu"] += outside
                counts["substituted_into_menu"] += selected
                counts["substitutions_changing_verb"] += changed_verb
                substituted |= selected
            counts["episodes_with_substitution"] += substituted
    return {name: dict(counts) for name, counts in totals.items()}


def summarize_candidate_memory(rows, assembly):
    """区分已绑定能力、实际形成和真实交付。缺少逐局交付回执时只汇总已有记录。"""
    processors = defaultdict(Counter)
    delivered = Counter()
    episodes_by_layer = Counter()
    empty = 0
    reported = 0
    for row in rows:
        for run in row["processor_runs"]:
            processor = processors[run["name"]]
            processor["runs"] += 1
            processor["records"] += run["records"]
        recalls = row["arms"]["best_memory"].get("recall_deliveries")
        if recalls is None:
            continue
        reported += 1
        layers = Counter()
        for recall in recalls:
            layers.update(recall["layers"])
        delivered.update(layers)
        episodes_by_layer.update(layers.keys())
        empty += not layers
    return {
        "configured_execution_memory": any(binding["port"] == "execution_memory" for binding in assembly["bindings"]),
        "eager_processors": assembly["eager_processors"],
        "processor_activity": {name: dict(counts) for name, counts in processors.items()},
        "formation_calls": sum(row["formation_calls"] for row in rows),
        "verified_execution_receipts": sum(row["execution_receipts"] for row in rows),
        "episodes_reporting_delivery": reported,
        "episodes_with_empty_delivery": empty,
        "episodes_delivering_each_layer": dict(episodes_by_layer),
        "delivered_items_by_layer": dict(delivered),
    }


def verify_inputs(args, state):
    """校验原生运行依赖和完整面板。留出必须与指定的训练快照一致。"""
    protocol = state["protocol"].copy()
    split = protocol["split"]
    rows = state["rows"]
    if protocol.get("feedback_protocol") == FEEDBACK_PROTOCOL:
        execution = any(binding["port"] == "execution_memory"
                        for binding in protocol["candidate_assembly"]["bindings"])
        for row in rows:
            arm = row["arms"]["best_memory"]
            receipts = (executed_tool_calls(arm) if execution and protocol["mode"] == "online"
                        and arm["environment_reward"] is not None else {})
            if row["execution_receipts"] != len(receipts):
                raise ValueError("ALFWorld execution receipt count differs from the native tool history")
    complete = state["pending"] is None and len(rows) == len(protocol["panel"])
    valid_size = (len(rows) == 6 and split == "train_valid") if protocol["smoke"] else len(rows) >= 100
    if screen := protocol.get("screening"):
        valid_size = split == "train_valid" and not protocol["smoke"] and not screen["formal"]
    if args.completed_prefix and (not screen or protocol["mode"] != "online" or not rows):
        raise ValueError("Prefix replay requires completed pairs from an online development screen")
    if split not in ("train_valid", "new_std") or not valid_size or (not complete and not args.completed_prefix):
        raise ValueError("Expected a complete ALFWorld panel")
    upstream = args.agentbench.resolve()
    scene_indices = None
    if args.scene_panel:
        scene_indices, manifest_sha = load_scene_panel(args.scene_panel, upstream / "data/alfworld")
        if manifest_sha != protocol.get("scene_panel_sha256"):
            raise ValueError("ALFWorld replay scene manifest differs from the receipt")
    training_rows = None
    if protocol["mode"] == "frozen-holdout":
        if not args.training_receipt:
            raise ValueError("Frozen ALFWorld holdout requires training receipt")
        expected = protocol.pop("training_sha")
        training_rows, baseline, actual, _ = load_alfworld_training(
            args.training_receipt, protocol, upstream / "data/alfworld", scene_indices=scene_indices,
        )
        if (expected != actual or baseline != state["baseline_state"]
                or any(row["formation_outputs"] for row in rows)):
            raise ValueError("ALFWorld holdout memory differs from frozen training")
    elif protocol["mode"] != "online" or args.training_receipt or args.scene_panel:
        raise ValueError("Unexpected ALFWorld training mode")

    command, environment = native_worker(
        args.worker_python.absolute(), args.worker_root.resolve(), upstream, split,
    )
    root = upstream / "src/server/tasks/alfworld"
    files = (
        root / "task.py", root / "environment.py", root / "utils.py",
        root / "configs/base_config.yaml", root / "prompts/alfworld_multiturn_plan_first.json",
        upstream / "configs/tasks/alfworld.yaml", upstream / f"data/alfworld/{split}.json",
    )
    if (environment != protocol["worker_native"] or digest(args.assets_manifest) != protocol["assets_sha"]
            or {path.name: digest(path) for path in files} != protocol["official_sha"]
            or digest(Path(__file__).with_name("alfworld_worker.py")) != protocol["worker_sha"]
            or digest(Path(__file__).with_name("benchmark_online.py")) != protocol["checkpoint_sha"]
            or digest(Path(__file__).with_name("benchmark_order.py")) != protocol["order_helper_sha"]
            or digest(Path(__file__).with_name("official_alfworld.py")) != protocol["harness_sha"]):
        raise ValueError("ALFWorld replay dependencies differ from frozen protocol")
    if ("answer_transport_sha" in protocol
            and protocol["answer_transport_sha"] != digest(Path(__file__).with_name("generation_transport.py"))):
        raise ValueError("ALFWorld answer transport differs from frozen protocol")
    return command, scene_indices, training_rows


def scene_pair_summary(rows, baseline, scenes):
    """从原生复核结果计算配对差值，按共享场景整组重抽。"""
    result = paired(rows, baseline, "best_memory")
    if result["valid"] != len(rows) or result["valid"] < 100:
        raise ValueError("The ALFWorld scene panel requires at least 100 complete native pairs")
    deltas = defaultdict(list)
    for row in rows:
        a, b = (row["arms"][name]["correct"] for name in (baseline, "best_memory"))
        deltas[scenes[row["index"]]].append(int(b) - int(a))
    return {
        **result,
        "difference": (result["candidate_correct"] - result["baseline_correct"]) / result["valid"],
        "group_unit": "scene",
        "groups": len(deltas),
        "group_sizes": sorted(len(group) for group in deltas.values()),
        "group_bootstrap_95": group_interval(deltas),
    }


def verify_candidate_memory(args, protocol, rows, *, training_rows=None):
    """重建每次首轮注入，按原有游标消费已核验的环境回执和形成响应。"""
    contract = protocol["evaluation"]
    selection = candidate.request(args)
    engine = Path(__file__).resolve().parents[1] / "src/best_memory"
    engine_sha = sha256("".join(digest(path) for path in sorted(engine.rglob("*.py"))).encode()).hexdigest()
    if (not selection or selection != contract["config"].get("candidate")
            or fingerprint(contract["config"]) != contract["config_sha256"]
            or protocol.get("feedback_protocol") != FEEDBACK_PROTOCOL
            or protocol["adapter_sha"] != digest(Path(__file__).with_name("agentmemorybench_adapter.py"))
            or protocol["engine_sha"] != engine_sha
            or protocol["embedding"] != digest(args.embedding_dir / "manifest.json")
            or any(row["recall_calls"] for row in rows)):
        raise ValueError("Expected the original configured SDK and recorded formation-only model responses")
    writes = rows if training_rows is None else training_rows
    model = TrajectoryModel(candidate.MeasuredModel(None, contract["config"]["model"]),
                            [item for row in writes for item in row["formation_outputs"]])
    config = {"profile": candidate.CONFIGURED, "embedding_dir": args.embedding_dir, "budget": protocol["budget"],
              "limit": protocol["limit"], "candidate": (args, selection), "curator_model": model}
    with closing(AgentMemoryBenchMemory(config)) as memory:
        if fingerprint(memory.candidate_assembly) != fingerprint(protocol["candidate_assembly"]):
            raise ValueError("ALFWorld replay candidate assembly differs")

        def restore(row):
            arm = row["arms"]["best_memory"]
            before = model.formation.cursor
            reward = arm["environment_reward"]
            receipts = executed_tool_calls(arm) if memory.execution is not None and reward is not None else {}
            runs = memory.update_memory(protocol["bench"], arm["history"], {},
                                        observed_reward=reward, executed_calls=receipts)
            if (runs != row["processor_runs"] or len(receipts) != row["execution_receipts"]
                    or model.formation.cursor - before != len(row["formation_outputs"])):
                raise ValueError("ALFWorld formation differs from the receipt")

        if training_rows is not None:
            for row in training_rows:
                restore(row)
        for row in rows:
            arm = row["arms"]["best_memory"]
            history = arm["history"]
            first_action = next(i for i, message in enumerate(history) if message["role"] == "assistant")
            if messages_digest(memory.use_memory(protocol["bench"], history[:first_action])) != arm["initial_messages_sha"]:
                raise ValueError("ALFWorld SDK injection differs from the recorded native request")
            usage = memory.take_recall_usage()
            memory.take_timings()
            if any(usage[key] != arm[key] for key in usage):
                raise ValueError("ALFWorld delivered evidence differs from the receipt")
            if training_rows is None:
                restore(row)
            elif row["processor_runs"] or row["formation_calls"]:
                raise ValueError("Frozen ALFWorld holdout submitted memory updates")
        model.formation.finish_replay()
    return {"verified_injections": len(rows), "verified_formation_responses": model.formation.cursor}


def verify_stream_icl_memory(args, protocol, rows, saved_state):
    """用原生轨迹重建对照的首轮注入和最终快照。留出只读取训练快照。"""
    upstream = args.agentbench.resolve()
    frozen = protocol["mode"] == "frozen-holdout"
    sys.path.insert(0, str(upstream))
    with closing(NativeStreamICL(upstream, args.stream_icl_model_dir, saved_state if frozen else None)) as control:
        for row in rows:
            arm = row["arms"]["stream_icl"]
            source = []
            for message in arm["history"]:
                if message["role"] == "assistant":
                    break
                source.append(dict(message))
            delivered = control.memory.use_memory(protocol["bench"], source)
            if messages_digest(delivered) != arm["initial_messages_sha"]:
                raise ValueError("streamICL injection differs from the recorded native request")
            if not frozen:
                control.update(protocol["bench"], arm)
        if control.snapshot() != saved_state:
            raise ValueError("streamICL final trajectory snapshot differs from the receipt")
    return {"verified_injections": len(rows)}


def load_verified_prefix(receipt_path, audit_path, state):
    """只能复用同一开发轨迹已完整复核的前缀，新局仍从原生环境独立复核。"""
    raw = receipt_path.read_bytes()
    prefix = read_checkpoint(raw)
    audit_raw = audit_path.read_bytes()
    audit = json.loads(audit_raw)
    old_rows = prefix["rows"]
    count = len(old_rows)
    protocol = state["protocol"]
    if (not 0 < count < len(state["rows"]) or prefix["protocol"] != protocol
            or state["rows"][:count] != old_rows):
        raise ValueError("Prior ALFWorld receipt is not a committed prefix of the same run")
    if (audit["receipt_sha256"] != sha256(raw).hexdigest() or audit["attempted"] != count
            or audit["valid"] != count or audit.get("planned") != len(protocol["panel"])
            or audit.get("screening") != protocol["screening"]["tier"]
            or audit.get("excluded_pending") is not (prefix["pending"] is not None)):
        raise ValueError("Prior ALFWorld audit does not verify the supplied prefix receipt")
    expected = [{"index": row["index"], "arms": {
        name: {"correct": arm["correct"], "steps": arm["steps"],
               "actions": sum(message["role"] == "assistant" for message in arm["history"])}
        for name, arm in row["arms"].items()
    }} for row in old_rows]
    if audit["rows"] != expected:
        raise ValueError("Prior ALFWorld audit rows differ from the committed trajectories")
    return {row["index"]: row["arms"] for row in expected}, {
        "count": count, "receipt_sha256": audit["receipt_sha256"],
        "audit_sha256": sha256(audit_raw).hexdigest(), "replay_sha256": audit["replay_sha256"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("agentbench", "assets-manifest", "worker-python", "worker-root", "receipt", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--training-receipt", type=Path)
    parser.add_argument("--scene-panel", type=Path)
    parser.add_argument("--completed-prefix", action="store_true",
                        help="Replay only committed pairs from a running online development screen")
    parser.add_argument("--reuse-prefix", nargs=2, metavar=("RECEIPT", "AUDIT"), type=Path,
                        help="Reuse an audited earlier snapshot of the same development screen")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--embedding-dir", type=Path, help="Rebuild the configured SDK with these frozen embeddings")
    parser.add_argument("--stream-icl-model-dir", type=Path, help="Rebuild the streamICL control with these assets")
    candidate.arguments(parser)
    args = parser.parse_args()
    if args.reuse_prefix and not args.completed_prefix:
        parser.error("Prefix reuse requires --completed-prefix")
    raw = args.receipt.read_bytes()
    state = read_checkpoint(raw)
    command, scene_indices, training_rows = verify_inputs(args, state)
    rows, protocol = state["rows"], state["protocol"]
    freeze_sha = None
    if guard := candidate.active_freeze():
        freeze_sha, manifest = guard
        evaluation = protocol.get("evaluation") or {}
        if (
            evaluation.get("candidate_freeze_sha256") != freeze_sha
            or evaluation.get("config_sha256") != manifest["evaluation"]["config_sha256"]
            or fingerprint(protocol.get("candidate_assembly")) != manifest["assembly_sha256"]
        ):
            raise ValueError("ALFWorld receipt differs from the frozen Advanced manifest")
    results, reused = load_verified_prefix(*args.reuse_prefix, state) if args.reuse_prefix else ({}, None)
    remaining = rows[len(results):]
    if not 1 <= args.workers <= len(remaining):
        parser.error("Worker count must be positive and no greater than the number of games to replay")
    if args.output.exists():
        parser.error("Expected a new output path")
    sdk_options = args.candidate_preset or args.candidate_factory or args.candidate_config
    if (sdk_options and not args.embedding_dir) or (args.embedding_dir and not candidate.request(args)):
        parser.error("SDK replay requires the original candidate assembly and embedding assets")
    if args.stream_icl_model_dir is not None and (
        stream_icl_protocol(args.agentbench.resolve(), args.stream_icl_model_dir) != protocol.get("baseline_stream_icl")
    ):
        raise ValueError("streamICL replay assets differ from the receipt")

    def replay_partition(offset):
        # 每个进程独占一个官方环境，同局两臂按原顺序执行。跨局没有记忆写入。
        verified = {}
        with closing(OfficialWorker(command)) as worker:
            indices = scene_indices if scene_indices is not None else order_tasks(worker.indices, protocol["seed"], len(rows))
            if screen := protocol.get("screening"):
                from evaluation_tiers import TIERS, sample

                population = order_tasks(worker.indices, protocol["seed"], TIERS["dev-pool"]["alfworld"])
                draw = SimpleNamespace(screen=screen["tier"], rotation=screen["rotation"], split=protocol["split"])
                indices = sample(draw, "alfworld", population, online=True)
                if any(screen[key] != value for key, value in draw.selection.items()):
                    raise ValueError("ALFWorld development prefix differs from the frozen population")
            if scene_indices is not None and not set(scene_indices).issubset(worker.indices):
                raise ValueError("Native ALFWorld worker does not recognize the sealed indices")
            if protocol["panel"] != [{"case": "alfworld", "index": i} for i in indices]:
                raise ValueError("ALFWorld panel differs from native task order")
            for row in remaining[offset::args.workers]:
                index = row["index"]
                verified[index] = {
                    name: replay_arm(worker, index, arm) for name, arm in row["arms"].items()
                }
                print("Verified ALFWorld pair", index, flush=True)
        return verified

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for partition in pool.map(replay_partition, range(args.workers)):
            results.update(partition)
    audit = {
        "receipt_sha256": sha256(raw).hexdigest(), "replay_sha256": digest(Path(__file__)),
        "attempted": len(rows), "valid": len(results), "smoke": protocol["smoke"],
        "rows": [{"index": row["index"], "arms": results[row["index"]]} for row in rows],
        "action_grounding": summarize_action_grounding(rows),
    }
    if "answer_transport_sha" in protocol:
        audit["native_generation"] = answer_generation_report(rows, protocol["parameters"])
    if protocol.get("feedback_protocol") == FEEDBACK_PROTOCOL:
        audit["verified_tool_receipts"] = sum(row["execution_receipts"] for row in rows)
    if assembly := protocol.get("candidate_assembly"):
        audit["candidate_memory_activity"] = summarize_candidate_memory(rows, assembly)
    if freeze_sha is not None:
        audit["candidate_freeze_sha256"] = freeze_sha
    if "screening" in protocol:
        audit["screening"] = protocol["screening"]["tier"]
    if args.completed_prefix:
        audit["planned"] = len(protocol["panel"])
        audit["excluded_pending"] = state["pending"] is not None
        audit["paired"] = paired(audit["rows"], protocol["baseline"], "best_memory")
    if reused is not None:
        audit["reused_prefix"] = reused
    if args.embedding_dir:
        audit["sdk_replay"] = verify_candidate_memory(args, protocol, rows, training_rows=training_rows)
    if args.stream_icl_model_dir and protocol["baseline"] == "stream_icl":
        audit["stream_icl_replay"] = verify_stream_icl_memory(args, protocol, rows, state["baseline_state"])
    if scene_indices is not None:
        audit["scene_panel_sha256"] = protocol["scene_panel_sha256"]
        scenes = alfworld_scenes(args.agentbench / "data/alfworld/train_valid.json")
        audit["paired"] = scene_pair_summary(audit["rows"], protocol["baseline"], scenes)
    with args.output.open("x") as output:
        json.dump(audit, output)


if __name__ == "__main__":
    main()
