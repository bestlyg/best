"""在独立运行目录启动原生评测，默认运行 L3 跨场景开发回归。"""

import argparse
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time
from types import SimpleNamespace

import configured_candidate as candidate
from development_passages import passage_counts
from evaluation_display import Progress, panel_plan, publish, setup
from evaluation_tiers import DEVELOPMENT, L2, TIERS, register_control, summarize, valid_arm
from full_protocol import ARENA, MAB, VALIDATION, alfworld_manifest, arena_command, full_options, full_receipt, read_manifest
from generation_transport import FORMATION_MAX_TOKENS
from hy_memory_travel import worker_url
from local_evaluation import write_json
from product_baseline import (
    BUDGET, EVIDENCE_PROFILES, LIMIT, MODEL, PAIRED_EVIDENCE, PRODUCT, TRAVEL_EVIDENCE, TRAVEL_FIELD_PROJECTIONS,
    SESSION_TIMELINE, WHOLE_EVIDENCE,
    development, evaluation, fingerprint, verify_source_selection,
)
from published_contexts import PUBLISHED_ARCHIVES

DIALOGUE = ("locomo", "longmemeval-s")
INTERACTIVE = ("db", "os", "alfworld")
PASSAGE_CACHE_PANELS = (*DIALOGUE, *MAB, "persona")
FACTCON_PANELS = {"factcon-sh32k", "factcon-sh262k", "factcon-mh262k"}


def native(panel, root, *, configured=False, published_control=None, published_archive=None, budget=BUDGET,
           evidence_only=False, alfworld_baseline=None, factcon_agentmemory=False, shared_auxiliary=False,
           archive_for_native_answers=False):
    """声明各原生入口的固定资产和官方选项。分层取样只发生在开发集加载之后。"""
    venv = "venv"
    deps = []
    assets, data, up, receipts = (root / name for name in ("assets", "data", "upstream", "receipts"))
    embedding = root / "models/multilingual-e5-small"
    opts = ["--embedding-dir", embedding, "--budget", budget, "--limit", LIMIT]
    arms = ("skill_nudge", "best_memory")
    if panel in ARENA:
        return arena_command(panel, root)
    if panel in MAB:
        runner = "official_memoryagentbench"
        deps = ["memoryagentbench-deps", "arena-deps"]
        config, count, _ = MAB[panel]
        base = up / "MemoryAgentBench"
        dataset = data / "memoryagentbench-7ea06698" / (config.split("/")[0] + "-00000-of-00001.parquet")
        arms = ("agentmemory" if factcon_agentmemory else "bm25", candidate.CONFIGURED if configured else PRODUCT)
        opts += ["--upstream", base, "--config", base / "configs/data_conf" / config,
                 "--dataset", dataset, "--panels", receipts / f"product-v1-{panel}-dev-panel.json",
                 "--official-full", "--count", count, "--baseline", arms[0], "--candidate", arms[1]]
        if panel == "infbench":
            opts += ["--judge-json", "--judge-max-tokens", 8192]
    elif panel in DIALOGUE:
        runner, venv = "omni_dialogue", "omni-venv"
        deps = ["omni-deps"]
        base = up / "OmniMemEval-ff13e4a5"
        if panel == "locomo":
            dataset = base / "data/locomo/locomo10.json"
        else:
            dataset = data / "longmemeval-official/longmemeval_s_cleaned.json"
        if published_control:
            opts += ["--published-archive", published_archive]
        elif panel == "locomo" and not (evidence_only or archive_for_native_answers):
            opts += ["--published-archive", assets / "omni-top-contexts/cachly-omnimemeval-locomo-20261030.tar.gz"]
        baseline = published_control or ("cachly-public" if panel == "locomo" and not archive_for_native_answers else "lexical")
        arms = (baseline, candidate.CONFIGURED if configured else PRODUCT)
        opts += ["--kind", panel, "--omni", base, "--dataset", dataset, "--concurrency", 1,
                 "--panels", receipts / f"omni-{panel}-panels-v1.json", "--count", TIERS["dev-pool"][panel],
                 "--baseline", arms[0], "--candidate", arms[1]]
    elif panel == "persona":
        runner = "official_persona"
        arms = ("full_context", "best_memory")
        deps = ["persona-official-deps", "memoryagentbench-deps", "arena-deps"]
        opts += ["--upstream", up / "PersonaMem-v2-d29d91d0", "--persona", data / "persona-v2",
                 "--ledger", data / "official-val-ledger-v2.json", "--count", 120,
                 "--answer-thinking", "--answer-max-tokens", 8192, "--concurrency", 1]
    elif panel == "travel":
        from travel_panels import DATA_PATH

        runner, venv = "official_memoryarena_travel", "omni-venv"
        deps = ["arena-deps"]
        arms = ("long_context", "best-memory-hybrid")
        opts += ["--upstream", up / "MemoryArena", "--panel", receipts / "memoryarena-travel-panels-v1.json",
                 "--dataset", root / DATA_PATH,
                 "--memory-profile", "recommended"]
    elif panel == "alfworld":
        runner = "official_alfworld"
        deps = ["dbbench-skillnudge-deps"]
        arms = (alfworld_baseline or arms[0], "best_memory")
        worker = assets / "alfworld-native-python39"
        opts += ["--agentbench", up / "AgentMemoryBench", "--worker-python", worker / "venv/bin/python",
                 "--worker-root", worker / "worker",
                 "--assets-manifest", assets / "alfworld-build-native-v2/assets-manifest.json",
                 "--split", "train_valid", "--count", TIERS["dev-pool"][panel], "--seed", "alfworld-online-v1",
                 "--memory-profile", "recommended", "--baseline", arms[0]]
    elif panel == "db":
        runner, venv = "official_dbbench", "dbbench-venv"
        deps = ["dbbench-skillnudge-deps", "product-e5-deps"]
        if shared_auxiliary:
            arms = ("skill_nudge_stream_icl", "best_memory")
        opts += ["--agentbench", up / "AgentMemoryBench", "--dataset", data / "agentbench-db-native/standard.jsonl",
                 "--panel", receipts / "agentbench-db-panel-v1.json",
                 "--image", "sha256:95f1309164f3465ca13aa0094587ee7322877800e801bb8430ac599ed803fb63",
                 "--memory-profile", "recommended", "--baseline", arms[0]]
    elif panel == "os":
        runner, venv = "official_os_interaction", "dbbench-venv"
        deps = ["dbbench-skillnudge-deps", "product-e5-deps"]
        if shared_auxiliary:
            arms = ("skill_nudge_stream_icl", "best_memory")
        opts = ["--agentbench", up / "AgentMemoryBench-os-9dfda8de", "--panel", receipts / "agentbench-os-panels-v1.json",
                "--memory-profile", "recommended", "--embedding-dir", embedding, "--split", "dev"]
    else:
        raise ValueError("Unknown native panel")
    cmd = [root / venv / "bin/python", "-u", f"benchmarks/{runner}.py", *opts]
    pythonpath = os.pathsep.join([
        "src", "benchmarks", str(Path(__file__).resolve().parents[2] / "vfs" / "python" / "src"),
        *(str(root / d) for d in deps),
    ])
    return list(map(str, cmd)), pythonpath, arms


