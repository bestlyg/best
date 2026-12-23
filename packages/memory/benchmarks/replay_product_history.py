"""用冻结版本重建在线产品记忆并核对首轮注入指纹。无模型请求，不执行回执里的工具。"""

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from agentmemorybench_adapter import AgentMemoryBenchMemory
from benchmark_online import messages_digest, read_checkpoint
from best_memory import RecallTrace
from product_baseline import PRODUCT, MODEL, evaluation, fingerprint


def tool_links(records):
    """同一任务内按原始调用 ID 连接动作和观察。原本没有返回的调用保留为空，不能算检索遗漏。"""
    calls, results = {}, {}
    for record in records:
        message = json.loads(record.text)
        for call in message.get("tool_calls", ()):
            key = call["id"]
            if not key or key in calls:
                raise ValueError("Ambiguous tool call in trajectory")
            calls[key] = record.ref
        if message["role"] == "tool":
            key = message["tool_call_id"]
            if key not in calls or key in results:
                raise ValueError("Tool result lacks a unique preceding call")
            results[key] = record.ref
    return [(ref, results.get(key)) for key, ref in calls.items()]


def budget_rejections(charges, hits, ranked, budget, limit):
    """按原装配首次计费的顺序重算选择。只有耗尽条数时才允许未遍历完排序结果。"""
    selected = set()
    rejected = set()
    for ref, (index, cost) in charges.items():
        if index != len(selected) or index >= limit:
            raise ValueError("Unexpected online budget traversal")
        if cost > budget:
            rejected.add(ref)
        else:
            budget -= cost
            selected.add(ref)
    if (selected != {hit.ref for hit in hits} or len(charges) > ranked
            or (len(charges) < ranked and len(selected) != limit)):
        raise ValueError("Online budget trace differs from SDK delivery")
    return rejected, len(charges) < ranked


def tool_delivery(links, delivered, rejected, stopped):
    """以一次工具调用为单位统计。仅用完整消息判断配对，允许一条助手消息发出多个调用。"""
    counts = dict(tool_pairs=0, reversed_pairs=0, call_only=0, result_only=0, no_native_result=0)
    omissions = Counter()
    for call, result in links:
        if call in delivered:
            if result is None:
                counts["no_native_result"] += 1
            elif result not in delivered:
                counts["call_only"] += 1
                omissions["call_only", result in rejected] += 1
            else:
                counts["tool_pairs"] += 1
                counts["reversed_pairs"] += delivered[call] > delivered[result]
        elif result in delivered:
            counts["result_only"] += 1
            omissions["result_only", call in rejected] += 1
    for kind in ("call_only", "result_only"):
        counts[kind + "_over_budget"] = omissions[kind, True]
        # 条数已满时，未计费的消息可能排在截断点后，也可能根本没入围。
        counts[kind + "_unresolved_at_limit"] = omissions[kind, False] if stopped else 0
        counts[kind + "_before_budget"] = 0 if stopped else omissions[kind, False]
    return dict(counts, with_pair=int(bool(counts["tool_pairs"])),
                with_reversed_pair=int(bool(counts["reversed_pairs"])),
                with_unpaired_result=int(bool(counts["result_only"])))


