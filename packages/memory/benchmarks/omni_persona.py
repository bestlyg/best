"""用 OmniMemEval 原生问题、选项、回答及评分对照 PersonaMem-v2 已暴露开发题。

检索只看原历史和问题。两侧重新作答，发布归档只提供检索上下文。
"""

import argparse
import asyncio
from collections import Counter, defaultdict
import csv
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path
import tarfile
from time import perf_counter

from openai import AsyncOpenAI

from audit_persona_archive import ARCHIVE_SHA, VERSION
from benchmark_env import execution_environment
from benchmark_order import ARM_ORDER, candidate_first_questions, check_arm_order
from best_memory import AccessContext, SpaceRef
from evaluation_tiers import TIERS, stratified
import omni_dialogue as omni
from onnx_embedding import LocalE5
from paired_round_report import paired
from prepare_persona_ledger import BENCHMARK_SHA, LEDGER_SHA, load_benchmark
from product_baseline import BUDGET, LIMIT, MODEL, PRODUCT, development, evaluation, fingerprint, product_memory
from product_report import group_interval, timings
from replay_omni_contexts import SavedCall, from_history


CONTROL = "maasv-public"
ARMS = [CONTROL, PRODUCT]
SEED = fingerprint([TIERS["seed"], "omni-persona-exposed-v1"])
COUNT = 120
NATIVE_TASKS = "persona-native-tasks-v1"


def inputs(root, *, published_contexts=True):
    """仅从冻结排除表中的旧题取样。每个用户最多一题，保留完整 32K 历史。"""
    omni.load_omni_sources(root / "upstream/OmniMemEval-ff13e4a5")
    from personamem_v2.pm_common import result_key_for
    from personamem_v2.pm_search import build_options, parse_user_query

    data = root / "data/persona-full-ed956dea"
    ledger = load_benchmark(data, data / "official-benchmark.json")
    frozen = Path(__file__).with_name("holdout-panel-v1.json")
    excluded = frozen.with_name("holdout-exclusions-v1.json")
    prior = json.loads(frozen.read_bytes())["protocol"]
    if (omni.digest(frozen) != "e1d01a44bfdf49f66db3254c21df48390caf5351911db7e77c86ac3d1eb123ca"
            or omni.digest(excluded) != prior["exclusions_sha"] or prior["persona_sha"] != BENCHMARK_SHA):
        raise ValueError("Unexpected Persona exposure records")
    held = {r["case"] for r in prior["panel"] if r["bench"] == "persona"}
    exposed = defaultdict(list)
    for row in json.loads(excluded.read_bytes())["protocol"]["panel"]:
        if row["bench"] == "persona" and row["case"] in ledger:
            exposed[row["case"]].append(row["index"])
    if held.intersection(exposed):
        raise ValueError("Previously held users cannot enter this development panel")
    # 在读取选项和检索结果之前固定每人的题号。类别和长度只用于评测侧分层。
    eligible = {(u, min(ids, key=lambda i: fingerprint([SEED, u, i]))) for u, ids in exposed.items()}
    seen = Counter()
    records = {}
    population = []
    with (data / "benchmark/text/benchmark.csv").open(newline="", encoding="utf-8") as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            user = row["persona_id"]
            key = user, seen[user]
            seen[user] += 1
            if key in eligible:
                query = parse_user_query(row["user_query"])
                population.append((key, row["pref_type"], ledger[user]["turns"], len(query)))
                records[key] = i, query, row
    if records.keys() != eligible:
        raise ValueError("Missing historical Persona task")
    units = stratified(population, COUNT, SEED)
    if len({ledger[user]["sha256"] for user, _ in units}) != COUNT:
        raise ValueError("Repeated Persona history")
    if published_contexts:
        archive = root / "assets/omni-top-contexts/maasv-omnimemeval-pmv2-20261101-r2.tar.gz"
        if omni.digest(archive) != ARCHIVE_SHA:
            raise ValueError("Published Persona archive differs")
        with tarfile.open(archive, "r:gz") as tar:
            base = f"maasv-omnimemeval-pmv2-20261101-r2/results/maasv-{VERSION}/"
            searches = json.load(tar.extractfile(base + "maasv_pm_search_results.json"))
        first = candidate_first_questions(units, SEED)
    tasks = []
    for user, index in units:
        i, question, row = records[user, index]
        options, label = build_options(row["correct_answer"], row["incorrect_answers"], i)
        path = data / ledger[user]["history"]
        if omni.digest(path) != ledger[user]["sha256"]:
            raise ValueError("Different Persona history")
        identity = {"case": user, "index": index, "row_idx": i, "history_sha256": ledger[user]["sha256"],
                    "query_sha256": fingerprint(question), "options_sha256": fingerprint(options)}
        context = None
        if published_contexts:
            key = result_key_for(VERSION, i)
            search, = searches[key]
            context = search["search_context"]
            if (search["key"] != key or search["status"] != "success" or search["row_idx"] != i
                    or search["persona_id"] != int(user) or search["question"] != question
                    or search["all_options"] != options or search["golden_answer"] != label
                    or not context.strip() or len(context) > BUDGET):
                raise ValueError("Different published question, options or retrieval budget")
            identity.update(control_context_sha256=sha256(context.encode()).hexdigest(),
                            arm_order=ARMS[::-1] if (user, index) in first else ARMS)
        tasks.append((identity, path, question, options, label, context))
    protocol = {"formal": False,
                "independence_verified": False, "panel": "persona-exposed-omni-v1", "seed": SEED,
                "population_sha256": fingerprint(population), "exclusions_sha256": prior["exclusions_sha"],
                "omni_revision": omni.OMNI_REVISION, "csv_sha256": BENCHMARK_SHA, "ledger_sha256": LEDGER_SHA,
                "runner_sha256": omni.digest(Path(__file__)),
                "units_sha256": fingerprint([t[0] for t in tasks]), "arm_order": ARM_ORDER,
                "model": MODEL, "answer_thinking": True, "answer_max_tokens": 8192,
                "environment": execution_environment(), "concurrency": 4}
    if published_contexts:
        contract = evaluation(PRODUCT, MODEL, root / "models/multilingual-e5-small", BUDGET, LIMIT)
        protocol.update(evaluation=development(contract, session_order=False), archive_sha256=ARCHIVE_SHA)
    else:
        protocol["task_inputs"] = NATIVE_TASKS
    return protocol, tasks


