"""正式档只调用原生未抽样入口。开发回执和完整官方复验不能替代独立验证。"""

from collections import defaultdict
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path

from benchmark_online import read_checkpoint
from evaluation_tiers import MAB, TIERS, valid_arm
from prepare_memoryarena_search_panel import NATIVE_SHA
from prepare_persona_ledger import BENCHMARK_SHA, LEDGER_SHA, load_benchmark
from product_baseline import BUDGET, LIMIT, fingerprint, frozen_settings
from published_contexts import PUBLISHED_ARCHIVES


# 对话入口由当前输入生成清单。全量验收要对照事先冻结的题号与数据版本。
DIALOGUE_FULL = {
    "locomo": "039ac5cf68f7686ec8cd65f94030ec88debf414494a8947a4877ab7332fd7a85",
    "longmemeval-s": "d130cae64e5518f755a6295694a946a82fedc2fceb5b51174a826e1e95b275c8",
}
ARENA = ("math", "shopping", "search")
VALIDATION = ("db", "os", "alfworld", "travel", *ARENA)
REGISTERED_PANELS = ("db", "os", "shopping", "math", "search")
ALFWORLD_TRAIN_SHA = "504c5725346d7588b1b1a5afe4b1a18c2d5cf5f9520a212c9fd45cc6c42f5bf8"
SEARCH_TRUTH_SHA = "ef2ee05a41c4b10138debeb73f345666df3e76163789e077915956afac8efa16"


def arena_command(panel, root):
    """复用已冻结的原生 MemoryArena 全开发组与整组留出入口。"""
    data = root / "data/memoryarena-da1a37c8"
    receipts = root / "receipts"
    embedding = root / "models/multilingual-e5-small"
    opts = ["--upstream", root / "upstream/MemoryArena", "--memory-profile", "recommended"]
    pythonpath = [
        "src",
        "benchmarks",
        str(Path(__file__).resolve().parents[2] / "vfs" / "python" / "src"),
        str(root / "arena-deps"),
    ]
    venv = "omni-venv"
    baseline = "long_context"
    if panel == "math":
        opts += ["--panel", receipts / "memoryarena-math-physics-panels-v1.json",
                 "--dataset", data / "formal_reasoning_math/data.jsonl",
                 "--physics-dataset", data / "formal_reasoning_phys/data.jsonl",
                 "--embedding-dir", embedding, "--budget", BUDGET, "--limit", LIMIT, "--no-reasoning-thinking"]
    elif panel == "shopping":
        opts += ["--panel", receipts / "memoryarena-shopping-panels-v1/panel.json",
                 "--assets", root / "assets/memoryarena-shopping-46120a5c", "--embedding-dir", embedding,
                 "--assets-sha", "f2fe15599b0fe6e7ec1db3ebb47634bf3a84088e24413f93a279f0b4bbb369a1",
                 "--worker-python", root / "assets/memoryarena-shopping-python39/bin/python"]
    else:
        venv = "venv"
        pythonpath.insert(3, str(root / "memoryagentbench-deps"))
        a = root / "assets/memoryarena-browsecomp-b27b02bc"
        baseline = "bm25"
        opts += ["--panels", receipts / "memoryarena-search-panels-v1", "--baseline", baseline,
                 "--assets", a, "--index", a / "e5-index", "--embedding", embedding,
                 "--tokenizer", a / "qwen3-tokenizer.json", "--budget", BUDGET, "--limit", LIMIT]
    cmd = [root / venv / "bin/python", "-u", f"benchmarks/official_memoryarena_{panel}.py", *opts]
    return list(map(str, cmd)), os.pathsep.join(pythonpath), (baseline, "best-memory-hybrid")


def read_manifest(panel, cmd):
    """派发与结算使用同一份冻结清单。搜索的原生序列和派生判分文件也必须对应原版。"""
    flag = "--panel" if "--panel" in cmd else "--panels"
    path = Path(cmd[cmd.index(flag) + 1])
    if panel == "search":
        path /= "panel.json"
    raw = path.read_bytes()
    if panel in MAB:
        if sha256(raw).hexdigest() != MAB[panel][2]:
            raise ValueError("Different registered MemoryAgentBench panel")
        frozen = json.loads(raw)
        for name in ("config", "dataset"):
            with Path(cmd[cmd.index("--" + name) + 1]).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != frozen[name]:
                    raise ValueError("Different MemoryAgentBench inputs")
    if panel in REGISTERED_PANELS and not validation_history(panel, sha256(raw).hexdigest())["matched"]:
        raise ValueError("Different registered native task manifest")
    if panel == "search":
        for name, expected in (("browsecomp_all_jsons.jsonl", NATIVE_SHA),
                               ("browsecomp_plus_decrypted.jsonl", SEARCH_TRUTH_SHA)):
            with path.with_name(name).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError("Different progressive-search inputs")
    return path, raw


