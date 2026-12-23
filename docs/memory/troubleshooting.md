# 写入和召回排错

「写入成功却搜不到」时，先从同一请求身份和写入回执出发。直接回读不经过关键词排名，可以先排除版本、权限和来源问题。

## 用回执定位问题

假设 `receipt` 来自 `observe`，`space` 是写入目标，`access` 是本次重新解析的权限。下面只检查状态，不打印原文。

```python
progress = await app.engine.status(access, space, receipt.operation_id)
item = await app.engine.read_evidence(access, receipt.ref)
print(progress is not None, item is not None)
```

```ts
const progress = await app.engine.status(access, space, receipt.operationId);
const item = await app.engine.readEvidence(access, receipt.ref);
console.log(progress != null, item != null);
```

| 现象 | 优先核对 | 下一步 |
| --- | --- | --- |
| `status` 拒绝读取 | 只有写权限，或用户已经退出空间 | 由宿主核对授权，不把写权限当读权限 |
| 找不到操作 | 实例是否重启、目标空间和操作 ID 是否对应 | 对照[存储目录](./presets#storage)，检查是否连到另一实例 |
| 有回执，回读为空 | 是否更正或撤回、白名单是否为空、外部来源能否按原版本回读 | 检查[连接策略](./configuration)，不要回退到旧缓存 |
| 原文可读，关键词搜不到 | 正文是否允许索引，查询是否包含原文词语，预算是否足够 | 先用原文中的独特词和充足字符预算查询，再逐项恢复限制 |
| 能搜到原话，找不到派生记忆 | 是否选择处理器、是否允许派生、是否只等待 `accepted` | 看[回执进度](./structures#receipt)，确认处理器实际运行 |
| 全文能命中，向量未命中 | 是否绑定嵌入模型，向量索引是否追上写入 | 先同步索引；若仍失败，核对模型和分块配置 |

## 重试还是提交新版本

网络中断后没有收到回执，按原来源 ID、版本和内容重试。若文字已经变化，改用新版本并指定预期上一版。遇到冲突先检查是否有并发更新，不要循环提交不同版本号来绕过冲突。见[更正与撤回](./sdk)。

## 能读到文字，但回答仍然不对

把问题分成三步：相关来源是否可读、召回结果是否包含关键片段、模型是否正确使用了片段。例如「按财务月」前面的「不再」被裁掉，应检查分块和交付预算；新旧规则都完整出现时，应检查时间和适用范围。仅凭总分无法区分这两种问题。见[评估与基准](./benchmarks)。
