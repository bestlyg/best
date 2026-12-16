# 订阅失败事件 · TypeScript

用通用事件钩子把事件转发给 RxJS 的 `Subject`。示例故意运行 `exit 7`，验证只有这次失败进入订阅，然后释放订阅。依赖由本项目声明。

使用 pnpm、Node.js 22.19 以上版本和 Rust 1.83 以上工具链。在此目录首次安装依赖，之后运行 `pnpm start` 即可。启动前会自动编译仓库内的 TypeScript SDK。

```sh
pnpm install --frozen-lockfile --ignore-scripts
pnpm start
```

预期输出

```text
reactive 1 failed
```

运行 `pnpm run typecheck` 检查类型。

[使用说明](../../docs/plugins/reactive.mdx) · [所有示例](../README.md)
