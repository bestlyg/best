---
title: DirectoryVolume · Python API
pageClass: api-reference api-detail
---

# DirectoryVolume {#directoryvolume}

[Python API](../python) · [卷与文件](../python#卷与文件) · [TypeScript 的 `DirectoryVolume`](../typescript/directoryvolume)

把已存在的私有宿主目录映射成[目录卷](../../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本默认使用同步副本，本地 Linux 或 Docker 可显式选择 [bind](../../volumes/bind) 直接访问整个目录。宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `from best_sandbox import DirectoryVolume` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/volumes.py#L24)

## 成员与类型

| [`DirectoryVolume`](#directoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-mode" data-path="mode" href="#directoryvolume-mode"><code>mode</code></a><br><code class="api-type">Literal&#91;"sync", "bind"&#93;</code><br><small>属性 · 调用约定</small> | 目录投影模式。sync 准备同步副本，bind 将整个宿主目录交给本地 Linux 或 Docker。 |
| <a class="api-member" id="directoryvolume-composable" data-path="composable" href="#directoryvolume-composable"><code>composable</code></a><br><code class="api-type">bool</code><br><small>只读 · 属性 · 调用约定</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |

## `__init__`

| [`DirectoryVolume`](#directoryvolume) · `__init__` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-init" data-path="__init__" href="#directoryvolume-init"><code>&#95;&#95;init&#95;&#95;()</code></a><br><code class="api-type"><a href="./directoryvolume">DirectoryVolume</a></code><br><small>构造</small> | 将一个宿主目录映射成卷。默认只读。 |
| <a class="api-member" id="directoryvolume-init-root" data-path="__init__.root" href="#directoryvolume-init-root"><code>root</code></a><br><code class="api-type">str &#124; Path</code><br><small>参数 · 必填</small> | 已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。 |
| <a class="api-member" id="directoryvolume-init-capabilities" data-path="__init__.capabilities" href="#directoryvolume-init-capabilities"><code>capabilities</code></a><br><code class="api-type"><a href="./volumecapabilities">VolumeCapabilities</a></code><br><small>参数 · 仅限关键字 · 可选 · 默认 `VolumeCapabilities()`</small> | 卷声明的读写能力，默认只读和列目录。最终授权还要结合会话策略。 |
| <a class="api-member" id="directoryvolume-init-mode" data-path="__init__.mode" href="#directoryvolume-init-mode"><code>mode</code></a><br><code class="api-type">Literal&#91;'sync', 'bind'&#93;</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `'sync'`</small> | sync 为默认值。bind 直接挂载整个目录，写入立即改变源文件，不能逐文件过滤。 |

## 定义与源码注释

```python
class DirectoryVolume(VfsDirectoryVolume):
    """Choose a staged copy or an explicit direct mount for a local directory."""
    def __init__(
        self,
        root: str | Path,
        *,
        capabilities: VolumeCapabilities = VolumeCapabilities(),
        mode: Literal["sync", "bind"] = "sync",
    ): ...

    @property
    def composable(self): ...
```

<!-- /api -->
