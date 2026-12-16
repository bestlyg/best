# 生成第一份报告 · TypeScript

用只读输入卷和宿主命令生成报告，再从同一个会话读取文件。

使用 pnpm、Node.js 22.19 以上版本和 Rust 1.83 以上工具链。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
report-1
10
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/guide.mdx) · [所有示例](../README.md)
