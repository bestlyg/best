# DSH 进程内插件 · TypeScript

在本地 Cordis 上下文中加载 DSH 插件，调用注册的工具，确认卸载后不再保留工具。

使用 pnpm、Node.js 22.19 以上版本和 Python 3.11 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
DSH 42
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/agents/dsh.md) · [所有示例](../README.md)
