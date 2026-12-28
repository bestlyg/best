"""只在评测入口抽样。开发面板保留原历史、原生交互和判分，不能冒充正式验收。"""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import fmean
import subprocess
from tempfile import NamedTemporaryFile

from benchmark_order import ARM_ORDER, candidate_first_questions, check_arm_order
from development_passages import PassageCache, passage_counts
from product_baseline import WHOLE_EVIDENCE, development, fingerprint

TIERS = json.loads(Path(__file__).with_name("tiers.json").read_bytes())
# 同一份 Parquet 可包含多个题数相同的配置。固定完整开发池，三档只在池内改变抽样量。
MAB = {
    "eventqa-full": ("Accurate_Retrieval/EventQA/Eventqa_full.yaml", 500,
                     "3d0ed577710e40ac8e4f5f6de50c97695ab1dd45b47c06da79a89ae82d17be39"),
    "factcon-sh32k": ("Conflict_Resolution/Factconsolidation_sh_32k.yaml", 100,
                      "d061aba98fd9831f5d6b9058a0b7f318de414e3725a27a74aad11e5b58246b5c"),
    "factcon-sh262k": ("Conflict_Resolution/Factconsolidation_sh_262k.yaml", 100,
                       "4a9d74d30e87f7f3c9c7db89694d13315350f9ab8c2795f04e7b3211c171bd29"),
    "factcon-mh262k": ("Conflict_Resolution/Factconsolidation_mh_262k.yaml", 100,
                       "2dcbe79e0e0b5b84ec9cdec23fa43968954edfc2e07a044da334232f95866074"),
    "redial": ("Test_Time_Learning/Recsys/Recsys_redial_full.yaml", 200,
               "b25d2d706800a821465a0fe76cbf13fca6cd327e239ff5ab5a9360dfb9bd8def"),
    "infbench": ("Long_Range_Understanding/InfBench_sum.yaml", 100,
                 "316a42418bf2d8d37e30a16a44427ad2c8c93160288483f649082ec8d7db25f7"),
}
TIERS["dev-pool"].update({key: count for key, (_, count, _) in MAB.items()})
# 把题量直接编码在档名里，使运行、题单复核、缓存和配对共用同一个身份。
L2 = tuple(f"l2-{n}" for n in TIERS["l2_counts"])
for name, count in zip(L2, TIERS["l2_counts"], strict=True):
    TIERS[name] = {panel: count for panel in TIERS["quick"] if panel not in ("travel", "search")}
    TIERS[name].update({"shopping": count, "factcon-sh32k": count})
DEVELOPMENT = (*L2, "l3", "quick", "check-20", "standard", "dev-pool")


def arguments(parser, *, passages=False, online=False):
    """原生脚本默认保留完整协议。日常入口显式传入开发档位和固定轮换批次。"""
    parser.add_argument("--screen", choices=DEVELOPMENT)
    parser.add_argument("--rotation", default=datetime.now(timezone.utc).strftime("%G-W%V"))
    parser.add_argument("--reuse-control", type=Path)
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument("--session-order", action="store_true")
    if online:
        experiment.add_argument("--pair-events", action="store_true")
        experiment.add_argument("--evidence-plugin", choices=WHOLE_EVIDENCE)
    if passages:
        parser.add_argument("--passage-cache", type=Path)


def development_modes(parser):
    """仅独立历史入口允许显式使用冷启动原件。"""
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--fast-from", type=Path)
    modes.add_argument("--compare-from", type=Path)
    modes.add_argument("--save-snapshots", action="store_true")


