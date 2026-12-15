# Service 服务调用

如果操作需要由应用发起，例如根据已校验的报表结果计算费用，使用 `session.call`。服务仅存在于应用进程内，不会自动生成 Shell 命令或 Agent 工具，也不会为了调用本身启动 VM。

## 声明和调用

::: code-group
```python [Python]
from best_sandbox import Sandbox

def square(scope, n):
    if type(n) is not int or not 0 <= n <= 100:
        raise ValueError("Invalid number")
    return n * n

box = Sandbox.create(services={"square": square})
async with box.spawn() as s:
    assert await s.call("square", 6) == 36
    assert s.instance_id is None
await box.close()
```
```ts [TypeScript]
import { Sandbox } from "best-sandbox"
const box = Sandbox.create({
  services: {
    square: (_scope, n: number) => {
      if (!Number.isInteger(n) || n < 0 || n > 100) throw Error("Invalid number")
      return n * n
    }
  }
})
const s = await box.spawn()
try { console.log(await s.call("square", 6), s.instanceId) }
finally { await s.close() }
await box.close()
```
:::

## 如何传递业务上下文

服务处理器接收 `(scope, input)`，支持同步返回值和异步结果。多个参数可以放入一个对象。TypeScript 根据服务注册表推导方法名和入参类型，接收来自网络或模型的数据时仍需运行时校验。

临时服务可以在 `spawn` 定义，同名项会在本次调用中覆盖默认实现。不要把不受信任的函数或服务表传给 `spawn`。宿主可用 `scope.identity.key` 查找已核准的资源范围，每次访问仍需执行应用自身的授权检查。

## 超时和故障

服务调用独立于脚本执行队列。`bash` 的超时参数不会限制一次直接发起的 `call`。访问外部系统时应在客户端设置单独的超时和取消规则。服务异常会传递给宿主调用方。若脚本也必须使用其中一项能力，再通过 [Command](./command) 暴露经过验证的子集。
