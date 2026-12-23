"""模拟购物的空记忆对照。首件商品复用相同模型动作，环境、记忆与判分分别执行。"""

from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from smoke import digest


def fingerprint(value):
    """按稳定表示核对动作请求、回答、环境观察和实际写入。"""
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def opening_seed(row):
    """只从本组成功执行过的首件商品恢复动作。后面步骤出错也不能重抽起点。"""
    for name, current in row["arms"].items():
        for arm in [*row.get("previous_attempts", {}).get(name, []), current]:
            first = arm["episodes"][0]
            if first["error"] or not first["turns"] or first["replayed"]:
                continue
            logs = arm["native_logs"]
            summary, = (Path(p) for p in logs if Path(p).parent.name == "step_results")
            if digest(summary) != logs[str(summary)]:
                raise ValueError("Shopping opening summary changed")
            path = Path(json.loads(summary.read_bytes())["steps"][0]["log_file"])
            if digest(path) != logs[str(path)]:
                raise ValueError("Shopping opening interaction changed")
            # 跳过原生固定示例，只读此步实际发生的模型交互。
            turns = json.loads(path.read_bytes())["experiences"][0]["turns"][1:]
            if len(turns) != first["turns"]:
                raise ValueError("Incomplete shopping opening")
            return first, turns
    return None


def opening_inputs(runner, turns):
    """官方日志合并相邻观察与提示，按 run_episode 的实际拼接次序复原每轮请求。"""
    history = turns[0]["input_messages"][:-1]
    inputs = []
    for i, turn in enumerate(turns):
        # 首次提示带记忆。后续每轮先记录环境观察，再将相同内容作为下一次用户提示追加。
        prompt = turn["input_messages"][-1]
        if i:
            history = inputs[-1] + [turns[i - 1]["output_message"], prompt]
        inputs.append(runner._clone_api_messages(history) + [prompt])
    return inputs


def run_opening(runner, episode, kwargs, seed):
    """仍由官方智能体解析响应和操作商店，禁止从输入不同的位置复用动作。"""
    create = runner.WebShopAgent._create_completion
    exchanges = []
    expected = opening_inputs(runner, seed[1]) if seed else []

    def act(agent, messages):
        request = [agent.model_name, agent.temperature, agent.max_tokens, agent.system_prompt, messages]
        if seed is None:
            raw = create(agent, messages)
        else:
            first, turns = seed
            i = len(exchanges)
            if i >= len(turns) or expected[i] != messages:
                raise ValueError("Shopping environment diverged before action")
            output = turns[i]["output_message"]
            raw = output["content"]
            agent._last_reasoning_content = output["reasoning_content"]
            agent._last_raw_output = raw
            if fingerprint([request, output]) != first["exchanges"][i]:
                raise ValueError("Shopping opening action differs from original exchange")
        message = runner._normalize_api_message("assistant", raw, agent._last_reasoning_content)
        exchanges.append(fingerprint([request, message]))
        return raw

    with patch.object(runner.WebShopAgent, "_create_completion", act):
        result = episode(**kwargs)
    return result, {"replayed": seed is not None, "exchanges": exchanges}


def matching_opening(row):
    """检查原始首步、补跑和两侧最终首步的唯一来源与完整结果。"""
    attempts = [arm["episodes"][0] for name, current in row["arms"].items()
                for arm in [*row.get("previous_attempts", {}).get(name, []), current]]
    completed = [first for first in attempts if not first["error"] and first["turns"]]
    if not completed:
        return
    if sum(not first["replayed"] for first in completed) != 1:
        raise ValueError("Shopping group requires one generated opening")
    if any(first["exchanges"] != completed[0]["exchanges"] or first["memory_sha"] != completed[0]["memory_sha"]
           or first["done"] != completed[0]["done"] for first in completed):
        raise ValueError("Opening exchanges or observations differ between shopping arms")
