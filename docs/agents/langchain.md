# LangChain 工具接入

保留应用的 `@tool` 或 `tool` 定义。模型继续调用 `bash(command)`，工具通过闭包使用当前会话绑定的执行函数。LangChain 继续负责生成参数结构、校验输入和执行应用的中间件。

::: code-group
```sh [Python 安装]
uv add best-sandbox 'langchain>=1.6,<2' 'langchain-core>=1.9.4,<2'
```
```sh [TypeScript 安装]
pnpm add best-sandbox langchain@^1.6.11 @langchain/core@^1.5.4 zod@^4.6.7
```
:::

## 直接调用工具

下面的 `bash_tool` / `bashTool` 属于示例应用。它接收一个 [RuntimeExecutor](../harness#从一个-bash-工具开始)，向模型只公开 `command`。如果已经有此工具，直接替换其内部执行依赖。示例先写入 `21`，再通过原工具读取并计算出 `42`。

::: code-group
<<< ../../examples/langchain-tools-py/main.py{python} [Python]

<<< ../../examples/langchain-tools-ts/main.ts{ts} [TypeScript]
:::

Python 使用异步 `ainvoke`。TypeScript 从 LangChain 回调配置里读取 `signal`，模型无需填写取消参数。示例的输出协议是文本，若原工具返回 JSON，请在同一个位置沿用原有的序列化逻辑。

## Agent 中间件

以下示例运行真实的 `create_agent` / `createAgent` 循环，用固定模型响应代替外部模型服务。应用只配置一个 `bash`，原有审计中间件照常记录两次工具调用。测试同时检查工具参数、系统提示和会话文件。SDK 不向模型请求附加工作区说明。

::: code-group
<<< ../../examples/langchain-middleware-py/main.py{python} [Python]

<<< ../../examples/langchain-middleware-ts/main.ts{ts} [TypeScript]
:::

每次任务在自己的会话内构造工具。若图实例由多个用户共享，应从每次调用的受信上下文获取对应执行器，避免共享可变的会话引用。工具已有的审批逻辑应在调用执行器之前运行。

## 在本地验证

完成[环境准备](../testing#单独启动示例)后，从仓库根目录运行。

::: code-group
```sh [Python]
(cd examples/langchain-tools-py && uv run --locked main.py)
(cd examples/langchain-middleware-py && uv run --locked main.py)
```
```sh [TypeScript]
(cd examples/langchain-tools-ts && pnpm start)
(cd examples/langchain-middleware-ts && pnpm start)
```
:::

预期分别输出 `LangChain 42` 和 `LangChain middleware 42`。若依然出现额外工具，检查应用是否仍加载旧的工具工厂或中间件。若会话里没有结果文件，检查现有处理函数是否仍在启动本机进程。
