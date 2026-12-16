<script setup>
import SequenceDiagram from "../.vitepress/theme/SequenceDiagram.vue"
</script>

# Command 命令回调

脚本执行 `quote --quantity 2`，宿主收到数量为整数 `2` 的订单，脚本从标准输出读到 `{"total":42}`。用 [Python Command](../api/python/command) 或 [TypeScript Command](../api/typescript/command) 注册这项能力。定价规则、真实客户端和凭据都留在宿主。

## 优势与限制

- **优势**　脚本可以在运行中用一条命令调用宿主。输入和输出按模型校验，查询所需的凭据可以一直留在宿主。
- **限制**　需要[支持命令回调的后端](../backends#capabilities)。处理器已经产生的副作用不会随输出校验失败或脚本取消而撤销。
- **如何选择**　固定的查询结果优先用[文件卷](../volumes/volume)。由脚本决定参数和时机时用命令，只有宿主可以决定何时发起的操作用 [Service](./service)。

## 参数与返回方式 {#comparison}

默认用[命名选项](#命令行选项)，字段名明确，增加可选字段也不影响旧命令中的参数顺序。原有工具习惯用 `scout report` 时，可为少数必填字段声明[位置参数](#位置参数与执行中的文件)。同一字段不能混用位置和命名两种写法。解析后的结果都交给输入模型校验。

<div class="choice-table">

| 输出方式 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| `value` 文本 | 返回字符串时直接写标准输出，适合把单个值交给 Shell 管道 | 没有附加字段或自动换行。调用方需要与处理器约定文本格式 |
| `value` JSON | 对象、数字等非字符串结果序列化为一行 JSON，方便下游按字段读取 | 下游需要解析 JSON。结果占用标准输出预算，无法单独指定退出码 |
| [`streams`](#分别返回摘要和文件) | 可分别设置标准输出、错误和退出码。指定文件输出后，能让脚本从文件读完整正文 | 必须声明对应模型字段并控制各项预算。文件限 UTF-8 和 8 MiB，非零退出时不写入 |

</div>

需要把已生成的清单交给命令时，使用 `file_input` / `fileInput` 声明文件选项。需要把结果留给后续步骤时，配合 `file_output` / `fileOutput`，具体见[读写示例](#完整示例)。

## 定义输入、输出和处理器

每个命令都需要 `input`、`output` 和 `handler`。Python 传入两个 Pydantic v2 模型类，Node 传入两个 Zod 4 模式。宿主可用同步或异步函数实现处理器。命令选项从输入模型生成，字段的必填性、默认值和取值范围只需在模型里声明一次。

<SequenceDiagram
  title="脚本通过 quote 查询两件商品的总价"
  :actors="['脚本', '宿主 SDK', '业务处理器']"
  :steps="[
    [1, 2, 'quote --quantity 2'],
    [2, 3, '校验后传入订单对象'],
    [3, 2, '返回总价 42', 'reply'],
    [2, 1, '校验并写出 JSON', 'reply'],
  ]"
/>

图中省略了负责转发的 Runner。输入校验失败时，SDK 直接向脚本返回错误。输出校验失败时，处理器已经运行，调用外部服务产生的变更可能已经生效。

在仓库中按[示例启动说明](../testing#单独启动示例)准备依赖。在 `examples/typed-command-py` 运行 `uv run --locked python main.py`，或在 `examples/typed-command-ts` 运行 `pnpm start`。在已有的 SDK 项目中直接导入校验库时，使用 `uv add 'pydantic>=2.11,<3'` 或 `pnpm add zod@^4` 声明应用依赖。

::: code-group
<<< ../../examples/typed-command-py/main.py{python} [Python]

<<< ../../examples/typed-command-ts/main.ts{ts} [TypeScript]
:::

两个程序都打印两行。第一行的 `42` 来自输出对象的 `total`。第二行的 `2` 是 `quote --quantity 0` 的退出码，数量低于下限，处理器没有执行。

## 命令行选项

Python 使用标准库 [argparse](https://docs.python.org/3/library/argparse.html)，Node 使用 [node:util.parseArgs](https://nodejs.org/api/util.html#utilparseargsconfig)。注册时 SDK 读取输入模型的 JSON Schema，按顶层字段建立长选项。调用时先解析选项和基础类型，再交给 Pydantic 的 `model_validate` 或 Zod 的 `parseAsync` 校验。

| 模型中的字段 | 脚本写法 | 交给输入模型的值 |
|---|---|---|
| 整数 `quantity` | `--quantity 2` 或 `--quantity=2` | 数字 `2` |
| 字符串 `sku` | `--sku 001` | 字符串 `"001"`，保留前导零 |
| 布尔值 `gift` | `--gift` 或 `--no-gift` | `true` 或 `false` |
| 字符串数组 `tags` | `--tags red --tags 'large box'` | `["red","large box"]` |
| 对象 `meta` | `--meta '{"rate":3}'` | 一个对象，内部字段由嵌套模型校验 |
| 有默认值的字段 | 省略该选项 | 由模型填充默认值 |

表中各行是独立的字段示例。上面的 `quote` 只声明了 `quantity`。如果再声明 `tags` 和 `gift`，脚本就可以调用 `quote --quantity 2 --tags red --tags blue --no-gift`。

- 使用输入模型公开的字段名，大小写保持一致。选项名以英文字母开头，后续允许字母、数字、下划线和短横线。`no-` 前缀保留给布尔开关。
- 负数和以短横线开头的文本用等号形式，如 `--offset=-3`。数字采用 JSON 数字格式。字段包含多种可选类型时，建议明确使用字符串并在模型中定义转换。
- 未声明的位置参数、独立的 `--`、未知选项、缩写、缺少选项值和重复的单值选项都会失败。`--gift --no-gift` 也属于重复。仅数组允许重复，按出现顺序收集。
- 无参命令使用空的 `BaseModel` 子类或 `z.strictObject({})`。脚本直接调用命令名即可。
- Runner 的[内部协议](../concepts/protocol#宿主回调)最多传递 256 个参数，每个长度上限为 8192。选项名和值分开写时各占一项。

## 处理结果和错误

处理器的第一个参数是 [SessionScope](../concepts/scope)，第二个参数是校验后的输入。Python 处理器返回输出模型实例。TypeScript 中，输入包含转换时，处理器接收 `z.output<typeof input>`。输出包含转换时，处理器返回 `z.input<typeof output>`，SDK 执行最终转换。

| 结果 | 退出码 | 标准输出 | 标准错误 |
|---|---|---|---|
| 校验成功 | `0` | 字符串原样输出，其他结果为一行紧凑 JSON，末尾有换行 | 空 |
| 选项解析或输入校验失败 | `2` | 空 | `Invalid command input` |
| 处理器抛出异常 | `1` | 空 | `Command failed` |
| 输出校验或序列化失败 | `1` | 空 | `Invalid command output` |

需要纯文本时，将输出设为 Python 的 `RootModel[str]` 或 TypeScript 的 `z.string()`。如需末尾换行，处理器应在字符串中显式添加 `\n`。输出模型只声明允许脚本看到的字段。错误提示使用固定文本，避免将校验细节和宿主异常带回脚本。

宿主单独测试命令时可调用 `invoke`，传入结构化对象，依次执行输入校验、处理器和输出校验。下面复用示例中的命令和已打开会话。

::: code-group
```python [Python]
result = await command.invoke(session.scope, Order(quantity=2))
assert result.exit_code == 0
assert json.loads(result.stdout) == {"total": 42}
```

```ts [TypeScript]
const result = await quote.invoke(session.scope, { quantity: 2 })
console.log(result.exitCode, JSON.parse(result.stdout).total) // 0 42
```
:::

## 授权与注册范围

`commands` 中的每一项都必须是 `Command` 实例。SDK 在注册时检查，失败时不会创建会话。`Sandbox.create` 注册的命令在所有会话中可用。`spawn` 追加的命令只在当前会话中可用。命令名必须唯一，以小写字母开头，最长 64 个字符，后续允许小写字母、数字、下划线和短横线。`bash`、`python`、`node`、`cat` 等常见名称已保留。

处理器在宿主进程中执行。使用 `scope.identity` 和宿主权限判断访问范围，用 `scope.env` 读取本次调用的[环境变量](../concepts/environment)。脚本可以任意构造参数，即使某个编号通过模型校验，也仍需检查调用者对该资源的访问权。

输出校验发生在处理器执行之后，无法撤销已发生的写入。对外部写操作要考虑幂等性。处理器中不要等待同一会话的下一条脚本，以免相互等待。[不支持命令回调的后端](../backends)可在宿主使用 [Service](./service)。

## 位置参数与执行中的文件

为字段声明位置后，`scout report --list` 与 `scout --query report --list` 生成相同的输入。最后一个位置字段可以是字符串数组，收集剩余词，例如 `scout sales report --list` 得到 `["sales", "report"]`。同一字段混用位置参数和命名选项会返回 2。也可以使用重复选项，例如 `--path a --path b`。

### 分别返回摘要和文件

默认 `value` 模式把通过校验的结果写到标准输出。若命令要在当前目录写文件，或自定义标准错误和退出码，选择 `streams`。在输出模型里声明需要的字段。

| Python / TypeScript | 类型和限制 | 脚本可见行为 |
| --- | --- | --- |
| `stdout` | UTF-8 字符串，受输出预算限制 | 标准输出，默认空 |
| `stderr` | UTF-8 字符串，可设置独立预算 | 标准错误，默认空 |
| `exit_code` / `exitCode` | 0–255 的整数，默认 0 | 非零时保留两路文本，丢弃文件内容 |
| `file` | 可选 UTF-8 字符串，最多 8 MiB | 成功且指定输出选项时，将正文原子写入目标文件 |

#### 配置大摘要与文件的预算

`streams` 模式按 UTF-8 字节数校验每次回调的文本。默认两路文本合计最多 1 MiB。用 [ResourceLimits](../toml/sandbox) 指定标准错误的独立上限后，输出预算只约束标准输出。下面的设置允许两路文本各返回 1,000,000 字节，另可写入一个 8 MiB 文件。

::: code-group
```python [Python]
from best_sandbox import ResourceLimits, Sandbox

limits = ResourceLimits(output_bytes=1_000_000, stderr_bytes=1_000_000)
box = Sandbox.create(limits=limits, commands=[scout])
```

```ts [TypeScript]
import { Sandbox } from "best-sandbox"

const limits = { outputBytes: 1_000_000, stderrBytes: 1_000_000 }
const box = Sandbox.create({ limits, commands: [scout] })
```
:::

校验失败时命令返回 1，保留原文件。校验通过后，Runner 还会对整条脚本实际输出的字节数计量。脚本里的其他指令也会消耗这份预算。输出多份摘要时可用重定向或管道，只把需要的文本打印给调用方。单次脚本的 `max_output_bytes` / `maxOutputBytes` 只控制脚本输出，宿主回调读取 `scope.limits` 中的沙箱配置。

#### 完整示例

下面的命令在同一条 Shell 中读取上一步的输入，将完整内容写到 `list.tsv`，并单独打印一行摘要。将 `scout` 放入创建沙箱时的 `commands` 即可运行。

::: code-group
```python [Python]
from pydantic import BaseModel
from best_sandbox import Command

class Lookup(BaseModel):
    query: list[str]
    within: str | None = None
    output: str | None = None

class Answer(BaseModel):
    stdout: str
    stderr: str = ""
    exit_code: int = 0
    file: str | None = None

def lookup(scope, request: Lookup) -> Answer:
    text = request.within or " ".join(request.query)
    if request.output:
        return Answer(stdout="list ready\n", file=text)
    return Answer(stdout=text)

scout = Command("scout", input=Lookup, output=Answer, handler=lookup,
                positionals=["query"], file_input="within", file_output="output",
                result_mode="streams")
```
```ts [TypeScript]
import { Command } from "best-sandbox"
import { z } from "zod"

const scout = new Command("scout", {
  input: z.object({
    query: z.array(z.string()),
    within: z.string().optional(), output: z.string().optional(),
  }),
  output: z.object({
    stdout: z.string(), stderr: z.string().optional(),
    exitCode: z.number().int().min(0).max(255).optional(),
    file: z.string().optional(),
  }),
  positionals: ["query"],
  fileInput: "within",
  fileOutput: "output",
  resultMode: "streams",
  handler: (_, req) => {
    const text = req.within ?? req.query.join(" ")
    return req.output ? { stdout: "list ready\n", file: text } : { stdout: text }
  },
})
```
:::

```bash
cd "$BEST_SANDBOX_WORKSPACE" && mkdir -p tmp && cd tmp
echo seed > prior.tsv
scout query --within prior.tsv --output list.tsv && cat list.tsv
```

预期输出为两行，第一行是 `list ready`，第二行是 `seed`。来宾按当前目录和脚本权限读取最多 2 MiB UTF-8 正文，填入 `within`。处理器收到的 `output` 是来宾路径，不能用它打开宿主文件。大结果按 256 KiB 分块传输。指定输出路径时必须提供 `file`，省略路径时应省略文件字段。写入失败时不打印成功摘要。后续脚本能否读取成果取决于[提交策略](../concepts/workspace#传输与提交)。

宿主调用 `invoke` 时取得校验后的 `CommandResult`，由宿主自行处理 `file`，不会在宿主机按命令参数写文件。
