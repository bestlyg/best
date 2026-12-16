# 自定义卷

当接口已经提供版本号、按需读取或条件更新，应用可以继承 `Volume`。先用只读接口验证路径和授权，再逐步开放修改能力。

## 优势与限制

- **优势**　可以把数据库中的记录映射成虚拟文件，按照当前任务的授权列目录，或将一次覆盖转换成带版本条件的业务更新。
- **限制**　需要让列举、元数据和读取使用同一授权范围。可写卷还要处理并发修改和部分失败，按需挂载可能频繁调用接口。
- **如何选择**　固定的一份查询结果先用[内存卷](./memory)。需要按路径浏览再实现卷。若脚本需要提交带参数的请求，可改用 [Command](../plugins/command)。

## 最小只读实现

下面把宿主已有的常量转换成一份虚拟文件。使用已有的 [box](../concepts/sandbox) 打开会话，读取 `/planning/plan.txt`，应得到 `42`。换成业务客户端时，先在宿主绑定授权主体。

::: code-group
```python [Python]
from best_sandbox import Volume, VolumeEntry

class PlanVolume(Volume):
    async def listdir(self, path):
        if path:
            raise FileNotFoundError(path)
        return [VolumeEntry("plan.txt", "file", size=2)]

    async def read(self, path, *, max_bytes):
        if path != "plan.txt":
            raise FileNotFoundError(path)
        data = b"42"
        if len(data) > max_bytes:
            raise ValueError("File exceeds limit")
        return data

mounts = {"/planning": PlanVolume()}
async with box.spawn(mounts=mounts) as s:
    print(await s.read_file("/planning/plan.txt"))
```
```ts [TypeScript]
import { Volume, VolumeFileNotFoundError, type VolumeEntry, type VolumeReadOptions } from "best-sandbox"

class PlanVolume extends Volume {
  async listDir(path: string): Promise<VolumeEntry[]> {
    if (path) throw new VolumeFileNotFoundError(path)
    return [{ name: "plan.txt", type: "file", size: 2 }]
  }
  async read(path: string, { maxBytes }: VolumeReadOptions) {
    if (path !== "plan.txt") throw new VolumeFileNotFoundError(path)
    const data = new TextEncoder().encode("42")
    if (data.length > maxBytes) throw Error("File exceeds limit")
    return data
  }
}
const mounts = { "/planning": new PlanVolume() }
const s = await box.spawn({ mounts })
try {
  console.log(await s.readFile("/planning/plan.txt"))
} finally { await s.close() }
```
:::

## 处理路径和缺失文件

卷收到相对路径，根目录是空字符串。`listdir` / `listDir` 每次只返回一层目录，每项用 `VolumeEntry` 表示。`name` 不带斜线，`type` 取 `directory` 或 `file`。文件大小未知时省略 `size`，空文件才填 0。不存在的文件用 `FileNotFoundError` 或 `VolumeFileNotFoundError`，访问拒绝应单独抛错。把访问拒绝当作缺失可能使上层误判为新建操作。

## 给大目录提供迭代接口

实现 Python 的 `async def iterdir(self, path)` 或 TypeScript 的 `async *iterDir(path: string)`，循环获取数据源的下一页，逐个 `yield` 对应的目录项。保留返回完整数组的 `listdir` 或 `listDir`，方便宿主直接调用。每页都要遵守当前授权，名称不可跨页重复。

SDK 会在迭代过程中计数和检查大小，形成有界的目录快照，再按 Runner 请求分页。已有大小直接放进条目里。若大小未知，提供轻量的 `stat`，避免每次查属性都下载正文。大文件实现范围读取，整读实现应在分配缓冲区前检查 `max_bytes` 或 `maxBytes`。详见[缓存与 I/O 限制](./budgets)。

## 支持带版本的更新

1. 明确设置 `write`、`create` 等[能力](./capabilities)。`stat` 返回内容对应的稳定版本和字节长度。
2. Python 实现 `commit(path, content, *, version)`，Node 实现 `commit(path, content, { version })`。TypeScript 用 [VolumeCommitOptions](../api/typescript/volumecommitoptions) 声明提交条件。显式传入 `None` / `null` 代表只允许创建。
3. 在数据源端原子比较版本并写入。例如用条件更新同时匹配资源 ID 和旧版本，零行更新视为冲突。写入成功后返回新版本字符串。
4. 大文件另行覆盖 `read_range` / `readRange`，按偏移和长度返回字节。默认实现会先下载完整内容。

## 上线前验证

至少测试未知路径、文件超限、同时编辑、重复创建和后端断开。用两个会话读到同一版本，先提交 A，再用旧版本提交 B，确认 B 失败且 A 的内容保持不变。
