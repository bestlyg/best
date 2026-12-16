# DSH 工具调用 Python 沙箱 · TypeScript

应用的 `bash(command)` 通过标准输入输出请求 Python 沙箱执行。启动时使用 uv 运行同仓库的 `dsh-py`。示例串行处理请求，取消会终止执行进程。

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

[使用说明](../../docs/agents/dsh.mdx) · [所有示例](../README.md)
