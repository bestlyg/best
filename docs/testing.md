# 验证与发布

## 从仓库构建

```sh
npm ci --ignore-scripts
npm run build
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e './python[langchain,dsh,piagent,cloud]' pytest pytest-asyncio
python -m pytest -q python/tests
python -m pytest -q -c python/pyproject.toml integration
npm test
npm run examples
```

示例检查自动发现 `examples/` 下的 Python 和 Node 程序。它在当前虚拟环境中运行，包含三个框架的双端调用、DSH 官方客户端到 Python 服务的联调、快速示例与本地后端探针。可通过 `PYTHON` 指定 Python 解释器的绝对路径。

共享运行时的源文件在 `python/src/best_sandbox/_runtime/runner.py`。Python 构建会直接包含它。TypeScript 编译时会复制这份文件，`npm pack` 在打包前自动触发编译。两个 SDK 共享 `contracts` 下的身份样本、配置和测试协议。

## 执行矩阵

| 后端 | 默认测试 | 可选实机验证 |
|---|---|---|
| macOS | macOS 上运行原生命令、只读挂载、拒绝读取、版本冲突和超时 | 开启 macFUSE 5 |
| Linux | Linux 上运行 Bubblewrap 同步模式 | 开启 FUSE |
| Docker | 默认跳过 | 本地守护程序与预装镜像 |
| E2B / Cube | 官方 SDK 连接本地 REST 和 Connect RPC 服务，检查身份、授权头、回调和释放。独立测试验证实例池 | 真实模板与凭据 |
| MicroVM | 本地替代 SSH 传输，在 Linux 上执行压缩的来宾程序 | 已配置的 SSH 主机别名 |
| AgentENV | 本地模拟 CLI 在 Linux 上执行上传、解释器调用与清理 | 已认证的 aenv CLI 与模板 |
| Custom | 注入应用端后端、取消执行、观测与关闭 | 应用自行加入契约测试 |

使用下列环境变量打开 Docker 与 FUSE 实机测试。未具备条件时仅启用可用的目标。测试程序不会自动修改系统权限。

```sh
docker pull python:3.12-slim
python -m pip install 'fusepy==3.0.1'
export BEST_TEST_DOCKER=1
export BEST_TEST_FUSE=1
export BEST_TEST_PYTHON="$PWD/.venv/bin/python"
python -m pytest -q python/tests
npm test
```

## 本地验证远程协议

`integration/` 通过同一组测试驱动 Python 和 Node 客户端。先运行 `npm run build` 并安装上方列出的 Python 扩展。下面两组测试均无需真实云端凭据或模板。

| 测试 | 运行环境 | 验收内容 |
|---|---|---|
| `test_cloud.py` | macOS 或 Linux | 两种语言各运行 E2B、Cube、Cube 无流量令牌三个场景 |
| `test_guests.py` | 安装 Bubblewrap 的 Linux | 两种语言各运行 MicroVM 和 AgentENV 两个场景 |

云端协议测试使用官方 E2B 客户端和只监听本机的测试服务。控制面处理创建、续期和删除请求。来宾端模拟进程 RPC，将一条命令回调拆成两段输出，再检查 SDK 是否回传宿主执行结果。测试会检查创建实例时已禁用互联网出站，Cube 还必须关闭公开入站。控制密钥只允许出现在控制面。Cube 请求必须同时携带实例路由信息、来宾认证和流量令牌。实例分配成功却没有收到流量令牌时，测试要求 SDK 跳过执行并释放实例。

Linux 来宾测试替换 SSH 和 AgentENV 的传输命令。SDK 发送的压缩运行时在本机 Linux 用户空间启动 Bubblewrap，执行真实的 Bash 和 Python 脚本。测试验证工作区写回、新会话隔离和上传临时文件清理。AgentENV 测试让首次就绪检查返回失败，随后检查上传与执行次数。单元测试另行覆盖等候就绪期间的取消和实例删除。这组模拟测试无法验证远程登录、服务配额和 VM 调度。

## 在指定后端运行

编辑独立的 TOML 文件，参考[配置示例](./configuration)。探针使用调用方指定的真实计算环境。云端调用会产生资源费用，请先确认模板和配额。

```sh
python examples/probe.py contracts/base.toml
node examples/probe.mjs contracts/base.toml
```

预期在默认主机输出 `macos ok` 或 `linux ok`。探针从输入卷读取数字，执行 Bash 和 Python，并校验跨命令计算结果。使用真实远程配置时，需要看到相应后端名称并确认实例已回收。协议测试不证明远程环境可用。

### 核对云端实例复用

在私有 Cube 或 E2B 配置中设置 `idle_seconds = 30` 和 `max_instances = 1`，选择模板支持的 `volume_mode`。保持脚本命令回调可用。传入受信配置文件，避免提交密钥或内部地址。