def history(path):
    """按官方 pm_ingestion 的提交批次保留稳定来源 ID 及发言顺序。

    Persona 历史为扁平消息序列。批次编号来自按条数切分的提交单元，不代表用户会话边界。
    """
    from client_factory import iter_batches

    chat = json.loads(path.read_bytes())["chat_history"]
    return [(str(batch), f"{batch}:{i}", None, message["role"], message["content"])
            for batch, messages in enumerate(iter_batches(chat)) for i, message in enumerate(messages)
            if message["role"] != "system" and message.get("content", "").strip()]


async def retrieve(embedding, user, messages, query):
    """只把生产可见的输入交给推荐配置，记录实际选材与字符区间。"""
    space = SpaceRef("evaluation", user)
    access = AccessContext("evaluation", user, frozenset({space}), frozenset({space}))
    async with product_memory(embedding) as memory:
        start = perf_counter()
        await omni.ingest(memory, access, space, messages, vectors=True)
        indexed = perf_counter()
        hits = await memory.recall(access, query, BUDGET, limit=LIMIT,
                                   overhead=lambda item, _: len(item.speaker) + 4)
        elapsed = perf_counter() - indexed
        context, refs = omni.render_context(hits, BUDGET, None)
        if refs != [h.ref.source_id for h in hits]:
            raise ValueError("Persona rendering dropped evidence")
        return {"evidence": refs, "evidence_ranges": omni.evidence_ranges(hits, refs),
                "context_sha256": sha256(context.encode()).hexdigest(),
                "recall_ms": elapsed * 1000, "formation_ms": (indexed - start) * 1000}


async def prepare(root, protocol, tasks, directory):
    """一次离线工作只生成证据索引，不请求答题服务，不保存历史原文。"""
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    start = perf_counter()
    embedding = LocalE5(root / "models/multilingual-e5-small", cache_queries=False)
    rows = []
    for identity, path, query, *_ in tasks:
        item = await retrieve(embedding, identity["case"], history(path), query)
        rows.append({**identity, **item})
        if len(rows) % 10 == 0:
            print("retrieved", len(rows), flush=True)
    omni.atomic_json(directory / "retrieval.json", {"protocol": protocol, "rows": rows,
                                                    "seconds": perf_counter() - start})


def restore(directory, protocol, tasks):
    """在第一次模型请求前逐题从原始历史还原正文，拒绝缺题、调序和不匹配的版本。"""
    source = directory / "retrieval.json"
    doc = json.loads(source.read_bytes())
    if doc["protocol"] != protocol:
        raise ValueError("Different retrieval environment or SDK")
    jobs = []
    for (identity, path, query, options, label, control), row in zip(tasks, doc["rows"], strict=True):
        context = from_history(row, history(path), BUDGET, preserve_order=True)
        if (any(row[k] != v for k, v in identity.items()) or len(row["evidence"]) > LIMIT
                or sha256(context.encode()).hexdigest() != row["context_sha256"]):
            raise ValueError("Different Persona evidence or task identity")
        jobs.append((identity, query, options, label, {CONTROL: control, PRODUCT: context}))
    return doc, omni.digest(source), jobs


