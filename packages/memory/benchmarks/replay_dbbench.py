"""仅使用已记录的助手动作，在独立的合成 MySQL 库中重放官方 DBBench 判分。"""

from __future__ import annotations

import argparse
import ast
from ast import literal_eval
import asyncio
from collections import Counter
from contextlib import contextmanager, nullcontext, redirect_stdout
from hashlib import sha256
import json
import logging
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from unittest.mock import patch

from benchmark_online import read_checkpoint
from dbbench_fixture import mysql_fixture
from native_stream_icl import stream_icl_protocol
from official_dbbench import (
    DATA_SHA256, DB_EXECUTION_RECEIPTS, DBToolSession, FixtureDatabase, freeze_panel, no_background_work,
)
from smoke import digest


PREFIX_AUDIT = "dbbench-committed-development-prefix-v1"


class RowOrderMismatch(ValueError):
    """原生工具返回完整相同行，但顺序与存档不同。"""


class ReplaySession(DBToolSession):
    """只提供下一条助手动作，系统、用户与工具消息均由原生任务重新生成。"""

    def __init__(self, history):
        super().__init__(None, None, None, None, "dbbench-std")
        self.recorded = history
        self.actions = 0

    async def action(self, *injection):
        self.inject(list(injection))
        offset = len(self.history)
        if self.history != self.recorded[:offset] or offset >= len(self.recorded):
            raise ValueError("DBBench observation differs before action")
        action = self.recorded[offset]
        if action["role"] != "assistant":
            raise ValueError("Missing DBBench action")
        self.inject(action)
        self.actions += 1
        return SimpleNamespace(messages=[action])


def recorded_database(
    generated: str, observed: str, recorded: str, *, generated_user: str | None = None,
) -> tuple[str, str | None] | None:
    """新库名和临时用户名必须真实出现在工具输出中，且仅替换等长标识就能解释全部差异。"""
    candidate = observed
    db_name = generated
    user_name = generated_user
    matched = False
    offset = candidate.find(generated)
    if offset >= 0:
        name = recorded[offset:offset + len(generated)]
        if not re.fullmatch(r"fixture_[0-9a-f]{16}", name):
            return None
        db_name = name
        candidate = candidate.replace(generated, db_name)
        matched = True
    if generated_user is not None:
        user_offset = candidate.find(generated_user)
        if user_offset >= 0:
            name = recorded[user_offset:user_offset + len(generated_user)]
            if not re.fullmatch(r"eval_[0-9a-f]{16}", name):
                return None
            user_name = name
            candidate = candidate.replace(generated_user, user_name)
            matched = True
    if matched and candidate == recorded:
        return db_name, user_name
    return None


def reordered_rows(observed: str, recorded: str) -> bool:
    """仅诊断完整且可无损回读的行列表。行序变化仍然是严格复核失败。"""
    if observed == recorded or not all(s.startswith("[") and s.endswith("]") and len(s) <= 800
                                       for s in (observed, recorded)):
        return False
    def read_rows(text):
        # MySQL 元数据可能以 bytearray 表示二进制列。只还原已给定的字节常量，
        # 不调用表达式中的函数，也不接受整数长度或任意构造参数。
        tree = ast.parse(text, mode="eval")
        for row in getattr(tree.body, "elts", ()):
            if not isinstance(row, ast.Tuple):
                raise ValueError("Expected a database row")
            for index, column in enumerate(row.elts):
                if (isinstance(column, ast.Call) and isinstance(column.func, ast.Name)
                        and column.func.id == "bytearray" and not column.keywords
                        and len(column.args) == 1 and isinstance(column.args[0], ast.Constant)
                        and isinstance(column.args[0].value, bytes)):
                    row.elts[index] = ast.Constant(bytearray(column.args[0].value))
        return literal_eval(tree)

    try:
        left, right = read_rows(observed), read_rows(recorded)
    except (ValueError, SyntaxError):
        return False
    # 保留行内类型、列序与重复次数。截断、非字面值和无法往返的表示均不推断。
    return (repr(left) == observed and repr(right) == recorded
            and Counter(map(repr, left)) == Counter(map(repr, right)))


