"""从独立于答题结果的开发池重放分层取样。只在离线统计与复核时读取元数据。"""

from argparse import Namespace
import json

from evaluation_tiers import sample
from product_baseline import fingerprint
from smoke import digest


def verify_draw(screen, panel, population):
    """重新生成种子、完整池摘要和有序题单，拒绝同池换题或将旧题单标成新批次。"""
    args = Namespace(screen=screen["tier"], rotation=screen["rotation"],
                     all_development_histories=screen.get("all_development_histories", False),
                     development_prefix=screen.get("development_prefix"))
    sample(args, panel, population)
    # JSON 持久化后题目身份由元组变成数组，按原指纹的序列化规则比较。
    if fingerprint({k: screen[k] for k in args.selection}) != fingerprint(args.selection):
        raise ValueError("Development draw differs from the registered population or rotation")


def verify_dialogue_draw(protocol, path, data):
    """仅使用冻结的开发题目，按原始消息与问题长度复原抽样特征。"""
    panel = json.loads(path.read_bytes())
    if (digest(path) != protocol["panel"] or panel["kind"] != protocol["kind"]
            or panel["seed"] != protocol["seed"] or panel["dataset_sha256"] != protocol["dataset"]):
        raise ValueError("Different dialogue development pool")
    dev = panel["panels"]["dev"]
    wanted = {case for case, _ in dev}
    features = {}
    for case, history, questions in data:
        if case not in wanted:
            continue
        size = sum(len(message[-1]) for message in history)
        for index, question, _, category, _ in questions:
            features[case, index] = (category, size, len(question))
    population = [(tuple(k), *features[tuple(k)]) for k in dev]
    verify_draw(protocol["screening"], protocol["kind"], population)
