---
title: SandboxLifecycle · TypeScript API
pageClass: api-reference api-detail
---

# SandboxLifecycle {#sandboxlifecycle}

[TypeScript API](../typescript)

通过 [Sandbox.create](./sandbox#sandbox-create) 设置[会话过期与回收](../../concepts/session#expiry)。使用配置文件时，参见 [lifecycle 表](../../toml/sandbox#lifecycle)。所有时间均为整数秒。

<!-- api:SandboxLifecycle -->

类型 · `import type { SandboxLifecycle } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/lifecycle.mts#L2)

## 成员与类型

| [`SandboxLifecycle`](#sandboxlifecycle) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxlifecycle-sessionidleseconds" data-path="sessionIdleSeconds" href="#sandboxlifecycle-sessionidleseconds"><code>sessionIdleSeconds</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 会话连续空闲达到此秒数时关闭。脚本、工作区操作、文件读写及服务调用结束后重新计时。0 关闭空闲回收。默认 900。取值 0–86400。 |
| <a class="api-member" id="sandboxlifecycle-sessionmaxseconds" data-path="sessionMaxSeconds" href="#sandboxlifecycle-sessionmaxseconds"><code>sessionMaxSeconds</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 从会话创建起计算的最长寿命，单位为秒。到期请求取消排队和执行中的脚本。0 关闭最长寿命限制。默认 3600。取值 0–86400。 |
| <a class="api-member" id="sandboxlifecycle-cleanupintervalseconds" data-path="cleanupIntervalSeconds" href="#sandboxlifecycle-cleanupintervalseconds"><code>cleanupIntervalSeconds</code></a><br><code class="api-type">number</code><br><small>只读 · 字段 · 可选</small> | 宿主检查活动会话的最大间隔秒数。已知截止时间更近时提前检查。此值不控制云实例池或执行模块的磁盘扫描。默认 60。取值 1–3600。 |

## 定义与源码注释

```ts
/** Monotonic session deadlines in seconds. Zero disables the corresponding deadline. */
export type SandboxLifecycle = Readonly<{
  sessionIdleSeconds?: number;
  sessionMaxSeconds?: number;
  cleanupIntervalSeconds?: number;
}>;
```

<!-- /api -->
