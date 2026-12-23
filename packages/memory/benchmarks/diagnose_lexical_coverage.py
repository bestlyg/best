"""在冻结开发题上隔离词法检索，检查原文命中区间的答案文本覆盖，不生成答案。"""

import argparse
import asyncio
from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import subprocess
from time import perf_counter

from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef, WaitFor
from best_memory.plugins.retrieval.retrievers import LexicalRetriever
from official_memoryagentbench import DATA_REVISION, UPSTREAM_REVISION, freeze, load_inputs, load_official, official_conversation, official_full_panel
from benchmark_order import ARM_ORDER, candidate_first_questions
from omni_dialogue import LEXICAL_SPANS, atomic_json, digest


async def run(args):
    config, cases = load_inputs(args.upstream, args.config, args.dataset)
    panel = json.loads(args.panel.read_text())
    full = panel.get("mode") == "official-full"
    expected = official_full_panel(cases, "dev") if full else freeze(cases, panel["seed"], panel["count"])
    if (panel["revision"] != DATA_REVISION or panel["dataset"] != digest(args.dataset)
            or panel["config"] != digest(args.config) or panel["count"] < 100
            or panel["panels"] != expected or panel["count"] != len(expected["dev"])):
        raise ValueError("Expected a frozen development panel")
    module, normalize, _, _, _, resources = load_official(args.upstream)
    from utils.eval_other_utils import drqa_metric_max_over_ground_truths, substring_exact_match_score

    groups = defaultdict(list)
    for case, index in panel["panels"]["dev"]:
        groups[case].append(index)
    units = ("document", "passage")
    candidate_first = candidate_first_questions(expected["dev"], panel.get("seed", "best-memory-mab-v1"))
    rows = []
    for case, indices in groups.items():
        chunks, questions, queries = official_conversation(module, normalize, config, cases[case])
        space = SpaceRef("evaluation", case)
        access = AccessContext("evaluation", case, frozenset({space}), frozenset({space}))
        async with BestMemory(environ={}) as app:
            records = [Source(SourceRef(space, "inline", str(i), "1"), {}, "user", None, text)
                       for i, text in enumerate(chunks)]
            await app.engine.observe(access, space, records, wait_for=WaitFor.ACCEPTED)
            channels = {unit: LexicalRetriever(app.engine.store, scoring_unit=unit, **LEXICAL_SPANS)
                        for unit in units}
            for index in indices:
                order = units[::-1] if (case, index) in candidate_first else units
                arms = {}
                for unit in order:
                    start = perf_counter()
                    hits = await channels[unit].search(access, queries[index], args.limit)
                    elapsed = (perf_counter() - start) * 1000
                    spans = [(int(hit.ref.source_id), s.start_char, s.end_char) for hit in hits for s in hit.spans]
                    arms[unit] = {"spans": spans, "search_ms": elapsed}
                # 在两臂完成检索之后逐个原文窗口核对，避免拼接处产生跨窗口假命中。
                gold = questions[index][1]
                for arm in arms.values():
                    matches = [bool(drqa_metric_max_over_ground_truths(
                        substring_exact_match_score, chunks[ref][a:b], gold,
                    )) for ref, a, b in arm["spans"]]
                    arm.update(first=any(matches[:1]), any_window=any(matches))
                # 推理或选择题的答案可能只在选项中出现。先确认文本匹配指标的适用范围。
                rows.append({
                    "case": case, "index": index, "arms": arms,
                    "in_history": bool(drqa_metric_max_over_ground_truths(
                        substring_exact_match_score, cases[case]["context"], gold)),
                    "in_question": bool(drqa_metric_max_over_ground_truths(
                        substring_exact_match_score, queries[index], gold)),
                })
    summary = {"in_history": sum(row["in_history"] for row in rows),
               "in_question": sum(row["in_question"] for row in rows)}
    for unit in units:
        results = [row["arms"][unit] for row in rows if row["in_history"]]
        summary[unit] = {"matchable_questions": len(results),
                         "first": sum(a["first"] for a in results),
                         "any_window": sum(a["any_window"] for a in results),
                         "median_ms_all": median(row["arms"][unit]["search_ms"] for row in rows)}
    protocol = {"diagnostic_only": True, "split": "dev", "panel_sha": digest(args.panel),
                "engine_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "runner_sha": digest(Path(__file__)), "upstream": UPSTREAM_REVISION, "nltk": resources,
                "lexical": LEXICAL_SPANS, "limit": args.limit, "scoring_units": units, "arm_order": ARM_ORDER}
    atomic_json(args.output, {"protocol": protocol, "rows": rows, "summary": summary})
    print(len(rows), summary, digest(args.output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("upstream", "config", "dataset", "panel", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--limit", default=10, type=int)
    args = parser.parse_args()
    if args.limit < 1 or args.output.exists():
        parser.error("Use a positive limit and a new output path")
    asyncio.run(run(args))
