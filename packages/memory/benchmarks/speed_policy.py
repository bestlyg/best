"""评估机按上海时段和实测有效吞吐调整新任务与生成请求的并发上限。"""

from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from pathlib import Path
import tomllib
from zoneinfo import ZoneInfo


@dataclass(frozen=True, slots=True)
class Decision:
    """两个上限均只约束新的派发，已占用的槽位由当前任务自然释放。"""

    jobs: int
    llm_limit: int
    mode: str
    reason: str


@dataclass(frozen=True, slots=True)
class Settings:
    """常规档位为加速档位的前缀，换班只需收回多出的槽位。"""

    timezone: str
    night_start: int
    night_end: int
    normal: list[list[int]]
    boost: list[list[int]]
    cpu_busy_max: float
    cpu_pressure_max: float
    available_gib_min: float
    cooldown_seconds: float
    window_seconds: float
    min_completed: int
    min_gain: float
    max_p95_ratio: float
    io_pressure_max: float = 0.25

    def __post_init__(self):
        if not (type(self.night_start) is type(self.night_end) is int
                and 0 <= self.night_end < self.night_start <= 23):
            raise ValueError("Expected overnight hours")
        if not self.normal or self.normal != self.boost[:len(self.normal)]:
            raise ValueError("Normal levels must be a nonempty prefix of boost levels")
        previous = [0, 0]
        for pair in self.boost:
            if (len(pair) != 2 or any(type(n) is not int for n in pair)
                    or pair[0] <= previous[0] or pair[1] < max(previous[1], pair[0])):
                raise ValueError("Expected increasing history slots and sufficient LLM slots")
            previous = pair
        limits = (self.cpu_busy_max, self.cpu_pressure_max, self.io_pressure_max, self.available_gib_min,
                  self.cooldown_seconds, self.window_seconds, self.min_gain, self.max_p95_ratio)
        if (not all(isfinite(n) and n > 0 for n in limits)
                or max(self.cpu_busy_max, self.cpu_pressure_max, self.io_pressure_max) > 1
                or type(self.min_completed) is not int or self.min_completed < 1
                or self.max_p95_ratio <= 1):
            raise ValueError("Invalid thresholds")

    def has_capacity(self, *, cpu_busy, cpu_pressure, available_gib, io_pressure):
        """主机余量足够才允许增加并行工作。"""
        return (0 <= cpu_busy < self.cpu_busy_max and 0 <= cpu_pressure < self.cpu_pressure_max
                and 0 <= io_pressure < self.io_pressure_max and isfinite(available_gib)
                and available_gib >= self.available_gib_min)


class LinuxHost:
    """以两次采样的 CPU 时间差、60 秒 CPU 和 I/O 等待压力和可用内存判定主机余量。"""

    def __init__(self, proc=Path("/proc")):
        self.proc = Path(proc)
        self.previous = None
        self.sample()

    def sample(self):
        """读取不到可靠资源值时保守串行，不把缺失数据当作空闲。"""
        try:
            with (self.proc / "stat").open() as stream:
                ticks = [int(x) for x in stream.readline().split()[1:9]]
            total, idle = sum(ticks), ticks[3] + ticks[4]
            previous, self.previous = self.previous, (total, idle)
            with (self.proc / "pressure/cpu").open() as stream:
                pressure = dict(x.split("=") for x in stream.readline().split()[1:])
            with (self.proc / "pressure/io").open() as stream:
                io = dict(x.split("=") for x in stream.readline().split()[1:])
            with (self.proc / "meminfo").open() as stream:
                memory = next(line for line in stream if line.startswith("MemAvailable:"))
            if previous is not None and total > previous[0]:
                return dict(cpu_busy=1 - (idle - previous[1]) / (total - previous[0]),
                            io_pressure=float(io["avg60"]) / 100,
                            cpu_pressure=float(pressure["avg60"]) / 100,
                            available_gib=int(memory.split()[1]) / 1048576)
        except (OSError, ValueError, KeyError, IndexError, StopIteration):
            self.previous = None
        return dict(cpu_busy=1.0, cpu_pressure=1.0, io_pressure=1.0, available_gib=0.0)


