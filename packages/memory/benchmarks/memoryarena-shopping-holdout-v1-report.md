# MemoryArena 模拟购物类别隔离留出 v1

完整留出为 60 组、360 个配对购买步骤，全部有效。每组六步共享历史，只有 60 个独立组。不能把组级成功率当作已验证 100 组。开发轮的 90 组使用其他类别，未合并到留出指标。

| 方案 | 六步全成功 | 成功步骤 | PS 全部 | PS 首步 | PS 第 2 至 6 步 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 官方 long_context | 1/60 | 127/360 | 0.36741 | 0.56667 | 0.32756 |
| BestMemory 混合召回 | 0/60 | 124/360 | 0.36657 | 0.39306 | 0.36128 |

BestMemory 组内平均过程分高 29 组、低 25 组、持平 6 组，配对差 −0.00083。对 60 组有放回重采样 10000 次，95% 区间为 [−0.06185, 0.06111]。使用 Python Random(20261212)，每次 choices 取 60 组并计算均值，排序后取索引 250 和 9750。没有稳定领先证据。

跳过固定示例后，60 组首次输入均相同，首次动作仅 6 组相同。此时记忆仍为空，随后双方分别消费各自轨迹。不能将后五步的差异单独归因于记忆。使用完整原生评分，不挑选动作一致组。

## 冻结与复核

14 服务器沿用[开发轮](memoryarena-shopping-dev-v1-report.md)冻结版本 `adcd83dffabf81026d9b216e614f7daf0674d993`，MemoryArena `6cd9de14b71915e39ac742a20dc33785e14b6aab`，模型 qwen38_27b_junlian_tp4。[原生运行命令](omni-protocol.md#memoryarena-模拟购物冻结面板)使用 `--split holdout` 并指定下方开发回执，去掉冒烟开关。复核程序验证了两轮协议一致、类别隔离、840 份日志及 720 个步骤奖励。没有重试。重新计分使用保存的属性划分，未独立重问语言裁判。

```bash
B="$HOME/best-memory-eval"
cd "$B/checkouts/evolution-c38d4dc731"
R="$B/receipts/memoryarena-shopping-holdout-v1"
PYTHONPATH="src:benchmarks:$B/arena-deps" "$B/omni-venv/bin/python" benchmarks/audit_memoryarena_shopping.py --upstream "$B/upstream/MemoryArena" --panel "$B/receipts/memoryarena-shopping-panels-v1/panel.json" --assets "$B/assets/memoryarena-shopping-46120a5c" --receipt "$R.json" --development-receipt "$B/receipts/memoryarena-shopping-dev-v1-retry.json" --output "$R-opening-audit-new.json"
```

| receipts 下的文件 | SHA-256 |
| --- | --- |
| memoryarena-shopping-dev-v1-retry.json | `42ff1b1401699952abdd3e4d3ff4b4d16082f40570c5d6e945ff724fad69156f` |
| memoryarena-shopping-holdout-v1.json | `1da6733176e7a9f3b52fff997a74991891b967f0dabbd8f26c5c6d38c5bd37fc` |
| memoryarena-shopping-holdout-v1-opening-audit.json | `fd5869114cca9f5060c18c3a8fde0747a988343be77b7cd949a6a0e7d62f9918` |
