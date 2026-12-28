"""只判定当前配置在冻结同题主对照下的项目成绩，不修改原生评分或公开榜单资格。"""

import json
from hashlib import sha256
from math import isfinite

from auxiliary_models import DEFAULT_PATH, AuxiliaryModels
from product_baseline import MODEL

MEMOS = "memos-oss"

# 运行前随评估代码冻结。补充基线、单组件消融和发布方上下文不能自动取代主对照。
PRIMARY_CONTROLS = {
    "persona": MEMOS,
    "locomo": MEMOS,
    "alfworld": "skill_nudge_stream_icl",
    "db": "skill_nudge_stream_icl",
    "os": "skill_nudge_stream_icl",
    "factcon-sh32k": "agentmemory",
    "factcon-sh262k": "agentmemory",
    "factcon-mh262k": "agentmemory",
    "travel": "hy-memory",
}


def shared_environment(host, model):
    """核对执行主机及生成模型。辅助服务由各入口按原始清单或配置摘要单独核验。"""
    return host == "T440-24" and model == MODEL


def persona_environment(protocol):
    """核对已验证画像回执的主机、模型和冻结服务配置。"""
    return (shared_environment(protocol.get("environment", {}).get("host"), protocol.get("model"))
            and protocol.get("auxiliary", {}).get("config_sha256") == sha256(DEFAULT_PATH.read_bytes()).hexdigest())


def verdict(panel, opponent, metric, valid, control, candidate, *, matched):
    """同一有效分母上的原始分数严格领先即达标，平局和无成绩分别报告。"""
    if not valid:
        return "无共同有效样本，暂不判定。"
    if not opponent or PRIMARY_CONTROLS.get(panel) != opponent:
        return "本轮没有指定主对照，最强对照待验证。"
    if not matched:
        return "同环境主对照核验未满足，暂不判定。"
    if not all(isfinite(value) for value in (control, candidate)):
        raise ValueError("Non-finite paired score")
    if candidate > control:
        status = "本轮 SOTA（项目口径）"
    elif candidate == control:
        status = "持平，未超过主对照"
    else:
        status = "落后主对照"
    return f"{metric} · {status} · 仅限该配置与 {opponent} 的 {valid} 个共同有效样本"


def panel_verdicts(directory, panel, stats, arms, protocol, runtime):
    """复用入口已核验的协议与收件。只有原生对照进入比较，专项干预单独报告。"""
    if not stats.get("arms") or stats.get("native_audit_pending"):
        return []
    left, right = arms
    primary = PRIMARY_CONTROLS.get(panel)
    if protocol.get("published_replay") or primary != left:
        return [f"本轮未运行项目主对照 {primary}，暂不判定。"] if primary else ["项目主对照待补齐，暂不判定。"]
    if protocol.get("agent_final_response") or protocol.get("validation_probe"):
        return ["专项诊断，暂不判定。"]
    if not stats["valid"]:
        return []
    if not stats.get("auxiliary_receipts") or not protocol.get("auxiliary_manifest"):
        return ["缺少共享辅助模型收件，暂不判定。"]
    raw = (directory / "auxiliary/manifest.json").read_bytes()
    if sha256(raw).hexdigest() != protocol["auxiliary_manifest"]:
        raise ValueError("Shared model manifest changed after verification")
    spec = AuxiliaryModels(**json.loads(raw)["configuration"])
    matched = (shared_environment(runtime["host"], runtime["evaluation"]["config"]["model"])
               and spec == AuxiliaryModels.load(DEFAULT_PATH)
               and stats["auxiliary_receipts"]["embedding"]["verified"]
               and all(not role["requests"] or role["verified"] for role in stats["auxiliary_receipts"].values()))
    if panel == "travel":
        external = stats.get("external_comparison")
        matched = (matched and external is not None and external["name"] == left
                   and not external["recall_errors"] and external["verified_generation"] > 0
                   and all(stats["native_generation"][name]["verified"] > 0 for name in arms))
        # 每项独立比较，SPS 领先不能推断行程通过率或整组成功率领先。
        metrics = stats["native_metrics"]
        return [verdict(panel, left, key.upper(), stats["valid"], metrics[left][key], metrics[right][key],
                        matched=matched) for key in ("sps", "ps", "sr")]
    matched = matched and bool(stats.get("baseline_auxiliary_receipts"))
    metric = protocol.get("primary_metric", "ASR" if panel == "alfworld" else "原生主指标")
    return [verdict(panel, left, metric, stats["valid"], stats["arms"][left]["score"],
                    stats["arms"][right]["score"], matched=matched)]
