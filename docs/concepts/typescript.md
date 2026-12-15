# 在沙箱中执行 TypeScript

Node SDK 默认启用 `bash` 和 `ts`。在[已打开的会话](../advanced#用一个最小会话运行各页示例)中，`await s.ts(code)` 和 `await s.run("ts", code)` 等价。两者都把脚本作为独立 ES 模块交给 Node.js 执行，结果从标准输出、标准错误和工作区读取。

```ts
const r = await s.ts("const n: number = 6; console.log(n * 7)", {
  timeout: 10, maxOutputBytes: 8192
})
if (r.exitCode) throw Error(r.stderr)
console.log(r.stdout.trim()) // 42
```

## 在两个 SDK 中选择入口

Python SDK 默认只启用 `bash` 和 `python`。下面的配置保留各自默认的两个入口，再加上另一端的脚本语言。显式列表会替换默认值，顺序也决定[框架工具](../harness)的注册顺序。若只想让 Agent 使用 `sandbox_ts`，只传 `["ts"]` 即可。

::: code-group
```ts [TypeScript]
import { Sandbox, NodeRuntime } from "best-sandbox"

const box = Sandbox.create({ runtimes: ["bash", new NodeRuntime("ts"), "python"] })
try {
  const s = await box.spawn()
  try {
    const r = await s.ts("const value: number = 42; console.log(value)")
    if (r.exitCode) throw Error(r.stderr)
    console.log(r.stdout.trim())
  } finally { await s.close() }
} finally { await box.close() }
```

```python [Python]
import asyncio
from best_sandbox import Sandbox, NodeRuntime

async def main():
    box = Sandbox.create(runtimes=["bash", "python", NodeRuntime("ts")])
    try:
        async with box.spawn() as s:
            r = await s.ts("const value: number = 42; console.log(value)")
            if r.exit_code:
                raise RuntimeError(r.stderr)
            print(r.stdout.strip())
    finally:
        await box.close()

asyncio.run(main())
```
:::

`NodeRuntime("ts")` 可简写成字符串 `"ts"`。为兼容已有代码，无参数的 `NodeRuntime()` 仍选择 [JavaScript](./javascript)。`s.js` 需要显式启用 `"js"`，走[协议](./protocol)版本 2。`s.ts` 使用版本 3，能读取带可擦除类型标注的源码。

## 导入模块和传递数据

下面的[环境变量示例](./environment)把 `sum.mts` 和输入文件挂到只读卷，在会话里导入模块。按[示例启动说明](../testing#单独启动示例)进入 `examples/environment-ts` 运行 `pnpm start`，依次输出 `once`、`42`、`once` 和 `session`。

<<< ../../examples/environment-ts/main.ts{ts} [TypeScript]

按模块的真实文件名写相对路径，例如 `import "./input/sum.mts"`。`.mts` 明确使用 ES 模块，`.ts` 遵循 Node.js 模块解析规则。只导入类型时写 `import type`。执行机需要 Node.js 22.19 以上，推荐 24。远端部署请在实际运行脚本的来宾里检查 `node --version`。

每次调用拥有独立的进程、模块缓存和环境。需要跨调用保留结果时，把文件写到 `workspace/`，等待本次调用成功后再从下一段 Bash 或 TypeScript 读取。执行与取消共用[超时和输出限制](./execution)，同步卷只在成功退出后回写。

## 语法范围

Node.js 会直接去掉类型标注，不执行类型检查，也不读取 `tsconfig.json`。例如 `const n: number = "42"` 可以执行，运行时值仍是字符串。`enum`、构造函数参数属性和 JSX 等需要转换的语法无法直接运行。项目依赖路径别名或这些语法时，先在受信构建环境中生成可直接执行的 ES 模块，再挂载产物并用 `js` 入口加载。宿主项目安装的依赖不会自动出现在工作区。
