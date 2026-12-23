# 单次来源更新需要读多少正文

2026 年 12 月 15 日在 14 服务器用同一解释器、SQLite 内存库与合成输入对比 `e537a81` 和 `446bc9c`。**单次修订窗口时，无关来源的正文读取从 1,196 条降到 0。** 两个版本生成的经历版本、来源及正文一致。仅涉及可选的 [window.processor](../docs/guides/formation.md#顺序事件窗口)，不改变推荐版的形成和召回策略。

## 测量范围

一个空间内有 300 个会话，初始每个会话 4 条消息，每条 4,096 字符。初始化完成后，连续修改第一条来源，预热 5 次，再测 100 次。计时只包括 `run_processor` 的消费、成窗和原子发布，不含来源写入、读取校验或建索引。计数在额外一次相同修订中单独测量，避免跟踪本身影响计时。正文读取按语义存储的 `source(ref)` 调用计数，包含对必需成员的重复版本和派生检查。无关正文按不同来源引用计数。

| 执行次序 | 版本 | 读取正文的调用数 | 无关来源数 | p50 毫秒 | p95 毫秒 |
| --- | --- | ---: | ---: | ---: | ---: |
| 第一轮先运行 | e537a81 | 1,215 | 1,196 | 32.175 | 43.987 |
| 第一轮后运行 | 446bc9c | 13 | 0 | 20.712 | 32.861 |
| 第二轮先运行 | 446bc9c | 13 | 0 | 19.115 | 29.109 |
| 第二轮后运行 | e537a81 | 1,215 | 1,196 | 30.357 | 46.599 |

每轮 105 次形成结果的共同 SHA-256 为 `5f0dc3bf447f00ef8b235b86bfee330320f0d9e13798055c6818bfa46e3a33a4`。另外核验跨会话移动时的两个窗口、旧版本失效、撤回后成员不足时的整窗撤回和消费幂等性。改动减少了无关正文读取，但仍枚举空间引用、批量查询相关连接的定位。这里没有测量多租户并发、外部来源网络请求或模型答题，不能把合成更新数作为任务题数。

## 在 14 复现

使用两个版本的独立干净检出。在各自根目录、同一宿主环境运行下方代码。第二轮交换版本顺序。原始数据在进程内构造。

```bash
export PYTHONPATH=src:benchmarks PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
"$HOME/best-memory-eval/venv/bin/python" - <<'PY'
import asyncio, json, statistics, time
from dataclasses import asdict, replace
from hashlib import sha256
from best_memory import AccessContext, BestMemory, MemoryRef, Source, SourceRef, SpaceRef, WaitFor

async def run():
    config = {"bindings": {"windows": {"plugin_id": "window.processor", "options": {"size": 4}}},
              "processors": ["windows"]}
    space = SpaceRef("demo", "A")
    access = AccessContext("demo", "host", {space}, {space})
    rows = [Source(SourceRef(space, "inline", str(i), "1"), {"session": i // 4, "ordinal": i % 4},
                   "host", None, "x" * 4096) for i in range(1200)]
    async with BestMemory(config, environ={}) as app:
        e = app.engine
        await e.observe(access, space, rows, wait_for=WaitFor.ACCEPTED)
        await e.run_processor(access, space, "windows")
        saved = e.store.source
        unrelated = set()
        lookup = []
        elapsed = []
        state = []
        async def counted(ref):
            if int(ref.source_id) >= 4:
                unrelated.add(ref)
            lookup.append(ref)
            return await saved(ref)
        for i in range(105):
            src = replace(rows[0], ref=replace(rows[0].ref, source_version=str(i+2)), text=str(i)+"x"*4096)
            await e.observe(access, space, [src], wait_for=WaitFor.ACCEPTED)
            t = time.perf_counter()
            receipt, = await e.run_processor(access, space, "windows")
            elapsed.append((time.perf_counter()-t)*1000)
            record = await e.store.record(receipt.ref)
            assert record.ref.version == i+2 and set(record.sources)=={src.ref,*(r.ref for r in rows[1:4])}
            state.append([asdict(record.ref), [asdict(ref) for ref in record.sources], record.content])
        e.store.source = counted
        src = replace(src, ref=replace(src.ref, source_version="107"), text="final")
        await e.observe(access, space, [src], wait_for=WaitFor.ACCEPTED)
        receipt, = await e.run_processor(access, space, "windows")
        e.store.source = saved
        old = receipt.ref
        # 跨会话移动后旧窗口去掉该来源，新窗口用当前版本。撤回后新窗口只保留另一项，应整体撤回。
        other = replace(rows[1], ref=replace(rows[1].ref, source_id="extra"), locator={"session":"new","ordinal":1})
        moved = replace(src, ref=replace(src.ref, source_version="108"), locator={"session":"new","ordinal":0})
        await e.observe(access, space, [other, moved], wait_for=WaitFor.ACCEPTED)
        updates = [await e.store.record(r.ref) for r in await e.run_processor(access, space, "windows")]
        assert len(updates)==2 and all(isinstance(r.ref, MemoryRef) for r in updates)
        assert {frozenset(r.sources) for r in updates}=={frozenset((other.ref,moved.ref)),frozenset(r.ref for r in rows[1:4])}
        assert not await e.read_evidence(access, old)
        withdrawn = replace(moved, ref=replace(moved.ref, source_version="109"), text=None, withdrawn=True)
        await e.observe(access, space, [withdrawn], wait_for=WaitFor.ACCEPTED)
        removed, = await e.run_processor(access, space, "windows")
        assert (await e.store.record(removed.ref)).withdrawn
        assert not await e.run_processor(access, space, "windows")
        print(json.dumps(dict(n=100, reads=len(lookup), unrelated=len(unrelated),
            records=sha256(json.dumps(state, sort_keys=True).encode()).hexdigest(),
            p50=statistics.median(elapsed[5:]),p95=sorted(elapsed[5:])[94])))
asyncio.run(run())
PY
```

## 真实开发历史逐会话回放

14 上取冻结开发池对应的完整对话历史，每份历史从空的 `BestMemory` 开始。按原顺序逐会话观察来源，再显式运行一次 `windows`。每个会话按宿主提供的原始位置 `ordinal // 4` 分桶，至少两条消息形成一条经历。对两个检出独立检查每条经历的版本、来源顺序、时间和说话人拼接的原文、缺失和多余的窗口。无新变更时再次消费没有产生修订。两版输出摘要一致。

| 面板 | 完整历史 | 会话批次 | 来源 | 经历 | 正文调用次数，旧 → 新 | 其中其他会话，旧 → 新 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| LoCoMo | 8 | 221 | 4,850 | 1,272 | 89,047 → 14,336 | 65,011 → 0 |
| LongMemEval-S | 120 | 5,679 | 59,084 | 16,278 | 1,665,082 → 172,188 | 1,374,594 → 0 |

| 面板 | 形成总秒数 | 每批 p50 毫秒 | 每批 p95 毫秒 | 整段脚本墙钟秒 |
| --- | --- | --- | --- | --- |
| LoCoMo | 3.851 → 3.133 | 15.606 → 12.890 | 33.036 → 23.957 | 8.841 → 7.913 |
| LongMemEval-S | 71.985 → 63.035 | 11.917 → 10.360 | 23.395 → 19.322 | 136.462 → 128.166 |

正文调用分别减少 83.90% 和 89.66%，形成总耗时分别减少 18.65% 和 12.43%。这轮按调用次数计数，同一正文可能反复读取。计时包含计数器开销，不含来源写入、回读核验。仍有空间引用枚举、定位查询、原子发布等成本，不能按读取次数的降幅推算服务提速。共 17,550 条经历，模型调用 0 次，未新增任何答题或判分。

### 复现与回执

在 14 用 `e1cbf86` 的[同一个驱动](replay_window_formation.py)分别加载两个原始检出的 SDK 和数据适配器。下列目录均为独立干净检出。输出使用新目录，比较时核对输入、输出指纹和计数，计时会变化。

```bash
set -eu
B="$HOME/best-memory-eval"
A="$B/checkouts/evolution-e1cbf86b50/benchmarks/replay_window_formation.py"
export PYTHONPATH="src:benchmarks:$B/memoryagentbench-deps:$B/arena-deps"
export PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
for panel in locomo longmemeval-s; do
  D=$(mktemp -d "$B/receipts/formation-$panel-XXXXXXXX")
  for h in e537a819e4a99c83cda66b5e47ce7b998dc97315 446bc9ca621c83c401bdd313fad14c615f8aac9a; do
    cd "$B/checkouts/evolution-${h:0:10}"
    test "$(git rev-parse HEAD)" = "$h"
    test -z "$(git status --porcelain)"
    time nice -n 14 "$B/venv/bin/python" -P "$A" "$panel" --output "$D/$h.json"
  done
done
```

驱动 SHA-256 为 `e9513baac588aa06735d6cc984b3ff09e2c91593019d0c89f24cb3999d66e9a5`，窗口配置为 `9e5157eb0c57e8df84eaec32ae1d623d63eb6898485065b8a05be2fb03b0f50d`。回执另绑定数据集和冻结池。下表为 `$B/receipts` 中的目录与 SHA-256，文件名为对应完整提交号加 `.json`。

| 目录 | 两版共同经历摘要 | 旧版原件 | 新版原件 |
| --- | --- | --- | --- |
| `formation-locomo-sU0kreQ3` | `980380d3935a32575345818da37f8179d7a43f05fbb470a235989ff89da66a06` | `0e9b687b694e3ab4e90328e259cd7c19435a4d32e59ad7fdec85e0e4a7be624d` | `308e7611d0b1109ad56f0e965a34069881146a371c11680c2a4eaf93f7448d37` |
| `formation-longmemeval-s-dRKVIzGs` | `8801222a445a438ccfa149f1be300da12d1e32d36fdb7fa64d8f3c7aef1f2d8b` | `047dfda8f5a8f5d1b39c96d983ee924040a1944dfe392e0d295d2f50a4050375` | `b9d855e0a0a581a94bda546b6b6f19d63a021d6d8e0c3d121b321cc2958ff609` |
