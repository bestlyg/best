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

## 在哪一层挂载

| 位置 | 适用情况 | 生命周期 |
|---|---|---|
| 独立的 `fs.mount("/src", volume)` | 在宿主准备或检查项目 | 可传入初始[挂载表](./mount)，也可以从空视图逐一添加 |
| `Sandbox.create` 的 `vfs` | 多个任务共用的只读源文件、输入数据 | 创建时复制挂载表，禁止包含 `/workspace` |
| `spawn` 的 `vfs` | 单次任务的项目目录与输入 | 打开时复制挂载表。若没有 `/workspace`，自动补一个私有可写内存卷 |
| `session.vfs` | 按当前任务权限读写 | 挂载表固定，会话关闭后不可再使用 |

同一层可以同时传入 `vfs` 和 `mounts`。所有目标路径必须唯一。复制挂载表后，给原 VFS 增加目录不会改变已有视图。卷对象仍然共享，两个会话写入同一份卷时要考虑并发与版本冲突。

## 权限在哪里生效

独立 VFS 可以限制 `deny_read`、`deny_write` 或 `denyRead`、`denyWrite`。会话将这些路径与 Sandbox、`spawn` 的[拒绝规则](../concepts/permissions)合并，读写还要满足[卷能力](./capabilities)。网络权限由 Sandbox 和会话配置控制。

`s.read_file(path)` 与 `s.vfs.read_file(path)` 经过同一套检查，Node 端同理。原始卷由受信宿主持有，直接调用卷对象不会经过会话策略。只把授权的数据挂入会话，不要将凭证写进工作区。

## 文件何时可见

- 宿主调用文件 API 会直接读写卷。像 `/workspace/src/a.py` 这样的逻辑路径在脚本中写成 `workspace/src/a.py`。
- [按文件执行](../concepts/execution#按文件执行)时，Runner 将同步视图放进隔离环境。工作区修改只在脚本成功后按差异回写。
- 只读服务卷可以由 macOS [WebDAV](./webdav) 或原生 Windows [ProjFS](../backend/projfs) 按需提供。
- 服务卷也可以通过 [FUSE](./fuse) 按需访问。实时写入可能在脚本退出前生效。
- 要等待排队中的脚本完成再导出或恢复，用 `session.snapshot()` 和 `session.restore(...)`。独立 VFS 的同名方法直接访问已挂载的 `/workspace`。

完整成员见 [Python API](../api/python/virtualfilesystem) 和 [TypeScript API](../api/typescript/virtualfilesystem)。