async def answer(directory, protocol, source_sha, jobs):
    """两侧都由上游模板作答，按题内预定顺序串行。仅不同用户并发。"""
    from personamem_v2.pm_responses import pm_response, extract_choice_answer

    endpoint = os.environ["MODEL_ENDPOINT"]
    receipt = directory / "answers.json"
    if receipt.exists():
        raise FileExistsError("This run already has an answer receipt")
    token = getpass.getpass("Model API key: ")
    if not token:
        raise ValueError("Missing model credential")
    start = perf_counter()
    results = {}
    slots = asyncio.Semaphore(protocol["concurrency"])
    async with AsyncOpenAI(base_url=endpoint, api_key=token, timeout=180, max_retries=0) as client:
        async def execute(identity, query, options, label, contexts):
            async with slots:
                arms = {}
                for name in identity["arm_order"]:
                    record = {}
                    call = omni.DialogueCall(client, protocol, record, "answer")
                    sent = perf_counter()
                    try:
                        output, _ = await pm_response(call, MODEL, contexts[name], query, options)
                    except Exception as exc:
                        if call.calls != 3:
                            raise
                        record["error"] = type(exc).__name__
                    else:
                        record["answer"] = output
                        record["correct"], _ = extract_choice_answer(output, label)
                    record["seconds"] = perf_counter() - sent
                    arms[name] = record
                results[identity["row_idx"]] = {**identity, "arms": arms}
                omni.atomic_json(receipt, {"protocol": protocol, "retrieval_sha256": source_sha,
                                           "endpoint_sha256": sha256(endpoint.encode()).hexdigest(),
                                           "rows": [results[k] for k in sorted(results)],
                                           "seconds": perf_counter() - start})
                print("paired", len(results), flush=True)

        await asyncio.gather(*(execute(*job) for job in jobs))


async def verify(root, directory, protocol, tasks, retrieval, source_sha, jobs):
    """重跑冻结 SDK，并按原始上下文重放所有已回答的请求和官方评分，不向模型发请求。"""
    from personamem_v2.pm_responses import pm_response, extract_choice_answer

    receipt = directory / "answers.json"
    saved = json.loads(receipt.read_bytes())
    rows = saved["rows"]
    if (saved["protocol"] != protocol or saved["retrieval_sha256"] != source_sha
            or len(rows) != COUNT or not saved["endpoint_sha256"]):
        raise ValueError("Different Persona run or incomplete panel")
    check_arm_order(ARM_ORDER, rows, [(r[0]["case"], r[0]["index"]) for r in jobs], SEED, ARMS)
    embedding = LocalE5(root / "models/multilingual-e5-small", cache_queries=False)
    deltas = {}
    calls = Counter()
    failed = Counter()
    grades = 0
    for task, job, evidence, row in zip(tasks, jobs, retrieval["rows"], rows, strict=True):
        identity, query, options, label, contexts = job
        if any(row[k] != v for k, v in identity.items()) or list(row["arms"]) != identity["arm_order"]:
            raise ValueError("Different Persona user, task or order")
        fresh = await retrieve(embedding, identity["case"], history(task[1]), query)
        for field in ("context_sha256", "evidence", "evidence_ranges"):
            if fingerprint(fresh[field]) != fingerprint(evidence[field]):
                raise ValueError("SDK retrieval differs from recorded delivery")
        for name, arm in row["arms"].items():
            attempts = arm["answer_calls"]
            if type(attempts) is not int or not 1 <= attempts <= 3:
                raise ValueError("Invalid number of answer calls")
            calls[name] += attempts
            if "error" in arm:
                if attempts != 3 or set(arm) != {"error", "answer_calls", "seconds"}:
                    raise ValueError("Unexpected failed arm")
                failed[name] += 1
                continue
            client = SavedCall(protocol, arm, "answer")
            output, _ = await pm_response(client, MODEL, contexts[name], query, options)
            if not output or extract_choice_answer(output, label)[0] is not arm["correct"]:
                raise ValueError("Different official Persona grade")
            grades += 1
        arms = row["arms"]
        if all("correct" in a for a in arms.values()):
            deltas[row["case"]] = [int(arms[PRODUCT]["correct"]) - int(arms[CONTROL]["correct"])]
    stats = paired(rows, CONTROL, PRODUCT)
    if stats["valid"] < 100 or stats["valid"] != len(deltas):
        raise ValueError("Fewer than 100 valid distinct Persona pairs")
    return {"protocol": protocol, "retrieval_sha256": source_sha, "receipt_sha256": omni.digest(receipt),
            "endpoint_sha256": saved["endpoint_sha256"], "groups": len(deltas), "verified_grades": grades,
            "verified_retrievals": COUNT, "calls": calls, "failed": failed, **stats,
            "group_bootstrap_95": group_interval(deltas), "answer_seconds": saved["seconds"],
            "retrieval_seconds": retrieval["seconds"],
            "recall_ms": timings([r["recall_ms"] for r in retrieval["rows"]]),
            "formation_ms": timings([r["formation_ms"] for r in retrieval["rows"]])}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("retrieve", "answer", "verify"))
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    protocol, tasks = inputs(args.root)
    if args.phase == "retrieve":
        await prepare(args.root, protocol, tasks, args.run_dir)
        return
    retrieval, source_sha, jobs = restore(args.run_dir, protocol, tasks)
    if args.phase == "answer":
        await answer(args.run_dir, protocol, source_sha, jobs)
    else:
        report = await verify(args.root, args.run_dir, protocol, tasks, retrieval, source_sha, jobs)
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    asyncio.run(main())