def alfworld_manifest(cmd, split):
    """ALFWorld 直接用官方文件中的位置作任务编号。即使总局数不变，重排也会改变整条在线历史。"""
    path = Path(cmd[cmd.index("--agentbench") + 1]) / f"data/alfworld/{split}.json"
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    if not ((split == "train_valid" and digest == ALFWORLD_TRAIN_SHA)
            or (split == "new_std" and validation_history("alfworld", digest)["matched"])):
        raise ValueError("Different official ALFWorld sequence")
    return path.name, digest, sum(map(len, json.loads(raw).values()))


def full_options(cmd, panel, args):
    """固定原生范围。留出必须绑定本次发布版本的前序回执，不计入开发筛选。"""
    previous = args.validation_from
    split = "holdout" if previous else "dev"
    if panel in REGISTERED_PANELS:
        read_manifest(panel, cmd)
    if previous:
        if panel not in VALIDATION:
            raise ValueError("No separate validation split for this native public replay")
        path = previous / f"{panel}.json"
        if panel in ("db", "os", "alfworld"):
            cmd += ["--training-receipt", str(path)]
        elif panel == "shopping":
            cmd += ["--development-receipt", str(path)]
    if panel in DIALOGUE_FULL:
        source = Path(cmd[cmd.index("--dataset") + 1])
        with source.open("rb") as stream:
            dataset = file_digest(stream, "sha256").hexdigest()
        if not any(row["kind"] == panel and row["dataset"] == dataset for row in PUBLISHED_ARCHIVES.values()):
            raise ValueError("Different official dialogue dataset")
        pos = cmd.index("--count")
        del cmd[pos:pos + 2]
        cmd[cmd.index("--panels") + 1] = str(args.output / f"{panel}-full-panel.json")
        cmd += ["--split", "full"]
    elif panel == "persona":
        root = args.root / "data/persona-full-ed956dea"
        ledger = args.persona_ledger or root / "official-benchmark.json"
        cmd[cmd.index("--persona") + 1] = str(root)
        cmd[cmd.index("--ledger") + 1] = str(ledger)
        cmd += ["--persona-split", "benchmark"]
        manifest = load_benchmark(root, ledger)
        if manifest.keys() & json.loads((args.root / "data/official-val-ledger-v2.json").read_bytes()).keys():
            raise ValueError("Full Persona benchmark overlaps the developer ledger")
        cmd[cmd.index("--count") + 1] = str(sum(len(v["ordered_options_sha"]) for v in manifest.values()))
    elif panel == "alfworld":
        name = "new_std" if previous else "train_valid"
        _, _, size = alfworld_manifest(cmd, name)
        cmd[cmd.index("--split") + 1] = name
        cmd[cmd.index("--count") + 1] = str(size)
    elif panel == "travel":
        from travel_panels import ITINERARY_SEED, freeze_panel

        manifest = args.root / "receipts/memoryarena-travel-panels-v2.json"
        dataset = Path(cmd[cmd.index("--dataset") + 1])
        freeze_panel(dataset, manifest, ITINERARY_SEED)
        cmd[cmd.index("--panel") + 1] = str(manifest)
        stage = "test" if args.test_from else ("validation" if previous else "dev")
        cmd += ["--seed", ITINERARY_SEED, "--split", stage]
    elif panel == "os":
        cmd[cmd.index("--split") + 1] = split
    elif panel in VALIDATION:
        cmd += ["--split", split]