def trace_delivery(session, observations, selections=None):
    """只记录原装配已经观察和召回的证据。按来源版本连接实际交付与先前轨迹，不做第二次检索。"""
    sources = {}
    members = defaultdict(set)
    links = {}

    async def observe(access, space, records):
        result = await session.observe(access, space, records)
        for record in records:
            group = record.ref.space, record.ref.connection_id, record.locator["session"]
            sources[record.ref] = (group, record.locator["ordinal"], record.text)
            members[group].add(record.ref)
        if observations is not None:
            # 每次写入恰好一条完整轨迹。重复观察同一来源版本不能重复计算工具对。
            links[sources[records[0].ref][0]] = tool_links(records)
        return result

    async def recall(access, query, budget, *, limit, overhead):
        charges = {}
        trace = RecallTrace()

        def measure(item, index):
            extra = overhead(item, index)
            # 复序和核心最终交付还会重新计费。只保留预算组装器的首次访问。
            charges.setdefault(item.ref, (index, len(item.text) + extra))
            return extra

        hits = await session.recall(access, query, budget, limit=limit,
                                    overhead=measure if observations is not None else overhead, trace=trace)
        positions = defaultdict(list)
        excerpts = 0
        for hit in hits:
            group, index, original = sources[hit.ref]
            positions[group].append(index)
            if hit.text != original:
                excerpts += 1
        if len({hit.ref for hit in hits}) != len(hits):
            raise ValueError("Repeated source in online delivery")
        if selections is not None:
            from product_baseline import selection_digest

            selections.append((selection_digest(hits), [sources[hit.ref][:2] for hit in hits]))
        if observations is None:
            return hits
        if excerpts:
            raise ValueError("Whole-message budget attribution requires complete online sources")
        complete = sum(len(seq) == len(members[g]) for g, seq in positions.items())
        delivered = {hit.ref: i for i, hit in enumerate(hits)}
        rejected, stopped = budget_rejections(charges, hits, dict(trace.stages)["ranked"], budget, limit)
        observations.append(dict(
            **tool_delivery((edge for group in positions for edge in links[group]), delivered, rejected, stopped),
            stopped_at_limit=int(stopped),
            requests=1, nonempty=int(bool(hits)), messages=len(hits), excerpts=excerpts,
            repeated_text=len(hits) - len({hit.text for hit in hits}),
            trajectories=len(positions), complete_trajectories=complete,
            with_complete=int(complete > 0), comparable=int(any(len(seq) > 1 for seq in positions.values())),
            inverted=int(any(seq != sorted(seq) for seq in positions.values())),
        ))
        return hits

    return replace(session, observe=observe, recall=recall)


def verify_order(before, after, injection_changed):
    """在线轨迹有唯一的逐消息序号。核对每条轨迹原有槽位、选材和恢复后的次序。"""
    selection, original = before
    current, ordered = after
    if selection != current:
        raise ValueError("Online selection changed on identical history")
    positions = defaultdict(list)
    for (group, index), (other, updated) in zip(original, ordered, strict=True):
        if group != other:
            raise ValueError("Online ordering moved evidence between trajectories")
        positions[group].append((index, updated))
    for pairs in positions.values():
        indices, restored = zip(*pairs)
        if sorted(set(indices)) != list(restored):
            raise ValueError("Online ordering did not restore the original trajectory")
    if original == ordered and injection_changed:
        raise ValueError("Online rendering changed without a change in order")
    return original != ordered


def replay(key, raw, embedding, *, games=None, native=None, partial=False, delivery=False):
    """按官方顺序读取原始轨迹，核对注入后才允许将本题可见交互写入下一题。"""
    suite = json.loads(Path(__file__).with_name("product-v1.json").read_bytes())
    spec = suite["panels"][key]
    doc = json.loads(raw) if key == "os" else read_checkpoint(raw)
    protocol, rows = doc["protocol"], doc["rows"]
    if (fingerprint(protocol) != spec["protocol_sha256"] or protocol["evaluation"] != evaluation(
            PRODUCT, MODEL, embedding, protocol["budget"], protocol["limit"])):
        raise ValueError("Unexpected online product protocol")
    tasks = protocol["panel"] if key == "os" else [r["index"] for r in protocol["panel"]]
    if not rows or [r["index"] for r in rows] != tasks[:len(rows)]:
        raise ValueError("Unexpected online task order")
    if not partial and (doc.get("pending") or len(rows) != spec["expected"]):
        raise ValueError("Incomplete online task panel")

    digest = sha256(raw).hexdigest()
    if key == "alfworld":
        if sha256(games.read_bytes()).hexdigest() != protocol["official_sha"]["train_valid.json"]:
            raise ValueError("ALFWorld training asset differs")
        scenes = [Path(game).parts[2].rsplit("-", 1)[1]
                  for group in json.loads(games.read_bytes()).values() for game in group]
        groups = [scenes[r["index"]] for r in rows]
        if not partial:
            audit = json.loads(native.read_bytes())
            if audit["receipt_sha256"] != digest or audit["valid"] != len(rows):
                raise ValueError("ALFWorld native replay differs")
    else:
        # Shell 开发轮共享同一在线状态，保守地视作单序列，不能把 150 题当独立环境。
        groups = [r["case"] for r in rows]
    result = verify_injections(key, protocol, rows, embedding, delivery=delivery)
    if not partial and result["valid"] < 100:
        raise ValueError("Insufficient online pairs")
    return {**result, "receipt_sha256": digest, "partial": partial, "groups": groups,
            "native_audit_sha256": sha256(native.read_bytes()).hexdigest() if native else None,
            "auditor_sha256": sha256(Path(__file__).read_bytes()).hexdigest()}


