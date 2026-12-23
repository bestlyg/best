"""为执行与报告共用的题目先后顺序契约。"""

from hashlib import sha256


def hash_key(seed: str, value: str) -> str:
    return sha256(f"{seed}:{value}".encode()).hexdigest()


ARM_ORDER = "balanced-by-history-v2"


def candidate_first_questions(selected, seed):
    """按完整面板独立排列历史和题目。每份历史及全局的两臂先行次数至多相差一次。"""
    order = sorted(
        map(tuple, selected),
        key=lambda key: (hash_key(seed, f"{ARM_ORDER}:history:{key[0]}"),
                         hash_key(seed, f"{ARM_ORDER}:question:{key[0]}:{key[1]}")),
    )
    return set(order[::2])



def check_arm_order(method, rows, selected, seed, arms):
    """复算完整面板的先行分配并校验本次保存的题目顺序。"""
    if method != ARM_ORDER:
        raise ValueError("Unknown evaluation arm order")
    candidate_first = candidate_first_questions(selected, seed)
    for row in rows:
        expected = arms[::-1] if (row["case"], row["index"]) in candidate_first else arms
        if row["arm_order"] != expected or set(row["arms"]) != set(arms):
            raise ValueError("Evaluation row differs from the frozen arm order")
