# DirectoryVolume 目录卷

当应用已有一份本地数据，或希望在重启后继续使用上轮成果时，用专用目录创建卷。宿主 API 直接访问该目录，脚本执行时使用隔离的[同步视图](./sync)。

## 挂载只读目录

在受信目录下预先建立 `data` 并放入 `sales.csv`。使用现有 [box](../concepts/sandbox) 做一次读取验证。

::: code-group
```python [Python]
from best_sandbox import DirectoryVolume, Mount
source = DirectoryVolume("data")
async with box.spawn(mounts=[Mount("/input", source)]) as s:
    print(await s.listdir("/input"))
```
```ts [TypeScript]
import { DirectoryVolume, Mount } from "best-sandbox"
const source = new DirectoryVolume("data")
const s = await box.spawn({ mounts: [new Mount("/input", source)] })
try { console.log(await s.listDir("/input")) }
finally { await s.close() }
```
:::

## 持久化工作区

需要将结果写回磁盘时，为该用户创建独立目录，显式设置 `VolumeCapabilities.read_write()` 或 `readWrite()`，再把卷挂到本次会话的 `/workspace`。完整双端代码见[工作区示例](../concepts/workspace#让下一轮读到本轮成果)。

宿主文件 API 的写入直接反映到目录。脚本修改在退出成功后才提交。若其他进程同时编辑同一文件，可能产生版本冲突，先保存冲突信息，再根据业务规则合并或重新执行。

## 部署检查

1. 目录必须已存在。禁止挂载文件系统根目录，避免选择用户主目录或包含凭据的目录。
2. 在应用控制下选择物理路径。卷拒绝子路径上的符号链接，列举时也会拒绝异常文件类型。
3. 防止其他进程在执行过程中替换目录项。版本校验不能抵御恶意的文件系统竞态。
4. 有大量无关文件时，先准备小型专用目录。即使开启 FUSE，目录卷仍需按同步视图的容量限制准备数据。