def verify_injections(key, protocol, rows, embedding, *, delivery, session_order=False, pairs=False, evidence_plugin=None):
    """重建空状态到最后一个任务的首轮注入，不执行历史里的工具或向 SDK 传递判分。"""
    config = dict(profile=PRODUCT, embedding_dir=embedding, budget=protocol["budget"], limit=protocol["limit"])
    task = protocol["bench"]
    valid = 0
    statuses = Counter()
    observations = [] if delivery else None
    original, ordered = [], []
    audit = dict(verified=0, order_changed=0, injection_changed=0)
    reused = protocol.get("screening", {}).get("reused", 0)
    with ExitStack() as stack:
        memory = AgentMemoryBenchMemory(dict(config, session_order=session_order, pairs=pairs,
                                             evidence_plugin=evidence_plugin))
        stack.callback(memory.close)
        if delivery or session_order:
            memory.memory = trace_delivery(memory.memory, observations, ordered if session_order else None)
        if session_order:
            reference = AgentMemoryBenchMemory(config)
            stack.callback(reference.close)
            reference.memory = trace_delivery(reference.memory, None, original)
        for i, row in enumerate(rows):
            arms = row["arms"]
            if set(arms) != {"best_memory", "skill_nudge"} or row["formation_outputs"]:
                raise ValueError("Unexpected online arms or formation calls")
            if key == "os":
                # 复用时先记录已保存的对照，只派发候选。双臂在线时按原生顺序交替。
                order = ["skill_nudge", "best_memory"]
                if not reused and i % 2:
                    order.reverse()
                if list(arms) != order:
                    raise ValueError("Shell arm order differs")
            for name, arm in arms.items():
                history = row["traces"][name] if key == "os" else arm["history"]
                if not history or not arm["initial_messages_sha"]:
                    raise ValueError("Missing task history")
                if key == "os" and arm["steps"] != sum(m["role"] == "assistant" for m in history):
                    raise ValueError("Shell action count differs")
                statuses[arm["status"]] += 1
            valid += all(type(arm["correct"]) is bool for arm in arms.values())
            best = arms["best_memory"]
            history = row["traces"]["best_memory"] if key == "os" else best["history"]
            end = next((i for i, m in enumerate(history) if m["role"] == "assistant"), len(history))
            if messages_digest(memory.use_memory(task, history[:end])) != best["initial_messages_sha"]:
                raise ValueError(f"SDK injection differs at online position {i}")
            if session_order:
                # 参考实例只读实验实际发生的前史。另一轮的动作和反馈不进入本次重放。
                digest = messages_digest(reference.use_memory(task, history[:end]))
                changed = digest != best["initial_messages_sha"]
                if len(original) != 1 or len(ordered) != 1:
                    raise ValueError("Expected one recall per online injection")
                audit["order_changed"] += verify_order(original.pop(), ordered.pop(), changed)
                audit["injection_changed"] += changed
                audit["verified"] += 1
            if type(best["correct"]) is bool:
                # 只传可见消息，验证候选完全不依赖反馈字段。
                memory.update_memory(task, history, {})
                if session_order:
                    reference.update_memory(task, history, {})
    extra = {"same_history": audit} if session_order else {}
    if delivery:
        # 注入指纹全部核验后，才按共同有效题和结果统计。部分轨迹不计作完整交付。
        paired, failed = Counter(), Counter()
        for row, observation in zip(rows, observations, strict=True):
            if all(type(a["correct"]) is bool for a in row["arms"].values()):
                paired.update(observation)
                if not row["arms"]["best_memory"]["correct"]:
                    failed.update(observation)
        extra["delivery"] = {"paired": paired, "failed": failed}
    return {**extra, "valid": valid, "injections": len(rows), "status_counts": dict(statuses)}


