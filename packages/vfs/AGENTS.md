# BestVFS 开发指南

从 `git status -sb`、`git log -5 --oneline`、[架构](docs/architecture.md)和[安全边界](SECURITY.md)开始。两个 SDK 提供独立的异步文件系统。仓库只处理通用卷和文件操作，不依赖具体执行平台、业务身份或 Agent 框架。

## 代码地图

- [Python](python/src/best_vfs/) 和 [TypeScript](typescript/src/) 使用相同概念。公开入口为 `__init__.py` 和 `index.mts`。Python 使用 snake_case，TypeScript 使用 camelCase。
- 卷契约看 `volumes`，路径路由与能力检查看 `vfs`、`policy`。视图、融合和缓存看 `views`、`union`、`cache`。独立数据源和跨语言格式见[分层表](docs/architecture.md#分层)。
- 不创建隐式卷或工作目录。新卷默认只读。外部存储驱动按需加载，基础包应能在无额外依赖时导入。新增行为同步更新两端测试、[共享样本](contracts/)、[双 SDK API](../../docs/vfs/api.md)、[选型表](../../docs/vfs/volumes.md)与 [AI 纯文本指南](../../docs/public/vfs/llms.txt)。
- 不提交构建产物、访问凭据、个人路径或本地数据库。本目录与两个包的 README 保持同步。

## 开发与验证

使用 Python 3.12 和 Node 24。以下命令从仓库根目录开始。pnpm 版本见根 package.json。先构建 TypeScript 再跑跨语言测试。

```sh
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run test:vfs
uv run --locked pytest -q packages/vfs/python/tests packages/vfs/integration
pnpm run examples:vfs
cd packages/vfs
uv run --locked ruff check python integration examples
uv run --locked ruff format --check python integration examples
pnpm exec prettier --check 'typescript/src/*.mts' 'typescript/test/*.mjs' 'examples/*-ts/*.ts'
```

仅验证单侧可使用 `uv run --locked pytest -q packages/vfs/python/tests` 或 `pnpm run test:vfs`。集成测试通过环回 HTTP 服务验证区间和 S3 条件写入，通过临时数据库与内存 ZIP 验证互操作，不需要云账户。测试 GitVolume 时需要系统 Git。

```sh
uv build --package best-vfs --out-dir dist
pnpm run pack:vfs
```

打包后在工作区外单独安装并运行示例。推送到 `main` 会触发测试与站点部署。提高 SDK 版本时将自动发布到对应注册表。需要创建 GitHub Release 时再按[发布流程](../../docs/release.mdx#github-release)推送 `vfs-vX.Y.Z`。
