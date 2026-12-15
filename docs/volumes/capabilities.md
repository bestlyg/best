# VolumeCapabilities 卷能力

卷能力定义提供方愿意开放的操作。默认只读且允许列目录。对固定的计划表，可以只允许覆盖已有文件，同时禁止创建和删除。

## 八种操作

| 能力 | 触发条件 |
|---|---|
| `read` | 读取已知文件内容 |
| `listdir` / `listDir` | 列出直接子项，构建同步视图时也需要 |
| `write` | 覆盖已有文件，要求版本可用 |
| `create` | 创建不存在的文件 |
| `delete` | 删除文件 |
| `rename` | 同一挂载下改名或移动 |
| `mkdir` | 创建目录 |
| `rmdir` | 删除空目录 |

## 只允许更新原文件

::: code-group
```python [Python]
from best_sandbox import MemoryVolume, VolumeCapabilities
caps = VolumeCapabilities(write=True)
volume = MemoryVolume({"plan.txt": "v1"}, capabilities=caps)
async with box.spawn(mounts={"/plans": volume}) as s:
    await s.write_file("/plans/plan.txt", "v2")
    print(await s.read_file("/plans/plan.txt"))
```
```ts [TypeScript]
import { MemoryVolume, VolumeCapabilities } from "best-sandbox"
import type { VolumeCapability, VolumeOptions } from "best-sandbox"

const operation: VolumeCapability = "write"
const options: VolumeOptions = {
  capabilities: new VolumeCapabilities({ [operation]: true }),
}
const volume = new MemoryVolume({ "plan.txt": "v1" }, options)
const s = await box.spawn({ mounts: { "/plans": volume } })
try {
  await s.writeFile("/plans/plan.txt", "v2")
  console.log(await s.readFile("/plans/plan.txt"))
} finally { await s.close() }
```
:::

在已有 [box](../concepts/sandbox) 上运行，预期读到 `v2`。将写入路径改成 `/plans/new.txt`，会因为缺少 `create` 被拒绝。传 `exclusive` 也需要创建能力。

在 TypeScript 中，[VolumeCapability](../api/typescript/volumecapability) 是一个操作名，如 `"write"`。[VolumeCapabilities](../api/typescript/volumecapabilities) 保存每项操作是否允许。[VolumeOptions](../api/typescript/volumeoptions) 是传给卷构造器的选项，其中的 `capabilities` 接收这个能力集合。

## 容易混淆的权限

`writable` 表示至少开放了一项修改能力。它不能说明文件是否允许删除。同步脚本中的改名在结果树中可能表现为新建目标和删除源文件，会分别校验这两项能力。需要明确使用 `rename` 权限时，调用会话的 `rename` 方法。

完全开放的卷可以使用 `read_write()` 或 `readWrite()`。会话仍受[路径权限](../concepts/permissions)约束。