def coverage(path, dataset, panels, *, message_hits=None):
    """先完成 SDK 召回，再在独立步骤读取标注。未标注题不计入命中分母。"""
    from omni_dialogue import cases
    from omni_evidence_diagnostics import count_messages, marked_longmem_messages
    from screen_sampling_audit import verify_dialogue_draw

    raw, data = path.read_bytes(), dataset.read_bytes()
    d = json.loads(raw)
    p = d["protocol"]
    s = p["screening"]
    keys = {(r["case"], r["index"]) for r in d["rows"]}
    if (p["split"] != "dev" or p["evaluation"]["track"] != "development" or not s["evidence_only"]
            or s["formal"] or p["kind"] != s["panel"] or p["kind"] not in DIALOGUE
            or sha256(data).hexdigest() != p["dataset"] or fingerprint(s["units"]) != s["units_sha256"]
            or len(keys) != len(d["rows"]) or len(keys) != TIERS[s["tier"]][s["panel"]]
            or keys != set(map(tuple, s["units"]))):
        raise ValueError("Offline receipt differs from development selection or dataset")
    source = json.loads(data)
    verify_dialogue_draw(p, panels, cases(p["kind"], source))
    locomo = s["panel"] == "locomo"
    selected = {case for case, _ in keys}
    id_key = "sample_id" if locomo else "question_id"
    by_id = {c[id_key]: c for c in source if c[id_key] in selected}
    histories = {case: history for case, history, _ in cases(p["kind"], by_id.values())}
    sources = {case: {r[1]: r[4] for r in history} for case, history in histories.items()}
    if locomo:
        expected = {(c["sample_id"], str(i)): set(q["evidence"]) for c in source
                    for i, q in enumerate(c["qa"]) if q["category"] in (1, 2, 3, 4)}
    else:
        expected = {(c["question_id"], "0"): set(c["answer_session_ids"]) for c in source}
    messages = Counter()
    pairs, delivered = [], []
    for row in d["rows"]:
        if set(row["arms"]) != {PRODUCT} or set(row["arms"][PRODUCT]) & {"error", "answer", "correct"}:
            raise ValueError("Expected only successful offline SDK retrievals")
        arm = row["arms"][PRODUCT]
        history = histories[row["case"]]
        refs = arm["evidence"]
        delivered.append((row["case"], row["index"], refs, arm["evidence_ranges"], arm["context_sha256"]))
        gold = expected[row["case"], str(row["index"])]
        got = set(refs) if locomo else {ref.rsplit(":", 2)[0] for ref in refs}
        marked = gold if locomo else marked_longmem_messages(by_id[row["case"]], history)
        hits = count_messages(messages, history, marked, arm, p["budget"], preserve_order=True,
                              all_sources=None if locomo else bool(gold) and gold <= got)
        verify_source_selection(arm, row["case"], sources[row["case"]], p["evaluation"]["config"])
        # 没有可定位标注与命中零条是不同的分母。逐题引用只保留在复核进程内。
        if message_hits is not None and hits is not None:
            message_hits[row["case"], row["index"]] = (marked, hits)
        if gold:
            pairs.append((gold, got))
    return {**passage_counts(path, d), "tier": s["tier"], "panel": s["panel"],
            "units_sha256": s["units_sha256"], "formal": False,
            "receipt_sha256": sha256(raw).hexdigest(), "config_sha256": p["evaluation"]["config_sha256"],
            "delivery_sha256": fingerprint(sorted(delivered)), "message_coverage": messages,
            "answer_judge_calls": 0, "attempted": len(d["rows"]), "annotated": len(pairs),
            "unit": "message" if locomo else "session", "any": sum(bool(g & a) for g, a in pairs),
            "all": sum(g <= a for g, a in pairs)}


def mab_coverage(path, panel, cmd):
    """在原生环境按冻结抽样和官方分块重建离线交付，不把无判分的回执登记为对照。"""
    from itertools import groupby
    from operator import itemgetter

    from merge_memoryagentbench_shards import verified_inputs, verify_context
    from official_memoryagentbench import official_conversation

    raw = path.read_bytes()
    doc = json.loads(raw)
    p, rows = doc["protocol"], doc["rows"]
    screen = p["screening"]
    _, manifest = read_manifest(panel, cmd)
    frozen = json.loads(manifest)
    units = [[r["case"], r["index"]] for r in rows]
    selected = set(map(tuple, units))
    if (p["split"] != "dev" or p["evaluation"]["track"] != "development" or screen["formal"]
            or not screen["evidence_only"] or screen["panel"] != panel or screen["units"] != units
            or len(rows) != TIERS[screen["tier"]][panel] or len(selected) != len(rows)
            or fingerprint(units) != screen["units_sha256"] or p["arms"] != [PRODUCT]
            or p["panel_sha"] != sha256(manifest).hexdigest() or p["dataset"] != frozen["dataset"]
            or p["config"] != frozen["config"] or p["questions"] != len(rows)
            or [u for u in frozen["panels"]["dev"] if tuple(u) in selected] != units):
        raise ValueError("Offline receipt differs from the registered development inputs")
    config, cases, official = verified_inputs(p, *(Path(cmd[cmd.index(flag) + 1])
                                                 for flag in ("--upstream", "--config", "--dataset")))
    delivered = []
    for case, group in groupby(rows, key=itemgetter("case")):
        chunks, _, _ = official_conversation(*official[:2], config, cases[case])
        sources = {str(i): chunk for i, chunk in enumerate(chunks)}
        for row in group:
            arm = row["arms"][PRODUCT]
            if (set(row["arms"]) != {PRODUCT} or arm["answer_calls"] or arm["judge_calls"]
                    or set(arm) & {"error", "answer", "correct", "score"}):
                raise ValueError("Expected only successful offline SDK retrievals")
            verify_context(arm, chunks, p["budget"], p["limit"])
            verify_source_selection(arm, case, sources, p["evaluation"]["config"])
            delivered.append((case, row["index"], arm["evidence"], arm["evidence_ranges"], arm["context_sha256"]))
    return {**passage_counts(path, doc), "tier": screen["tier"], "panel": panel, "formal": False,
            "rotation": screen["rotation"],
            "receipt_sha256": sha256(raw).hexdigest(), "config_sha256": p["evaluation"]["config_sha256"],
            "units_sha256": screen["units_sha256"], "delivery_sha256": fingerprint(delivered),
            "answer_judge_calls": 0, "attempted": len(rows), "groups": len({k.split(":", 1)[0] for k, _ in units})}


def verify_runtime(panel, protocol, runtime):
    """把原生入口实际使用的字段与启动时冻结的配置比对，不能仅信任回执自报的配置摘要。"""
    if panel in MAB and protocol["panel_sha"] != MAB[panel][2]:
        raise ValueError("Different registered MemoryAgentBench panel")
    endpoint = "base_url"
    if panel in ("persona", "alfworld"):
        endpoint = "model_endpoint"
    elif panel in (*ARENA, "travel"):
        endpoint = "endpoint"
    environment = "execution_environment" if panel in (*MAB, "persona", "alfworld") else "environment"
    prefix = {"shopping": "memory_", "search": "candidate_"}.get(panel, "")
    model = protocol["model"]["model"] if panel in ("db", "os") else protocol["model"]
    expected = runtime["evaluation"]
    if (published := runtime.get("published_control")) is not None and (
        protocol.get("published_replay") != published or protocol["profiles"][0] != published["profile"]
    ):
        raise ValueError("Native panel differs from the frozen published control")
    if protocol.get("generation_gate") != runtime.get("generation_gate"):
        raise ValueError("Native panel differs from the frozen generation gate")
    if panel in DIALOGUE and bool(protocol.get("native_answer_archive")) != runtime.get("archive_for_native_answers", False):
        raise ValueError("Native dialogue panel differs from the frozen context archive mode")
    if panel in DIALOGUE and protocol.get("screening", {}).get("development_prefix") != runtime.get(
        "development_prefix"
    ):
        raise ValueError("Native dialogue panel differs from the frozen development prefix")
    if panel in DIALOGUE and protocol.get("history_jobs", 1) != runtime.get("history_jobs", 1):
        raise ValueError("Native panel differs from the frozen history concurrency")
    if panel in MAB and protocol.get("answer_jobs", 1) != runtime.get("mab_answer_jobs", 1):
        raise ValueError("Native panel differs from the frozen answer concurrency")
    if panel in DIALOGUE and bool(protocol.get("screening", {}).get("all_development_histories")) != runtime.get(
        "all_development_histories", False,
    ):
        raise ValueError("Native panel differs from the requested development history scope")
    if panel == "alfworld" and "alfworld_baseline" in runtime and protocol["baseline"] != runtime["alfworld_baseline"]:
        raise ValueError("Native ALFWorld control differs from the frozen baseline")
    if panel in ("db", "os") and (baseline := runtime.get(f"{panel}_baseline")) and protocol["baseline"] != baseline:
        raise ValueError("Native action panel differs from the frozen shared baseline")
    if panel in FACTCON_PANELS and protocol.get("agentmemory", {}).get("shared_runtime") != runtime.get("factcon_agentmemory"):
        raise ValueError("Native FactCon control differs from the frozen agentmemory runtime")
    native_transport = protocol.get("candidate_transport", {}).get("mode", "sdk")
    if native_transport != runtime.get("candidate_transport", "sdk"):
        raise ValueError("Native panel differs from the frozen candidate transport")
    if panel == "shopping" and bool(protocol.get("receipt_comparison")) != runtime.get("shopping_compare_receipts", False):
        raise ValueError("Shopping receipt injection differs from the frozen comparison")
    if panel == "shopping" and (protocol.get("episode_memory_writes") == "batch") != runtime.get(
        "shopping_batch_episode_memory", False,
    ):
        raise ValueError("Shopping episode writes differ from the frozen protocol")
    config = expected["config"]
    offline = protocol.get("screening", {}).get("evidence_only", False)
    if offline:
        if (panel not in (*DIALOGUE, *MAB) or protocol["arms" if panel in MAB else "profiles"] != [PRODUCT]
                or (panel in DIALOGUE and protocol["published_replay"] is not None)
                or protocol[endpoint] is not None or runtime["endpoint_sha256"] is not None):
            raise ValueError("Offline evidence checks cannot use external controls or a model endpoint")
    elif not protocol[endpoint] or sha256(protocol[endpoint].encode()).hexdigest() != runtime["endpoint_sha256"]:
        raise ValueError("Different model endpoint")
    if (protocol["evaluation"] != expected or fingerprint(config) != expected["config_sha256"]
            or model != config["model"] or protocol[prefix + "budget"] != config["budget_chars"]
            or protocol[prefix + "limit"] != config["limit"]
            or protocol[environment]["host"] != runtime["host"]):
        raise ValueError("Native panel differs from the frozen SDK, model, host or memory budget")


