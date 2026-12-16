# 执行脚本

在同一个[会话](./session)里，你可以先用 Bash 整理文件，再用 Python、TypeScript 或 JavaScript 处理数据。**宿主 SDK 决定默认开启哪些入口，调用的方法决定沙箱运行哪种语言。** 例如，Python 应用也能用 `s.ts(...)` 运行 TypeScript。

如果还不确定在哪里安装解释器，先看[运行时与执行环境](./runtime)。手上已有一段源码时，直接调用下面的语言入口。如果代码来自挂载卷，或者项目需要相对导入，请用[按文件执行](#按文件执行)。两种方式都遵循相同的排队、权限、超时和取消规则。

## 按语言选择入口

| 脚本语言 | 会话方法 | 默认启用的 SDK |
|---|---|---|
| [Bash](#bash) | `s.bash` | Python 和 Node |
| [Python](#python) | `s.python` | Python |
| [TypeScript](#typescript) | `s.ts` | Node |
| [JavaScript](#javascript) | `s.js` | 两端均需显式启用 |

任务自带语言标识时，用 `await s.run(kind, code)`。例如 `s.run("js", code)` 与 `s.js(code)` 等价。可以先检查 `s.runtimes`，未启用的入口会在排队前报错。

**显式传入 `runtimes` 会替换默认列表。** 以下配置保留各自的默认入口，再加上 JavaScript。在[最小会话示例](../advanced#用一个最小会话运行各页示例)中替换创建 `box` 的一行即可。

::: code-group
```python [Python SDK]
box = Sandbox.create(runtimes=["bash", "python", "js"])
```
```ts [TypeScript SDK]
const box = Sandbox.create({ runtimes: ["bash", "ts", "js"] })
```
:::

只启用 JavaScript 时传 `["js"]`。要运行下方全部示例，传入 `["bash", "python", "ts", "js"]`，并在[执行环境](#选择运行环境)里准备对应的解释器。也可以通过[基础 TOML](../configuration#脚本运行时)设置列表。可用的运行时由宿主选择。接入 [Agent 工具](../harness)时，需要在工具实现里显式调用对应的执行函数。

## 运行第一段脚本

下面的代码都在已打开的会话 `s` 中运行。小节标题表示沙箱里的语言，代码标签表示调用它的宿主 SDK。每段示例都把 `42` 写到标准输出，返回值保存在 `result` 里。

### Bash

适合把 `cat`、`sort` 等已有程序串成管道。传入文件名等外部数据时，用 `argv` 和带引号的 `"$1"`，避免将内容直接拼进命令。

在 Unix 上，Runner 默认用 `/bin/bash --noprofile --norc -s` 执行内联脚本，支持 Bash 数组和 `[[ ... ]]`。原生 Windows 后端需要 [Git for Windows](../backend/winfsp) 提供 Bash。

::: code-group
```python [Python SDK]
result = await s.bash("nums=(20 22); echo $((nums[0] + nums[1]))")
```
```ts [TypeScript SDK]
const result = await s.bash("nums=(20 22); echo $((nums[0] + nums[1]))")
```
:::

<span id="为什么入口叫-bash"></span>

`runtimes` 只控制可用的 SDK 脚本入口。Bash 仍能调用隔离环境中可用的其他程序。需要限制子进程时，同时控制来宾中安装的程序、挂载范围和[执行权限](./isolation)。

### Python

处理结构化文件或做数值计算时，可以用 Python 标准库把解析、校验和计算放进同一进程。需要导入相邻模块时用[文件入口](#按文件执行)。

对内联源码，Runner 默认用 `-I -B -` 启动 Python 3。隔离模式下，当前目录和用户级包目录不会自动加入模块搜索路径。需要读取输入时，直接用相对路径打开挂载的文件，例如 `open("input/data.csv")`。

::: code-group
```python [Python SDK]
result = await s.python("print(sum([20, 22]))")
```
```ts [TypeScript SDK]
const result = await s.python("print(sum([20, 22]))")
```
:::

### TypeScript

当现成的 TypeScript 函数只含可擦除的类型标注时，可以直接运行源码，省去每次为短脚本构建产物的步骤。

执行端需要 Node.js 22.19 以上，推荐使用 24。`ts` 把脚本作为 ES 模块执行，支持顶层 `await`。Node.js 会擦除类型标注，不做类型检查，也不读取 `tsconfig.json`。

::: code-group
```python [Python SDK]
result = await s.ts("const n: number = 21; console.log(n * 2)")
```
```ts [TypeScript SDK]
const result = await s.ts("const n: number = 21; console.log(n * 2)")
```
:::

只导入类型时使用 `import type`。`enum`、构造函数参数属性和 JSX 等需要转换的语法无法直接运行。项目依赖这些语法或路径别名时，可以先在受信环境构建为 JavaScript，再挂载构建产物。

### JavaScript

已有可运行的 Node 代码或编译产物时选 JavaScript。需要 CommonJS 的项目可用 `.cjs` 文件入口。依赖浏览器 DOM 的脚本无法直接运行。

两个 SDK 都需要显式启用 `"js"`。内联脚本按 Node.js ES 模块执行，支持 `import`、顶层 `await`、`node:fs/promises` 和 `process.env`。要把表达式的值传回宿主，使用 `console.log` 或写入文件。

::: code-group
```python [Python SDK]
result = await s.js("console.log(await Promise.resolve(6 * 7))")
```
```ts [TypeScript SDK]
const result = await s.js("console.log(await Promise.resolve(6 * 7))")
```
:::

使用运行时对象配置时，`NodeRuntime()` 默认选择 TypeScript，`NodeRuntime("js")` 选择 JavaScript。TypeScript 宿主构造对象时加 `new`。

## 按文件执行

`run_file(path)` / `runFile(path)` 接受包含挂载名的逻辑绝对路径。SDK 用后缀选择运行时，Runner 把文件路径作为单独的参数传给解释器。这样脚本可以使用真实文件名和同目录模块。直接传入的内联代码不会自动保存在工作区。

在[已打开的会话 s](../advanced#用一个最小会话运行各页示例) 中创建一个有两个文件的项目。两段代码都输出 `42`，随后可以修改任意文件并再次执行入口。

::: code-group
```python [Python]
await s.mkdir("/workspace/src")
await s.write_file("/workspace/src/math_helper.py", "def twice(n): return n * 2")
await s.write_file("/workspace/src/main.py",
                   "from math_helper import twice\nprint(twice(21))")
result = await s.run_file("/workspace/src/main.py", timeout=10)
if result.exit_code:
    raise RuntimeError(result.stderr)
print(result.stdout.strip())
```
```ts [TypeScript]
await s.mkdir("/workspace/src")
await s.writeFile("/workspace/src/helper.mts", "export const twice = (n: number) => n * 2")
await s.writeFile("/workspace/src/main.mts",
  'import { twice } from "./helper.mts"; console.log(twice(21))')
const result = await s.runFile("/workspace/src/main.mts", { timeout: 10 })
if (result.exitCode) throw Error(result.stderr)
console.log(result.stdout.trim())
```
:::

| 文件后缀 | 入口 | 脚本执行时的行为 |
|---|---|---|
| `.sh`、`.bash` | `bash` | 使用 Bash，路径作为文件参数传入，无需可执行位 |
| `.py` | `python` | 保留隔离模式，额外把入口所在目录放入模块搜索路径，可以导入同级模块 |
| `.ts`、`.mts`、`.cts` | `ts` | 使用 Node 原生类型擦除，建议 ES 模块使用 `.mts` |
| `.js`、`.mjs`、`.cjs` | `js` | 需显式启用 `js`。文件按 Node 的模块解析规则加载 |

默认工作目录是挂载根目录。打开数据文件时写 `workspace/data.csv`，导入同目录模块时按脚本语言使用相对导入。文件入口也可以位于只读的 `/src`，这时把结果写入 `workspace/`。要复用整个项目，参见[虚拟文件系统](../volumes/vfs)与[工作区快照](./archive)。

未知后缀、未开启的运行时、未授权的路径都会被拒绝。同步卷中的入口在轮到本次执行时从当前视图取得，前一条脚本成功生成的文件可以直接运行。

## 设置执行预算

所有入口共用相同的执行选项。下面将本次 Bash 调用限制为 10 秒，标准输出和标准错误合计最多 8192 字节。

::: code-group
```python [Python SDK]
result = await s.bash("echo 42", call_id="calc-1",
                      timeout=10, max_output_bytes=8192)
```
```ts [TypeScript SDK]
const result = await s.bash("echo 42", {
  callId: "calc-1", timeout: 10, maxOutputBytes: 8192
})
```
:::

| 参数 | 直接使用 Session | [绑定给工具的执行函数](../harness) |
|---|---|---|
| `argv` | 字符串列表，逐项作为字面参数，最多 256 项，每项 8192 字节，合计 64 KiB | 在宿主闭包中绑定 |
| `cwd` | 已存在的挂载目录，如 `/workspace/out` | 在宿主闭包中绑定 |
| `stdin` | 最多 8 MiB 的 UTF-8 文本 | 在宿主闭包中绑定 |
| [`env`](./environment) | 仅覆盖本次调用，值为字符串 | 由宿主在 Sandbox 或会话中注入，模型不提供此参数 |
| `timeout` | 默认 30 秒，大于 0 且不超过 3600 秒 | 默认 30 秒，由宿主设置 |
| `max_output_bytes` / `maxOutputBytes` | 默认 1 MiB，大于 0 且不超过 32 MiB | 默认 65,536 字节 |
| `call_id` / `callId` | 缺省自动生成，同一会话内不能复用 | 宿主可显式传入框架调用 ID |

## 判断执行结果

在上面任一段示例后接上以下代码。先检查退出码，再读取输出。标准错误有内容也可能正常退出。

::: code-group
```python [Python SDK]
if result.exit_code:
    raise RuntimeError(result.stderr)
print(result.stdout.strip())
```
```ts [TypeScript SDK]
if (result.exitCode) throw Error(result.stderr)
console.log(result.stdout.trim())
```
:::

用 `s.inspect()["executions"]`（Python）或 `s.inspect().executions`（Node）按调用 ID 查看状态。脚本超时从 Runner 完成文件准备、即将启动解释器时起算。观测事件的耗时还包括排队、实例分配、挂载和传输。

| 状态 | 含义和处理方式 |
|---|---|
| `succeeded` | 正常退出且同步回写成功，可以读取结果文件 |
| `failed` | 检查非零退出码、传输、权限或回写异常。遇到 `Output limit exceeded` 时把大结果写入文件 |
| `timed_out` | 检查 `timed_out` / `timedOut`。超时通常对应退出码 124，脚本应避免用它表示业务错误 |
| `cancelled` | 处理取消异常，确认已经发生的外部操作 |

### 用户要求停止时

用调用 ID [取消任务](./cancellation)。等原任务结束，再决定是否继续使用会话或导出文件。实时卷和宿主命令已经产生的外部修改可能保留。

## 在脚本间传递数据

同一个会话按提交顺序执行脚本，每次调用都启动新进程。变量、当前目录和模块缓存不会延续。要把结果交给下一次调用，写入[工作区](./workspace)，等前一步成功后再读取。[同步卷](../volumes/sync)默认在退出码为 0 时回写，可调整[提交策略](./workspace#传输与提交)。

### 让三种语言共享文件

Bash 将 `15` 写入 `workspace/value`，JavaScript 从环境变量读取倍数并把乘积写回工作区，最后由 Python 读出 `30`。下面两个完整项目使用相同的三个入口，等价于 `["bash", "python", "js"]`。

按[示例启动说明](../testing#单独启动示例)准备依赖。进入 `examples/javascript-py` 运行 `uv run --locked python main.py`，或进入 `examples/javascript-ts` 运行 `pnpm start`。

::: code-group
<<< ../../examples/javascript-py/main.py{python} [Python SDK]

<<< ../../examples/javascript-ts/main.ts{ts} [TypeScript SDK]
:::

### 导入挂载的模块

Node.js 使用真实文件名和完整扩展名解析相对路径。`.mjs` 与 `.mts` 明确使用 ES 模块，`.ts` 遵循 Node.js 的模块解析规则。宿主文件 API 使用逻辑绝对路径，脚本从执行根目录导入模块。

::: code-group
```python [Python SDK]
await s.write_file("/workspace/show.mjs", "console.log(process.env.LABEL)")
result = await s.run("js", 'import "./workspace/show.mjs"', env={"LABEL": "one"})
```
```ts [TypeScript SDK]
await s.writeFile("/workspace/show.mjs", "console.log(process.env.LABEL)")
const result = await s.run("js", 'import "./workspace/show.mjs"', {
  env: { LABEL: "one" }
})
```
:::

预期标准输出为 `one`。要从只读卷导入 `sum.mts` 并调用宿主注册的 `job_label`，参见[环境变量示例](./environment#从挂载的文件读取输入)。用 `node:child_process` 调用[宿主命令](../plugins/command)时，回调从 `scope.env` 读取本次注入的值，脚本修改 `process.env` 不会改写宿主上下文。

## 选择运行环境

创建 Sandbox 时不会探测远端软件。请在实际执行脚本的环境里检查 `/bin/bash`、`python3 --version` 或 `node --version`。

| 后端 | 解释器与依赖 |
|---|---|
| [macOS](../backend/macos) | 从 Runner 的受信 `PATH` 解析 Node.js。可用 `python` 选项指定 Python 安装路径。Seatbelt 需要允许读取相应动态库 |
| [Linux](../backend/linux) | Bubblewrap 从隔离环境内解析 `python3`，Node 二进制只读挂载到 `/run/best/node`。共享库需能在系统目录中解析 |
| [Docker](../backend/docker) | 镜像需预装所选解释器。只运行 Node.js 可选 `node:24-bookworm-slim`。Docker 不提供宿主命令回调 |
| 云端、MicroVM、AgentENV | 来宾需安装同版本的 [Rust Runner](./protocol#构建和自检)、Bubblewrap 和相应解释器 |
| [自定义后端](../backend/custom) | 按[协议版本和语言](./protocol#版本与语言)校验请求，拒绝未知组合 |

## 常见问题

| 现象 | 排查步骤 |
|---|---|
| `Unknown or disabled runtime` | 查看 `s.runtimes`，在创建沙箱时显式加入缺少的入口。Node.js 入口名是 `js` 或 `ts` |
| 找不到解释器 | 检查执行端的受信 `PATH`、镜像或来宾模板。宿主安装的软件不一定对沙箱可见 |
| `require is not defined` | 用 ES 模块的 `import` 加载依赖 |
| `document is not defined` | Node.js 没有浏览器 DOM，需要选择带相应依赖的环境 |
| 模块找不到 | 检查卷内路径和扩展名。Node.js 禁用全局模块搜索路径，宿主项目的 `node_modules` 不会自动挂载 |

## 脚本参数、输入和当前目录

假设 `/workspace/jobs/main.py` 和 `/workspace/jobs/main.mts` 已经存在，脚本可以在 `/workspace` 中创建相对路径文件，仍能导入 `jobs` 下的同目录模块。

::: code-group
```python [Python]
result = await s.run_file("/workspace/jobs/main.py",
                          argv=["--name", "sales Q1"],
                          cwd="/workspace", stdin='{"year":2026}\n')
```
```ts [TypeScript]
const result = await s.runFile("/workspace/jobs/main.mts", {
  argv: ["--name", "sales Q1"], cwd: "/workspace", stdin: '{"year":2026}\n',
})
```
:::

参数经进程接口逐项传递，无需 shell 转义。工作目录不能指向挂载以外的位置。内联执行同时提供 `stdin` 时，解释器从命令行接收源码，源码最多 96 KiB。系统可能另有命令行长度限制。超过限制或不希望源码出现在进程参数中时，请使用文件入口。

## 文件传输与执行时限

`timeout` 限制解释器运行时间。增量工作区在准备和收回文件时各有 `transfer_seconds` / `transferSeconds` 秒，默认各 120 秒。使用 [ResourceLimits](../api/python/resourcelimits) 或 TOML 的 [limits](../toml/sandbox#limits-transfer-seconds) 调整。同步视图的宿主总时限为执行时限加一份传输预算。

例如脚本本身只统计 64 MiB 文件的大小。即使首次传输需要 47 秒，只要准备未超过传输预算，脚本仍可使用分配给它的完整 1 秒。脚本超时且收到完整终态时返回 124，并设置超时标记。传输超时时抛出 `TimeoutError`，不能根据缺失的终态判断外部操作是否成功。不要自动重放。

默认两路输出共用总字节数。显式设置 `stderr_bytes` / `stderrBytes` 后，标准错误使用独立预算，单次的输出上限和 `output_bytes` / `outputBytes` 限制标准输出。