def manifest_identities(doc, panel, cmd, split):
    """读取原生评测器使用的面板并核对分组，按官方单位给出清单与实际身份。"""
    p, rows = doc["protocol"], doc["rows"]
    path, raw = read_manifest(panel, cmd)
    frozen = json.loads(raw)
    field = {"shopping": "panel_sha256", "os": "panel_sha", "db": "panel_sha"}.get(panel, "panel")
    if "--official-full" in cmd:
        field = "panel_sha"
    if (p[field] != sha256(raw).hexdigest()
            or (doc["split"] if panel == "shopping" else p["split"]) != split):
        raise ValueError("Wrong frozen panel or native split")
    if panel in ("db", "os"):
        fields = ("dataset", "seed") if panel == "db" else ("upstream",)
        if any(p[k] != frozen[k] for k in fields):
            raise ValueError("Online task source differs from the frozen panel")
        expected = frozen[split]
        selected = p["panel"] if panel == "os" else [r["index"] for r in p["panel"]]
        if selected != expected:
            raise ValueError("Unexpected online task order")
        actual = [r["index"] for r in rows]
    elif panel == "shopping":
        if p["upstream"] != frozen["upstream"]:
            raise ValueError("Shopping task source differs from the frozen panel")
        expected = [(r["id"], r["family"]) for r in frozen["panels"][split]]
        actual = [(r["id"], r["family"]) for r in rows]
    elif panel == "math":
        from official_memoryarena_math import freeze_panel

        papers, _ = freeze_panel(Path(cmd[cmd.index("--dataset") + 1]), path, frozen["seed"],
                                 physics_dataset=Path(cmd[cmd.index("--physics-dataset") + 1]))
        expected, actual = frozen[split], [r["case"] for r in rows]
        # 分母相同也可能把一篇论文的会话挪到了另一篇，按原始论文逐篇核对。
        if (p["dataset"] != frozen["dataset_sha"] or p["physics_dataset"] != frozen["physics_dataset_sha"]
                or p["papers"] != expected
                or any(r["sessions"] != len(papers[key]["questions"]) for r, key in zip(rows, expected, strict=True))):
            raise ValueError("Incomplete paper sessions")
    elif panel == "search":
        from official_memoryarena_search import verified_steps, verify_answer_protocol

        verify_answer_protocol(p)
        groups = frozen["panels"][split]
        expected = [r["native_id"] for r in groups]
        actual = [r["case"] for r in rows]
        if (p["dataset"] != frozen["dataset_sha256"] or p["groups"] != expected
                or p["ground_truth_sha256"] != SEARCH_TRUTH_SHA):
            raise ValueError("Unexpected search group selection")
        for row, group in zip(rows, groups, strict=True):
            for arm in row["arms"].values():
                verified_steps(arm, group["questions"])
    elif panel == "travel":
        from travel_panels import DATA_SHA, ITINERARY_SHA

        if ("--seed" in cmd and fingerprint(frozen) != ITINERARY_SHA) or p["dataset"] != DATA_SHA:
            raise ValueError("Different official travel data or itinerary panel")
        expected = frozen[split]
        groups = defaultdict(list)
        for row in rows:
            groups[row["case"]].append(row)
        actual = list(groups)
        dataset = Path(cmd[cmd.index("--dataset") + 1]).read_bytes()
        lengths = {str(r["id"]): len(r["questions"]) for r in map(json.loads, dataset.splitlines())}
        if (sha256(dataset).hexdigest() != p["dataset"] or p["groups"] != expected
                or len(rows) != frozen["questions"][split]
                or any([r["index"] for r in group] != list(range(1, lengths[key] + 1))
                       or len({all(valid_arm(a) for a in r["arms"].values()) for r in group}) != 1
                       for key, group in groups.items())):
            raise ValueError("Incomplete traveler sequences")
    else:
        if panel in DIALOGUE_FULL:
            if (split != "full" or p[field] != DIALOGUE_FULL[panel] or p["kind"] != panel
                    or p["dataset"] != frozen["dataset_sha256"]):
                raise ValueError("Dialogue manifest differs from the frozen official Full panel")
        elif (p["panel_mode"] != "official-full" or p["data_revision"] != frozen["revision"]
              or p["config"] != frozen["config"] or p["dataset"] != frozen["dataset"]
              or p["questions"] != int(cmd[cmd.index("--count") + 1])):
            raise ValueError("Expected the complete MemoryAgentBench configuration")
        expected = list(map(tuple, frozen["panels"][split]))
        actual = [(r["case"], r["index"]) for r in rows]
        if p["questions"] != len(expected):
            raise ValueError("Native question count differs from the manifest")
    return expected, actual, p[field]


