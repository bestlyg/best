# 双端架构与运行协议

Python 与 TypeScript 各自在宿主中实现 Session、授权、存储和后端调度。它们使用同一份 `runtime/src/main.rs` 处理进程隔离和来宾文件视图。选择这个边界有两个原因。宿主可以直接注册本语言的函数和对象，避免把凭据或回调序列化。操作系统隔离策略只有一份实现，可以对两端运行相同的契约测试。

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

1. 宿主调用 `Sandbox.create`，指定身份、后端、共享挂载和插件。此时不会申请 VM。
2. `spawn` 生成新的 `sandboxId`，合并会话挂载与命令，校验权限和能力。文件 API 与 Service 直接在宿主侧调用。
3. `run_file` / `runFile`、`run` 及快捷方式 `bash`、`python`、`ts`、`js` 创建 `callId`，记录 `execution.start` 并排队。轮到此调用时开始计算超时。SDK 按策略过滤目录，给同步卷记录文件版本，给实时卷登记回调。
4. SDK 在首次需要时打开执行句柄，读取后端提供的可选 `instanceId`。后端将请求交给运行时。脚本可以读取文件并调用显式注册的命令，无法直接获得宿主服务对象。
5. 同步模式下，退出码为零时 SDK 先检查返回的文件差异和权限，再逐项应用修改。实时卷的写入可以在执行期间生效。SDK 记录 `execution.end`，返回结果或抛出异常。
6. 关闭会话会取消未完成的执行并释放句柄。关闭 Sandbox 会释放后端保留的空闲资源。持久数据由应用选择的卷管理。

## 设计扩展时如何选择

先确定任务调度、计算资源和数据分别由谁管理，再决定扩展哪一层。

| 需要实现的行为 | 建议扩展点 | 需要处理的约束 |
|---|---|---|
| 为任务指定隔离键和执行上下文 | [Identity](./concepts/identity) 和 [Scope](./concepts/scope) | 存储范围、会话生命周期 |
| 将远端对象映射成文件 | [Volume](./volumes/volume) 与 [挂载表](./volumes/mount) | 相对路径、大小上限、读写能力和版本冲突 |
| 让脚本显式调用宿主逻辑 | [Command](./plugins/command) | 验证参数与授权，约束输出，避免隐式重试 |
| 仅供宿主调用的数据接口 | [Service](./plugins/service) | 按当前作用域鉴权 |
| 接入日志和指标 | [Logger](./plugins/logger)、[Observer](./plugins/observer) 与[插件](./plugins/plugin) | 快速返回，避免记录机密，按 ID 关联 |
| 使用已有计算平台 | [自定义后端](./backend/custom) | 执行隔离、传输、释放、取消与容量 |
| 接入已有 Agent 工具 | [运行时绑定](./harness) | 在工具内部调用会话执行函数，保留原名称、参数和审批 |

## 运行协议与兼容性 {#协议版本-1}

Bash 与 Python 沿用 v1，JavaScript 使用 v2，TypeScript 使用 v3。旧版 Runner 会在分派前拒绝不支持的协议组合。

SDK 将授权后的文件视图和执行参数交给后端。共享 Runner 使用逐行 JSON 传输请求、回调与最终结果。对接其他计算平台时，先核对[运行协议中的帧结构](./concepts/protocol)，再决定是否直接使用 Runner。

## 部署边界

本地后端依赖系统提供的隔离机制。本地安装包提供对应平台的 Rust 二进制，Node 默认执行 Bash 与 TypeScript 时无需安装 Python。远端 Linux 来宾需预装同版本的 `best-sandbox-runner` 和所选解释器。自定义 Backend 负责落实自身的隔离约定。处理对抗性代码时，需要在宿主以外配置进程数、CPU、磁盘与网络限制。请先核对[后端支持范围](./backends)与[验证矩阵](./testing)。 [隔离边界](./concepts/isolation)列出了宿主与执行环境各自需要承担的责任。
