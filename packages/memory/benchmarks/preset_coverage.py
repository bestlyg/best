"""只读汇总同一冻结预设的开发池样本覆盖，不读取题目、不汇总跨任务分数。"""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from auxiliary_models import DEFAULT_PATH, AuxiliaryModels
from configured_candidate import load_freeze
from evaluation_tiers import MAB, TIERS
from project_sota import PRIMARY_CONTROLS, shared_environment

SUITES = {
    "OmniMemEval": ("persona", "locomo", "longmemeval-s"),
    "AgentMemoryBench": ("alfworld", "db", "os"),
    "MemoryAgentBench": tuple(MAB),
    "MemoryArena": ("travel", "shopping", "search", "math"),
}


def panel_coverage(directory, panel, digest, frozen):
    """同一面板仅接收一份完整开发池汇总，重跑或前缀不能叠加补数。"""
    summary = directory / "summary.json"
    if not summary.is_file():
        if panel == "persona" and (directory / "paired.json").is_file():
            native = json.loads((directory / "paired.json").read_bytes())["summary"]
            return f"MemOS 已处理 {native['attempted']}/{native['planned']}，单独复核", False
        return "无统一入口汇总", False
    run = json.loads(summary.read_bytes())
    if (run["tier"] != "dev-pool" or run["phase"] != "development" or run["formal"]
            or run["evidence_only"] or run["panels"] != [panel]):
        return "非单项完整开发池", False
    runtime = run["runtime"]
    expected = dict(frozen["evaluation"], track="development", candidate_freeze_sha256=digest)
    config = expected["config"]
    if (run["commit"] != expected["commit"] or runtime["evaluation"] != expected
            or runtime["endpoint_sha256"] != frozen["endpoint_sha256"]
            or not shared_environment(runtime["host"], config["model"])
            or runtime.get("development_mode") in ("fast", "compare") or runtime.get("development_prefix")):
        return "版本、环境或批次不一致", False
    status_file = directory / "status.json"
    if not status_file.is_file():
        return "待确认执行状态", False
    status = json.loads(status_file.read_bytes())["state"]
    if run["failures"] or status == "failed":
        return "执行失败", False
    if status not in ("complete", "partial"):
        return "运行中", False
    stats = run["results"][panel]
    if stats.get("native_answer_archive") or not stats.get("arms"):
        return "仅归档，待原生配对", False
    if stats.get("native_audit_pending") or stats.get("evaluation_scope") or stats.get("reused"):
        return "待复核或专项验证", False
    manifest = (directory / "auxiliary/manifest.json").read_bytes()
    if (stats.get("candidate_assembly_sha256") != frozen["assembly_sha256"]
            or sha256(manifest).hexdigest() != config["host_embedding_sha256"]
            or AuxiliaryModels(**json.loads(manifest)["configuration"]) != AuxiliaryModels.load(DEFAULT_PATH)):
        return "装配或辅助模型未核准", False
    valid, attempted = stats["valid"], stats["attempted"]
    if (not 0 <= valid <= attempted or stats["failed"] != attempted - valid
            or (panel != "travel" and attempted != TIERS["dev-pool"].get(panel))):
        return "样本分母待核对", False
    # Travel 的 20 组对应多个行程任务。统一按原生复核的双方有效任务计数。
    gap = max(0, TIERS["full"]["minimum_valid"] - valid)
    opponent = PRIMARY_CONTROLS.get(panel)
    control = opponent if opponent in stats["arms"] else "基础线，主对照待补"
    return f"{valid}/{attempted} 有效，缺 {gap} 对 · {control}", not gap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="含 frozen.json 和各面板子目录的开发批次")
    parser.add_argument("--retry", type=Path, help="同配置整批重跑目录，仅接受原批次执行失败的面板")
    args = parser.parse_args()
    root = args.root
    digest, frozen = load_freeze(root / "frozen.json", None)
    preset = frozen["evaluation"]["config"]["candidate"]
    if preset["preset"] != "qwen38-27b" or not preset["preset_version"]:
        parser.error("Expected a versioned qwen38-27b preset")
    print(f"{preset['preset']}@{preset['preset_version']} · {frozen['evaluation']['commit'][:12]} · {digest[:12]}")
    covered = 0
    for suite, panels in SUITES.items():
        ready = False
        for panel in panels:
            directory = root / panel
            retry = args.retry and (args.retry / panel / "summary.json").is_file()
            if retry:
                status = json.loads((directory / "status.json").read_bytes())
                original = json.loads((directory / "summary.json").read_bytes())
                repeated = json.loads((args.retry / panel / "summary.json").read_bytes())
                if (status["state"] != "failed" or not original["failures"].get(panel)
                        or original["runtime"]["evaluation"] != repeated["runtime"]["evaluation"]
                        or any(original[k] != repeated[k] for k in ("panels", "tier", "rotation", "phase"))):
                    parser.error(f"Retry requires a failed panel and an identical development batch: {panel}")
                directory = args.retry / panel
            label, enough = panel_coverage(directory, panel, digest, frozen)
            if retry:
                label = f"首跑失败，重跑{label}"
            ready |= enough
            print(f"{suite:<18} {panel:<20} {label}")
        covered += ready
    print(f"至少一项满 {TIERS['full']['minimum_valid']} 对的框架 {covered}/{len(SUITES)}。"
          "仅统计开发样本量。各项主对照、独立历史和正式成绩另行核验。")


if __name__ == "__main__":
    main()
