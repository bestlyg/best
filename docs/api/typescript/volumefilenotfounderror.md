---
title: VolumeFileNotFoundError · TypeScript API
pageClass: api-reference api-detail
---

# VolumeFileNotFoundError {#volumefilenotfounderror}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

卷提供方用此错误标记文件或目录不存在。会话可据此切换到新建流程。权限不足、网络失败和版本冲突应保留各自的错误。

<!-- api:VolumeFileNotFoundError -->

类 · `import { VolumeFileNotFoundError } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/typescript/src/volumes.mts#L94)

## 成员与类型

| [`VolumeFileNotFoundError`](#volumefilenotfounderror) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumefilenotfounderror-name" data-path="name" href="#volumefilenotfounderror-name"><code>name</code></a><br><code class="api-type">string</code><br><small>属性 · 调用约定</small> | 继承自 Error 的异常名称，不应仅靠该字符串判断异常类别。 |
| <a class="api-member" id="volumefilenotfounderror-message" data-path="message" href="#volumefilenotfounderror-message"><code>message</code></a><br><code class="api-type">string</code><br><small>属性 · 调用约定</small> | 异常携带的文件名或路径提示。用 instanceof VolumeFileNotFoundError 区分缺失文件与权限等其他错误。 |
| <a class="api-member" id="volumefilenotfounderror-stack" data-path="stack" href="#volumefilenotfounderror-stack"><code>stack</code></a><br><code class="api-type">string</code><br><small>属性 · 可选 · 调用约定</small> | 运行环境提供的调用栈，可用于宿主诊断。 |
| <a class="api-member" id="volumefilenotfounderror-cause" data-path="cause" href="#volumefilenotfounderror-cause"><code>cause</code></a><br><code class="api-type">unknown</code><br><small>属性 · 可选 · 调用约定</small> | 可选的原始错误，由构造时传入的错误选项决定。 |

## 定义与源码注释

```ts
/** A requested file or directory does not exist in this volume. */
export declare class VolumeFileNotFoundError extends Error {}
```

<!-- /api -->