def stratified(items, n, seed):
    """按任务类型、历史长度与问题长度分层。后两者按相对次序分桶，不参考答题结果。"""
    if not 0 < n <= len(items) or len({key for key, *_ in items}) != len(items):
        raise ValueError("Invalid development population")
    bins = defaultdict(list)
    lengths = [sorted({row[i] for row in items}) for i in (2, 3)]
    ranks = [{v: i * count // len(values) for i, v in enumerate(values)}
             for count, values in zip((3, 2), lengths)]
    for key, kind, history, question in items:
        bins[kind, ranks[0][history], ranks[1][question]].append(key)
    # 每层按固定种子打乱，轮流取一条。最终恢复原面板顺序，保留原生历史分组。
    order = []
    for bucket, keys in bins.items():
        for i, key in enumerate(sorted(keys, key=lambda k: fingerprint([seed, k]))):
            order.append((i, fingerprint([seed, bucket]), key))
    chosen = {k for _, _, k in sorted(order)[:n]}
    return [key for key, *_ in items if key in chosen]


def sample(args, panel, population, *, online=False):
    """有跨题状态的任务只能取从初始状态开始的连续前缀。"""
    if not args.screen:
        raise ValueError("Missing development tier")
    split = getattr(args, "split", "dev")
    validation_probe = (panel == "travel" and args.screen == "quick" and split == "validation"
                        and getattr(args, "validation_probe", False))
    if ((split not in ("dev", "train_valid") and not validation_probe) or getattr(args, "persona_split", "val") != "val"
            or getattr(args, "smoke", False) or getattr(args, "shard_count", 1) != 1):
        raise ValueError("Screening requires a single unsharded development population")
    if panel not in TIERS[args.screen]:
        raise ValueError("Panel does not belong to this development tier")
    all_histories = getattr(args, "all_development_histories", False)
    if all_histories and (panel != "locomo" or args.screen != "dev-pool" or online):
        raise ValueError("Complete development histories require the LoCoMo development pool")
    n = len(population) if all_histories else TIERS[args.screen][panel]
    # 全开发池仍走同一套抽样与复核。数量一致时分层采样保留原题单的全部条目和顺序。
    if args.screen == "dev-pool" and len(population) != n:
        raise ValueError("Expected the entire frozen development population")
    prefix = getattr(args, "development_prefix", None)
    if prefix is not None and (
        args.screen != "dev-pool" or panel not in ("locomo", "longmemeval-s") or online or all_histories
        or type(prefix) is not int or not 1 <= prefix <= n
    ):
        raise ValueError("A dialogue prefix must fit the frozen development pool")
    seed = fingerprint([TIERS["seed"], args.rotation, panel])
    chosen = population[:n] if online else stratified(population, n, seed)
    if len(chosen) != n:
        raise ValueError("Insufficient development units")
    if prefix is not None:
        chosen = chosen[:prefix]
    args.selection = {"tier": args.screen, "panel": panel, "rotation": args.rotation, "seed": seed,
                      "method": "continuous-prefix" if online else "stratified",
                      "population_sha256": fingerprint(population), "units": chosen,
                      "units_sha256": fingerprint(chosen), "formal": False}
    if all_histories:
        args.selection["all_development_histories"] = True
    if prefix is not None:
        args.selection["development_prefix"] = prefix
    return chosen


def fixed_slots(protocol, baseline):
    """仅为独立作答的固定历史生成逐题索引。保留完整历史、原生种子及该题的先行侧。"""
    s = protocol["screening"]
    if (s["method"] != "stratified" or s["panel"] == "travel" or protocol.get("arm_order") != ARM_ORDER
            or s["formal"] or s.get("evidence_only")):
        return {}
    # 问题身份由冻结题池、完整数据及 (case, index) 确定。只去掉本次抽出的其他问题。
    draw = {"count", "panel"} if s["panel"] == "persona" else {"questions", "assigned_cases"}
    excluded = draw | {"engine_commit", "engine_tree_sha", "screening", "evaluation"}
    common = {k: v for k, v in protocol.items() if k not in excluded}
    contract = {k: v for k, v in protocol["evaluation"].items() if k != "commit"}
    inputs = {k: s.get(k) for k in ("panel", "method", "population_sha256", "initial_state",
                                    "passage_cache", "control_sources", "sampler_sha256")}
    pool = fingerprint([baseline, common, contract, inputs])
    seed = protocol["arm_order_seed"] if "assigned_cases" in protocol else protocol["seed"]
    first = candidate_first_questions(s["units"], seed)
    return {key: fingerprint([pool, key, key in first]) for key in map(tuple, s["units"])}


def control_history(rows, baseline):
    """按实际次序绑定题目、先行侧、对照判分与交互。不同历史可能都有第零题。"""
    return fingerprint([[r.get("case"), r["index"], r.get("arm_order"), r["arms"][baseline],
                         r.get("traces", {}).get(baseline)] for r in rows])


def read_control(source, baseline):
    """按原件摘要与执行历史验证本机索引，不信任索引指向的文件名。"""
    raw = source.read_bytes()
    saved = json.loads(source.with_suffix(".verified.json").read_bytes())
    doc = json.loads(raw)
    previous = doc["protocol"]["screening"]
    if (saved["receipt_sha256"] != sha256(raw).hexdigest()
            or saved["control_sha256"] != previous["control_sha256"]
            or previous["formal"] or previous.get("evidence_only")
            or fingerprint(previous["units"]) != previous["units_sha256"]
            or saved["control_history_sha256"] != control_history(doc["rows"], baseline)):
        raise ValueError("Prior control receipt or history changed")
    return doc, saved


def read_native_snapshot(source):
    """从独立原生核验读取仅含候选上下文的完整快照回执。"""
    raw = source.read_bytes()
    doc = json.loads(raw)
    proof = json.loads(source.with_suffix(".native-review.json").read_bytes())
    protocol = doc["protocol"]
    screen = protocol["screening"]
    if (not protocol.get("native_answer_archive") or protocol["profiles"] != ["configured"]
            or protocol["split"] != "dev" or screen["formal"] or screen.get("evidence_only")
            or fingerprint(screen["units"]) != screen["units_sha256"]
            or proof["receipt_sha256"] != sha256(raw).hexdigest()
            or proof["candidate_assembly_sha256"] != fingerprint(doc["candidate_assembly"])
            or proof["valid"] or proof["verified_grades"]
            or not (proof["verified_archived_contexts"] == proof["verified_contexts"]
                    == len(doc["rows"]) == len(screen["units"]) == protocol["questions"])):
        raise ValueError("Expected a fully verified native candidate snapshot")
    return doc, proof


def reuse_fixed(directory, protocol, baseline):
    """整批未命中时只读取匹配的有效对照。一个原件有多道命中时只读一次。"""
    sources = defaultdict(dict)
    for key, slot in fixed_slots(protocol, baseline).items():
        pointer = directory / slot
        if pointer.is_file():
            sources[Path(pointer.read_text())][key] = slot
    keep = {}
    origins = []
    for path, wanted in sources.items():
        if not path.is_file():
            continue
        doc, saved = read_control(path, baseline)
        slots = fixed_slots(doc["protocol"], baseline)
        rows = {(r["case"], r["index"]): r for r in doc["rows"]}
        for key, slot in wanted.items():
            if slots.get(key) != slot or not valid_arm(rows[key]["arms"][baseline]):
                raise ValueError("Different question, arm order or control protocol")
            keep[key] = rows[key]
        origins.append({"receipt_sha256": saved["receipt_sha256"], "tier": saved["tier"],
                        "rotation": saved["rotation"], "units": list(wanted),
                        "history_sha256": control_history([rows[k] for k in wanted], baseline)})
    if keep:
        protocol["screening"].update(unit_controls=origins, reused=len(keep),
                                     saved_calls=sum(calls_for(r["arms"][baseline]) for r in keep.values()))
    return keep


def bind(args, protocol, baseline, *, allow_research=False):
    """只复用完全匹配的对照。候选实现可以变化，模型、配置、输入状态及计分协议不能漂移。"""
    fast = getattr(args, "fast_from", None)
    compare = getattr(args, "compare_from", None)
    snapshot = getattr(args, "save_snapshots", False)
    if fast or compare or snapshot:
        bm25_snapshot = (not fast and baseline == "bm25" and "assigned_cases" in protocol
                         and bool(protocol.get("auxiliary_manifest")))
        if (not args.screen or args.split != "dev" or args.reuse_control or not args.shared_auxiliary
                or not args.local_archive or protocol["evaluation"]["track"] != "configured"
                or not ("kind" in protocol or protocol.get("agentmemory", {}).get("shared_runtime")
                        or bm25_snapshot)):
            raise ValueError("Development reuse requires a persistent shared dialogue or MemoryAgentBench candidate")
    pairs = getattr(args, "pair_events", False)
    evidence_plugin = getattr(args, "evidence_plugin", None)
    experiment = args.session_order or pairs or evidence_plugin is not None
    if not args.screen:
        if args.reuse_control or getattr(args, "passage_cache", None) or experiment:
            raise ValueError("Reuse and SDK experiments are development-only")
        return {}
    contract = protocol["evaluation"]
    if contract["track"] == "configured":
        if experiment or args.reuse_control:
            raise ValueError("Configured candidates require isolated development runs")
        candidate = dict(contract, track="development")
    elif allow_research and contract["track"] == "research":
        if experiment or args.reuse_control or getattr(args, "passage_cache", None):
            raise ValueError("Research candidates require fresh development answers")
        candidate = contract
    else:
        candidate = development(contract, session_order=args.session_order, pairs=pairs,
                                evidence_plugin=evidence_plugin)
    if experiment and not getattr(args, "evidence_only", False):
        if not args.reuse_control or not args.reuse_control.is_file():
            raise ValueError("SDK experiments require a specific baseline receipt")
    selection = args.selection
    selection["initial_state"] = "empty"
    if getattr(args, "passage_cache", None):
        candidate_scope = ((contract["commit"], contract["config_sha256"])
                           if contract["track"] == "configured" else None)
        args.passage_cache = PassageCache(args.passage_cache, candidate_scope=candidate_scope)
        selection["passage_cache"] = args.passage_cache.namespace
    selection["sampler_sha256"] = sha256(Path(__file__).read_bytes()).hexdigest()
    # 原始日志路径、候选实现及其提交不改变独立对照。其余参数一律参与指纹。
    common = {k: v for k, v in protocol.items()
              if k not in ("engine_sha", "engine_commit", "engine_tree_sha", "raw_logs")}
    common["evaluation"] = {k: v for k, v in protocol["evaluation"].items() if k != "commit"}
    if getattr(args, "shared_auxiliary", False) and (
        "kind" in protocol or baseline == "agentmemory" or (baseline == "bm25" and (snapshot or compare))
    ):
        dependencies = ["auxiliary_models.py", "benchmark_order.py", "configured_candidate.py",
                        "generation_transport.py", "generation_gate.py", "product_baseline.py", "formation_snapshot.py"]
        if baseline == "agentmemory":
            dependencies.extend(("factcon_agentmemory.py", "factcon_agentmemory_worker.yaml"))
        common["adapters"] = {name: sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                              for name in dependencies}
    # 全文对照也通过 SDK 构造。保留整轮提交用于追溯，复用只绑定共享实现和实际评测依赖。
    if baseline == "lexical":
        root = Path(__file__).resolve().parents[1]
        lexical_sdk = "./python/src/best_memory" if (root / "python/src").is_dir() else "./src/best_memory"
        head, sdk, order, assembly = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD", f"HEAD:{lexical_sdk}",
             "HEAD:./benchmarks/benchmark_order.py", "HEAD:./benchmarks/product_baseline.py"], text=True,
        ).splitlines()
        if head != protocol["engine_commit"] or head != protocol["evaluation"]["commit"]:
            raise ValueError("Lexical control requires the running SDK checkout")
        selection["control_sources"] = {"sdk": sdk, "arm_order": order, "assembly": assembly}
    # 连续前缀从不使用分层抽样种子。原生任务的种子、完整题池、前缀顺序和初始状态仍参与指纹。
    online = selection["method"] == "continuous-prefix"
    labels = {"rotation", "seed"} if online else set()
    identity = {k: v for k, v in selection.items() if k not in labels}
    selection["control_sha256"] = fingerprint([baseline, common, identity])
    protocol["screening"] = selection
    protocol["evaluation"] = candidate
    if snapshot or compare:
        # 两侧都会重新召回和打分。词法对照的完整 SDK 指纹只约束答案复用，快照仍绑定写入实现。
        from formation_snapshot import writer_code

        frozen = dict(identity)
        if baseline == "lexical":
            frozen["control_sources"] = dict(identity["control_sources"], sdk=writer_code())
        selection["snapshot_contract"] = fingerprint([baseline, common, frozen])
    if snapshot:
        selection["development_mode"] = "snapshot"
    if fast or compare:
        native_snapshot = compare and protocol.get("native_answer_archive")
        history, proof = (read_native_snapshot(compare) if native_snapshot
                          else read_control(fast or compare, baseline))
        prior = history["protocol"]["screening"]
        verified_scope = prior if native_snapshot else proof
        contract_id = "snapshot_contract" if compare else "control_sha256"
        if (prior.get(contract_id) != selection[contract_id]
                or prior.get("development_mode", "cold") not in ("cold", "snapshot")
                or prior.get("reused") or verified_scope["panel"] != selection["panel"]
                or verified_scope["units_sha256"] != selection["units_sha256"]):
            raise ValueError("Development source differs from the frozen panel or execution contract")
        selection["development_mode"] = "fast" if fast else "compare"
        selection["source_receipt_sha256"] = proof["receipt_sha256"]
        selection["source_commit"] = history["protocol"]["evaluation"]["commit"]
        if compare:
            if prior.get("development_mode") != "snapshot":
                raise ValueError("Comparison requires a cold run with snapshots")
            selection["initial_state"] = "pre-recall-snapshot"
            args.snapshots = history["snapshots"]
            if any("sdk" not in args.snapshots.get(case, {}) for case, _ in selection["units"]):
                raise ValueError("Missing SDK formation snapshot")
            if native_snapshot:
                selection["source_candidate_assembly_sha256"] = proof["candidate_assembly_sha256"]
            if baseline == "agentmemory":
                from factcon_agentmemory import import_receipts
                import_receipts(compare.parent, args.output.parent, history, formation_only=True)
            return {}
        args.reuse_control = fast
    if not args.reuse_control:
        return {}
    source = args.reuse_control
    automatic = source.is_dir()
    if automatic:
        pointer = source / selection["control_sha256"]
        exact = Path(pointer.read_text()) if pointer.is_file() else None
        if not exact or not exact.is_file():
            return reuse_fixed(source, protocol, baseline)
        source = exact
    if fast:
        doc, saved = history, proof
    else:
        doc, saved = read_control(source, baseline)
    if experiment and doc["protocol"]["evaluation"] != dict(
            common["evaluation"], track="development", commit=candidate["commit"]):
        raise ValueError("Expected a recommended control from the same revision")
    if saved["control_sha256"] != selection["control_sha256"]:
        raise ValueError("Control receipt or protocol mismatch")
    previous = doc["protocol"]["screening"]
    # 显式引用某一轮原件时仍须同批，特别是复序实验不能换掉指定对照。
    ignored = {"units"} | (labels if automatic else set())
    if fast:
        ignored.update(("development_mode", "source_receipt_sha256", "source_commit"))
    if any(previous.get(k) != v for k, v in selection.items() if k not in ignored):
        raise ValueError("Prior selection or control history changed")
    if selection["panel"] == "travel":
        selection.update(control_receipt_sha256=saved["receipt_sha256"], control_plans=saved["plans"])
        plans = {}
        for key in selection["units"]:
            filename = f"generated_plan_{key}.json"
            data = (Path(doc["protocol"]["raw_logs"]) / baseline / filename).read_bytes()
            if sha256(data).hexdigest() != saved["plans"][key]:
                raise ValueError("Travel baseline plan changed")
            plans[filename] = data
        selection["reused"] = len(doc["rows"])
        return plans
    if online:
        selection["control_rotation"] = previous.get("control_rotation", previous["rotation"])
    keep = [r for r in doc["rows"] if valid_arm(r["arms"][baseline])]
    if (online or experiment or fast) and len(keep) != len(selection["units"]):
        raise ValueError("Cannot pair an incomplete control sequence")
    if fast and baseline == "agentmemory":
        from factcon_agentmemory import import_receipts
        import_receipts(fast.parent, args.output.parent, doc)
    if len(keep) == len(doc["rows"]):
        selection.update(control_receipt_sha256=saved["receipt_sha256"],
                         control_history_sha256=saved["control_history_sha256"])
    else:
        # 原批失败的对照本次会重新作答，只冻结实际复用的题目。
        selection["unit_controls"] = [{
            "receipt_sha256": saved["receipt_sha256"], "tier": saved["tier"], "rotation": saved["rotation"],
            "units": [(r["case"], r["index"]) for r in keep], "history_sha256": control_history(keep, baseline),
        }]
    selection["reused"] = len(keep)
    selection["saved_calls"] = sum(calls_for(r["arms"][baseline]) for r in keep)
    return {r["index"] if online else (r["case"], r["index"]): r for r in keep}


