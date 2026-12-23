"""用已冻结的原文和关系提案配对检查多跳交付顺序。"""

import argparse
import asyncio
from collections import Counter
import json
import os
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import subprocess

from openai import AsyncOpenAI

from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, TextSpan
from best_memory.openai_model import completion_content, EmptyCompletionError
from best_memory.plugins.facts.evidence_chain import ChainConfig, EvidenceChainReader
from best_memory.ports import Model
from best_memory.text import project_spans
from benchmark_env import execution_environment
from benchmark_order import candidate_first_questions
from merge_memoryagentbench_shards import count_reference_presence
from official_memoryagentbench import (
    RAG_AGENT, UPSTREAM_REVISION, digest, load_inputs, load_official, native_grade,
    official_conversation, render_context,
)
from omni_dialogue import dialogue_digest
from product_baseline import BUDGET, LIMIT, MODEL, fingerprint, selection_digest


class ReplayPaths(Model):
    """重放已冻结的连接提案，不能重新生成或改动证据。"""

    def __init__(self, calls):
        self.calls = iter(calls)

    async def complete(self, system, prompt):
        raise AssertionError("Expected structured path selection")

    async def complete_json(self, system, prompt, *, schema):
        call = next(self.calls)
        if call["prompt_sha"] != fingerprint([system, prompt, schema]):
            raise ValueError("Changed path selection input")
        return call["response"]


