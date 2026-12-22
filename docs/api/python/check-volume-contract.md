---
title: testing.check_volume_contract · Python API
pageClass: api-reference api-detail
---

# testing.check_volume_contract {#check-volume-contract}

[Python API](../python) · [扩展契约测试](../../testing#extension-contracts)

使用专用卷，预先放入唯一文件 `sample.txt`，内容为 `sample`，无换行。默认仅读取。开启写测试会创建并删除 `probe`。

<!-- api:testing.check_volume_contract -->

函数 · `from best_sandbox.testing import check_volume_contract` · [源码](https://github.com/bestlyg/best/blob/main/packages/sandbox/python/src/best_sandbox/testing.py#L16)

## 参数与返回值

| [`testing.check_volume_contract`](#check-volume-contract) · 成员与类型 | 作用与约束 |
| --- | --- |
| <a class="api-member" id="check-volume-contract-volume" data-path="volume" href="#check-volume-contract-volume"><code>volume</code></a><br><code class="api-type"><a href="./volume">Volume</a></code><br><small>参数 · 必填</small> | 供测试的独立卷。根目录仅有 sample.txt，内容是 sample 六个字节。 |
| <a class="api-member" id="check-volume-contract-writable" data-path="writable" href="#check-volume-contract-writable"><code>writable</code></a><br><code class="api-type">bool</code><br><small>参数 · 仅限关键字 · 可选 · 默认 `False`</small> | 创建 probe 并发修改后删除，要求支持新建、条件覆盖与删除。默认关闭。 |
| <a class="api-member" id="check-volume-contract-return" data-path="return" href="#check-volume-contract-return"><code>返回值</code></a><br><code class="api-type">None</code><br><small>返回</small> | 读取、大小、区间及上限校验通过后完成。失败时抛出异常。 |

## 定义与源码注释

```python
async def check_volume_contract(volume: Volume, *, writable: bool = False) -> None:
    """Check a disposable volume containing only sample.txt with the six bytes sample."""
    ...
```

<!-- /api -->
