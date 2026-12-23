# 后台调度与并发

如果应用只需要立刻确认「规则已保存」，可以让 `observe` 等到 `accepted`，再由后台处理经历。**选择 `accepted` 不会自动创建任务**。需要在启动时配置计划，或让宿主显式调用 `run_processor` / `runProcessor`。

## 同一需求，两种调度方式

下面的工厂接收一个已确定的 `space` 和宿主提供的异步授权函数 `authorize`。它们只构造实例；按[实例生命周期](./api#runtime)启动并关闭。处理器使用离线 `advanced` 已注册的 `episodes`。

```python
from best_memory import BestMemory
from best_memory.runtime import ProcessingSchedule


def build(space, authorize):
    return BestMemory(
        preset="advanced", environ={}, authorize=authorize,
        schedules=[ProcessingSchedule(space, "episodes", 30, trigger="on_change")],
    )
```

```ts
import { BestMemory, type Authorize, type SpaceRef } from "best-memory";

function build(space: SpaceRef, authorize: Authorize) {
  return new BestMemory({
    preset: "advanced", authorize,
    schedules: [{ space, processor: "episodes", intervalMs: 30000, mode: "on_change" }],
    onScheduleError: () => console.warn("episodes 调度失败"),
  });
}
```

实际写入仍要传 `wait_for=WaitFor.ACCEPTED` 或 `{ waitFor: "accepted" }` 才能跳过本次即时处理。若还要同步向量，另行安排[索引同步](./indexing)。

| 行为 | Python 内置 `IntervalScheduler` | Node `BestMemory.start()` |
| --- | --- | --- |
| 周期 | `interval_seconds`，正数，单位秒 | `intervalMs`，正整数，单位毫秒，上限 2,147,483,647 |
| 周期执行 | `trigger="interval"`；完成后等待下一轮 | `mode="always"` 或省略；启动时先触发一次，再由定时器触发 |
| `on_change` | 启动即尝试运行；匹配空间和事件时唤醒，也会在超时后重新检查 | 到定时点比较处理器偏移与空间序号，追平就跳过。不是即时通知 |
| 重叠执行 | 每个计划独立循环；配置 `IntervalSchedulerConfig.max_concurrent_runs` 可限制同时运行数 | 同一计划仍忙则跳过本次触发，不积压定时回调 |
| 故障 | 权限错误记为 `blocked`，其他普通异常记为 `retry`，后续可重试 | 用 `onScheduleError` 接收错误，下一次触发可再尝试 |

## 处理并发与停机

同一实例不允许同一空间、同名处理器配置两次计划。执行时还会按空间与消费者串行消费：Python 使用异步锁，Node 让后到的请求等待前一个 Promise。不同消费者可以独立推进。这些是**实例内**的约束，不是跨进程任务租约。

例如即时处理和定时任务同时看到一条新规则，后进入消费区的一方应重新读已提交偏移，而不是再次依据旧进度生成相同修订。消费位置与修订同批提交，不代表对外部模型的调用只会发生一次。

授权函数必须为目标空间重新解析读写权限。Python 在取得并发名额后授权，Node 在轮询回调中授权。不要闭包捕获很久以前的用户权限，也不要在权限失败时切换到管理员身份。

停机时先停止接收外部流量，再关闭应用。Python 默认等待进行中的计划结束，可通过调度器配置选择 `cancel_on_close`；Node 清理定时器并等待在途任务。若服务有硬停机期限，应对外部调用设置合理超时，并在恢复后核对[消费进度](./events)。

实现：[Python 调度器](https://github.com/bestlyg/best/blob/main/packages/memory/python/src/best_memory/runtime.py) · [Node 计划与关闭](https://github.com/bestlyg/best/blob/main/packages/memory/typescript/src/configuration.mts)
