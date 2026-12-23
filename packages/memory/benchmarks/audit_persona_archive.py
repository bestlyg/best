"""只读核对 Maasv 的 PersonaMem-v2 归档和原始选项判分。只发布统计及指纹。"""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import sys
import tarfile

from omni_dialogue import OMNI_REVISION, digest
from prepare_persona_ledger import BENCHMARK_SHA, LEDGER_SHA, load_benchmark
from product_baseline import BUDGET, fingerprint


ARCHIVE_SHA = "63eadd5dfa58bb85f5502fae56933a392aaf534140789343435b49fc9dc475eb"
VERSION = "maasv_v0448_pmv2_r2"


def audit(root: Path) -> dict:
    """将公开的全局行号映射到原生用户和用户内题号，核对两套选项顺序。"""
    upstream = root / "upstream/OmniMemEval-ff13e4a5"
    git = ["git", "-C", str(upstream)]
    if (subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != OMNI_REVISION
            or subprocess.check_output([*git, "status", "--porcelain", "--", "scripts"])):
        raise ValueError("Expected a clean frozen OmniMemEval evaluator")
    sys.path.insert(0, str(upstream / "scripts"))
    from personamem_v2.pm_common import result_key_for
    from personamem_v2.pm_responses import extract_choice_answer
    from personamem_v2.pm_search import build_options, parse_user_query

    persona = root / "data/persona-full-ed956dea"
    ledger = load_benchmark(persona, persona / "official-benchmark.json")
    if any(digest(persona / row["history"]) != row["sha256"] for row in ledger.values()):
        raise ValueError("Different official Persona history")
    archive = root / "assets/omni-top-contexts/maasv-omnimemeval-pmv2-20261101-r2.tar.gz"
    if digest(archive) != ARCHIVE_SHA:
        raise ValueError("Different published Persona archive")
    base = f"maasv-omnimemeval-pmv2-20261101-r2/results/maasv-{VERSION}/maasv_pm_"
    with tarfile.open(archive, "r:gz") as tar:
        searches = json.load(tar.extractfile(base + "search_results.json"))
        answers = json.load(tar.extractfile(base + "responses.json"))
        grades = json.load(tar.extractfile(base + "grades.json"))
    users, categories = Counter(), Counter()
    contexts, lengths = [], []
    correct = same_order = 0
    with (persona / "benchmark/text/benchmark.csv").open(newline="", encoding="utf-8") as stream:
        for i, row in enumerate(csv.DictReader(stream)):
            user = row["persona_id"]
            index = users[user]
            users[user] += 1
            categories[row["pref_type"]] += 1
            # 发布记录的 key 使用全局行号，不能按该字段推断记忆的用户归属。
            key = result_key_for(VERSION, i)
            search, = searches[key]
            response = answers[key]
            result, = response["results"]
            question = parse_user_query(row["user_query"])
            options, label = build_options(row["correct_answer"], row["incorrect_answers"], i)
            context = search["search_context"]
            passed, _ = extract_choice_answer(result["answer"], label)
            if (search["row_idx"] != i or search["persona_id"] != int(user) or not context.strip()
                    or any(r["key"] != key or r["status"] != "success" or r["question"] != question
                           or r["category"] != row["pref_type"] or r["all_options"] != options
                           or r["golden_answer"] != label for r in (search, response))
                    or passed is not result["is_correct"] or grades["user_scores"][key]["correct_runs"] != int(passed)):
                raise ValueError(f"Published Persona row or grade differs at row {i}")
            correct += passed
            contexts.append([user, index, sha256(context.encode()).hexdigest()])
            lengths.append(len(context))
            # 比较选项文本顺序，忽略标签格式，不读取旧模型答案做任何检索决策。
            ordered = [row["correct_answer"], *json.loads(row["incorrect_answers"])]
            random.Random(i).shuffle(ordered)
            if "\n".join(f"({k}) {v}" for k, v in zip("abcd", ordered, strict=True)) != options:
                raise ValueError("Unexpected Omni option encoding")
            same_order += (sha256(json.dumps(ordered, ensure_ascii=False).encode()).hexdigest()
                           == ledger[user]["ordered_options_sha"][index])
    n = len(lengths)
    metrics = grades["metrics"]
    if (users != {u: len(v["ordered_options_sha"]) for u, v in ledger.items()}
            or not (len(searches) == len(answers) == len(grades["user_scores"]) == n
                    == metrics["total_questions"] == metrics["total_runs"])
            or metrics["accuracy"] != correct / n):
        raise ValueError("Different published Persona denominator or score")
    return {
        "archive_sha256": ARCHIVE_SHA, "csv_sha256": BENCHMARK_SHA, "ledger_sha256": LEDGER_SHA,
        "auditor_sha256": digest(Path(__file__)), "omni_revision": OMNI_REVISION,
        "users": len(users), "questions": n, "categories": categories, "verified_correct": correct,
        "published_accuracy": correct / n, "same_option_order_as_native": same_order,
        "contexts_sha256": fingerprint(contexts), "budget_chars": BUDGET,
        "min_chars": min(lengths), "max_chars": max(lengths), "mean_chars": sum(lengths) / n,
        "over_budget": sum(size > BUDGET for size in lengths),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.home() / "best-memory-eval")
    args = parser.parse_args()
    print(json.dumps(audit(args.root), indent=2, sort_keys=True))
