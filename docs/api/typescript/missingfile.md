---
title: MissingFile · TypeScript API
pageClass: api-reference api-detail
---

# MissingFile {#missingfile}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件)

卷提供方用此错误标记文件或目录不存在。会话可据此切换到新建流程。权限不足、网络失败和版本冲突应保留各自的错误。

<!-- api:MissingFile -->

类 · `import { MissingFile } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/volumes.mts#L72)

## 成员与类型

| [`MissingFile`](#missingfile) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="missingfile-name" data-path="name" href="#missingfile-name"><code>name</code></a><br><code class="api-type">string</code><br><small>属性 · 调用约定</small> | 继承自 Error 的异常名称，不应仅靠该字符串判断异常类别。 |
| <a class="api-member" id="missingfile-message" data-path="message" href="#missingfile-message"><code>message</code></a><br><code class="api-type">string</code><br><small>属性 · 调用约定</small> | 异常携带的文件名或路径提示。用 instanceof MissingFile 区分缺失文件与权限等其他错误。 |
| <a class="api-member" id="missingfile-stack" data-path="stack" href="#missingfile-stack"><code>stack</code></a><br><code class="api-type">string</code><br><small>属性 · 可选 · 调用约定</small> | 运行环境提供的调用栈，可用于宿主诊断。 |
| <a class="api-member" id="missingfile-cause" data-path="cause" href="#missingfile-cause"><code>cause</code></a><br><code class="api-type">unknown</code><br><small>属性 · 可选 · 调用约定</small> | 可选的原始错误，由构造时传入的错误选项决定。 |

## 定义与源码注释

```ts
export declare class MissingFile extends Error {}
```

<!-- /api -->
