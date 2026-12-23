"""只读统一产品基线的实际交付，量化同会话复序能影响的范围。不给 SDK 传入评估标签。"""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import pairwise
import json
from math import fsum
from pathlib import Path

from evaluate import MAB, native
from evaluation_tiers import valid_arm
from omni_dialogue import cases
from product_report import report
from replay_omni_contexts import from_history

DIALOGUES = {"locomo": "locomo", "longmemeval-s-lexical": "longmemeval-s"}


def session_shape(positions):
    """只比较相同会话的来源先后，不以跨会话穿插判断倒序。"""
    sessions = defaultdict(list)
    for session, ordinal in positions:
        sessions[session].append(ordinal)
    if any(len(set(group)) != len(group) for group in sessions.values()):
        raise ValueError("Duplicate delivered source position")
    comparable = any(len(group) > 1 for group in sessions.values())
    inversion = any(a > b for group in sessions.values() for a, b in pairwise(group))
    return comparable, inversion


def adjacent_turns(history, arm, *, peers=False):
    """按原始可见消息统计相邻发言。双人对话只看说话人切换，不推定两条消息互为问答。"""
    rank = {key: i for i, key in enumerate(arm["evidence"])}
    counts = Counter()
    for earlier, later in pairwise(history):
        roles = earlier[3], later[3]
        related = roles[0] != roles[1] if peers else roles == ("user", "assistant")
        if not related:
            continue
        if earlier[0] != later[0]:
            counts["cross_session"] += 1
            continue
        x, y = rank.get(earlier[1]), rank.get(later[1])
        if x is None:
            counts["neither" if y is None else "second_only"] += 1
            continue
        if y is None:
            counts["first_only"] += 1
            continue
        # 区间不完整时不把这对消息计入可通过复序恢复的完整原文。
        if any(arm["evidence_ranges"][m[1]] != [[0, len(m[4])]] for m in (earlier, later)):
            counts["partial_pair"] += 1
        elif x > y:
            counts["reversed"] += 1
        elif x + 1 == y:
            counts["adjacent"] += 1
        else:
            counts["separated"] += 1
    return counts


def audit(root, key):
    """核对原件和原生复核，将共同有效题按实际交付顺序归类，不生成替代上下文或答案。"""
    suite = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())
    path = root / f"receipts/product-v1-{key}-dev.json"
    stats = report(key, path, path.with_name(path.stem + "-audit.json"), suite)
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != stats["receipt_sha256"]:
        raise ValueError("Receipt changed after verification")
    doc = json.loads(raw)
    p = doc["protocol"]
    memoryagent = key not in DIALOGUES
    if not memoryagent:
        cmd, _, _ = native(DIALOGUES[key], root)
        dataset = Path(cmd[cmd.index("--dataset") + 1]).read_bytes()
        if sha256(dataset).hexdigest() != p["dataset"] or p["kind"] != DIALOGUES[key]:
            raise ValueError("Different dialogue dataset")
        wanted = {row["case"] for row in doc["rows"]}
        histories = {k: h for k, h, _ in cases(p["kind"], json.loads(dataset)) if k in wanted}
    comparable = inversions = 0
    turns = Counter()
    losses = []
    unchanged_losses = []
    changed_groups = set()
    for row in doc["rows"]:
        if not all(valid_arm(a) for a in row["arms"].values()):
            continue
        arm = row["arms"][stats["candidate"]]
        refs = arm["evidence"]
        if set(refs) != arm["evidence_ranges"].keys() or len(refs) != len(set(refs)):
            raise ValueError("Unmatched delivered sources")
        case = row["case"]
        if memoryagent:
            # 原生审计已逐题从完整分块复核召回。每个上下文是一个会话，块号是写入时的 ordinal。
            positions = [(case, int(ref)) for ref in refs]
            group = case.split(":", 1)[0]
        else:
            history = histories[case]
            context = from_history(arm, history, p["budget"], preserve_order=True)
            if sha256(context.encode()).hexdigest() != arm["context_sha256"]:
                raise ValueError("Dialogue presentation differs from the verified delivery")
            turns.update(adjacent_turns(history, arm, peers=p["kind"] == "locomo"))
            source = {r[1]: (r[0], i) for i, r in enumerate(history)}
            positions = [source[ref] for ref in refs]
            group = case
        paired, inverted = session_shape(positions)
        comparable += paired
        inversions += inverted
        # 形成分组后才读取分数。可变化题全部满分、其余维持原分，仅用于描述这一改动的理论范围。
        score = arm["score"] if "score" in arm else arm["correct"]
        losses.append(1 - score)
        if inverted:
            changed_groups.add(group)
        else:
            unchanged_losses.append(1 - score)
    if len(losses) != stats["valid"]:
        raise ValueError("Different paired denominator")
    return {**({"adjacent_turns": turns} if not memoryagent else {}),
            "receipt_sha256": stats["receipt_sha256"], "audit_sha256": stats["audit_sha256"],
            "metric": stats["metric"], "valid": len(losses), "groups": stats["groups"],
            "comparable": comparable, "inverted": inversions, "groups_with_inversion": len(changed_groups),
            "unchanged_loss": fsum(unchanged_losses), "total_loss": fsum(losses),
            "fixed_other_scores_ceiling": 1 - fsum(unchanged_losses) / len(losses)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--panels", nargs="+", required=True, choices=(*DIALOGUES, "eventqa", *MAB))
    args = parser.parse_args()
    results = {k: audit(args.root, k) for k in args.panels}
    print(json.dumps({"auditor_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                      "panels": results}, sort_keys=True, indent=2, allow_nan=False))
