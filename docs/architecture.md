<script setup>
import ArchitectureDiagram from "./.vitepress/theme/ArchitectureDiagram.vue"
import SequenceDiagram from "./.vitepress/theme/SequenceDiagram.vue"
</script>

# 架构与执行流程

应用通过 Python 或 TypeScript SDK 管理会话。内置后端把脚本交给执行环境里的 Rust Runner。宿主保留挂载表、回调函数和源站凭据，向 Runner 发送本次执行需要的文件视图、脚本、参数和可用命令名。

## 宿主与执行环境 {#layers}

<ArchitectureDiagram />

点击图中任一节点可查看对应指南。本地执行时，宿主与脚本可以在同一台机器上。选择 [Cube](./backend/cube) 时，SDK 仍在应用一侧，Runner 和解释器运行在远端 VM 内。

宿主可以直接注册本语言的函数和对象。两端共用 Rust 的运行协议和平台隔离实现，入口在 `runtime/src/main.rs`。在[支持双向通信的后端](./backends#capabilities)上，脚本还可以通过 Runner 向宿主请求文件或调用已注册的命令。

| 层 | 由谁实现 | 主要职责 |
|---|---|---|
| Agent 工具 | 应用现有的工具处理函数 | 参数结构、调用 ID、取消信号、结果格式 |
| 应用 | 业务宿主 | 确定身份、接入鉴权、选择数据、控制会话生命周期 |
| SDK | Python 或 TypeScript | 会话、执行队列、事件、受信回调 |
| [VFS](./volumes/vfs) | 宿主 SDK | 挂载表、路径权限、同步差异、工作区快照与恢复 |
| [Volume](./volumes/volume) | 内置卷、[OpenDAL](./volumes/opendal) 或自定义实现 | 实际存储、条件提交、范围读取 |
| Backend | 平台适配器 | 分配实例、传输请求、处理取消、回收资源 |
| Runner | Rust 独立可执行程序 | 投影文件、选择系统隔离策略、执行脚本并收集结果 |

## 一次执行经过哪些步骤

以[两次调用生成一份报告](./concepts#一份报告的生命周期)为例。默认延迟分配时，第一次执行才打开后端。第二个脚本能读到第一个脚本提交的文件，两个进程的变量彼此独立。

<SequenceDiagram
  title="同一个会话，两个脚本进程"
  :actors="['应用', '会话', '执行后端']"
  :steps="[
    [1, 2, 'spawn 创建会话'],
    [1, 2, 'Bash 写入订单'],
    [2, 3, '打开句柄，执行脚本'],
    [3, 2, '退出码与订单文件', 'reply'],
    [2, 1, '回写文件，返回结果', 'reply'],
    [1, 2, '运行汇总脚本'],
    [2, 3, '沿用句柄，启动新进程'],
    [3, 2, '返回报告文件', 'reply'],
    [2, 1, '回写报告，返回结果', 'reply'],
    [1, 2, '关闭会话'],
    [2, 3, '释放句柄'],
  ]"
/>

1. 宿主调用 `Sandbox.create`，指定身份、后端、共享挂载和插件。此时不会申请 VM。
2. `spawn` 生成新的 `sandboxId`，合并会话挂载与命令，校验权限和能力。文件 API 与 Service 直接在宿主侧调用。
3. `run_file` / `runFile`、`run` 及快捷方式 `bash`、`python`、`ts`、`js` 创建 `callId`，记录 `execution.start` 并排队。排队时间不计入脚本时限。增量模式下[文件准备、脚本执行和结果回收分别计时](./concepts/execution#文件传输与执行时限)。SDK 按策略过滤目录，给同步卷记录文件版本，给实时卷登记回调。
4. SDK 默认在首次执行时打开执行句柄，也可在[创建会话时预分配](./concepts/session#何时分配计算资源)。后端可返回 `instanceId`，并将请求交给运行时。脚本可以读取已授权文件并调用显式注册的命令，无法直接获得宿主服务对象。
5. SDK 按[提交策略](./concepts/workspace#传输与提交)处理暂存文件，默认要求退出码为零。写回时检查差异、权限和文件版本，再逐项应用修改。实时卷的写入可以在执行期间生效。SDK 记录 `execution.end`，返回结果或抛出异常。
6. 关闭会话会取消未完成的执行并释放句柄。关闭 Sandbox 会释放后端保留的空闲资源。持久数据由应用选择的卷管理。

## 按问题查看流程图 {#diagrams}

| 想弄清的问题 | 对应流程 |
|---|---|
| Agent 里的 `bash` 在哪里切换到沙箱执行？ | [工具调用时序](./harness#从一个-bash-工具开始) |
| Cube 怎样申请 VM、连接来宾并运行脚本？ | [Cube 两条链路](./backend/cube#两条链路的认证) · [Runner 自动部署](./concepts/protocol#guest-setup) |
| 脚本读取远端文件，什么时候会下载正文？ | [挂载模式判断](./volumes/modes#先判断这个挂载是否受模式影响) · [HTTP 范围读取](./volumes/http#按需读取与一致性) |
| 脚本调用宿主命令时，谁校验参数和返回值？ | [Command 回调](./plugins/command#定义输入、输出和处理器) |
| 退出码非零时，工作区会留下什么？ | [暂存文件提交策略](./concepts/workspace#commit) |
| 关闭会话后，还会保留 VM 吗？ | [实例池回收条件](./backend/pool#一次复用的过程) |

修改源码时，可跟随[参与开发](./development)中的传输时限示例定位实现和测试。

## 设计扩展时如何选择

先确定任务调度、计算资源和数据分别由谁管理，再决定扩展哪一层。

| 需要实现的行为 | 建议扩展点 | 需要处理的约束 |
|---|---|---|
| 为任务指定隔离键和执行上下文 | [Identity](./concepts/identity) 和 [Scope](./concepts/scope) | 存储范围、会话生命周期 |
| 将远端对象映射成文件 | [Volume](./volumes/volume) 与 [挂载表](./volumes/vfs#bindings) | 相对路径、大小上限、读写能力和版本冲突 |
| 让脚本显式调用宿主逻辑 | [Command](./plugins/command) | 验证参数与授权，约束输出，避免隐式重试 |
| 仅供宿主调用的数据接口 | [Service](./plugins/service) | 按当前作用域鉴权 |
| 接入日志和指标 | [生命周期插件](./plugins/plugin)与[日志插件](./plugins/logger) | 快速返回，避免记录机密，按 ID 关联 |
| 使用已有计算平台 | [自定义后端](./backend/custom) | 执行隔离、传输、释放、取消与容量 |
| 接入已有 Agent 工具 | [运行时绑定](./harness) | 在工具内部调用会话执行函数，保留原名称、参数和审批 |

## 运行协议

SDK 将授权后的文件视图和执行参数交给后端。共享 Runner 使用逐行 JSON 传输请求、回调与最终结果。对接其他计算平台时，先核对[运行协议中的帧结构](./concepts/protocol)，再决定是否直接使用 Runner。

## 部署边界

本地后端依赖系统提供的隔离机制。本地安装包提供对应平台的 Rust 二进制，Node 默认执行 Bash 与 TypeScript 时无需安装 Python。远程后端在分配实例后[检查并按需上传 Runner](./concepts/protocol#guest-setup)。执行端仍需提供所选解释器和系统依赖。自定义 Backend 负责落实自身的隔离约定。处理对抗性代码时，需要在宿主以外配置进程数、CPU、磁盘与网络限制。请先核对[后端支持范围](./backends)与[验证矩阵](./testing)。 [隔离边界](./concepts/isolation)列出了宿主与执行环境各自需要承担的责任。
