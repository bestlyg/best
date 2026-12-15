---
title: Command · TypeScript API
pageClass: api-reference api-detail
---

# Command {#command}

[TypeScript API](../typescript) · [宿主接口](../typescript#宿主接口) · [Python 的 `Command`](../python/command)

脚本可以按名称调用[宿主命令](../../plugins/command)。SDK 使用 `node:util.parseArgs` 解析命名选项，由 Zod 4 校验输入和输出。两个模式可包含异步校验和转换。处理器接收 `z.output<InputSchema>` 并返回 `z.input<OutputSchema>` 或其 Promise。宿主调用 `invoke` 时传入转换前的对象。

<!-- api:Command -->

类 · `import { Command } from "best-sandbox"` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/typescript/src/contracts.mts#L74)

## 成员与类型

| [`Command`](#command) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-inputschema" data-path="InputSchema" href="#command-inputschema"><code>InputSchema</code></a><br><code class="api-type">z.ZodType</code><br><small>泛型约束 · 默认 `z.ZodType<any>`</small> | Zod 输入模式类型。处理器参数取其解析后的类型 `z.output<InputSchema>`。 |
| <a class="api-member" id="command-outputschema" data-path="OutputSchema" href="#command-outputschema"><code>OutputSchema</code></a><br><code class="api-type">z.ZodType</code><br><small>泛型约束 · 默认 `z.ZodType`</small> | Zod 输出模式类型。处理器返回值须符合转换前的 `z.input<OutputSchema>`。 |
| <a class="api-member" id="command-name" data-path="name" href="#command-name"><code>name</code></a><br><code class="api-type">string</code><br><small>只读 · 属性</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-positionals" data-path="positionals" href="#command-positionals"><code>positionals</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>只读 · 属性</small> | 按顺序接收位置参数的字段名。最后一项可用字符串数组收集剩余参数，其余项只能用非布尔标量，不可与同名选项重复。 |
| <a class="api-member" id="command-fileinput" data-path="fileInput" href="#command-fileinput"><code>fileInput</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | 表示输入文件的字符串选项名。执行端读取最多 2 MiB 的 UTF-8 文件，用内容填充该模型字段。 |
| <a class="api-member" id="command-fileoutput" data-path="fileOutput" href="#command-fileoutput"><code>fileOutput</code></a><br><code class="api-type">string</code><br><small>只读 · 属性 · 可选</small> | 使用 streams 模式时指定目标路径选项。来宾用 file 字段原子替换文件，最多 8 MiB。 |
| <a class="api-member" id="command-resultmode" data-path="resultMode" href="#command-resultmode"><code>resultMode</code></a><br><code class="api-type">"value" &#124; "streams"</code><br><small>只读 · 属性</small> | value 输出校验后的字符串或 JSON。streams 分别返回标准输出、标准错误、退出码和可选文件正文。 |
| <a class="api-member" id="command-input" data-path="input" href="#command-input"><code>input</code></a><br><code class="api-type">InputSchema</code><br><small>只读 · 属性</small> | 输入模型。顶层对象的字段决定命名选项、布尔开关和可重复的数组选项。解析后执行模型校验。 |
| <a class="api-member" id="command-output" data-path="output" href="#command-output"><code>output</code></a><br><code class="api-type">OutputSchema</code><br><small>只读 · 属性</small> | 输出模型。处理器完成后执行校验和转换。字符串原样输出，其他可序列化的值按单行 JSON 输出。 |
| <a class="api-member" id="command-handler" data-path="handler" href="#command-handler"><code>handler</code></a><br><code class="api-type">(scope: <a href="./sessionscope.html">SessionScope</a>, input: z.output&lt;InputSchema&gt;) =&gt; z.input&lt;OutputSchema&gt; &#124; Promise&lt;z.input&lt;OutputSchema&gt;&gt;</code><br><small>只读 · 属性</small> | 宿主处理器。接收本次调用的作用域和校验后的输入，可同步或异步返回。 |
| <a class="api-member" id="command-handler-scope" data-path="handler.scope" href="#command-handler-scope"><code>handler.<wbr>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 宿主提供的上下文，包含调用身份和本次执行合并后的环境变量。处理器应据此检查访问权。 |
| <a class="api-member" id="command-handler-input" data-path="handler.input" href="#command-handler-input"><code>handler.<wbr>input</code></a><br><code class="api-type">z.output&lt;InputSchema&gt;</code><br><small>参数 · 必填</small> | 输入模型校验和转换后的值。未通过输入校验时不会调用处理器。 |
| <a class="api-member" id="command-handler-return" data-path="handler.return" href="#command-handler-return"><code>handler.<wbr>return</code></a><br><code class="api-type">z.input&lt;OutputSchema&gt; &#124; Promise&lt;z.input&lt;OutputSchema&gt;&gt;</code><br><small>返回</small> | 交给输出模型校验的业务结果。输出校验失败时标准输出为空，退出码为 1。 |

## `constructor`

| [`Command`](#command) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-constructor" data-path="constructor" href="#command-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./command.html">Command</a></code><br><small>构造</small> | 从输入模式生成命令行选项并保存处理器。用 create 或 spawn 注册实例。 |
| <a class="api-member" id="command-constructor-name" data-path="constructor.name" href="#command-constructor-name"><code>name</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 脚本使用的可执行名称。小写字母开头，后续允许小写字母、数字、短横线和下划线，最长 64 字符，不能使用保留名。 |
| <a class="api-member" id="command-constructor-options" data-path="constructor.options" href="#command-constructor-options"><code>options</code></a><br><code class="api-type">object</code><br><small>参数 · 必填</small> | 必填的命令定义，同时提供两个 Zod 模式和一个宿主处理器。 |
| <a class="api-member" id="command-constructor-options-positionals" data-path="constructor.options.positionals" href="#command-constructor-options-positionals"><code>options.<wbr>positionals</code></a><br><code class="api-type">readonly string&#91;&#93;</code><br><small>字段 · 可选</small> | 按顺序接收位置参数的字段名。最后一项可用字符串数组收集剩余参数，其余项只能用非布尔标量，不可与同名选项重复。 |
| <a class="api-member" id="command-constructor-options-fileinput" data-path="constructor.options.fileInput" href="#command-constructor-options-fileinput"><code>options.<wbr>fileInput</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 表示输入文件的字符串选项名。执行端读取最多 2 MiB 的 UTF-8 文件，用内容填充该模型字段。 |
| <a class="api-member" id="command-constructor-options-fileoutput" data-path="constructor.options.fileOutput" href="#command-constructor-options-fileoutput"><code>options.<wbr>fileOutput</code></a><br><code class="api-type">string</code><br><small>字段 · 可选</small> | 使用 streams 模式时指定目标路径选项。来宾用 file 字段原子替换文件，最多 8 MiB。 |
| <a class="api-member" id="command-constructor-options-resultmode" data-path="constructor.options.resultMode" href="#command-constructor-options-resultmode"><code>options.<wbr>resultMode</code></a><br><code class="api-type">"value" &#124; "streams"</code><br><small>字段 · 可选</small> | value 输出校验后的字符串或 JSON。streams 分别返回标准输出、标准错误、退出码和可选文件正文。 |
| <a class="api-member" id="command-constructor-options-input" data-path="constructor.options.input" href="#command-constructor-options-input"><code>options.<wbr>input</code></a><br><code class="api-type">InputSchema</code><br><small>字段 · 必填</small> | 输入模型。顶层对象的字段决定命名选项、布尔开关和可重复的数组选项。解析后执行模型校验。 |
| <a class="api-member" id="command-constructor-options-output" data-path="constructor.options.output" href="#command-constructor-options-output"><code>options.<wbr>output</code></a><br><code class="api-type">OutputSchema</code><br><small>字段 · 必填</small> | 输出模型。处理器完成后执行校验和转换。字符串原样输出，其他可序列化的值按单行 JSON 输出。 |
| <a class="api-member" id="command-constructor-options-handler" data-path="constructor.options.handler" href="#command-constructor-options-handler"><code>options.<wbr>handler</code></a><br><code class="api-type">(scope: <a href="./sessionscope.html">SessionScope</a>, input: z.output&lt;InputSchema&gt;) =&gt; z.input&lt;OutputSchema&gt; &#124; Promise&lt;z.input&lt;OutputSchema&gt;&gt;</code><br><small>字段 · 必填</small> | 宿主处理器。接收本次调用的作用域和校验后的输入，可同步或异步返回。 |
| <a class="api-member" id="command-constructor-options-handler-scope" data-path="constructor.options.handler.scope" href="#command-constructor-options-handler-scope"><code>options.<wbr>handler.<wbr>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 宿主提供的上下文，包含调用身份和本次执行合并后的环境变量。处理器应据此检查访问权。 |
| <a class="api-member" id="command-constructor-options-handler-input" data-path="constructor.options.handler.input" href="#command-constructor-options-handler-input"><code>options.<wbr>handler.<wbr>input</code></a><br><code class="api-type">z.output&lt;InputSchema&gt;</code><br><small>参数 · 必填</small> | 输入模型校验和转换后的值。未通过输入校验时不会调用处理器。 |
| <a class="api-member" id="command-constructor-options-handler-return" data-path="constructor.options.handler.return" href="#command-constructor-options-handler-return"><code>options.<wbr>handler.<wbr>return</code></a><br><code class="api-type">z.input&lt;OutputSchema&gt; &#124; Promise&lt;z.input&lt;OutputSchema&gt;&gt;</code><br><small>返回</small> | 交给输出模型校验的业务结果。输出校验失败时标准输出为空，退出码为 1。 |

## `invoke`

| [`Command`](#command) · `invoke` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="command-invoke" data-path="invoke" href="#command-invoke"><code>invoke()</code></a><br><code class="api-type">Promise&lt;<a href="./commandresult.html">CommandResult</a>&gt;</code><br><small>方法返回</small> | 从宿主直接传入结构化数据，执行输入校验、调用处理器、校验输出，返回命令结果。 |
| <a class="api-member" id="command-invoke-scope" data-path="invoke.scope" href="#command-invoke-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope.html">SessionScope</a></code><br><small>参数 · 必填</small> | 用于本次调用的受信作用域，例如已打开会话的 scope。 |
| <a class="api-member" id="command-invoke-input" data-path="invoke.input" href="#command-invoke-input"><code>input</code></a><br><code class="api-type">z.input&lt;InputSchema&gt;</code><br><small>参数 · 必填</small> | 输入模型接受的结构化数据。直接调用会跳过命令行解析，仍需通过模型校验。 |

## 定义与源码注释

```ts
/** Expose a host callback with Zod input and output schemas. */
export declare class Command<
  InputSchema extends z.ZodType = z.ZodType<any>,
  OutputSchema extends z.ZodType = z.ZodType,
> {
  readonly name: string;
  readonly positionals: readonly string[];
  readonly fileInput?: string;
  readonly fileOutput?: string;
  readonly resultMode: "value" | "streams";
  readonly input: InputSchema;
  readonly output: OutputSchema;
  readonly handler: (
    scope: SessionScope,
    input: z.output<InputSchema>,
  ) => z.input<OutputSchema> | Promise<z.input<OutputSchema>>;
  constructor(
    name: string,
    options: {
      positionals?: readonly string[];
      fileInput?: string;
      fileOutput?: string;
      resultMode?: "value" | "streams";
      input: InputSchema;
      output: OutputSchema;
      handler: (
        scope: SessionScope,
        input: z.output<InputSchema>,
      ) => z.input<OutputSchema> | Promise<z.input<OutputSchema>>;
    },
  );
  /** Validate a structured request, run the handler and emit the checked output. */
  invoke(
    scope: SessionScope,
    input: z.input<InputSchema>,
  ): Promise<CommandResult>;
}
```

<!-- /api -->
