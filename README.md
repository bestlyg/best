# Best

BestVFS 把不同来源的文件放在同一棵目录树中。BestSandbox 把这棵树交给指定的执行后端，负责会话、权限、挂载和写回。BestMemory 管理可验证的来源和派生记忆。BestStore 保存不可变的文件与目录版本，负责分支、合并、回收和增量复制。四个项目都提供 Python 与 TypeScript 实现，只需要文件操作时可以单独使用 BestVFS。

| 模块 | 从这里开始 | 源码 |
| --- | --- | --- |
| BestVFS | [概念与卷选型](packages/vfs/README.md) · [双 SDK API](docs/vfs/api.md) | [Python](packages/vfs/python) · [TypeScript](packages/vfs/typescript) |
| BestSandbox | [执行后端与示例](packages/sandbox/README.md) · [架构](docs/architecture.mdx) | [Python](packages/sandbox/python) · [TypeScript](packages/sandbox/typescript) |
| BestMemory（源码开发版） | [示例](docs/memory/guide.mdx) · [源码地图](docs/memory/code.mdx) · [扩展开发](docs/memory/extensions.mdx) · [双端验证范围](docs/memory/parity.md) | [Python](packages/memory/python) · [TypeScript](packages/memory/typescript) |
| BestStore（源码开发版） | [快速开始](packages/store/README.md) · [分支与合并](docs/store/architecture.md) · [卷接入](docs/store/integration.md) | [Python](packages/store/python) · [TypeScript](packages/store/typescript) |
| Pi Coding Agent | [版本工作区](docs/agents/pi.md) · [记忆与撤回](docs/memory/pi.md) | [Sandbox](adapters/pi) · [Memory](adapters/pi-memory) |
| 沙盒配置与 DSH | [接入指南](docs/agents/dsh-native.mdx) | [UI](packages/sandbox-ui) · [DSH](adapters/dsh) |

[Rspress 文档站](https://bestlyg.github.io/best/) · [BestVFS 文档](https://bestlyg.github.io/best/vfs) · [BestSandbox 文档](https://bestlyg.github.io/best/sandbox) · [BestStore 文档](https://bestlyg.github.io/best/store) · [AI 纯文本](https://bestlyg.github.io/best/llms.txt)

## 开发

在仓库根目录使用 Python 3.12、Node.js 24、uv 和根目录 `package.json` 指定的 pnpm 版本。每种语言各维护一份锁文件。首次运行跨语言测试前先编译 Node 包。

```sh
git clone https://github.com/bestlyg/best.git
cd best
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
uv run --locked pytest -q
pnpm test
pnpm run examples
```

只开发文件系统时可以运行 `pnpm run test:vfs` 和 `uv run --locked pytest -q packages/vfs/python/tests packages/vfs/integration`。完整命令和平台条件见 [开发指南](AGENTS.md) 与 [安全边界](SECURITY.md)。

## 在同一个会话里使用两个包

下面的示例在工作区内运行。挂载点由应用指定，创建会话会固定路径绑定，卷仍由应用持有。通过文件 API 读写不会启动执行实例。

```python
import asyncio
from best_vfs import MemoryVolume, VirtualFileSystem
from best_sandbox import Sandbox

async def main():
    fs = VirtualFileSystem({"/data": MemoryVolume({"note.txt": "hello"})})
    box = Sandbox.create(vfs=fs)
    try:
        async with box.spawn() as session:
            print(await session.vfs.read_file("/data/note.txt"))
    finally:
        await box.close()

asyncio.run(main())
```

```ts
import { MemoryVolume, VirtualFileSystem } from "best-vfs";
import { Sandbox } from "best-sandbox";

const fs = new VirtualFileSystem({
  "/data": new MemoryVolume({ "note.txt": "hello" }),
});
await using box = Sandbox.create({ vfs: fs });
await using session = await box.spawn();
console.log(await session.vfs.readFile("/data/note.txt"));
```

[Python 测试](packages/sandbox/python/tests/test_best_vfs.py) 和 [TypeScript 测试](packages/sandbox/typescript/test/best-vfs.test.mjs) 展示了组合卷、路径拒绝规则与会话写回。执行脚本可从 [Python 示例](packages/sandbox/examples/quickstart-py) 或 [TypeScript 示例](packages/sandbox/examples/quickstart-ts) 开始。

## 迁移与发布

两个旧仓库的主分支历史都保留在本仓库中。包名保持不变，BestVFS 单独管理版本。BestSandbox 的 Python 和 Node 包依赖同语言的 BestVFS，UI 与 DSH 跟随 BestSandbox 版本。注册表中的旧版包可能与工作区不同。跨包开发请使用上面的工作区安装步骤。

已有 BestSandbox SQLite 数据库需要单独处理。新版 DatabaseVolume 使用 BestVFS 的 `vfs_files` 和 `vfs_revisions` 表，既有的 `sandbox_files` 和 `sandbox_revisions` 不会自动导入。切换前请备份数据并验证读写。

文档使用 Rspress。执行 `pnpm run docs:dev` 预览，执行 `pnpm run docs:build` 和 `pnpm run docs:test` 验证。推送到 `main` 会启动测试，文档检查通过后自动更新 [GitHub Pages](https://bestlyg.github.io/best/)。推送 `vfs-vX.Y.Z` 单独发布 BestVFS，推送 `sandbox-vX.Y.Z` 发布 BestSandbox、UI 与 DSH。发布前参阅[打包与发布](docs/release.mdx)。

[MIT License](LICENSE)
