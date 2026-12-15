# 直接调用 LangChain 工具 · TypeScript

创建会话后直接调用两个工具。Bash 写入数字，Python 在同一个工作区内把它翻倍。

使用 pnpm、Node.js 22.19 以上版本和 Python 3.11 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
LangChain 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/langchain.md) · [所有示例](../README.md)
