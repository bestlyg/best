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

构建脚本把 `runtime/runner.py` 同步到两个包内。两端共享 `contracts` 下的身份样本、配置和测试协议。每次修改运行时后都应重新构建包。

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

云端协议测试使用官方 E2B 客户端和只监听本机的测试服务。控制面处理创建、续期和删除请求。来宾端模拟进程 RPC，将一条命令回调拆成两段输出，再检查 SDK 是否回传宿主执行结果。控制密钥只允许出现在控制面。Cube 请求必须同时携带实例路由信息、来宾认证和流量令牌。实例分配成功却没有收到流量令牌时，测试要求 SDK 跳过执行并释放实例。

Linux 来宾测试替换 SSH 和 AgentENV 的传输命令。SDK 发送的压缩运行时在本机 Linux 用户空间启动 Bubblewrap，执行真实的 Bash 和 Python 脚本。测试验证工作区写回、新会话隔离和上传临时文件清理。它无法验证远程登录、服务配额和 VM 调度。

## 在指定后端运行

编辑独立的 TOML 文件，参考[配置示例](./configuration)。探针使用调用方指定的真实计算环境。云端调用会产生资源费用，请先确认模板和配额。

```sh
python examples/probe.py contracts/base.toml
node examples/probe.mjs contracts/base.toml
```

预期在默认主机输出 `macos ok` 或 `linux ok`。探针从输入卷读取数字，执行 Bash 和 Python，并校验跨命令计算结果。使用真实远程配置时，需要看到相应后端名称并确认实例已回收。协议测试不证明远程环境可用。

## 构建文档与发行包

```sh
npm run docs:dev
npm run docs:build
npm run docs:preview
python -m pip install build
python -m build --outdir dist python
npm pack -w best-sandbox --pack-destination dist
```

站点基路径为 `/best-sandbox/`。静态产物位于 `docs/.vitepress/dist`。将仓库的 Pages 来源设为 GitHub Actions，然后运行 `docs.yml`。文档部署和包发布分别触发。发布前应在干净环境安装 wheel 和 npm tarball 并运行快速示例。

两个包各有独立的手动发布流程。配置 Trusted Publishing 时使用仓库 `bestlyg/best-sandbox`，PyPI 绑定 `publish-pypi.yml` 与 `pypi` 环境，npm 绑定 `publish-npm.yml` 与 `npm` 环境。先确认待发布版本号未被占用，发布后重新从对应注册表安装并验证。
