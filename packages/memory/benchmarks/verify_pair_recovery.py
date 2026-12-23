"""离线核对 OmniMemEval 和 MemoryAgentBench 恢复链，不重试请求或读取参考答案。"""

import argparse
import hashlib
import json
from pathlib import Path


def verify(paths: list[Path]) -> dict:
    """相邻回执必须来自同一完整面板，且只给未完成的配对追加一次尝试。"""
    hashes = []
    rounds = []
    prior = {}
    for step, path in enumerate(paths):
        raw = path.read_bytes()
        hashes.append(hashlib.sha256(raw).hexdigest())
        doc = json.loads(raw)
        # 严格区分布尔判分与数值 0/1，忽略对象键的序列化顺序。
        protocol = json.dumps(doc["protocol"], sort_keys=True, allow_nan=False)
        if step == 0:
            frozen = protocol
            options = doc["protocol"]
            if "primary_metric" in options:
                from official_memoryagentbench import jointly_valid
                args = (options["arms"], options["primary_metric"])
            else:
                from omni_dialogue import jointly_valid
                args = (options["profiles"],)
        elif protocol != frozen:
            raise ValueError("Recovery protocol changed")

        rows = {(r["case"], r["index"]): r for r in doc["rows"]}
        if (not rows or len(rows) != len(doc["rows"]) or len(rows) != options["questions"]
                or (step and rows.keys() != prior.keys())):
            raise ValueError("Recovery panel changed or is incomplete")

        if step == 0:
            if any(row.get("previous_attempts") for row in rows.values()):
                raise ValueError("Start with the original receipt")
        else:
            retried = recovered = 0
            for key, previous in prior.items():
                current = rows[key]
                expected = previous
                if not jointly_valid(previous, *args):
                    retried += 1
                    recovered += int(jointly_valid(current, *args))
                    # 只准替换两臂结果，失败当时的两臂与此前所有尝试必须完整保留。
                    expected = dict(previous, arms=current["arms"],
                                    previous_attempts=[*previous.get("previous_attempts", []), previous["arms"]])
                if json.dumps(current, sort_keys=True, allow_nan=False) != json.dumps(
                    expected, sort_keys=True, allow_nan=False
                ):
                    raise ValueError("Recovery changed a settled pair, its identity or its attempt history")
            rounds.append({"preserved": len(rows) - retried, "retried": retried, "recovered": recovered})
        prior = rows

    return {"receipts_sha256": hashes, "rounds": rounds,
            "valid": sum(jointly_valid(r, *args) for r in prior.values()), "questions": len(prior)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("recoveries", type=Path, nargs="+")
    cli = parser.parse_args()
    print(json.dumps(verify([cli.original, *cli.recoveries])))
