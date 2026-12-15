# 运行时与执行环境

给 Python 项目安装 BestSandbox 后，能否运行 TypeScript，取决于应用开放了哪些脚本入口，以及实际运行脚本的机器上有哪些解释器。这两个条件可以分别检查。

## 一次调用涉及的四层

以 Python 应用调用 `await s.ts("console.log(42)")` 为例。

| 层次 | 在这个例子中做什么 | 在哪里选择 |
|---|---|---|
| 宿主 SDK | Python 创建会话，提交代码，接收退出码和输出 | 应用通过 uv 安装 `best-sandbox` |
| Runtime | `ts` 指定按 TypeScript 语义运行代码 | 在 `Sandbox.create` 或 [TOML](../configuration#脚本运行时) 中选择 |
| Backend | 将请求送到本机、容器或远程实例 | 在[后端配置](../backends)中选择 |
| Runner 和解释器 | 内置后端使用 Rust Runner 准备文件视图，执行端的 Node.js 运行代码 | 在实际执行机器或镜像中准备 |

宿主与执行端可以是两台机器。远程运行时，在笔记本安装 Node.js 只会改变笔记本上的环境。云端模板还需提供匹配的 [Runner](./protocol#构建和自检) 和目标解释器。自定义后端由实现方决定如何执行请求。

## 怎样确认当前会话的入口

Python SDK 默认开放 `bash`、`python`，TypeScript SDK 默认开放 `bash`、`ts`。下面的例子给 Python 应用增加 TypeScript，给 Node 应用增加 Python。显式设置 `runtimes` 会替换默认列表。

::: code-group
```python [Python]
from best_sandbox import Sandbox

box = Sandbox.create(runtimes=["bash", "python", "ts"])
try:
    async with box.spawn() as s:
        print(s.runtimes)
        result = await s.ts("const n: number = 42; console.log(n)")
        if result.exit_code:
            raise RuntimeError(result.stderr)
        print(result.stdout.strip())
finally:
    await box.close()
```

```ts [TypeScript]
import { Sandbox } from "best-sandbox"

const box = Sandbox.create({ runtimes: ["bash", "ts", "python"] })
try {
  const s = await box.spawn()
  try {
    console.log(s.runtimes)
    const result = await s.python("print(6 * 7)")
    if (result.exitCode) throw Error(result.stderr)
    console.log(result.stdout.trim())
  } finally {
    await s.close()
  }
} finally {
  await box.close()
}
```
:::

Python 片段放在异步函数中。两段代码都先打印允许的入口，再实际运行一次跨语言调用，预期最后打印 `42`。`s.runtimes` 只反映配置。后端通常在首次执行时才分配资源，此时才知道解释器能否启动。

## 入口、工具和权限分别控制什么

- `s.run("ts", code)` 和 `s.ts(code)` 走同一个入口。应用需要执行 JavaScript 时显式加入 `js`。各语言的语法和文件扩展名见[执行脚本](./execution)。
- 应用向模型提供的工具由框架注册。增加运行时不会改变模型看到的工具。要改动现有 `bash` 工具的执行地点，在[工具内部绑定会话](../harness)。
- 禁用一个入口只限制 SDK 直接调用它。脚本能否启动其他进程，仍取决于执行环境提供的程序、系统权限和隔离策略。处理不受信任的代码之前，先检查[隔离边界](./isolation)。

## 调用失败时从哪一层开始排查

若出现 `Unknown or disabled runtime`，先检查当前会话的入口列表。若入口已启用但解释器找不到，核对[执行端环境](./execution#选择运行环境)。若进程能启动却读不到项目文件，检查[挂载路径](../volumes/vfs#bindings)和[文件权限](./permissions)。
