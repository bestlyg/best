# 依赖选型与安装

基础安装只声明一项直接运行时依赖。Python 使用 [Pydantic](https://github.com/pydantic/pydantic)，TypeScript 使用 [Zod](https://github.com/colinhacks/zod)。两者负责 [Command](./plugins/command) 的输入输出校验，并出现在公开类型中。包管理器还会安装它们的间接依赖。

## 按功能安装 {#install}

先按[快速接入](./guide#安装)安装 SDK。直接传配置对象、操作内存卷和使用同步工作区无需下表中的包。表中的 Python 命令使用已发布包名。开发本地源码时可用 `uv add --editable '/path/to/best-sandbox/python[http]'` 选择相应 extra。

| 使用场景 | Python | TypeScript |
|---|---|---|
| [读取 TOML 文件](./configuration) | 标准库 `tomllib` | `pnpm add smol-toml@^1.4.2` |
| [生成 ZIP 快照](./concepts/archive) | 标准库 `zipfile` | `pnpm add fflate@^0.8.4` |
| 恢复快照、读取 [ArchiveVolume](./volumes/archive) | 标准库 `zipfile` | `pnpm add yauzl@^3.4.0` |
| [HttpVolume](./volumes/http) 访问源站 | `uv add 'best-sandbox[http]'` | 内置 HTTP 模块 |
| [FsspecVolume](./volumes/fsspec) 接入已有客户端 | `uv add 'best-sandbox[fsspec]'` | 仅 Python 提供 |
| [OpenDALVolume](./volumes/opendal) 对接对象存储 | `uv add 'best-sandbox[opendal]'` | `pnpm add opendal@^0.50.0` |
| [OpenTelemetry](./plugins/opentelemetry) 接入宿主观测 | `uv add 'best-sandbox[telemetry]'` | `pnpm add @opentelemetry/api@^1.9.0` |
| [E2B](./backend/e2b) 和 [Cube](./backend/cube) 默认客户端 | `uv add 'best-sandbox[cloud]'`，已包含 HTTPX | `pnpm add e2b@2.67.1` |
| [FUSE](./volumes/fuse)、[ProjFS](./backend/projfs) 和 [WinFsp](./backend/winfsp) | 标准库 `ctypes` | 在执行环境中运行 `pnpm add koffi@^3.5.0` |

例如，Python 服务导出快照，Node 服务只恢复快照，Node 项目仅需加装 `yauzl`。若 Node 同时读写 ZIP，执行 `pnpm add fflate@^0.8.4 yauzl@^3.4.0`。没有对应依赖时，SDK 在使用该功能时报告安装命令。恢复时先读取并校验整个归档，再提交变更。

原生绑定需要与实际执行模块的操作系统和架构匹配。远程 FUSE 在来宾中加载绑定，只在开发机安装无法满足要求。还要按[后端指南](./backends)准备系统库、驱动和权限。macOS 默认 WebDAV 无需 `koffi`。Windows 原生 AppContainer 即使搭配同步卷也需要它。

## 可选的配置器与 DSH 适配器

[配置器](./configurator)单独使用 React、smol-toml 与 Ajv，构建时从 SDK 的 Schema 生成校验程序。[DSH 适配器](./agents/dsh#panel)通过 peer 依赖复用宿主提供的 Cordis 与 DSH 接口。适配器直接依赖 `e2b@2.67.1`，用于在 DSH 配置 E2B 和 Cube，使用 Zod 校验卷定义，并通过 Apache OpenDAL 的 Node 绑定接入 S3 和 WebDAV 数据源。独立 TypeScript SDK 仍然按需安装。PTC 使用宿主提供的 `dsh-ptc-runtime` 和 `dsh-ptc-runtime-node`，测试时另用 `dsh-workflow-ptc` 运行编排脚本。开发时从 `dsh-client-ui-sidebar-right`、`dsh-client-ui-sidebar-files` 导入右侧栏标签和文件树的类型。界面由 DSH Web 加载这两个官方插件。开发测试另用 Gateway、工具服务、原生 Bash 和文件工具验证调用链。它们使用独立的依赖审核范围，不会随 Python 或 TypeScript SDK 安装。

## 如何选库

先确认标准库能否覆盖目标版本、读写语义和资源上限。再评估维护状态、来源、授权、依赖树和使用量。GitHub Star 反映项目关注度，包下载量包含 CI 和重复安装。两者都无法证明安全性或替代功能测试。

| 优先级 | 准入依据 | 仓库中的例子 |
|---|---|---|
| P0 | 语言或平台内置，满足行为约束 | Python `tomllib`、Node `node:util.parseArgs` |
| P1 | GitHub 至少 10,000 Star，仍在维护 | Pydantic、Zod、[HTTPX](https://github.com/encode/httpx) |
| P2 | Apache、CNCF 项目或服务供应商的官方 SDK，核对发布者和仓库归属 | [Apache OpenDAL](https://github.com/apache/opendal)、[OpenTelemetry](https://opentelemetry.io/)、[E2B](https://github.com/e2b-dev/e2b) |
| P3 | GitHub 至少 5,000 Star，且周下载至少 100 万次 | 测试中的 [Hypothesis](https://github.com/HypothesisWorks/hypothesis)、[fast-check](https://github.com/dubzzz/fast-check) 和 [jsonschema](https://github.com/python-jsonschema/jsonschema) |

按需功能即使达到 P1 或 P2 也独立安装。已归档的仓库不再接受新引入。确认官方迁移时，核对新仓库与实际发行包。例如 [Daytona 官方 SDK](https://github.com/daytona/clients) 仅在[独立接入示例](./backend/sync#daytona)中使用，两个示例固定为 2.15.0，不沿用[原项目](https://github.com/daytonaio/daytona)的 Star 数。

## 为什么保留这些例外

以下项目的 Star 数未达 P3。每项都需要至少 100 万周下载、具体用途和独立审核，禁止进入默认依赖。2026 年 12 月 18 日核对了项目仓库和下载数据。npm 使用 12 月 10 至 16 日的统计，Python 使用 PyPI Stats 的最近一周统计。

| 包 | Star | 周下载约数 | 保留原因和使用边界 |
|---|---:|---:|---|
| [fsspec](https://github.com/fsspec/filesystem_spec) | 1,395 | [1.44 亿](https://pypistats.org/packages/fsspec) | 应用已有文件系统客户端时直接接入，只读适配。普通本地目录用 `DirectoryVolume` |
| [fflate](https://github.com/101arrowz/fflate) | 3,138 | [1.89 亿](https://api.npmjs.org/downloads/point/2026-12-10:2026-12-16/fflate) | 只生成 ZIP。Node 内置压缩原语之外还需处理目录和归档格式 |
| [yauzl](https://github.com/thejoshwolfe/yauzl) | 834 | [7,791 万](https://api.npmjs.org/downloads/point/2026-12-10:2026-12-16/yauzl) | 逐条读取目录并流式解压。SDK 另查路径、条目数量、解压大小和 CRC |
| [smol-toml](https://github.com/squirrelchat/smol-toml) | 331 | [8,133 万](https://api.npmjs.org/downloads/point/2026-12-10:2026-12-16/smol-toml) | 在支持的 Node 版本解析 TOML 文本，配置对象直接交给 SDK 校验 |
| [koffi](https://github.com/Koromix/koffi) | 450 | [668 万](https://api.npmjs.org/downloads/point/2026-12-10:2026-12-16/koffi) | Node 调用系统动态库和注册原生回调，仅由需要绑定的执行环境安装 |

## 修改依赖时怎样验证

1. 在[审核清单](https://github.com/bestlyg/best-sandbox/blob/main/scripts/dependencies.toml)记录包、上游、适用范围、依据和审核日期。核对发行包指向的项目、最近维护情况和许可证。更新依赖时重新核对数据，优先替换已归档或失去维护的实现。
2. 修改对应项目的清单和锁文件。Python 功能依赖用 extra，Node 功能依赖声明为可选 peer，开发环境另行安装以覆盖测试。npm 的 `optionalDependencies` 默认会尝试安装，因此 SDK 不使用这个字段。
3. 在根目录运行 `pnpm run deps:check`。它离线比对两个 SDK、开发工具、构建工具和示例的直接依赖，拒绝未登记的包、越界使用、无效的审核记录和过期的授权项。检查使用已记录的数据，无法自动判断上游是否刚归档，也不覆盖传递依赖。
4. 按[构建与发布](./release)打包，验证包清单与源码一致。[SDK 测试](https://github.com/bestlyg/best-sandbox/blob/main/.github/workflows/test.yml)在工作区外安装基础包，验证常用路径和缺少可选包时的行为，再用完整开发环境运行功能测试。

## 持续复核上游

[上游检查](https://github.com/bestlyg/best-sandbox/blob/main/.github/workflows/dependency-review.yml)每周运行一次，也可以手动触发。它对审核清单的 `review` 表按仓库去重，读取 GitHub 元数据。已归档、已禁用、至少 365 天没有推送或低于对应 P1 / P3 Star 门槛的仓库会标记为待复核。接口不可用时单列，避免误报上游停更。报告写入 Actions 摘要。

本地可运行 `uv run --no-project python scripts/review_upstream.py`。退出码 0 表示本次检查通过，1 表示发现待复核项目，2 表示至少一个仓库无法查询。维护者仍需核对发行记录、下载量、所有权与替代方案。脚本不改动清单或锁文件。普通构建继续使用离线的 `pnpm run deps:check`。
