<script setup>
import SequenceDiagram from "../.vitepress/theme/SequenceDiagram.vue"
</script>

# Cube 虚拟机

Cube 后端使用 E2B 协议申请虚拟机。控制面负责实例创建、续期和删除，来宾入口负责运行命令和传递回调。两条链路应分别验证。

## 优势与限制

- **优势**　部署方可以分别管理实例分配和私有来宾访问。脚本在 VM 内通过 FUSE 读取宿主授权的数据，源站凭据留在宿主。适合已有 Cube 环境、输入目录大而每次只用少量文件的任务。
- **限制**　申请到实例后还需要流量令牌、可访问的来宾入口和就绪的模板。每次远端回调都要经过网络，密集的小文件读取可能比一次同步耗时更长。空闲保留也会占用配额。
- **如何选择**　小批量输入先用 `sync`，再用同一批任务测量 FUSE 的传输字节和总耗时。已有标准 E2B 模板且无需单独配置私有来宾入口时，可选 [E2B](./e2b)。

## 准备模板与客户端

安装 `uv add 'best-sandbox[cloud]'` 或 `pnpm add best-sandbox e2b@2.67.1`。`template` 仍为必填。模板需要 Bash、所需解释器、Bubblewrap 以及创建隔离进程的权限。SDK 在 VM 就绪后[检查并按需上传 Runner](../concepts/protocol#guest-setup)，无需修改原模板。Cube 默认使用 [FUSE](../volumes/fuse)，初次联调可显式改为 `sync`，先排除挂载故障。

## 初始化

下例由部署配置提供 `template`、`key`、控制面地址和来宾地址。密钥只在宿主读取，使用文件配置时参见[云端配置](../configuration#云端配置)。

::: code-group
```python [Python]
from best_sandbox import CubeSandboxBackend
backend = CubeSandboxBackend(
    template=template, api_key=key, endpoint=api_url,
    sandbox_url=guest_url, volume_mode="sync",
    max_instances=4, idle_seconds=0,
)
```
```ts [TypeScript]
import { CubeSandboxBackend } from "best-sandbox"
const backend = new CubeSandboxBackend({
  template, apiKey: key, endpoint: apiUrl, sandboxUrl: guestUrl,
  volumeMode: "sync", maxInstances: 4, idleSeconds: 0
})
```
:::

## 两条链路的认证

下图跟踪内置客户端首次申请 VM 并执行一条脚本的成功路径。宿主 SDK 在中间，向左管理实例，向右与 VM 内的来宾服务通信。

<SequenceDiagram
  title="新建 Cube 实例，执行后按默认策略释放"
  :actors="['控制面', '宿主 SDK', '来宾入口']"
  :steps="[
    [2, 1, '按模板申请私有 VM'],
    [1, 2, '实例 ID 与流量令牌', 'reply'],
    [2, 3, '携令牌检查 /health'],
    [3, 2, '来宾就绪', 'reply'],
    [2, 3, '按需部署 Runner'],
    [3, 2, '确认程序可用', 'reply'],
    [2, 3, '提交执行请求'],
    [3, 2, '返回输出与文件变更', 'reply'],
    [2, 1, '会话关闭，请求销毁'],
  ]"
/>

控制面返回实例 ID 时，来宾服务可能仍在启动。如果能申请 VM 却无法执行，先检查流量令牌和来宾健康检查，再排查 [Runner 部署](../concepts/protocol#guest-setup)与挂载。

`endpoint` 是控制面，`sandboxUrl` 是已认证的来宾入口。创建 Cube 实例时，SDK 同时禁用互联网出站和公开入站。后者通过 `network.allowPublicTraffic = false` 请求私有入口，控制面据此签发流量令牌。来宾请求附加该令牌，同时保留 E2B 的实例 ID、端口和来宾认证头。控制面返回缺少流量令牌的实例时，SDK 在执行脚本之前尝试销毁该实例。TypeScript 通过短生命周期的本地回环转发器隔离来宾请求头。控制密钥仅由受信客户端持有。配置禁止来自模型输入。生产部署使用 TLS。

## 逐步验收

1. 运行[实机探针](../testing#在指定后端运行)。预期收到 `cube ok`，在控制面确认本次实例已经删除。
2. 申请成功却无法执行时，查看来宾入口的 DNS、证书信任和模板依赖。收到 `Cube traffic authentication required` 时首先核对服务端是否按私有入站请求返回流量令牌。
3. 切到 `fuse` 重复同一份输入卷测试，再开启[同身份复用](./pool)。核对第二个会话看不到旧文件，宿主回调能读取新的执行 ID。

## 创建后等待来宾就绪

内置客户端拿到私有流量令牌后，先通过已认证的数据面请求 `GET /health`。仅对暂时不可用的连接和 502、503、504 等待后再次检查，最长 10 秒。认证被拒绝、超时或取消时释放本次实例。通过检查后，SDK 才通过来宾命令通道准备 Runner。预装版本匹配时可省去传输。自定义 provider 负责交付已就绪的实例，并支持准备命令和分块输入。准备失败时请求回收实例，业务命令不会自动重试。
