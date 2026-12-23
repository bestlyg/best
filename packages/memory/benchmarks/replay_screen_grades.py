"""离线复核已结算的对话与 MemoryAgentBench 开发筛选。只消费原件，不调用模型。"""

import argparse
import asyncio
from collections import Counter
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

from benchmark_order import check_arm_order
from compare_screens import load_run, read_panel
from evaluate import DIALOGUE, MAB, mab_coverage, native, read_manifest
from evaluation_tiers import TIERS
from smoke import digest


def verify(directory, root, key, published_archive=None, *, reference_coverage=False):
    """核对开发池成员、双臂次序、回答与原生判分。未完成的单侧不计作已复核判分。"""
    run, summary_sha = load_run(directory)
    configured = bool(run["runtime"]["evaluation"]["config"].get("candidate"))
    published = run["runtime"].get("published_control")
    if published and (published["kind"] != key or published_archive is None):
        raise ValueError("Replay requires the original archive for the published control")
    if published_archive is not None and published is None:
        raise ValueError("Explicit archive requires a recorded published control")
    cmd, _, arms = native(key, root, configured=configured, published_archive=published_archive,
                          published_control=published["profile"] if published else None,
                          factcon_agentmemory=bool(run["runtime"].get("factcon_agentmemory")))
    doc, stats = read_panel(directory, run, key, arms)
    p, rows = doc["protocol"], doc["rows"]
    if reference_coverage and (key not in MAB or p["primary_metric"] != "substring_exact_match"):
        raise ValueError("Reference coverage requires a native substring-scored MemoryAgentBench panel")
    if key == "search":
        from merge_memoryarena_shards import merge_search
        from official_memoryarena_search import ToolTokenizer, development_population, verify_answer_protocol
        from screen_sampling_audit import verify_draw

        manifest, raw = read_manifest(key, cmd)
        pool = json.loads(raw)["panels"]["dev"]
        verify_draw(p["screening"], key, development_population(pool))
        units = [case for case, _ in p["screening"]["units"]]
        if p["panel"] != digest(manifest) or p["groups"] != units or p["split"] != "dev":
            raise ValueError("Different progressive-search development groups")
        verify_answer_protocol(p)
        upstream = Path(cmd[cmd.index("--upstream") + 1])
        if p["runner_sha256"] != digest(Path(__file__).with_name("official_memoryarena_search.py")):
            raise ValueError("Different progressive-search runner")
        tokenizer = ToolTokenizer(Path(cmd[cmd.index("--tokenizer") + 1]))
        _, metrics, valid = merge_search([doc], {g["native_id"]: g for g in pool}, units, upstream, tokenizer)
        if valid != stats["valid"] or metrics != stats["native_metrics"]:
            raise ValueError("Different progressive-search native metrics")
        return {"formal": False, "tier": run["tier"], "panel": key, "summary_sha256": summary_sha,
                "receipt_sha256": stats["receipt_sha256"], "units_sha256": stats["units_sha256"],
                "auditor_sha256": digest(Path(__file__)), "attempted": len(rows), "valid": valid,
                "verified_paired_steps": stats["paired_steps"], "metrics": metrics}
    options = {flag: Path(cmd[cmd.index(flag) + 1]) for flag in (
        "--panels", "--dataset", "--upstream" if key in MAB else "--omni")}
    path = options["--panels"]
    frozen = json.loads(path.read_bytes())["panels"]["dev"]
    units = p["screening"]["units"]
    selected = set(map(tuple, units))
    if (p["split"] != "dev" or p["questions"] != TIERS[run["tier"]][key] or p["questions"] != len(rows)
            or p["panel_sha" if key in MAB else "panel"] != digest(path)
            or [unit for unit in frozen if tuple(unit) in selected] != units
            or p["arms" if key in MAB else "profiles"] != list(arms)):
        raise ValueError("Expected the complete development selection from the frozen pool")
    seed = p["arm_order_seed" if key in MAB else "seed"]
    check_arm_order(p["arm_order"], rows, units, seed, list(arms))
    if key in DIALOGUE:
        import replay_omni_contexts as replay

        archive = Path(cmd[cmd.index("--published-archive") + 1]) if "--published-archive" in cmd else None
        if p["kind"] != key:
            raise ValueError("Different dialogue protocol")
        counts = asyncio.run(replay.replay_rows(doc, path, options["--dataset"], options["--omni"], archive,
                                                local_receipt=directory / f"{key}.json"))
        if counts["valid"] != stats["valid"]:
            raise ValueError("Different paired denominator")
    else:
        import merge_memoryagentbench_shards as replay

        if (p["runner_sha"] != digest(Path(__file__).with_name("official_memoryagentbench.py"))
                or p["omni_adapter_sha"] != digest(Path(__file__).with_name("omni_dialogue.py"))
                or p["smoke"] or p["shard_count"] != 1 or p["shard_index"] != 0):
            raise ValueError("Expected a matching unsharded development runner")
        config = Path(cmd[cmd.index("--config") + 1])
        sdk = p["evaluation"]["config"].get("candidate") or {}
        local_receipt = directory / f"{key}.json" if sdk.get("storage") == "local-per-history-v1" else None
        presence = {name: Counter() for name in arms} if reference_coverage else None
        grades = replay.regrade(p, rows, options["--upstream"], config, options["--dataset"],
                               local_receipt=local_receipt, presence=presence)
        counts = {"verified_grades": grades}
        if presence is not None:
            counts["reference_presence"] = presence
        if local_receipt is not None:
            counts["verified_archived_candidate_answers"] = sum("error" not in row["arms"][arms[1]] for row in rows)
        if "baseline_auxiliary_receipts" in stats:
            from factcon_agentmemory import receipt_summary

            baseline_receipts = receipt_summary(directory, doc)
            if baseline_receipts != stats["baseline_auxiliary_receipts"]:
                raise ValueError("Native agentmemory receipt totals differ from the archived summary")
            counts["baseline_auxiliary_receipts"] = baseline_receipts
            counts["verified_archived_baseline_answers"] = sum("error" not in row["arms"][arms[0]] for row in rows)
    if counts["verified_grades"] != sum("error" not in arm for row in rows for arm in row["arms"].values()):
        raise ValueError("Incomplete official grading replay")
    return {"formal": False, "tier": run["tier"], "panel": key, "summary_sha256": summary_sha,
            "receipt_sha256": stats["receipt_sha256"], "units_sha256": stats["units_sha256"],
            "auditor_sha256": digest(Path(__file__)), "replay_sha256": digest(Path(replay.__file__)),
            "attempted": stats["attempted"], "valid": stats["valid"], **counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--panel", choices=(*DIALOGUE, *MAB, "search"), required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--published-archive", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--evidence-only", action="store_true")
    modes.add_argument("--reference-coverage", action="store_true",
                       help="Audit reference literals in the actual delivered evidence after native grading")
    args = parser.parse_args()
    with redirect_stdout(sys.stderr):
        if args.evidence_only:
            if args.panel not in MAB:
                parser.error("Expected a MemoryAgentBench evidence panel")
            path = args.run_dir / f"{args.panel}.json"
            result = mab_coverage(path, args.panel, native(args.panel, args.root)[0])
        else:
            result = verify(args.run_dir, args.root, args.panel, args.published_archive,
                            reference_coverage=args.reference_coverage)
    if args.output:
        with args.output.open("x") as stream:
            json.dump(result, stream, allow_nan=False)
    else:
        print(json.dumps(result, indent=2))
