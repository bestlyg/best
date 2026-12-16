# 日志和指标 · TypeScript

把 JSON 日志插件与统计执行次数的插件放进同一个 `plugins` 列表，执行一次 `echo 42`，再用调用 ID 核对结束事件。

使用 pnpm、Node.js 22.19 以上版本和 Rust 1.83 以上工具链。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
plugins 1 succeeded
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/plugins/plugin.mdx) · [所有示例](../README.md)
