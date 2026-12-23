"""在已评分的 ALFWorld 开发历史上回放各执行证据层的交付消融。"""

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from statistics import median
from types import SimpleNamespace
from time import perf_counter

from agentmemorybench_adapter import AgentMemoryBenchMemory, TrajectoryModel
from benchmark_online import messages_digest, read_checkpoint
from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
from configured_candidate import CONFIGURED, MeasuredModel, request
from examples.evaluation_candidate import execution_examples, execution_examples_ablation
from official_alfworld import alfworld_scenes
from omni_dialogue import atomic_json
from smoke import digest


GROUPS = {"trace": ("action_trace",), "lesson": ("skill", "caution"), "example": ("example",)}
VARIANTS = {
    "full": (),
    "minus_trace": ("trace",),
    "minus_lesson": ("lesson",),
    "minus_example": ("example",),
    "base": tuple(GROUPS),
    "plus_trace": ("lesson", "example"),
    "plus_lesson": ("trace", "example"),
    "plus_example": ("trace", "lesson"),
}


def build_composers(embedding, model, directory, names):
    """写出在线入口可直接加载的 TOML，并验证实际配置仅有交付名额区别。"""
    base = asdict(execution_examples(embedding=embedding, model=model, config_file=None).config)
    configs, composers = {}, {}
    for name in names:
        removed = {layer for group in VARIANTS[name] for layer in GROUPS[group]}
        path = directory / f"{name}.toml"
        path.write_text("[bindings.composer.options.layer_limits]\n" + "".join(f'{layer} = 0\n' for layer in sorted(removed)))
        app = execution_examples_ablation(embedding=embedding, model=model, config_file=path)
        check = asdict(app.config)
        binding = next(item for item in check["bindings"] if item["name"] == "composer")
        expected = {"example": 3, **dict.fromkeys(removed, 0)}
        if binding["options"]["layer_limits"] != expected:
            raise ValueError("Ablation did not apply the intended evidence limits")
        composers[name] = BudgetComposer(CompositionConfig(**binding["options"]))
        binding["options"]["layer_limits"] = {"example": 3}
        if check != base:
            raise ValueError("Offline ablation changed settings outside evidence delivery")
        configs[name] = {"disabled_layers": sorted(removed), "toml_sha256": digest(path)}
    return configs, composers


def summarize(rows, variants):
    summary = {}
    for name in variants:
        changed = [row for row in rows if row[name]["delivery_sha256"] != row["full"]["delivery_sha256"]]
        layers = Counter()
        for row in rows:
            layers.update(row[name]["layers"])
        summary[name] = {
            "changed_requests": len(changed),
            "changed_scenes": len({row["scene"] for row in changed}),
            "counts_by_layer": dict(layers),
            "added_chars_median": median(row[name]["added_chars"] for row in rows),
        }
    return summary


def marginal_delivery(rows, variants):
    """比较只相差一层的装配，记录其他层开启时的交付变化和预算替补。"""
    available = {frozenset(VARIANTS[name]): name for name in variants}
    effects = {}
    for layer in GROUPS:
        for disabled, after in available.items():
            if layer in disabled or (before := available.get(disabled | {layer})) is None:
                continue
            changed = [row for row in rows if row[after]["delivery_sha256"] != row[before]["delivery_sha256"]]
            counts = Counter()
            for row in rows:
                counts.update(row[after]["layers"])
                counts.subtract(row[before]["layers"])
            remaining = [name for name in GROUPS if name not in disabled | {layer}]
            effects.setdefault(layer, {})["+".join(remaining) or "none"] = {
                "before": before,
                "after": after,
                "changed_requests": len(changed),
                "changed_scenes": len({row["scene"] for row in changed}),
                "layer_count_delta": {name: delta for name, delta in sorted(counts.items()) if delta},
                "median_chars_delta": median(row[after]["added_chars"] - row[before]["added_chars"] for row in rows),
            }
    return effects


