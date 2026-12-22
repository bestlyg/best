---
title: backend.diagnoseBackend · TypeScript API
pageClass: api-reference api-detail
---

# backend.diagnoseBackend {#diagnosebackend}

[TypeScript API](../typescript) · [后端预检](../../backends#diagnostics) · [Python 对应函数](../python/diagnose-backend)

只检查本机可见的运行条件。`passed` 是已检测项，`missing` 是未找到的依赖，`manual` 是仍需实测的条件。不会启动进程、访问云端或创建挂载。

<!-- api:backend.diagnoseBackend -->

函数 · `import { diagnoseBackend } from "best-sandbox/backend"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/backend.mts#L53)

## 参数与返回值

| [`backend.diagnoseBackend`](#diagnosebackend) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="diagnosebackend-backend" data-path="backend" href="#diagnosebackend-backend"><code>backend</code></a><br><code class="api-type"><a href="./sandboxbackend">SandboxBackend</a></code><br><small>参数 · 必填</small> | 待检查的后端实例。按内置实现及其默认卷模式检查，第三方实现交给宿主确认。 |
| <a class="api-member" id="diagnosebackend-return" data-path="return" href="#diagnosebackend-return"><code>返回值</code></a><br><code class="api-type">{ passed: string&#91;&#93;; missing: string&#91;&#93;; manual: string&#91;&#93;; }</code><br><small>返回</small> | 本机预检报告。passed 是已检测项，missing 是未找到的依赖，manual 是仍需人工确认的条件。仅凭报告不能确认实机可用。 |
| <a class="api-member" id="diagnosebackend-return-passed" data-path="return.passed" href="#diagnosebackend-return-passed"><code>返回值.<wbr>passed</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 本机可检测且已满足的条件。 |
| <a class="api-member" id="diagnosebackend-return-missing" data-path="return.missing" href="#diagnosebackend-return-missing"><code>返回值.<wbr>missing</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 未找到的本机依赖或不匹配的平台。 |
| <a class="api-member" id="diagnosebackend-return-manual" data-path="return.manual" href="#diagnosebackend-return-manual"><code>返回值.<wbr>manual</code></a><br><code class="api-type">string&#91;&#93;</code><br><small>字段 · 必填</small> | 仍需实测的权限、服务与来宾环境。 |

## 定义与源码注释

```ts
/** Inspect host prerequisites without starting a process, mounting or contacting a service. */
export declare function diagnoseBackend(backend: SandboxBackend): {
  passed: string[];
  missing: string[];
  manual: string[];
};
```

<!-- /api -->
