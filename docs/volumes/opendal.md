# OpenDALVolume 对象存储

[Apache OpenDAL](https://github.com/apache/opendal) 为多个存储服务提供统一的读写接口。`OpenDALVolume` 在宿主加载官方绑定。脚本使用普通文件路径，无需安装 OpenDAL，也无需取得存储凭据。内置内存卷和目录卷可以继续单独使用。

## 优势与限制

- **优势**　宿主配置一次存储前缀，脚本即可按目录读取对象。后续进程也能从持久服务中打开归档。
- **限制**　Python 和 Node 需要各自的本机绑定。写入依赖服务支持条件操作，适配器未开放删除、改名和移除目录。`memory` 服务只保留进程内数据。
- **如何选择**　保存多轮成果时给每份归档一个新名字，只开放创建能力。需要频繁移动文件的项目可以先在[工作区](../concepts/workspace)编辑，确认后再上传。

## 安装可选依赖

::: code-group
```sh [Python · uv]
uv add 'best-sandbox[opendal]'
```
```sh [Node · pnpm]
pnpm add best-sandbox opendal@^0.50.0
```
:::

绑定包含本机二进制依赖，在运行 SDK 的平台安装。Python 使用 OpenDAL 0.48.x，Node 使用 0.50.x。不同绑定、服务和配置开放的操作可能不同。

## 在本机试读写

下面调用 OpenDAL 的 `memory` 服务，不需要云账号。示例只允许新建文件。同一路径重复写入会触发版本冲突。

::: code-group
```python [Python]
from best_sandbox import OpenDALVolume, VirtualFileSystem, VolumeCapabilities

volume = OpenDALVolume("memory", capabilities=VolumeCapabilities(create=True))
fs = VirtualFileSystem()
fs.mount("/store", volume)
await fs.write_file("/store/answer.txt", "42", exclusive=True)
print(await fs.read_file("/store/answer.txt"))  # 42
```
```ts [TypeScript]
import { OpenDALVolume, VirtualFileSystem, VolumeCapabilities } from "best-sandbox"

const volume = new OpenDALVolume("memory", {}, {
  capabilities: new VolumeCapabilities({ create: true })
})
const fs = new VirtualFileSystem()
fs.mount("/store", volume)
await fs.writeFile("/store/answer.txt", "42", { exclusive: true })
console.log(await fs.readFile("/store/answer.txt")) // 42
```
:::

## 把项目保存为单个对象

沿用上面的 `fs`，在[已有的 box](../advanced#用一个最小会话运行各页示例) 中先保存一个可执行项目，再开新会话验证恢复效果。`/store` 只在宿主可见，运行脚本时不必挂载保存快照的卷。

::: code-group
```python [Python]
async with box.spawn() as first:
    await first.write_file("/workspace/main.sh", "echo 42")
    await fs.upload("/store/run-1.zip", await first.snapshot(), exclusive=True)

async with box.spawn() as second:
    await second.restore(await fs.download("/store/run-1.zip"))
    result = await second.run_file("/workspace/main.sh")
    if result.exit_code:
        raise RuntimeError(result.stderr)
    print(result.stdout.strip())
```
```ts [TypeScript]
const first = await box.spawn()
try {
  await first.writeFile("/workspace/main.sh", "echo 42")
  await fs.upload("/store/run-1.zip", await first.snapshot(), { exclusive: true })
} finally { await first.close() }

const second = await box.spawn()
try {
  await second.restore(await fs.download("/store/run-1.zip"))
  const result = await second.runFile("/workspace/main.sh")
  if (result.exitCode) throw Error(result.stderr)
  console.log(result.stdout.trim())
} finally { await second.close() }
```
:::

此处的 `memory` 只在当前宿主进程里有效。换成支持条件新建的 S3 或 OSS 卷后，后续进程可以用相同的存储配置读回 ZIP。生产环境按[存储键](../concepts/storage)选择任务独占的前缀，每次保存使用新文件名。通过文件 API 上传时，ZIP 本身受 64 MiB 的单文件限制。通过[同步视图](./sync)运行时，单卷正文合计最多 32 MiB。

## 把 S3 的项目目录挂到 /src

下面假定应用已经提供受信的 `bucket`、`region` 和该任务独享的 `prefix`，凭据由宿主侧的凭据链提供。前缀中已有 `main.sh`，文件内容为 `echo 42`。使用[已有的 box](../advanced#用一个最小会话运行各页示例)，并确保后端能访问服务卷。首次接入时可显式选择 [Sync](./sync)。

::: code-group
```python [Python]
from best_sandbox import OpenDALVolume

src = OpenDALVolume("s3", {"bucket": bucket, "region": region, "root": prefix})
async with box.spawn(mounts={"/src": src}) as s:
    result = await s.run_file("/src/main.sh")
    if result.exit_code:
        raise RuntimeError(result.stderr)
    print(result.stdout.strip())
```
```ts [TypeScript]
import { OpenDALVolume } from "best-sandbox"

const src = new OpenDALVolume("s3", { bucket, region, root: prefix })
const s = await box.spawn({ mounts: { "/src": src } })
try {
  const result = await s.runFile("/src/main.sh")
  if (result.exitCode) throw Error(result.stderr)
  console.log(result.stdout.trim())
} finally { await s.close() }
```
:::

默认挂载只读。不要把整个存储桶交给脚本。使用受限账号和专用 `root`，由宿主决定服务名与选项。SDK 只向 Runner 传递授权的文件视图或文件回调。执行端禁网不妨碍宿主访问存储服务。

## 为不同数据选择写入能力

| 需求 | 显式授权 | 存储服务必须支持 |
|---|---|---|
| 浏览已有项目 | 默认的读和列目录 | `stat`、`read`、`list` |
| 每次保存新的文件 | `create` | 仅当目标不存在时写入 |
| 修改已有源码 | `write` | 稳定的 ETag 和按 ETag 条件读写 |
| 保存嵌套目录 | `mkdir` | 创建目录或目录标记 |

构造时会检查服务声明的能力。当前适配器未开放删除、重命名和移除目录，直接传入全部读写能力会失败。只授予任务需要的操作。例如 S3 项目需要新建和修改文件、创建目录时，可传 `VolumeCapabilities(create=True, write=True, mkdir=True)` 或 `new VolumeCapabilities({ create: true, write: true, mkdir: true })`。将卷在 `spawn` 时挂到 `/workspace`，即可按[工作区规则](../concepts/workspace)同步。需要自由删除和重命名时，建议用内存工作区编辑，再把每次的 ZIP 以新名字存入对象存储。

覆盖请求使用旧 ETag 做条件检查。并发修改会触发冲突，重新读取当前内容并合并后再试。Python 绑定写入后还要读回确认版本。若写后验证失败，目标可能已更新，应先检查远端状态。多文件回写没有整批事务保证。当前测试使用真实绑定连接本地模拟的 S3 服务，目标云账户的策略和服务兼容性需要单独验证。

[Sync](./sync) 会遍历授权前缀，适合小型项目。大目录只读少量文件时可使用 [FUSE](./fuse)，适配器会查询大小并按范围读取。不要依赖对象存储的空目录语义，卷内文件名也应避免首尾空白。宿主本地目录建议使用会检查符号链接的 [DirectoryVolume](./directory)。

完整参数见 [Python API](../api/python/opendalvolume) 和 [TypeScript API](../api/typescript/opendalvolume)。
