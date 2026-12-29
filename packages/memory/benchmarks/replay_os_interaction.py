"""在原生隔离环境重放已归档的 Shell 开发任务，核对工具观察与终局判分。"""

import argparse
import asyncio
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
import logging
from pathlib import Path
import sys
from types import SimpleNamespace

from auxiliary_models import auxiliary_receipt_summary
from benchmark_online import messages_digest
from evaluation_tiers import sample
from native_stream_icl import stream_icl_protocol
from official_os_interaction import IMAGES, TASK_NAME, ShellToolSession, close_controller, load_tasks, offline_controller
from prepare_agentbench_os_panel import freeze_panel
from smoke import digest


# The preceding standalone replayer checked the same native transitions and rewards.
ORIGINAL_REPLAY_SHA = "8d0773a667d7a38d1ea95c8a581e33f6ae29a648a563fcb7e807cde226edb880"


class ReplayShellSession(ShellToolSession):
    """只重放本轮保存的助手动作，用户、工具结果和判分由环境重新给出。"""

    def __init__(self, recorded):
        super().__init__(None, None, None, None, TASK_NAME)
        self.recorded = recorded
        self.actions = 0
        self.checked = 0
        self.changed_observations = []

    def compare_prefix(self):
        """严格检查消息边界，单独记录动态工具正文以区分精确重放和重新判分。"""
        end = len(self.history)
        if end > len(self.recorded):
            raise ValueError("Shell replay produced extra messages")
        for offset in range(self.checked, end):
            actual = self.history[offset]
            prior = self.recorded[offset]
            if actual == prior:
                continue
            if (actual["role"] != "tool" or prior["role"] != "tool"
                    or {k: v for k, v in actual.items() if k != "content"}
                    != {k: v for k, v in prior.items() if k != "content"}):
                raise ValueError("Shell replay changed a non-observation message or tool message boundary")
            self.changed_observations.append({"offset": offset, "recorded_sha256": messages_digest([prior]),
                                              "replayed_sha256": messages_digest([actual])})
        self.checked = end

    async def action(self, *injection):
        self.inject(list(injection))
        self.compare_prefix()
        offset = len(self.history)
        if offset >= len(self.recorded):
            raise ValueError("Shell replay requested an unrecorded action")
        action = self.recorded[offset]
        if action["role"] != "assistant":
            raise ValueError("Missing saved Shell action")
        self.inject(action)
        self.actions += 1
        return SimpleNamespace(messages=[action])


def verify_sequence(selected, rows, *, completed_prefix):
    """Check the exact recorded prefix without changing the frozen task draw."""
    expected = selected[:len(rows)] if completed_prefix else selected
    if (completed_prefix and not rows) or [row["index"] for row in rows] != expected:
        raise ValueError("Shell receipt differs from its frozen development sequence")


def load_verified_prefix(receipt_path, audit_path, receipt):
    """Reuse an unchanged prefix with a matching independent replay receipt."""
    raw_prefix = receipt_path.read_bytes()
    prefix = json.loads(raw_prefix)
    audit = json.loads(audit_path.read_bytes())
    protocol = receipt["protocol"]
    prior_rows = prefix["rows"]
    attempted = len(prior_rows)
    if (prefix["protocol"] != protocol or not 0 < attempted < len(receipt["rows"])
            or prior_rows != receipt["rows"][:attempted]):
        raise ValueError("Prior OS receipt is not a prefix of the same frozen run")
    verify_sequence(protocol["panel"], prior_rows, completed_prefix=True)
    if (audit.get("receipt_sha256") != sha256(raw_prefix).hexdigest()
            or audit.get("replay_sha256") not in (ORIGINAL_REPLAY_SHA, digest(Path(__file__)))
            or audit.get("completed_prefix") is not True or audit.get("attempted") != attempted
            or audit.get("planned") != len(protocol["panel"])):
        raise ValueError("Prior OS audit does not verify the supplied prefix")

    counts = Counter(verified_arms=0, exact_trace_arms=0, actions=0, ungraded=0, valid=0)
    graded = set()
    for row in prior_rows:
        for name, arm in row["arms"].items():
            if type(arm["correct"]) is bool:
                graded.add((row["index"], name))
                counts["verified_arms"] += 1
                counts["actions"] += sum(message["role"] == "assistant" for message in row["traces"][name])
            else:
                counts["ungraded"] += 1
        if all(type(arm["correct"]) is bool for arm in row["arms"].values()):
            counts["valid"] += 1
            counts.update({name: int(arm["correct"]) for name, arm in row["arms"].items()})
    changed = audit["changed_arms"]
    changed_keys = {(arm["index"], arm["arm"]) for arm in changed}
    if len(changed_keys) != len(changed) or not changed_keys <= graded:
        raise ValueError("Prior OS audit has unexpected changed observations")
    counts["exact_trace_arms"] = counts["verified_arms"] - len(changed)
    if any(audit.get(key) != value for key, value in counts.items()):
        raise ValueError("Prior OS audit totals differ from the recorded prefix")
    provenance = {
        "attempted": attempted, "receipt_sha256": audit["receipt_sha256"],
        "audit_sha256": digest(audit_path), "verified_arms": counts["verified_arms"], "actions": counts["actions"],
    }
    return counts, changed, provenance


