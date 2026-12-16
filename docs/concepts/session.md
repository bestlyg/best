# SandboxSession 会话

需要让两个工具共享一份中间文件时，给它们同一个 Session。每次 `spawn` 分配新的 `sandboxId`、默认工作区和执行队列。逻辑会话编号 `session_id` / `sessionId` 只用于关联任务和派生[存储键](./storage)。即使编号相同，两次 `spawn` 也会返回独立的句柄。

## 观察会话边界

以下片段使用已创建的 [box](./sandbox)。会话 A 在自己的工作区写入一个文件，会话 B 使用相同逻辑会话编号。B 的目录仍为空。

::: code-group
```python [Python]
async with box.spawn(session_id="sales") as a, box.spawn(session_id="sales") as b:
    await a.write_file("/workspace/n", "21")
    assert a.sandbox_id != b.sandbox_id
    assert await b.listdir("/workspace") == []
    print(a.inspect())
```
```ts [TypeScript]
const a = await box.spawn({ sessionId: "sales" })
try {
  const b = await box.spawn({ sessionId: "sales" })
  try {
    await a.writeFile("/workspace/n", "21")
    console.log(a.sandboxId !== b.sandboxId, await b.listDir("/workspace"))
    console.log(a.inspect())
  } finally { await b.close() }
} finally { await a.close() }
```
:::

## 何时分配计算资源

<div class="choice-table">

| 分配时机 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| 延迟分配 | 默认只建立文件视图。浏览文件或调用宿主服务无需启动 VM，适合只在部分请求中运行脚本的 Agent | 首次执行承担后端启动等待，模板或配额问题也可能到此时才暴露 |
| 预分配 | 用 `defer_compute=False` / `deferCompute: false` 在 `spawn` 时打开后端。确定会执行脚本时可以尽早发现申请失败 | 打开会话需要等待。即使用户最终只看了文件，也可能占用实例和配额 |

</div>

成功打开后端后，`instance_id` / `instanceId` 才可能有值。自定义后端可以省略该标识。预分配只验证后端能打开，解释器和挂载仍需用真实脚本验证。

## 并发与关闭

同一会话的[脚本调用](./execution)按提交顺序运行。文件 API 和宿主服务可以与脚本并行，修改同一文件可能产生[版本冲突](../volumes/sync)。多个会话可以并发，仍受[实例池](../backend/pool)容量限制。

退出 Python 的 `async with` 或调用 Node 的 `await s.close()` 会[取消未完成的脚本](./cancellation)并释放句柄。关闭前保存需要的[归档](./archive)。关闭后继续调用受保护的操作会报 `Session closed`。
