# 构建与发布

当前源码版本为 `0.3.0`。每个版本独立定义 API 和运行协议。为应用和远程执行环境安装同一版本的 SDK 和 Runner。

## 为远程执行准备二进制 {#guest-binaries}

发布工作流为 Linux x64 和 ARM64 准备两份来宾程序。Python 的各平台 wheel 和 sdist 都附带压缩的 Linux 二进制。npm 包复用 `runtime/linux-x64` 和 `runtime/linux-arm64` 中的程序。常规本地构建只编译宿主目标。从源码在 macOS 或 Linux 上开发跨平台部署时，先运行以下命令。

```sh
rustup target add x86_64-unknown-linux-gnu aarch64-unknown-linux-gnu
pnpm run build:guests
```

只使用 Python 时也能运行 `uv run --no-project --with ziglang==0.13.0 python scripts/build_guests.py`。脚本在项目里准备两个 SDK 的本地构建产物。更新 Rust 源码后重跑，再按下文打包。仅验证 Linux 本机架构可使用 `uv run --no-project python scripts/build_guests.py --native`。本机构建包若不含远端目标，仍可使用来宾 PATH 中的同版本 Runner。

检查含两种来宾架构的完整发行包时，为 `scripts/check_packages.py` 添加 `--guests`。脚本核对两个 ELF 文件的目标架构和共享安装脚本。准备、校验与缓存逻辑见[远程 Runner 自动部署](./concepts/protocol#guest-setup)。

先按[验证指南](./testing)检查变更。更新文档只需要构建站点和离线版，发布 Python 或 Node 包时再构建相应发行包。

## 构建文档与发行包

在仓库根目录按需选择构建命令。使用 uv 管理 Python，使用 pnpm 管理 TypeScript。从源码构建任一 SDK 都需要 Rust 1.83 以上和 Cargo。Python 包可以在未安装 Node.js 的环境中单独构建。Node 包的 `prepack` 在打包时编译本机 Runner 与 TypeScript SDK。

::: code-group
```sh [Python · uv]
uv build --package best-sandbox --out-dir dist
uv run --no-project python scripts/check_packages.py dist/*.whl dist/*.tar.gz
```

```sh [TypeScript · pnpm]
pnpm install --frozen-lockfile --ignore-scripts
mkdir -p dist
pnpm run pack:ts
uv run --no-project python scripts/check_packages.py dist/*.tgz
```

```sh [文档]
pnpm install --frozen-lockfile --ignore-scripts
pnpm run docs:build
pnpm run docs:preview
```
:::

`check_packages.py` 使用 Python 3.11 以上标准库，无需网络或发布权限。它会检查归档文件名与版本、Python 模块、SDK 的 ESM 根入口和类型声明，核对平台 wheel 的二进制和可执行权限、源码包的 Rust 工程及 npm 包的本机 Runner。CI 在干净目录中构建并试用两个发行包。开发时可用 `pnpm run docs:dev` 启动实时预览。

站点基路径为 `/best-sandbox/`。静态产物位于 `docs/.vitepress/dist`。仓库的 Pages 来源设为 GitHub Actions 时，推送到 `main` 或手动运行 `docs.yml` 都会触发文档构建。通过离线测试后，工作流将站点部署到 [GitHub Pages](https://bestlyg.github.io/best-sandbox/)。文档部署和包发布分别触发。发布前应在干净环境安装 wheel 和 npm tarball 并运行快速示例。

## 更新 API 参考

在仓库根目录运行 `pnpm run docs:api`，用 Python 源文件和 TypeScript 编译声明更新 [Python](./api/python) 和 [TypeScript](./api/typescript) 的成员表、类型链接、签名与注释。脚本会覆盖标记内部的内容。符号简介与用法示例写在标记外。

新增字段、方法、参数或返回值时，在 `scripts/api_notes.mjs` 中按符号和成员路径添加说明。例如 Python 的 `run.max_output_bytes` 和 TypeScript 的 `SandboxRunOptions.maxOutputBytes` 共用输出限制说明。未注解的 Python 成员用 `[类型, 说明]` 补充调用约定。若需展开通用字典、转发参数或外部框架的对象，在 `scripts/api_members.mjs` 中列出具体结构，再运行生成命令。

每个定义单独存放。以 Python 为例，在 `docs/api/python.md` 的对应分类中添加一行 `- [Sandbox](./python/sandbox) 创建沙箱并管理会话`。索引顺序同时决定侧栏和翻页顺序。在 `docs/api/python/sandbox.md` 中写一级标题 `# Sandbox {#sandbox}`、返回索引的链接和简介，末尾保留一对标记 `<!-- api:Sandbox -->` 和 `<!-- /api -->`。TypeScript 使用 `docs/api/typescript.md` 和同名目录。工具接入示例维护在 `examples/` 下，并由各框架指南引用。

删除或改名时同步更新详情页与索引。运行 `pnpm run docs:build` 检查遗漏、重复、缺少说明或过期的定义，`pnpm run docs:test` 验证侧栏、类型链接、成员搜索与详情页导航。

## 更新 TOML 字段参考

[TOML 索引](./toml)和字段表由 `pnpm run docs:toml` 生成。字段树、类型和枚举来自 `docs/public` 中两份 JSON Schema，默认值与执行条件维护在 `scripts/toml_reference.py`。各页的示例和用法写在 `docs/toml/` 的自动生成标记之外。

每页第一段 TOML 应能独立解析并展示本页所有字段。`pnpm run docs:build` 会检查两份 Schema 的字段覆盖、示例和生成内容，`pnpm run docs:test` 验证索引链接和字段搜索。

## 离线文档和 Playground

`pnpm run docs:build` 同时生成静态站点和 `dist/best-sandbox-docs-0.3.0.zip`。构建环境需要 Node.js、Python 3.11 以上和 Rust 1.83 以上工具链。也可以从[Playground](./playground) 下载 `best-sandbox-docs.zip`。只运行自己构建或信任来源的文件。

```sh
# 只需 Python 3.11 以上标准库，无需解压或安装项目依赖
python3 dist/best-sandbox-docs-0.3.0.zip
# 从网页下载后，在下载目录运行
python3 best-sandbox-docs.zip
```

启动器仅监听本机回环地址，自动打开浏览器。使用 `--no-browser` 只输出访问地址，使用 `--port 4281` 指定可用端口，按 Ctrl+C 停止。文档搜索、示例和 Playground 可以断网使用。GitHub 等外部链接需要网络。页面里的指令只作用于浏览器内存卷，运行真实脚本需要安装 SDK 和相应后端。

在装有 Chrome 的构建环境执行 `pnpm run docs:test`，会启动打包后的站点，阻断外部请求，验证桌面和手机宽度下的页面、文件操作、工作区隔离和只读规则。

## 使用本地发行包

在仓库外的新项目中安装这两个产物。以下以 Apple 芯片的 macOS 为例，将路径和 wheel 文件名换成本机对应的构建产物。这一步只在本机安装，包管理器仍需获取缺少的依赖。

```sh
uv init --bare --python 3.12
uv add /path/to/dist/best_sandbox-0.3.0-py3-none-macosx_11_0_arm64.whl 'pydantic>=2.11,<3'
pnpm init --bare
pnpm add /path/to/dist/best-sandbox-0.3.0.tgz zod@^4
```

框架依赖由应用直接安装。参见[框架接入](./harness)。运行云端探针还需安装 `e2b@2.67.1`。独立项目可先运行 [快速示例](./guide#生成一份报告)，再接入实际服务。

## 手动发布

本机构建的 wheel 和 Node 包包含当前平台的 Runner。手动工作流分别为 macOS、Linux 的 x64 与 arm64 以及 Windows x64 编译。Python 按平台生成 wheel，另附带 Rust 源码的 sdist。Node 将各平台可执行文件合并到一个包中。Windows 包含原生 Runner。[WSL2](./backend/wsl) 另需在发行版中安装同版本 Linux Runner。[ProjFS](./backend/projfs) 按需加载 Windows 可选组件，安装包不含系统 DLL。[WinFsp](./backend/winfsp) 实时挂载所需的驱动由用户另行安装。

两个包各有独立的手动发布流程。Python 通过 `uv publish` 发布到 PyPI，TypeScript 通过 `pnpm publish` 发布到 npm。配置 Trusted Publishing 时使用仓库 `bestlyg/best-sandbox`，PyPI 绑定 `publish-pypi.yml` 与 `pypi` 环境，npm 绑定 `publish-npm.yml` 与 `npm` 环境。先确认待发布版本号未被占用，发布后重新从对应注册表安装并验证。
