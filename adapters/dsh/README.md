# BestSandbox for DeepSeek Harness

在 DSH Web 中保留原有工具、审批和会话。通过「沙盒配置」选择执行后端，挂载已授权目录，查看活跃实例和已提交文件。每次使用本机环境前请确认任务可信。

## 支持版本

- DSH Web 的 `0.3.0-alpha.1`、`0.3.0-rc.1`、`0.3.0-rc.2`、`0.3.0-rc.3`、`0.3.0-rc.4`。建议选 RC.4。
- Node.js `^24.22.3 || >=26.13.1`。本机验证使用 Node 24.22.3 和 macOS。
- 在 DSH 插件页添加 `@best-sandbox/dsh`，或在已初始化的 Web profile 执行 `dsh plugin --profile web add @best-sandbox/dsh`。如果 npm 上尚无对应版本，使用[本地安装步骤](https://bestlyg.github.io/best-sandbox/agents/dsh-native)。

## 第一次使用

快速启动可在「沙盒配置 → 全局默认」选「本地开发」并保存，或导入 [global.toml 示例](https://bestlyg.github.io/best-sandbox/dsh-global.toml)。表单和 TOML 共用草稿。`[host.manager]` 设置实例总上限和空闲回收秒数，`[host.routing]` 设置新会话的默认位置和切换按钮。两者只在全局可用。连接、密钥和目录授权由目标宿主核准。详见[快速配置与字段说明](https://bestlyg.github.io/best-sandbox/agents/dsh#global-toml)。

1. 原生组合包新建的独立会话默认使用「DSH 本机」，输入框默认隐藏切换按钮。进入「沙盒配置 → 全局默认 → 基础配置 → [会话执行环境](https://bestlyg.github.io/best-sandbox/agents/dsh-native#execution-host)」，可将默认值改为「默认沙盒」，也可单独开启「显示执行环境切换按钮」。点「保存配置」提交草稿。
2. 在「沙盒配置 → 基础配置 → 运行环境」选择本机、Docker、MicroVM · SSH、Cube 或 E2B。个人环境可[保存连接并测试](https://bestlyg.github.io/best-sandbox/agents/dsh#dsh-backends)，再保存到所选范围。远程执行会把工作区和已挂载的可见数据传给来宾。
3. 打开「沙盒配置 → 宿主管理」检查工具。远程探针可能计费。在「文件挂载」中选择「添加文件夹」或「新建数据卷」，确认授权后加入草稿并保存。管理员限制了目录时，只能从授权列表中选择。
4. 在沙盒会话中点击输入框的文件夹图标，在右侧栏打开[沙盒工作区](https://bestlyg.github.io/best-sandbox/agents/dsh-native#history)。展开目录、上传文件、预览和下载工作区文件，会话私有卷还可以点时钟查看历史版本。收起侧栏后实例仍在运行，可用「保存并释放实例」主动回收。
5. 管理插件可直接打开 DSH 侧栏「插件」。模型工具 `plugin_manager` 需要在「DSH 本机」使用，沿用 DSH 审批。切换执行环境无需二次确认，空闲沙盒会先保存工作区并释放实例。运行中、终端占用和共享会话不能切换。管理员可用 `allowLocalHost: false` 禁止本机执行。

「文件挂载 → [默认工作目录](https://bestlyg.github.io/best-sandbox/agents/dsh#working-directory)」默认位于沙盒根目录 `"/"`（直接包含 `./workspace`、`./assets` 等已挂载卷），也可选任意已挂载卷或在 `[sandbox]` 设置 `cwd = "/project"`。会话私有卷（如 `/workspace`）在 `cwd = "/"` 时仍可在 `workspace-write` 下写入并自动保存检查点；外部卷沿用原权限和持久化方式，不执行整卷清空或检查点恢复。

在输入框[切换权限](https://bestlyg.github.io/best-sandbox/agents/dsh-native#permission-change)后，当前对话会继续。提权会等待已有操作结束，降权会取消旧权限下的任务。新实例恢复最近保存的私有卷文件，终端和 PTC 变量不会迁移。被取消的命令不会自动重试。

个人 Cube 连接可以[查询就绪模板](https://bestlyg.github.io/best-sandbox/agents/dsh#cube-templates)。更换连接时，所有者确认后可一起保存并释放使用它的独立空闲实例。切换模板或主机前请核对新环境能否接收工作区内容。

原生模式下，macOS 和 Docker 来宾缺少嵌套执行器时，满足条件的 [普通 Bash](https://bestlyg.github.io/best-sandbox/agents/dsh-native#workspace-bash) 可直接在当前受限来宾执行。保留 DSH 的主机绑定和审批。长文本可通过当前实例的 [只读结果引用](https://bestlyg.github.io/best-sandbox/agents/dsh-native#spill) 用 `read` 和 `grep` 取回。

内置 [sandbox_manager](https://bestlyg.github.io/best-sandbox/agents/sandbox-manager) 可查询、预览、更新和重置当前独立会话的资源参数。`inspect` 还返回生效后端、卷权限、配置入口和允许操作。实际修改走 DSH 审批，当前轮与后台任务结束后切换实例。只保留工作区文件，PTC 变量随进程释放。设置 `allowAgentManagement: false` 可关闭工具。

使用 [PTC 与 Workflow](https://bestlyg.github.io/best-sandbox/agents/dsh-native#ptc) 时，随包的 `best-sandbox-ptc` 让 TypeScript 程序和嵌套文件工具共享所选环境。支持每次独立运行、两种 REPL 和两种脚本配置。持久变量随进程释放，文件可通过检查点恢复。手动装配 Provider 时需设置 `ptc: true` 并加载 `@best-sandbox/dsh/ptc`。

「新建数据卷 → 数据卷类型」提供宿主文件夹、持久数据卷、本地文件、Memory、HTTP、S3、WebDAV、SQLite、ZIP、Git、文件清单、子目录、组合卷、写时复制和生成卷。挂载默认只读。非目录卷的配置仅引用宿主授权，地址、凭据和初始文件保存在宿主私有授权文件中。持久卷可在会话之间共享，移除挂载、撤销授权或释放实例均保留数据。挂载变更只对新实例生效。详见[选择数据卷类型](https://bestlyg.github.io/best-sandbox/agents/dsh#dsh-volumes)。

[配置、单次审批与异常处理](https://bestlyg.github.io/best-sandbox/agents/dsh-native) · [源码](https://github.com/bestlyg/best-sandbox)
