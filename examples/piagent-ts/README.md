# Pi Agent 的 bash 工具 · TypeScript

在原有 `bash(command)` 的执行函数中转发 Pi 的调用 ID 和取消信号，核对工作区和返回内容。

使用 pnpm、Node.js 22.19 以上版本和 Rust 1.83 以上工具链。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
Pi Agent 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/piagent.mdx) · [所有示例](../README.md)
