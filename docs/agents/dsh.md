# DeepSeek Harness 工具接入

保留 DSH 中原有的 `bash` 名称和 `command` 参数，在工具的 `execute` 里调用沙箱。应用决定工具是否对模型可见，也负责审批和结果渲染。以下两种方式都不会通过 MCP 自动发现工具。

## 优势与限制

- **优势**　工具的 `execute` 能复用原调用编号和取消信号，执行函数可以留在 Node，也可以交给已有的 Python 逻辑。
- **限制**　工具必须由应用显式接线。跨进程示例还需要维护消息边界、进程退出和重新启动。
- **如何选择**　默认优先在 TypeScript 进程内执行。只有依赖 Python 侧组件时再加子进程，并确认整进程取消是否符合任务要求。

## TypeScript 进程内执行

在已有工具定义中，将原先负责启动命令的函数替换为 `session.bindRuntime("bash", { timeout: 10 })`，把 `exec.callId` 和 `exec.signal` 从框架传给它。多次请求共用同一个工具对象时，可用 Node 的 `AsyncLocalStorage` 将执行函数限定在本次请求内。工具执行时使用同一会话的卷、环境和权限。会话结束前等待所有调用完成。

```sh
pnpm add best-sandbox @deepseek-ai/dsh-tools@0.2.2-rc.5
```

示例在空的 Cordis 上下文中离线运行，应用初始化时只定义一个 `bash` 工具。已有同名工具的应用只需修改原实现，不要再调用 `ctx.tools.register`。如果内置工具不开放执行器配置，先在框架的工具装配处替换原实现。创建会话本身不会接管它。

<<< ../../examples/dsh-ts/main.ts{ts}

示例在创建沙箱之前就已完成工具注册。缺少执行上下文时，调用会失败。绑定后通过 `ctx.tools.executable("bash")` 发起两次真实调用，检查工具清单、调用 ID 和工作区文件。`definitions()` 在绑定前后保持一致，始终只有应用声明的 `bash`。

## 私有 Python 进程

如果必须用 Python SDK，DSH 的 `bash` 也可以调用应用私有的 Python 子进程。进程不向模型声明任何工具。示例在创建沙箱之前就已完成工具注册。缺少执行上下文时，调用会失败。绑定后通过标准输入输出传输每行一条 JSON 消息，适合验证同一台机器上的跨语言调用。

1. TypeScript 应用用 uv 启动一次 `examples/dsh-py/main.py --stdio`，一个进程对应一个会话。
2. DSH 工具从已验证的参数取出 `command`，从执行上下文取出 `callId`，向子进程写入这两个字段。
3. Python 只执行绑定好的 Bash，返回包含 `call_id`、`exit_code`、`stdout` 和 `stderr` 的执行结果。应用核对调用 ID，按原协议返回输出。
4. 关闭输入后，会话和沙箱依次释放。示例每次只接受一个请求。取消时会终止整个示例进程，后续任务应重新建立进程。需要逐次取消或并发调用时建议使用上方的进程内方式。

::: code-group
<<< ../../examples/dsh-py/main.py{python} [Python 执行端]

<<< ../../examples/dsh-python-ts/main.ts{ts} [TypeScript 调用端]
:::

这是示例应用的私有通信约定。标准输出只传递结果，日志写入标准错误。生产环境应限制请求长度、验证消息、处理异常退出，并按授权范围隔离进程。

## 在本地验证

完成[示例环境准备](../testing#单独启动示例)后，从仓库根目录执行。最后一项依赖同一仓库中的 `dsh-py`，会自动启动 Python 子进程。

```sh
(cd examples/dsh-ts && pnpm start)
(cd examples/dsh-py && uv run --locked python main.py)
(cd examples/dsh-python-ts && pnpm start)
```

预期依次输出 `DSH 42`、`DSH Python 42` 和 `DSH → Python 42`。