def verify(args, receipt):
    """复核固定开发题序和当前实际加载的原生环境。"""
    p = receipt["protocol"]
    rows = receipt["rows"]
    upstream = args.agentbench.resolve()
    panel = freeze_panel(upstream, args.panel, json.loads(args.panel.read_bytes())["seed"])
    screen = p["screening"]
    draw = SimpleNamespace(screen=screen["tier"], rotation=screen["rotation"])
    if (p["split"] != "dev" or screen["formal"] or p["images"] != IMAGES
            or p["upstream"] != panel["upstream"] or p["panel_sha"] != digest(args.panel)
            or p["panel"] != sample(draw, "os", panel["dev"], online=True)
            or any(screen[key] != value for key, value in draw.selection.items())):
        raise ValueError("Shell receipt differs from its frozen development sequence")
    completed_prefix = getattr(args, "completed_prefix", False)
    verify_sequence(p["panel"], rows, completed_prefix=completed_prefix)
    counts = Counter(verified_arms=0, exact_trace_arms=0, actions=0, ungraded=0, valid=0)
    changed_arms = []
    prior = None
    if prefix := getattr(args, "reuse_prefix", None):
        counts, changed_arms, prior = load_verified_prefix(*prefix, receipt)
    start = prior["attempted"] if prior else 0
    runner = Path(sys.modules["official_os_interaction"].__file__)
    if (digest(runner) != p["harness_sha"]
            or any(digest(runner.with_name(name)) != expected for name, expected in p["adapters"].items())):
        raise ValueError("Shell runner differs from the receipt")
    spec, calls = auxiliary_receipt_summary(args.auxiliary_manifest, receipt, "best_memory")
    if stream_icl_protocol(upstream, args.auxiliary_manifest.parent,
                           shared_manifest=args.auxiliary_manifest) != p["baseline_stream_icl"]:
        raise ValueError("Shell streamICL runtime differs from the receipt")
    baseline = p["baseline"]
    baseline_calls = [call for row in rows for call in (
        *row["arms"][baseline]["auxiliary_audit"], *row["baseline_formation_auxiliary_audit"],
    )]
    if spec.verified_roles(baseline_calls) - {"embedding"}:
        raise ValueError("Shell streamICL used an unexpected auxiliary role")
    calls["baseline_embedding"] = {"requests": len(baseline_calls), "verified": bool(baseline_calls)}
    sys.path.insert(0, str(upstream))
    import yaml
    from agentrl.worker.environment import docker as docker_runtime
    from src.server.tasks.os_interaction import task as official

    config = upstream / "configs/tasks/os.yaml"
    sources = (config, Path(official.__file__), Path(official.__file__).with_name("environment.py"))
    if ({path.name: digest(path) for path in sources} != p["official_sha"]
            or digest(Path(docker_runtime.__file__)) != p["agentrl_docker_sha"]
            or {name: version(name) for name in ("aiodocker", "aiohttp")} != p["docker_dependencies"]):
        raise ValueError("Shell upstream scorer or container runtime differs")
    options = yaml.safe_load(config.read_bytes())["default"]["parameters"]
    controller = offline_controller(official.OSEnvironmentDelegation)
    task, indices = load_tasks(official, controller, upstream, options, panel["files"])
    from agentrl.worker.typings import SampleStatus

    logging.disable(logging.CRITICAL)
    with asyncio.Runner() as runtime:
        try:
            for row in rows[start:]:
                graded = True
                for name, arm in row["arms"].items():
                    if type(arm["correct"]) is not bool:
                        counts["ungraded"] += 1
                        graded = False
                        continue
                    session = ReplayShellSession(row["traces"][name])
                    result = runtime.run(task.start_sample(indices[row["index"]], session))
                    score = (False if result.status == SampleStatus.TASK_LIMIT_REACHED else
                             result.result["result"] if result.status == SampleStatus.COMPLETED else None)
                    session.compare_prefix()
                    if (score is not arm["correct"] or result.status.value != arm["status"]
                            or session.environment_reward != arm["environment_reward"]
                            or len(session.history) != len(session.recorded)):
                        raise ValueError(f"Shell replay result differs for {row['index']} / {name}")
                    counts["verified_arms"] += 1
                    counts["actions"] += session.actions
                    if session.changed_observations:
                        changed_arms.append({"index": row["index"], "arm": name,
                                             "changed_observations": session.changed_observations})
                    else:
                        counts["exact_trace_arms"] += 1
                if graded:
                    counts["valid"] += 1
                    for name, arm in row["arms"].items():
                        counts[name] += int(arm["correct"])
        finally:
            runtime.run(close_controller(controller))
    report = {**counts, "attempted": len(rows), "auxiliary_receipts": calls, "changed_arms": changed_arms}
    if prior:
        report.update(reused_prefix=prior, replayed_arms=counts["verified_arms"] - prior["verified_arms"],
                      replayed_actions=counts["actions"] - prior["actions"])
    if completed_prefix:
        pairs = [(row["arms"]["best_memory"]["correct"], row["arms"][baseline]["correct"]) for row in rows]
        valid = [(candidate, control) for candidate, control in pairs if type(candidate) is type(control) is bool]
        report.update(planned=len(p["panel"]), completed_prefix=True,
                      wins=sum(candidate and not control for candidate, control in valid),
                      ties=sum(candidate == control for candidate, control in valid),
                      losses=sum(control and not candidate for candidate, control in valid))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("agentbench", "panel", "receipt", "auxiliary-manifest", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--completed-prefix", action="store_true",
                        help="Replay the nonempty recorded prefix of the frozen development panel")
    parser.add_argument("--reuse-prefix", type=Path, nargs=2, metavar=("RECEIPT", "AUDIT"),
                        help="Reuse a previously audited unchanged prefix of the same development run")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Expected a new report path")
    raw = args.receipt.read_bytes()
    result = verify(args, json.loads(raw))
    result["receipt_sha256"] = sha256(raw).hexdigest()
    result["replay_sha256"] = digest(Path(__file__))
    with args.output.open("x") as out:
        print(json.dumps(result, indent=2), file=out)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