def replay_arm(task, index, arm, official, fixture, *, identity=None, user=None):
    """原生环境会捕获交互异常，必须同时核对终态、步数、完整消息和得分。"""
    from agentrl.worker.typings import SampleStatus

    session = ReplaySession(arm["history"])
    database = FixtureDatabase(fixture)
    if identity is not None:
        database.database = identity
    if user is not None:
        database.user = user
    # 上游评分器会把答案和标签直接打印到标准输出，审计日志仅保留汇总。
    with patch.object(official, "MySQLDatabase", return_value=database), redirect_stdout(None):
        result = asyncio.run(session.run_sample(task, index))
    # 上游会把动作阶段异常转成任务状态。先对比当时已注入的前缀，区分观察差异和执行中断。
    for offset, (observed, recorded) in enumerate(zip(session.history, arm["history"])):
        if observed != recorded:
            fields = sorted(k for k in observed.keys() | recorded.keys()
                            if k not in observed or k not in recorded or observed[k] != recorded[k])
            tool_output = observed["role"] == "tool" and fields == ["content"]
            if tool_output and identity is None and user is None:
                resolved = recorded_database(
                    database.database, observed["content"], recorded["content"],
                    generated_user=database.user,
                )
                if resolved is not None:
                    # 库名和随机只读账号可出现在元数据行或权限错误中。只允许重建一次并逐字复核。
                    return replay_arm(task, index, arm, official, fixture, identity=resolved[0], user=resolved[1])
            order_only = tool_output and reordered_rows(observed["content"], recorded["content"])
            detail = ", same rows in a different order" if order_only else ""
            error = RowOrderMismatch if order_only else ValueError
            raise error(
                f"DBBench message differs at task {index}, position {offset}, "
                f"role {observed['role']}, fields {fields}{detail}"
            )
    if result.status == SampleStatus.COMPLETED:
        correct = result.result["is_correct"]
    elif result.status == SampleStatus.TASK_LIMIT_REACHED:
        correct = False
    else:
        raise ValueError(f"DBBench replay failed at task {index}, action {session.actions}")
    if (result.status.value != arm["status"] or correct is not arm["correct"]
            or len(session.history) != len(arm["history"]) or session.actions != arm["steps"]):
        raise ValueError(f"DBBench replay differs at task {index}")
    if "environment_reward" in arm and session.environment_reward != arm["environment_reward"]:
        raise ValueError(f"DBBench terminal reward differs at task {index}")
    if "executed_calls" in arm and arm["executed_calls"] != session.executed_calls:
        raise ValueError(f"DBBench confirmed execution differs at task {index}")
    return session.actions


@contextmanager
def verified_fixture(image, protocol):
    """初始实例和重试实例均使用已冻结的镜像与版本。"""
    with mysql_fixture(image) as fixture:
        if (fixture.image_id, fixture.version) != (protocol["image_id"], protocol["mysql_version"]):
            raise ValueError("DBBench fixture differs")
        yield fixture


def replay_with_order_retries(task, index, arm, official, fixture, *, image, protocol, retries):
    """完整行集合一致时才换实例。只有逐字通过的重放能参与原生结算。"""
    for attempt in range(retries + 1):
        instance = verified_fixture(image, protocol) if attempt else nullcontext(fixture)
        with instance as database:
            try:
                return replay_arm(task, index, arm, official, database), attempt
            except RowOrderMismatch:
                if attempt == retries:
                    raise