def replay(args):
    raw = args.receipt.read_bytes()
    receipt = read_checkpoint(raw)
    protocol = receipt["protocol"]
    selection = protocol["evaluation"]["config"].get("candidate")
    screening = protocol.get("screening", {})
    if (protocol["bench"] != "alfworld" or protocol["mode"] != "online"
            or protocol["split"] != "train_valid" or screening.get("phase") == "holdout"
            or screening.get("formal") is not False
            or selection != {"preset": None, "factory": "examples.evaluation_candidate:execution_examples",
                             "toml_sha256": None}):
        raise ValueError("Expected the full execution candidate on an ALFWorld development screen")
    rows = receipt["rows"][:args.count]
    if (len(rows) != args.count or protocol["official_sha"]["train_valid.json"] != digest(args.catalogue)
            or any(row["recall_calls"] for row in rows)):
        raise ValueError("Expected a complete, replayable development prefix and matching catalogue")
    scenes = alfworld_scenes(args.catalogue)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    startup = perf_counter()
    model = TrajectoryModel(MeasuredModel(None, protocol["evaluation"]["config"]["model"]),
                            [answer for row in rows for answer in row["formation_outputs"]])
    launch = SimpleNamespace(candidate_preset=None, candidate_factory=selection["factory"], candidate_config=None)
    config = {"profile": CONFIGURED, "embedding_dir": args.embedding_dir, "budget": protocol["budget"],
              "limit": protocol["limit"], "candidate": (launch, request(launch)), "curator_model": model}
    names = list(dict.fromkeys(("full", *args.variants)))
    with closing(AgentMemoryBenchMemory(config)) as memory:
        pipeline = memory.memory.recall_strategy
        configs, composers = build_composers(pipeline.embedding, model.model, args.output, names)
        report = {"receipt_sha256": sha256(raw).hexdigest(), "script_sha256": digest(Path(__file__)),
                  "budget_chars": protocol["budget"], "limit": protocol["limit"],
                  "variants": configs, "attempted": len(rows), "phase": "development", "rows": []}
        for row in rows:
            arm = row["arms"]["best_memory"]
            history = arm["history"]
            first = next(i for i, line in enumerate(history) if line["role"] == "assistant")
            messages = history[:first]
            original_chars = sum(len(line.get("content") or "") for line in messages)
            measured = {"index": row["index"], "scene": scenes[row["index"]]}
            for name, composer in composers.items():
                pipeline.composer = composer
                delivered = memory.use_memory(protocol["bench"], messages)
                actual = messages_digest(delivered)
                delivery, = memory.take_recall_usage()["recall_deliveries"]
                memory.take_timings()
                if name == "full":
                    if actual != arm["initial_messages_sha"] or delivery != arm["recall_deliveries"][0]:
                        raise ValueError("Full SDK delivery differs from the frozen receipt")
                    full_input = memory.augmented[protocol["bench"]]
                elif delivery["layers"].keys() & set(configs[name]["disabled_layers"]):
                    raise ValueError("A disabled evidence layer reached the native request")
                measured[name] = {"delivery_sha256": actual, "layers": delivery["layers"],
                                  "added_chars": sum(len(line.get("content") or "") for line in delivered) - original_chars}
            pipeline.composer = composers["full"]
            memory.augmented[protocol["bench"]] = full_input
            start = model.formation.cursor
            processors = memory.update_memory(protocol["bench"], history, {}, observed_reward=arm["environment_reward"])
            if processors != row["processor_runs"] or model.formation.cursor - start != len(row["formation_outputs"]):
                raise ValueError("SDK formation differs from the frozen receipt")
            report["rows"].append(measured)
            print("Replayed", len(report["rows"]), "/", len(rows), flush=True)
        model.formation.finish_replay()
        report.update(verified_formation_responses=model.formation.cursor, online_model_calls=0,
                      scenes=len({row["scene"] for row in report["rows"]}),
                      summary=summarize(report["rows"], names),
                      marginal_delivery=marginal_delivery(report["rows"], names),
                      elapsed_seconds=round(perf_counter() - startup, 3))
    atomic_json(args.output / "delivery.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("receipt", "catalogue", "embedding-dir", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--count", type=int, default=25)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS,
                        default=["minus_trace", "minus_lesson", "minus_example", "base"])
    args = parser.parse_args()
    if args.count < 1:
        parser.error("Expected at least one replayed request")
    replay(args)


if __name__ == "__main__":
    main()
