# 工作区快照与恢复

要让另一个会话继续执行项目，可以用 `snapshot()` 保存工作区，把 ZIP 字节交给宿主存储，再用 `restore(data)` 恢复。Python 和 TypeScript 可以互相读取对方的快照。生成和恢复 ZIP 都不需要启动计算实例。

## 如何选择保存方式 {#comparison}

<div class="choice-table">

| 保存方式 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [会话快照](#在新会话中恢复项目) | `s.snapshot()` 排在已提交的脚本之后，`s.restore(data)` 也与脚本串行。适合在一轮执行结束时导出便携 ZIP | 要等队列，且每个 ZIP 都包含完整可见工作区。队列无法阻止其他会话直接写卷 |
| [即时归档](#保存一个小型归档) | `s.archive()` 立即读取已写回的文件，适合宿主已经确认写入完成的下载请求 | 不等运行中或排队的脚本，可能读到上一次结果。与会话快照共用 ZIP 的容量限制 |
| [独立 VFS](../volumes/vfs) | `fs.snapshot()` 和 `fs.restore(data)` 无需打开会话即可处理同格式的 ZIP，适合预先准备项目 | 必须挂载 `/workspace`，并由宿主协调写入顺序。恢复默认需要空工作区 |
| [版本历史](#按内容保存多个版本) | `WorkspaceHistory` 按内容复用相同的数据块，能比较版本、单独读取或恢复一个文件 | 每次保存仍需遍历可见文件。宿主需要独立存储卷并维护清单、授权和清理策略 |

</div>

如果只需交付一份报告，直接用[文件 API](./files) 下载该文件即可。使用手动提交时，先决定是否[提交暂存修改](./workspace#commit)，再保存需要的版本。

## 在新会话中恢复项目

以下代码在[已有的 box](../advanced#用一个最小会话运行各页示例) 上运行。第一次会话准备源码并生成快照。会话关闭后，第二次会话用新工作区恢复源码并执行，输出 `42`。也可以让第二次会话使用另一个已配置好的 Sandbox。

::: code-group
```python [Python]
async with box.spawn() as first:
    await first.write_file("/workspace/main.py", "print(6 * 7)")
    data = await first.snapshot()

async with box.spawn() as second:
    await second.restore(data)
    result = await second.run_file("/workspace/main.py")
    if result.exit_code:
        raise RuntimeError(result.stderr)
    print(result.stdout.strip())
```
```ts [TypeScript]
const first = await box.spawn()
let data: Uint8Array
try {
  await first.writeFile("/workspace/main.mts", "const x: number = 6; console.log(x * 7)")
  data = await first.snapshot()
} finally { await first.close() }

const second = await box.spawn()
try {
  await second.restore(data)
  const result = await second.runFile("/workspace/main.mts")
  if (result.exitCode) throw Error(result.stderr)
  console.log(result.stdout.trim())
} finally { await second.close() }
```
:::

需要跨进程恢复时，在宿主用 `s.scope.storage.snapshots` 派生保存位置，为每次归档选择唯一的文件名。可以保存在本机，也可以将 ZIP 作为单个文件写入独立的 [OpenDAL 卷](../volumes/opendal)。宿主应验证访问者、归属与完整性，再把读回的字节交给 `restore`。重复 `sessionId` 不会自动加载文件。

## 保存一个小型归档

以下示例在[已有会话 s](../advanced#用一个最小会话运行各页示例) 中创建一份文本报告。`report.zip` 位于运行 SDK 的宿主目录。生产环境应选用当前任务独占的位置。

::: code-group
```python [Python]
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

await s.write_file("/workspace/answer.txt", "42")
data = await s.archive()
with ZipFile(BytesIO(data)) as archive:
    assert archive.read("answer.txt") == b"42"
Path("report.zip").write_bytes(data)
```
```ts [TypeScript]
import { writeFile } from "node:fs/promises"
await s.writeFile("/workspace/answer.txt", "42")
const data = await s.archive()
await writeFile("report.zip", data)
```
:::

## 归档中有什么

- 包内路径相对于 `/workspace`。上面的文件名是 `answer.txt`，不带工作区前缀。
- `/input` 等其他挂载不会直接进入归档。若脚本把输入复制到工作区，副本会作为工作区文件导出。下载前仍要核对输出授权。
- 拒绝读取的路径不会出现在工作区视图中。归档不会保存进程内存、调用日志、执行凭据或 VM 状态。

## 恢复到已有工作区

默认情况下，只要工作区里有可见条目，恢复就会失败。要回到指定版本，可先保存原有快照，确认允许删除额外文件后再显式替换。

::: code-group
```python [Python]
backup = await s.snapshot()
await s.restore(data, replace=True)
```
```ts [TypeScript]
const backup = await s.snapshot()
await s.restore(data, { replace: true })
```
:::

**替换会删除快照中没有的可见文件和目录。** 恢复不会修改其他挂载，也不会主动删除隐藏内容。SDK 会先校验路径、卷能力和版本。删除、创建和覆盖分别需要授权。文件与目录不能互相替换。提交逐项进行，遇到并发冲突或存储故障时，之前的写入可能已经生效。需要保留原项目时，优先在新会话中恢复并验证。

## 限制与并发

- 仅接受普通文件和目录，支持 ZIP 的 Store 和 Deflate。拒绝越界路径、重复条目、加密项和符号链接。ZIP 输入最大 64 MiB，可展开的文件正文合计最大 32 MiB，含目录最多 4,096 个条目。
- 恢复在内存中验证数据，再按工作区路径写入卷。解压成功不代表脚本可信。检查项目来源，在隔离环境中执行。
- 队列只协调当前会话的脚本与快照操作。宿主直接调用文件 API、其他会话或其他存储客户端仍可能同时写入。制作一致副本前应暂停这些写入。
- 宿主命令回调中不要等待同会话的 `snapshot` 或 `restore`，正在执行的脚本要等回调返回才能出队。

## 按内容保存多个版本

频繁保存的工作区可使用 [WorkspaceHistory](../api/python/workspacehistory)。先准备一个独立的宿主存储卷，按授权范围隔离，禁止将它挂给脚本。下面用内存卷演示，长期保存时改用专用目录卷。示例中的 `s` 是已经打开的会话。

::: code-group
```python [Python]
from best_sandbox import MemoryVolume, VolumeCapabilities, WorkspaceHistory

store = MemoryVolume(capabilities=VolumeCapabilities.read_write())
history = WorkspaceHistory(store)
await s.write_file("/workspace/notes", "v1")
first = await history.capture(s)
await s.write_file("/workspace/notes", "v2")
second = await history.capture(s)
print(await history.diff(first, second))
async for block in history.read(first, "notes"):
    print(len(block))
await history.restore(s, first, path="notes", replace=True)
```
```ts [TypeScript]
import { MemoryVolume, VolumeCapabilities, WorkspaceHistory } from "best-sandbox"

const store = new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() })
const history = new WorkspaceHistory(store)
await s.writeFile("/workspace/notes", "v1")
const first = await history.capture(s)
await s.writeFile("/workspace/notes", "v2")
const second = await history.capture(s)
console.log(await history.diff(first, second))
for await (const block of history.read(first, "notes")) console.log(block.length)
await history.restore(s, first, { path: "notes", replace: true })
```
:::

每次保存都遍历可见工作区。文件按 1 MiB 切块，相同块只存一份。支持范围读取的提供方可分块传入，其他提供方可能读取完整的单个文件。清单记录 UTF-8 排序后的相对路径、大小、文件摘要和块摘要。两种 SDK 使用相同的 SHA-256 版本标识，比较两个版本时只读取清单。

每个文件上限 64 MiB，正文合计最多 256 MiB，最多 4,096 个条目，清单最多 4 MiB。恢复前会先校验变化文件的所有分块，并在宿主暂存变化内容。指定 `path` 只恢复该相对路径。省略路径时默认要求空工作区，显式允许替换会删除目标版本中不存在的可见条目。跨文件的回写可能部分完成。

将新版本恢复到独立会话后再开始编辑，可从同一父版本产生多个分支。业务决定版本与任务的对应关系、可见范围、保留期限和清理时机。相同分块会被多个版本引用，清理存储前应检查所有保留清单。