def verify_panel(args, state):
    """验证固定面板和执行依赖，留出只接受本轮开发产生的冻结状态。"""
    p = state["protocol"]
    rows = state["rows"]
    panel, tables = freeze_panel(args.dataset, args.panel, p["seed"])
    transfer_targets, transfer = None, None
    if args.transfer_panel is not None or args.transfer_dataset is not None:
        from official_dbbench import load_dbbench_transfer

        transfer_targets, transfer = load_dbbench_transfer(args)
    if p.get("transfer") != transfer or (transfer is not None and p["split"] != "holdout"):
        raise ValueError("DBBench receipt does not match the sealed transfer data")
    if p["split"] not in ("dev", "holdout") or p["bench"] != "dbbench-std":
        raise ValueError("Unsupported DBBench split")
    indices = panel[p["split"]]
    if screen := p.get("screening"):
        from evaluation_tiers import sample

        if p["split"] != "dev" or p["smoke"] or screen["formal"]:
            raise ValueError("Expected a DBBench development prefix")
        draw = SimpleNamespace(screen=screen["tier"], rotation=screen["rotation"])
        indices = sample(draw, "db", indices, online=True)
        if any(screen[key] != value for key, value in draw.selection.items()):
            raise ValueError("DBBench development prefix differs from the frozen population")
    if p["smoke"]:
        indices = indices[:6 if p["baseline"] != "no_memory" else 3]
    expected = [{"case": tables[i], "index": i} for i in indices]
    dataset_sha, panel_sha = DATA_SHA256, digest(args.panel)
    if transfer is not None:
        expected = transfer_targets
        dataset_sha, panel_sha = transfer["dataset_sha256"], transfer["panel_sha256"]
    if args.completed_prefix and (
        p["split"] != "dev" or p["mode"] != "online" or p["smoke"] or not p.get("screening") or not rows
    ):
        raise ValueError("DBBench prefix replay requires committed online development tasks")
    reviewed = expected[:len(rows)] if args.completed_prefix else expected
    if (p["dataset"] != dataset_sha or p["panel_sha"] != panel_sha or p["panel"] != expected
            or (state["pending"] is not None and not args.completed_prefix)
            or [{"case": r["case"], "index": r["index"]} for r in rows] != reviewed):
        raise ValueError("DBBench panel is incomplete or differs")
    # 复核器可独立升级，必须校验实际导入的冻结模块。
    modules = {"checkpoint_sha": "benchmark_online", "order_helper_sha": "benchmark_order",
               "session_sha": "official_alfworld", "harness_sha": "official_dbbench"}
    # 旧回执的启动代码已包含在 harness_sha 中。独立模块需单独核对。
    if sys.modules["official_dbbench"].mysql_fixture.__module__ == "dbbench_fixture":
        modules["fixture_sha"] = "dbbench_fixture"
    if any(digest(Path(sys.modules[name].__file__)) != p[key] for key, name in modules.items()):
        raise ValueError("DBBench runner differs")
    if p["split"] == "holdout":
        from official_dbbench import load_dbbench_training

        if p["mode"] != "frozen-holdout" or p["smoke"] or not args.training_receipt:
            raise ValueError("DBBench holdout requires a frozen training receipt")
        _, baseline_state, training_sha, _ = load_dbbench_training(
            args.training_receipt, p, panel, tables, transfer_targets=transfer_targets,
        )
        if (p["training_sha"] != training_sha or baseline_state != state["baseline_state"]
                or any(r["formation_outputs"] or r.get("formation_calls") or r.get("processor_runs") for r in rows)):
            raise ValueError("DBBench frozen training state differs")
    elif p["mode"] != "online" or args.training_receipt:
        raise ValueError("Expected online DBBench development")


def jointly_valid(row):
    """运行异常没有布尔得分，不作为答错计入分母。"""
    return all(type(a["correct"]) is bool for a in row["arms"].values())


def replay_totals(rows, execution_protocol):
    """汇总已回放的轨迹。动作数与工具收件已在逐臂重放时核实。"""
    counts = Counter()
    for row in rows:
        for arm in row["arms"].values():
            if type(arm["correct"]) is bool:
                counts["actions"] += arm["steps"]
                if execution_protocol:
                    counts["verified_execution_receipts"] += len(arm["executed_calls"])
                counts["verified_arms"] += 1
            elif arm["correct"] is None:
                counts["ungraded"] += 1
            else:
                raise ValueError("Invalid DBBench score")
        if jointly_valid(row):
            counts["valid"] += 1
            for name, arm in row["arms"].items():
                counts[name] += int(arm["correct"])
    return counts


