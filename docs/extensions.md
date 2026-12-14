# 卷、命令与插件

扩展点由宿主显式注册。所有回调都属于受信代码，脚本中的字符串、文件内容和命令参数仍来自不受信的调用方。

| 扩展点 | 何时调用 | 典型用途 |
|---|---|---|
| Volume | 列目录、读取、提交 | 数据接口映射成目录 |
| Command | 脚本调用已注册的可执行命令 | 受限业务操作 |
| Service | 宿主调用 `session.call` | 使用受信客户端 |
| Observer / Logger | 生命周期、执行开始与结束 | 追踪、指标与审计 |
| Backend | 第一次运行代码或显式预分配 | 自定义计算平台 |

## 文件卷

`Mount(target, source)` 绑定顶层逻辑目录和 Volume。默认只开放读取和列举。`MemoryVolume` 保存在内存中，`DirectoryVolume` 映射独立物理目录，`HttpVolume` 只允许访问宿主提供的文件到 URL 映射，不跟随重定向。

八种能力分别是读取、列举、覆盖、新建、删除、改名、建目录和删除空目录。`write` 与 `create` 互相独立。`read_write()` / `readWrite()` 适用于全部操作都开放的卷。文件工具和回写路径都会校验权限。

### 用接口提供虚拟文件

假设 `client` 已经绑定本次用户身份，`get` 返回正文和后端版本号。宿主的 `put` 应在源端进行原子版本比较，并返回新版本。下例允许修改已有文件，不允许创建或删除。

::: code-group
```python [Python]
from best_sandbox import Volume, VolumeCapabilities, FileStat, Mount

class PlanVolume(Volume):
    capabilities = VolumeCapabilities(write=True)

    async def listdir(self, path):
        return ["plan.txt"] if not path else []

    async def read(self, path, *, max_bytes):
        if path != "plan.txt":
            raise FileNotFoundError(path)
        return await client.read_plan(max_bytes=max_bytes)

    async def stat(self, path):
        if path != "plan.txt":
            raise FileNotFoundError(path)
        return FileStat(version=await client.version())

    async def commit(self, path, content, *, version):
        if path != "plan.txt" or version is None:
            raise PermissionError(path)
        return await client.put(content, if_match=version)

mount = Mount("/planning", PlanVolume())
```
```ts [TypeScript]
import { Volume, VolumeCapabilities, MissingFile, Mount } from "best-sandbox"

class PlanVolume extends Volume {
  override capabilities = new VolumeCapabilities({ write: true })
  async listDir(path: string) { return path ? [] : ["plan.txt"] }
  async read(path: string, { maxBytes }: { maxBytes: number }) {
    if (path !== "plan.txt") throw new MissingFile(path)
    return client.readPlan({ maxBytes })
  }
  override async stat(path: string) {
    if (path !== "plan.txt") throw new MissingFile(path)
    return { version: await client.version() }
  }
  override async commit(path: string, content: Uint8Array,
                         { version }: { version: string | null }) {
    if (path !== "plan.txt" || !version) throw Error("Write denied")
    return client.put(content, { ifMatch: version })
  }
}
const mount = new Mount("/planning", new PlanVolume())
```
:::

卷收到相对路径，根目录是空字符串。子目录名称以斜线结尾。实现流式来源时提供准确的 `stat.size` 并覆盖 `read_range` 或 `readRange`。同步模式在命令成功后比较版本并逐个提交差异。实时模式可能在命令执行期间回写，不能依赖失败回滚。多个文件没有跨文件事务。

## Command 与 Service

在 `create` 注册长期可用的命令，在 `spawn` 添加本次任务命令。命令只接收作用域和参数数组，可以返回字符串或包含标准输出、错误和退出码的结果。命令名冲突会导致注册失败。宿主服务不会自动加入脚本搜索路径。

::: code-group
```python [Python]
from best_sandbox import Command, Sandbox

box = Sandbox.create(
    services={"square": lambda scope, x: x * x},
    commands=[Command("job_id", lambda scope, args: scope.execution_id)],
)
async with box.spawn(commands=[Command("greet", lambda scope, args: "Hi")]) as s:
    print(await s.call("square", 6))
    print((await s.bash("greet && job_id")).stdout)
```
```ts [TypeScript]
import { Command, Sandbox } from "best-sandbox"

const box = Sandbox.create({
  services: { square: (_, x: number) => x * x },
  commands: [new Command("job_id", scope => scope.executionId)]
})
const s = await box.spawn({ commands: [new Command("greet", () => "Hi")] })
try {
  console.log(await s.call("square", 6))
  console.log((await s.bash("greet && job_id")).stdout)
} finally { await s.close() }
```
:::

## Observer 与 Logger

`observer` 接受一个事件对象，`plugins` 支持多个拥有 `record` 方法的接收器。`logger.info` 接收序列化事件。回调应同步、快速，耗时上报交给应用队列。回调异常不会中断执行。

::: code-group
```python [Python]
import logging
from best_sandbox import Sandbox

class Timing:
    def record(self, event):
        if event["op"] == "execution.end":
            print(event["status"], event["elapsedMs"])

box = Sandbox.create(plugins=[Timing()], logger=logging.getLogger("sandbox"))
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"

const box = Sandbox.create({
  logger: console,
  plugins: [{
    record(event) {
      if (event.op === "execution.end") console.log(event.elapsedMs)
    }
  }]
})
```
:::

`session.open`、`instance.open`、`execution.start`、`execution.end`、`session.close` 使用同一 `sandboxId`。执行事件增加 `callId`，结束时记录 `status` 和 `elapsedMs`。事件不包含脚本、文件正文或密钥。不要把机密写进自定义 ID。

## 自定义 Backend

实现 `open` 并为每个会话返回独立句柄。下面的示例仅回显调用类型，可用来联调应用层。它不会执行传入代码。

::: code-group
```python [Python]
from best_sandbox import CustomBackend, Sandbox

class Handle:
    async def run(self, frame, dispatch):
        return {"stdout": frame["kind"], "stderr": "", "exitCode": 0}

    async def close(self):
        pass

async def open_session(scope):
    return Handle()

box = Sandbox.create(backend=CustomBackend(open_session, supports_commands=False))
```
```ts [TypeScript]
import { CustomBackend, Sandbox } from "best-sandbox"

const backend = new CustomBackend(async (scope, signal) => ({
  instanceId: scope.sandboxId,
  async run(frame, dispatch, signal) {
    signal.throwIfAborted()
    return { stdout: frame.kind, stderr: "", exitCode: 0 }
  },
  async close() {}
}), false)
const box = Sandbox.create({ backend })
```
:::

`frame.protocol` 为 1。`code` 和 `kind` 描述任务，`trees` 按挂载名保存文件快照，文件内容采用 Base64，目录为 null。`writable` 标识可提交更改的卷。成功结果中的 `trees` 应包含相应卷的完整更新视图，未返回的卷保持原样。通过 `dispatch` 发起已注册命令与实时文件请求。每次调用完成后释放子进程与临时文件，关闭句柄时回收后端资源。
