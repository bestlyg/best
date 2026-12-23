"""在同一条冻结开发前史上，用原生 DBBench 比较两种宿主预算分配方式。"""

from __future__ import annotations

import argparse
from ast import literal_eval
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, asynccontextmanager, redirect_stdout
from copy import copy
from dataclasses import asdict, replace
from pathlib import Path
import json
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import tiktoken
import yaml
from openai import OpenAI

import agentmemorybench_adapter as adapter
from benchmark_env import execution_environment
from benchmark_online import messages_digest, read_checkpoint, save_checkpoint, task_orders
from benchmark_order import ARM_ORDER
from best_memory import BestMemory
from best_memory.plugins.retrieval.composition import EvidenceComposer, EvidenceMeter
from best_memory.runtime import EmptyConfig, PluginBinding
from dbbench_fixture import mysql_fixture
from development_passages import PassageCache
from official_dbbench import FixtureDatabase, evaluate, freeze_panel, no_background_work
from product_baseline import (
    BUDGET, E5_SHA, LIMIT, MODEL, PRODUCT, ProductSession, experiment_config, experiment_registry,
    fingerprint,
)
from replay_dbbench import replay_arm
from smoke import digest, evidence_text


WARMUP, COUNT = 10, 5
SEED = "metered-evidence-db-dev-v1"
CAP = 8192
TASK = "dbbench-std"
ARMS = ("independent", "best_memory")
SOURCE = "d8af5980a9b2354ad8cbfd76dbefbf596feba95a10a6f993e1c6c123030c5740"
OFFLINE = {
    "independent": ("before-db.json", "129deb47c9a37d10f8dfe0b2cdb6af4e36fc0983d273952a18a9729e2898297e"),
    "best_memory": ("grouped-db.json", "2b725fa6ca62c00ec862863008e4d55001d24a5a6d29dbb7fc9c61a9165caf8f"),
}


class HostTokens(EvidenceMeter):
    """用原适配器的正文格式计量，配置与已核验的离线对照一致。"""

    tokenizer = tiktoken.encoding_for_model("gpt-4o-mini")

    def item_cost(self, item):
        return self.total_cost((item,)) + 1

    def total_cost(self, items):
        return len(self.tokenizer.encode(evidence_text(items), disallowed_special=()))


class IndependentDelivery(EvidenceComposer):
    """保留同一成组选材的顺序，按原行为把证据逐条交给宿主计量器。"""

    def __init__(self, delegate):
        self.delegate = delegate

    async def compose(self, request, ranked):
        return tuple(replace(item, delivery_group=()) for item in await self.delegate.compose(request, ranked))


@asynccontextmanager
async def measured_memory(embedding, arm, assembled, delivered):
    """两臂复用同一插件配置，只有逐条计量对照移除整组交付声明。"""
    if embedding.manifest_sha256 != E5_SHA or embedding.cache_queries:
        raise ValueError("Unexpected retrieval model")
    embedding = copy(embedding)
    embedding.cache = {}
    base = experiment_config(pairs=True, reserve_unpaired=True, reserve_complete=True, request_expansion="append")
    registry = experiment_registry(embedding)
    registry.add("host.tokens", "meter", EmptyConfig, lambda _: HostTokens())
    registry.add("host.independent", "composer", EmptyConfig, lambda _, delegate: IndependentDelivery(delegate),
                 ("delegate",))
    bindings = [replace(b, dependencies={**b.dependencies, "composer": "host-budget"})
                if b.name == base.recall else b for b in base.bindings]
    if arm == "independent":
        bindings.append(PluginBinding("independent", "host.independent", dependencies={"delegate": "composer"}))
    bindings.extend((
        PluginBinding("host-meter", "host.tokens"),
        PluginBinding("host-budget", "measured.compose", {"max_units": CAP},
                      {"meter": "host-meter", "delegate": "independent" if arm == "independent" else "composer"}),
    ))
    config = replace(base, bindings=tuple(bindings))
    async with BestMemory(config, registry, environ={}) as app:
        if app.config != config:
            raise ValueError("Unexpected SDK assembly")
        assembled[arm] = {
            "config": asdict(app.config),
            "options": [(b.name, spec.contract_version, asdict(options)) for b, spec, _, options in app.runtime.plan],
        }
        engine = app.engine

        async def recall(*args, **kwargs):
            hits = await engine.recall(*args, **kwargs)
            tokens = app.runtime.get("host-meter", EvidenceMeter).total_cost(hits)
            if tokens > CAP:
                raise ValueError("Measured context exceeds the frozen host budget")
            delivered[arm] = {"tokens": tokens, "selection": fingerprint([(asdict(h.ref), h.text) for h in hits])}
            return hits

        yield ProductSession(engine.observe, engine.sync_index, recall)