def verify_scope(doc, panel, cmd):
    """对照入口实际使用的清单核对任务身份，拒绝将开发子集、单分片或截断序列当作 Full。"""
    p, rows = doc["protocol"], doc["rows"]
    if doc.get("smoke") or p.get("shard_count", 1) != 1 or p.get("shard_index", 0) != 0:
        raise ValueError("A smoke test or partial shard cannot establish full coverage")
    split = cmd[cmd.index("--split") + 1] if "--split" in cmd else "dev"
    if panel == "persona":
        manifest = load_benchmark(Path(cmd[cmd.index("--persona") + 1]), Path(cmd[cmd.index("--ledger") + 1]))
        if (p["persona_split"] != "benchmark" or p["count"] != int(cmd[cmd.index("--count") + 1])
                or p["persona_sha"] != BENCHMARK_SHA or p["ledger_sha"] != LEDGER_SHA):
            raise ValueError("Expected the full Persona benchmark and ledger")
        manifest_sha = p["ledger_sha"]
        expected = [(user, i) for user, entry in manifest.items() for i in range(len(entry["ordered_options_sha"]))]
        actual = [(r["case"], r["index"]) for r in rows]
        if (len(p["panel"]) != len(expected) or len(expected) != p["count"]
                or set(expected) != {(r["case"], r["index"]) for r in p["panel"]}):
            raise ValueError("Incomplete official Persona user panel")
    elif panel == "alfworld":
        from official_alfworld import order_tasks

        size = int(cmd[cmd.index("--count") + 1])
        seed = cmd[cmd.index("--seed") + 1]
        filename, manifest_sha, official_size = alfworld_manifest(cmd, split)
        expected = order_tasks(range(size), seed, size)
        if (p["split"] != split or p["seed"] != seed or size != official_size
                or p["official_sha"][filename] != manifest_sha
                or [r["index"] for r in p["panel"]] != expected):
            raise ValueError("ALFWorld sequence differs from the official split")
        actual = [r["index"] for r in rows]
    else:
        expected, actual, manifest_sha = manifest_identities(doc, panel, cmd, split)
    if (len(actual) != len(set(actual)) or len(actual) != len(expected)
            or (actual != expected if panel in VALIDATION else set(actual) != set(expected))):
        raise ValueError("Native task identities or sequence differ from the full panel")
    return manifest_sha


def validation_history(panel, manifest_sha):
    """相同清单沿用已知暴露记录。清单改变不能推断出独立性。"""
    raw = Path(__file__).with_name("native-exposure-v1.json").read_bytes()
    entry = json.loads(raw)["panels"][panel]
    matched = entry["manifest_sha256"] == manifest_sha
    return {"status": entry["status"] if matched else "unverified",
            "manifest_sha256": manifest_sha, "matched": matched, "audit_sha256": sha256(raw).hexdigest()}


