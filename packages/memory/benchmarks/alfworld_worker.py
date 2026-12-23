"""在隔离的 Python 3.9 运行 ALFWorld，将同步 Session 交互转发给宿主。"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace


class WorkerSession:
    """收集官方任务注入的消息，并在每次 action 等待宿主模型的真实输出。"""

    def __init__(self, emit):
        self.emit = emit
        self.pending = []
        self.last_reward = None

    def inject(self, items):
        from agentrl.worker.typings import RewardHistoryItem

        for item in items if isinstance(items, list) else [items]:
            row = getattr(item, "root", item)
            # 原生在线记忆读取任务结束前最后一次环境奖励。保持动作输入与原生聊天历史不变。
            if isinstance(row, RewardHistoryItem):
                self.last_reward = row.reward
            elif isinstance(row, dict) and row.get("role") in ("system", "user", "assistant", "tool"):
                self.pending.append(dict(row))

    def sync_action(self, *injection):
        self.inject(list(injection))
        self.emit({"type": "action", "messages": self.pending})
        self.pending = []
        response = json.loads(sys.stdin.readline())
        if response["type"] == "abort":
            raise RuntimeError("Host model unavailable")
        if response["type"] != "action_result":
            raise ValueError("Unexpected worker protocol message")
        return SimpleNamespace(messages=[response["message"]])


def main():
    root = Path(sys.argv[1]).resolve()
    split = sys.argv[2]
    # 任务依赖的普通输出转到 stderr，stdout 专用于 NDJSON 协议。
    protocol = os.fdopen(os.dup(1), "w", buffering=1)
    os.dup2(2, 1)

    def emit(message):
        protocol.write(json.dumps(message, ensure_ascii=False) + "\n")

    os.chdir(root)
    sys.path.insert(0, str(root))
    import yaml
    from src.server.tasks.alfworld.task import ALFWorld

    task_root = root / "src/server/tasks/alfworld"
    options = yaml.safe_load((root / "configs/tasks/alfworld.yaml").read_text())["default"][
        "parameters"
    ]
    task = ALFWorld(
        data_path=str(root / "data/alfworld"),
        config_path=str(task_root / "configs/base_config.yaml"),
        prompts_path=str(task_root / "prompts/alfworld_multiturn_plan_first.json"),
        split=split,
        max_step=options["max_step"],
        name="alfworld",
        tools=options["tools"],
        concurrency=1,
    )
    emit({"type": "ready", "indices": task.get_indices()})
    for line in sys.stdin:
        request = json.loads(line)
        if request["type"] == "close":
            break
        if request["type"] != "start":
            raise ValueError("Unexpected worker protocol message")
        session = WorkerSession(emit)
        execution = task.sync_start_sample(request["index"], session)
        emit(
            {
                "type": "result",
                "status": str(execution.status),
                "result": execution.result,
                "messages": session.pending,
                "environment_reward": session.last_reward,
            }
        )


if __name__ == "__main__":
    main()
