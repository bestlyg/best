# 隔离边界

先判断脚本来自哪里、可以读取哪些数据、能触发哪些宿主操作。处理对抗性代码时，建议用专用低权限账户和一次性 VM，独立限制资源和网络。项目尚未经过独立安全审计。

## 哪一层控制什么

| 边界 | SDK 或内置运行时处理 | 应用与部署方负责 |
|---|---|---|
| 身份 | 按传入的身份生成作用域和存储键 | 在打开会话前鉴权，禁止模型指定其他用户的身份 |
| 文件 | 根据挂载、能力和拒绝规则过滤视图，提交时检查修改 | 只挂载授权数据，防止其他进程并发替换宿主目录项 |
| 进程 | 为脚本构造新环境，按后端选择隔离方式 | 信任并审查解释器与镜像，限制 CPU、内存、进程数和磁盘 |
| 网络 | 内置后端只接受最终为 `deny` 的脚本网络策略 | 独立限制来宾出站与入站，使用 TLS，验证 SSH 主机身份 |
| 宿主回调 | 按注册名称分派命令，并提供当前 Scope | 校验参数与权限，控制返回字段，保护日志与密钥 |

## 文件的可见性与持久化

例如脚本需要一份报表，把报表放在单独的只读[输入卷](../volumes/memory)，把输出留在默认工作区。若使用宿主目录，为每个授权范围选择独立的私有目录。文件版本可以检测内容变化，无法消除恶意并发替换文件的风险。

[权限](./permissions)只对后续访问生效，无法收回程序已读入的数据。在可写目录中成功创建临时文件后，同步回写仍可能因策略而被拒绝。同步模式逐项提交，实时模式在执行期间就可能写入。脚本取消后应先核对外部状态，再决定是否重试。

## 宿主回调会扩大可访问范围

禁网脚本也可以请求已经注册的 [Command](../plugins/command)。如果命令会访问外部服务，应由宿主根据已认证身份和固定操作选择目标，限制输出与调用次数。仅应用需要的能力可以留在 [Service](../plugins/service)。观测插件应避免采集源码、凭据、原始输出和私有路径。

## 部署前验证

1. 用两个不同身份打开会话，测试输入目录、工作区和[空闲实例](../backend/pool)的复用边界。确认解释器目录和来宾镜像中没有无关的私人文件。
2. 验证未授权的路径无法读取，受保护的文件没有被写回。检查另一个会话能否看到已关闭会话留下的数据。
3. 测试失败、超时和取消。检查后台进程与临时文件是否清理，并到控制面核对资源释放。输出长度限制只控制返回数据量。
4. 对照[后端选型](../backends)和[实机验证范围](../testing#本版验证范围)检查目标机器。本地 Seatbelt 与 Bubblewrap 共享宿主内核，远端来宾需要预先配置隔离设施。

## 资源限制

由宿主在创建沙箱时指定预算。也可在第一份 [sandbox.toml](../toml/sandbox#limits) 中使用 `[limits]`，其他配置层不能修改。所有值都是正整数，省略的操作系统限制沿用平台默认值。平台无法兑现显式设置时，Runner 会拒绝启动。自定义后端必须自行实现相应限制。

::: code-group
```python [Python]
from best_sandbox import ResourceLimits, Sandbox

box = Sandbox.create(limits=ResourceLimits(
    timeout=30, output_bytes=65536, cpu_seconds=10, workspace_bytes=16 << 20,
))
```
```ts [TypeScript]
import { Sandbox, type ResourceLimits } from "best-sandbox"

const limits: ResourceLimits = {
  timeout: 30, outputBytes: 65536, cpuSeconds: 10, workspaceBytes: 16 << 20,
}
const box = Sandbox.create({ limits })
```
:::

| 范围 | 约束与平台差异 |
|---|---|
| `timeout` 和 `output_bytes` | 两端取每次请求与宿主上限的较小值。前者以秒为单位，后者合计 stdout 和 stderr 的 UTF-8 字节数 |
| `cpu_seconds` | Unix 和 Docker 使用 RLIMIT_CPU。Windows 使用 Job Object 的单进程用户态 CPU 时间。创建多个进程时各自计时 |
| `memory_bytes` | Linux 限制单进程虚拟地址空间。Node.js 等运行时可能为堆预留较大空间。Docker 限制容器内存，Windows 限制作业提交内存。macOS 不支持 |
| `processes` | Linux 的 RLIMIT_NPROC 按真实用户共享，可能受该用户其他进程影响，特权用户可能豁免。Docker 使用 PID 限制，Windows 使用作业活动进程上限。macOS 不支持 |
| `file_bytes` | Unix 和 Docker 对脚本写入的单个普通文件设置 RLIMIT_FSIZE。Windows 原生后端不支持 |
| `scratch_bytes` | 控制 Docker 或支持 `--size` 的 Bubblewrap 的 /tmp 文件系统容量。其他平台拒绝此项 |
| `files` 与 `workspace_bytes` | 在准备和收集 /workspace 时检查条目数与正文总量，超限不提交。这两项不限制脚本运行期间的瞬时磁盘占用 |

若需要整个任务的硬配额，部署方还应隔离执行用户、设置容器或虚拟机资源上限，并给运行目录配置文件系统配额。不能只凭一次返回值判断限制生效，建议在目标环境中分别执行内存分配、长计算、超限写文件与取消测试。