def full_receipt(path, panel, arms, commit, cmd, *, preceding_sha=None, exposure=None, configured_contract=None):
    """只验收运行覆盖，原生审计和独立性复核另行执行。"""
    raw = path.read_bytes()
    doc = read_checkpoint(raw) if panel in ("db", "alfworld") else json.loads(raw)
    p = doc["protocol"]
    if panel in ("db", "os", "alfworld"):
        if doc["baseline_state"] is None or p.get("training_sha") != preceding_sha:
            raise ValueError("Missing online state or different training receipt")
    if panel == "shopping" and doc["development_sha256"] != preceding_sha:
        raise ValueError("Different shopping development receipt")
    contract = p["evaluation"]
    if (contract["commit"] != commit or fingerprint(contract["config"]) != contract["config_sha256"]
            or p.get("smoke") or "screening" in p or doc.get("pending")):
        raise ValueError("Expected an unmodified native full protocol")
    rows = doc["rows"]
    if any(set(row["arms"]) != set(arms) for row in rows):
        raise ValueError("Incomplete native arms")
    assembly = {}
    if configured_contract is None:
        if contract["track"] != "product" or contract["config"] != frozen_settings():
            raise ValueError("Expected the frozen product protocol")
    elif panel == "shopping":
        from configured_candidate import assembly_stats

        if (contract != configured_contract or "candidate_freeze_sha256" not in contract
                or p["memory_profile"] != "configured" or p["transition_fields"] is not None
                or doc.get("screen_groups") is not None or not p.get("generation_gate")
                or p.get("receipt_comparison") or p.get("episode_memory_writes")):
            raise ValueError("Native full receipt differs from frozen Advanced Shopping")
        assembly = assembly_stats({**doc, "rows": [row["arms"][arms[1]] for row in rows]})
    else:
        from configured_candidate import full_dialogue_assembly

        if panel not in DIALOGUE_FULL or contract != configured_contract or p["profiles"] != list(arms):
            raise ValueError("Native full receipt differs from the requested dialogue candidate")
        assembly = full_dialogue_assembly(doc)
    manifest_sha = verify_scope(doc, panel, cmd)
    if panel == "shopping":
        from official_memoryarena_shopping import summarize as shopping_summary

        paired = [r for r in rows if all(a["valid"] for a in r["arms"].values())]
        count = 5 * len(paired)
        if (doc.get("screen_groups") is not None
                or any(len(a["scores"]) != 6 for r in paired for a in r["arms"].values())
                or (shopping := shopping_summary(rows, arms)) != doc["summary"]):
            raise ValueError("Invalid WebShop paired steps")
    elif panel == "math":
        count = 0
        for row in rows:
            valid = all(len(a) == row["sessions"] and all(type(x) is bool for x in a)
                        for a in row["arms"].values())
            if row["jointly_valid"] != valid:
                raise ValueError("Invalid paper sequence")
            if valid:
                count += row["sessions"]
    else:
        count = sum(all(valid_arm(a) for a in r["arms"].values()) for r in rows)
    if panel in ("math", "search", "travel") and count != doc["jointly_valid"]:
        raise ValueError("Unexpected native paired count")
    if count < TIERS["full"]["minimum_valid"]:
        raise ValueError("Fewer than 100 jointly valid pairs")
    stats = {"tier": "full", "valid": count, "receipt_sha256": sha256(raw).hexdigest(),
             "config_sha256": contract["config_sha256"], "protocol_sha256": fingerprint(p),
             "native_audit_pending": True, "independence_verified": False, **assembly}
    if panel == "shopping":
        stats.update(shopping_metrics=shopping, attempted=len(rows), failed=len(rows) - len(paired))
    elif assembly:
        stats.update(attempted=len(rows), failed=len(rows) - count)
    if panel == "travel":
        # 原生 v1 的完整面板仍是官方数据的子集。相同起始行程下的多个任务组不能视作独立环境。
        from travel_panels import itinerary_ids, load_cases

        source = Path(cmd[cmd.index("--dataset") + 1])
        cases = load_cases(source)
        plans = itinerary_ids(cases)
        selected = set(p["groups"])
        stats["official_coverage"] = {
            "groups": len(selected), "official_groups": len(plans),
            "travelers": len(rows), "official_travelers": sum(len(c["questions"]) for c in cases.values()),
            "itineraries": len({plans[k] for k in selected}), "official_itineraries": len(set(plans.values())),
            "complete": selected == plans.keys(),
        }
    if panel in VALIDATION and cmd[cmd.index("--split") + 1] in ("holdout", "new_std", "validation", "test"):
        if not preceding_sha:
            raise ValueError("Validation requires a verified preceding receipt")
        history = validation_history(panel, manifest_sha)
        if panel in ("math", "search", "travel"):
            if not exposure or exposure["manifest_sha256"] != manifest_sha:
                raise ValueError("Validation exposure differs from the executed manifest")
            if panel == "travel":
                split = cmd[cmd.index("--split") + 1]
                if (exposure["split"] != split or exposure["reserved_groups"] != len(p["groups"])
                        or p["preceding_receipt_sha256"] != preceding_sha
                        or p["prior_exposure_sha256"] != fingerprint(exposure)
                        or (split == "test" and exposure["overlapping_groups"])):
                    raise ValueError("Travel exposure or preceding run differs from the dispatch")
            else:
                from audit_native_overlap import input_overlap

                overlap = input_overlap(panel, cmd)
                if exposure["input_overlap"] != overlap:
                    raise ValueError("Validation input overlap differs from the registered groups")
                history["input_overlap"] = overlap
                if overlap["affected_groups"]:
                    history["status"] = "shared_inputs"
            if exposure["overlapping_groups"]:
                history["status"] = "public_replay"
            history["prior_exposure_sha256"] = fingerprint(exposure)
        stats["historical_use"] = history
    return stats