def validation_inputs(args, panels, *, public=None):
    """验证前复核开发批。最终测试还要复核同版验证批及其与开发批的关联。"""
    directory = args.test_from if public else args.validation_from
    phase = "validation" if public else "public"
    raw = (directory / "summary.json").read_bytes()
    run = json.loads(raw)
    if (run["tier"] != "full" or run["phase"] != phase or run["commit"] != args.commit
            or run["runtime"] != args.runtime or run["failures"]
            or set(run["panels"]) != set(run["results"]) or len(run["panels"]) != len(run["results"])
            or not set(panels) <= run["results"].keys()):
        raise ValueError("Expected a complete preceding Full phase on the frozen runtime")
    if public and run["preceding"]["summary_sha256"] != public["summary_sha256"]:
        raise ValueError("Validation did not use this public run")
    hashes = {}
    for panel in panels:
        cmd, _, arms = native(panel, args.root)
        full_options(cmd, panel, argparse.Namespace(root=args.root, test_from=None,
                                                   validation_from=args.validation_from if public else None))
        path = directory / f"{panel}.json"
        parent = public["receipts"][panel] if public else None
        if public and run["preceding"]["receipts"][panel] != parent:
            raise ValueError("Validation used a different public receipt")
        stats = full_receipt(path, panel, arms, args.commit, cmd, preceding_sha=parent,
                             exposure=run["preceding"]["exposure"][panel] if public else None,
                             configured_contract=args.runtime["evaluation"] if args.candidate_selection else None)
        data = path.read_bytes()
        if (stats != {k: v for k, v in run["results"][panel].items() if k != "elapsed_seconds"}
                or sha256(data).hexdigest() != stats["receipt_sha256"]):
            raise ValueError(f"Preceding Full receipt differs from summary for {panel}")
        verify_runtime(panel, json.loads(data)["protocol"], args.runtime)
        hashes[panel] = stats["receipt_sha256"]
    result = {"summary_sha256": sha256(raw).hexdigest(), "receipts": hashes}
    if public:
        result["public"] = public
    return result


