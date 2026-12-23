"""MemoryArena 组团旅行的原始分组和冻结的行程划分。"""

from contextlib import contextmanager
from fcntl import LOCK_EX, flock
from hashlib import sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from evaluation_tiers import read_control
from official_memoryarena_math import DATA_REVISION
from product_baseline import PRODUCT, fingerprint

DATA_SHA = "2f955d444f6f3ad3c5da2064359ab19f8fc1f90621ff9d00723a450a009c3732"
DATA_PATH = "data/memoryarena-da1a37c8/group_travel_planner/data.jsonl"
LEGACY_SEED = "best-memory-arena-travel-v1"
ITINERARY_SEED = "best-memory-arena-travel-v2"
ITINERARY_SHA = "66b45739e9e8744934ee25e465643be2427d2c66311872da45e0315b6707d632"
ITINERARY_MANIFEST = "memoryarena-travel-panels-v2.json"


def group_slots(protocol):
    """原生环境、Agent 和记忆在组间重置。只排除同批其他组及本次抽样标签。"""
    selection = protocol["screening"]
    evaluation = protocol["evaluation"]
    if (selection["panel"] != "travel" or selection["formal"] or protocol["split"] != "dev"
            or evaluation["track"] != "development" or evaluation["config"]["profile"] != PRODUCT
            or selection["units"] != protocol["groups"] or selection["initial_state"] != "empty"):
        raise ValueError("Travel control requires a recommended development run")
    common = {k: v for k, v in protocol.items()
              if k not in ("engine_sha", "raw_logs", "groups", "screening", "evaluation")}
    common["evaluation"] = {k: v for k, v in evaluation.items() if k != "commit"}
    pool = fingerprint(["long_context", common, selection["population_sha256"], selection["sampler_sha256"]])
    return {key: fingerprint([pool, key]) for key in protocol["groups"]}


def register_groups(directory, output):
    """只发布已完成整组配对的索引。原件和逐组计划摘要沿用整批登记记录。"""
    doc, stats = read_control(output, "long_context")
    if stats["failed"] or stats["valid"] != len(doc["rows"]):
        raise ValueError("Incomplete travel controls")
    for slot in group_slots(doc["protocol"]).values():
        with NamedTemporaryFile("w", dir=directory, delete=False) as tmp:
            tmp.write(str(output.resolve()))
        Path(tmp.name).replace(directory / slot)


def reuse_groups(directory, protocol, groups):
    """按组读取已验证的原生计划。禁止复用单个人、同一底稿的其他变体或旧分数。"""
    plans, sources = {}, {}
    count = 0
    for key, slot in group_slots(protocol).items():
        pointer = directory / slot
        if not pointer.is_file():
            continue
        source = Path(pointer.read_text())
        if not source.is_file():
            continue
        doc, stats = read_control(source, "long_context")
        old = doc["protocol"]
        indices = [r["index"] for r in doc["rows"] if r["case"] == key]
        if (stats["failed"] or group_slots(old).get(key) != slot
                or indices != list(range(1, len(groups[key]["questions"]) + 1))):
            raise ValueError("Different travel protocol or incomplete group")
        filename = f"generated_plan_{key}.json"
        data = (Path(old["raw_logs"]) / "long_context" / filename).read_bytes()
        if sha256(data).hexdigest() != stats["plans"][key]:
            raise ValueError("Travel baseline plan changed")
        plans[filename] = data
        sources[key] = {"receipt_sha256": stats["receipt_sha256"], "plan_sha256": stats["plans"][key],
                        "tier": stats["tier"], "rotation": stats["rotation"]}
        count += len(indices)
    if plans:
        protocol["screening"].update(group_controls=sources, reused=count)
    return plans


def usage_record(directory: Path, split: str) -> Path:
    """整批行程绑定同一个不可变清单，不因更换输出目录或提交而获得第二次首次使用。"""
    return directory / "validation-exposure" / "travel" / fingerprint([ITINERARY_SHA, split])


@contextmanager
def itinerary_dispatch(directory: Path):
    """小样与正式派发共用一把锁，防止同一底稿同时被两轮首次使用。"""
    folder = usage_record(directory, "validation").parent
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / ".dispatch.lock").open("a") as lease:
        flock(lease, LOCK_EX)
        yield folder