def load_inputs(root, offline):
    """冻结开发序列、既有计量回执、官方任务输入和两个臂的先行次序。"""
    source = root / "receipts/product-v1-db-dev.json"
    if digest(source) != SOURCE:
        raise ValueError("Unexpected complete development history")
    state = read_checkpoint(source.read_bytes())
    p, rows = state["protocol"], state["rows"]
    dataset = root / "data/agentbench-db-native/standard.jsonl"
    panel_path = root / "receipts/agentbench-db-panel-v1.json"
    panel, tables = freeze_panel(dataset, panel_path, p["seed"])
    if (digest(panel_path) != p["panel_sha"] or p["dataset"] != panel["dataset"] or p["split"] != "dev"
            or p["model"]["model"] != MODEL or [r["index"] for r in rows] != panel["dev"]):
        raise ValueError("Unexpected DBBench development protocol")
    expected = {}
    for arm, (name, checksum) in OFFLINE.items():
        path = offline / name
        if digest(path) != checksum:
            raise ValueError("Unexpected offline candidate receipt")
        r = json.loads(path.read_bytes())
        if (r["receipt_sha256"] != SOURCE or r["prefix"] != len(rows) or r["host_measure"]["max_tokens"] != CAP
                or r["host_measure"]["encoding"] != HostTokens.tokenizer.name or r["formal"]):
            raise ValueError("Offline measurements differ from the fixed protocol")
        expected[arm] = r["steps"]
    targets = rows[WARMUP:WARMUP + COUNT]
    protocol = dict(
        track="development", formal=False, warmup=WARMUP, reference=SOURCE, offline=OFFLINE,
        arm_order=ARM_ORDER, seed=SEED, baseline=ARMS[0],
        panel=[{"case": tables[r["index"]], "index": r["index"]} for r in targets],
        model=p["model"], endpoint=fingerprint(p["base_url"]), dataset=p["dataset"], panel_sha=p["panel_sha"],
        host_budget=CAP, sdk_budget=BUDGET, sdk_limit=LIMIT, encoder=E5_SHA,
        image_id=p["image_id"], mysql_version=p["mysql_version"], official_sha=p["official_sha"],
        upstream=subprocess.check_output(["git", "-C", str(root / "upstream/AgentMemoryBench"), "rev-parse", "HEAD"],
                                         text=True).strip(),
        environment=execution_environment(),
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        code=digest(Path(__file__)),
    )
    return p, rows, expected, dataset, protocol


def initial(history):
    """工具和模型的后续消息不进入首轮注入。"""
    end = next(i for i, row in enumerate(history) if row["role"] == "assistant")
    return history[:end]


