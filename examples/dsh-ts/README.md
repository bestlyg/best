# DSH 的 bash 工具 · TypeScript

在空的 DSH 上下文中使用应用自己的 `bash(command)`，检查调用 ID、工作区和工具清单。

使用 pnpm、Node.js 22.19 以上版本和 Rust 1.83 以上工具链。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
DSH 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/dsh.mdx) · [所有示例](../README.md)
