---
title: volumes.validate_volume_path · Python API
pageClass: api-reference api-detail
---

# volumes.validate_volume_path {#volumes-validate-volume-path}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `validateVolumePath`](../typescript/validatevolumepath)

检查非空的相对 POSIX 路径。拒绝空路径段、`.`、`..`、反斜线和控制字符。合法时原样返回，失败抛出 `ValueError`。

<!-- api:volumes.validate_volume_path -->

函数 · `from best_sandbox.volumes import validate_volume_path` · [源码](https://github.com/bestlyg/best/blob/main/packages/vfs/python/src/best_vfs/volumes.py#L29)

## 参数与返回值

| [`volumes.validate_volume_path`](#volumes-validate-volume-path) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="volumes-validate-volume-path-path" data-path="path" href="#volumes-validate-volume-path-path"><code>path</code></a><br><code class="api-type">str</code><br><small>参数 · 必填</small> | 要检查的相对 POSIX 路径。拒绝绝对路径、空路径段、点段、反斜线和控制字符。 |
| <a class="api-member" id="volumes-validate-volume-path-return" data-path="return" href="#volumes-validate-volume-path-return"><code>返回值</code></a><br><code class="api-type">str</code><br><small>返回</small> | 合法路径按原样返回。校验失败时抛出异常。 |

## 定义与源码注释

```python
def validate_volume_path(path: str) -> str:
    """Validate a nonempty, relative POSIX path within a volume."""
    ...
```

<!-- /api -->
