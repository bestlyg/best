---
title: SandboxPermissions · Python API
pageClass: api-reference api-detail
---

# SandboxPermissions {#sandboxpermissions}

[Python API](../python) · [配置与权限](../python#配置与权限) · [TypeScript 的 `SandboxPermissions`](../typescript/sandboxpermissions)

[权限策略](../../concepts/permissions)按路径段匹配。`denies` 可检查读或写，拒绝读取也禁止写入。`intersect` 返回收紧后的策略。内置后端只接受最终网络策略为 `deny` 的任务。 `parse` 从包含 `filesystem` 和 `network` 的字典解析规则。

<!-- api:SandboxPermissions -->

类 · `from best_sandbox import SandboxPermissions` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/config.py#L37)

## 成员与类型

| [`SandboxPermissions`](#sandboxpermissions) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-deny-read" data-path="deny_read" href="#sandboxpermissions-deny-read"><code>deny_read</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="sandboxpermissions-deny-write" data-path="deny_write" href="#sandboxpermissions-deny-write"><code>deny_write</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="sandboxpermissions-network" data-path="network" href="#sandboxpermissions-network"><code>network</code></a><br><code class="api-type">str</code><br><small>只读 · 字段 · 默认 `'deny'`</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="sandboxpermissions-allowed-domains" data-path="allowed_domains" href="#sandboxpermissions-allowed-domains"><code>allowed_domains</code></a><br><code class="api-type">tuple&#91;str, ...&#93;</code><br><small>只读 · 字段 · 默认 `()`</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

## `intersect`

| [`SandboxPermissions`](#sandboxpermissions) · `intersect` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-intersect" data-path="intersect" href="#sandboxpermissions-intersect"><code>intersect()</code></a><br><code class="api-type"><a href="./sandboxpermissions.html">SandboxPermissions</a></code><br><small>方法返回 · 调用约定</small> | 合并拒绝路径，网络取更严格的模式。两份白名单没有交集时禁止网络。 |
| <a class="api-member" id="sandboxpermissions-intersect-other" data-path="intersect.other" href="#sandboxpermissions-intersect-other"><code>other</code></a><br><code class="api-type"><a href="./sandboxpermissions.html">SandboxPermissions</a> &#124; None</code><br><small>参数 · 必填 · 调用约定</small> | 需要叠加的限制。传 None 保留当前策略。 |

## `denies`

| [`SandboxPermissions`](#sandboxpermissions) · `denies` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-denies" data-path="denies" href="#sandboxpermissions-denies"><code>denies()</code></a><br><code class="api-type">bool</code><br><small>方法返回 · 调用约定</small> | 判断指定路径是否被策略拒绝。返回假时仍需核对挂载和卷能力。 |
| <a class="api-member" id="sandboxpermissions-denies-path" data-path="denies.path" href="#sandboxpermissions-denies-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填 · 调用约定</small> | 要检查的逻辑绝对路径。拒绝父目录也会拒绝其后代。 |
| <a class="api-member" id="sandboxpermissions-denies-write" data-path="denies.write" href="#sandboxpermissions-denies-write"><code>write</code></a><br><code class="api-type">bool</code><br><small>参数 · 可选 · 默认 `False` · 调用约定</small> | 默认按读操作检查。设为真时同时检查读拒绝和写拒绝规则。 |

## `parse`

| [`SandboxPermissions`](#sandboxpermissions) · `parse` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="sandboxpermissions-parse" data-path="parse" href="#sandboxpermissions-parse"><code>parse()</code></a><br><code class="api-type"><a href="./sandboxpermissions.html">SandboxPermissions</a></code><br><small>类方法 · 方法返回 · 调用约定</small> | 从单个权限表解析策略。出现未知键时拒绝加载。 |
| <a class="api-member" id="sandboxpermissions-parse-data" data-path="parse.data" href="#sandboxpermissions-parse-data"><code>data</code></a><br><code class="api-type">dict</code><br><small>参数 · 必填 · 调用约定</small> | 只含 filesystem 与 network 子表的权限配置，可以省略任一子表。 |
| <a class="api-member" id="sandboxpermissions-parse-data-filesystem" data-path="parse.data.filesystem" href="#sandboxpermissions-parse-data-filesystem"><code>data.<wbr>filesystem</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 文件系统限制表，省略时不添加拒绝路径。 |
| <a class="api-member" id="sandboxpermissions-parse-data-filesystem-deny-read" data-path="parse.data.filesystem.deny_read" href="#sandboxpermissions-parse-data-filesystem-deny-read"><code>data.<wbr>filesystem.<wbr>deny_read</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 禁止读取的逻辑路径及其子树，同时禁止写入。按路径段匹配，默认空列表。 |
| <a class="api-member" id="sandboxpermissions-parse-data-filesystem-deny-write" data-path="parse.data.filesystem.deny_write" href="#sandboxpermissions-parse-data-filesystem-deny-write"><code>data.<wbr>filesystem.<wbr>deny_write</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 额外禁止修改的逻辑路径及其子树，仍可读取未被读规则拒绝的内容。默认空列表。 |
| <a class="api-member" id="sandboxpermissions-parse-data-network" data-path="parse.data.network" href="#sandboxpermissions-parse-data-network"><code>data.<wbr>network</code></a><br><code class="api-type">dict</code><br><small>字段 · 可选 · 调用约定</small> | 网络策略表，缺失时使用 deny。 |
| <a class="api-member" id="sandboxpermissions-parse-data-network-mode" data-path="parse.data.network.mode" href="#sandboxpermissions-parse-data-network-mode"><code>data.<wbr>network.<wbr>mode</code></a><br><code class="api-type">str</code><br><small>字段 · 可选 · 调用约定</small> | 默认 deny 禁止网络。allow 表示允许，allowlist 仅允许列出的域名。内置后端只接受 deny。 |
| <a class="api-member" id="sandboxpermissions-parse-data-network-allowed-domains" data-path="parse.data.network.allowed_domains" href="#sandboxpermissions-parse-data-network-allowed-domains"><code>data.<wbr>network.<wbr>allowed_domains</code></a><br><code class="api-type">list&#91;str&#93;</code><br><small>字段 · 可选 · 调用约定</small> | 仅 allowlist 模式可填，且必须非空。权限合并时按完整域名求交，空交集回退为 deny。 |

## 定义与源码注释

```python
@dataclass(frozen=True)
class SandboxPermissions:
    """Deny paths by path segment. A denied read also prevents changes at that path."""
    deny_read: tuple[str, ...] = ()
    deny_write: tuple[str, ...] = ()
    network: str = 'deny'
    allowed_domains: tuple[str, ...] = ()

    def intersect(self, other): ...

    def denies(self, path, write=False): ...

    @classmethod
    def parse(cls, data): ...
```

<!-- /api -->
