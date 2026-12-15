# Command 命令回调

Command 让脚本通过命令行调用一项明确授权的宿主能力。宿主持有真实的客户端和凭据，脚本只得到标准输出、标准错误和退出码。适合查询任务编号、读取受限元数据等小型操作。

## 注册一个带参数检查的命令

在已有的 [box](../concepts/sandbox) 上为单次任务添加 `job_label`。只接受一个固定参数 `short`，其他参数返回退出码 2。

::: code-group
```python [Python]
from best_sandbox import Command, CommandResult

def label(scope, args):
    if tuple(args) != ("short",):
        return CommandResult(stderr="expected short", exit_code=2)
    return scope.execution_id + "\n"

async with box.spawn(execution_id="run-7", commands=[Command("job_label", label)]) as s:
    print((await s.bash("job_label short")).stdout.strip())
    assert (await s.bash("job_label other")).exit_code == 2
```
```ts [TypeScript]
import { Command } from "best-sandbox"
const label = new Command("job_label", (scope, args) => {
  if (args.length !== 1 || args[0] !== "short")
    return { stdout: "", stderr: "expected short", exitCode: 2 }
  return scope.executionId + "\n"
})
const s = await box.spawn({ executionId: "run-7", commands: [label] })
try {
  console.log((await s.bash("job_label short")).stdout.trim())
  console.log((await s.bash("job_label other")).exitCode)
} finally { await s.close() }
```
:::

## 注册范围

通过 `scope.env` 读取 SDK 注入的[环境变量](../concepts/environment)。回调在宿主进程执行，`os.environ` 和 `process.env` 读取的是宿主环境。脚本自行设置的值需要通过参数显式传入，收到后按外部输入校验。

`create` 注册的命令在每个会话中可用。`spawn` 追加的命令只在本次会话中可用。命令重名时拒绝注册。名称必须以小写字母开头，最长 64 个字符，其余字符可使用小写字母、数字、下划线和短横线。`bash`、`python`、`node`、`cat` 等常用命令名被保留。

## 处理失败与重试

宿主最多接收 256 个字符串参数，单个参数长度上限为 8192。应用应进一步约束取值范围，不能信任脚本传入的用户编号或文件名。回调可同步返回，也可异步完成。字符串作为成功输出返回，预期内的失败可通过结果对象表达。

不要在回调里等待同一会话的另一条脚本，否则后者会一直排在当前脚本之后。需要外部写操作时先设计幂等策略。Docker 与 AgentENV 不支持命令回调，可以改用宿主侧 [Service](./service)。
