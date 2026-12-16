# 参与开发

修改 BestSandbox 源码时，先从仓库根目录的 [AGENTS.md](https://github.com/bestlyg/best-sandbox/blob/main/AGENTS.md) 查找模块和测试。为应用接入 SDK 时，请看[快速接入](./guide)或将 [AI 纯文本指南](/llms.txt)交给编程助手。

接手已有任务时，在仓库根目录打开新会话。可以将下面这段话和任务目标一起发给编程助手。

> 先读 AGENTS.md，核对分支、最近提交和未提交的改动。沿任务涉及的调用路径定位源码和测试，列出需要同步的 SDK、Runner 与文档，再按本次任务要求继续。

## 跑通一次调用

按[从仓库构建](./testing#从仓库构建)准备 uv、pnpm 和 Rust，在仓库根目录安装依赖并构建。下面两段命令分别从根目录开始。

::: code-group
```sh [Python]
cd examples/quickstart-py
uv run --locked python main.py
```

```sh [TypeScript]
cd examples/quickstart-ts
pnpm start
```
:::

两个程序都应先打印 `report-1`，再打印 `10`。第一行来自 Bash 调用的宿主命令，第二行来自 Python 或 TypeScript 对三个数字求和。两次执行启动不同的进程，通过同一会话的工作区交换文件。

| 看到的现象 | 先检查哪里 |
|---|---|
| 解释器没有启动 | [运行时](./concepts/runtime)是否启用、[后端](./backends)是否支持回调、执行端能否找到匹配的 Runner |
| 命令没有返回任务编号 | [命令注册范围](./plugins/command#授权与注册范围)、脚本退出码、标准错误和宿主参数校验 |
| 第二条脚本找不到之前写入的文件 | 是否复用同一会话、首条命令的终态与[提交策略](./concepts/workspace#传输与提交) |
| 宿主能读文件，脚本无法按需读取 | 两个快速示例使用同步模式。用目标后端的[实际挂载测试](./testing#执行矩阵)核对源站请求 |

## 怎样划分改动

- **应用**决定业务身份、权限和资源范围。把授权结果转换成[隔离键](./concepts/identity)、挂载表和受信回调。业务检索、执行位置路由、历史文件筛选和快照保留规则由应用维护。
- **两个 SDK** 各自管理会话、授权后的文件视图和后端调度。通用行为应在两端有相同的默认值、错误语义和回写规则。语言特有的类型、异步接口和平台限制需在对应 API 页面说明。
- **Rust Runner** 负责进程隔离、文件投影和脚本执行。调整[运行协议](./concepts/protocol)时检查请求、回调、终态和来宾部署。改变协议含义时同步更新版本和拒绝不匹配版本的测试。
- **扩展**沿用[已有工具的接口](./harness)。让脚本调用宿主逻辑用 Command，仅供宿主访问用 Service，日志与指标用[生命周期插件](./plugins/plugin)。第三方框架依赖由独立示例项目声明。

公开类型用名称表达归属，例如 `VolumeOptions`。Python 和 TOML 用下划线分词，TypeScript 字段用小驼峰。当前项目允许破坏性变更。移除或改名时一并更新导出、配置解析、测试、示例和参考页，删除旧入口和别名。拒绝旧字段的测试可以保留。

## 从传输时限追踪一次跨语言变更

假设脚本时限只有 1 秒，首次上传工作区却花了 3 秒。增量模式下，文件准备和回收各有独立的传输时限。只要上传未超过传输时限，脚本仍应获得完整的 1 秒。可沿现有的传输时限字段检查各层实现。

| 顺序 | 查看位置 | 核对内容 |
|---|---|---|
| 1. 配置 | [TOML](./toml/sandbox#limits-transfer-seconds)、[Python](./api/python/resourcelimits#resourcelimits-transfer-seconds)、[TypeScript](./api/typescript/resourcelimits#resourcelimits-transferseconds) | `limits.transfer_seconds` 和 `limits.transferSeconds` 都接受 1 至 3600 的整数，省略时有效值为 120 秒 |
| 2. 解析 | Python 的 `config.py`，TypeScript 的 `config.mts` 和 `limits.mts` | 对照配置文件和直接构造两条路径，检查字段名转换及非法值 |
| 3. 执行 | 两端的 `core` 和 `backends` 模块，Rust 的 `runtime/src/main.rs` | Runner 通过[阶段通知](./concepts/protocol#增量模式的阶段通知)标记进入执行和回收，宿主按阶段切换计时器 |
| 4. 失败处理 | [工作区提交策略](./concepts/workspace#传输与提交) | 脚本超时且收到完整终态时按策略处理。传输中断时保留原工作区，避免重放有副作用的命令 |

在仓库根目录复测。构建会更新原生 Runner 和 TypeScript 产物。

```sh
pnpm run build
uv run --locked pytest -q python/tests/test_incremental.py
node --test typescript/test/incremental.test.mjs
```

Python 测试主动延迟文件传输，检查短时限脚本仍能执行。Node 测试让后端停在回收阶段，检查超时后保留原文件且只执行一次。要确认云端行为，还需在目标模板上[复测增量传输与租约](./testing#复测增量传输与跨进程租约)。

## 哪些文档需要一起改

| 改动 | 对应位置与验证 |
|---|---|
| 源码目录、构建方式或长期设计决定 | 更新仓库的 `AGENTS.md` 和[架构说明](./architecture)，保留从源码到测试的路径 |
| 对外导出、字段或配置 | 按[生成规则](./release#更新-api-参考)维护独立 API 页和 [TOML 字段参考](./release#更新-toml-字段参考)，补齐类型、默认值、约束和失败行为 |
| 安装、导入、使用方式或安全边界 | 同步用户指南、相关示例和 `docs/public/llms.txt`。根目录与两个包的 README 保持一致 |
| 新框架或概念 | 各自建立页面并登记侧栏。框架示例放入 `examples/` 的独立项目，加入 `test-examples.mjs` |
| 同一抽象的新实现或策略 | 从[实现索引](./concepts#implementations)找到对照表，补齐适用场景、优势、限制与详情链接。写清默认行为、依赖和验证范围，标明内置实现与应用示例 |
| 平台支持 | 记录实际运行环境、跳过条件和可复测命令，区分模拟协议、真实挂载和生产部署 |

维护[架构与流程图](./architecture#diagrams)时，在对应的 Markdown 页内修改图题和步骤。时序图 `SequenceDiagram` 用从 1 开始的列号指定发送方与接收方，返回消息加 `reply` 显示为虚线。流程图 `DecisionDiagram` 的每行依次填写判断条件、向右的选项、右侧结果、向下的选项，最后的结果写在 `end`。可点击的架构图和公共样式位于 `docs/.vitepress/theme/`。图旁保留关键行为的文字说明，方便离线搜索和文本阅读。

在已构建的仓库里，运行 `uv run --locked pytest -q integration/test_llms.py` 验证纯文本指南中的程序。运行 `pnpm run examples` 核对独立示例。更新站点后运行 `pnpm run docs:build` 和 `pnpm run docs:test`，后者需要 Chrome。文档上线与 SDK 发布分别按[构建与发布](./release)核对。

## 交给下一位开发者

在任务说明中保留验收条件、分支与提交、尚未提交的文件、关键取舍和下一步。测试记录应包含命令、平台和跳过项。用对应提交的 CI 记录核对远端结果。长期决定写入相应的仓库文档，避免依赖私人对话、临时验证目录和本机凭据。
