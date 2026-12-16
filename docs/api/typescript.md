---
outline: [2, 3]
pageClass: api-reference api-index
---

# TypeScript API 参考

`best-sandbox 0.4.0` · Node.js 22.19 及以上 · ESM · [Python API](./python) · [安装与用法](#安装与用法) · [运行完整示例](../guide#生成一份报告)

<script setup>
import ApiLookup from '../.vitepress/theme/ApiLookup.vue'
</script>

<ApiLookup language="typescript" />

## 符号索引

### 入口与会话

- [Sandbox](./typescript/sandbox) 创建沙箱并管理会话
- [SandboxOptions](./typescript/sandboxoptions) 设置共享卷、后端与命令
- [SandboxSpawnOptions](./typescript/sandboxspawnoptions) 指定单个会话的资源与身份
- [SandboxSession](./typescript/sandboxsession) 运行脚本、操作文件与取消调用
- [SandboxResult](./typescript/sandboxresult) 读取输出、退出码和超时状态
- [RuntimeExecutor](./typescript/runtimeexecutor) 将已有工具的执行逻辑交给会话

### 脚本运行时

`Sandbox.create` 的 `runtimes` 选项接受内置对象或字符串标识。列表至少包含一项，每种语言只能出现一次。`box.runtimes` 和 `session.runtimes` 以只读形式给出选定的名称。`run` 会在入队前拒绝未启用的运行时。应用自行决定哪些工具使用[沙箱执行函数](../harness)。实际的解释器由执行端提供。

- [BashRuntime](./typescript/bashruntime) 选择非交互式 Bash
- [PythonRuntime](./typescript/pythonruntime) 选择隔离模式的 Python
- [NodeRuntime](./typescript/noderuntime) 选择 TypeScript 或 JavaScript
- [RuntimeKind](./typescript/runtimekind) 指定脚本语言

### 身份与上下文

- [SandboxIdentity](./typescript/sandboxidentity) 标识隔离范围和版本
- [SandboxStorage](./typescript/sandboxstorage) 生成会话和快照的存储路径
- [SessionScope](./typescript/sessionscope) 获取当前调用的上下文
- [createSandboxId](./typescript/createsandboxid) 生成随机标识
- [validateSandboxId](./typescript/validatesandboxid) 校验标识字符串

### 配置与权限

- [SandboxConfig](./typescript/sandboxconfig) 加载并合并 TOML 配置
- [SandboxPolicy](./typescript/sandboxpolicy) 定义文件和网络规则
- [SandboxPermissions](./typescript/sandboxpermissions) 计算访问权限与管理员上限
- [ResourceLimits](./typescript/resourcelimits) 设置脚本、临时磁盘和工作区的资源上限

### 宿主接口

- [Command](./typescript/command) 用 Zod 4 定义宿主命令的输入与输出
- [CommandResult](./typescript/commandresult) 返回命令输出与退出码
- [SandboxServices](./typescript/sandboxservices) 声明宿主服务注册表

### 生命周期插件

- [SandboxPlugin](./typescript/sandboxplugin) 按需声明生命周期钩子
- [SandboxEvent](./typescript/sandboxevent) 区分五种只读事件
- [SessionOpenEvent](./typescript/sessionopenevent) 观察会话登记
- [SessionCloseEvent](./typescript/sessioncloseevent) 观察会话释放
- [InstanceOpenEvent](./typescript/instanceopenevent) 观察后端句柄打开
- [WorkspaceTransferEvent](./typescript/workspacetransferevent) 观察增量工作区发送和接收的原始字节数
- [ExecutionStartEvent](./typescript/executionstartevent) 观察脚本入队
- [ExecutionEndEvent](./typescript/executionendevent) 统计状态与耗时
- [loggerPlugin](./typescript/loggerplugin) 将事件写为 JSON 日志

### 卷与文件

`Volume` 的路径相对于挂载根目录。`SandboxSession` 的路径是含挂载名的逻辑绝对路径。

- [VirtualFileSystem](./typescript/virtualfilesystem) 管理独立或会话内的挂载与文件操作
- [WorkspaceHistory](./typescript/workspacehistory) 按内容保存工作区版本、比较差异并恢复单个文件
- [OpenDALVolume](./typescript/opendalvolume) 通过 Apache OpenDAL 接入存储
- [VolumeMounts](./typescript/volumemounts) 从挂载路径到文件卷的映射
- [Volume](./typescript/volume) 实现自定义卷
- [VolumeCapabilities](./typescript/volumecapabilities) 声明支持的读写操作
- [VolumeCapability](./typescript/volumecapability) 指定单项文件操作
- [VolumeOptions](./typescript/volumeoptions) 设置卷的读写能力
- [VolumeEntry](./typescript/volumeentry) 读取目录项名称、类型、大小和版本
- [VolumeFileStat](./typescript/volumefilestat) 查看文件大小、类型与版本
- [VolumeReadOptions](./typescript/volumereadoptions) 指定读取上限
- [VolumeCommitOptions](./typescript/volumecommitoptions) 指定写入的版本条件
- [MemoryVolume](./typescript/memoryvolume) 在内存中保存文件
- [DirectoryVolume](./typescript/directoryvolume) 映射私有宿主目录
- [HttpVolume](./typescript/httpvolume) 挂载只读 HTTP 文件
- [VolumeFileNotFoundError](./typescript/volumefilenotfounderror) 标记不存在的文件或目录
- [VOLUME_MAX_BYTES](./typescript/volume-max-bytes) 文件和卷的容量上限
- [validateVolumePath](./typescript/validatevolumepath) 校验卷内相对路径
- [sha256Digest](./typescript/sha256digest) 计算内容的 SHA-256 摘要

### 运行协议

[Runner 协议](../concepts/protocol) 定义后端与宿主之间的请求、响应和回调。

- [RunnerFileTree](./typescript/runnerfiletree) 表示卷内目录和文件内容
- [RunnerFrame](./typescript/runnerframe) 组装脚本执行请求
- [RunnerReply](./typescript/runnerreply) 返回执行结果与变更的文件
- [RunnerDispatch](./typescript/runnerdispatch) 处理宿主命令和卷回调
- [BackendExecution](./typescript/backendexecution) 运行任务并释放执行句柄

### 执行后端

将构造出的对象传给 `Sandbox.create({ backend })`。涉及云端实例时请核对服务配额和计费。

- [SandboxBackend](./typescript/sandboxbackend) 实现会话后端
- [localBackend](./typescript/localbackend) 按当前平台选择本机后端
- [LocalBackendOptions](./typescript/localbackendoptions) 设置本机卷模式与解释器
- [MacOSSandboxBackend](./typescript/macossandboxbackend) 用 Seatbelt 隔离进程
- [LinuxSandboxBackend](./typescript/linuxsandboxbackend) 用 Bubblewrap 隔离进程
- [WSLBackend](./typescript/wslbackend) 在 WSL2 内运行 Linux Runner
- [ProjFSBackend](./typescript/projfsbackend) 在 Windows AppContainer 中按需读取只读服务卷
- [WinFspBackend](./typescript/winfspbackend) 用 AppContainer 和 WinFsp 运行 Windows 程序
- [DockerSandboxBackend](./typescript/dockersandboxbackend) 在预装镜像中运行脚本
- [MicroVMBackend](./typescript/microvmbackend) 通过 SSH 连接 Linux 来宾
- [AgentEnvBackend](./typescript/agentenvbackend) 通过 AgentENV 管理实例
- [CloudBackendOptions](./typescript/cloudbackendoptions) 设置模板、凭据与实例复用
- [CloudVM](./typescript/cloudvm) 实现云端实例接口
- [E2BSandboxBackend](./typescript/e2bsandboxbackend) 在 E2B 中执行任务
- [CubeSandboxBackend](./typescript/cubesandboxbackend) 连接 Cube 服务
- [ManagedBackend](./typescript/managedbackend) 通过受信 Unix 套接字连接实例管理器
- [CustomBackend](./typescript/custombackend) 包装自定义执行工厂

### 签名依赖

以下声明用于读懂上面的参数、继承关系和返回值。它们没有独立的 npm 导出路径，业务代码可以通过公开类型或 `Parameters`、`ConstructorParameters` 推导。

- [SharedSandboxOptions](./typescript/sharedsandboxoptions) 沙箱与会话共用的选项
- [SandboxRunOptions](./typescript/sandboxrunoptions) 单次脚本执行参数
- [TomlTable](./typescript/tomltable) TOML 配置表
- [BaseLocalBackend](./typescript/baselocalbackend) 本机后端的共享实现
- [CubeBackendOptions](./typescript/cubebackendoptions) Cube 的连接选项

## 安装与用法

用 `pnpm add /path/to/dist/best-sandbox-0.4.0.tgz` [安装本地压缩包](../release#使用本地发行包)。类、常量和函数使用普通导入，接口与类型别名使用 `import type`。下例只调用宿主文件 API，无需启动计算实例。

```ts
import { Sandbox, type SandboxOptions } from "best-sandbox"

const options: SandboxOptions = { identity: "reader" }
const box = Sandbox.create(options)
try {
  const session = await box.spawn()
  try {
    await session.writeFile("/workspace/message", "hello")
    console.log(await session.readFile("/workspace/message"))
  } finally { await session.close() }
} finally { await box.close() }
```

本页按 npm 包的 `exports` 整理根入口。定义取自编译产物 `.d.mts`，保留泛型、公开成员和原始 JSDoc。代码中的 `declare` 描述类型契约。部分签名使用包内的[辅助声明](#签名依赖)，这些名称无法从公开入口导入。

从索引选择对象后，可点击成员名直达该字段或参数，例如 [会话级环境变量](./typescript/sandboxspawnoptions#sandboxspawnoptions-env)、[运行时标识](./typescript/runtimekind)、[结果的退出码](./typescript/sandboxresult#sandboxresult-exitcode) 和 [云命令的超时](./typescript/cloudvm#cloudvm-commands-run-opts-timeoutms)。点击类型名可以打开对应的独立页面。

表中展开继承字段、交叉类型、泛型约束和内联对象。参数默认值从实现源码中提取。签名中的 `?` 对应可选成员，`Promise<T>` 表示等待后得到 `T`。标有「调用约定」的条目说明通用记录或第三方接口在本包中的实际用法。在详情页的「定义与源码注释」中可查看未简写的声明和 JSDoc。
