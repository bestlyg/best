"""在多个独立评估共用生成名额时，按新增成功请求的实测吞吐调整上限。"""

import argparse
from datetime import datetime
from fcntl import LOCK_EX, LOCK_NB, flock
import json
from math import ceil
import os
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from generation_gate import GenerationGate
from speed_policy import LinuxHost, SpeedPolicy


def busy_slots(gate):
    """只观测 Linux 内核已持有的文件锁，不争用在途请求的槽位。"""
    device = gate.directory.stat().st_dev
    prefix = f"{os.major(device):02x}:{os.minor(device):02x}:"
    slots = {prefix + str(path.stat().st_ino) for path in gate.directory.glob("slot-*.lock")}
    busy = 0
    with Path("/proc/locks").open() as locks:
        for line in locks:
            fields = line.split()
            if fields[1] == "FLOCK" and fields[5] in slots:
                busy += 1
    return busy


def update(gate, current, target):
    """原生调度器或人工操作已接管时立即让出，不覆盖新配置。"""
    with (gate.directory / "controller.lock").open("a+b") as lock:
        try:
            flock(lock, LOCK_EX | LOCK_NB)
        except BlockingIOError:
            return False
        if int((gate.directory / "limit").read_text()) != current:
            return False
        if current != target:
            gate.set_limit(target, expected=current)
        return True


def watch(gate, stop, duration, *, policy_file=None):
    """限时运行或持续值守。空闲时恢复初始容量，接管和退出均保留在途请求。"""
    policy = SpeedPolicy.from_file(policy_file or Path(__file__).with_name("speed_policy.toml"))
    initial = current = policy.settings.normal[0][1]
    if not update(gate, current, current):
        raise RuntimeError(f"Expected an unmanaged gate with initial limit {initial}")
    host = LinuxHost()
    offset = gate.metrics.stat().st_size if gate.metrics.exists() else 0
    start = last = active = monotonic()
    probe_after = start
    owned = True
    try:
        while True:
            samples = []
            for _ in range(6):
                delay = 5 if duration is None else min(5, duration - (monotonic() - start))
                if delay <= 0 or stop.wait(delay):
                    return
                samples.append(busy_slots(gate))
            offset, latencies, failures = gate.metrics_since(offset)
            now = monotonic()
            if latencies or failures or any(samples):
                active = now
            idle = now - active >= 600
            if idle:
                if duration is not None:
                    return
                # 不把上一批次的高并发、吞吐基线带进下一批次。
                policy = SpeedPolicy(policy.settings)
                active = now
            p95 = sorted(latencies)[ceil(.95 * len(latencies)) - 1] if latencies else None
            sample = host.sample()
            # 单次失败后先观察一个无错误窗口。短时间多次失败才将整个共享池退到串行。
            if failures:
                probe_after = now + policy.settings.window_seconds
            decision = policy.observe(**sample, elapsed=now - last, completed=len(latencies),
                                      errors=failures if failures >= 2 else 0, p95_ms=p95,
                                      saturated=now >= probe_after and sum(n >= current for n in samples) >= 4)
            last = now
            owned = update(gate, current, decision.llm_limit)
            if not owned:
                return
            current = decision.llm_limit
            print(json.dumps(dict(at=datetime.now(policy.zone).isoformat(), slots=current, busy=samples,
                                  reason="idle_reset" if idle else decision.reason,
                                  successes=len(latencies), failures=failures,
                                  p95_ms=p95, host=sample)), flush=True)
    finally:
        if owned and current != initial:
            update(gate, current, initial)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generation-gate", type=Path, required=True)
    lifetime = parser.add_mutually_exclusive_group()
    lifetime.add_argument("--duration", type=int, default=43200, help="Maximum runtime in seconds")
    lifetime.add_argument("--continuous", action="store_true", help="Stay available between batches until stopped")
    parser.add_argument("--speed-policy", type=Path, help="Frozen admission profile for the current batch")
    args = parser.parse_args()
    if args.duration < 1:
        parser.error("Expected a positive duration")
    gate = GenerationGate(args.generation_gate)
    stop = Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stop.set())
    with (gate.directory / "watch.lock").open("a+b") as lease:
        flock(lease, LOCK_EX | LOCK_NB)
        watch(gate, stop, None if args.continuous else args.duration, policy_file=args.speed_policy)
