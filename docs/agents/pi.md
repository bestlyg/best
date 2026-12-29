# Pi Coding Agent 沙盒扩展

在 Pi 中让 `read`、`write`、`edit` 和 Bash 操作同一份文件。每个会话从独立的 BestStore 分支开始，可以保存检查点、检查差异，再从旧版本继续。只需要在自己的 Python 或 TypeScript 应用中接入一个工具时，参考 [Pi Agent Core 示例](./piagent)。

## 从源码启动

使用 Node.js 24 和仓库指定的 pnpm。扩展使用仓库内的 SDK，已锁定 Pi Coding Agent 1.12.0。先按[验证指南](../testing)准备本机隔离环境。以下命令在 Best 根目录运行。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build:pi
pnpm run pi --no-session
```

`pnpm run pi` 同时加载 [Sandbox 扩展](https://github.com/bestlyg/best/tree/main/adapters/pi)和 [Memory 扩展](../memory/pi)。初次体验建议用 `--no-session`，退出后两者的临时状态都会释放。需要跨进程恢复时去掉这个参数，使用 Pi 的持久会话。

已有 Pi 1.12.0 时，也可以在构建后从其他目录启动。下面先在 Best 根目录记录源码位置，然后只加载沙盒扩展。

```sh
BEST_ROOT="$PWD"
cd "$(mktemp -d)"
pi -e "$BEST_ROOT/adapters/pi"
```

启动后先用 `/best-workspace status` 确认扩展生效。状态区应显示 `BestSandbox · /workspace`。如果命令不存在、扩展加载失败或有同名工具冲突，停止使用文件工具和 Bash，检查构建和加载路径。Pi 本身具备宿主执行能力。

## 用两次写入验证回滚 {#checkpoints}

在 Pi 里逐行输入以下命令，无需调用模型。第一条命令创建文件，保存后再覆盖。差异应列出 `report.txt`，最后一条应读出 `21`。

```text
!echo 21 > report.txt
/best-workspace save draft
!echo 42 > report.txt
/best-workspace diff draft
/best-workspace restore draft
!cat report.txt
```

| 操作 | 工作区行为 |
| --- | --- |
| `/best-workspace status` | 显示当前分支、提交和可用检查点 |
| `save NAME` | 记录当前提交。名称由字母或数字开头，可含下划线和短横线，最长 48 个字符，同名保存会被拒绝 |
| `diff NAME` | 列出相对该检查点新增、删除、修改的路径 |
| `restore NAME` | 关闭旧执行会话，从检查点创建新分支。恢复前的版本自动保存为 `before-…`，可用 `status` 找到名称后再次恢复 |
| Pi 新建、恢复和派生会话 | 新会话从空卷开始。打开同一会话文件时恢复当前分支。持久会话的 fork 从父会话派生时的工作区版本开始，检查点各自独立 |

后三个子命令同样需要 `/best-workspace` 前缀。派生会话使用当前文件版本，选中历史对话节点不会自动回退文件。需要在早期版本上试验时，先保存当前进度，再恢复目标检查点。恢复只影响文件，Pi 对话和 BestMemory 记录独立保留。

## 工具与文件路径 {#tools}

| Pi 入口 | 扩展如何处理 |
| --- | --- |
| `read`、`write`、`edit` | 通过同一个 `session.vfs` 处理文本文件。支持分段读取和多处文本替换，写入会创建缺少的父目录 |
| `bash`、`!`、`!!` | 通过同一个 BestSandbox 会话执行，工作目录对应 `/workspace`。每次启动新的 shell，文件保留，shell 变量不保留 |
| `ls`、`find`、`grep` | 按 Pi 工具选择启用。VFS 列举和筛选文件，内容搜索在沙盒内运行 `grep`，支持扩展正则和字面量。按 `*`、`?`、`**` 匹配，最多检查 4096 项，不解析 `.gitignore` |
| `powershell` | 当前扩展拒绝执行 |

文件工具使用 `report.txt` 或 `/workspace/report.txt`。Bash 里用相对路径，实际执行目录由后端投影。沙盒扩展沿用工具名称和 Pi 的选择机制，模型请求仍经过宿主工具钩子。要启用额外搜索工具，可在启动时追加 `--tools +ls,+find,+grep`。

## 数据和安全边界

- 默认工作区为空，宿主项目目录不会自动挂载。Pi 的上下文文件、附件、模型请求、其他扩展和 MCP 服务仍由宿主管理，需单独审查可见数据。扩展只接管上表中的工具。不要把不可信代码交给没有合适隔离条件的本机后端。
- 使用本机默认后端。执行失败不会回退到宿主 shell。Bash 限制输出为 48 KiB，同步卷默认在正常成功退出后按文件写回。超时、取消和写回中断后先检查状态，详见[写回规则](../volumes/writes)。
- 持久库位于 Pi 配置目录下的 `best-sandbox/<项目摘要>/workspace.sqlite`。项目按启动目录区分，会话按会话文件路径区分。仅在可信的个人配置目录使用，同一会话请保持单写者。检查点和旧分支会占用磁盘，长期使用需规划保留期限。
- [版本卷](../store/integration)只挂载工作分支。宿主保存分支索引，扩展不会把变更自动合并到主分支或复制回本地项目。需要授权数据源和远端执行环境时，参考 [SDK 接入](./piagent)。

运行 `pnpm run test:pi` 可离线复验真实 Pi CLI、工具调用、会话切换和[记忆撤回](../memory/pi)。
