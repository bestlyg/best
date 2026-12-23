"""在原提交独立执行已冻结的对话开发候选。无需借用不完整的对照，也不发布对照索引。"""

import argparse
import asyncio
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
from time import monotonic

from compare_screens import load_run
from development_passages import PassageCache
from evaluate import DIALOGUE, coverage, native, verify_runtime
from evaluation_tiers import calls_for, valid_arm
import omni_dialogue as runner
from product_baseline import BUDGET, LIMIT, MODEL, PAIRED_EVIDENCE, PRODUCT, development, evaluation
from product_report import recall_timings
from replay_omni_contexts import replay_rows
from smoke import digest


def frozen_inputs(root, directory, panel):
    """从完整结算的离线批次中取一个对话面板，逐项核实原文、运行时和 SDK 变量。"""
    cmd = native(panel, root)[0]
    files = {flag: Path(cmd[cmd.index("--" + flag) + 1]) for flag in ("dataset", "panels", "omni", "embedding-dir")}
    summary, _ = load_run(directory, evidence_only=True)
    if panel not in DIALOGUE or panel not in summary["panels"]:
        raise ValueError("Expected a dialogue panel from the completed offline batch")
    path = directory / f"{panel}.json"
    stats = coverage(path, files["dataset"], files["panels"])
    raw = path.read_bytes()
    doc = json.loads(raw)
    p = doc["protocol"]
    s = p["screening"]
    plugin = PAIRED_EVIDENCE[p["evaluation"]["config"]["profile"]]
    baseline = evaluation(PRODUCT, MODEL, files["embedding-dir"], BUDGET, LIMIT)
    verify_runtime(panel, p, summary["runtime"])
    if (stats["panel"] != panel
            or stats != {k: v for k, v in summary["results"][panel].items() if k != "elapsed_seconds"}
            or stats["receipt_sha256"] != sha256(raw).hexdigest() or p["split"] != "dev"
            or (s["tier"], s["rotation"], s["initial_state"]) != (summary["tier"], summary["rotation"], "empty")
            or p["evaluation"] != development(baseline, session_order=False, evidence_plugin=plugin)
            or summary["commit"] != baseline["commit"] or p["engine_commit"] != baseline["commit"]
            or p["runner_sha256"] != digest(Path(runner.__file__)) or p["environment"]["host"] != platform.node()
            or p["omni_commit"] != runner.OMNI_REVISION or p["concurrency"] != 1
            or any(p[k] for k in ("planning", "passage_selection", "query_expansion", "everos"))
            or (p["answer_thinking"], p["answer_max_tokens"], p["judge_thinking"], p["judge_max_tokens"])
            != (True, 8192, False, 512)):
        raise ValueError("Different development SDK, offline selection or dialogue protocol")
    return doc, files, plugin, stats["receipt_sha256"]


def candidate_protocol(offline, endpoint, source_sha):
    """保留原题序、历史和评分协议。单侧请求没有可复用的竞品对照。"""
    p = deepcopy(offline["protocol"])
    p["base_url"] = endpoint
    s = p["screening"]
    del s["control_sha256"]
    s.update(evidence_only=False, candidate_only=True, offline_receipt_sha256=source_sha)
    return p


async def audit(path, offline, files, protocol):
    """按原顺序逐题核对版本选材和上下文，再由 OmniMemEval 重放实际问答与裁判。"""
    doc = json.loads(path.read_bytes())
    if doc["protocol"] != protocol:
        raise ValueError("Unexpected independent candidate protocol")
    failed = calls = 0
    for a, b in zip(offline["rows"], doc["rows"], strict=True):
        if (any(a[k] != b[k] for k in ("case", "index", "arm_order")) or b.get("previous_attempts")
                or any(a["arms"][PRODUCT][k] != b["arms"][PRODUCT][k] for k in (
                    "selection_sha256", "context_sha256", "evidence", "evidence_ranges"))):
            raise ValueError("Online SDK delivery differs from its frozen offline selection")
        arm = b["arms"][PRODUCT]
        failed += int(not valid_arm(arm))
        calls += calls_for(arm)
    proof = await replay_rows(doc, files["panels"], files["dataset"], files["omni"], None)
    if proof["verified_contexts"] != len(doc["rows"]) or proof["verified_grades"] + failed != len(doc["rows"]):
        raise ValueError("Incomplete independent dialogue replay")
    return {**proof, "receipt_sha256": digest(path), "failed": failed, "answer_judge_calls": calls,
            "recall_ms": recall_timings(protocol["kind"], doc, PRODUCT, candidate=True)}


async def answer(root, directory, panel, output):
    start = monotonic()
    offline, files, plugin, source_sha = frozen_inputs(root, directory, panel)
    endpoint = os.environ["MODEL_ENDPOINT"]
    p = candidate_protocol(offline, endpoint, source_sha)
    cache = PassageCache(root / "receipts/development-passages")
    if cache.namespace != p["screening"]["passage_cache"]:
        raise ValueError("Expected original development passage environment")
    output.mkdir(mode=0o700, exist_ok=False)
    path = output / f"{panel}.json"
    args = argparse.Namespace(kind=panel, model=MODEL, budget=BUDGET, limit=LIMIT, base_url=endpoint,
                              embedding_dir=files["embedding-dir"], omni=files["omni"], output=path,
                              screen=p["screening"]["tier"], seed=p["seed"], concurrency=p["concurrency"],
                              evidence_only=False, evidence_plugin=plugin, session_order=False, passage_cache=cache,
                              baseline=None, control={})
    data = list(runner.cases(panel, json.loads(files["dataset"].read_bytes())))
    await runner.run(args, data, p["screening"]["units"], p)
    cache.finish(path)
    elapsed = monotonic() - start
    proof = await audit(path, offline, files, p)
    result = {"formal": False, "candidate_only": True, "elapsed_seconds": elapsed, "audit": proof,
              "offline_receipt_sha256": source_sha, "driver_sha256": digest(Path(__file__)),
              "commit": p["engine_commit"], "config_sha256": p["evaluation"]["config_sha256"]}
    (output / "candidate.json").write_text(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=DIALOGUE)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--offline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    asyncio.run(answer(args.root, args.offline, args.panel, args.output))
