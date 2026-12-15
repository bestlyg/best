# MicroVM 与 OpenSSH

此后端通过 OpenSSH 连接已部署的 Linux 来宾机。Firecracker 或 Cloud Hypervisor 实例的启动、快照、磁盘、网络和最终销毁由基础设施管理。SDK 负责在来宾机中打开任务、投递工作区、运行 Bubblewrap 并回传结果。仅使用受信 SSH 配置和预登记主机密钥，不转发 SSH agent。可通过 SSH 配置别名指定用户、端口和密钥。

## 配置连接

::: code-group
```python [Python]
from best_sandbox import MicroVMBackend
backend = MicroVMBackend("sandbox-vm")
```
```ts [TypeScript]
import { MicroVMBackend } from "best-sandbox"
const backend = new MicroVMBackend("sandbox-vm")
```
```toml [TOML]
[backend]
type = "microvm"

[backend.microvm]
host = "sandbox-vm"
port = 22
volume_mode = "sync"
```
:::

`host` 可以是 OpenSSH 配置中的主机别名。指定身份文件时，使用 `identity_file` 或 `identityFile`，路径指向宿主受信文件。不要把私钥内容放在 TOML 或挂载卷里。

## 验证预置来宾

在运行 SDK 的同一账户下确认非交互登录成功。来宾的 PATH 应提供同版本的 `best-sandbox-runner`、所选解释器、Bash 和 [Bubblewrap](./linux)。默认使用同步卷，只有在来宾满足挂载条件时才切换到 `fuse`。

用[真实后端探针](../testing#在指定后端运行)验证两次脚本执行和文件传递。主机密钥不匹配时应由基础设施负责人确认变更。保持严格校验，避免将 SSH agent 转发给来宾。

## 生命周期边界

关闭会话会结束此次 SDK 使用的执行句柄，已预置的虚拟机仍存在。此后端提供的实例标识源于会话，不代表云平台的机器 ID。需要按任务创建和销毁 VM 时，在[自定义后端](./custom)中接入自己的调度器。
