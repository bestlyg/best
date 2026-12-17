---
title: VolumeMounts · Python API
pageClass: api-reference api-detail
---

# VolumeMounts {#volumemounts}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `VolumeMounts`](../typescript/volumemounts)

使用字典，例如 `{"/input": volume}`。每个键是唯一的顶层路径，每个值是一个 [Volume](./volume)。用 `Sandbox.create` 共享输入，用 `spawn` 追加任务输入或指定工作区。详见[挂载规则与示例](../../volumes/vfs#bindings)。

<!-- api:VolumeMounts -->

类型 · `from best_sandbox import VolumeMounts` · [源码](https://github.com/bestlyg/best-sandbox/blob/main/python/src/best_sandbox/volumes.py#L618)

## 成员与类型

| [`VolumeMounts`](#volumemounts) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumemounts-value" data-path="value" href="#volumemounts-value"><code>VolumeMounts</code></a><br><code class="api-type">Mapping&#91;str, <a href="./volume">Volume</a>&#93;</code><br><small>类型</small> | 键是 /input 这样的单层逻辑绝对路径，值是 Volume 实例。SDK 复制路径绑定，继续使用原卷对象。只能在 spawn 时绑定 /workspace 工作区卷。/tmp 由 Runner 管理，不可挂载。 |

## 定义与源码注释

```python
VolumeMounts: TypeAlias = Mapping[str, Volume]
```

<!-- /api -->