```sh
python examples/probe.py /path/to/cloud.toml --reuse
node examples/probe.mjs /path/to/cloud.toml --reuse
```

以 Cube 为例，成功时两条命令分别输出 `cube reuse ok`。探针先在第一个会话写入文件并完成计算，然后切换会话，验证实例 ID 相同、新来宾工作区中不存在旧文件，并且宿主回调读取到了第二次执行的 ID。两次会话都会显式关闭，随后关闭 Backend。请通过控制面独立核对实例是否销毁。若服务端未返回流量令牌，请核对模板和私有入口配置，保留来宾认证与 TLS 校验。

### 本版验证范围

| 环境 | 两个 SDK 的验证结果 |
|---|---|
| macOS、Linux、Docker | 实际运行命令。macOS 与 Linux 还验证了 FUSE 挂载 |
| Cube | 在真实 VM 上分别测试 sync 与 FUSE，覆盖按次销毁和同身份复用。另用两台 VM 同时结束会话，控制面显示只保留一台，后续会话复用了该实例，关闭后活跃实例数回到零 |
| MicroVM | 通过 OpenSSH 在已启动的 Linux 环境中运行 Bubblewrap。未测试特定虚拟化平台的创建或销毁 |
| E2B 公有云 | 真实客户端连接本机协议服务，未向公有云申请实例 |
| AgentENV | 核对官方 CLI 参数并模拟传输，在 Linux 上运行真实来宾程序。未连接独立的 AgentENV 服务 |

## 构建文档与发行包

在仓库根目录按需选择构建命令。Python 包可以在未安装 Node.js 的环境中单独构建。Node 包由 `prepack` 在打包时编译，运行打包命令前安装工作区依赖即可。

::: code-group
```sh [Python]
python -m pip install build
python -m build --outdir dist python
python scripts/check_packages.py dist/*.whl dist/*.tar.gz
```

```sh [Node ESM]
npm ci --ignore-scripts
mkdir -p dist
npm pack -w best-sandbox --pack-destination dist
python3 scripts/check_packages.py dist/*.tgz
```

```sh [文档]
npm ci --ignore-scripts
npm run docs:build
npm run docs:preview
```
:::

`check_packages.py` 使用 Python 3.11 以上标准库，无需网络或发布权限。它会检查归档文件名与版本、Python 模块、各框架的 ESM 入口和类型声明，并逐字节比较两个包内的运行时和源码。CI 在干净目录中构建并试用两个发行包。开发时可用 `npm run docs:dev` 启动实时预览。

站点基路径为 `/best-sandbox/`。静态产物位于 `docs/.vitepress/dist`。将仓库的 Pages 来源设为 GitHub Actions，然后运行 `docs.yml`。文档部署和包发布分别触发。发布前应在干净环境安装 wheel 和 npm tarball 并运行快速示例。

### 离线文档和 Playground

`npm run docs:build` 同时生成静态站点和 `dist/best-sandbox-docs-0.2.1.zip`。构建环境需要 Node.js 和 Python 3.11 以上。也可以从部署后的 Playground 下载 `best-sandbox-docs.zip`。只运行自己构建或信任来源的文件。

```sh
# 无需解压，也不需要安装 npm 或 Python 依赖
python3 dist/best-sandbox-docs-0.2.1.zip
# 从网页下载后，在下载目录运行
python3 best-sandbox-docs.zip
```

启动器仅监听本机回环地址，自动打开浏览器。使用 `--no-browser` 只输出访问地址，使用 `--port 4281` 指定可用端口，按 Ctrl+C 停止。文档搜索、示例和 Playground 可以断网使用。GitHub 等外部链接需要网络。页面里的指令只作用于浏览器内存卷，运行真实脚本需要安装 SDK 和相应后端。

在装有 Chrome 的构建环境执行 `npm run docs:test`，会启动打包后的站点，阻断外部请求，验证桌面和手机宽度下的页面、文件操作、工作区隔离和只读规则。

### 使用本地发行包

在仓库外的新项目中安装这两个产物。将下面的路径换成构建目录的绝对路径。这一步只在本机安装，包管理器仍需获取缺少的依赖。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '/path/to/dist/best_sandbox-0.2.1-py3-none-any.whl[langchain,dsh,piagent,cloud]'
npm install /path/to/dist/best-sandbox-0.2.1.tgz
```

Node 的各框架是可选依赖，按[框架接入](./harness)安装相应 peer 依赖。运行云端探针还需安装 `e2b@2.67.1`。独立项目可先运行 [快速示例](./guide#生成一份报告)，再接入实际服务。

### 手动发布

两个包各有独立的手动发布流程。配置 Trusted Publishing 时使用仓库 `bestlyg/best-sandbox`，PyPI 绑定 `publish-pypi.yml` 与 `pypi` 环境，npm 绑定 `publish-npm.yml` 与 `npm` 环境。先确认待发布版本号未被占用，发布后重新从对应注册表安装并验证。
