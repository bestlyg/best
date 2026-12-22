---
title: CommandResult · TypeScript API
pageClass: api-reference api-detail
---

# CommandResult {#commandresult}

[TypeScript API](../typescript) · [宿主接口](../typescript#宿主接口) · [Python 的 `CommandResult`](../python/commandresult)

[Command.invoke](./command#command-invoke) 返回的命令执行结果。SDK 将校验通过的数据写入 `stdout`。失败时 `stdout` 为空，`stderr` 包含固定提示，`exitCode` 区分输入错误（2）与处理器或输出错误（1）。详见[处理结果和错误](../../plugins/command#处理结果和错误)。

<!-- api:CommandResult -->

类型 · `import type { CommandResult } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/contracts.mts#L24)

## 成员与类型

| [`CommandResult`](#commandresult) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="commandresult-stdout" data-path="stdout" href="#commandresult-stdout"><code>stdout</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 标准输出文本。命令成功时包含校验后的结果，脚本输出保留原始换行。 |
| <a class="api-member" id="commandresult-stderr" data-path="stderr" href="#commandresult-stderr"><code>stderr</code></a><br><code class="api-type">string</code><br><small>字段 · 必填</small> | 标准错误文本。命令失败时 SDK 仅给出固定提示，避免泄露宿主异常或校验详情。 |
| <a class="api-member" id="commandresult-exitcode" data-path="exitCode" href="#commandresult-exitcode"><code>exitCode</code></a><br><code class="api-type">number</code><br><small>字段 · 必填</small> | 退出状态。0 表示成功。宿主命令输入错误为 2，处理器或输出错误为 1。脚本也可自行指定退出码。 |
| <a class="api-member" id="commandresult-file" data-path="file" href="#commandresult-file"><code>file</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 可选 UTF-8 文件正文，最多 8 MiB。执行端仅在成功时写入指定文件。 |

## 定义与源码注释

```ts
/** Output of a host command. A nonzero exit status indicates a command failure. */
export type CommandResult = {
  stdout: string;
  stderr: string;
  exitCode: number;
  file?: string;
};
```

<!-- /api -->
