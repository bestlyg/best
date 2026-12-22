# 可独立启动的示例

每个目录对应一个应用。Python 项目使用自己的 `pyproject.toml` 和 `main.py`，TypeScript 项目使用自己的 `package.json`、`tsconfig.json` 和 `main.ts`。它们通过仓库的 uv 或 pnpm 工作区引用本地 SDK，分别共用 `uv.lock` 和 `pnpm-lock.yaml`。请保留完整源码目录。运行本地示例无需模型密钥、云端账户或 Docker。

框架示例由应用定义 `bash(command)`，工具内部调用绑定到会话的执行函数。SDK 不修改工具列表或系统提示。

## 选择示例

| 主题 | Python | TypeScript | 预期结果 |
|---|---|---|---|
| 第一份报告 | [quickstart-py](./quickstart-py/) | [quickstart-ts](./quickstart-ts/) | `report-1`、`10` |
| 继承后端与会话句柄 | [backend-py](./backend-py/) | [backend-ts](./backend-ts/) | `report,42` |
| Daytona 固定复制任务 | [daytona-py](./daytona-py/) | [daytona-ts](./daytona-ts/) | `orders,42`，默认离线。[`--live`](../docs/backend/sync.mdx#daytona) 会创建计费实例 |
| rclone 目录或只读网关 | [rclone-py](./rclone-py/) | [rclone-ts](./rclone-ts/) | `orders,42`，默认使用内存服务，见[本机接入](../docs/volumes/rclone.mdx) |
| 同步作业接口 | [bridge-py](./bridge-py/) | [bridge-ts](./bridge-ts/) | `orders,42` |
| 组合卷与私有改写 | [volumes-py](./volumes-py/) | [volumes-ts](./volumes-ts/) | `21`、`42` |
| 命令参数与结果校验 | [typed-command-py](./typed-command-py/) | [typed-command-ts](./typed-command-ts/) | `42`、`2` |
| 环境变量和命令回调 | [environment-py](./environment-py/) | [environment-ts](./environment-ts/) | `once`、`42`、`once`、`session` |
| Bash → JavaScript → Python | [javascript-py](./javascript-py/) | [javascript-ts](./javascript-ts/) | `30` |
| 日志和指标 | [plugins-py](./plugins-py/) | [plugins-ts](./plugins-ts/) | `plugins 1 succeeded` |
| RxPY 和 RxJS | [reactive-py](./reactive-py/) | [reactive-ts](./reactive-ts/) | `reactive 1 failed` |
| 后端探针 | [probe-py](./probe-py/) | [probe-ts](./probe-ts/) | `macos ok`、`linux ok`、`wsl ok`、`projfs ok` 或 `winfsp ok` |
| LangChain 工具 | [langchain-tools-py](./langchain-tools-py/) | [langchain-tools-ts](./langchain-tools-ts/) | `LangChain 42` |
| LangChain 中间件 | [langchain-middleware-py](./langchain-middleware-py/) | [langchain-middleware-ts](./langchain-middleware-ts/) | `LangChain middleware 42` |
| DeepSeek Harness | [dsh-py](./dsh-py/) | [dsh-ts](./dsh-ts/) | `DSH Python 42` 或 `DSH 42` |
| DSH 工具调用 Python | 自动启动执行进程 | [dsh-python-ts](./dsh-python-ts/) | `DSH → Python 42` |
| FreeHand 原有 bash 工具 | [freehand-py](./freehand-py/) | Python 框架 | `42`、`[exit 0]`，可选 `--docker` |
| Pi Agent | [piagent-py](./piagent-py/) | [piagent-ts](./piagent-ts/) | `Pi Agent 42` |

## 在示例目录运行

Python 示例使用 Python 3.11 以上版本，Node 示例使用 Node.js 22.19 以上版本。使用支持 Seatbelt 的 macOS、装有 Bubblewrap 的 Linux，或已配置 [WSL2](../docs/backend/wsl.mdx) 的 Windows，详见[后端要求](../docs/backends.mdx)。以下两组命令分别从仓库根目录开始，可将目录名替换为表中同一列的任意项目。

```sh
cd examples/quickstart-py
uv run --locked python main.py
```

uv 会自动准备依赖。需要单独的临时环境时可以用 `uv run --locked --isolated --no-dev python main.py`。执行 JavaScript 的 Python 示例还需要 Node.js。

```sh
cd examples/quickstart-ts
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
pnpm run typecheck
```

TypeScript 示例使用 Node.js 22.19 以上版本直接运行 `main.ts`。完成首次安装后，在示例目录执行 `pnpm start`。使用 TypeScript SDK 的示例会先构建本地 SDK。`dsh-python-ts` 通过 uv 启动私有 Python 执行进程，详情见[项目说明](./dsh-python-ts/)。

探针默认使用自己目录内的 `sandbox.toml`。传入自定义配置时，路径相对于启动目录解析。使用外部云端配置可能产生费用，详见[实例复用验证](../docs/testing.mdx#核对云端实例复用)。

## 一次验证所有项目

在仓库根目录运行以下命令。测试会进入每个项目，启动程序并比对输出，随后检查全部 TypeScript 项目的类型。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm run examples
```
