---
title: testing.checkBackendContract · TypeScript API
pageClass: api-reference api-detail
---

# testing.checkBackendContract {#checkbackendcontract}

[TypeScript API](../typescript) · [扩展契约测试](../../testing#extension-contracts)

在专用后端实际执行两条 Bash 命令，核对工作区提交规则并关闭后端。云后端可能计费。

<!-- api:testing.checkBackendContract -->

函数 · `import { checkBackendContract } from "best-sandbox/testing"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/testing.mts#L52)

## 参数与返回值

| [`testing.checkBackendContract`](#checkbackendcontract) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="checkbackendcontract-backend" data-path="backend" href="#checkbackendcontract-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>参数 · 必填</small> | 专用测试后端，需要支持 Bash 和同步工作区。会实际执行两次脚本，随后关闭后端。 |
| <a class="api-member" id="checkbackendcontract-return" data-path="return" href="#checkbackendcontract-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>返回</small> | 验证成功写入、失败时保持原工作区及释放会话，失败时抛出异常。 |

## 定义与源码注释

```ts
/** Run two Bash calls against a disposable backend, then close it. */
export declare function checkBackendContract(
  backend: SandboxBackend,
): Promise<void>;
```

<!-- /api -->
