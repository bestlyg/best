<script setup>
import DecisionDiagram from "../.vitepress/theme/DecisionDiagram.vue"
</script>

# 实例池与复用

Cube 和 E2B 可以在连续任务之间保留同一台空闲 VM，以降低下一轮启动耗时。直接使用云后端时，一台实例同时只给一个会话使用。多进程共享容量时可启动[独立管理器](#manager)。应用每次打开的会话仍有独立的默认工作区。

## 优势与限制

- **按会话释放**　Cube 和 E2B 直接使用时默认在会话关闭后销毁实例。适合任务稀疏或要求每次分配新 VM 的场景，代价是下次任务要重新等待实例就绪。
- **单进程复用**　同一后端对象可为同一身份和版本保留空闲 VM，减少连续任务的冷启动。空闲期间仍占配额，多个进程各自建池也无法统一控制总量。
- **跨进程管理**　[ManagedBackend](#manager) 让多个受信 Worker 共用容量上限，凭据集中在管理器。代价是多一个需要运行和监控的进程。管理器断开会影响关联租约，同实例上的并发任务还会竞争算力。

例如，四个 Worker 各自设置 `max_instances = 2`，合计最多可申请八台 VM。若整个服务只能使用两台，四个 Worker 都接入同一个上限为 2 的管理器。管理器负责租约与回收，脚本隔离和文件挂载能力仍由底层后端提供。

## 单进程后端参数

| Python / TypeScript | 默认值 | 可选范围 | 影响 |
|---|---|---|---|
| `max_instances` / `maxInstances` | 4 | 1–128 的整数 | 单个后端对象管理的实例总量 |
| `idle_seconds` / `idleSeconds` | 0 | 0–600 的整数秒 | 0 表示按次销毁，正值允许空闲保留 |

池以[存储根键](../concepts/storage)区分候选实例。不同后端对象、不同进程不共享实例池。隔离键与版本相同即可在不同逻辑会话之间复用。任一项不同，即使 `sessionId` 一致也会分别分配实例。不要在不同安全域间共享后端或依赖池本身完成业务鉴权。

## 一次复用的过程

下图适用于直接使用 Cube 或 E2B 的单进程实例池。关闭会话时决定本次 VM 的去向，下一次申请时再用隔离键与版本匹配候选实例。

<DecisionDiagram
  title="会话关闭后，这台 VM 会保留吗？"
  :steps="[
    ['启用空闲保留？', '否', '默认请求销毁', '是'],
    ['实例可用且该键下没有空闲 VM？', '否', '请求销毁本次 VM', '是'],
    ['续期成功且仍有空位？', '否', '请求销毁本次 VM', '是'],
  ]"
  end="放入空闲池并计时"
/>

空闲期间仍占用一个实例名额。保留期满或后端关闭时，后端请求销毁空闲 VM。池满时，新任务也可能触发提前回收。下面的例子展示了两个会话如何先后使用同一实例。

1. 打开会话 A，首次执行时分配 VM。记录 `sandboxId` 与 `instanceId`。
2. A 结束，后端续期并保留符合条件的实例。同一身份最多保留一个空闲实例，同时结束的多余实例会被销毁。
3. 相同身份的 B 在保留期内开始执行，可能拿到相同 `instanceId`，但 `sandboxId`、工作区和本轮回调上下文已经改变。
4. 应用退出前关闭会话，再调用 `box.close()` 释放尚未到期的空闲实例。

## 容量不足怎么办

容量包含正在使用和池中保留的实例。新任务申请资源时后端可以先回收空闲实例。如果仍无容量，会报 `Instance capacity exhausted`。应用应在提交任务前限制并发，不能假定实例池会自动排队。

先用 `max_instances = 1` 和 `idle_seconds = 30` 运行[复用探针](../testing#核对云端实例复用)，再根据实际并发与冷启动耗时调整。若要保留成果，另行配置[持久工作区](../concepts/workspace)。

## 多进程共用一个管理器 {#manager}

多个 Python 和 Node Worker 可以把实例申请交给同一个 [InstanceManager](../api/python/instancemanager)。管理器只接受本机受信进程通过 Unix 套接字连接。云端凭据、实例续期与销毁都留在管理器进程。客户端继续管理自己的 Volume、命令、资源预算、文件版本和提交策略。

在 Linux 或 macOS 上先准备一个仅当前用户可访问的目录。以下配置使用 Linux 本地后端，方便在无云凭据的机器上验证整个流程。

```toml
[backend]
type = "linux"

[backend.linux]
volume_mode = "sync"
```

将文件保存为 sandbox.toml，在仓库根目录启动服务。

```sh
mkdir -p -m 700 "$HOME/.best-sandbox"
uv run --locked python -m best_sandbox serve --config sandbox.toml \
  --socket "$HOME/.best-sandbox/pool.sock" \
  --max-instances 4 --max-leases 2 --idle-seconds 30 --lease-seconds 30
```

也可使用 [Cube](./cube) 或 [E2B](./e2b) 配置。云后端自身的 `idle_seconds` 设为 0，`max_instances` 至少与管理器相同。服务只从配置选取后端。Worker 应在创建自己的 Sandbox 时加载受信策略。两端的卷模式要一致。

::: code-group
```python [Python]
from pathlib import Path
from best_sandbox import ManagedBackend, Sandbox

client = ManagedBackend(Path.home() / ".best-sandbox/pool.sock", volume_mode="sync")
box = Sandbox.create(backend=client, identity="reports", workspace_mode="incremental")
```
```ts [TypeScript]
import { homedir } from "node:os"
import { join } from "node:path"
import { ManagedBackend, Sandbox } from "best-sandbox"

const client = new ManagedBackend(join(homedir(), ".best-sandbox/pool.sock"), "sync")
const box = Sandbox.create({ backend: client, identity: "reports", workspaceMode: "incremental" })
```
:::

照常使用 `box.spawn()`。执行过程中用 `await client.status()` 查看 `instanceId`、`leases` 和 `retired`。关闭会话释放租约，关闭客户端不会关闭其他进程的租约。通过 SIGTERM 或 SIGINT 关闭管理器。直接使用 Python API 时，在 `await manager.start()` 之后用 `finally` 保证调用 `await manager.close()`。

| 管理器参数 | 默认值 | 约束 |
| --- | --- | --- |
| `max_instances` | 4 | 1–128。包括活动、空闲和正在退役的实例 |
| `max_leases` | 1 | 1–128。大于 1 时只允许同一身份和版本共用实例，每个会话仍有独立的工作区、命令回调和 Runner |
| `idle_seconds` | 30 | 0–600。最后一个租约释放后开始计时，0 表示立即销毁 |
| `lease_seconds` | 30 | 3–600。客户端每隔三分之一周期发一次心跳。连接断开或租约过期会中断执行 |

### 授权和异常恢复

- 由受信应用根据授权域生成身份键。即使工作区彼此独立，同实例仍共享算力和故障范围。不同信任域使用不同键。业务系统应在每次申请前校验当前授权。
- 递增 `SandboxIdentity.version` 或在管理器进程调用 `await manager.revoke(identity)` 断开旧版本的连接。管理器运行期间拒绝旧版重新申请。应用持久化授权代次，重启后继续校验。旧租约释放前可能短暂占用容量。
- 连接断开时，管理器终止本次执行，清理私有缓存，停止向该实例发放新租约。其他有效租约结束后销毁实例。未收到完整结果时不要重放脚本，命令回调可能已产生外部副作用。
- 同一个套接字只允许一个管理器持有。重启时保留相同私有目录、`.owner` 文件和云端配置。管理器先核对元数据，只回收匹配自身标记的遗留实例，再接受连接。查询失败时启动失败。
- 套接字目录权限为 0700，套接字为 0600。能访问它的进程可以提交受信执行请求。跨机器接入时，应用负责认证、授权、加密和限流。不要把套接字开放给浏览器、模型或未经授权的客户端。参见[代理传输](../concepts/protocol#relay)。
