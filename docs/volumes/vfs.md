# VirtualFileSystem 虚拟文件系统

一份项目可以先在宿主准备，再交给本地进程、容器或远程虚拟机运行。`VirtualFileSystem`（VFS）维护逻辑路径和挂载表，检查访问权限，把读写交给对应的 [Volume](./volume)。只操作文件时无需创建 Sandbox，也不用启动 Rust Runner。

## 先准备项目，再打开会话

示例把同一份内存卷挂到 `/workspace`。第一次会话运行项目，第二次会话读回结果。这里能复用文件，是因为两次 `spawn` 引用了同一份卷。关闭宿主进程后，内存中的文件会丢失。

::: code-group
```python [Python]
import asyncio
from best_sandbox import MemoryVolume, Sandbox, VirtualFileSystem, VolumeCapabilities

async def main():
    workspace = MemoryVolume(capabilities=VolumeCapabilities.read_write())
    fs = VirtualFileSystem({"/workspace": workspace})
    await fs.write_file("/workspace/main.py", 'open("workspace/out", "w").write(str(6 * 7))')
    box = Sandbox.create()
    try:
        async with box.spawn(vfs=fs) as first:
            result = await first.run_file("/workspace/main.py")
            if result.exit_code:
                raise RuntimeError(result.stderr)
        async with box.spawn(vfs=fs) as second:
            print(await second.vfs.read_file("/workspace/out"))  # 42
            assert second.instance_id is None
    finally:
        await box.close()

asyncio.run(main())
```
```ts [TypeScript]
import { MemoryVolume, Sandbox, VirtualFileSystem, VolumeCapabilities } from "best-sandbox"

const workspace = new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() })
const fs = new VirtualFileSystem({ "/workspace": workspace })
await fs.writeFile("/workspace/main.mts", `
  import { writeFile } from "node:fs/promises"
  const answer: number = 6 * 7
  await writeFile("workspace/out", String(answer))
`)
const box = Sandbox.create()
try {
  const first = await box.spawn({ vfs: fs })
  try {
    const result = await first.runFile("/workspace/main.mts")
    if (result.exitCode) throw Error(result.stderr)
  } finally { await first.close() }
  const second = await box.spawn({ vfs: fs })
  try {
    console.log(await second.vfs.readFile("/workspace/out")) // 42
    console.log(second.instanceId) // undefined
  } finally { await second.close() }
} finally { await box.close() }
```
:::

宿主重启后还需要打开项目时，可以把内存卷换成[可写目录卷](./directory#持久化工作区)，或把[快照](../concepts/archive)保存在外部存储。执行环境变化时，目标后端仍需提供对应的解释器和依赖。

## 挂载表 {#bindings}

用 `mounts` 把沙箱里的顶层路径映射到 [Volume](./volume) 实例。比如 `{"/input": source}` 让会话通过 `/input/plan.txt` 访问 `source` 中的 `plan.txt`。脚本从工作目录读取 `input/plan.txt`，无需知道宿主文件的位置。

### 共享输入和任务输入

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

### 路径和冲突

- 挂载路径只允许一层，以 `/` 和小写字母开头，后面可跟小写字母、数字、短横线和下划线。`/report_1` 有效，`/data/reports`、`/Data` 和 `reports` 无效。
- 系统保留 `/etc`、`/bin`、`/sbin`、`/usr`、`/lib`、`/lib64`、`/var`、`/dev`、`/tmp`、`/proc`、`/home`、`/root`、`/opt`、`/sys` 和 `/run`。
- 合并 `vfs` 和 `mounts` 时，或合并共享层和会话层时，重复路径会报错。要按订单切换 `/order` 的内容，只在 `spawn` 设置这个路径。
- 在同一个 Python 字典或 JavaScript 对象中多次赋值给同一个键，语言会保留最后一次赋值。SDK 收到映射时已经无法发现之前的值。

### 在哪一层挂载

<div class="choice-table">

| 挂载方式 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| 独立 VFS | 用 `fs.mount` 逐一装配项目，启动会话前就能校验文件，也能让多个会话复用卷 | 宿主自行管理卷的生命周期，后续对挂载表的调整不会传到已打开的会话 |
| 沙箱级挂载 | 在 `Sandbox.create` 传入 `mounts` 或 `vfs`，让多个任务共享公共资料 | 每个会话都能在权限范围内访问。不能在这里绑定 `/workspace`，避免混入任务私有数据 |
| 会话级挂载 | 在 `spawn` 绑定本次授权的订单或工作区，`session.vfs` 按本次权限访问 | 固定挂载不能在运行中替换。会话关闭后，其文件接口也会失效 |
| [动态资源](#动态授权只读资源) | 用 `set_resource` / `setResource` 在同一会话中追加、更换或撤销只读资料 | 无法替换固定挂载或提供可写卷。撤销不会清除已经复制的内容 |

</div>

复制挂载表后，给原 VFS 增加目录不会改变已有视图。卷对象仍然共享，两个会话写入同一份卷时要考虑并发与版本冲突。

## 权限在哪里生效

独立 VFS 可以限制 `deny_read`、`deny_write` 或 `denyRead`、`denyWrite`。会话将这些路径与 Sandbox、`spawn` 的[拒绝规则](../concepts/permissions)合并，读写还要满足[卷能力](./capabilities)。网络权限由 Sandbox 和会话配置控制。

`s.read_file(path)` 与 `s.vfs.read_file(path)` 经过同一套检查，Node 端同理。原始卷由受信宿主持有，直接调用卷对象不会经过会话策略。只把授权的数据挂入会话，不要将凭证写进工作区。

## 文件何时可见

- 宿主调用文件 API 会直接读写卷。像 `/workspace/src/a.py` 这样的逻辑路径在脚本中写成 `workspace/src/a.py`。
- [按文件执行](../concepts/execution#按文件执行)时，Runner 将同步视图放进隔离环境。工作区修改默认在脚本成功后按差异回写。
- 只读服务卷可以由 macOS [WebDAV](./webdav) 或原生 Windows [ProjFS](../backend/projfs) 按需提供。
- 服务卷也可以通过 [FUSE](./fuse) 按需访问。实时写入可能在脚本退出前生效。
- 要等待排队中的脚本完成再导出或恢复，用 `session.snapshot()` 和 `session.restore(...)`。独立 VFS 的同名方法直接访问已挂载的 `/workspace`。

完整成员见 [Python API](../api/python/virtualfilesystem) 和 [TypeScript API](../api/typescript/virtualfilesystem)。

## 动态授权只读资源

在宿主完成鉴权后，使用会话的 `set_resource` 或 `setResource` 发布一个新的顶层只读目录。它与脚本共用队列，前一个脚本完成后才会变更。相同路径可替换，传入空值即撤销。不要在等待当前脚本返回的命令回调中等待同一队列。

::: code-group
```python [Python]
from best_sandbox import MemoryVolume

await s.set_resource("/skills", MemoryVolume({"guide.txt": "v1"}))
print(await s.read_file("/skills/guide.txt"))
await s.set_resource("/skills", None)
```

```ts [TypeScript]
import { MemoryVolume } from "best-sandbox"

await s.setResource("/skills", new MemoryVolume({ "guide.txt": "v1" }))
console.log(await s.readFile("/skills/guide.txt"))
await s.setResource("/skills", null)
```
:::

不能覆盖固定挂载、工作区、系统保留路径或添加可写资源。撤销只影响后续访问。若必须立即停止正在运行的脚本，先取消执行。已经复制到工作区的数据须另外处理。
