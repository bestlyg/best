# BestStore

用 Python 和 TypeScript 为文件树创建分支，按内容复用数据，审阅变更后原子发布。两个 SDK 共享 SQLite、PostgreSQL 与块格式。核心仅使用标准库。接入 BestVFS 时从 `best_store.vfs` 或 `best-store/vfs` 导入 `VersionedVolume`。BestStore 0.1.1 的卷适配器需要 BestVFS 0.1.2 或更高的 0.1.x 版本。

## 安装

Python 3.11 及以上用 `uv add best-store`，使用卷适配器时用 `uv add 'best-store[vfs]'`。Node.js 24 及以上用 `pnpm add best-store`，使用卷适配器时同时安装 `best-vfs@^0.1.2`。

## 在仓库中运行

使用 Python 3.12、Node.js 24、uv 和根目录指定的 pnpm。

```sh
git clone https://github.com/bestlyg/best.git
cd best
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run build
```

```sh
pnpm run examples:store
pnpm run test:store
```

示例先从报告初稿分出草稿，在主分支和草稿上分别编辑同一文件。第一次合并报告冲突，第二次选择草稿，输出 v2。

## Python

```python
import asyncio

from best_store import BestStore, StoreConflict


async def main():
    store = await BestStore.open()
    try:
        base = await store.commit("main", await store.head(), {"report.md": "v1"})
        await store.fork("draft", base)
        draft = await store.commit("draft", base, {"report.md": "v2"})
        current = await store.commit("main", base, {"report.md": "review"})
        try:
            await store.merge("main", current, draft)
        except StoreConflict as error:
            print(error.paths)
        merged = await store.merge("main", current, draft, {"report.md": "theirs"})
        print((await store.read(merged, "report.md")).decode())
    finally:
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
```

## TypeScript

```ts
import { BestStore, StoreConflict } from "best-store";
const store = await BestStore.open();
try {
  const base = await store.commit("main", await store.head(), {
    "report.md": "v1",
  });
  await store.fork("draft", base);
  const draft = await store.commit("draft", base, { "report.md": "v2" });
  const current = await store.commit("main", base, { "report.md": "review" });
  try {
    await store.merge("main", current, draft);
  } catch (error) {
    if (!(error instanceof StoreConflict)) throw error;
    console.log(error.paths);
  }
  const merged = await store.merge("main", current, draft, {
    "report.md": "theirs",
  });
  console.log((await store.read(merged, "report.md")).toString());
} finally {
  await store.close();
}
```

## 使用边界

- 默认库在内存中，关闭时释放。持久化传入 SQLite 路径，或由宿主提供专用 PostgreSQL 连接。外部块存储使用独立的目录或 S3 前缀。
- 分支和保留点保护可达的全部历史。合并冲突按路径处理，复制只允许快进。复制需要在内存中容纳本批缺失数据。
- 版本卷默认只读。可写卷按文件提交，任务所有修改一起发布时先分叉再合并。正文或检查点用独立库和只允许创建的卷。宿主负责认证、授权、隔离和保留策略。
- [快速开始](https://bestlyg.github.io/best/store/guide) · [设计与格式](https://bestlyg.github.io/best/store/architecture) · [产品接入](https://bestlyg.github.io/best/store/integration) · [后端与复制](https://bestlyg.github.io/best/store/backends) · [双语言 API](https://bestlyg.github.io/best/store/api)

## 可选远端驱动验证

在单独的测试环境中安装 Python 的 `psycopg[binary]`、`boto3`、`moto[server]` 和 Node 的 `pg`、`@aws-sdk/client-s3`。从仓库根目录运行下列命令，使用独立的 PostgreSQL 测试库，按需设置 PGPORT 和 PGUSER。NODE_PATH 指向包含上述 Node 客户端的 node_modules。脚本创建临时 schema 并在结束时移除，S3 使用仅监听回环地址的 Moto 服务。

```sh
PGHOST=127.0.0.1 PGDATABASE=store_test PYTHONPATH=packages/store/python/src python packages/store/integration/remote.py
```
