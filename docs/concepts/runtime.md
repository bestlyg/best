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

宿主与执行端可以是两台机器。远程运行时，在笔记本安装 Node.js 只会改变笔记本上的环境。云端模板需提供目标解释器和系统依赖。SDK 可[按需上传 Runner](./protocol#guest-setup)。自定义后端由实现方决定如何执行请求。

## 选择运行时 {#comparison}

三个运行时类对应四个入口。两端的代码配置都可以传运行时对象或其名称，TOML 只写名称。Python 默认启用 `bash` 和 `python`，TypeScript 默认启用 `bash` 和 `ts`。

<div class="choice-table">

| 脚本入口 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [Bash](./execution#bash) `bash` | `BashRuntime` 适合管道、重定向和串联执行端已有的命令行工具 | 依赖 Bash 和工具本身。直接拼接参数会触发 Shell 解析，复杂数据更适合通过文件传入 |
| [Python](./execution#python) `python` | `PythonRuntime` 可用 Python 3 的标准库处理 CSV、JSON 或批量计算 | 隔离模式不自动加载用户安装的包。额外依赖要提前放到执行端可访问的位置 |
| [TypeScript](./execution#typescript) `ts` | `NodeRuntime()` 直接运行只需擦除类型标注的源码，适合带类型的短脚本 | Node 不做类型检查，也不按项目的 `tsconfig.json` 转译。需要编译的语法要先构建 |
| [JavaScript](./execution#javascript) `js` | `NodeRuntime("js")` 适合已有的 Node 脚本或编译后的 JS，可以直接使用 Node 内置模块 | 两端都要显式开启。脚本无法直接使用浏览器 DOM，也不能含 TypeScript 类型标注 |

</div>

如果只是要把一个 CSV 文件交给现有命令，选 Bash 即可。遇到带引号、转义和跨行字段的报表，选 Python 的 `csv` 模块可以避免自行拆分列。项目已有 Node 处理函数时，按实际入口文件的后缀选择 `ts` 或 `js`。

## 怎样确认当前会话的入口

下面的例子给 Python 应用增加 TypeScript，给 Node 应用增加 Python。显式设置 `runtimes` 会替换默认列表。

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