class SpeedPolicy:
    """单个调度器共享一份状态。按有效配对每秒完成量试升档，无增益则退档。"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.zone = ZoneInfo(settings.timezone)
        self.level = 0
        self.cooldown = 0.0
        self.emergency = False
        self.reference = None
        self._reset_window()

    @classmethod
    def from_file(cls, path):
        """载入本批次的冻结配置。"""
        with Path(path).open("rb") as stream:
            return cls(Settings(**tomllib.load(stream)))

    def _reset_window(self):
        self.seconds = 0.0
        self.completed = 0
        self.peak_p95 = 0.0
        self.saturated_seconds = 0.0

    def observe(self, *, cpu_busy: float, cpu_pressure: float, available_gib: float,
                io_pressure: float = 0.0, saturated: bool = True,
                completed: int = 0, errors: int = 0, p95_ms: float | None = None,
                now: datetime | None = None, elapsed: float = 30.0) -> Decision:
        """传入本间隔新增的有效配对数和错误数。时段取墙钟，吞吐计时用单调时钟差。"""
        cfg = self.settings
        if now is not None and now.utcoffset() is None:
            raise ValueError("Expected timezone-aware timestamp")
        if (not isfinite(elapsed) or elapsed < 0 or min(completed, errors) < 0
                or (p95_ms is not None and (not isfinite(p95_ms) or p95_ms < 0))):
            raise ValueError("Invalid interval metrics")
        local = datetime.now(self.zone) if now is None else now.astimezone(self.zone)
        boost = local.weekday() >= 5 or local.hour >= cfg.night_start or local.hour < cfg.night_end
        mode, levels = ("boost", cfg.boost) if boost else ("normal", cfg.normal)
        unsafe = not cfg.has_capacity(cpu_busy=cpu_busy, cpu_pressure=cpu_pressure,
                                      io_pressure=io_pressure, available_gib=available_gib)
        if unsafe or errors:
            self.level, self.reference = 0, None
            self.emergency, self.cooldown = True, cfg.cooldown_seconds
            self._reset_window()
            return Decision(1, 1, mode, "errors" if errors else "host_pressure")

        if self.level >= len(levels):
            self.level, self.reference = len(levels) - 1, None
            self._reset_window()
            return Decision(*levels[self.level], mode, "schedule_limit")

        if self.cooldown > 0:
            self.cooldown = max(0.0, self.cooldown - elapsed)
            if self.cooldown and self.emergency:
                return Decision(1, 1, mode, "cooldown")
            self.emergency = False
            return Decision(*levels[self.level], mode, "cooldown" if self.cooldown else "recovered")

        self.seconds += elapsed
        if saturated:
            self.saturated_seconds += elapsed
        self.completed += completed
        self.peak_p95 = max(self.peak_p95, p95_ms or 0.0)
        if self.reference:
            prior_rate, prior_p95 = self.reference
            if prior_p95 and self.peak_p95 > prior_p95 * cfg.max_p95_ratio:
                return self._step_down(levels, mode, "latency")
        jobs, llm_limit = levels[self.level]
        if self.seconds < cfg.window_seconds or self.completed < max(cfg.min_completed, jobs):
            return Decision(jobs, llm_limit, mode, "observing")

        rate = self.completed / self.seconds
        if self.reference and rate < self.reference[0] * (1 + cfg.min_gain):
            return self._step_down(levels, mode, "no_gain")
        # 在最高档持续与低一档比较，避免在拥塞后长期停留于无效高并发。
        if self.level + 1 == len(levels):
            self._reset_window()
            return Decision(jobs, llm_limit, mode, "at_limit")
        if not saturated or self.saturated_seconds < self.seconds / 2:
            self._reset_window()
            return Decision(jobs, llm_limit, mode, "spare_capacity")
        self.level += 1
        self.reference = (rate, self.peak_p95)
        self._reset_window()
        return Decision(*levels[self.level], mode, "probe")

    def _step_down(self, levels, mode, reason):
        self.level -= 1
        self.reference = None
        self.cooldown = self.settings.cooldown_seconds
        self._reset_window()
        return Decision(*levels[self.level], mode, reason)
