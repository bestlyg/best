# WebDAV 按需读取

在 macOS 上，把只读服务卷挂到 `/assets`，Bash、Python 和 Node.js 就能用普通的文件操作读取它。默认配置使用系统自带的 `/sbin/mount_webdav`。无需安装 macFUSE、手动创建挂载点或授予脚本网络权限。

## 优势与限制

- **优势**　适合给 Mac 上的分析脚本提供大型只读目录。系统客户端可按访问请求取文件，应用无需先把整个目录下载到工作区。
- **限制**　客户端会查询元数据，也可能预读正文。系统必须允许回环监听和挂载。可写服务卷仍受同步容量限制。
- **如何选择**　普通 Mac 优先用默认模式。设备策略禁止 WebDAV 且已部署 macFUSE 时可选 [FUSE](./fuse)。小目录或必须延后写回时用[同步模式](./sync)。

## 先用本地数据验证

下面的程序不需要外部服务。在 macOS 上从本地构建的 SDK 运行，预期输出为 `42`。只有读取脚本使用的文件才需要取回对应的正文。

::: code-group
```python [Python]
import asyncio
from best_sandbox import MemoryVolume, Sandbox

async def main():
    box = Sandbox.create(mounts={
        "/assets": MemoryVolume({"rates/today.txt": "42", "unused.txt": "0"})
    })
    try:
        async with box.spawn() as session:
            result = await session.bash("cat assets/rates/today.txt")
            if result.exit_code:
                raise RuntimeError(result.stderr)
            print(result.stdout)
    finally:
        await box.close()

asyncio.run(main())
```
```ts [TypeScript]
import { MemoryVolume, Sandbox } from "best-sandbox"

const box = Sandbox.create({
  mounts: { "/assets": new MemoryVolume({ "rates/today.txt": "42", "unused.txt": "0" }) }
})
try {
  const session = await box.spawn()
  const result = await session.ts(`
    import { readFileSync } from "node:fs"
    console.log(readFileSync("assets/rates/today.txt", "utf8"))
  `)
  if (result.exitCode) throw new Error(result.stderr)
  console.log(result.stdout.trim())
} finally {
  await box.close()
}
```
:::

宿主 API 使用逻辑路径 `/assets/rates/today.txt`。macOS Seatbelt 保留了系统根目录，因此脚本应从执行目录读取 `assets/rates/today.txt`。脚本若需要绝对路径，可在切换目录前用 `$PWD/assets` 或 Python 的 `Path("assets").resolve()`。

## 接入 HTTP 数据源

把示例中的卷替换为 [HttpVolume](./http)，为每个文件指定受信的 HTTP 下载地址。源站只需提供普通 HTTP 接口。业务目录和文件名动态变化时，可以实现[自定义卷](./custom)。

| 脚本操作 | 系统客户端可能发出的请求 | SDK 的行为 |
| --- | --- | --- |
| `ls assets` | `PROPFIND` | 列出允许访问的名字。内存卷直接提供大小，HTTP 卷可以向源站发送 HEAD 请求。直接查询文件大小时也会优先使用 HEAD |
| `cat assets/report.csv` | `GET` | 按挂载表解析文件，通过宿主回调读取内容 |
| 定位到文件中间再读 | `GET` 或携带 `Range` 的 `GET` | Runner 支持单段字节范围，系统客户端可能同时预读文件 |
| 写入只读挂载点 | 系统拒绝写入 | 不向卷发送修改请求 |

目录列表需要大小时，自定义卷应实现不下载正文的 `stat`。如果没有元数据或源站不支持 HEAD，系统目录列表可能暂时显示为 0 字节。直接打开时仍会请求文件。[HTTP 卷](./http)支持 HEAD 和分块 Range 请求，同一次执行内所有实时卷默认共享 [16 MiB 缓存](./budgets)。

内置 WebDAV 不保证精确的源站下载字节数。需要处理大文件时，优先使用实现了高效元数据和范围读取的卷，按需选择 [FUSE](./fuse)。

## 哪些卷会实际挂载

| 卷 | 默认行为 |
| --- | --- |
| 允许读取、列举且没有有效写权限的服务卷 | WebDAV 只读挂载 |
| 可写服务卷 | [Sync](./sync) 暂存，脚本成功后按权限和版本校验回写 |
| 私有工作区、DirectoryVolume | 默认 Sync，工作区还可用[增量传输](../concepts/workspace#传输与提交) |
| 禁止读取的路径 | 按会话策略过滤，不通过 WebDAV 暴露内容 |

只有执行脚本且存在符合条件的卷时才会启动本地服务。直接在宿主调用 `read_file` 或 `readFile` 不会挂载。相同会话中的不同脚本调用也会重新挂载，WebDAV 适合在一次脚本中完成一批读取。

## 隔离与排错

Runner 给每个实时卷分配独立的回环地址端口和随机路径，在首次握手时设置临时 Cookie。源站 URL、授权头和业务凭据保留在宿主 SDK 中。脚本仍受 Seatbelt 限制。运行结束、超时或取消时，Runner 会卸载卷并关闭监听。强制杀死 Runner 可能留下失效的系统挂载点。

挂载失败时先检查 `/sbin/mount_webdav` 是否可用，以及执行账户是否允许挂载。默认模式不会在失败后自动下载整个卷。若受管理设备禁用 WebDAV，可显式[切换同步模式](../backend/macos#切换挂载方式)。用[实机测试](../testing#macos-webdav)检查挂载、权限和清理。
