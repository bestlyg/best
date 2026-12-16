<script setup>
import SequenceDiagram from "../.vitepress/theme/SequenceDiagram.vue"
</script>

# HttpVolume 远程文件

把经过审核的下载链接映射成只读文件。脚本可以读取 `input/catalog.csv`，实际网络请求由宿主发送。脚本不能通过文件路径指定任意 URL。

## 优势与限制

- **优势**　用一份路径映射就能把多个来源组织成只读目录。宿主负责发送 HTTP 请求，脚本可以沿用普通文件读取代码。
- **限制**　目录不会自动发现新文件。若源站不支持分段读取，打开远端大文件可能失败。同步模式会提前下载所有可见文件。
- **如何选择**　固定下载清单配合[按需挂载](./modes)适合抽取大文件的少数区间。需要按存储前缀列举时看 [OpenDAL](./opendal)，按业务权限实时列举时用[自定义卷](./custom)。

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

## 按需读取与一致性

假设 Linux 上通过 [FUSE](./fuse) 挂载了上面的 `/input`。脚本打开 `input/catalog.csv`，从头读取一小段。下图假设文件超过 256 KiB，源站支持 HEAD、范围读取和强 ETag，省略了系统预读和重复的元数据查询。

<SequenceDiagram
  title="首次读取一个尚未缓存的文件块"
  :actors="['脚本与 FUSE', '宿主 HTTP 卷', '源站']"
  :steps="[
    [1, 2, '查询文件信息'],
    [2, 3, 'HEAD 请求'],
    [3, 2, '文件大小与强 ETag', 'reply'],
    [2, 1, '返回文件大小', 'reply'],
    [1, 2, '读取文件开头'],
    [2, 3, 'Range 与 If-Match'],
    [3, 2, '206，首块 256 KiB', 'reply'],
    [2, 1, '返回所需的字节', 'reply'],
  ]"
/>

同一次执行中，后续读取如果命中缓存，宿主可以直接返回已有字节。脚本拿到的是文件内容，下载地址与请求头由宿主保管。

实时挂载通过 HEAD 查询大小。定位读取时，`read_range` 和 `readRange` 默认将请求对齐到 256 KiB，合并同一区间的并发请求。SDK 检查 206、Content-Range 和正文长度。源站返回强 ETag 时，每次后续下载携带 If-Match，版本变化会中止读取。没有强 ETag 的资源应使用不可变 URL，避免不同请求读到不同版本。

同一次执行内所有实时卷共用 16 MiB 默认缓存，宿主共享上限默认为 128 MiB。固定版本保留到执行结束，普通文件块与目录索引按最近使用时间淘汰。详见[缓存与 I/O 限制](./budgets)。下一次执行重新查询元数据。宿主直接调用范围读取时，每次先核对版本，仅复用具有相同强 ETag 的内容。映射表的其他文件不会因为一次范围请求而下载。

源站不支持 HEAD 时，打开文件可能需要先 GET 确定大小。源站忽略 Range 并返回 200 时，默认仅对不超过 8 MiB 的文件允许整读。大文件请提供 HEAD 和标准 Range 响应。操作系统会预读，实际请求字节数可能大于脚本读取量。[同步模式](./sync)仍需提前下载可见文件。
