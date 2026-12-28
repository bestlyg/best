"""在同一评估主机上为各项目的 Qwen 调用执行共享在途上限。"""

import asyncio
from contextlib import asynccontextmanager, contextmanager
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter, sleep
from weakref import WeakValueDictionary


class GenerationGate:
    """按实际在途请求计数。降载阻止新请求，已有请求可以正常完成。"""

    def __init__(self, directory, *, max_wait_seconds=None):
        if max_wait_seconds is not None and (not isfinite(max_wait_seconds) or max_wait_seconds <= 0):
            raise ValueError("Generation admission wait must be positive and finite")
        self.directory = Path(directory).resolve()
        self.identity = sha256(os.fsencode(self.directory)).hexdigest()
        self.metrics = self.directory / "generation.jsonl"
        self.max_wait_seconds = max_wait_seconds
        self._async_admission: WeakValueDictionary[asyncio.AbstractEventLoop, asyncio.Lock] = WeakValueDictionary()

    def set_limit(self, limit, *, expected=None):
        """由调度器设置容量，所有参与进程在下次准入时使用这一数值。"""
        if type(limit) is not int or limit < 1:
            raise ValueError("Generation limit must be a positive integer")
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (self.directory / "admission.lock").open("a+b") as guard:
            flock(guard, LOCK_EX)
            if expected is not None and int((self.directory / "limit").read_text()) != expected:
                raise RuntimeError("Generation limit changed outside the controller")
            with NamedTemporaryFile(mode="w", dir=self.directory, delete=False) as content:
                temporary = Path(content.name)
                try:
                    content.write(f"{limit}\n")
                    content.flush()
                    temporary.replace(self.directory / "limit")
                finally:
                    temporary.unlink(missing_ok=True)

    def metrics_since(self, offset):
        """只消费追加完成的整行，保留正在写入的尾记录到下个窗口。"""
        latencies, failures = [], 0
        if self.metrics.is_file():
            with self.metrics.open("rb") as stream:
                stream.seek(offset)
                while (line := stream.readline()).endswith(b"\n"):
                    offset = stream.tell()
                    result = json.loads(line)
                    if result["ok"]:
                        latencies.append(result["ms"])
                    else:
                        failures += 1
        return offset, latencies, failures

    def _try_acquire(self):
        with (self.directory / "admission.lock").open("a+b") as guard:
            try:
                flock(guard, LOCK_EX | LOCK_NB)
            except BlockingIOError:
                return None
            limit = int((self.directory / "limit").read_text())
            slots = tuple(self.directory.glob("slot-*.lock"))
            busy = 0
            free = None
            try:
                for path in slots:
                    slot = path.open("a+b")
                    try:
                        flock(slot, LOCK_EX | LOCK_NB)
                    except BlockingIOError:
                        slot.close()
                        busy += 1
                    else:
                        if free is None:
                            free = slot
                        else:
                            slot.close()
                if busy >= limit:
                    return None
                if free is None:
                    free = (self.directory / f"slot-{len(slots)}.lock").open("a+b")
                    flock(free, LOCK_EX | LOCK_NB)
                acquired, free = free, None
                return acquired
            finally:
                if free is not None:
                    free.close()

    @contextmanager
    def _measure(self, slot):
        started = perf_counter()
        ok = False
        try:
            yield
            ok = True
        finally:
            slot.close()
            row = {"ms": (perf_counter() - started) * 1000, "ok": ok}
            # 独立答题任务有自己的回执，调度器也需要看到这些请求的耗时和失败。
            data = (json.dumps(row) + "\n").encode()
            for path in dict.fromkeys((self.directory / "generation.jsonl", self.metrics.resolve())):
                fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
                try:
                    os.write(fd, data)
                finally:
                    os.close(fd)

    @contextmanager
    def request(self):
        """等待同步网关请求名额，耗时按获得名额后的实际调用计算。"""
        deadline = None if self.max_wait_seconds is None else perf_counter() + self.max_wait_seconds
        while (slot := self._try_acquire()) is None:
            remaining = 0.1 if deadline is None else deadline - perf_counter()
            if remaining <= 0:
                raise TimeoutError("Shared generation admission timed out")
            sleep(min(0.1, remaining))
            if deadline is not None and perf_counter() >= deadline:
                raise TimeoutError("Shared generation admission timed out")
        with self._measure(slot):
            yield

    @asynccontextmanager
    async def request_async(self):
        """同一运行器按排队顺序取共享名额，获准后立即让下一项尝试准入。"""
        loop = asyncio.get_running_loop()
        admission = self._async_admission.get(loop)
        if admission is None:
            admission = asyncio.Lock()
            self._async_admission[loop] = admission
        async with asyncio.timeout(self.max_wait_seconds):
            async with admission:
                # 仅队首访问共享文件。锁只覆盖准入，已获准的网关调用仍可并发执行。
                while (slot := self._try_acquire()) is None:
                    await asyncio.sleep(0.1)
        with self._measure(slot):
            yield
