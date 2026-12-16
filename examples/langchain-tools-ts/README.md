# 直接调用 LangChain 工具 · TypeScript

应用保留 `bash(command)` 的名称和参数。连续调用两次，在沙箱里写入数据后读回并计算。

使用 pnpm、Node.js 22.19 以上版本和 Rust 1.83 以上工具链。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
LangChain 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/langchain.mdx) · [所有示例](../README.md)