def register_validation_probe(directory, cases, panel, selected, output):
    """占用整个底稿，保留本次实际运行的一个旅行组。"""
    (group,) = selected
    if fingerprint(panel) != ITINERARY_SHA or group not in panel["validation"]:
        raise ValueError("Expected one group from the registered Travel validation split")
    itinerary = itinerary_ids({group: cases[group]})[group]
    run = fingerprint(str(output.resolve()))
    with itinerary_dispatch(directory) as folder:
        if usage_record(directory, "validation").exists():
            raise ValueError("The full Travel validation split has already been scheduled")
        marker = folder / f"probe-{itinerary}"
        try:
            with marker.open("x") as stream:
                stream.write(run)
        except FileExistsError:
            raise ValueError("This Travel itinerary has already been reserved by a validation probe") from None
    return {"group": group, "itinerary": itinerary, "run_sha256": run}


def load_cases(dataset):
    """校验与解析使用同一份官方数据，避免汇总和运行时使用不同版本。"""
    raw = dataset.read_bytes()
    if sha256(raw).hexdigest() != DATA_SHA:
        raise ValueError("Unexpected official travel dataset")
    return {str(row["id"]): row for row in map(json.loads, raw.splitlines())}


def itinerary_ids(cases):
    """分割面板和重抽区间都以起始行程为单位，旅行者变体不能增加独立样本数。"""
    return {key: fingerprint(case["base_person"]["daily_plans"]) for key, case in cases.items()}


def plan_split(cases, previous):
    """同一基础行程的所有变体归入同一划分。已用行程全部归开发，其余按天数分层。"""
    origins, days = itinerary_ids(cases), {}
    queries = {}
    for key, case in cases.items():
        base = case["base_person"]
        plan = origins[key]
        days[plan] = len(base["daily_plans"])
        for text in (base["query"], *case["questions"]):
            query = fingerprint(" ".join(text.casefold().split()))
            if queries.setdefault(query, plan) != plan:
                raise ValueError("Travel request shared across different base itineraries")
    old = {k: {origins[i] for i in previous[k]} for k in ("dev", "holdout")}
    used = old["dev"] | old["holdout"]
    seed = ITINERARY_SEED
    remaining = sorted(days.keys() - used, key=lambda k: (days[k], fingerprint([seed, k])))
    # 按完整行程交替分配。出现奇数时将多出的一份留给最终测试。
    splits = {"dev": used, "validation": set(remaining[1::2]), "test": set(remaining[::2])}
    groups = {s: [k for k in cases if origins[k] in plans] for s, plans in splits.items()}
    sizes = {s: sum(len(cases[k]["questions"]) for k in ids) for s, ids in groups.items()}
    manifest = {"dataset_sha": previous["dataset_sha"], "seed": seed, "questions": sizes, **groups}
    return manifest, origins, days, len(old["dev"] & old["holdout"])


def freeze_panel(dataset: Path, panel_path: Path, seed: str):
    """先重建已使用的原始划分，再按完整起始行程生成预登记的三批题单。"""
    groups = load_cases(dataset)
    legacy = LEGACY_SEED if seed == ITINERARY_SEED else seed
    ordered = sorted(groups, key=lambda key: sha256(f"{legacy}:{key}".encode()).digest())
    if len(ordered) != 270:
        raise ValueError("Unexpected travel group count")
    panel = {"dataset_sha": DATA_SHA, "dataset_revision": DATA_REVISION, "seed": legacy}
    counts = {}
    position = 0
    for split in ("dev", "holdout"):
        selected, count = [], 0
        while count < 140:
            key = ordered[position]
            position += 1
            selected.append(key)
            count += len(groups[key]["questions"])
        panel[split] = selected
        counts[split] = count
    panel["questions"] = counts
    if seed == ITINERARY_SEED:
        panel, _, _, _ = plan_split(groups, panel)
        if fingerprint(panel) != ITINERARY_SHA:
            raise ValueError("Travel itinerary split differs from preregistration")
    if panel_path.exists():
        if json.loads(panel_path.read_text()) != panel:
            raise ValueError("Frozen travel panel differs")
    else:
        panel_path.parent.mkdir(parents=True, exist_ok=True)
        with panel_path.open("x") as stream:
            stream.write(json.dumps(panel, indent=2) + "\n")
    return groups, panel
