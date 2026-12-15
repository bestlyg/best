# Cube 虚拟机

Cube 后端使用 E2B 协议申请虚拟机。控制面负责实例创建、续期和删除，来宾入口负责运行命令和传递回调。两条链路应分别验证。

## 准备模板与客户端

安装 `python -m pip install 'best-sandbox[cloud]'` 或 `npm install best-sandbox e2b@2.67.1`。来宾模板需要 Python 3.11 以上、Bash、Bubblewrap 以及创建隔离进程的权限。Cube 默认使用 [FUSE](../volumes/fuse)，初次联调可显式改为 `sync`，先排除挂载故障。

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

`endpoint` 是控制面，`sandboxUrl` 是已认证的来宾入口。创建 Cube 实例时，SDK 同时禁用互联网出站和公开入站。后者通过 `network.allowPublicTraffic = false` 请求私有入口，控制面据此签发流量令牌。来宾请求附加该令牌，同时保留 E2B 的实例 ID、端口和来宾认证头。控制面返回缺少流量令牌的实例时，SDK 在执行脚本之前尝试销毁该实例。两个 SDK 接入 Cube 时均应使用 0.2.1 或更高版本。TypeScript 通过短生命周期的本地回环转发器隔离来宾请求头。控制密钥仅由受信客户端持有。配置禁止来自模型输入。生产部署使用 TLS。

## 逐步验收

1. 运行[实机探针](../testing#在指定后端运行)。预期收到 `cube ok`，在控制面确认本次实例已经删除。
2. 申请成功却无法执行时，查看来宾入口的 DNS、证书信任和模板依赖。收到 `Cube traffic authentication required` 时首先核对服务端是否按私有入站请求返回流量令牌。
3. 切到 `fuse` 重复同一份输入卷测试，再开启[同身份复用](./pool)。核对第二个会话看不到旧文件，宿主回调能读取新的执行 ID。
