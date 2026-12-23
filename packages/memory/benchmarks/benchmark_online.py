"""有状态的原生评估按冻结任务序列保存双臂进度和形成快照。"""

import hashlib
import json

from benchmark_order import ARM_ORDER, candidate_first_questions


def task_feedback(result):
    """将原生状态及布尔判分转换成两臂共用的反馈协议。"""
    status = result["status"].rsplit(".", 1)[-1].lower().replace("_", " ")
    return {"status": status, "reward": int(result["correct"])}


def messages_digest(messages):
    """只保留首轮注入后的消息指纹，防止把召回结果写回后续学习的原始轨迹。"""
    payload = json.dumps(messages, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def task_orders(protocol):
    """在完整任务面板上分配先行方，恢复时不按剩余任务重新抽签。"""
    if protocol["arm_order"] != ARM_ORDER:
        raise ValueError("Unknown online arm order")
    tasks = [(item["case"], item["index"]) for item in protocol["panel"]]
    if len({index for _, index in tasks}) != len(tasks):
        raise ValueError("Repeated online task identity")
    first = candidate_first_questions(tasks, protocol["seed"])
    arms = (protocol["baseline"], "best_memory")
    return {index: arms[::-1] if (case, index) in first else arms for case, index in tasks}


def read_checkpoint(raw: bytes):
    """校验同一快照中的原生轨迹、已发布前缀和待整理进度。"""
    state = json.loads(raw)
    expected = state.pop("state_sha256")
    if hashlib.sha256(json.dumps(state, ensure_ascii=False).encode()).hexdigest() != expected:
        raise ValueError("Online checkpoint fingerprint differs")
    orders = task_orders(state["protocol"])
    rows, pending = state["rows"], state["pending"]
    prefix = rows + ([pending] if pending is not None else [])
    if [row["index"] for row in prefix] != list(orders)[:len(prefix)]:
        raise ValueError("Online tasks differ from the frozen prefix")
    for row in prefix:
        names = orders[row["index"]]
        # 每一臂完成后立即按执行顺序写入，只有末尾待处理任务允许缺少第二臂。
        actual = tuple(row["arms"])
        if actual != names and not (row is pending and actual == names[:1]):
            raise ValueError("Online arms differ from the frozen order")
    return state


def save_checkpoint(path, protocol, rows, baseline_state, pending=None):
    """只在双臂评分和在线整理都完成后才将当前任务计入 rows。"""
    state = {"protocol": protocol, "rows": rows, "baseline_state": baseline_state, "pending": pending}
    state["state_sha256"] = hashlib.sha256(json.dumps(state, ensure_ascii=False).encode()).hexdigest()
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False))
    temporary.replace(path)
