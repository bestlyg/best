---
title: testing.checkVolumeContract · TypeScript API
pageClass: api-reference api-detail
---

# testing.checkVolumeContract {#checkvolumecontract}

[TypeScript API](../typescript) · [扩展契约测试](../../testing#extension-contracts)

使用专用卷，预先放入唯一文件 `sample.txt`，内容为 `sample`，无换行。默认仅读取。开启写测试会创建并删除 `probe`。

<!-- api:testing.checkVolumeContract -->

函数 · `import { checkVolumeContract } from "best-sandbox/testing"` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/typescript/src/testing.mts#L8)

## 参数与返回值

| [`testing.checkVolumeContract`](#checkvolumecontract) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="checkvolumecontract-volume" data-path="volume" href="#checkvolumecontract-volume"><code>volume</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 供测试的独立卷。根目录仅有 sample.txt，内容是 sample 六个字节。 |
| <a class="api-member" id="checkvolumecontract-writable" data-path="writable" href="#checkvolumecontract-writable"><code>writable</code></a><br><code class="api-type">boolean</code><br><small>参数 · 选项对象内 · 可选 · 默认 `false`</small> | 创建 probe 并发修改后删除，要求支持新建、条件覆盖与删除。默认关闭。 |
| <a class="api-member" id="checkvolumecontract-return" data-path="return" href="#checkvolumecontract-return"><code>返回值</code></a><br><code class="api-type">Promise&lt;void&gt;</code><br><small>返回</small> | 读取、大小、区间及上限校验通过后完成。失败时抛出异常。 |

## 定义与源码注释

```ts
/** Check a disposable volume containing only sample.txt with the six bytes sample. */
export declare function checkVolumeContract(
  volume: Volume,
  {
    writable,
  }?: {
    writable?: boolean;
  },
): Promise<void>;
```

<!-- /api -->
