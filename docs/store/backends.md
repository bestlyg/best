# 存储后端与增量复制

每个库选择一个元数据后端和一种内容块存储方式。提交、树、文件清单与引用始终保存在数据库内。独立存储只接收内容块。

| 选择 | 适合 | 宿主负责 |
| --- | --- | --- |
| 默认内存 SQLite | 示例与测试 | 关闭后数据消失 |
| SQLite 文件，块内联 | 本地工作区或便携归档 | 管理数据库文件与一致性备份 |
| SQLite + DiskBlobs | 将大文件块移出数据库 | 保护专用目录，配套备份两者 |
| PostgreSQL + 内联或 S3Blobs | 多台机器经数据库共享历史 | 提供专用连接与凭据、配置对象权限、监控延迟 |

## 持久化到磁盘

```python
from best_store import BestStore, DiskBlobs

store = await BestStore.open("workspace.sqlite", blobs=DiskBlobs("workspace-blocks"))
```

```ts
import { BestStore, DiskBlobs } from "best-store";

const store = await BestStore.open({ path: "workspace.sqlite", blobs: new DiskBlobs("workspace-blocks") });
```

已有库必须继续提供匹配的存储方式和同一个块目录或桶。宿主控制专用目录及其父路径，不允许不可信进程写入。每个库在外部存储中拥有独立前缀。直接复制数据库会复制此前缀，两个独立写入的数据库共用前缀可能相互回收对象。请通过增量复制创建独立副本。

## PostgreSQL 和 S3

SDK 不创建网络连接，按需由宿主安装 Python 的 `psycopg[binary]`、`boto3` 或 Node 的 `pg`、`@aws-sdk/client-s3`。下例由环境提供数据库连接参数和 AWS 身份，桶需提前建立。接入 PostgreSQL 时省略 SQLite 路径，使用每个 Store 实例独占的连接。一个 schema 对应一个库。不要将连接池本身作为事务连接。

```python
import boto3
import psycopg
from best_store import BestStore, S3Blobs

async def inspect_store(bucket: str):
    client = boto3.client("s3")
    try:
        async with await psycopg.AsyncConnection.connect(autocommit=True) as pg:
            store = await BestStore.open(postgres=pg, blobs=S3Blobs(client, bucket))
            try:
                return await store.head()
            finally:
                await store.close()
    finally:
        client.close()
```

```ts
import { Client } from "pg";
import { S3 } from "@aws-sdk/client-s3";
import { BestStore, S3Blobs } from "best-store";

async function inspectStore(bucket: string) {
  const postgres = new Client();
  const client = new S3({});
  await postgres.connect();
  try {
    const store = await BestStore.open({ postgres, blobs: new S3Blobs(client, bucket) });
    try { return await store.head(); }
    finally { await store.close(); }
  } finally {
    client.destroy();
    await postgres.end();
  }
}
```

首次打开需要建表权限。对象客户端需要获取、写入、按前缀列举和删除权限。写入先保存内容块，然后发布引用。如果数据库事务失败，未引用的块留给后续 `gc()`。外部对象与数据库没有跨服务事务。损坏或遗失的块会使读取失败，按一致性备份恢复。

## 从一个库复制到另一个库

宿主同时可访问两端。目标库可以位于另一台机器。复制前，先选择同源或新建的目标分支。

```python
sent = await source.sync_to(target, await source.head(), "main", await target.head())
```

```ts
const sent = await source.syncTo(target, await source.head(), "main", await target.head());
```

返回本次传输的逻辑对象数。相同版本重复复制为零。接收端可以使用不同的压缩表示和存储方式。只复制所选提交及其可达历史，其他分支、保留点和宿主权限不会一起复制。

1. 读取目标分支头和对象清单，遍历源提交，跳过已有子树。
2. 在目标事务内重新检查版本及复用的对象，写入缺失对象后快进目标分支。
3. 目标有独立修改时拒绝覆盖。从共同祖先在目标新建导入分支，复制过去，再对目标主分支做三方合并。

当前算法在内存中保存目标 ID 清单和缺失内容，历史检查会遍历父提交。SQLite 用即时事务，PostgreSQL 用事务级咨询锁串行协调访问。对象存储请求占用事务时间。针对大规模初次迁移、长历史或高并发写入，先按实际数据测量耗时和内存。宿主自行安排复制频率与重试。
