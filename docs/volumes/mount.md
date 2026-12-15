# 挂载路径与文件卷 {#mount-挂载}

用 `mounts` 把沙箱里的顶层路径映射到 [Volume](./volume) 实例。比如 `{"/input": source}` 让会话通过 `/input/plan.txt` 访问 `source` 中的 `plan.txt`。脚本从工作目录读取 `input/plan.txt`，无需知道宿主文件的位置。

## 共享输入和任务输入

把所有任务共用的费率挂到 `/catalog`，再把本次订单的数量挂到 `/order`。下面的代码只调用宿主文件 API，不会启动计算实例。

::: code-group
```python [Python]
import asyncio
from best_sandbox import MemoryVolume, Sandbox

async def main():
    catalog = MemoryVolume({"rate": "6"})
    order = MemoryVolume({"count": "7"})
    box = Sandbox.create(mounts={"/catalog": catalog})
    try:
        async with box.spawn(mounts={"/order": order}) as s:
            rate = int(await s.read_file("/catalog/rate"))
            count = int(await s.read_file("/order/count"))
            print(rate * count)  # 42
    finally:
        await box.close()

asyncio.run(main())
```
```ts [TypeScript]
import { MemoryVolume, Sandbox } from "best-sandbox"

const catalog = new MemoryVolume({ rate: "6" })
const order = new MemoryVolume({ count: "7" })
const box = Sandbox.create({ mounts: { "/catalog": catalog } })
try {
  const s = await box.spawn({ mounts: { "/order": order } })
  try {
    const rate = Number(await s.readFile("/catalog/rate"))
    const count = Number(await s.readFile("/order/count"))
    console.log(rate * count) // 42
  } finally { await s.close() }
} finally { await box.close() }
```
:::

下一次调用 `box.spawn()` 仍能访问 `/catalog`，但看不到上一份订单。每次会话默认得到一个新的可写内存工作区。需要保留工作区时，在 `spawn` 的挂载表中加入 `"/workspace"`，并传入你管理的[工作区卷](../concepts/workspace)。`Sandbox.create` 会拒绝共享这个路径。

## 什么时候用 VFS

如果只需要把卷交给会话，直接传 `mounts` 即可。如果要先在宿主检查输入、读写文件或设定路径限制，用同样的映射初始化 [VirtualFileSystem](./vfs)。独立的 VFS 还能逐个添加卷。

::: code-group
```python [Python]
from best_sandbox import MemoryVolume, VirtualFileSystem

fs = VirtualFileSystem({"/input": MemoryVolume({"a": "6"})})
fs.mount("/extra", MemoryVolume({"b": "7"}))
```
```ts [TypeScript]
import { MemoryVolume, VirtualFileSystem } from "best-sandbox"

const fs = new VirtualFileSystem({ "/input": new MemoryVolume({ a: "6" }) })
fs.mount("/extra", new MemoryVolume({ b: "7" }))
```
:::

把 `fs` 传给 `create` 或 `spawn` 的 `vfs` 参数时，SDK 复制路径绑定并保留原卷实例。之后给 `fs` 增加挂载、修改原字典或对象，都不会改变已有会话的目录列表。对同一个可写卷的修改仍会影响其他使用它的会话。要隔离数据，应使用独立的卷或存储前缀。

## 路径和冲突

- 挂载路径只允许一层，以 `/` 和小写字母开头，后面可跟小写字母、数字、短横线和下划线。`/report_1` 有效，`/data/reports`、`/Data` 和 `reports` 无效。
- 系统保留 `/etc`、`/bin`、`/sbin`、`/usr`、`/lib`、`/lib64`、`/var`、`/dev`、`/tmp`、`/proc`、`/home`、`/root`、`/opt`、`/sys` 和 `/run`。
- 合并 `vfs` 和 `mounts` 时，或合并共享层和会话层时，重复路径会报错。要按订单切换 `/order` 的内容，只在 `spawn` 设置这个路径。
- 在同一个 Python 字典或 JavaScript 对象中多次赋值给同一个键，语言会保留最后一次赋值。SDK 收到映射时已经无法发现之前的值。

## 从 Mount 迁移

两个 SDK 都已移除 `Mount` 类，旧的挂载数组不再受支持。删除 `Mount` 导入，将每项的 `target` 作为键、`source` 作为值。需要标注类型时，可使用 [Python 的 Mounts](../api/python/mounts) 或 [TypeScript 的 Mounts](../api/typescript/mounts)。

| 入口 | Python | TypeScript |
|---|---|---|
| 共享挂载 | `Sandbox.create(mounts={"/input": volume})` | `Sandbox.create({ mounts: { "/input": volume } })` |
| 任务挂载 | `box.spawn(mounts={"/input": volume})` | `box.spawn({ mounts: { "/input": volume } })` |
| 独立视图 | `VirtualFileSystem({"/input": volume})` | `new VirtualFileSystem({ "/input": volume })` |

原先读取 `mount.writable` 的代码改用 `volume.capabilities.writable`。具体的写入操作还要满足[卷能力](./capabilities)和[会话权限](../concepts/permissions)。`session.inspect()` 返回的 `mounts` 仍是路径列表，不含卷对象。