def calls_for(arm):
    """合并多次尝试中同一次裁判请求的响应记录和异常记录。"""
    recorded = {(c["judge_index"], c["attempt"]) for c in arm.get("judge_usage", arm.get("judge_attempts", ()))}
    return arm.get("answer_calls", 0) + (len(recorded) if recorded else arm.get("judge_calls", 0))


def valid_arm(arm):
    """布尔原生判定和连续分数均可复用，错误、缺失和非有限值均不可复用。"""
    return "error" not in arm and (type(arm.get("correct")) is bool or
                                  (type(arm.get("score")) in (int, float) and isfinite(arm["score"])))


def verify_reuse(protocol, rows, baseline, plans):
    """登记前从交付记录重算节省量，防止把变动后的对照或错误计数签入下一轮。"""
    s = protocol["screening"]
    exact = "control_receipt_sha256" in s
    if sum((exact, "unit_controls" in s, "group_controls" in s)) > 1:
        raise ValueError("Conflicting control records")
    if s["panel"] == "travel":
        # 旅行重评整组，候选失败会令双方判分留空，复用依据是原生计划。
        expected = s["control_plans"] if exact else {
            key: source["plan_sha256"] for key, source in s.get("group_controls", {}).items()
        }
        if ((exact and set(expected) != set(s["units"]))
                or any(plans.get(k) != v for k, v in expected.items())
                or sum(r["case"] in expected for r in rows) != s.get("reused", 0)):
            raise ValueError("Different travel plans or reuse count")
        return
    reused = []
    if "unit_controls" in s:
        available = {(r["case"], r["index"]): r for r in rows}
        if not fixed_slots(protocol, baseline):
            raise ValueError("Expected fixed history for individual control reuse")
        for source in s["unit_controls"]:
            subset = [available.pop(tuple(k)) for k in source["units"]]
            if control_history(subset, baseline) != source["history_sha256"]:
                raise ValueError("Reused control changed during execution")
            reused.extend(subset)
    elif exact:
        if control_history(rows, baseline) != s["control_history_sha256"]:
            raise ValueError("Reused control changed during execution")
        reused = rows
    if (len(reused) != s.get("reused", 0) or any(not valid_arm(r["arms"][baseline]) for r in reused)
            or sum(calls_for(r["arms"][baseline]) for r in reused) != s.get("saved_calls", 0)):
        raise ValueError("Inconsistent control reuse counters")