def run(root, offline, output, mode):
    """固定前史只在每题结束后推进，任何一臂的在线回答都不会被学习。"""
    original, history, expected, dataset, protocol = load_inputs(root, offline)
    upstream = root / "upstream/AgentMemoryBench"
    sys.path.insert(0, str(upstream))
    from src.server.tasks.dbbench import result_processor, task as official

    asset = upstream / "configs/tasks/dbbench.yaml"
    paths = (asset, Path(official.__file__), Path(result_processor.__file__))
    if {path.name: digest(path) for path in paths} != protocol["official_sha"]:
        raise ValueError("Native task assets differ")
    options = yaml.safe_load(asset.read_text())["default"]["parameters"]
    embedding = root / "models/multilingual-e5-small"
    cache = PassageCache(root / "receipts/development-passages")
    assembled, delivered, memories = {}, {}, {}
    results, pending = [], None
    audits = {}
    with ThreadPoolExecutor(max_workers=1) as executor, ExitStack() as stack:
        for arm in ARMS:
            def create(name=arm):
                def factory(encoder, **_):
                    return measured_memory(encoder, name, assembled, delivered)

                with patch.object(adapter, "product_memory", factory):
                    return adapter.AgentMemoryBenchMemory(
                        dict(profile=PRODUCT, embedding_dir=embedding, budget=BUDGET, limit=LIMIT), replay_cache=cache,
                    )

            memory = memories[arm] = executor.submit(create).result()
            stack.callback(lambda m=memory: executor.submit(m.close).result())
        protocol["assemblies"] = {arm: fingerprint(settings) for arm, settings in assembled.items()}
        saved = read_checkpoint(output.read_bytes()) if output.exists() and mode != "preflight" else None
        if saved is not None and fingerprint(saved["protocol"]) != fingerprint(protocol):
            raise ValueError("Checkpoint protocol differs")
        if mode == "audit" and (saved is None or saved["pending"] is not None or len(saved["rows"]) != COUNT):
            raise ValueError("Expected the complete native development comparison")
        if mode != "preflight":
            fixture = stack.enter_context(mysql_fixture(protocol["image_id"]))
            if (fixture.image_id, fixture.version) != (protocol["image_id"], protocol["mysql_version"]):
                raise ValueError("Native database fixture differs")
            stack.enter_context(patch.object(official, "create_controller", return_value=SimpleNamespace(
                background_task=no_background_work)))
            stack.enter_context(patch.object(official, "MySQLDatabase", side_effect=lambda _: FixtureDatabase(fixture)))
            stack.enter_context(patch.object(result_processor, "eval", literal_eval, create=True))
            task = official.DBBenchTask(name=TASK, data_file=str(dataset), concurrency=1,
                                        max_round=options["max_round"], env_options={}, tools=options["tools"])
            if mode == "run":
                client = stack.enter_context(OpenAI(base_url=original["base_url"],
                                                   api_key=os.environ["BEST_MEMORY_API_KEY"], timeout=90, max_retries=0))
        done = saved["rows"] if saved else []
        partial = saved["pending"] if saved else None
        for i, row in enumerate(history[:WARMUP + COUNT]):
            observed = row["arms"]["best_memory"]
            if i >= WARMUP:
                index = row["index"]
                finished = done[i-WARMUP] if i-WARMUP < len(done) else None
                pending = finished or (partial if i-WARMUP == len(done) else None) or {"index": index, "arms": {}}
                for arm in task_orders(protocol)[index]:
                    memory = memories[arm]
                    rendered = executor.submit(memory.use_memory, TASK, initial(observed["history"])).result()
                    evidence = delivered[arm].copy()
                    if evidence["selection"] != expected[arm][i]["after_sha256"]:
                        raise ValueError(f"Offline delivery differs at position {i + 1} for {arm}")
                    initial_sha = messages_digest(rendered)
                    memory.take_timings()
                    prior = pending["arms"].get(arm)
                    if prior is not None:
                        if prior["evidence"] != evidence or prior["initial_messages_sha"] != initial_sha:
                            raise ValueError("Saved native injection differs")
                        if mode == "audit" and type(prior["correct"]) is bool:
                            actions = replay_arm(task, index, prior, official, fixture)
                            audits[arm] = audits.get(arm, 0) + actions
                    elif mode == "run":
                        with redirect_stdout(None):
                            result, trace = evaluate(task, index, client, protocol["model"], options["tools"],
                                                     memory, executor)
                        if result["initial_messages_sha"] != initial_sha or delivered[arm] != evidence:
                            raise ValueError("Native injection differs from the frozen candidate")
                        pending["arms"][arm] = dict(result, history=trace, evidence=evidence, recall_ms=memory.take_timings())
                        save_checkpoint(output, protocol, results, None, pending)
                    else:
                        pending["arms"][arm] = evidence
                results.append(pending)
                if mode == "run" and finished is None:
                    save_checkpoint(output, protocol, results, None)
                print("DBBench development request", i + 1, "completed", flush=True)
            if type(observed["correct"]) is bool and i + 1 < WARMUP + COUNT:
                for memory in memories.values():
                    executor.submit(memory.update_memory, TASK, observed["history"], {}).result()
    valid = [row for row in results if all(type(arm.get("correct")) is bool for arm in row["arms"].values())]
    wins = {arm: sum(r["arms"][arm]["correct"] and any(
        not r["arms"][other]["correct"] for other in ARMS if arm != other) for r in valid) for arm in ARMS}
    print(json.dumps(dict(
        mode=mode, attempts=len(results), valid=len(valid), audits=audits, wins=wins,
        delivery_changes=sum(r["arms"][ARMS[0]].get("evidence", r["arms"][ARMS[0]])["selection"]
                             != r["arms"][ARMS[1]].get("evidence", r["arms"][ARMS[1]])["selection"] for r in results),
        scores={arm: sum(r["arms"][arm]["correct"] for r in valid) for arm in ARMS},
        calls={arm: sum(r["arms"][arm].get("answer_calls", 0) for r in results) for arm in ARMS},
    )), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "offline", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mode", choices=("preflight", "run", "audit"), required=True)
    args = parser.parse_args()
    run(args.root, args.offline, args.output, args.mode)
