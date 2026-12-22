---
title: DirectoryVolume · TypeScript API
pageClass: api-reference api-detail
---

# DirectoryVolume {#directoryvolume}

[TypeScript API](../typescript) · [卷与文件](../typescript#卷与文件) · [Python 的 `DirectoryVolume`](../python/directoryvolume)

把已存在的私有宿主目录映射成[目录卷](../../volumes/directory)。拒绝文件系统根目录和不安全的子路径。脚本默认使用同步副本，本地 Linux 或 Docker 可显式选择 [bind](../../volumes/bind) 直接访问整个目录。宿主文件 API 直接访问目录。

<!-- api:DirectoryVolume -->

类 · `import { DirectoryVolume } from "best-sandbox"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/directory.mts#L8)

## 成员与类型

| [`DirectoryVolume`](#directoryvolume) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-mode" data-path="mode" href="#directoryvolume-mode"><code>mode</code></a><br><code class="api-type">"sync" &#124; "bind"</code><br><small>只读 · 属性</small> | 目录投影模式。sync 准备同步副本，bind 将整个宿主目录交给本地 Linux 或 Docker。 |
| <a class="api-member" id="directoryvolume-composable" data-path="composable" href="#directoryvolume-composable"><code>composable</code></a><br><code class="api-type">boolean</code><br><small>只读 · 属性</small> | 是否允许作为组合卷的来源。要求独立挂载的直挂目录返回假。 |

## `constructor`

| [`DirectoryVolume`](#directoryvolume) · `constructor` | 作用与约束 |
| --- | --- |
| <a class="api-member" id="directoryvolume-constructor" data-path="constructor" href="#directoryvolume-constructor"><code>constructor()</code></a><br><code class="api-type"><a href="./directoryvolume">DirectoryVolume</a></code><br><small>构造</small> | 将一个宿主目录映射成卷。默认只读。 |
| <a class="api-member" id="directoryvolume-constructor-root" data-path="constructor.root" href="#directoryvolume-constructor-root"><code>root</code></a><br><code class="api-type">string</code><br><small>参数 · 必填</small> | 已存在的私有宿主目录。不能使用文件系统根目录，卷内路径不能经过符号链接。 |
| <a class="api-member" id="directoryvolume-constructor-opts" data-path="constructor.opts" href="#directoryvolume-constructor-opts"><code>opts</code></a><br><code class="api-type"><a href="./volumeoptions">VolumeOptions</a> &amp; { mode?: "sync" &#124; "bind"; }</code><br><small>参数 · 可选 · 默认 `{}`</small> | capabilities 默认只读，mode 默认 sync。本地 Linux 和 Docker 可显式选择 bind。 |
| <a class="api-member" id="directoryvolume-constructor-opts-mode" data-path="constructor.opts.mode" href="#directoryvolume-constructor-opts-mode"><code>opts.<wbr>mode</code></a><br><code class="api-type">"sync" &#124; "bind"</code><br><small>字段 · 可选</small> | sync 为默认值。bind 直接挂载整个目录，写入立即改变源文件，不能逐文件过滤。 |

## 定义与源码注释

```ts
/** Choose a staged copy or an explicit direct mount for a local directory. */
export declare class DirectoryVolume extends VfsDirectoryVolume {
  readonly mode: "sync" | "bind";
  constructor(
    root: string,
    opts?: VolumeOptions & {
      mode?: "sync" | "bind";
    },
  );
  get composable(): boolean;
}
```

<!-- /api -->
