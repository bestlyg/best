# Env 环境变量

把文件路径、任务标签、语言偏好等非敏感参数放进 `env`。[四种脚本入口](./execution#按语言选择入口)、Bash 内置命令和脚本启动的子进程都能读取。你可以把同一份程序挂进不同会话，只改输入路径。

::: warning 只注入允许脚本读取的数据
脚本可以打印变量、写入工作区或传给其他程序。执行请求、进程参数和容器元数据也可能包含这些值。请把密钥、令牌和登录凭据留在宿主，通过受控的 [Command](../plugins/command) 或 [Service](../plugins/service) 提供必要能力。避免复制整个 `os.environ` 或 `process.env`。
:::

## 从挂载的文件读取输入

两个程序都挂载 `input/numbers.txt`。Python 示例通过 Bash 启动 `input/sum.py`，Node 示例导入 `input/sum.mts`。脚本打印本次任务的标签和计算结果，再调用宿主注册的 `job_label`。下一次独立调用会读到会话自己的标签。

示例需要支持命令回调的后端。按[示例启动说明](../testing#单独启动示例)准备依赖，进入 `examples/environment-py` 运行 `uv run --locked python main.py`，或进入 `examples/environment-ts` 运行 `pnpm start`。在其他项目中先[安装本地 0.3.0 包](../release#使用本地发行包)。

::: code-group
<<< ../../examples/environment-py/main.py{python}

<<< ../../examples/environment-ts/main.ts{ts}
:::

预期输出为四行。

```text
once
42
once
session
```

| 输出来源 | 读取方式 | 结果 |
|---|---|---|
| Bash 或 TypeScript | `printf '%s' "$LABEL"` / `console.log(process.env.LABEL)` | 当前调用的 `once` |
| 挂载的 Python 或 TypeScript 程序 | `os.environ["INPUT_FILE"]` / `process.env.INPUT_FILE` | 从只读文件读到 20 和 22，合计 42 |
| 注册的宿主命令 | `scope.env["LABEL"]` / `scope.env.LABEL` | 当前调用的 `once` |
| 后续独立调用 | `os.environ["LABEL"]` / `process.env.LABEL` | 会话值 `session` |

## 选择变量的作用范围

同名变量按下表从上到下覆盖，不同名称同时保留。省略一个键会继续沿用上一层的值，传空字符串则明确设置为空。

<div class="choice-table">

| 配置位置 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| [TOML](../configuration#环境变量) | 用 `[env]` 为同一部署提供公共默认值，例如 `APP_ENV` | 作用范围最广，后加载的文件可以覆盖同名值。文件中不应包含密钥 |
| 沙箱 | 用 `Sandbox.create` 或 `config.create` 让同一应用打开的会话共用默认输入路径 | 该沙箱的所有会话都能继承，不能在这里存放单次请求的数据 |
| 会话 | 在 `spawn` 指定本轮任务标签，后续多个脚本和命令都能读取 | 会话内的不同步骤也会继承它，单步数据应缩小到一次调用 |
| 单次调用 | 在 `s.run` 或语言快捷方法传入，例如只让本次执行和命令回调看见临时标签 `once` | 下次调用恢复外层值。标签对子进程仍可见，不能用于传递宿主凭据 |

</div>

每次执行都有独立的进程环境。`export LABEL=changed` 对当前 Shell 和它启动的程序有效，后续独立调用不会继承这个更改。共享工作区、相同的逻辑会话编号和[空闲实例复用](../backend/pool)都不会改变这条规则。想让多次调用都使用同一个值，在 `spawn` 时传入即可。

## 宿主命令和服务

`scope.env` 是只读快照，只包含宿主通过上述四层注入的变量。运行时自动设置的 `PATH`、`BEST_SANDBOX_WORKSPACE` 等值只存在于执行环境中。

- [Command](../plugins/command) 看到当前调用合并后的值。脚本自行修改的环境不会回传到宿主。上面的 `job_label` 使用空输入模型。若另行注册带字符串字段 `value` 的 `show_value`，脚本可在 `export LABEL=changed` 后执行 `show_value --value "$LABEL"`。处理器收到的 `request.value` 为 `changed`，`scope.env` 仍保存宿主指定的值。
- [Service](../plugins/service) 通过 `s.call` 直接调用，读取会话默认值。即使有脚本正在执行，服务也看不到该脚本的临时覆盖。
- Docker 和 AgentENV 支持脚本环境变量，仍不支持注册命令回调。自定义后端通过 [RunnerFrame.env](./protocol#请求帧) 获取本次执行所需的变量。

## 文件和变量的边界

挂载的 `.sh`、`.py` 文件通过 `bash input/run.sh` 或 `python3 input/run.py` 执行时可以读环境变量。TypeScript 和 JavaScript 通过 `process.env.LABEL` 读取，使用 `import "./input/show.mjs"` 导入的模块也能访问同一份环境。普通文本中的 `$LABEL` 会原样保留，SDK 不扫描或自动加载 `.env` 文件。

在脚本中使用 `input/numbers.txt` 这类相对路径。在宿主文件 API 中使用 `/input/numbers.txt`。变量中的路径仍受挂载与[文件权限](./permissions)约束。Bash 读取文件时使用 `cat "$INPUT_FILE"`，保留路径中的空格。若脚本需要工作区绝对路径，读取运行时提供的 `BEST_SANDBOX_WORKSPACE`。

## 校验规则

名字区分大小写，首字符是英文字母或下划线，后续字符还可使用数字。值必须为合法的 Unicode 字符串，可以包含换行、等号、引号和空格，不能包含 NUL。合并后所有 `名称=值` 按 UTF-8 计算，每项另计一个终止字节，总量上限为 64 KiB。较大内容请改用[挂载卷](../volumes/vfs#bindings)。

下列名称和前缀由系统保留，设置时会报错。

| 类别 | 保留项 |
|---|---|
| 进程与工作目录 | `PATH`、`HOME`、`TMPDIR`、`LANG`、`PWD`、`OLDPWD`、`SHLVL`、`_` |
| Shell 初始化和解析 | `ENV`、`BASH_ENV`、`BASHOPTS`、`SHELLOPTS`、`IFS`、`CDPATH`、`GLOBIGNORE` |
| Node.js 启动、加载和诊断 | `NODE_OPTIONS`、`NODE_PATH`、`NODE_EXTRA_CA_CERTS`、`NODE_V8_COVERAGE`、`NODE_COMPILE_CACHE`、`NODE_REDIRECT_WARNINGS` |
| 运行时与加载器前缀 | `BEST_SANDBOX_`、`LD_`、`DYLD_`、`PYTHON` |

Windows 原生后端对变量名进行不区分大小写的检查。另保留 `SystemRoot`、`WINDIR`、`COMSPEC`、`PATHEXT`、`TEMP`、`TMP`、`USERPROFILE`、`APPDATA` 和 `LOCALAPPDATA`。个人目录和应用数据目录指向本次执行的临时空间。

内置事件、日志与 `inspect()` 不记录变量表。脚本标准输出、归档内容和自定义日志仍需由应用检查。
