---
outline: [2, 3]
pageClass: api-reference api-index
---

# Python API 参考

`best-sandbox 0.4.0` · Python 3.11 及以上 · [TypeScript API](./typescript) · [安装与用法](#安装与用法) · [运行完整示例](../guide#生成一份报告)

<script setup>
import ApiLookup from '../.vitepress/theme/ApiLookup.vue'
</script>

<ApiLookup language="python" />

## 符号索引

### 入口与会话

- [Sandbox](./python/sandbox) 创建沙箱并管理会话
- [SandboxSession](./python/sandboxsession) 运行脚本、操作文件与取消调用
- [SandboxResult](./python/sandboxresult) 读取输出、退出码和超时状态
- [RuntimeExecutor](./python/runtimeexecutor) 将已有工具的执行逻辑交给会话

### 脚本运行时

`Sandbox.create` 的 `runtimes` 选项接受内置对象或字符串标识。列表至少包含一项，每种语言只能出现一次。`box.runtimes` 和 `session.runtimes` 以只读形式给出选定的名称。`run` 会在入队前拒绝未启用的运行时。应用自行决定哪些工具使用[沙箱执行函数](../harness)。实际的解释器由执行端提供。

- [BashRuntime](./python/bashruntime) 选择非交互式 Bash
- [PythonRuntime](./python/pythonruntime) 选择隔离模式的 Python
- [NodeRuntime](./python/noderuntime) 选择 TypeScript 或 JavaScript

### 身份与上下文

- [SandboxIdentity](./python/sandboxidentity) 标识隔离范围和版本
- [SandboxStorage](./python/sandboxstorage) 生成会话和快照的存储路径
- [SessionScope](./python/sessionscope) 获取当前调用的上下文

### 配置与权限

- [SandboxConfig](./python/sandboxconfig) 加载并合并 TOML 配置
- [SandboxPermissions](./python/sandboxpermissions) 计算访问权限与管理员上限
- [ResourceLimits](./python/resourcelimits) 设置脚本、临时磁盘和工作区的资源上限

### 宿主接口

- [Command](./python/command) 用 Pydantic v2 定义宿主命令的输入与输出
- [CommandResult](./python/commandresult) 返回命令输出与退出码

### 生命周期插件

- [SandboxPlugin](./python/sandboxplugin) 按需声明生命周期钩子
- [SandboxEvent](./python/sandboxevent) 区分五种只读事件
- [SessionOpenEvent](./python/sessionopenevent) 观察会话登记
- [SessionCloseEvent](./python/sessioncloseevent) 观察会话释放
- [InstanceOpenEvent](./python/instanceopenevent) 观察后端句柄打开
- [InstancePoolEvent](./python/instancepoolevent) 在管理器进程观察实例与租约变动
- [WorkspaceTransferEvent](./python/workspacetransferevent) 观察增量工作区发送和接收的原始字节数
- [ExecutionStartEvent](./python/executionstartevent) 观察脚本入队
- [ExecutionEndEvent](./python/executionendevent) 统计状态与耗时
- [logger_plugin](./python/logger-plugin) 将事件写为 JSON 日志

### 卷与文件

各卷的成员表已包含继承自 [Volume](./python/volume) 的方法。签名中的 `VOLUME_MAX_BYTES` 来自 [best_sandbox.volumes](./python/volumes-volume-max-bytes)。

- [VirtualFileSystem](./python/virtualfilesystem) 管理独立或会话内的挂载与文件操作
- [WorkspaceHistory](./python/workspacehistory) 按内容保存工作区版本、比较差异并恢复单个文件
- [OpenDALVolume](./python/opendalvolume) 通过 Apache OpenDAL 接入存储
- [VolumeMounts](./python/volumemounts) 从挂载路径到文件卷的映射
- [Volume](./python/volume) 实现自定义卷
- [VolumeCapabilities](./python/volumecapabilities) 声明支持的读写操作
- [VolumeEntry](./python/volumeentry) 读取目录项名称、类型、大小和版本
- [VolumeFileStat](./python/volumefilestat) 查看文件大小、类型与版本
- [MemoryVolume](./python/memoryvolume) 在内存中保存文件
- [DirectoryVolume](./python/directoryvolume) 映射私有宿主目录
- [HttpVolume](./python/httpvolume) 挂载只读 HTTP 文件
- [volumes.VOLUME_MAX_BYTES](./python/volumes-volume-max-bytes) 文件和卷的容量上限
- [volumes.validate_volume_path](./python/volumes-validate-volume-path) 校验卷内相对路径
- [volumes.sha256_digest](./python/volumes-sha256-digest) 计算内容的 SHA-256 摘要

### 执行后端

[选择后端](../backends)后，将实例传给 `Sandbox.create(backend=backend)`。macOS、Linux 和 Docker 共享的初始化与打开方法见 [_Local](./python/backends-local)。

- [SandboxBackend](./python/sandboxbackend) 实现会话后端
- [local_backend](./python/local-backend) 按当前平台选择本机后端
- [MacOSSandboxBackend](./python/macossandboxbackend) 用 Seatbelt 隔离进程
- [LinuxSandboxBackend](./python/linuxsandboxbackend) 用 Bubblewrap 隔离进程
- [WSLBackend](./python/wslbackend) 在 WSL2 内运行 Linux Runner
- [ProjFSBackend](./python/projfsbackend) 在 Windows AppContainer 中按需读取只读服务卷
- [WinFspBackend](./python/winfspbackend) 用 AppContainer 和 WinFsp 运行 Windows 程序
- [DockerSandboxBackend](./python/dockersandboxbackend) 在预装镜像中运行脚本
- [MicroVMBackend](./python/microvmbackend) 通过 SSH 连接 Linux 来宾
- [AgentEnvBackend](./python/agentenvbackend) 通过 AgentENV 管理实例
- [E2BSandboxBackend](./python/e2bsandboxbackend) 在 E2B 中执行任务
- [CubeSandboxBackend](./python/cubesandboxbackend) 连接 Cube 服务
- [ManagedBackend](./python/managedbackend) 通过受信 Unix 套接字连接实例管理器
- [InstanceManager](./python/instancemanager) 在独立进程管理租约、共享配额和空闲实例
- [CustomBackend](./python/custombackend) 包装自定义执行工厂
- [backends.backend_from_config](./python/backends-backend-from-config) 根据配置创建后端

### 受信代码工作区

这两个入口用于宿主上的普通文件操作，不提供脚本进程隔离。运行模型生成的代码请使用 [SandboxSession](./python/sandboxsession)。

- [Workspace](./python/workspace) 在受信宿主目录读写文件
- [temporary_workspace](./python/temporary-workspace) 创建并自动清理临时目录

### 根包模块

以下六个模块对象也在 `best_sandbox.__all__` 中。模块内重复引用的对象在上方只列一次。

- [runtimes](./python/module-runtimes) 脚本入口与运行时对象
- [core](./python/core) 沙箱、会话和宿主扩展
- [config](./python/config) 配置加载与权限策略
- [volumes](./python/volumes) 文件卷、路径与摘要
- [backends](./python/backends) 后端实现与选择
- [workspace](./python/module-workspace) 宿主临时工作区

### 签名依赖

- [backends._Local](./python/backends-local) 本机后端的共享实现

## 安装与用法

用 `uv add /path/to/dist/best_sandbox-0.4.0-py3-none-*.whl` [安装本地 wheel](../release#使用本地发行包)，导入名为 `best_sandbox`。下面的程序在独立工作区读回一段文字，无需启动计算实例。

```python
import asyncio
from best_sandbox import Sandbox

async def main():
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            await session.write_file("/workspace/message", "hello")
            print(await session.read_file("/workspace/message"))
    finally:
        await box.close()

asyncio.run(main())
```

本页覆盖根包 `__all__`、公开子模块中自行定义的 API。先从索引选对象，再点击成员名定位到对应条目。例如 [run 的输出上限](./python/sandboxsession#sandboxsession-run-max-output-bytes)、[结果的退出码](./python/sandboxresult#sandboxresult-exit-code) 和 [命令回调的输入模型](./python/command#command-handler-input)。

表中列出字段、构造参数、继承成员和返回值。`async` 方法的类型表示 `await` 后的结果。标有「调用约定」的类型依据实现补充，包含未注解的参数和字典中的键。在详情页的「定义与源码注释」中可核对原始签名、装饰器、默认值与文档字符串，`...` 省略函数体。
