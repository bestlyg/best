---
title: SyncRequest · Python API
pageClass: api-reference api-detail
---

# SyncRequest {#syncrequest}

[Python API](../python) · [执行后端](../python#执行后端) · [TypeScript 的 `SyncRequest`](../typescript/syncrequest)

[同步适配器](../../backend/sync)收到的调用参数。按绝对路径读取文件，环境变量取自本次调用的 scope。

<!-- api:SyncRequest -->

类 · `from best_sandbox import SyncRequest` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/sync.py#L17)

## 成员与类型

| [`SyncRequest`](#syncrequest) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="syncrequest-scope" data-path="scope" href="#syncrequest-scope"><code>scope</code></a><br><code class="api-type"><a href="./sessionscope">SessionScope</a></code><br><small>只读 · 字段 · 必填</small> | 本次会话标识、最终环境变量、权限与资源上限。只交给受信适配器。 |
| <a class="api-member" id="syncrequest-kind" data-path="kind" href="#syncrequest-kind"><code>kind</code></a><br><code class="api-type"><a href="./runtimekind">RuntimeKind</a></code><br><small>只读 · 字段 · 必填</small> | 宿主允许的脚本语言。服务未实现时必须拒绝。 |
| <a class="api-member" id="syncrequest-code" data-path="code" href="#syncrequest-code"><code>code</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 必填</small> | 内联源码。按文件运行时为空字符串。 |
| <a class="api-member" id="syncrequest-entry" data-path="entry" href="#syncrequest-entry"><code>entry</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 必填</small> | 按文件运行时的逻辑绝对路径，在 files 中查找脚本。 |
| <a class="api-member" id="syncrequest-argv" data-path="argv" href="#syncrequest-argv"><code>argv</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 必填</small> | 按原顺序传给脚本的参数，不做 shell 拼接。 |
| <a class="api-member" id="syncrequest-cwd" data-path="cwd" href="#syncrequest-cwd"><code>cwd</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 必填</small> | 指定时用作脚本工作目录的逻辑绝对路径。 |
| <a class="api-member" id="syncrequest-stdin" data-path="stdin" href="#syncrequest-stdin"><code>stdin</code></a><br><code class="api-type">str &#124; None</code><br><small>只读 · 字段 · 必填</small> | 传给脚本的标准输入文本。 |
| <a class="api-member" id="syncrequest-timeout" data-path="timeout" href="#syncrequest-timeout"><code>timeout</code></a><br><code class="api-type">float</code><br><small>只读 · 字段 · 必填</small> | 脚本执行时限，单位为秒。服务负责按时终止进程。 |
| <a class="api-member" id="syncrequest-max-output-bytes" data-path="max_output_bytes" href="#syncrequest-max-output-bytes"><code>max_output_bytes</code></a><br><code class="api-type">int</code><br><small>只读 · 字段 · 必填</small> | 输出字节上限。默认两路共享，配置了独立错误流上限时仅限制标准输出。 |
| <a class="api-member" id="syncrequest-files" data-path="files" href="#syncrequest-files"><code>files</code></a><br><code class="api-type">Mapping&#91;str, bytes &#124; None&#93;</code><br><small>只读 · 字段 · 必填</small> | 本次可见文件的绝对路径到原始字节映射。目录与挂载根为 None 或 null，零字节文件仍是字节数组。 |
| <a class="api-member" id="syncrequest-writable-mounts" data-path="writable_mounts" href="#syncrequest-writable-mounts"><code>writable_mounts</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 必填</small> | 允许写入的挂载根。写入具体路径仍须满足权限和卷能力。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class SyncRequest:
    """One authorized file snapshot and invocation for a trusted execution service."""
    scope: SessionScope
    kind: RuntimeKind
    code: str
    entry: str | None
    argv: tuple[str, ...]
    cwd: str | None
    stdin: str | None
    timeout: float
    max_output_bytes: int
    files: Mapping[str, bytes | None] = field(repr=False)
    writable_mounts: tuple[str, ...]
```

<!-- /api -->