def execute(panel, args, key, plan):
    """每个原生入口独立进程和回执，保留失败，未完成不签发可复用记录。"""
    cmd, pythonpath, arms = plan
    if panel in MAB and Path(cmd[cmd.index("--panels") + 1]).exists():
        read_manifest(panel, cmd)
    output = args.output / f"{panel}.json"
    cmd.extend(["--model", MODEL, "--output", str(output)])
    if args.candidate_selection:
        if panel in (*INTERACTIVE, "travel", "search", "shopping"):
            cmd[cmd.index("--memory-profile") + 1] = candidate.CONFIGURED
        for name in ("candidate_preset", "candidate_factory", "candidate_config", "candidate_runtime"):
            if getattr(args, name) is not None:
                cmd.extend(["--" + name.replace("_", "-"), str(getattr(args, name))])
    if args.travel_hy_memory_url:
        cmd.extend(["--hy-memory-url", args.travel_hy_memory_url])
    if args.travel_serial_arms:
        cmd.append("--serial-arms")
    if args.travel_no_agent_thinking:
        cmd.append("--no-agent-thinking")
    if getattr(args, "travel_retry_empty_length", False):
        cmd.append("--retry-empty-length")
    if args.travel_agent_timeout_seconds is not None:
        cmd.extend(["--agent-timeout-seconds", str(args.travel_agent_timeout_seconds)])
    if (memory_timeout := getattr(args, "travel_memory_timeout_seconds", None)) is not None:
        cmd.extend(["--memory-timeout-seconds", str(memory_timeout)])
    if args.travel_final_response_step:
        cmd.append("--final-response-step")
    if getattr(args, "travel_validation_probe", False):
        from travel_panels import ITINERARY_MANIFEST, ITINERARY_SEED

        cmd[cmd.index("--panel") + 1] = str(args.root / "receipts" / ITINERARY_MANIFEST)
        cmd.extend(["--seed", ITINERARY_SEED, "--split", "validation", "--validation-probe"])
    if args.arena_background:
        cmd.append("--arena-background")
    if args.auxiliary_config:
        if panel != "search":
            cmd[cmd.index("--embedding-dir") + 1] = str(args.output / "auxiliary")
        cmd.append("--shared-auxiliary")
    if args.generation_gate:
        cmd.extend(["--generation-gate", str(args.generation_gate)])
    if args.archive_for_native_answers:
        cmd.append("--archive-for-native-answers")
    if (retry := getattr(args, "candidate_json_retry_max_tokens", None)) is not None:
        cmd.extend(["--candidate-json-retry-max-tokens", str(retry)])
    if getattr(args, "development_prefix", None) is not None:
        cmd.extend(["--development-prefix", str(args.development_prefix)])
    if panel in DIALOGUE and args.history_jobs > 1:
        cmd.extend(["--history-jobs", str(args.history_jobs)])
    if panel in MAB and args.mab_answer_jobs > 1:
        cmd.extend(["--answer-jobs", str(args.mab_answer_jobs)])
    if panel == "locomo" and getattr(args, "all_development_histories", False):
        at = cmd.index("--count")
        del cmd[at:at + 2]
        cmd[cmd.index("--panels") + 1] = str(args.output / "locomo-public-histories.json")
        cmd.append("--all-development-histories")
    if args.factcon_agentmemory_runtime:
        cmd.extend(["--factcon-agentmemory-runtime", str(args.factcon_agentmemory_runtime)])
        if args.factcon_control_from:
            cmd.extend(["--shared-agentmemory-control", str(args.factcon_control_from / output.name)])
    if args.candidate_http:
        cmd.append("--candidate-http")
    if args.local_archive:
        cmd.append("--local-archive")
    if args.tier == "full":
        full_options(cmd, panel, args)
    elif panel == "shopping":
        cmd.extend(["--screen-groups", str(TIERS[args.tier][panel])])
        if args.shopping_compare_receipts:
            cmd.append("--compare-receipts")
        if args.shopping_batch_episode_memory:
            cmd.append("--batch-episode-memory")
    else:
        if panel in ("db", "os", "search"):
            read_manifest(panel, cmd)
        elif panel == "alfworld":
            alfworld_manifest(cmd, "train_valid")
        cmd.extend(["--screen", args.tier, "--rotation", args.rotation])
        if panel in MAB:
            cmd.extend(["--screen-panel", panel])
        if panel in PASSAGE_CACHE_PANELS and not args.no_passage_cache and (
            not args.candidate_selection or args.reuse_candidate_passages
        ):
            cmd.extend(["--passage-cache", str(args.root / "receipts/development-passages")])
    if args.evidence_only:
        cmd.append("--evidence-only")
    else:
        cmd.extend(["--base-url", args.base_url])
    if args.session_order:
        cmd.append("--session-order")
    if args.pair_events:
        cmd.append("--pair-events")
    if args.evidence_plugin:
        cmd.extend(["--evidence-plugin", args.evidence_plugin])
    if args.resume_travel_from:
        cmd.extend(["--resume-travel-from", str(args.resume_travel_from / "travel.json")])
    if args.tier != "full" and not args.evidence_only and not args.candidate_selection and not args.published_control:
        controls = args.root / "receipts/development-controls"
        controls.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not args.fresh_controls:
            source = args.reuse_from / output.name if args.reuse_from else controls
            cmd.extend(["--reuse-control", str(source)])
    if args.fast_from or args.compare_from:
        source = (args.fast_from or args.compare_from) / output.name
        cmd.extend(["--fast-from" if args.fast_from else "--compare-from", str(source)])
    if args.save_snapshots:
        cmd.append("--save-snapshots")
    if args.candidate_selection:
        pythonpath += os.pathsep + str(Path(__file__).resolve().parents[1])
    env = dict(os.environ, PYTHONPATH=pythonpath, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", TOKENIZERS_PARALLELISM="false",
               NLTK_DATA=str(args.root / "nltk-memoryagentbench"),
               TIKTOKEN_CACHE_DIR=str(args.root / "assets/tiktoken"), BEST_MEMORY_API_KEY=key)
    start = time.monotonic()
    # full_options 可能切换数据集和分区，完成装配后再展示实际命令对应的参数。
    print(f"\n[{panel}] " + "\n  ".join(panel_plan(panel, cmd, arms, args)), flush=True)
    with output.with_suffix(".log").open("xb") as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, stdin=subprocess.DEVNULL, check=True)
    receipt = output.read_bytes()
    document = json.loads(receipt)
    verify_runtime(panel, document["protocol"], args.runtime)
    if args.tier == "full":
        previous = args.preceding["receipts"][panel] if args.validation_from else None
        history = args.preceding["exposure"].get(panel) if args.validation_from else None
        configured_contract = args.runtime["evaluation"] if args.candidate_selection else None
        stats = full_receipt(output, panel, arms, args.commit, cmd, preceding_sha=previous, exposure=history,
                             configured_contract=configured_contract)
    elif args.evidence_only and panel in MAB:
        # 官方分块依赖与调度进程隔离。只读原件重新抽样和渲染，核对结算前后的同一份字节。
        audit = [cmd[0], "benchmarks/replay_screen_grades.py", "--evidence-only", "--root", args.root,
                 "--run-dir", args.output, "--panel", panel]
        with output.with_suffix(".log").open("ab") as log:
            stats = json.loads(subprocess.check_output(audit, stderr=log, env=env, stdin=subprocess.DEVNULL))
        if (stats["receipt_sha256"] != sha256(receipt).hexdigest()
                or (stats["tier"], stats["rotation"]) != (args.tier, args.rotation)):
            raise ValueError("Different offline receipt or development batch")
    elif args.archive_for_native_answers:
        stats = {"native_answer_archive": True, "receipt_sha256": sha256(receipt).hexdigest(),
                 "attempted": len(document["rows"])}
    elif args.evidence_only:
        stats = coverage(output, Path(cmd[cmd.index("--dataset") + 1]), Path(cmd[cmd.index("--panels") + 1]))
    elif panel == "shopping":
        from official_memoryarena_shopping import summarize as shopping_summary
        from prepare_memoryarena_shopping_panel import select_groups

        raw = Path(cmd[cmd.index("--panel") + 1]).read_bytes()
        groups = select_groups(json.loads(raw), "dev", screen_groups=TIERS[args.tier][panel])
        shopping = shopping_summary(document["rows"], arms)
        if (document["protocol"]["panel_sha256"] != sha256(raw).hexdigest()
                or [r["id"] for r in document["rows"]] != [group["id"] for group in groups]
                or shopping != document["summary"]):
            raise ValueError("Shopping receipt differs from the selected complete groups")
        total, valid = len(groups), shopping["valid_groups"]
        stats = {"receipt_sha256": sha256(receipt).hexdigest(), "shopping_metrics": shopping,
                 "attempted": total, "valid": valid, "failed": total - valid}
    else:
        stats = summarize(output, *arms)
    if panel == "alfworld" and "answer_transport_sha" in document["protocol"]:
        from official_alfworld import answer_generation_report

        stats["native_generation"] = answer_generation_report(document["rows"], document["protocol"]["parameters"])
    if panel == "alfworld" and any("execution_receipts" in row for row in document["rows"]):
        stats["execution_receipts"] = sum(row["execution_receipts"] for row in document["rows"])
    if args.auxiliary_config and panel in DIALOGUE:
        audit = [cmd[0], "-P", "benchmarks/replay_omni_contexts.py", "--configured-development",
                 "--receipt", str(output)]
        for option in ("--panels", "--dataset", "--omni"):
            audit.extend([option, cmd[cmd.index(option) + 1]])
        if "--published-archive" in cmd:
            audit.extend(["--archive", cmd[cmd.index("--published-archive") + 1]])
        audit_env = {name: value for name, value in env.items() if name != "BEST_MEMORY_API_KEY"}
        with output.with_suffix(".log").open("ab") as log:
            review = json.loads(subprocess.check_output(audit, stderr=log, env=audit_env, stdin=subprocess.DEVNULL))
        if review["receipt_sha256"] != stats["receipt_sha256"] or "auxiliary_verified_roles" not in review:
            raise ValueError("Shared dialogue review differs from the evaluated receipt")
        if args.archive_for_native_answers:
            prepared = review["verified_archived_contexts"]
            if (review["valid"] or review["verified_grades"] or review["verified_contexts"] != prepared
                    or not 0 <= prepared <= stats["attempted"]):
                raise ValueError("Context archive review contains paired grades or inconsistent contexts")
            stats.update(prepared=prepared, failed=stats["attempted"] - prepared)
        elif review["valid"] != stats["valid"]:
            raise ValueError("Shared dialogue review changed the paired denominator")
        stats["dialogue_review"] = review
        write_json(output.with_suffix(".native-review.json"), review)
    elif args.auxiliary_config:
        from auxiliary_models import auxiliary_receipt_summary

        manifest = args.output / "auxiliary/manifest.json"
        model_spec, stats["auxiliary_receipts"] = auxiliary_receipt_summary(
            manifest, document, arms[1], travel=panel == "travel",
        )
    if args.factcon_agentmemory_runtime:
        from factcon_agentmemory import receipt_summary

        stats["baseline_auxiliary_receipts"] = receipt_summary(args.output, document)
    if args.auxiliary_config and panel == "travel":
        from official_memoryarena_travel import agent_generation_settings, audit_agent_generation

        if bool(document["protocol"].get("validation_probe")) != args.travel_validation_probe:
            raise ValueError("Travel validation scope differs from the frozen evaluation")
        generation = document["generation_audit"]
        settings = document["protocol"]["generation"]["agent"]
        final_response = document["protocol"].get("agent_final_response")
        thinking = not args.travel_no_agent_thinking
        development_run = document["protocol"]["split"] == "dev"
        parallel = bool(development_run and args.travel_hy_memory_url and args.generation_gate
                        and args.local_archive and not args.travel_serial_arms)
        expected_settings = agent_generation_settings(
            thinking=thinking, development=development_run, timeout=args.travel_agent_timeout_seconds,
            retry_empty_length=getattr(args, "travel_retry_empty_length", False),
        )
        if (settings != expected_settings
                or document["protocol"].get("memory_timeout_seconds") != getattr(args, "travel_memory_timeout_seconds", None)
                or document["protocol"].get("arm_execution") != ("isolated-processes" if parallel else None)):
            raise ValueError("Travel execution policy differs from the scheduled run")
        if bool(final_response) != args.travel_final_response_step or set(generation) != set(arms):
            raise ValueError("Travel generation differs from the frozen client contract")
        if final_response:
            stats["evaluation_scope"] = "travel_final_response_diagnostic"
        stats["native_generation"] = {
            name: audit_agent_generation(calls, settings, MODEL) for name, calls in generation.items()
        }
    if args.auxiliary_config and panel in INTERACTIVE:
        calls = [call for row in document["rows"] for call in (
            *row["arms"][arms[0]]["memory_generation"], *row["baseline_formation_generation"],
        )]
        if any(call["model"] != MODEL or call.get("response_model", MODEL) != MODEL
               or call["maximum_tokens"] != FORMATION_MAX_TOKENS or call["temperature"] != 0
               or call["thinking"] is not False for call in calls):
            raise ValueError("Native SkillNudge generation differs from the shared model contract")
        stats["baseline_memory_generation"] = {"requests": len(calls),
                                               "verified": sum(call["verified_response"] for call in calls)}
        if document["protocol"]["baseline_auxiliary_roles"]:
            online = [event for row in document["rows"] for event in row["arms"][arms[0]]["auxiliary_audit"]]
            formation = [event for row in document["rows"] for event in row["baseline_formation_auxiliary_audit"]]
            if model_spec.verified_roles(online + formation) - {"embedding"}:
                raise ValueError("Unexpected native streamICL auxiliary role")
            stats["baseline_auxiliary_receipts"] = {
                "formation_requests": len(formation), "indexed": sum(event["indexed"] for event in formation),
                "online_requests": len(online), "retrieved": sum(event["retrieved"] for event in online),
                "injected_games" if panel == "alfworld" else "injected_episodes":
                    sum(row["arms"][arms[0]]["initial_memory_chars"] > 0 for row in document["rows"]),
            }
    if args.auxiliary_config and panel in ("db", "os"):
        parameters = document["protocol"]["model"]
        stats["native_generation"] = {}
        for name in arms:
            calls = [call for row in document["rows"] for call in row["arms"][name]["answer_generation"]]
            expected = {"model": MODEL, "maximum_tokens": parameters["max_tokens"],
                        "temperature": parameters["temperature"],
                        "thinking": parameters["extra_body"]["chat_template_kwargs"]["enable_thinking"]}
            if (len(calls) != sum(row["arms"][name]["answer_calls"] for row in document["rows"])
                    or any(any(call[k] != v for k, v in expected.items()) or call.get("response_model", MODEL) != MODEL
                           for call in calls)):
                raise ValueError("Native answer receipts differ from the frozen model contract")
            stats["native_generation"][name] = {
                "requests": len(calls), "verified": sum(call["verified_response"] for call in calls),
            }
        for phase, calls in (
            ("recall", [call for row in document["rows"] for call in row["arms"][arms[1]]["recall_generation"]]),
            ("formation", [call for row in document["rows"] for call in row["formation_generation"]]),
        ):
            if any(call["model"] != MODEL or call.get("response_model", MODEL) != MODEL
                   or call["max_tokens"] != FORMATION_MAX_TOKENS or call["temperature"] != 0
                   or call["thinking"] is not False for call in calls):
                raise ValueError("Native SDK requests differ from the frozen model contract")
            stats["native_generation"][phase] = {
                "requests": len(calls), "verified": sum(call["verified_response"] for call in calls),
            }
    if args.travel_hy_memory_url:
        from paired_round_report import paired

        external = document["external_memory_receipt"]
        archive = Path(external["path"]).read_bytes()
        if sha256(archive).hexdigest() != external["sha256"]:
            raise ValueError("Different Hy-Memory auxiliary and generation receipt")
        calls = json.loads(archive)
        roles = model_spec.verified_roles(calls["auxiliary"])
        policy = document["protocol"]["external_memory"]["generation"]
        if any(call["model"] != MODEL or any(call[key] != value for key, value in policy.items())
               for call in calls["generation"]):
            raise ValueError("Hy-Memory generation differs from the frozen policy")
        verified_generation = sum(call["verified_response"] and call.get("response_model") == MODEL
                                  for call in calls["generation"])
        errors = [event["errors"] for events in calls["histories"].values() for event in events
                  if "errors" in event and event["errors"]]
        stats["external_comparison"] = {
            "name": arms[0], "paired": paired(document["rows"], *arms), "auxiliary_roles": sorted(roles),
            "generation_requests": len(calls["generation"]), "verified_generation": verified_generation,
            "recall_errors": errors, "receipt_sha256": external["sha256"],
        }
    if args.candidate_selection and args.tier != "full":
        if panel == "shopping":
            document = {**document, "rows": [row["arms"][arms[1]] for row in document["rows"]]}
        stats.update(candidate.assembly_stats(document))
    if args.tier != "full" and args.auxiliary_config and (
        panel in DIALOGUE or args.factcon_agentmemory_runtime or (panel in MAB and args.save_snapshots)
    ):
        mode = args.runtime.get("development_mode", "cold")
        if document["protocol"]["screening"].get("development_mode", "cold") != mode:
            raise ValueError("Wrong development execution mode")
        if not args.archive_for_native_answers and mode in ("cold", "snapshot") and stats["valid"]:
            write_json(output.with_suffix(".verified.json"), stats)
    stats["elapsed_seconds"] = round(time.monotonic() - start, 3)
    if (args.tier != "full" and not args.evidence_only and not args.experiment and not args.candidate_selection
            and not args.published_control and stats["valid"]
            and (panel not in ("travel", "os", "db", "alfworld") or not stats["failed"])):
        register_control(controls, output, stats, arms[0])
        if panel == "travel":
            from travel_panels import register_groups

            register_groups(controls, output)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tier", choices=(*DEVELOPMENT, "full"), default="l3")
    panel_names = dict.fromkeys((*ARENA, *(panel for tier in DEVELOPMENT for panel in TIERS[tier])))
    parser.add_argument("--panels", nargs="+", choices=tuple(panel_names))
    parser.add_argument("--validation-from", type=Path)
    parser.add_argument("--test-from", type=Path, help="Final travel test using the matching Full validation run")
    parser.add_argument("--persona-ledger", type=Path)
    parser.add_argument("--rotation", default=datetime.now(timezone.utc).strftime("%G-W%V"))
    parser.add_argument("--base-url", default=os.environ.get("MODEL_ENDPOINT"))
    parser.add_argument("--api-key", default=os.environ.pop("BEST_MEMORY_API_KEY", None),
                        help="在线答题密钥，优先于 BEST_MEMORY_API_KEY")
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--history-jobs", type=int, help="Parallel independent histories per gated dialogue panel")
    parser.add_argument("--mab-answer-jobs", type=int, choices=range(1, 33), default=1,
                        help="Concurrent questions after recall on gated binary MemoryAgentBench development panels")
    parser.add_argument("--development-prefix", type=int,
                        help="Archive the first N units of a frozen dialogue development pool")
    parser.add_argument("--dialogue-budget", type=int,
                        help="Character budget for a native dialogue context archive")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--fast-from", type=Path)
    controls.add_argument("--compare-from", type=Path)
    controls.add_argument("--save-snapshots", action="store_true")
    controls.add_argument("--reuse-from", type=Path)
    controls.add_argument("--factcon-control-from", type=Path,
                          help="Use verified shared native agentmemory results from the same development run")
    controls.add_argument("--fresh-controls", action="store_true",
                          help="Recompute and register development controls without reading the cache")
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument("--session-order", action="store_true",
                            help="Development only. Pair via --reuse-from, or use --evidence-only")
    experiment.add_argument("--pair-events", action="store_true",
                            help="Pair explicit request/response sources on continuous development prefixes")
    experiment.add_argument("--evidence-plugin", choices=EVIDENCE_PROFILES,
                            help="Isolate one dialogue or MemoryAgentBench plugin offline, or pair via --reuse-from for "
                                 + ", ".join(PAIRED_EVIDENCE.values()))
    parser.add_argument("--evidence-only", action="store_true")
    parser.add_argument("--candidate-http", action="store_true", help="Use real loopback HTTP on configured Omni screens")
    parser.add_argument("--archive-for-native-answers", action="store_true",
                        help="Archive SDK dialogue contexts for a separate native comparison")
    candidate.add_json_retry_argument(parser)
    parser.add_argument("--auxiliary-config", type=Path, help="Shared remote embedding and reranker for supported development screens")
    parser.add_argument("--factcon-agentmemory-runtime", type=Path, help="Pair FactCon with isolated native agentmemory")
    parser.add_argument("--generation-gate", type=Path, help="Share host generation admission across supported native panels")
    parser.add_argument("--alfworld-baseline", choices=("stream_icl", "skill_nudge_stream_icl"),
                        help="Compare a native streamICL control using shared auxiliary models")
    parser.add_argument("--shopping-batch-episode-memory", action="store_true",
                        help="Submit one SDK observation batch per completed native Shopping episode")
    parser.add_argument("--shopping-compare-receipts", action="store_true",
                        help="Compare the same configured SDK with and without observed purchase receipts")
    parser.add_argument("--travel-hy-memory-url", type=worker_url, help="Dedicated pinned Hy-Memory worker for a native Travel pairing")
    parser.add_argument("--arena-background", action="store_true",
                        help="Submit raw memory immediately and use the SDK scheduler for Travel formation and indexing")
    parser.add_argument("--travel-serial-arms", action="store_true", help="Disable isolated parallel Travel arms")
    parser.add_argument("--travel-no-agent-thinking", action="store_true",
                        help="Run both shared-auxiliary Travel development agents without thinking")
    parser.add_argument("--travel-retry-empty-length", action="store_true",
                        help="Retry both Travel arms once after an empty response at the output limit")
    parser.add_argument("--travel-agent-timeout-seconds", type=int,
                        help="Use this per-request timeout for both agents in a shared Travel development pair")
    parser.add_argument("--travel-memory-timeout-seconds", type=int,
                        help="Use this per-request native memory HTTP timeout for both Travel development arms")
    parser.add_argument("--travel-final-response-step", action="store_true",
                        help="Travel development only. Reserve the last permitted step for a final response in both arms")
    parser.add_argument("--travel-validation-probe", action="store_true",
                        help="Use one new registered validation itinerary for the archived Travel closing-step pair")
    parser.add_argument("--published-control", choices=PUBLISHED_ARCHIVES,
                        help="Re-answer a pinned public LoCoMo or LongMemEval-S retrieval archive")
    parser.add_argument("--published-archive", type=Path, help="Local archive for --published-control")
    parser.add_argument("--all-development-histories", action="store_true",
                        help="Evaluate every eligible question in the original LoCoMo development histories")
    cache = parser.add_mutually_exclusive_group()
    cache.add_argument("--no-passage-cache", action="store_true", help="Recompute all passage embeddings")
    cache.add_argument("--reuse-candidate-passages", action="store_true",
                       help="Reuse exact E5 passage batches for a configured development candidate")
    parser.add_argument("--resume-travel-from", type=Path, help="Resume verified groups from an unfinished travel run")
    candidate.arguments(parser)
    parser.add_argument("--candidate-freeze", type=Path, help="Verified shared Advanced assembly manifest")
    args = parser.parse_args()
    # 直接运行调度器和通过 scripts/eval.py 运行时，主候选采用同一预设。
    if not (args.candidate_preset or args.candidate_factory or args.candidate_config or args.evidence_only
            or args.reuse_from or args.resume_travel_from or args.session_order or args.pair_events
            or args.evidence_plugin):
        args.candidate_preset = candidate.QWEN_PRESET.name
    if args.auxiliary_config and args.candidate_preset in (candidate.QWEN_PRESET.name, candidate.QWEN_PRESET.key):
        if args.candidate_config:
            parser.error("The shared Qwen preset requires a fixed SDK configuration")
        args.candidate_factory = candidate.SHARED_ADVANCED_FACTORY
        args.candidate_preset = None
    if args.candidate_freeze:
        os.environ[candidate.FREEZE_PATH] = str(args.candidate_freeze.expanduser().resolve(strict=True))
    if args.fast_from or args.compare_from or args.save_snapshots:
        allowed = FACTCON_PANELS if args.factcon_agentmemory_runtime else (
            DIALOGUE if args.fast_from else (*DIALOGUE, *MAB)
        )
        if (not args.auxiliary_config or args.tier == "full" or not args.panels or set(args.panels) - set(allowed)
                or not args.local_archive or args.evidence_only):
            parser.error("Use snapshots only for shared development dialogue or MemoryAgentBench panels")
    if args.factcon_agentmemory_runtime and (
        not args.panels or set(args.panels) - FACTCON_PANELS or not args.auxiliary_config
        or args.reuse_from or args.fresh_controls or args.evidence_only
    ):
        parser.error("Native agentmemory requires explicit online FactCon panels and fresh shared auxiliary evaluation")
    if args.factcon_control_from and (not args.factcon_agentmemory_runtime or args.tier == "full"):
        parser.error("FactCon control reuse requires the shared native runtime and a development tier")
    if args.alfworld_baseline and (args.panels != ["alfworld"] or not args.auxiliary_config):
        parser.error("The streamICL control requires the ALFWorld panel and shared auxiliary configuration")
    if args.all_development_histories and (
        args.panels != ["locomo"] or args.tier != "dev-pool" or not args.auxiliary_config
        or args.reuse_from or args.fast_from or (args.compare_from and not args.archive_for_native_answers)
    ):
        parser.error("Complete LoCoMo development histories require a fresh shared-model LoCoMo dev-pool")
    if args.travel_serial_arms and not args.travel_hy_memory_url:
        parser.error("Serial Travel arms require the Hy-Memory comparison")
    if args.travel_hy_memory_url and (args.panels != ["travel"] or not args.auxiliary_config):
        parser.error("Hy-Memory pairing requires the Travel panel and explicit shared auxiliary configuration")
    if args.arena_background and (args.panels != ["travel"] or args.tier not in DEVELOPMENT
                                  or not args.local_archive or not args.candidate_factory or args.reuse_from):
        parser.error("Background processing requires a fresh archived Travel development candidate factory")
    if args.travel_no_agent_thinking and (args.panels != ["travel"] or not args.auxiliary_config):
        parser.error("The Travel thinking ablation requires the Travel panel and shared auxiliary configuration")
    if args.travel_retry_empty_length and (args.panels != ["travel"] or not args.auxiliary_config):
        parser.error("Retrying empty length responses requires the Travel panel and shared auxiliary configuration")
    if args.travel_agent_timeout_seconds is not None and (
        args.travel_agent_timeout_seconds <= 0 or args.panels != ["travel"] or not args.auxiliary_config
        or args.tier not in DEVELOPMENT or args.travel_validation_probe
    ):
        parser.error("Travel Agent timeout requires a positive value and a shared-auxiliary development pair")
    if args.travel_memory_timeout_seconds is not None and (
        args.travel_memory_timeout_seconds <= 0 or not args.travel_hy_memory_url
        or args.tier not in DEVELOPMENT or args.travel_validation_probe
    ):
        parser.error("Travel memory timeout requires a positive value and a native Hy-Memory development pair")
    if args.travel_final_response_step and (not args.travel_hy_memory_url or not args.generation_gate
                                            or args.tier not in DEVELOPMENT or args.reuse_from or args.fresh_controls):
        parser.error("The Travel final-response ablation requires fresh Hy-Memory and a shared generation gate")
    if args.travel_validation_probe and (
        args.panels != ["travel"] or args.tier != "quick" or not args.travel_final_response_step
        or not args.candidate_factory or not args.local_archive or args.resume_travel_from
    ):
        parser.error("Travel validation probe requires a fresh quick closing-step pair and archived SDK factory")
    if args.generation_gate and (not args.panels
                                 or set(args.panels) - {*DIALOGUE, *MAB, *INTERACTIVE, "travel", "shopping", "search"}
                                 or (set(args.panels) & {*INTERACTIVE, "travel", "shopping"}
                                     and not args.auxiliary_config)
                                 or args.evidence_only or not (args.generation_gate / "limit").is_file()):
        parser.error("A generation gate requires supported online panels and auxiliary models")
    if args.mab_answer_jobs > 1 and (
        args.tier not in DEVELOPMENT or not args.generation_gate or args.evidence_only
        or not (set(args.panels or ()) & (MAB.keys() - {"infbench", "redial"}))
        or "infbench" in args.panels or "redial" in args.panels
    ):
        parser.error("Concurrent answers require a gated binary MemoryAgentBench development panel")
    frozen_shopping_full = (args.tier == "full" and args.panels == ["shopping"]
                            and candidate.active_freeze() is not None)
    if args.auxiliary_config and (
        (args.tier == "full" and not frozen_shopping_full) or not args.panels
        or set(args.panels) - {"travel", "shopping", "search", *INTERACTIVE, *DIALOGUE, *MAB}
        or args.candidate_http or args.evidence_only or not args.local_archive or args.reuse_candidate_passages
        or not args.candidate_factory
    ):
        parser.error("Shared auxiliary evaluation requires a persistent SDK factory on a supported online panel")
    try:
        args.candidate_selection = candidate.request(args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.archive_for_native_answers and (
        not args.panels or set(args.panels) - set(DIALOGUE) or args.tier not in DEVELOPMENT
        or not args.auxiliary_config or not args.candidate_selection or not args.local_archive
        or args.published_control or args.published_archive or args.fast_from
    ):
        parser.error("Native context archives require persistent shared-model development dialogue panels")
    if args.candidate_json_retry_max_tokens is not None and (
        not args.archive_for_native_answers or args.compare_from
    ):
        parser.error("Candidate JSON retries require live development dialogue context archiving")
    if args.development_prefix is not None and (
        not args.archive_for_native_answers or args.tier != "dev-pool" or len(args.panels or ()) != 1
        or args.all_development_histories
        or not 1 <= args.development_prefix <= TIERS["dev-pool"][args.panels[0]]
    ):
        parser.error("A dialogue prefix requires one frozen development pool and native context archiving")
    if args.dialogue_budget is not None and (
        not args.archive_for_native_answers or args.dialogue_budget < 1
    ):
        parser.error("An explicit dialogue budget requires native context archiving and a positive size")
    if args.tier in L2 and len(args.panels or ()) != 1:
        parser.error("L2 requires exactly one development panel via --panels")
    args.experiment = args.session_order or args.pair_events or args.evidence_plugin is not None
    if args.evidence_plugin and not args.evidence_only and args.evidence_plugin not in PAIRED_EVIDENCE.values():
        parser.error("Evidence plugin experiments require --evidence-only")
    if args.fresh_controls and (args.tier == "full" or args.evidence_only or args.experiment):
        parser.error("Fresh controls require a development answer run")
    parallel_dialogue = args.generation_gate and args.auxiliary_config and set(DIALOGUE).intersection(args.panels)
    if args.generation_gate:
        from speed_policy import LinuxHost, SpeedPolicy

        limits = SpeedPolicy.from_file(Path(__file__).with_name("speed_policy.toml")).settings
    if args.history_jobs is None:
        args.history_jobs = limits.normal[-1][0] if parallel_dialogue else 1
    if args.history_jobs < 1 or (args.history_jobs > 1 and not parallel_dialogue):
        parser.error("Parallel histories require gated dialogue panels with shared auxiliary models")
    if args.jobs < 1:
        parser.error("Supply a positive worker count")
    if not args.evidence_only and not args.base_url:
        parser.error("Answering requires a model endpoint")
    if args.test_from and (args.tier != "full" or not args.validation_from or args.panels != ["travel"]):
        parser.error("--test-from requires --tier full --panels travel --validation-from PUBLIC")
    if args.tier == "full":
        if args.evidence_only or args.reuse_from or args.experiment:
            parser.error("Full requires native paired execution without development controls")
        # Standard 沿用原生面板次序，日常 Quick 的耗时校准不改变 Full 的调度。
        available = VALIDATION if args.validation_from else (*TIERS["standard"], *ARENA)
    else:
        if args.validation_from or args.persona_ledger:
            parser.error("Development runs cannot override the history ledger or open validation data")
        available = tuple(TIERS[args.tier])
    # 全开发池默认只跑原有两套对话。其余长历史需明确选择，避免隐式新增上千题。
    panels = args.panels or (DIALOGUE if args.evidence_only or args.tier == "dev-pool" else
                             tuple(panel for panel in available if panel != "search" or args.tier == "full"))
    if args.reuse_candidate_passages and (not args.candidate_selection or args.tier == "full"
                                          or set(panels) - set(PASSAGE_CACHE_PANELS)):
        parser.error("Passage reuse requires a configured development dialogue, Persona or MemoryAgentBench panel")
    if args.shopping_compare_receipts and (panels != ["shopping"] or args.tier == "full"
                                           or not args.candidate_selection or not args.local_archive):
        parser.error("Receipt comparison requires a persistent configured Shopping development run")
    if args.shopping_batch_episode_memory and (panels != ["shopping"] or args.tier == "full"
                                                or not args.candidate_selection or args.shopping_compare_receipts):
        parser.error("Episode batching requires a configured Shopping development candidate against the native control")
    if args.candidate_http and (not args.candidate_selection or set(panels) - set(DIALOGUE)):
        parser.error("--candidate-http requires a configured LoCoMo or LongMemEval-S run")
    archive_panels = set(DIALOGUE) if args.tier == "full" and not frozen_shopping_full else {
        "persona", "travel", "search", "shopping", *INTERACTIVE, *DIALOGUE, *MAB,
    }
    if args.local_archive and (args.candidate_http or set(panels) - archive_panels):
        parser.error("Local persistent archives require a supported SDK panel")
    configured_full = bool(args.candidate_selection and args.tier == "full")
    if frozen_shopping_full and (not args.candidate_selection or not args.auxiliary_config
                                 or not args.generation_gate or args.published_control):
        parser.error("Frozen Shopping Full requires the official SDK, shared auxiliary models and generation receipts")
    if configured_full and not frozen_shopping_full and (not args.published_control or args.validation_from or not args.panels
                            or len(panels) != 1 or panels[0] not in DIALOGUE):
        parser.error("Configured Full requires one dialogue panel and a matching published archive")
    if (args.published_control is None) != (args.published_archive is None):
        parser.error("--published-control and --published-archive must be provided together")
    if args.published_control:
        spec = PUBLISHED_ARCHIVES[args.published_control]
        if (panels != [spec["kind"]] or (args.tier == "full" and not configured_full) or args.evidence_only
                or args.experiment or args.reuse_from or args.fresh_controls or not args.published_archive.is_file()):
            parser.error("Published controls require a local archive and one matching online dialogue panel")
    if {"search", "shopping"}.intersection(panels) and args.tier != "full" and not args.candidate_selection:
        parser.error("Search and Shopping development require a candidate configuration")
    if args.candidate_selection and (set(panels) - {"persona", "travel", "search", "shopping", *INTERACTIVE, *DIALOGUE, *MAB}
                                     or args.evidence_only
                                     or args.experiment or args.reuse_from or args.resume_travel_from):
        parser.error("Configured candidates require a fresh online control")
    if args.resume_travel_from and (
        panels != ["travel"] or args.tier == "full" or args.evidence_only
        or not (args.resume_travel_from / "travel.json").is_file()
    ):
        parser.error("Travel resume requires an unfinished online development travel run")
    if args.evidence_only and set(panels) - set((*DIALOGUE, *MAB)):
        parser.error("Evidence checks require dialogue or MemoryAgentBench panels")
    if args.evidence_plugin and set(panels) - set((*DIALOGUE, *MAB, *INTERACTIVE, "travel")):
        parser.error("The selected panel does not support SDK evidence experiments")
    if args.evidence_plugin in TRAVEL_FIELD_PROJECTIONS and panels != ["travel"]:
        parser.error("The field experiment requires the native travel source schema")
    if args.evidence_plugin == SESSION_TIMELINE and set(panels) - set(DIALOGUE):
        parser.error("Timeline evaluation requires native timestamped dialogue")
    if args.evidence_plugin and args.evidence_plugin not in WHOLE_EVIDENCE and set(panels) & set(INTERACTIVE):
        parser.error("Interactive trajectory replay requires complete source messages")
    if args.evidence_plugin and "travel" in panels and args.evidence_plugin not in TRAVEL_EVIDENCE:
        parser.error("The travel runner cannot verify the requested evidence plugin")
    if args.pair_events and set(panels) - set(INTERACTIVE):
        parser.error("Pairing requires continuous development panels with explicit tool links")
    if set(panels) - set(available):
        parser.error("Panel does not belong to the selected phase")
    if len(set(panels)) != len(panels) or (args.evidence_only and args.reuse_from):
        parser.error("Choose distinct panels without control reuse for offline diagnostics")
    if args.reuse_from and any(not (args.reuse_from / f"{panel}{suffix}").is_file()
                               for panel in panels for suffix in (".json", ".verified.json")):
        parser.error("Explicit reuse requires a verified control receipt for every selected panel")
    embedding_dir = args.root / "models/multilingual-e5-small"
    shared_manifest = None
    if args.auxiliary_config:
        from auxiliary_models import auxiliary_manifest

        shared_manifest = auxiliary_manifest(args.auxiliary_config)
    # 公开 Maasv 归档包含超过默认 48,000 字符的原样上下文，两侧使用既有复测预算。
    budget = args.dialogue_budget or (60000 if args.published_control == "maasv-public" else BUDGET)
    if args.candidate_selection:
        contract = candidate.evaluation(
            SimpleNamespace(model=MODEL, budget=budget, limit=LIMIT, embedding_dir=embedding_dir, base_url=args.base_url,
                            candidate_json_retry_max_tokens=args.candidate_json_retry_max_tokens),
            args.candidate_selection,
            embedding_sha256=sha256(shared_manifest).hexdigest() if shared_manifest is not None else None,
        )
    else:
        contract = evaluation(PRODUCT, MODEL, embedding_dir, budget, LIMIT)
    args.commit = contract["commit"]
    args.runtime = {"host": platform.node(),
                    "endpoint_sha256": None if args.evidence_only else sha256(args.base_url.encode()).hexdigest()}
    if args.generation_gate:
        from generation_gate import GenerationGate

        args.runtime["generation_gate"] = GenerationGate(args.generation_gate).identity
    if args.fast_from or args.compare_from or args.save_snapshots:
        args.runtime["development_mode"] = ("fast" if args.fast_from else "compare" if args.compare_from else "snapshot")
    if args.history_jobs > 1:
        args.runtime["history_jobs"] = args.history_jobs
    if args.mab_answer_jobs > 1:
        args.runtime["mab_answer_jobs"] = args.mab_answer_jobs
    if args.all_development_histories:
        args.runtime["all_development_histories"] = True
    if args.archive_for_native_answers:
        args.runtime["archive_for_native_answers"] = True
    if args.development_prefix is not None:
        args.runtime["development_prefix"] = args.development_prefix
    if args.alfworld_baseline:
        args.runtime["alfworld_baseline"] = args.alfworld_baseline
    if args.auxiliary_config:
        for panel in {"db", "os"}.intersection(panels):
            args.runtime[f"{panel}_baseline"] = "skill_nudge_stream_icl"
    if args.factcon_agentmemory_runtime:
        from factcon_agentmemory import contract as native_factcon_contract

        args.runtime["factcon_agentmemory"] = native_factcon_contract(args.factcon_agentmemory_runtime, shared_manifest)
    if args.published_control:
        adapter = Path(__file__).with_name("published_contexts.py")
        args.runtime["published_control"] = {
            "profile": args.published_control, "mode": "published-search-replay", **spec,
            "adapter_sha": sha256(adapter.read_bytes()).hexdigest(),
        }
    if args.candidate_http:
        args.runtime["candidate_transport"] = "loopback-http"
    if args.shopping_compare_receipts:
        args.runtime["shopping_compare_receipts"] = True
    if args.shopping_batch_episode_memory:
        args.runtime["shopping_batch_episode_memory"] = True

    paired_with = None
    if args.experiment and not args.evidence_only:
        from compare_screens import load_run, omitted_controls, read_panel

        if not args.reuse_from:
            parser.error("SDK experiments require --reuse-from with the matching recommended run")
        prior, paired_with = load_run(args.reuse_from)
        expected = dict(args.runtime, evaluation=development(contract, session_order=False))
        if (prior["runtime"] != expected or prior["tier"] != args.tier or prior["rotation"] != args.rotation
                or prior["jobs"] != args.jobs):
            parser.error("SDK experiments require the same revision, runtime, batch and schedule")
        omitted = omitted_controls(args.reuse_from, prior, list(panels), args.root)
        for panel in panels:
            arms = native(panel, args.root)[2]
            doc, _ = read_panel(args.reuse_from, prior, panel, arms)
            saved = args.reuse_from / f"{panel}.verified.json"
            cache = panel in PASSAGE_CACHE_PANELS and not args.no_passage_cache
            if (json.loads(saved.read_bytes()) != prior["results"][panel]
                    or not all(valid_arm(row["arms"][arms[0]]) for row in doc["rows"])
                    or bool(doc["protocol"]["screening"].get("passage_cache")) != cache):
                parser.error(f"Missing verified control or different passage cache for {panel}")
    args.runtime["evaluation"] = (contract if args.tier == "full" else
                                  dict(contract, track="development") if args.candidate_selection else
                                  development(contract, session_order=args.session_order, pairs=args.pair_events,
                                              evidence_plugin=args.evidence_plugin))
    phase = "public" if args.tier == "full" else "development"
    if args.validation_from:
        phase = "validation"
        args.preceding = validation_inputs(args, panels)
        if args.test_from:
            phase = "test"
            args.preceding = validation_inputs(args, panels, public=args.preceding)
    key = "" if args.evidence_only else args.api_key
    if key is None:
        # 统一入口通过匿名管道传递一行密钥，只有直接在终端输入时才需要关闭回显。
        key = getpass.getpass("Model API key: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\r\n")
    # 所有在线入口都使用 Bearer 头。先按 RFC 6750 校验格式，避免错误输入消耗整轮或登记留出。
    if not args.evidence_only and not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", key):
        parser.error("Invalid model bearer token format")
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    if shared_manifest is not None:
        manifest_dir = args.output / "auxiliary"
        manifest_dir.mkdir(mode=0o700)
        (manifest_dir / "manifest.json").write_bytes(shared_manifest)
    started = time.monotonic()
    results = {"tier": args.tier, "rotation": args.rotation, "formal": False, "panels": panels,
               "evidence_only": args.evidence_only, "jobs": args.jobs,
               "commit": args.commit, "runtime": args.runtime, "phase": phase,
               "started_at": datetime.now(timezone.utc).isoformat(), "results": {}, "failures": {}}
    if args.fresh_controls:
        results["fresh_controls"] = True
    if args.validation_from:
        from audit_native_overlap import group_exposure

        # 在前序原件和启动参数均通过后登记，防止验证失败、目录搬迁或并发复跑抹掉使用记录。
        args.preceding["exposure"] = {
            panel: group_exposure(panel, native(panel, args.root)[0], args.root / "receipts", register=True)
            for panel in panels if panel in ("math", "search")
        }
        if "travel" in panels:
            from audit_travel_coverage import register_itineraries

            manifest = args.root / "receipts/memoryarena-travel-panels-v2.json"
            args.preceding["exposure"]["travel"] = register_itineraries(args.root, phase, manifest, args.output)
        results["preceding"] = args.preceding
    if paired_with:
        results["paired_summary_sha256"] = paired_with
        if omitted:
            results["omitted_controls"] = omitted
    summary = args.output / "summary.json"
    summary.write_text(json.dumps(results, indent=2))
    plans = {panel: native(panel, args.root, configured=bool(args.candidate_selection),
                           published_control=args.published_control, published_archive=args.published_archive,
                           budget=budget, evidence_only=args.evidence_only,
                           alfworld_baseline=args.alfworld_baseline,
                           factcon_agentmemory=bool(args.factcon_agentmemory_runtime),
                           shared_auxiliary=bool(args.auxiliary_config),
                           archive_for_native_answers=args.archive_for_native_answers) for panel in panels}
    if args.travel_hy_memory_url:
        cmd, pythonpath, (_, candidate_arm) = plans["travel"]
        plans["travel"] = cmd, pythonpath, ("hy-memory", candidate_arm)
    if args.shopping_compare_receipts:
        from shopping_receipts import RECEIPT_ARM

        cmd, pythonpath, (_, sdk_arm) = plans["shopping"]
        plans["shopping"] = cmd, pythonpath, (sdk_arm, RECEIPT_ARM)
    info = setup(args, results)
    if args.local_archive:
        write_json(args.output / "configuration.json", args.runtime)
        write_json(args.output / "status.json", {"state": "running"})
        (args.output / "report.md").write_text(
            "# BestMemory 评估运行中\n\n[状态](status.json) · [配置](configuration.json) · [汇总](summary.json)\n\n"
            + "\n".join(info) + "\n", encoding="utf-8",
        )
    print("\n── BestMemory 评估计划 ──\n" + "\n".join(info), flush=True)
    print("\n── 开始执行 ──", flush=True)
    progress = Progress(args.output)
    pending = deque(plans.items())
    monitor = None
    if args.generation_gate and args.jobs > 1 and len(pending) > 1 and sys.platform == "linux":
        monitor = LinuxHost()
    with ThreadPoolExecutor(args.jobs) as pool:
        jobs = {}
        while pending or jobs:
            # 主机繁忙时允许一项继续推进。已派发任务自然结算，不中断两臂配对。
            capacity = args.jobs
            if monitor and pending and not limits.has_capacity(**monitor.sample()):
                capacity = 1
            while pending and len(jobs) < capacity:
                panel, plan = pending.popleft()
                jobs[pool.submit(execute, panel, args, key, plan)] = panel
            done, _ = wait(jobs, timeout=1, return_when=FIRST_COMPLETED)
            progress.update([*jobs.values(), *(panel for panel, _ in pending)])
            for job in done:
                panel = jobs.pop(job)
                try:
                    stats = job.result()
                    results["results"][panel] = stats
                    if args.archive_for_native_answers:
                        if not stats["prepared"]:
                            results["failures"][panel] = "NoVerifiedContexts"
                    elif args.tier != "full" and not args.evidence_only and not stats["valid"]:
                        results["failures"][panel] = "NoValidPairs"
                except Exception as exc:
                    results["failures"][panel] = type(exc).__name__
                results["elapsed_seconds"] = round(time.monotonic() - started, 3)
                tmp = summary.with_suffix(".tmp")
                tmp.write_text(json.dumps(results, indent=2, allow_nan=False))
                tmp.replace(summary)
                state = results["failures"].get(panel, "已结算")
                print(f"  [{panel}] {state} · 已完成 {len(plans) - len(jobs) - len(pending)}/{len(plans)} 个任务", flush=True)
    comparison_error = None
    try:
        if results["failures"]:
            raise SystemExit(1)
        if paired_with:
            from compare_screens import compare

            # 单项运行成功不代表单因素比较成立。只为完整通过配对检查的批次写入报告。
            report = compare(args.reuse_from, args.output, panels=list(panels), root=args.root)
            with (args.output / "paired.json").open("x") as stream:
                json.dump(report, stream, indent=2, allow_nan=False)
    except Exception as exc:
        comparison_error = type(exc).__name__
        raise
    finally:
        report_error = None
        try:
            publish(args, results, plans, info, comparison_error=comparison_error)
        except Exception as exc:
            report_error = type(exc).__name__
            raise
        finally:
            if args.local_archive:
                if results["failures"] or comparison_error or report_error:
                    state = "failed"
                else:
                    state = "partial" if any(stats.get("failed") for stats in results["results"].values()) else "complete"
                status = {"state": state}
                if report_error is not None:
                    status["report_error"] = report_error
                write_json(args.output / "status.json", status)


if __name__ == "__main__":
    main()
