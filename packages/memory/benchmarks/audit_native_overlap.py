"""核对原生验证划分与旧实验的重合。命令行只读，调度器在启动验证时登记已用组。"""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from full_protocol import VALIDATION, full_options, read_manifest, verify_scope
from prepare_memoryarena_search_panel import sequence_identity
from product_baseline import fingerprint

# 完整覆盖的一份历史回执足以确认暴露，不依赖其分数或有效性。
HISTORICAL = {
    "db": "agentbench-db-examples-holdout-v1.json",
    "os": "agentbench-os-holdout-v1.json",
    "alfworld": "alfworld-feedback-examples-holdout-v1.json",
    "travel": "memoryarena-travel-full-source-holdout-v1.json",
    "shopping": "memoryarena-shopping-holdout-v1.json",
}


def replay_evidence(panel, cmd, directory):
    """逐项重用 Full 的任务身份、组完整性与执行顺序检查。"""
    path = directory / HISTORICAL[panel]
    raw = path.read_bytes()
    doc = json.loads(raw)
    verify_scope(doc, panel, cmd)
    rows, protocol = doc["rows"], doc["protocol"]
    if any(len(row["arms"]) != 2 for row in rows):
        raise ValueError("Missing historical pair")
    if panel == "alfworld":
        manifest = Path(cmd[cmd.index("--agentbench") + 1]) / "data/alfworld/new_std.json"
        games = json.loads(manifest.read_bytes())
        groups = {Path(game).parts[2].rsplit("-", 1)[1] for batch in games.values() for game in batch}
    else:
        manifest = Path(cmd[cmd.index("--panel") + 1])
        frozen = json.loads(manifest.read_bytes())
        if ((panel == "db" and protocol["dataset"] != frozen["dataset"])
                or (panel in ("os", "shopping") and protocol["upstream"] != frozen["upstream"])):
            raise ValueError("Different historical task source")
        group_key = {"db": "case", "os": "index", "travel": "case", "shopping": "family"}[panel]
        groups = {row[group_key] for row in rows}
    return {"status": "public_replay", "manifest_sha256": sha256(manifest.read_bytes()).hexdigest(),
            "receipt": path.name, "receipt_sha256": sha256(raw).hexdigest(),
            "attempted_rows": len(rows), "distinct_groups": len(groups)}


def full_receipts(directory, panel):
    """Full 的输出目录可以嵌套。只读评估回执，跳过原生交互日志与正文向量缓存。"""
    for child in directory.iterdir():
        if (child.name.endswith("-native-logs") or child.name == "development-passages"
                or child.is_symlink() or not child.is_dir()):
            continue
        receipt = child / f"{panel}.json"
        if receipt.is_file() and (child / "summary.json").is_file():
            yield receipt
        yield from full_receipts(child, panel)


def declared_groups(directory, panel, dataset, physics=None):
    """按数据版本收集历史协议的整组声明，包含尚无答题行的回执。"""
    math = panel == "math"
    declared, inputs = set(), {}
    legacy = [path for path in directory.glob("*.json")
              if path.name.startswith((f"memoryarena-{panel}-", f"product-v1-{panel}-"))]
    for path in sorted([*legacy, *full_receipts(directory, panel)]):
        doc = json.loads(path.read_bytes())
        if path.parent == directory and "protocol" not in doc:
            continue
        p = doc["protocol"]
        selection = p["papers" if math else "groups"]
        if (p["dataset"] != dataset or (math and p.get("physics_dataset") not in (None, physics))
                or not {r["case"] for r in doc["rows"]}.issubset(selection)):
            raise ValueError(f"Unmatched dataset or undeclared group in {path.name}")
        declared.update(selection)
        # 运行中的回执行数会增长，选择清单在启动时已冻结。
        inputs[path.relative_to(directory).as_posix()] = fingerprint([p["dataset"], p.get("physics_dataset"), selection])
    return declared, inputs


def repeated_steps(development, reserved):
    """按完整链统计共享输入。空背景不连组，共享子题会影响同组其他步骤的独立性。"""
    def normalized(group):
        return tuple(sequence_identity((question.casefold(), background.casefold()))
                     for question, background in group)

    histories = {normalized(group) for group in development}
    steps = {step for group in histories for step in group}
    questions = {q for q, _ in steps if q}
    backgrounds = {b for _, b in steps if b}
    stats = dict(reserved_steps=0, shared_questions=0, shared_nonempty_backgrounds=0,
                 shared_question_and_background=0, shared_final_questions=0,
                 shared_sequences=0, affected_groups=0, steps_in_affected_groups=0)
    for group in reserved:
        chain = normalized(group)
        stats["reserved_steps"] += len(chain)
        stats["shared_sequences"] += chain in histories
        stats["shared_final_questions"] += chain[-1][0] in questions
        stats["shared_questions"] += sum(q in questions for q, _ in chain)
        stats["shared_nonempty_backgrounds"] += sum(b in backgrounds for _, b in chain)
        stats["shared_question_and_background"] += sum(step in steps for step in chain)
        if any(q in questions or b in backgrounds for q, b in chain):
            stats["affected_groups"] += 1
            stats["steps_in_affected_groups"] += len(chain)
    return stats


