# 在沙箱中执行 JavaScript

两个 SDK 都可以用 `await s.js(code)` 执行 JavaScript。代码作为 Node.js ES 模块从标准输入读取，可以使用 `import`、顶层 `await`、`node:fs/promises` 和 `process.env`。每次调用启动一个新进程，文件通过同一会话的[工作区](./workspace)传递。

本页使用[本地 0.3.0 包](../release#使用本地发行包)。建议在实际执行代码的环境中使用 Node.js 24。Python 端默认启用 Bash 和 Python，Node 端默认启用 Bash 和 TypeScript。为保持现有应用的工具列表稳定，使用 JavaScript 时需要显式设置 `runtimes`。

## 只运行 JavaScript

::: code-group
```python [Python]
import asyncio
from best_sandbox import Sandbox

async def main():
    box = Sandbox.create(runtimes=["js"])
    try:
        async with box.spawn() as s:
            r = await s.js("console.log(await Promise.resolve(6 * 7))")
            if r.exit_code:
                raise RuntimeError(r.stderr)
            print(r.stdout.strip())
    finally:
        await box.close()

asyncio.run(main())
```

```ts [TypeScript]
import { Sandbox } from "best-sandbox"

const box = Sandbox.create({ runtimes: ["js"] })
try {
  const s = await box.spawn()
  try {
    const r = await s.js("console.log(await Promise.resolve(6 * 7))")
    if (r.exitCode) throw Error(r.stderr)
    console.log(r.stdout.trim())
  } finally { await s.close() }
} finally { await box.close() }
```
:::

两段程序都会打印 `42`。`s.js(code)` 等价于 `s.run("js", code)`。表达式的值不会自动返回，需要用 `console.log` 输出或写入文件。执行结果、超时、输出上限、调用 ID 与[其他脚本](./execution)一致。脚本失败时先检查退出码和标准错误。取消时等待原调用结束。

## 让三种语言共享文件

下面的示例让 Bash 写入 `15`，JavaScript 从环境变量读取倍数并写回乘积，最后让 Python 读取结果。启用列表也可以简写成 `["bash", "python", "js"]`。按[示例启动说明](../testing#单独启动示例)准备依赖。进入 `examples/javascript-py` 运行 `uv run --locked main.py`，或进入 `examples/javascript-ts` 运行 `pnpm start`，预期输出 `30`。

::: code-group
<<< ../../examples/javascript-py/main.py{python} [Python]

<<< ../../examples/javascript-ts/main.ts{ts} [TypeScript]
:::

每个调用都有独立的模块缓存和全局变量。请在同一个 Session 中依次等待执行完成。工作区使用[同步回写](../volumes/sync)，只有退出码为零的脚本才提交文件变更。实时卷和宿主命令已经产生的外部副作用可能保留。

## 导入挂载的模块

宿主可以将 `.mjs` 文件放到只读的 `/input` 卷，也可以用文件 API 写入 `/workspace`。在脚本里使用相对路径和完整扩展名。下面的模块只读取当次注入的 `LABEL`，发起调用时无需拼接源码。

::: code-group
```python [Python]
await s.write_file("/workspace/show.mjs", "console.log(process.env.LABEL)")
r = await s.run("js", 'import "./workspace/show.mjs"', env={"LABEL": "one"})
```

```ts [TypeScript]
await s.writeFile("/workspace/show.mjs", "console.log(process.env.LABEL)")
const r = await s.run("js", 'import "./workspace/show.mjs"', {
  env: { LABEL: "one" }
})
```
:::

脚本还可以通过 `node:child_process` 执行已注册的[宿主命令](../plugins/command)。例如下面的 `report.mjs` 使用只读输入卷，要求已注册 `job_label`，并在工作区准备了 `value`。用 `s.js('import "./input/report.mjs"')` 加载它。命令回调读到本次调用的 `scope.env`，脚本修改 `process.env` 不会反向改写宿主上下文。

<<< ../../contracts/report.mjs{js}

## 选择运行环境

| 后端 | Node.js 从哪里来 | 需要检查什么 |
|---|---|---|
| [macOS](../backend/macos) | Runner 所在进程的受信 `PATH` | 解析符号链接后只给选中的可执行文件追加读取权限。依赖其他目录的动态库可能需要改用独立发行版 |
| [Linux](../backend/linux) | 运行 Bubblewrap 的机器 | 将 Node 二进制只读绑定为 `/run/best/node`。共享库需能在系统目录中解析 |
| [Docker](../backend/docker) | 容器镜像中的 `node` | 先预拉镜像。只跑 JS 可用 `node:24-bookworm-slim`，由宿主 Rust Runner 调用 Docker CLI。Docker 不提供宿主命令回调 |
| 云端、MicroVM、AgentENV | 来宾镜像内的 Node | 来宾还要有同版本的 [Rust Runner](./protocol#构建和自检) 与 Bubblewrap。先在目标模板上验证 `s.js("console.log(process.version)")` |
| [自定义后端](../backend/custom) | 后端自行提供 | 正确处理 `protocol: 2` 和 `kind: "js"`，在隔离环境中执行，拒绝未知组合 |

`box.runtimes` 与 `s.runtimes` 是宿主选定的入口列表，创建 Sandbox 时不会申请实例或探测远端软件。它们决定 SDK 接受哪些调用，也决定[框架](../harness)注册哪些工具。只启用 `js` 时，模型只会获得 `sandbox_js`。若要限制脚本启动其他进程，还需在镜像和[系统隔离策略](./isolation)中约束可执行程序。

## 常见问题

| 现象 | 处理方式 |
|---|---|
| `Unknown or disabled runtime` | 在 `Sandbox.create` 或基础 TOML 的 `runtimes` 中加入 `"js"`。不要传 `"node"` |
| 找不到 `node` | 检查执行端的受信 `PATH` 或镜像。宿主装有 Node 不能保证容器和远端模板也有 |
| `require is not defined` | 用 `import` 加载模块。`js` 脚本按 ESM 解释。含类型标注的源码请用 [TypeScript 入口](./typescript) |
| `document is not defined` | Node 不提供浏览器 DOM。需要 DOM 的任务应选择带相应依赖的执行环境 |
| 模块找不到 | 优先用 `node:` 内置模块和挂载的相对路径。启动时禁用全局模块搜索路径，SDK 不自动安装依赖，也不挂载宿主项目的 `node_modules` |

注入变量前请查看[保留名称](./environment)。不要把凭据或整个宿主环境传给脚本。
