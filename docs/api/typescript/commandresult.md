---
title: CommandResult · TypeScript API
pageClass: api-reference api-detail
---

# CommandResult {#commandresult}

[TypeScript API](../typescript) · [宿主接口](../typescript#宿主接口) · [Python 的 `CommandResult`](../python/commandresult)

字符串输出是必填项。处理器返回对象时至少提供 `stdout`，没有输出时传空字符串。`stderr` 和 `exitCode` 可以省略。

<!-- api:CommandResult -->

类型 · `import type { CommandResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L41)

## 成员与类型

| [`CommandResult`](#commandresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commandresult-stdout" data-path="stdout" href="#commandresult-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 标准输出文本。命令回调可直接返回字符串，脚本结果保留原始换行。 |
| <a class="api-member" id="commandresult-stderr" data-path="stderr" href="#commandresult-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 标准错误文本。命令回调未提供时使用空字符串。非空也可能正常退出。 |
| <a class="api-member" id="commandresult-exitcode" data-path="exitCode" href="#commandresult-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 可选</small> | 退出状态。0 表示成功，非零值要检查标准错误。命令回调省略时按 0 处理。 |

## 定义与源码注释

```ts
/** Output of a host command. A nonzero exit status indicates a command failure. */
export type CommandResult = {
  stdout: string;
  stderr?: string;
  exitCode?: number;
};
```

<!-- /api -->
