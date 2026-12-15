# 注入环境变量 · TypeScript

用一次调用覆盖会话变量，检查挂载脚本和命令回调读取的值，再验证下一次调用恢复会话默认值。

使用 pnpm、Node.js 22.19 以上版本和 Python 3.11 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
once
42
once
session
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/concepts/environment.md) · [所有示例](../README.md)
