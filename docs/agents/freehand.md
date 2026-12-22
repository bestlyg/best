# FreeHand 的 bash 工具

FreeHand 的模型继续调用 `bash(command, timeout_s)`。示例继承 Python 的 `Agent`，只替换同步的 `tool_bash`，在一个会话中调用 BestSandbox。模型连接、登录状态和工具审批留在 Agent 进程中。

[上游容器方案](https://github.com/microsoft/FreeHand/blob/main/docs/container.md)把整个 Agent 放进联网容器，项目目录可直接写入。这里沿用已有 Agent 运行环境，把脚本交给独立的执行后端。应用挂载的可写卷与宿主项目分开。需要直接访问本地仓库时，显式添加[原生目录挂载](../volumes/bind)。

## 在本地验证

示例固定使用 `freehand-ai==0.1.5`。在仓库根目录完成[开发环境准备](../development)后运行以下命令，无需模型密钥。

```sh
cd packages/sandbox/examples/freehand-py
uv run --isolated --no-dev --locked python main.py
```

先让审批钩子拦下一条命令，再让第一条获准的命令写入工作区、复制到缓存，第二条读出结果。预期打印两行。

```text
42
[exit 0]
```

本机已安装 Docker 且已有 `python:3.12-slim` 时，可改用会话复用与可写直挂。

```sh
uv run --isolated --no-dev --locked python main.py --docker
```

两种方式都使用临时示例目录，退出时清空。要跨应用重启保留内容，请为 `/cache` 分配单独的持久目录。

## 接入点与边界

1. 在同步 Agent 线程上创建一个 `asyncio.执行模块`，由它打开和关闭 Sandbox 会话。每次工具调用使用同一个事件循环，避免把已打开的子进程管道转交给另一个循环。
2. [示例代码](https://github.com/bestlyg/best/blob/main/packages/sandbox/examples/freehand-py/main.py)在执行前等待快照门闩并调用 `pre_bash_hook`。审批通过才向会话传入命令、时限和调用编号。钩子本身只负责拦截。
3. 每次执行都从 `/workspace` 开始。脚本只收到显式授权的文件和环境变量。运行时检查取消标志，退出后调用 `post_bash_hook` 并记录退出码和耗时。工具结果按标准输出、标准错误和状态的顺序返回。
4. 一轮任务结束后关闭会话。此示例覆盖工具调用路径，未调用模型，也没有改动已安装的 FreeHand CLI。它不复现上游完整的日志文件、输出裁剪、宿主项目撤销或后台任务机制。保持项目挂载只读，单独审核生成的成果。

适配依赖 FreeHand 的[工具分派实现](https://github.com/microsoft/FreeHand/blob/f0e2395f46d07c3b55b51c285fd200db9df9979c/src/freehand/runtime/agent.py#L1533-L1614)。升级前请重新检查工具参数、审批、取消及日志接口。若运行在异步应用里，应把这个同步适配器放在独立线程中。