def input_overlap(panel, cmd):
    """只比较开发和预留划分的可见题面及背景，不向评测进程提供题目级重合标识。"""
    path, raw = read_manifest(panel, cmd)
    frozen = json.loads(raw)
    if panel == "math":
        from official_memoryarena_math import freeze_panel

        papers, _ = freeze_panel(Path(cmd[cmd.index("--dataset") + 1]), path, frozen["seed"],
                                 physics_dataset=Path(cmd[cmd.index("--physics-dataset") + 1]))
        chains = {k: tuple(zip(row["questions"], row["backgrounds"], strict=True)) for k, row in papers.items()}
        dev, held = frozen["dev"], frozen["holdout"]
    else:
        source = path.with_name("browsecomp_all_jsons.jsonl")
        chains = {row["id"]: [(q, "") for q in row["question"]]
                  for row in map(json.loads, source.read_bytes().splitlines())}
        dev, held = ([g["native_id"] for g in frozen["panels"][split]] for split in ("dev", "holdout"))
    return repeated_steps((chains[k] for k in dev), (chains[k] for k in held))


def group_history(panel, cmd, directory, *, register=False):
    """按整篇论文或整条查询链检查。计入已调度但未完成的组，避免漏算仍在运行的实验。"""
    math = panel == "math"
    manifest = (Path(cmd[cmd.index("--panel") + 1]) if math
                else Path(cmd[cmd.index("--panels") + 1]) / "panel.json")
    raw = manifest.read_bytes()
    frozen = json.loads(raw)
    reserved = set(frozen["holdout"]) if math else {g["native_id"] for g in frozen["panels"]["holdout"]}
    dataset = frozen["dataset_sha" if math else "dataset_sha256"]
    declared, inputs = declared_groups(directory, panel, dataset, frozen.get("physics_dataset_sha"))
    # 首次调度就视作接触验证组，即使还没写出原生回执。与输出目录、题序及整张清单的摘要无关。
    registry = directory / "validation-exposure" / panel
    previous = set()
    if register:
        registry.mkdir(mode=0o700, parents=True, exist_ok=True)
    for group in sorted(reserved):
        marker = registry / fingerprint([dataset, group])
        if register:
            try:
                marker.touch(mode=0o600, exist_ok=False)
            except FileExistsError:
                previous.add(group)
        elif marker.exists():
            previous.add(group)
    matches = len(reserved & (declared | previous))
    return {"status": "public_replay" if matches else "unverified", "manifest_sha256": sha256(raw).hexdigest(),
            "reserved_groups": len(reserved), "overlapping_groups": matches, "declared_groups": len(declared),
            "protocols": len(inputs), "selections_sha256": fingerprint(inputs),
            "previously_scheduled": len(previous), "scheduled_sha256": fingerprint(sorted(previous))}


def group_exposure(panel, cmd, directory, *, register=False):
    """先核对原始内容再登记。完整组已使用优先于仅有部分输入重合。"""
    overlap = input_overlap(panel, cmd)
    history = group_history(panel, cmd, directory, register=register)
    if overlap["affected_groups"] and not history["overlapping_groups"]:
        history["status"] = "shared_inputs"
    return {**history, "input_overlap": overlap}


def audit(root):
    """结果只用于披露历史使用范围，不能给出独立性认证。"""
    from evaluate import native

    directory = root / "receipts"
    results = {}
    for panel in VALIDATION:
        cmd, _, _ = native(panel, root)
        if panel == "travel":
            # 历史审计固定复核原来的 21 组；新行程划分另行审计。
            cmd += ["--split", "holdout"]
        else:
            full_options(cmd, panel, argparse.Namespace(root=root, validation_from=directory))
        check = replay_evidence if panel in HISTORICAL else group_exposure
        results[panel] = check(panel, cmd, directory)
    return {"independence_verified": False, "panels": results,
            "auditor_sha256": sha256(Path(__file__).read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    args = parser.parse_args()
    print(json.dumps(audit(args.root), indent=2, sort_keys=True))
