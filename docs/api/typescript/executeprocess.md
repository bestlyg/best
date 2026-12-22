---
title: backend.executeProcess · TypeScript API
pageClass: api-reference api-detail
---

# backend.executeProcess {#executeprocess}

[TypeScript API](../typescript) · [执行后端](../typescript#执行后端) · [Python 的 `execute_process`](../python/execute-process)

适合只处理一次[执行协议](../../concepts/protocol)请求的进程。通过标准输入输出收发帧，子进程退出后才返回。执行程序负责隔离与脚本时限。需要复用进程时选择 [ExecutionPipe](./executionpipe)。

<!-- api:backend.executeProcess -->

函数 · `import { executeProcess } from "best-sandbox/backend"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/transport.mts#L163)

## 参数与返回值

| [`backend.executeProcess`](#executeprocess) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="executeprocess-t" data-path="T" href="#executeprocess-t"><code>T</code></a><br><code class="api-type"><a href="./backendframe">BackendFrame</a></code><br><small>泛型约束</small> | 在通用请求字段上可加入受信任的后端专用参数。 |
| <a class="api-member" id="executeprocess-argv" data-path="argv" href="#executeprocess-argv"><code>argv</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>参数 · 必填</small> | 由宿主选定的受信程序及独立参数。程序必须实现逐行 JSON 协议，脚本通过标准输入传递。 |
| <a class="api-member" id="executeprocess-frame" data-path="frame" href="#executeprocess-frame"><code>frame</code></a><br><code class="api-type">T</code><br><small>参数 · 必填</small> | 本次调用的协议帧，含脚本、挂载、限制及本次显式环境变量。 |
| <a class="api-member" id="executeprocess-dispatch" data-path="dispatch" href="#executeprocess-dispatch"><code>dispatch</code></a><br><code class="api-type"><a href="./backenddispatch">BackendDispatch</a></code><br><small>参数 · 必填</small> | 把命令、工作区或实时卷回调交还给当前会话，等待授权后的结果。 |
| <a class="api-member" id="executeprocess-signal" data-path="signal" href="#executeprocess-signal"><code>signal</code></a><br><code class="api-type">AbortSignal</code><br><small>参数 · 必填</small> | 收到取消信号后应终止当前调用并等待清理完成。 |
| <a class="api-member" id="executeprocess-options" data-path="options" href="#executeprocess-options"><code>options</code></a><br><code class="api-type">{ stopOnEof?: boolean; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | 单次进程的停止方式。 |
| <a class="api-member" id="executeprocess-options-stoponeof" data-path="options.stopOnEof" href="#executeprocess-options-stoponeof"><code>options.<wbr>stopOnEof</code></a><br><code class="api-type">boolean</code><br><small>字段 · 可选</small> | 关闭时先结束标准输入，让支持 EOF 的传输自行退出。超时仍会强制结束。 |
| <a class="api-member" id="executeprocess-return" data-path="return" href="#executeprocess-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;<a href="./backendreply">BackendReply</a>&gt;</code><br><small>返回</small> | 协议终态中的执行结果。协议错误和异常退出会抛出错误，不会重放。 |

## 定义与源码注释

```ts
/** Exchange one frame with a trusted protocol process, without a shell or retry. */
export declare function executeProcess<T extends BackendFrame>(
  argv: readonly string[],
  frame: T,
  dispatch: BackendDispatch,
  signal: AbortSignal,
  options?: {
    stopOnEof?: boolean;
  },
): Promise<BackendReply>;
```

<!-- /api -->
