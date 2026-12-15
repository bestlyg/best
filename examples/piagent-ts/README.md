# Pi Agent 工具注册 · TypeScript

在 Pi Agent 上临时注册会话工具，核对调用 ID 和计算结果，结束时检查工具已经卸载。

使用 pnpm、Node.js 22.19 以上版本和 Python 3.11 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
Pi Agent 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/piagent.md) · [所有示例](../README.md)
