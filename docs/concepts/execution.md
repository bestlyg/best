# 执行脚本

Python SDK 默认启用 `bash` 和 `python`，Node SDK 默认启用 `bash` 和 [`ts`](./typescript)。需要执行 [JavaScript](./javascript) 时在 `runtimes` 中加入 `js`。每次调用启动独立的解释器。要把第一步的结果交给第二步，请写入[工作区](./workspace)。Python 变量、Shell 环境变量和当前目录的改变不会自动延续。

## 按语言选择入口

当任务自带语言标识时，可直接使用 `await s.run(kind, code)`。`kind` 取 `"bash"`、`"python"`、`"ts"` 或 `"js"`，分别对应 `s.bash`、`s.python`、`s.ts` 和 `s.js`。这些调用共享同一队列、权限和预算规则。可以先查看 `s.runtimes`。传入未启用的名字会在排队前报错。

## 为什么入口叫 bash

Runner 固定执行 `/bin/bash --noprofile --norc -s`。可以使用 `[[ ... ]]` 和 Bash 数组，用户的登录 Shell 与初始化文件不会改变解释器。名称 `bash` 能明确这一约定，`shell` 则无法说明脚本可以依赖哪种语法。

`runtimes` 决定 SDK 可以调用的入口和 Agent 可见的工具。Bash 仍能调用隔离环境内可用的程序。需要严格限制解释器时，应同时控制来宾中安装的程序、挂载范围和执行权限。

## 设置执行预算

在[已打开的会话 s](../advanced#用一个最小会话运行各页示例) 上运行。两端都返回标准输出 `42` 和本次调用的标识。

::: code-group
```python [Python]
r = await s.python("print(6 * 7)", call_id="calc-1",
                   timeout=10, max_output_bytes=8192)
if r.exit_code:
    raise RuntimeError(r.stderr)
print(r.call_id, r.stdout.strip())
```
```ts [TypeScript]
const r = await s.ts("const n: number = 6; console.log(n * 7)", {
  callId: "calc-1", timeout: 10, maxOutputBytes: 8192
})
if (r.exitCode) throw Error(r.stderr)
console.log(r.callId, r.stdout.trim())
```
:::

| 参数 | 直接使用 Session | 框架工具 |
|---|---|---|
| [`env`](./environment) | 仅覆盖本次调用，值为字符串 | 由宿主在 Sandbox 或会话中注入，模型不提供此参数 |
| `timeout` | 默认 30 秒，大于 0 且不超过 3600 秒 | 默认 30 秒，由宿主设置 |
| `max_output_bytes` / `maxOutputBytes` | 默认 1 MiB，大于 0 且不超过 32 MiB | 默认 65,536 字节 |
| `call_id` / `callId` | 缺省自动生成，同一会话内不能复用 | DSH Node 与 Pi 透传工具调用 ID |

## 判断执行结果

`s.inspect().executions` 在 Node 中按 ID 显示状态，Python 使用 `s.inspect()["executions"]`。任务先进入 `queued`，轮到它时转为 `running` 并开始计算超时。观测事件中的耗时还包括排队时间。

- `succeeded` 表示正常退出且回写成功。`stdout` 和 `stderr` 分开返回，标准错误有内容不一定表示失败。
- `failed` 可能返回非零退出码，也可能抛出传输、权限或回写异常。内置运行时输出超限时返回 `Output limit exceeded`，应改为写入结果文件。
- `timed_out` 通常对应退出码 124 和 `timed_out` / `timedOut`。脚本应避免自行使用 124 表示业务错误。
- `cancelled` 表示任务被取消。调用方要处理取消异常，并确认命令是否已经产生外部副作用。

## 用户要求停止时

使用 [取消调用](./cancellation) 中的双端示例停止单次任务。需要等到原任务结束，再决定是否继续使用当前会话或导出文件。程序已经提交的外部修改可能仍然存在。