def replay_screen(key, directory, root, *, delivery):
    """单独验证开发档的连续前缀与 SDK 交付，不将小样本或工具轨迹登记为正式评分。"""
    from benchmark_env import execution_environment
    from compare_screens import load_run, read_panel
    from full_protocol import alfworld_manifest, read_manifest
    from evaluate import native
    from evaluation_tiers import sample
    from product_baseline import PAIR_EVENTS, PAIRED_EVIDENCE, SESSION_ORDER, development
    from smoke import digest

    run, summary_sha = load_run(directory)
    cmd, _, arms = native(key, root)
    doc, stats = read_panel(directory, run, key, arms)
    p, rows = doc["protocol"], doc["rows"]
    if key != "os":
        raw = (directory / f"{key}.json").read_bytes()
        if sha256(raw).hexdigest() != stats["receipt_sha256"]:
            raise ValueError("Online checkpoint changed during replay")
        read_checkpoint(raw)
    if key == "alfworld":
        from official_alfworld import order_tasks

        filename, manifest_sha, size = alfworld_manifest(cmd, "train_valid")
        if manifest_sha != p["official_sha"][filename] or p["seed"] != cmd[cmd.index("--seed") + 1]:
            raise ValueError("Different ALFWorld training tasks")
        population = order_tasks(range(size), p["seed"], int(cmd[cmd.index("--count") + 1]))
    else:
        _, raw = read_manifest(key, cmd)
        if sha256(raw).hexdigest() != p["panel_sha"]:
            raise ValueError("Different online panel")
        population = json.loads(raw)["dev"]
    args = argparse.Namespace(screen=run["tier"], rotation=run["rotation"], split=p["split"], smoke=p["smoke"])
    indices = sample(args, key, population, online=True)
    embedding = root / "models/multilingual-e5-small"
    paths = Path(__file__).resolve().parent
    sdk = sorted((paths.parent / "src/best_memory").rglob("*.py"))
    adapter = p["adapters"]["agentmemorybench_adapter.py"] if key == "os" else p["adapter_sha"]
    current = evaluation(PRODUCT, MODEL, embedding, p["budget"], p["limit"])
    profile = p["evaluation"]["config"]["profile"]
    session_order = profile == SESSION_ORDER
    pairs = profile == PAIR_EVENTS
    plugin = PAIRED_EVIDENCE.get(profile)
    if (pairs or plugin) and delivery:
        raise ValueError("Single-pass budget attribution requires ordinary selection")
    current = development(current, session_order=session_order, pairs=pairs, evidence_plugin=plugin)
    if (session_order or pairs or plugin) and current != p["evaluation"]:
        raise ValueError("Composer experiments require the original evaluation checkout")
    environment = p["execution_environment"] if key == "alfworld" else p["environment"]
    if (p["split"] != ("train_valid" if key == "alfworld" else "dev")
            or p["memory_profile"] != PRODUCT or current["config"] != p["evaluation"]["config"]
            or environment != execution_environment() or digest(paths / "agentmemorybench_adapter.py") != adapter
            or digest(paths / Path(cmd[2]).name) != p["harness_sha"]
            or sha256("".join(map(digest, sdk)).encode()).hexdigest() != p["engine_sha"]
            or [row["index"] for row in rows] != indices or stats["reused"] not in (0, len(indices))
            or any(p["screening"][k] != v for k, v in args.selection.items())):
        raise ValueError("Different online development inputs or SDK")
    result = verify_injections(key, p, rows, embedding, delivery=delivery, session_order=session_order, pairs=pairs,
                               evidence_plugin=plugin)
    if result["valid"] != stats["valid"]:
        raise ValueError("Different online paired denominator")
    return {**result, "tier": run["tier"], "formal": False, "panel": key, "summary_sha256": summary_sha,
            "receipt_sha256": stats["receipt_sha256"], "units_sha256": stats["units_sha256"],
            "auditor_sha256": digest(Path(__file__)), "reused": stats["reused"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=["alfworld", "os", "db"])
    parser.add_argument("--delivery", action="store_true", help="Count observed trajectory coverage and order")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--receipt", type=Path)
    source.add_argument("--run-dir", type=Path)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    for name in ("embedding", "games", "native", "output"):
        parser.add_argument("--" + name, type=Path, required=name == "output")
    args = parser.parse_args()
    if args.run_dir:
        if args.embedding or args.native or args.games:
            parser.error("Development replay uses registered assets under --root")
        result = replay_screen(args.key, args.run_dir, args.root, delivery=args.delivery)
    else:
        if not args.embedding or (args.key == "alfworld" and not (args.games and args.native)):
            parser.error("Supply the frozen embedding directory and native assets for ALFWorld")
        result = replay(args.key, args.receipt.read_bytes(), args.embedding, games=args.games,
                        native=args.native, delivery=args.delivery)
    with args.output.open("x") as stream:
        json.dump(result, stream)
    print(json.dumps({k: result[k] for k in ("valid", "injections")}))
