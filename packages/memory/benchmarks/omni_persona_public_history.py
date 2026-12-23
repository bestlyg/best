"""按已批准的公开历史组织原生 Persona 题单，一次写入、逐题配对。"""

import argparse
import asyncio
import csv
import json
from pathlib import Path

from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
from generation_gate import GenerationGate
from local_evaluation import write_json
import omni_dialogue as omni
import omni_persona as persona
from omni_persona_matched_memos import run_pair, verify_group
from prepare_persona_ledger import BENCHMARK_SHA, LEDGER_SHA, load_benchmark
from product_baseline import fingerprint


def public_tasks(root, scope_path, case, count):
    """正式题表和封存清单共同约束开发入口，在通过范围核验后才读取历史正文。"""
    omni.load_omni_sources(root / "upstream/OmniMemEval-ff13e4a5")
    from personamem_v2.pm_search import build_options, parse_user_query

    root = (root / "data/persona-full-ed956dea").resolve()
    ledger = load_benchmark(root, root / "official-benchmark.json")
    scope = json.loads(scope_path.read_bytes())
    sealed_path = Path(__file__).with_name("holdout-panel-v1.json")
    sealed_sha = omni.digest(sealed_path)
    approved = {r["case"]: r for r in scope["histories"]}
    if (scope["summary"]["csv_sha256"] != BENCHMARK_SHA
            or scope["summary"]["official_32k_ledger_sha256"] != LEDGER_SHA
            or scope["summary"]["sealed_panel_sha256"] != sealed_sha
            or sealed_sha != "e1d01a44bfdf49f66db3254c21df48390caf5351911db7e77c86ac3d1eb123ca"):
        raise ValueError("Persona public scope does not match the official panel")
    sealed = {r["case"] for r in json.loads(sealed_path.read_bytes())["protocol"]["panel"] if r["bench"] == "persona"}
    sealed_digests = {ledger[user]["sha256"] for user in sealed}
    if (case not in approved or case in sealed or ledger[case]["sha256"] in sealed_digests
            or approved[case]["history_sha256"] != ledger[case]["sha256"]):
        raise ValueError("Persona history is outside the approved public scope")
    history = (root / ledger[case]["history"]).resolve()
    if not history.is_relative_to(root) or omni.digest(history) != ledger[case]["sha256"]:
        raise ValueError("Persona history fingerprint differs")
    tasks = []
    with (root / "benchmark/text/benchmark.csv").open(newline="", encoding="utf-8") as stream:
        for row_idx, row in enumerate(csv.DictReader(stream)):
            if row["persona_id"] != case:
                continue
            query = parse_user_query(row["user_query"])
            options, label = build_options(row["correct_answer"], row["incorrect_answers"], row_idx)
            identity = {"case": case, "index": len(tasks), "row_idx": row_idx,
                        "history_sha256": ledger[case]["sha256"], "query_sha256": fingerprint(query),
                        "options_sha256": fingerprint(options)}
            tasks.append((identity, history, query, options, label, None))
    if len(tasks) != approved[case]["questions"] or count is not None and not 1 <= count <= len(tasks):
        raise ValueError("Persona public question count differs")
    return tasks[:count]


async def run(args):
    tasks = public_tasks(args.root, args.scope, args.case, args.count)
    native = {"model": persona.MODEL, "answer_thinking": False, "answer_max_tokens": 8192,
              "csv_sha256": BENCHMARK_SHA, "omni_revision": omni.OMNI_REVISION,
              "units_sha256": fingerprint([task[0] for task in tasks]),
              "task_inputs": {"protocol": "persona-public-history-v1", "scope_sha256": omni.digest(args.scope)}}
    if args.plan:
        print(json.dumps({**native, "questions": [task[0] for task in tasks]}))
        return
    if args.verify:
        document = json.loads(args.output.read_bytes())
        protocol = document["protocol"]
        manifest = args.output.parent / "auxiliary/manifest.json"
        if (protocol != json.loads(args.output.with_suffix(".plan.json").read_bytes())
                or any(protocol.get(k) != value for k, value in native.items())
                or protocol["auxiliary"]["manifest_sha256"] != omni.digest(manifest)):
            raise ValueError("Saved Persona protocol or auxiliary manifest differs")
        models = json.loads(manifest.read_bytes())
        spec = AuxiliaryModels(**models["configuration"])
        spec.verify_catalog({"data": models["registered"]})
        verification = await verify_group(protocol, tasks, document, spec, receipt=args.output)
        if verification != document["verified"]:
            raise ValueError("Saved Persona score or audit coverage differs")
        write_json(args.output.with_suffix(".verified.json"), verification)
    else:
        if args.worker is None or args.worker_audit is None or args.generation_gate is None:
            raise ValueError("A dedicated MemOS worker and the shared generation gate are required")
        document = await run_pair(args, native, tasks[0], advanced_first=not args.memos_first,
                                  gate=GenerationGate(args.generation_gate), group=tasks)
        verification = document["verified"]
    print(json.dumps(verification), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--scope", required=True, type=Path)
    parser.add_argument("--case", required=True)
    parser.add_argument("--count", type=int, help="只运行该历史的前 N 题，用于公开开发验收")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--worker")
    parser.add_argument("--worker-audit", type=Path)
    parser.add_argument("--generation-gate", type=Path)
    parser.add_argument("--auxiliary-config", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--memos-first", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--plan", action="store_true")
    modes.add_argument("--verify", action="store_true")
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
