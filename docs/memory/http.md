# HTTP 服务

当多个应用需要共享记忆时，让一个服务端负责引擎和存储。调用方只传凭据和业务数据。Python 与 Node 都有原生服务入口，选择一个即可，无需同时部署两端。

## 在宿主中创建服务

以下是接入现有认证系统的工厂函数。`resolve_grant` / `resolveGrant` 由宿主实现：验证凭据，查询租户与资源权限，成功返回 `AccessContext`，失败返回空值。不能从请求正文或模型输出拼出授权。

### Python：ASGI

```python
from best_memory import BestMemory
from best_memory.ports import AccessResolver
from best_memory_server import create_app


def make_service(resolve_grant):
    class Resolver(AccessResolver):
        async def resolve(self, request):
            grant = await resolve_grant(request.token)
            if grant is None:
                raise PermissionError
            return grant

    return create_app(BestMemory(environ={}), access_resolver=Resolver())
```

将返回的应用交给支持 lifespan 的 ASGI 服务器。保留启动与关闭事件，让服务管理引擎生命周期。示例使用进程内存储，多工作进程不会自动共享这些数据。

### Node：HTTP

```ts
import { BestMemory, type AccessContext } from "best-memory";
import { createMemoryServer } from "best-memory/server";

async function makeService(resolveGrant: (token: string) => Promise<AccessContext | undefined>) {
  const app = await new BestMemory().start();
  const server = createMemoryServer(app, { resolveAccess: resolveGrant });
  return { server, app };
}
```

宿主拿到返回值后调用 `server.listen(0, "127.0.0.1")` 可在本机分配空闲端口。关闭时先停止监听，等 `server.close` 回调完成后再 `await app.close()`。完整监听与回收示例见 [Node 服务测试入口](https://github.com/bestlyg/best/blob/main/packages/memory/integration/http-fixture.mjs)。

## 从写入到回读 {#requests}

先用 `GET /healthz` 检查服务可用性，再带 Bearer 凭据调用 `GET /v1/status` 确认可读写范围。以下 POST 均发送 JSON，使用 `Content-Type: application/json` 和 `Authorization: Bearer <凭据>`。示例假设主体可读写 `inbox`。

**1. 写入。** `POST /v1/observations` 的来源字段用下划线命名，即使客户端是 JavaScript 也一样。

```json
{
  "space_id": "inbox",
  "sources": [{"source_id": "invoice", "source_version": "v1", "speaker": "user", "text": "Use the blue ledger for invoices."}]
}
```

保存响应中 `receipts[0].ref` 和 `receipts[0].operation_id`。前者指向精确版本，后者用于查询处理进度。重试原请求时保留同一版本和内容。

**2. 搜索。** `POST /v1/recall` 指定业务选择。返回的 `evidence` 数组可能为空，不能假定第一项一定存在。

```json
{"spaces": ["inbox"], "query": "invoices", "budget": 256, "limit": 1}
```

**3. 打开引用。** 将写入响应记作 `result`，按下表构造请求对象，原样使用返回的引用，避免自己重建版本字段。

| POST 路径 | 请求对象（JavaScript） | 核对内容 |
| --- | --- | --- |
| `/v1/evidence` | `{ ref: result.receipts[0].ref }` | 这一版是否仍可读取 |
| `/v1/evidence/batch` | `{ ordered_refs: [result.receipts[0].ref] }` | 返回的引用是否齐全 |
| `/v1/operations/status` | `{ space_id: "inbox", operation_id: result.receipts[0].operation_id }` | 下游是否已经处理该次写入 |

## 响应与拒绝条件

| 状态 | 可复现的例子 | 调用方处理 |
| --- | --- | --- |
| `401` | 未带凭据访问 `/v1/status` | 重新认证，不在日志中记录请求头 |
| `403` | 请求未获授权的空间 | 核对授权与选择范围，不扩大默认权限 |
| `404` | 回读不可见或已撤回的引用 | 停止展示旧引文，不推断对象是否存在 |
| `409` | 恢复时指定的上一版不是撤回版本 | 重新核实业务状态和版本条件 |
| `422` | 在观察正文中自行指定 `tenant_id` | 去掉越界字段，由服务解析身份 |

空数组 `spaces: []` 是有效的空选择，不是查询所有空间。更多接口见[服务端点清单](#endpoints)。从仓库根目录构建 Node 包后，运行 `uv run --locked pytest -q packages/memory/integration/test_memory_http.py` 可对照两端的实际响应。

## 全部服务端点 {#endpoints}

| 目的 | 接口 |
| --- | --- |
| 就绪、当前主体范围 | `GET /healthz`、`GET /v1/status` |
| 写入、查询与精确回读 | `POST /v1/observations`、`/v1/recall`、`/v1/evidence`、`/v1/evidence/batch` |
| 处理和进度 | `POST /v1/processors/run`、`/v1/operations/status` |
| 目录与内容 | `POST /v1/views/{name}/list`、`/file`、`/search`、`/observations`，后面三项使用同一视图前缀 |
| 摘要、上下文和反馈 | `POST /v1/summaries/compact`、`/v1/context`、`/v1/feedback`、`/v1/executions` |

除就绪检查外，请求需要 Bearer 凭据。正文只能收窄服务端授予的范围。一个请求里的 `spaces = []` 表示没有可读空间。结果带有 `Cache-Control: no-store`。不要把健康状态作为访问授权依据。

[双端验证范围](./parity)区分已逐字段对照的接口与各端单独验证的功能。
