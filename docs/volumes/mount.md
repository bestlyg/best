# Mount 挂载

`Mount` 把一个卷绑定到沙箱中的顶层目录。`target` 决定脚本看到的目录名，`source` 决定文件来自哪里。目录名不暴露真实宿主路径。

## 共享输入和任务输入

下面把通用费率放在 `/catalog`，本次任务数量放在 `/order`。会话还会得到默认的 `/workspace`。文件 API 读取输入的过程无需启动计算实例。

::: code-group
```python [Python]
from best_sandbox import MemoryVolume, Mount, Sandbox
catalog = Mount("/catalog", MemoryVolume({"rate": "6"}))
order = Mount("/order", MemoryVolume({"count": "7"}))
box = Sandbox.create(mounts=[catalog])
async with box.spawn(mounts=[order]) as s:
    rate = int(await s.read_file("/catalog/rate"))
    print(rate * int(await s.read_file("/order/count")))
await box.close()
```
```ts [TypeScript]
import { MemoryVolume, Mount, Sandbox } from "best-sandbox"
const catalog = new Mount("/catalog", new MemoryVolume({ rate: "6" }))
const order = new Mount("/order", new MemoryVolume({ count: "7" }))
const box = Sandbox.create({ mounts: [catalog] })
const s = await box.spawn({ mounts: [order] })
try {
  const rate = Number(await s.readFile("/catalog/rate"))
  console.log(rate * Number(await s.readFile("/order/count")))
} finally { await s.close() }
await box.close()
```
:::

两端都输出 `42`。下一次 `box.spawn()` 仍可见 `/catalog`，只有再次传入 `order` 才能看到 `/order`。

## 命名与冲突

目标只能有一层，以小写字母开头，后面可用小写字母、数字、短横线和下划线。`/report_1` 有效，`/data/reports` 和 `/Data` 无效。系统目录名如 `/etc`、`/tmp` 和 `/usr` 被保留。

一个会话的挂载目标必须唯一。在 `spawn` 再传一次已经共享的目录会报错。若需要按任务切换数据集，让宿主在 `spawn` 时选择对应的卷。[工作区](../concepts/workspace)只能在这一层指定。
