# DSH 客户端连接 Python 服务 · TypeScript

用 DSH 官方 MCP 客户端启动本仓库的 Python 服务并调用工具。默认需要 `uv`，会自动准备隔离的 Python 环境。也可以将 `PYTHON` 指向已安装 `best-sandbox[dsh]` 的解释器绝对路径。

使用 Rust 1.83 以上工具链、uv、pnpm、Node.js 22.19 以上版本和 Python 3.11 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
DSH → Python 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/dsh.md) · [所有示例](../README.md)
