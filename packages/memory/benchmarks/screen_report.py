"""一次复核已结算的开发评估，逐面板输出配对结果和成本，不合并异构指标。"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import fmean

from compare_screens import load_run, read_panel, replay_native
from evaluate import MAB, native
from evaluation_tiers import TIERS, valid_arm
from official_memoryagentbench import CONTINUOUS_METRICS
from product_baseline import PAIR_EVENTS, PAIRED_EVIDENCE, SESSION_ORDER, frozen_settings
from product_report import group_interval, recall_timings, travel_clusters
from smoke import digest


def paired_metrics(panel, doc, arms, root):
    """仅在两侧均有效时作差。在线前缀的各题共享历史，只能算一条序列。"""
    protocol = doc["protocol"]
    online = protocol["screening"]["method"] == "continuous-prefix"
    origins = travel_clusters(root, protocol) if panel == "travel" else {}
    metric = protocol.get("primary_metric", "traveler_pass_rate" if panel == "travel" else "accuracy")
    field = "score" if metric in CONTINUOUS_METRICS else "correct"
    deltas = defaultdict(list)
    for row in doc["rows"]:
        if not all(valid_arm(row["arms"][name]) for name in arms):
            continue
        group = "sequence" if online else row["case"]
        if panel in MAB:
            group = group.split(":", 1)[0]
        elif panel == "travel":
            group = origins[group]
        base, candidate = (row["arms"][name][field] for name in arms)
        deltas[group].append(candidate - base)
    changes = [v for group in deltas.values() for v in group]
    return {"metric": metric, "groups": len(deltas), "group_bootstrap_95": group_interval(deltas),
            "difference": fmean(changes) if changes else None,
            "wins": sum(v > 0 for v in changes), "losses": sum(v < 0 for v in changes),
            "ties": changes.count(0)}


def report(directory, root):
    """绑定本轮回执和独立复核。允许单项开发复测，但明确标出未执行的面板。"""
    run, summary_sha = load_run(directory)
    config = run["runtime"]["evaluation"]["config"]
    profile = config["profile"]
    if config != frozen_settings(session_order=profile == SESSION_ORDER, pairs=profile == PAIR_EVENTS,
                                 evidence_plugin=PAIRED_EVIDENCE.get(profile)):
        raise ValueError("Unknown development configuration")
    panels = {}
    missing = sorted(set(TIERS[run["tier"]]) - set(run["panels"]))
    for panel in run["panels"]:
        arms = native(panel, root)[2]
        doc, stats = read_panel(directory, run, panel, arms)
        audit = replay_native(panel, directory, root)
        if (audit["summary_sha256"] != summary_sha or audit["receipt_sha256"] != stats["receipt_sha256"]
                or audit["valid"] != stats["valid"]):
            raise ValueError("Replay does not match the submitted development run")
        online = doc["protocol"]["screening"]["method"] == "continuous-prefix"
        if online:
            if audit["injections"] != stats["attempted"]:
                raise ValueError("Incomplete trajectory replay")
        elif audit["verified_grades"] < 2 * stats["valid"]:
            raise ValueError("Incomplete paired grading replay")
        metrics = paired_metrics(panel, doc, arms, root)
        if sum(metrics[k] for k in ("wins", "losses", "ties")) != stats["valid"]:
            raise ValueError("Different paired denominator")
        panels[panel] = {**stats, **metrics, "baseline": arms[0], "candidate": arms[1],
                         "elapsed_seconds": run["results"][panel]["elapsed_seconds"],
                         "recall_ms": recall_timings(panel, doc, arms[1], candidate=True), "audit": audit}
    return {"formal": False, "tier": run["tier"], "rotation": run["rotation"], "commit": run["commit"],
            "summary_sha256": summary_sha, "reporter_sha256": digest(Path(__file__)),
            "config_sha256": run["runtime"]["evaluation"]["config_sha256"], "model": config["model"],
            "jobs": run["jobs"], "elapsed_seconds": run["elapsed_seconds"], "missing_panels": missing,
            "workload": {k: sum(p[k] for p in panels.values()) for k in ("attempted", "valid", "failed", "reused")},
            "panels": panels}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = report(args.run_dir, args.root)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
    print(json.dumps(result["workload"]))
