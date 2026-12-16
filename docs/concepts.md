# 核心概念

假设一个 Agent 要计算两笔订单的合计。它先用 Bash 写入订单金额，再运行一段 Python 或 TypeScript 代码，把总额写入报告。**要让两次调用共享这份报告，应用需要保留同一个会话。**

沿着这次任务，可以把 BestSandbox 的对象分成三组。沙箱和会话管理任务，文件卷保存数据，后端在选定的环境里执行代码。可以先看[架构图](./architecture#layers)，再按问题查找[执行、挂载和回收流程图](./architecture#diagrams)。

想知道为什么搜索能找到文件，Python 却打不开它？[给 AI 一个统一的文件视图](./volumes/ai-file-view)从一份订单表讲起，记录了跨工具传递路径、按需挂载和目录遍历中的几个坑。

## 按抽象选择实现 {#implementations}

先找要解决的问题。各页列出可选实现或策略的优势、限制和适用场景。框架接入与响应式订阅由应用实现，示例保留原有工具接口。

- **执行代码**　选[后端](./backends#comparison)决定运行地点，选[运行时](./concepts/runtime#comparison)决定脚本语言，再根据请求决定[何时分配实例](./concepts/session#何时分配计算资源)、[是否复用](./backend/pool)和[怎样停止](./concepts/cancellation#选择停止方式)。
- **提供文件**　先选[文件卷](./volumes/volume#如何选择)，再选[挂载范围](./volumes/vfs#在哪一层挂载)、[卷能力](./volumes/capabilities#怎样选择能力集合)与[挂载模式](./volumes/modes#按任务选择)。宿主可直接读写[文本或字节](./concepts/files#选择文本或字节接口)。
- **保留工作成果**　按[保留期限](./concepts/workspace#选择保留期限)选工作区，分别决定[传输方式](./concepts/workspace#传输与提交)与[提交策略](./concepts/workspace#commit)。要下载、迁移或回到某个版本，比较[归档、快照和版本历史](./concepts/archive#comparison)。
- **调用宿主能力**　比较[文件卷、命令、服务与插件](./extensions#comparison)。脚本需要命令时，再选[参数与返回方式](./plugins/command#comparison)。已有 Agent 则看[各框架接法](./harness#按框架接入)。
- **观察执行**　按[日志、钩子和响应式订阅](./extensions#生命周期插件)选择观测方式，再按[事件类型](./plugins/events#选择统计事件)选择统计字段。
- **限定访问范围**　选择[配置来源](./configuration#comparison)、[隔离键](./concepts/identity#选择稳定字段)和[网络策略](./concepts/permissions#选择网络策略)，用[环境变量](./concepts/environment#选择变量的作用范围)传入脚本可以读取的非敏感值。

例如，脚本要读取一份远端订单清单并交付报告。用 HTTP 卷决定可见文件，按需挂载决定什么时候下载，工作区负责暂存报告。如果只需交付最终报告，下载一个文件即可。要重现整个项目时，再保存工作区快照。

## 一份报告的生命周期

<div class="concept-flow">

1. [创建沙箱](./concepts/sandbox) 设定可用的语言、权限和公共数据源。
2. [打开会话](./concepts/session) 为这次任务准备工作区和执行队列。
3. [执行脚本](./concepts/execution) 让两个独立进程依次读写同一份文件。
4. [取回报告](./concepts/files) 读取产物，关闭会话，再释放沙箱。

</div>

把下列代码放到[最小会话模板](./advanced#用一个最小会话运行各页示例)的会话 `s` 内。第一步写入两笔金额，第二步计算总额，最后由宿主取回 `42`。

::: code-group
```python [Python]
first = await s.bash("echo '20 22' > workspace/orders")
if first.exit_code:
    raise RuntimeError(first.stderr)
second = await s.python(
    'from pathlib import Path\n'
    'orders = Path("workspace/orders").read_text().split()\n'
    'Path("workspace/report").write_text(str(sum(map(int, orders))))'
)
if second.exit_code:
    raise RuntimeError(second.stderr)
print(await s.read_file("/workspace/report"))
```

```ts [TypeScript]
const first = await s.bash("echo '20 22' > workspace/orders")
if (first.exitCode) throw Error(first.stderr)
const second = await s.ts(`
  import { readFileSync, writeFileSync } from "node:fs"
  const orders = readFileSync("workspace/orders", "utf8")
  const total = orders.trim().split(" ").map(Number).reduce((a, b) => a + b, 0)
  writeFileSync("workspace/report", String(total))
`)
if (second.exitCode) throw Error(second.stderr)
console.log(await s.readFile("/workspace/report"))
```
:::

第一次调用退出后，进程里的变量和当前目录就消失了。文件仍在本次会话的工作区中。注意脚本使用 `workspace/report`，宿主文件 API 使用逻辑绝对路径 `/workspace/report`。

## 哪些对象可以复用

| 对象 | 管理什么 | 什么时候换一个 |
|---|---|---|
| [Sandbox](./concepts/sandbox) | 宿主配置、后端、授权范围和共享挂载 | 切换授权范围或后端时 |
| [Session](./concepts/session) | 工作区、挂载表和脚本队列 | 开始一个需要隔离文件的任务时 |
| [一次调用](./concepts/execution#设置执行预算) | 脚本进程、超时、输出上限和调用编号 | 每次运行脚本时 |
| [Volume](./volumes/volume) | 文件内容、可执行的操作和版本 | 数据源或需要共享的文件集合改变时 |

给两个会话传相同的 `sessionId` 只会关联[存储键](./concepts/storage)。每次 `spawn` 仍会得到独立的句柄和默认工作区。要在明天继续编辑报告，今天关闭会话前应先[导出快照](./concepts/archive)，或从一开始就挂载可持久化的[工作区](./concepts/workspace)。

## 谁能看见哪些数据

- 应用通过[隔离键](./concepts/identity)确定哪些任务可以共享存储命名空间和空闲实例。宿主处理器从[调用上下文](./concepts/scope)获取任务编号与权限。
- [虚拟文件系统](./volumes/vfs)把文件卷映射到逻辑路径。例如将只读订单数据挂到 `/input`，将报告写到 `/workspace`。一次写入要同时满足[卷能力](./volumes/capabilities)和[路径权限](./concepts/permissions)。
- [挂载模式](./volumes/modes)决定文件何时传输、修改何时生效。默认 `success` 策略下，脚本非零退出时工作区修改不会提交。要保留失败报告，可调整[提交策略](./concepts/workspace#commit)。实时卷写入和外部调用可能已经生效。

## 谁在执行代码

[运行时](./concepts/runtime)选择脚本语言，[后端](./backends)决定运行地点。比如 Python 应用可以让 Linux 后端执行 JavaScript，前提是应用启用了 `js`，执行端也装有 Node.js。内置后端使用共享的 Rust Runner 启动进程。部署前要检查[隔离边界](./concepts/isolation)。

| 发起方 | 需求 | 应用接入点 |
|---|---|---|
| 模型 | 继续调用原有的 `bash` 工具 | 在[工具处理器](./harness)里绑定当前会话 |
| 沙箱里的脚本 | 通过 `quote --quantity 2` 查询价格 | 注册带输入输出校验的 [Command](./plugins/command) |
| 宿主应用 | 将核对后的报告写入业务系统 | 调用仅在宿主可用的 [Service](./plugins/service) |
| 运维代码 | 统计每次调用的耗时和退出状态 | 订阅[生命周期事件](./plugins/events) |

第一次接入可以先运行[完整项目](./guide#生成一份报告)。已有项目可按[具体任务](./advanced)查找示例，或从 [Python API](./api/python) 和 [TypeScript API](./api/typescript) 核对参数。
