# MemoryVolume 内存卷

适合用几份小文件向脚本传递请求参数、测试样本和已脱敏的数据。构造时传入相对路径到文本或字节的映射。文本采用 UTF-8，SDK 根据路径建立父目录。

## 优势与限制

- **优势**　可以直接把当前请求里的字典转成目录树。每次创建新对象，测试用例就能从相同的输入独立开始。
- **限制**　所有正文都留在宿主进程中。并发任务各自保存大文件会增加内存占用，复用可写对象又会共享修改。
- **如何选择**　需要隔离的少量输入用独立内存卷。要重启后继续编辑，用[目录卷](./directory)。已有大文件下载地址时，可用 [HTTP 卷](./http)按需读取。

## 准备一批输入

::: code-group
```python [Python]
from best_sandbox import MemoryVolume
source = MemoryVolume({"sales/q1.csv": "amount\n42\n", "unit": "CNY"})
async with box.spawn(mounts={"/input": source}) as s:
    print(await s.listdir("/input"))
    print(await s.read_file("/input/sales/q1.csv"))
```
```ts [TypeScript]
import { MemoryVolume } from "best-sandbox"
const source = new MemoryVolume({ "sales/q1.csv": "amount\n42\n", unit: "CNY" })
const s = await box.spawn({ mounts: { "/input": source } })
try {
  console.log(await s.listDir("/input"))
  console.log(await s.readFile("/input/sales/q1.csv"))
} finally { await s.close() }
```
:::

使用已有的 [box](../concepts/sandbox) 运行。根目录返回 `sales/` 与 `unit`，CSV 的数据行为 `42`。同一名称不能既是文件又是目录。例如同时声明 `sales` 与 `sales/q1.csv` 会失败。

## 共享的范围取决于对象

手动创建的内存卷默认只读。要保存修改，传入所需的[卷能力](./capabilities)。同一进程中将同一个可写实例传给多个会话会共享修改。需要隔离时为每个任务创建新对象。默认工作区已经这样处理。

## 版本和容量

文件内容的 SHA-256 摘要用作版本。若另一个调用已修改内容，用旧版本提交会冲突。新建嵌套文件前要确保父目录已存在。进程结束会丢失内存中的修改，重要结果应[归档](../concepts/archive)或写入持久卷。