async def run(root, output, replay):
    start = perf_counter()
    upstream = root / "upstream/MemoryAgentBench"
    config_file = upstream / "configs/data_conf/Conflict_Resolution/Factconsolidation_mh_262k.yaml"
    dataset = root / "data/memoryagentbench-7ea06698/Conflict_Resolution-00000-of-00001.parquet"
    source = root / "receipts/chain-base-f6tpyy5r/check.json"
    plans = root / "receipts/chain-trial-n9gOT82D/audit.json"
    if (digest(source), digest(plans)) != (
        "e9f8903fdcb8544ce080ac306d350651ea7f8e6602c1ec8dfacb5fd6523bff70",
        "4c4b003f7257418928c499238c636d4cea4a5b04893b2986c0c1e12a9eaaa8b4",
    ):
        raise ValueError("Changed frozen development input")
    frozen, previous = (json.loads(path.read_bytes()) for path in (source, plans))
    config, cases = load_inputs(upstream, config_file, dataset)
    module, normalize, format_chat, score, get_template, resources = load_official(upstream)
    from utils.eval_other_utils import normalize_answer

    case, raw = next(iter(cases.items()))
    chunks, qas, queries = official_conversation(module, normalize, config, raw)
    prior, pool = previous["protocol"], frozen["protocol"]
    if (digest(dataset), digest(config_file), BUDGET, LIMIT, case) != (
        pool["dataset"], pool["upstream_config"], pool["budget"], pool["limit"], pool["case"],
    ) or (MODEL, UPSTREAM_REVISION, config["generation_max_length"]) != (
        prior["model"], prior["official"], prior["tokens"],
    ):
        raise ValueError("Changed official panel or answer settings")
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    protocol = dict(commit=rev, source=digest(source), paths=digest(plans), case=case, count=5,
                    official=UPSTREAM_REVISION, dataset=digest(dataset), config=digest(config_file),
                    budget=BUDGET, limit=LIMIT, model=MODEL, tokens=prior["tokens"], temperature=0,
                    thinking=False, seed=prior["seed"], environment=execution_environment(),
                    formal=False, tokenizer_resources=resources, variation="preserve-and-reorder")
    names = ("base", "ordered")
    first = candidate_first_questions([(case, i) for i in range(5)], protocol["seed"])
    expected = json.loads(output.read_bytes()) if replay else None
    if expected and (not expected["done"] or expected["protocol_sha"] != fingerprint(protocol)):
        raise ValueError("Changed paired protocol")
    report = dict(protocol=protocol, protocol_sha=fingerprint(protocol), rows=[], done=False)

    def save():
        if not replay:
            report["seconds"] = perf_counter() - start
            tmp = output.with_suffix(".tmp")
            tmp.write_text(json.dumps(report), encoding="utf-8")
            tmp.replace(output)

    space = SpaceRef("evaluation", case)
    access = AccessContext("evaluation", case, {space}, {space})
    docs = [Source(SourceRef(space, "inline", str(i), "1"), {"session": case, "ordinal": i}, "user", None, value)
            for i, value in enumerate(chunks)]
    system = get_template(config["sub_dataset"], "system", RAG_AGENT)
    model = ReplayPaths(previous["trace"])
    reader = EvidenceChainReader(ChainConfig(**prior["chain_config"]), model)
    async with (
        BestMemory(environ={}) as app,
        AsyncOpenAI(api_key="offline" if replay else os.environ["BEST_MEMORY_API_KEY"],
                    base_url="http://localhost" if replay else os.environ["MODEL_ENDPOINT"],
                    max_retries=0, timeout=90) as client,
    ):
        engine = app.engine
        await engine.observe(access, space, docs)
        for i, value in enumerate(frozen["rows"]):
            if i != value["index"]:
                raise ValueError("Changed frozen question order")
            full = await engine.read_evidence_batch(access, [docs[int(k)].ref for k in value["evidence"]],
                                                    query=queries[i])
            by_ref = {
                h.ref: project_spans(h, tuple(TextSpan(a, b) for a, b in value["evidence_ranges"][h.ref.source_id]))
                for h in full
            }
            if selection_digest(tuple(by_ref.values())) != value["selected"]:
                raise ValueError("Changed original evidence ranges")
            refs = await reader.order_refs(engine, access, queries[i], tuple(by_ref.values()))
            if (len(refs), set(refs)) != (len(by_ref), set(by_ref)):
                raise ValueError("Expected a permutation of original evidence")
            order = list(reversed(names)) if (case, i) in first else list(names)
            row = dict(index=i, order=order, evidence_changed=refs != tuple(by_ref), arms={})
            question, gold, _ = qas[i]
            for name in order:
                selected = tuple(by_ref[r] for r in refs) if name == "ordered" else tuple(by_ref.values())
                context, ids = render_context([(hit.ref.source_id, hit.text) for hit in selected], BUDGET)
                context_sha = sha256(context.encode()).hexdigest()
                if len(ids) != len(selected) or (name == "base" and context_sha != value["context_sha256"]):
                    raise ValueError("Changed native budget coverage")
                request = dict(model=MODEL, temperature=0,
                               messages=format_chat(message=context + "\n" + question, system_message=system))
                earlier = row["arms"].get(order[0])
                arm = dict(context_sha256=context_sha, chars=len(context), evidence=ids,
                           evidence_ranges=value["evidence_ranges"], answer_calls=0)
                row["arms"][name] = arm
                if earlier and earlier["context_sha256"] == context_sha:
                    arm.update({key: earlier[key] for key in ("answer", "finish", "error") if key in earlier})
                elif replay:
                    receipt = expected["rows"][i]["arms"][name]
                    arm.update({key: receipt[key] for key in ("answer", "finish", "error", "answer_calls")
                                if key in receipt})
                else:
                    arm["answer_calls"] = 1
                    response = await client.chat.completions.create(
                        **request, max_tokens=protocol["tokens"],
                        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
                    )
                    try:
                        arm["answer"] = completion_content(response, MODEL)
                        arm["finish"] = response.choices[0].finish_reason
                    except EmptyCompletionError as exc:
                        arm["error"] = type(exc).__name__
                arm["exchange"] = dialogue_digest(request, False, protocol["tokens"],
                                                   [arm.get("answer"), arm.get("finish"), arm.get("error")])
                if "answer" in arm:
                    arm.update(native_grade(score, arm["answer"], gold, config, dataset))
            report["rows"].append(row)
            save()
    if len(report["rows"]) != 5 or next(model.calls, None) is not None:
        raise ValueError("Expected the complete five-question development panel")
    stats = {name: Counter() for name in names}
    count_reference_presence(stats, report["rows"], chunks, qas, queries, normalize_answer, None)
    report.update(done=True, presence=stats)
    if replay and (report["rows"] != expected["rows"] or report["presence"] != expected["presence"]):
        raise ValueError("Replay differs from original receipt")
    save()
    print("verified" if replay else "completed", len(report["rows"]), report["presence"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.output.exists() and not args.replay:
        parser.error("Use a fresh output path")
    asyncio.run(run(args.root, args.output, args.replay))

