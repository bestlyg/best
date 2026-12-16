# 用 Zod 校验命令输入与输出

在本目录运行 `pnpm install --frozen-lockfile --ignore-scripts`，然后运行 `pnpm start`。应用依赖 Zod 4。需要 Node.js 22.19 以上和本地 Runner 的[构建环境](../README.md)。

脚本使用 `quote --quantity 2` 调用命令。数量为 2 时输出总价 42，数量为 0 时返回退出码 2，回调不会执行。用 `pnpm run typecheck` 检查处理器类型，参见[命令校验](../../docs/plugins/command.mdx)。
