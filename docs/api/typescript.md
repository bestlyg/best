---
outline: [2, 3]
pageClass: api-reference api-index
---

# TypeScript API 参考

`best-sandbox 0.3.0` · Node.js 22.19 及以上 · ESM · [Python API](./python) · [安装与用法](#安装与用法) · [运行完整示例](../guide#生成一份报告)

<script setup>
import ApiLookup from '../.vitepress/theme/ApiLookup.vue'
</script>

<ApiLookup language="typescript" />

## 符号索引

### 入口与会话

- [Sandbox](./typescript/sandbox) 创建沙箱并管理会话
- [SandboxOptions](./typescript/sandboxoptions) 设置共享卷、后端与命令
- [SpawnOptions](./typescript/spawnoptions) 指定单个会话的资源与身份
- [SandboxSession](./typescript/sandboxsession) 运行脚本、操作文件与取消调用
- [SandboxResult](./typescript/sandboxresult) 读取输出、退出码和超时状态

### 脚本运行时

`Sandbox.create` 的 `runtimes` 选项接受内置对象或字符串标识。列表至少包含一项，每种语言只能出现一次。`box.runtimes` 和 `session.runtimes` 以只读形式给出选定的名称。`run` 会在入队前拒绝未启用的运行时，框架工具按同一份列表注册。实际的解释器由执行端提供。

- [BashRuntime](./typescript/bashruntime) 选择非交互式 Bash
- [PythonRuntime](./typescript/pythonruntime) 选择隔离模式的 Python
- [NodeRuntime](./typescript/noderuntime) 选择 TypeScript 或 JavaScript
- [RuntimeKind](./typescript/runtimekind) 指定脚本语言

### 身份与上下文

- [SandboxIdentity](./typescript/sandboxidentity) 标识隔离范围和版本
- [SandboxStorage](./typescript/sandboxstorage) 生成会话和快照的存储路径
- [SessionScope](./typescript/sessionscope) 获取当前调用的上下文
- [id](./typescript/id) 生成随机标识
- [valid](./typescript/valid) 校验标识字符串

### 配置与权限

- [SandboxConfig](./typescript/sandboxconfig) 加载并合并 TOML 配置
- [Policy](./typescript/policy) 定义文件和网络规则
- [SandboxPermissions](./typescript/sandboxpermissions) 计算访问权限与管理员上限

### 宿主接口

- [Command](./typescript/command) 注册脚本能调用的宿主命令
- [CommandResult](./typescript/commandresult) 返回命令输出与退出码
- [Services](./typescript/services) 声明宿主服务注册表
- [Observer](./typescript/observer) 接收执行和生命周期事件
- [Logger](./typescript/logger) 记录结构化日志

### 卷与文件

`Volume` 的路径相对于挂载根目录。`SandboxSession` 的路径是含挂载名的逻辑绝对路径。

- [VirtualFileSystem](./typescript/virtualfilesystem) 管理独立或会话内的挂载与文件操作
- [OpenDALVolume](./typescript/opendalvolume) 通过 Apache OpenDAL 接入存储
- [Mounts](./typescript/mounts) 从挂载路径到文件卷的映射
- [Volume](./typescript/volume) 实现自定义卷
- [VolumeCapabilities](./typescript/volumecapabilities) 声明支持的读写操作
- [Capability](./typescript/capability) 指定单项文件操作
- [Options](./typescript/options) 设置卷的读写能力
- [FileStat](./typescript/filestat) 查看文件大小、类型与版本
- [ReadOptions](./typescript/readoptions) 指定读取上限
- [CommitOptions](./typescript/commitoptions) 指定写入的版本条件
- [MemoryVolume](./typescript/memoryvolume) 在内存中保存文件
- [DirectoryVolume](./typescript/directoryvolume) 映射私有宿主目录
- [HttpVolume](./typescript/httpvolume) 挂载只读 HTTP 文件
- [MissingFile](./typescript/missingfile) 标记不存在的文件或目录
- [limit](./typescript/limit) 文件和卷的容量上限
- [check](./typescript/check) 校验卷内相对路径
- [digest](./typescript/digest) 计算内容的 SHA-256 摘要

### 运行协议

[Runner 协议](../concepts/protocol) 定义后端与宿主之间的请求、响应和回调。

- [Tree](./typescript/tree) 表示卷内目录和文件内容
- [Frame](./typescript/frame) 组装脚本执行请求
- [Reply](./typescript/reply) 返回执行结果与变更的文件
- [Dispatch](./typescript/dispatch) 处理宿主命令和卷回调
- [Execution](./typescript/execution) 运行任务并释放执行句柄

### 执行后端

将构造出的对象传给 `Sandbox.create({ backend })`。涉及云端实例时请核对服务配额和计费。

- [SandboxBackend](./typescript/sandboxbackend) 实现会话后端
- [localBackend](./typescript/localbackend) 按当前平台选择本机后端
- [LocalOptions](./typescript/localoptions) 设置本机卷模式与解释器
- [MacOSSandboxBackend](./typescript/macossandboxbackend) 用 Seatbelt 隔离进程
- [LinuxSandboxBackend](./typescript/linuxsandboxbackend) 用 Bubblewrap 隔离进程
- [DockerSandboxBackend](./typescript/dockersandboxbackend) 在预装镜像中运行脚本
- [MicroVMBackend](./typescript/microvmbackend) 通过 SSH 连接 Linux 来宾
- [AgentEnvBackend](./typescript/agentenvbackend) 通过 AgentENV 管理实例
- [CloudOptions](./typescript/cloudoptions) 设置模板、凭据与实例复用
- [CloudVM](./typescript/cloudvm) 实现云端实例接口
- [E2BSandboxBackend](./typescript/e2bsandboxbackend) 在 E2B 中执行任务
- [CubeSandboxBackend](./typescript/cubesandboxbackend) 连接 Cube 服务
- [CustomBackend](./typescript/custombackend) 包装自定义执行工厂

### LangChain

依赖安装和 Agent 示例见 [LangChain 指南](../agents/langchain)。三个框架均使用 [Runner](./typescript/runner) 与 [ToolOptions](./typescript/tooloptions)。

- [langchain.sandboxMiddleware](./typescript/langchain-sandboxmiddleware) 创建会话中间件
- [langchain.sandboxTools](./typescript/langchain-sandboxtools) 生成 LangChain 工具

### DeepSeek Harness

依赖版本和上下文初始化见 [DSH 指南](../agents/dsh)。

- [dsh.sandboxPlugin](./typescript/dsh-sandboxplugin) 创建 DSH 插件
- [dsh.registerSandboxTools](./typescript/dsh-registersandboxtools) 注册工具并获取卸载函数
- [dsh.sandboxTools](./typescript/dsh-sandboxtools) 生成 DSH 工具

### Pi Agent

安装与卸载示例见 [Pi Agent 指南](../agents/piagent)。

- [piagent.attachSandboxTools](./typescript/piagent-attachsandboxtools) 临时挂载会话工具
- [piagent.sandboxTools](./typescript/piagent-sandboxtools) 生成 Pi Agent 工具

### 签名依赖

以下声明用于读懂上面的参数、继承关系和返回值。它们没有独立的 npm 导出路径，业务代码可以通过公开类型或 `Parameters`、`ConstructorParameters` 推导。

- [Shared](./typescript/shared) 沙箱与会话共用的选项
- [RunOptions](./typescript/runoptions) 单次脚本执行参数
- [Table](./typescript/table) TOML 配置表
- [Local](./typescript/local) 本机后端的共享实现
- [CubeOptions](./typescript/cubeoptions) Cube 的连接选项
- [Runner](./typescript/runner) 框架工具使用的执行接口
- [ToolOptions](./typescript/tooloptions) 框架工具的执行预算
- [parameters](./typescript/parameters) Pi 工具参数结构

## 安装与用法

用 `pnpm add /path/to/dist/best-sandbox-0.3.0.tgz` [安装本地压缩包](../release#使用本地发行包)。类、常量和函数使用普通导入，接口与类型别名使用 `import type`。下例只调用宿主文件 API，无需启动计算实例。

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

本页按 npm 包的 `exports` 整理根入口与三个框架子路径。定义取自编译产物 `.d.mts`，保留泛型、公开成员和原始 JSDoc。代码中的 `declare` 描述类型契约。部分签名使用包内的[辅助声明](#签名依赖)，这些名称无法从公开入口导入。

从索引选择对象后，可点击成员名直达该字段或参数，例如 [会话级环境变量](./typescript/spawnoptions#spawnoptions-env)、[运行时标识](./typescript/runtimekind)、[结果的退出码](./typescript/sandboxresult#sandboxresult-exitcode) 和 [云命令的超时](./typescript/cloudvm#cloudvm-commands-run-opts-timeoutms)。点击类型名可以打开对应的独立页面。

表中展开继承字段、交叉类型、泛型约束和内联对象。参数默认值从实现源码中提取。签名中的 `?` 对应可选成员，`Promise<T>` 表示等待后得到 `T`。标有「调用约定」的条目说明通用记录或第三方接口在本包中的实际用法。在详情页的「定义与源码注释」中可查看未简写的声明和 JSDoc。
