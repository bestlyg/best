"""在冻结公开开发清单上比较两种 SDK 装配，复用 PersonaMem-v2 原生选项和评分。"""

import argparse
import asyncio
from collections import Counter, defaultdict
from copy import copy
import csv
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from openai import APIConnectionError, AsyncOpenAI

from best_memory import AccessContext, BestMemory, MemoryRef, SpaceRef, advanced_config, builtin_registry, recommended_config
from best_memory.openai_model import EmptyLengthLimitError, OpenAIModel, TruncatedJSONError, completion_content
from best_memory.runtime import EmptyConfig
from benchmark_env import execution_environment
from benchmark_order import candidate_first_questions
from development_passages import PassageCache
from evaluation_tiers import stratified
from official_persona import delivery_fingerprints
from onnx_embedding import LocalE5
from product_baseline import BUDGET, LIMIT, MODEL, E5_SHA, fingerprint, selection_digest
from smoke import digest, evidence_text, ingest, read_personas


async def run(root, output, offset, count, replay, reuse=None, resume=None, evolution=False, profile_spans=False,
              formation_attempts=1, balance_profile_layers=False, formation_retry_max_tokens=None,
              profile_updates=False, interval_coverage=False, profile_confirmation_from=None):
    """开发答题前先核对整份历史和选项。复核模式重新形成和检索，不请求模型。"""
    start = perf_counter()
    upstream = root / "upstream/PersonaMem-v2-d29d91d0"
    sys.path.insert(0, str(upstream))
    from inference import PersonaBenchmarkEvaluator

    evaluator = PersonaBenchmarkEvaluator.__new__(PersonaBenchmarkEvaluator)
    evaluator.chat_history_cache = {}
    persona = root / "data/persona-v2"
    ledger = root / "data/official-val-ledger-v2.json"
    path = profile_confirmation_from or root / "receipts/product-v1-persona-dev.json"
    if profile_confirmation_from is None and digest(path) != "a5568f3012c458758d5aba59c0e9eb945b1781229fbd3711ff7480356610d340":
        raise ValueError("Unexpected development manifest")
    p = json.loads(path.read_bytes())["protocol"]
    table = persona / "benchmark/text/val.csv"
    upstream_commit = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if (p["persona_sha"], p["ledger_sha"], p["upstream_commit"], p["official_inference_sha"]) != (
        digest(table), digest(ledger), upstream_commit, digest(upstream / "inference.py")
    ):
        raise ValueError("Changed official inputs")
    source = defaultdict(list)
    with table.open(newline="", encoding="utf-8") as stream:
        for item in csv.DictReader(stream):
            source[item["persona_id"]].append(item)
    histories = json.loads(ledger.read_bytes())
    seed = p["seed"]
    if profile_confirmation_from is not None:
        excluded = {row["case"] for row in p["panel"]}
        excluded_histories = {histories[user]["sha256"] for user in excluded}
        excluded.update(user for user, row in histories.items() if row["sha256"] in excluded_histories)
        seed = fingerprint(["profile-confirmation-development", digest(path)])
        population = sum(map(len, source.values()))
        cohorts = list(read_personas(persona, ledger, population, seed, wide=True,
                                     excluded_users=frozenset(excluded), split="val"))
        eligible = []
        seen_histories = set(excluded_histories)
        for user, history, questions in cohorts:
            history_sha = histories[user]["sha256"]
            if history_sha in seen_histories:
                continue
            seen_histories.add(history_sha)
            index, category, query, *_ = questions[0]
            eligible.append(((user, index), category, sum(len(message[-1]) for message in history), len(query)))
        panel = stratified(eligible, count, seed)
    else:
        cohorts = read_personas(persona, ledger, 120, seed, wide=True, split="val")
        panel = [(r["case"], r["index"]) for r in p["panel"]][offset:offset + count]
    if len(panel) != count or offset < 0 or not 3 <= count <= 5:
        raise ValueError("Expected three to five development questions")
    first = candidate_first_questions(panel, seed)
    encoder = LocalE5(root / "models/multilingual-e5-small", cache_queries=False)
    if encoder.manifest_sha256 != E5_SHA:
        raise ValueError("Unexpected encoder")
    cache = PassageCache(output.with_suffix(".passages") if profile_confirmation_from is not None
                         else root / "receipts/development-passages")
    encoder.passage_cache = cache
    expected = json.loads(output.read_bytes()) if replay else None
    trace, rows, groups = [], [], []
    protocol = dict(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        track="development", formal=False, offset=offset, count=count, panel=panel,
        manifest=digest(path), official=upstream_commit, model=MODEL, temperature=0,
        budget=BUDGET, limit=LIMIT, encoder=E5_SHA, query_cache=False, environment=execution_environment(),
        formation_tokens=2048, formation_thinking=False, answer_tokens=8192, answer_thinking=True, configs={},
    )
    previous = None
    if reuse:
        previous = json.loads(reuse.read_bytes())
        if (not previous["done"] or previous["protocol_sha"] != fingerprint(previous["protocol"])
                or any(fingerprint(previous["protocol"][k]) != fingerprint(v)
                       for k, v in protocol.items() if k not in ("commit", "configs"))):
            raise ValueError("Changed paired inputs or generation protocol")
        protocol["paired_receipt"] = digest(reuse)
    names = ("advanced", "evolution") if evolution else ("recommended", "advanced")
    if evolution:
        protocol["processors"] = {"advanced": ["profile"], "evolution": ["profile", "evolution"]}
        protocol["reuse_identical_requests"] = True
    if profile_updates:
        names = ("advanced", "profile-updates")
        protocol["processors"] = {"advanced": ["profile"], "profile-updates": ["profile", "evolution"]}
        protocol["reuse_identical_requests"] = True
    if profile_spans:
        names = ("advanced", "profile-spans")
        protocol["reuse_identical_requests"] = True
    if balance_profile_layers:
        names = ("profile-spans", "profile-balanced")
        protocol["reuse_identical_requests"] = True
        protocol["shared_formation"] = True
    if interval_coverage:
        names = ("profile-spans", "profile-interval-coverage")
        protocol["reuse_identical_requests"] = True
        protocol["shared_formation"] = True
        protocol["shared_ranked_evidence"] = True
    if profile_confirmation_from is not None:
        if not replay and os.environ["MODEL_ENDPOINT"] != p["model_endpoint"]:
            raise ValueError("Profile confirmation requires the original generation endpoint")
        names = ("advanced", "profile-confirmed")
        protocol.update(profile_confirmation=True, disjoint_from_users=len(excluded),
                        selection_seed=seed, selection_pool_sha256=fingerprint(eligible),
                        shared_first_pass=True, reuse_identical_requests=True)
    if formation_attempts > 1:
        protocol["formation_attempts"] = formation_attempts
    if formation_retry_max_tokens is not None:
        if formation_retry_max_tokens <= protocol["formation_tokens"]:
            raise ValueError("Formation retry token limit must exceed the initial limit")
        protocol["formation_retry_max_tokens"] = formation_retry_max_tokens
    partial = None
    if resume:
        partial = json.loads(resume.read_bytes())
        # 原始请求成功的前缀可重放。已声明的长度重试上限不能在后续续跑中改变。
        prior_retry = partial["protocol"].get("formation_retry_max_tokens")
        resumed_options = {"commit", "configs", "formation_attempts", "formation_retry_max_tokens"}
        if (partial["done"] or not partial["trace"] or len(partial["rows"]) >= count
                or (not (profile_spans or balance_profile_layers or interval_coverage or profile_confirmation_from)
                    and (not previous or not partial["rows"]))
                or (prior_retry is not None and prior_retry != formation_retry_max_tokens)
                or any(fingerprint(partial["protocol"][k]) != fingerprint(v)
                       for k, v in protocol.items() if k not in resumed_options)):
            raise ValueError("Expected an interrupted paired run under the same protocol")
        protocol["resumed_from"] = digest(resume)
    report = dict(protocol=protocol, trace=trace, rows=rows, groups=groups, done=False)

    def checkpoint():
        if not replay:
            report.update(seconds=perf_counter() - start, encoded=cache.encoded, reused=cache.reused)
            tmp = output.with_suffix(".tmp")
            tmp.write_text(json.dumps(report))
            tmp.replace(output)

    prior_index = 0

    class ProfileModel(OpenAIModel):
        """仅保存结构化决策和输入摘要，不存模型请求或对话原文。"""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.attempt_tokens: list[int] = []

        async def _complete(self, system, prompt, body, max_tokens):
            self.attempt_tokens.append(max_tokens)
            return await super()._complete(system, prompt, body, max_tokens)

        async def complete_json(self, system, prompt, *, schema):
            nonlocal prior_index
            key = fingerprint([system, prompt, schema])
            shared = self.shared is not None and (
                not (profile_updates or profile_confirmation_from) or "reports" in schema["properties"]
            )
            # 两臂共享同一批分类。新增的整理请求单独归档，不能消耗对照的分类游标。
            if shared:
                record = self.shared.pop(0)
            elif previous and self.classifying:
                record = previous["trace"][prior_index]
                prior_index += 1
            elif replay:
                record = expected["trace"][len(trace)]
            elif partial and len(trace) < len(partial["trace"]):
                record = partial["trace"][len(trace)]
            else:
                record = None
            if record is not None:
                if record["prompt"] != key:
                    raise ValueError("Changed formation input")
                trace.append(dict(record, seconds=0.0) if shared or (previous and self.classifying)
                             else record)
                return record["result"]
            t = perf_counter()
            errors = []
            self.attempt_tokens.clear()
            for attempt in range(formation_attempts):
                try:
                    result = await super().complete_json(system, prompt, schema=schema)
                    break
                except (APIConnectionError, TruncatedJSONError, EmptyLengthLimitError) as exc:
                    errors.append(type(exc).__name__)
                    if not isinstance(exc, APIConnectionError) or attempt + 1 == formation_attempts:
                        report["failed_formation"] = {
                            "prompt": key, "errors": errors, "attempt_tokens": list(self.attempt_tokens),
                        }
                        checkpoint()
                        raise
                    await asyncio.sleep(2**attempt)
            call = dict(prompt=key, result=result, seconds=perf_counter() - t)
            if errors:
                call["errors"] = errors
            if formation_retry_max_tokens is not None:
                call["attempt_tokens"] = list(self.attempt_tokens)
            trace.append(call)
            checkpoint()
            return result

    checkpoint()
    async with AsyncOpenAI(
        api_key="offline" if replay else os.environ["BEST_MEMORY_API_KEY"],
        base_url="http://localhost" if replay else os.environ["MODEL_ENDPOINT"], timeout=180, max_retries=0,
    ) as client:
        model = ProfileModel(client, MODEL, max_tokens=protocol["formation_tokens"],
                             json_retry_max_tokens=formation_retry_max_tokens,
                             extra_body={"chat_template_kwargs": {"enable_thinking": False}})
        for user, history, questions in cohorts:
            chosen = [q for q in questions if (user, q[0]) in panel]
            if not chosen:
                continue
            original = evaluator.load_chat_history(str(persona / histories[user]["history"]), size="32k")
            if not original or original[0]["role"] != "system":
                raise ValueError("Missing native initial system message")
            space = SpaceRef("evaluation", f"persona:{user}")
            access = AccessContext("evaluation", user, {space}, {space})
            group = dict(case=user, history=histories[user]["sha256"], turns=len(history), formation={})
            groups.append(group)
            messages, stats = {}, {}
            shared = []
            for name in names:
                updates = name == "profile-updates"
                config = recommended_config() if name == "recommended" else advanced_config(profile_updates=updates)
                embedding = copy(encoder)
                embedding.cache = {}
                if name in ("profile-spans", "profile-balanced", "profile-interval-coverage"):
                    config = replace(config, bindings=tuple(
                        replace(b, plugin_id="profile.span.review") if b.name == "statements" else b
                        for b in config.bindings))
                    if name == "profile-balanced":
                        config = replace(config, bindings=tuple(
                            replace(b, options={**b.options, "balance_layers": True}) if b.name == "composer" else b
                            for b in config.bindings))
                    if name == "profile-interval-coverage":
                        config = replace(config, bindings=tuple(
                            replace(b, options={**b.options, "coverage_by_interval": True}) if b.name == "composer" else b
                            for b in config.bindings))
                    registry = builtin_registry()
                    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
                    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
                    app = BestMemory(config, registry, environ={})
                elif name == "profile-confirmed":
                    config = replace(config, bindings=tuple(
                        replace(b, options={**b.options, "confirm_self_reports": True})
                        if b.name == "statements" else b for b in config.bindings
                    ))
                    registry = builtin_registry()
                    registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
                    registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
                    app = BestMemory(config, registry, environ={})
                else:
                    app = (BestMemory.recommended(embedding) if name == "recommended"
                           else BestMemory.advanced(embedding, model, profile_updates=updates))
                async with app:
                    if app.config != config:
                        raise ValueError("Unexpected SDK override")
                    settings = asdict(config)
                    settings["bindings"] = [{**asdict(b), "options": asdict(opts), "version": spec.contract_version}
                                            for b, spec, _, opts in app.runtime.plan]
                    if protocol["configs"].setdefault(name, settings) != settings:
                        raise ValueError("Changed SDK assembly across histories")
                    if (partial and name in partial["protocol"]["configs"]
                            and fingerprint(settings) != fingerprint(partial["protocol"]["configs"][name])):
                        raise ValueError("SDK changed since interrupted run")
                    t, n = perf_counter(), len(trace)
                    ranked_digests = []
                    if interval_coverage:
                        composer = app.engine.recall_strategy.composer
                        compose = composer.compose

                        async def verify_ranking(request, ranked):
                            ranked_digests.append(fingerprint([selection_digest((item,)) for item in ranked]))
                            return await compose(request, ranked)

                        composer.compose = verify_ranking
                    processing = Counter()
                    if profile_updates:
                        async def observed(event):
                            processing[event.name] += 1
                            processing[event.name + ".records"] += len(event.refs)

                        for event in ("reviewer.completed", "curation.completed"):
                            app.engine.events.subscribe(event, observed)
                    model.shared = shared if name in (
                        "evolution", "profile-balanced", "profile-updates", "profile-interval-coverage", "profile-confirmed",
                    ) else None
                    model.classifying = True
                    await ingest(app.engine, access, space, history)
                    model.classifying = False
                    if model.shared is not None:
                        if shared:
                            raise ValueError("Incomplete classification pairing")
                        model.shared = None
                    elif evolution or balance_profile_layers or profile_updates or interval_coverage or profile_confirmation_from:
                        shared = trace[n:].copy()
                    if name == "evolution":
                        group["changes"] = len(await app.engine.run_processor(access, space, "evolution"))
                    await app.engine.sync_index(access, space)
                    group["formation"][name] = dict(seconds=perf_counter()-t, calls=len(trace)-n)
                    if profile_updates:
                        group["formation"][name]["stages"] = dict(processing)
                    if profile_confirmation_from is not None:
                        keys = await app.engine.store.candidates(access)
                        fact_refs = {ref for ref in keys if isinstance(ref, MemoryRef)}
                        formation = group["formation"][name]
                        if name == "advanced":
                            initial_facts = {}
                            for ref in fact_refs:
                                record = await app.engine.store.record(ref)
                                origin, = record.sources
                                initial_facts[ref] = origin.source_id
                        else:
                            if not fact_refs <= initial_facts.keys():
                                raise ValueError("Profile confirmation published new proposals")
                            formation["rejected_sources"] = sorted(initial_facts[ref] for ref in initial_facts.keys() - fact_refs)
                        formation["facts"] = len(fact_refs)
                    if profile_spans or balance_profile_layers or interval_coverage:
                        keys = await app.engine.store.candidates(access.narrow(access.read_spaces))
                        facts = await app.engine.read_evidence_batch(access, [r for r in keys if isinstance(r, MemoryRef)])
                        formation = group["formation"][name]
                        formation["facts"] = len(facts)
                        counts = Counter(ref for item in facts for ref in item.sources)
                        formation["sources_with_multiple_facts"] = sum(n > 1 for n in counts.values())
                        if balance_profile_layers or interval_coverage:
                            formation["facts_sha256"] = selection_digest(facts)
                            if name != "profile-spans" and formation["facts_sha256"] != (
                                group["formation"]["profile-spans"]["facts_sha256"]
                            ):
                                raise ValueError("Delivery experiment changed formation")
                    for index, _, query, *_ in chosen:
                        t = perf_counter()
                        hits = await app.engine.recall(
                            access, query, BUDGET, limit=LIMIT,
                            overhead=lambda e, i: len(evidence_text((e,))) - len(e.text) + int(i > 0),
                        )
                        text = evidence_text(hits)
                        if len(text) > BUDGET or len(hits) > LIMIT:
                            raise ValueError("Unexpected evidence overflow")
                        stats[index, name] = dict(
                            recall=perf_counter()-t, chars=len(text), layers=Counter(h.layer or "source" for h in hits),
                            delivery=delivery_fingerprints(hits, text), selected=selection_digest(hits),
                        )
                        if interval_coverage:
                            ranked, = ranked_digests
                            ranked_digests.clear()
                            if name != names[0] and ranked != stats[index, names[0]]["ranked"]:
                                raise ValueError("Interval coverage changed ranking before composition")
                            stats[index, name]["ranked"] = ranked
                        if balance_profile_layers:
                            stats[index, name]["distinct_origins"] = len({ref for hit in hits for ref in hit.sources})
                        messages[index, name] = text
            checkpoint()
            for index, _, query, choices, _ in chosen:
                item = source[user][index]
                instruction, mapping = evaluator.create_mcq_options(
                    item["correct_answer"], json.loads(item["incorrect_answers"]), seed=f"personamem-v2/0/{user}/{index}",
                )
                if list(mapping.values()) != choices:
                    raise ValueError("Changed official option order")
                suffix = query + "\n\n" + instruction
                order = list(names)
                if (user, index) in first:
                    order.reverse()
                row = dict(case=user, index=index, order=order, arms={})
                for name in order:
                    context = messages[index, name]
                    request = [original[0], {"role": "user", "content": "Memories:\n\n" + context + "\n\n" + suffix}]
                    arm = stats[index, name]
                    arm["request"] = fingerprint(request)
                    control = previous["rows"][len(rows)]["arms"][names[0]] if previous else None
                    paired = (row["arms"].get(order[0]) if protocol.get("reuse_identical_requests") else None)
                    if control and (name == names[0] or (evolution and arm["request"] == control["request"])):
                        if name == names[0] and any(arm[k] != control[k] for k in ("request", "selected", "delivery")):
                            raise ValueError("Model input differs from paired control")
                        final = control["answer"]
                        seconds = 0.0
                    elif paired and paired["request"] == arm["request"]:
                        # 同题、完整原生输入和生成参数都一致时，仅使用先行臂的实际响应。
                        final = paired["answer"]
                        seconds = 0.0
                        arm["reused_from"] = order[0]
                    elif partial and len(rows) < len(partial["rows"]):
                        done = partial["rows"][len(rows)]["arms"][name]
                        if any(arm[k] != done[k] for k in ("request", "selected", "delivery")):
                            raise ValueError("Interrupted run has different inputs")
                        final = done["answer"]
                        seconds = 0.0
                    elif replay:
                        saved = expected["rows"][len(rows)]["arms"][name]
                        final = saved["answer"]
                        seconds = saved["seconds"]
                    else:
                        t = perf_counter()
                        errors = []
                        for attempt in range(1, 4):
                            try:
                                response = await client.chat.completions.create(
                                    model=MODEL, temperature=0, messages=request, max_tokens=protocol["answer_tokens"],
                                    extra_body={"chat_template_kwargs": {"enable_thinking": True}},
                                )
                                final = evaluator.extract_final_answer(completion_content(response, MODEL))
                                break
                            except Exception as exc:
                                errors.append(type(exc).__name__)
                                if attempt == (2 if partial and len(rows) == len(partial["rows"]) else 3):
                                    report["failed"] = dict(case=user, index=index, arm=name, errors=errors,
                                                            request=arm["request"], evidence=arm["layers"])
                                    checkpoint()
                                    raise
                                await asyncio.sleep(2**(attempt-1))
                        arm["errors"] = errors
                        seconds = perf_counter() - t
                    if replay:
                        original_arm = expected["rows"][len(rows)]["arms"][name]
                        arm["recall"] = original_arm["recall"]
                        if "errors" in original_arm:
                            arm["errors"] = original_arm["errors"]
                    arm.update(answer=final, correct=evaluator.check_mcq_correctness(final, item["correct_answer"], mapping),
                               seconds=seconds)
                    row["arms"][name] = arm
                rows.append(row)
                checkpoint()
    if [(r["case"], r["index"]) for r in rows] != panel:
        raise ValueError("Incomplete pairs")
    if previous and prior_index != len(previous["trace"]):
        raise ValueError("Incomplete paired formation replay")
    if partial and len(trace) < len(partial["trace"]):
        raise ValueError("Incomplete interrupted formation replay")
    report["done"] = True
    report["protocol_sha"] = fingerprint(protocol)
    if replay:
        for a, b in zip(groups, expected["groups"], strict=True):
            for name in a["formation"]:
                a["formation"][name]["seconds"] = b["formation"][name]["seconds"]
        if not expected["done"] or any(fingerprint(expected[k]) != fingerprint(v) for k, v in report.items()):
            raise ValueError("Replay differs from receipt")
    checkpoint()
    print("verified" if replay else "completed", len(rows), len(groups), len(trace),
          [sum(r["arms"][name]["correct"] for r in rows) for name in names])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--replay", action="store_true")
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument("--evolution", action="store_true", help="Compare advanced with the optional evolution pass")
    experiment.add_argument("--profile-updates", action="store_true",
                            help="Compare advanced with synchronous profile updates and source-bound recall")
    experiment.add_argument("--profile-spans", action="store_true", help="Compare whole reports with exact profile spans")
    experiment.add_argument("--balance-profile-layers", action="store_true",
                            help="Keep exact profile formation fixed and compare layer-balanced delivery")
    experiment.add_argument("--interval-coverage", action="store_true",
                            help="Keep ranked profile evidence fixed and compare interval-based coverage")
    experiment.add_argument("--profile-confirmation-from", type=Path,
                            help="Share the first pass and test confirmation on histories outside this native Persona run")
    parser.add_argument("--resume-from", type=Path, help="Recorded prefix from an interrupted run")
    parser.add_argument("--formation-attempts", type=int, choices=(1, 2, 3), default=1,
                        help="Maximum attempts for formation transport failures")
    parser.add_argument("--formation-retry-max-tokens", type=int,
                        help="Retry a truncated formation response once with a larger output limit")
    parser.add_argument("--reuse", type=Path, help="Reuse verified formation outputs and matching control inputs")
    args = parser.parse_args()
    if (args.profile_spans or args.balance_profile_layers or args.profile_updates
            or args.interval_coverage or args.profile_confirmation_from) and args.reuse:
        parser.error("This experiment requires its own profile formation receipts")
    if args.profile_confirmation_from and args.offset:
        parser.error("Profile confirmation selects its disjoint panel without an offset")
    if args.output.exists() and not args.replay:
        parser.error("Use a fresh output path")
    asyncio.run(run(args.root, args.output, args.offset, args.count, args.replay, args.reuse, args.resume_from,
                    args.evolution, args.profile_spans, args.formation_attempts, args.balance_profile_layers,
                    args.formation_retry_max_tokens, args.profile_updates, args.interval_coverage,
                    args.profile_confirmation_from))
