# HttpVolume 远程文件

把经过审核的下载链接映射成只读文件。脚本可以读取 `input/catalog.csv`，实际网络请求由宿主发送。脚本不能通过文件路径指定任意 URL。

## 绑定地址和请求头

下面只创建映射，不发起下载。`example.org` 是占位域名，运行读取前请换成应用受信的实际端点。

::: code-group
```python [Python]
from best_sandbox import HttpVolume
volume = HttpVolume(
    {"catalog.csv": "https://example.org/catalog.csv"},
    headers={"Accept": "text/csv"},
)
mounts = {"/input": volume}
```
```ts [TypeScript]
import { HttpVolume } from "best-sandbox"
const volume = new HttpVolume(
  { "catalog.csv": "https://example.org/catalog.csv" },
  { headers: { Accept: "text/csv" } }
)
const mounts = { "/input": volume }
```
:::

在 Python 中使用 `box.spawn(mounts=mounts)`，在 TypeScript 中使用 `await box.spawn({ mounts })`。打开会话后先列举 `/input` 确认文件名，再调用 `download("/input/catalog.csv")` 检查宿主能否取到内容。目录列举来自映射，列举成功无法证明源站可访问。

## 网络与授权

只接受 HTTP 或 HTTPS，客户端拒绝自动跟随重定向，读取设置了 20 秒超时。生产环境建议使用 HTTPS。请求头会用于该卷配置的地址，多个来源需要不同凭据时拆成不同卷。不要将用户自由输入的 URL 和受信请求头组合。

## 什么时候会反复下载

macOS 默认的 [WebDAV](./webdav) 与 Windows 的 [ProjFS](../backend/projfs) 会在目录或文件元数据查询时尝试 HEAD。读取文件时，SDK 在一次脚本执行中缓存最近读取的整个文件，多个读取块可以复用它。

同步模式在执行前读取可见文件。FUSE 模式下默认的 `stat` 和范围读取可能分别触发整文件下载。大文件、按请求计费的接口或需要一致快照的数据源，宜先在宿主缓存后挂载，或者用[自定义卷](./custom)实现元数据查询和范围读取。
