"""按分时与主机负载调度原生评估，独立历史占用独立竞品 worker。"""

import asyncio
from collections import deque
from contextlib import nullcontext
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from fcntl import LOCK_EX, LOCK_NB, flock
import json
from pathlib import Path
from time import monotonic

from product_report import timings
from qdrant_readiness import QdrantNotReady, collection_snapshot, ready


@dataclass(frozen=True, slots=True)
class Worker:
    """专用 worker 连接和它的模型及辅助审计文件。"""

    url: str
    audit: Path
    qdrant_port: int | None = None


def load_workers(path):
    """加载隔离的单机 worker 槽位，避免多个历史切割同一份审计。"""
    workers = tuple(Worker(row["url"].rstrip("/"), (path.parent / row["audit"]).resolve(), row.get("qdrant_port"))
                    for row in json.loads(path.read_bytes()))
    ports = [worker.qdrant_port for worker in workers if worker.qdrant_port is not None]
    if (not workers or len({worker.url for worker in workers}) != len(workers)
            or len({worker.audit for worker in workers}) != len(workers)
            or any(type(port) is not int or not 1024 <= port < 65536 for port in ports)
            or len(set(ports)) != len(ports)):
        raise ValueError("Adaptive evaluation expects distinct worker URLs and audit paths")
    return workers


class Admission:
    """将全局请求指标和主机采样交给统一的分时策略。"""

    def __init__(self, policy_file, gate, log, *, follow_gate=False):
        from speed_policy import LinuxHost, SpeedPolicy

        self.host = LinuxHost()
        self.policy = SpeedPolicy.from_file(policy_file)
        self.gate, self.log = gate, log
        self.follow_gate = follow_gate
        self.offset = gate.metrics.stat().st_size if gate.metrics.is_file() else 0
        self.last_at = monotonic()
        self.verified = 0
        self.invalid = 0

    def record_pair(self, verified):
        if verified:
            self.verified += 1
        else:
            self.invalid += 1

    def refresh(self, *, slots=None, active=0):
        self.offset, statistics, failures = self.gate.metrics_since(self.offset)
        now = monotonic()
        sample = self.host.sample()
        verified, invalid = self.verified, self.invalid
        self.verified = self.invalid = 0
        timestamp = datetime.now(timezone.utc)
        p95 = timings(statistics)["p95"] if statistics else None
        elapsed = now - self.last_at
        decision = self.policy.observe(**sample, completed=verified, errors=failures + invalid,
                                       elapsed=elapsed, p95_ms=p95, now=timestamp)
        self.last_at = now
        limit = self.gate.directory / "limit"
        if not self.follow_gate and (not limit.exists() or int(limit.read_text()) != decision.llm_limit):
            self.gate.set_limit(decision.llm_limit)
        effective = decision.jobs if slots is None else min(slots, decision.jobs)
        with self.log.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({**asdict(decision), "at": timestamp.isoformat(),
                                     "local_at": timestamp.astimezone(self.policy.zone).isoformat(),
                                     "elapsed_seconds": elapsed, "host": sample,
                                     "worker_slots": slots, "effective_jobs": effective, "active_jobs": active,
                                     "generation_p95_ms": p95, "verified_pairs": verified,
                                     "invalid_pairs": invalid, "generation_success": len(statistics),
                                     "generation_errors": failures}, ensure_ascii=False) + "\n")
        return effective


async def dispatch(workers, items, gate, admission, operation, *, follow_gate=False):
    """只缩减后续准入，正在执行的完整历史继续到原生判分。"""
    pending = deque(items)
    idle = deque(workers)
    active = {}
    previous = {}

    async def execute(worker, item):
        if worker.qdrant_port is not None:
            snapshot = await collection_snapshot(worker.qdrant_port)
            if not ready(snapshot):
                # 尚未开始写入，可以原样交给另一个隔离实例。
                return None
        return await operation(worker, item)

    if follow_gate:
        if int((gate.directory / "limit").read_text()) < 1:
            raise ValueError("The existing generation gate requires a positive limit")
        controller_lock = nullcontext()
    else:
        gate.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        controller_lock = (gate.directory / "controller.lock").open("a+b")
    with controller_lock as controller:
        if controller is not None:
            try:
                flock(controller, LOCK_EX | LOCK_NB)
            except BlockingIOError as error:
                raise ValueError("The generation gate already has an adaptive controller") from error
        slots = len(workers)
        jobs = admission.refresh(slots=slots)
        try:
            while pending or active:
                if monotonic() - admission.last_at >= 30:
                    jobs = admission.refresh(slots=slots, active=len(active))
                while pending and idle and len(active) < jobs:
                    worker = idle.popleft()
                    item = pending.popleft()
                    task = asyncio.create_task(execute(worker, item))
                    active[task] = worker, item
                if active:
                    remaining = max(0, 30 - (monotonic() - admission.last_at))
                    finished, _ = await asyncio.wait(active, timeout=remaining, return_when=asyncio.FIRST_COMPLETED)
                    for task in finished:
                        worker, item = active.pop(task)
                        result = task.result()
                        if result is None:
                            pending.appendleft(item)
                            reason = "storage_preflight"
                        else:
                            verified, reason = result
                            admission.record_pair(verified)
                            # 只对同一实例连续出现的同类基础设施错误熔断。已判分的错题不影响派发。
                            if not reason or previous.get(worker) != reason:
                                previous[worker] = reason
                                idle.append(worker)
                                continue
                        slots -= 1
                        print(f"Paused worker {workers.index(worker) + 1}: {reason}", flush=True)
                if pending and not active and not idle:
                    admission.refresh(slots=0)
                    raise QdrantNotReady("No healthy MemOS worker remains. Repair the pool before resuming.")
            admission.refresh(slots=slots)
        finally:
            if active:
                await asyncio.gather(*active, return_exceptions=True)
