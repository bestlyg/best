# 在沙箱中运行 JavaScript · TypeScript

让 Bash 写入文件，Node.js ES 模块读取环境变量并计算乘积，最后用 Python 读取结果。执行机的 `PATH` 需要包含 `node`，建议使用 Node.js 24。

使用 Rust 1.83 以上工具链、pnpm、Node.js 22.19 以上版本和 Python 3.11 以上版本。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
30
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/concepts/execution.mdx#让三种语言共享文件) · [所有示例](../README.md)
