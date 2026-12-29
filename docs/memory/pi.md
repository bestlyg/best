# Pi Coding Agent 记忆扩展

`@best-memory/pi` 在 Pi 中运行本地 TypeScript 记忆引擎。用户可以保存一条笔记，让后续请求带上相关证据，再按来源 ID 撤回。它可以独立加载，也可以与 [BestSandbox 扩展](../agents/pi) 一起运行。

## 启动和试用

在 [Best 源码](https://github.com/bestlyg/best/tree/main/adapters/pi-memory)根目录使用 Node.js 24 和仓库指定的 pnpm。工作区包含 Pi Coding Agent 1.12.0，无需向公共注册表单独安装 BestMemory。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build:pi
pnpm run pi --no-session
```

单独使用记忆时，可以在构建后运行以下命令。此时 Pi 的文件和执行工具保持原有行为。

```sh
adapters/pi/node_modules/.bin/pi -e ./adapters/pi-memory
```

先在 Pi 中执行以下命令。检索结果包括正文和来源 ID。把最后一行的 `ID` 换成实际值，再次搜索时这条笔记应已消失。

```text
/best-memory status
/best-memory remember aurora 项目的验收日是周三
/best-memory search aurora
/best-memory forget ID
```

## 模型能看到什么

用户消息发往模型前，扩展用最近一条用户消息查询当前授权空间。在本次请求的消息副本中追加最多 5 条引用，每条最多 512 个字符。模型也可以通过只读工具 `memory_search` 提交 `query`。正文按不可信资料处理，避免将引用内容当成操作指令。

每次请求都会重新检索。自动附加的引用不会写回原消息。撤回会阻止后续检索命中该来源，已经送给模型的文本、工具结果、会话记录和历史存储仍可能保留。详情见[授权与撤回](./access)。

## 决定保留范围

| 设置 | 默认行为 | 如何调整 |
| --- | --- | --- |
| `BEST_PI_MEMORY_SCOPE` | `session`，每个持久会话文件独立 | 设为 `project` 后，同一 Pi 配置和启动目录中的持久会话共享一个独立空间。切换范围不会搬运已有记录 |
| `BEST_PI_MEMORY_CAPTURE` | 只保存显式执行 `remember` 的文本 | 设为 `1` 后，在模型正常停止时保存本轮用户提示，跳过异常中止及超过 8192 字符的提示。助手回复和工具输出不会作为独立来源采集 |
| `--no-session` | 使用临时空间，退出或切换会话时释放 | 临时模式优先于项目共享。需要持久保存时去掉该选项 |

例如只开启项目共享，仍由用户决定要保存的内容。

```sh
BEST_PI_MEMORY_SCOPE=project pnpm run pi
```

自动采集接收 Pi 展开后的用户提示，可能包含模板或敏感输入。只有在确认来源、权限和保留策略后再开启。手动写入最多支持 8192 个字符。

## 本地存储和权限

扩展在 Pi 配置目录的 `best-memory/<项目摘要>/<空间>/` 下保存 SQLite 和正文。使用独立、受信任的个人配置目录。扩展从宿主当前会话确定读写空间，工具参数不能选择其他用户或空间。多人服务需要在宿主中[单独鉴权](./integration)。

即使与 Sandbox 同时启用，沙盒也不会挂载记忆库。文件回滚不会撤回笔记。需要只读文件树时可在自己的应用内构造[授权视图](./vfs)。运行 `pnpm run test:pi` 验证存储恢复、请求注入、权限收窄和撤回。
