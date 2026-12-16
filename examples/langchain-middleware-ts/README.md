# LangChain 中间件与已有工具 · TypeScript

通过完整的 Agent 循环检查原有 `bash(command)`、系统提示和审计记录，两次工具调用使用同一个沙箱工作区。

使用 pnpm、Node.js 22.19 以上版本和 Rust 1.83 以上工具链。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
LangChain middleware 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/langchain.mdx) · [所有示例](../README.md)
