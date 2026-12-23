# MemoryArena 数学和物理联合开发对照

BestMemory hybrid 在同批 30 篇论文的末题上只解出 4 篇，原生长上下文解出 9 篇。双方共同解出 3 篇，BestMemory 独胜 1 篇、独负 6 篇。当前配置不进入独立留出。223 个留出会话保持封存。

| 开发面板 | 论文 / 会话 | 长上下文 SR | BestMemory SR | 长上下文 PS | BestMemory PS | 会话答对数，长上下文 / BestMemory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 数学 | 20 / 172 | 4/20 | 1/20 | 0.24414 | 0.20874 | 44 / 38 |
| 物理 | 10 / 45 | 5/10 | 3/10 | 0.53750 | 0.45361 | 19 / 17 |
| 合计 | 30 / 217 | 9/30 | 4/30 | 0.34193 | 0.29037 | 63 / 55 |

SR 按每篇论文最后一个会话是否成功计算。PS 先求每篇论文的会话正确率，再对论文等权平均。合计行沿用该口径。会话层面 BestMemory 独胜 21 次、独负 29 次。同篇论文各会话相互依赖，不能把 217 个会话看作独立论文样本。物理子集单独不足 100 对。

## 可比范围

14 服务器使用 [冻结协议](omni-protocol.md#数学与物理联合开发评估) 和提交 `c307af13ec8da8f29db78a2e7ae47c5a7992d7cf`。两侧共用模型 `qwen38_27b_junlian_tp4`、官方环境、工具配置和裁判。每篇论文独立起步，按原顺序累积历史。两臂均关闭推理工具的思考模式。

原生长上下文保留最近 120000 token，BestMemory 使用 48000 字符上限和最多 160 个结果。官方记录的平均记忆长度分别为 17536 和 8326 token，平均会话耗时分别为 189.67 和 198.39 秒。[动作复核](memoryarena-math-physics-full-dev-report.md#嵌套工具历史对长度统计的影响)发现嵌套标签会导致少计，两侧实际外层记忆平均分别为 31160 和 9345 token。上下文预算和选材方式同时变化。无法只凭这轮对照把差距归因于排序。下一步可固定预算比较完整轨迹和分离工具详情后的证据组织，保留原生答题与判分方式。

## 合并与恢复

分片 0 有一篇论文的长上下文请求发生 HTTP 错误，首次合并 202/217 对有效。保存分片快照后从原路径恢复。对比恢复前后的协议及逐篇记录，只有这篇论文的长上下文结果改变。复算时在冻结提交的根目录执行以下命令，输出到新目录。首次回执的核对使用下表中的存档。

```bash
B="$HOME/best-memory-eval"
D="$B/data/memoryarena-da1a37c8"
R="$B/receipts/memoryarena-math-physics-direct-dev-v1"
OUT="$(mktemp -d)"
export PYTHONPATH="src:benchmarks:$B/arena-deps"
"$B/omni-venv/bin/python" benchmarks/merge_memoryarena_shards.py \
  --task math --upstream "$B/upstream/MemoryArena" --dataset "$D/formal_reasoning_math/data.jsonl" \
  --physics-dataset "$D/formal_reasoning_phys/data.jsonl" --panel "$B/receipts/memoryarena-math-physics-panels-v1.json" \
  --split dev --receipt "$R-shard0.json" --receipt "$R-shard1.json" --receipt "$R-shard2.json" \
  --output "$OUT/merge.json"
```

以下文件省略前缀 `$R-`。

| 文件 | SHA-256 |
| --- | --- |
| shard0-before-retry.json | `82c38950e79d56f52b84e1bcd4b8ccb66d345ae1f716f9afc45e3b8171eb7317` |
| initial-merge.json | `73ae65ee496aaf4a5e146c9ae35df54b1459f0b2167e70ff6b312bd0924bc167` |
| shard0.json | `bf67a854da11b6edc859165d467361466f8892a3e27c43954fe565ee122fa553` |
| shard1.json | `721d46b1ccaaf7ad02d7a432f2ad38b7b0c88201d6cb93210951dbe9e67a6a00` |
| shard2.json | `fd578bf631faa5f1ebdc595500e621b411fb7c3d00485165d1828930f582c11d` |
| merge.json | `00b9bc152b5f645c8dd207127bb65983fe13a68c8e6eaae2fca8634f8d9b60c1` |