def load_verified_prefix(receipt_path, audit_path, state):
    """只继承同一在线开发批次和当前复核器已经验证的逐字相同前缀。"""
    raw = receipt_path.read_bytes()
    prefix = read_checkpoint(raw)
    audit_raw = audit_path.read_bytes()
    audit = json.loads(audit_raw)
    rows = prefix["rows"]
    count = len(rows)
    protocol = state["protocol"]
    if (protocol["split"] != "dev" or protocol["mode"] != "online" or protocol["smoke"]
            or protocol.get("screening", {}).get("formal") is not False
            or not 0 < count < len(state["rows"])
            or prefix["protocol"] != protocol or state["rows"][:count] != rows):
        raise ValueError("Prior DBBench receipt is not a committed prefix of the same run")
    expected = replay_totals(rows, protocol.get("execution_receipt_protocol"))
    if (audit.get("scope") != PREFIX_AUDIT or audit.get("receipt_sha256") != sha256(raw).hexdigest()
            or audit.get("replay_sha256") != digest(Path(__file__)) or audit.get("attempted") != count
            or audit.get("planned") != len(protocol["panel"])
            or audit.get("excluded_pending") is not (prefix["pending"] is not None)
            or audit.get("split") != protocol["split"] or audit.get("screening") != protocol["screening"]["tier"]
            or any(audit.get(key, 0) != expected[key] for key in (
                "actions", "verified_arms", "verified_execution_receipts", "ungraded", "valid",
                protocol["baseline"], "best_memory",
            ))):
        raise ValueError("Prior DBBench audit does not verify the supplied prefix")
    return {"count": count, "receipt_sha256": audit["receipt_sha256"], "audit_sha256": sha256(audit_raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("agentbench", "dataset", "panel", "receipt", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--image", required=True)
    parser.add_argument("--training-receipt", type=Path)
    parser.add_argument("--stream-icl-model-dir", type=Path)
    parser.add_argument("--auxiliary-manifest", type=Path)
    parser.add_argument("--transfer-panel", type=Path)
    parser.add_argument("--transfer-dataset", type=Path)
    parser.add_argument("--completed-prefix", action="store_true",
                        help="Replay only committed pairs from an online DBBench development screen")
    parser.add_argument("--reuse-prefix", type=Path, nargs=2, metavar=("RECEIPT", "AUDIT"),
                        help="Reuse a previously audited committed prefix of the same run")
    parser.add_argument("--tasks-per-fixture", type=int, help="Start a fresh MySQL instance after this many task pairs")
    parser.add_argument("--row-order-retries", type=int, default=0,
                        help="Retry a strict replay on a fresh MySQL instance if only row order changed")
    args = parser.parse_args()
    if args.tasks_per_fixture is not None and args.tasks_per_fixture < 1:
        parser.error("Expected a positive task count per MySQL fixture")
    if args.row_order_retries < 0:
        parser.error("Expected a nonnegative row-order retry count")
    if args.output.exists() or not args.panel.is_file():
        parser.error("Expected a new output and an existing panel")
    raw = args.receipt.read_bytes()
    state = read_checkpoint(raw)
    verify_panel(args, state)
    p = state["protocol"]
    execution_protocol = p.get("execution_receipt_protocol")
    if execution_protocol is not None and execution_protocol != DB_EXECUTION_RECEIPTS:
        raise ValueError("Unknown DBBench execution receipt protocol")
    if execution_protocol == DB_EXECUTION_RECEIPTS and any(
        "executed_calls" not in arm for row in state["rows"] for arm in row["arms"].values()
    ):
        raise ValueError("DBBench execution receipts are missing")
    upstream = args.agentbench.resolve()
    stream_icl = p.get("baseline_stream_icl")
    if args.auxiliary_manifest is not None and args.stream_icl_model_dir is not None:
        parser.error("Select the original shared manifest or local streamICL model")
    shared = p.get("auxiliary_manifest")
    if bool(shared) != (args.auxiliary_manifest is not None):
        raise ValueError("DBBench auxiliary manifest differs")
    stream_model = args.auxiliary_manifest.parent if shared else args.stream_icl_model_dir
    if bool(stream_icl) != (stream_model is not None) or (
        stream_icl is not None and stream_icl_protocol(upstream, stream_model,
                                                       shared_manifest=args.auxiliary_manifest) != stream_icl
    ):
        raise ValueError("DBBench streamICL code or embedding differs")
    auxiliary = None
    if shared:
        from auxiliary_models import auxiliary_receipt_summary

        spec, auxiliary = auxiliary_receipt_summary(args.auxiliary_manifest, state, "best_memory")
        baseline = [event for row in state["rows"] for event in (
            *row["arms"][p["baseline"]]["auxiliary_audit"], *row["baseline_formation_auxiliary_audit"],
        )]
        if spec.verified_roles(baseline) - {"embedding"}:
            raise ValueError("DBBench streamICL used an unexpected auxiliary role")
        auxiliary["baseline_embedding"] = {"requests": len(baseline), "verified": bool(baseline)}
    sys.path.insert(0, str(upstream))
    import yaml
    from src.server.tasks.dbbench import result_processor, task as official

    config = upstream / "configs/tasks/dbbench.yaml"
    files = (config, Path(official.__file__), Path(result_processor.__file__))
    if {f.name: digest(f) for f in files} != p["official_sha"]:
        raise ValueError("Official DBBench task or scorer differs")
    options = yaml.safe_load(config.read_text())["default"]["parameters"]
    logging.disable(logging.CRITICAL)
    rows = state["rows"]
    reused = load_verified_prefix(*args.reuse_prefix, state) if args.reuse_prefix else None
    replay_from = reused["count"] if reused else 0
    row_order_retries = []
    batch_size = args.tasks_per_fixture or len(rows)
    controller = SimpleNamespace(background_task=no_background_work)
    with patch.object(official, "create_controller", return_value=controller), \
         patch.object(result_processor, "eval", literal_eval, create=True):
        task = official.DBBenchTask(
            name="dbbench-std", data_file=str(args.transfer_dataset or args.dataset), concurrency=1,
            max_round=options["max_round"], env_options={}, tools=options["tools"],
        )
        # 按冻结题序固定边界重建实例，减少不同任务间元数据统计的影响。每臂仍使用独立库。
        for start in range(replay_from, len(rows), batch_size):
            with verified_fixture(args.image, p) as fixture:
                for row in rows[start:start + batch_size]:
                    if row["category"] != task.dataset[row["index"]][0]["type"][0]:
                        raise ValueError("DBBench task category differs")
                    for name, arm in row["arms"].items():
                        if type(arm["correct"]) is not bool:
                            continue
                        _, retries = replay_with_order_retries(
                            task, row["index"], arm, official, fixture, image=args.image, protocol=p,
                            retries=args.row_order_retries,
                        )
                        if retries:
                            row_order_retries.append({"index": row["index"], "arm": name, "retries": retries})
    counts = replay_totals(rows, execution_protocol)
    minimum = 1 if "screening" in p else len(p["panel"]) if p["smoke"] else 100
    if counts["valid"] < minimum:
        raise ValueError("Insufficient jointly valid DBBench tasks")
    audit = dict(counts, smoke=p["smoke"], split=p["split"], attempted=len(rows),
                 tasks_per_fixture=batch_size, receipt_sha256=sha256(raw).hexdigest(),
                 fixture_sha256=digest(Path(sys.modules["dbbench_fixture"].__file__)),
                 replay_sha256=digest(Path(__file__)))
    if "screening" in p:
        audit["screening"] = p["screening"]["tier"]
    if args.completed_prefix:
        audit.update(scope=PREFIX_AUDIT, planned=len(p["panel"]), excluded_pending=state["pending"] is not None)
    if reused:
        audit["reused_prefix"] = reused
    if auxiliary is not None:
        audit["auxiliary_receipts"] = auxiliary
    if args.row_order_retries:
        audit.update(row_order_retry_limit=args.row_order_retries, row_order_retries=row_order_retries)
    with args.output.open("x") as stream:
        print(json.dumps(audit, indent=2), file=stream)
    print(json.dumps(audit))


if __name__ == "__main__":
    main()
