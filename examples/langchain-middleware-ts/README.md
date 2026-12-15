# LangChain 中间件 · TypeScript

用确定性模型跑完 Agent 循环，检查中间件注册的工具、工作区提示和执行结果。

使用 pnpm、Node.js 22.19 以上版本和 Python 3.11 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
LangChain middleware 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/langchain.md) · [所有示例](../README.md)