def summarize(path, baseline, candidate):
    """核对开发回执的题目和双方覆盖，单独记录可复用的对照及实际调用。"""
    raw = path.read_bytes()
    doc = json.loads(raw)
    p, rows = doc["protocol"], doc["rows"]
    s = p["screening"]
    if p["evaluation"]["track"] != "development" or doc.get("pending") or s["formal"]:
        raise ValueError("Expected completed development receipt")
    if not rows or any(set(r["arms"]) != {baseline, candidate} for r in rows):
        raise ValueError("Incomplete pair")
    online = s["method"] == "continuous-prefix"
    travel = s["panel"] == "travel"
    search = s["panel"] == "search"
    if online:
        matches = [r["index"] for r in rows] == s["units"]
    elif travel:
        matches = list(dict.fromkeys(r["case"] for r in rows)) == s["units"] and len(rows) == s["travelers"]
    else:
        keys = {(r["case"], r["index"]) for r in rows}
        matches = len(keys) == len(rows) and keys == set(map(tuple, s["units"]))
        if "arm_order" in p:
            seed = p["arm_order_seed"] if "assigned_cases" in p else p["seed"]
            check_arm_order(p["arm_order"], rows, s["units"], seed, [baseline, candidate])
    if not matches or fingerprint(s["units"]) != s["units_sha256"]:
        raise ValueError("Receipt differs from paired development selection")
    valid = [r for r in rows if all(valid_arm(a) for a in r["arms"].values())]
    plans = {}
    if travel:
        for key in s["units"]:
            path_plan = Path(p["raw_logs"]) / baseline / f"generated_plan_{key}.json"
            if path_plan.is_file():
                plans[key] = sha256(path_plan.read_bytes()).hexdigest()
        if len(valid) == len(rows) and len(plans) != len(s["units"]):
            raise ValueError("Missing completed travel plan")
    verify_reuse(p, rows, baseline, plans)
    stats = {"receipt_sha256": sha256(raw).hexdigest(), "control_sha256": s["control_sha256"],
             "tier": s["tier"], "panel": s["panel"], "rotation": s["rotation"], "formal": False,
             "units_sha256": s["units_sha256"], "attempted": len(rows), "valid": len(valid),
             "failed": len(rows) - len(valid), "arms": {}, "reused": s.get("reused", 0)}
    for name in (baseline, candidate):
        arms = [r["arms"][name] for r in rows]
        calls = sum(map(calls_for, arms))
        scores = [r["arms"][name] for r in valid]
        stats["arms"][name] = {
            "score": sum(a["score"] if "score" in a else a["correct"] for a in scores) / len(valid) if valid else None,
            "answer_judge_calls": None if travel or search else calls - (s.get("saved_calls", 0) if name == baseline else 0),
        }
    stats["saved_calls"] = None if travel or search else s.get("saved_calls", 0)
    if s["panel"] in MAB and "generation_max_length" in p:
        completions = {}
        for name in (baseline, candidate):
            recorded = [row["arms"][name] for row in valid if row["arms"][name].get("finish_reason")]
            reasons = Counter(arm["finish_reason"] for arm in recorded)
            completions[name] = {"observed": len(recorded), "finish_reasons": dict(reasons)}
            if recorded and all(type(arm.get("correct")) is bool for arm in recorded):
                completions[name]["length_incorrect"] = sum(
                    arm["finish_reason"] == "length" and not arm["correct"] for arm in recorded
                )
        if any(value["observed"] for value in completions.values()):
            stats["answer_completion"] = {"max_tokens": p["generation_max_length"], "arms": completions}
    if travel:
        stats["native_metrics"] = doc["official_metrics"]
        if len(valid) == len(rows):
            stats["plans"] = plans
    if search:
        metrics = {name: {"sr": fmean(row["arms"][name]["correct"] for row in valid),
                          "ps": fmean(row["arms"][name]["progress"] for row in valid)}
                   for name in (baseline, candidate)} if valid else {}
        if (doc["jointly_valid"] != len(valid) or doc["official_metrics"] != metrics
                or [(row["case"], row["index"]) for row in rows] != list(map(tuple, s["units"]))):
            raise ValueError("Progressive-search results differ from the complete task groups")
        stats["native_metrics"] = metrics
        stats["paired_steps"] = sum(len(row["arms"][baseline]["steps"]) for row in valid)
    stats.update(passage_counts(path, doc))
    stats["control_history_sha256"] = control_history(rows, baseline)
    return stats


def register_control(directory, output, stats, baseline):
    """索引只保存本机受信回执的路径。先发布验证记录，再原子替换索引。"""
    raw = output.read_bytes()
    if sha256(raw).hexdigest() != stats["receipt_sha256"]:
        raise ValueError("Control changed before registration")
    doc = json.loads(raw)
    slots = fixed_slots(doc["protocol"], baseline)
    targets = [stats["control_sha256"]]
    if slots:
        targets.extend(slots[r["case"], r["index"]] for r in doc["rows"] if valid_arm(r["arms"][baseline]))
    output.with_suffix(".verified.json").write_text(json.dumps(stats, indent=2, allow_nan=False))
    for key in targets:
        with NamedTemporaryFile("w", dir=directory, delete=False) as tmp:
            tmp.write(str(output.resolve()))
        Path(tmp.name).replace(directory / key)
