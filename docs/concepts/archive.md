# Archive 归档工作区

需要把一轮任务的产物交给用户下载时，在最后一次执行成功后调用 `archive()`。它生成当前会话可见工作区的 ZIP 字节，宿主负责命名、鉴权、保存和过期删除。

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

## 一致性与恢复

先等待当前脚本及并发写入完成。归档从卷中读取当前可见的内容，不会替你等待执行队列。遍历受同步视图的条目数和字节上限约束，整个 ZIP 在内存生成。

建议用 [snapshots 存储键](./storage)组织每一轮的归档。恢复时在宿主校验文件名、大小和归属，再通过[文件 API](./files)把选中的文件写入新会话。相同的逻辑会话 ID 不会触发自动解压。
