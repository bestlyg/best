---
title: TomlTable · TypeScript API
pageClass: api-reference api-detail
---

# TomlTable {#tomltable}

[TypeScript API](../typescript) · [签名依赖](../typescript#签名依赖)

SandboxConfig 使用的配置字典。构造器接收 sandbox 内部字段，TOML 文件使用 sandbox 根表。具体可用键由 TOML Schema 和运行时共同约束。

<!-- api:TomlTable -->

签名依赖，非公开导出 · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/config.mts#L28)

## 成员与类型

| [`TomlTable`](#tomltable) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="tomltable-value" data-path="value" href="#tomltable-value"><code>TomlTable</code></a><br><code class="api-type">Record&lt;string, any&gt;</code><br><small>类型</small> | 受信的 TOML 表或其子表。解析阶段会拒绝未知字段，后端配置还需通过对应构造器校验。 |

## 定义与源码注释

```ts
type TomlTable = Record<string, any>;
```

<!-- /api -->
