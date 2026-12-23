"""为已完成的单组 Travel 开发配对补跑官方长上下文基线。"""

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from audit_travel_results import audit_external
from diagnose_travel_finalization import reconstructed_requests
from evaluate import native
from generation_gate import GenerationGate
from hy_memory_travel import METHOD as HY_MEMORY
from local_evaluation import write_json
from official_memoryarena_math import native_long_context_client, serve
from official_memoryarena_travel import (
    ArchivedExternalTravelMemory, EXTERNAL_CONTEXTS, complete_group, run_agent,
)
from product_baseline import fingerprint
from replay_travel_screen import travel_inputs, verify_plans
from smoke import digest
from travel_panels import LEGACY_SEED, freeze_panel


CONTROL = "long_context"


def run(root, reference, output, gate):
    """复用已复核的原生数据、执行器和对称收尾策略，从独立初态运行。"""
    audit = audit_external(root, reference)
    original = json.loads((reference / "travel.json").read_bytes())
    protocol = original["protocol"]
    if protocol["split"] != "dev":
        raise ValueError("Full Context control requires a completed Travel development run")
    final_step = bool(protocol.get("agent_final_response"))
    if gate.identity != protocol["generation_gate"] or not (gate.directory / "limit").is_file():
        raise ValueError("Full Context control requires the same shared generation gate")
    group, = audit["groups"]
    cmd, _, _ = native("travel", root)
    upstream, dataset, panel = (Path(cmd[cmd.index(flag) + 1]) for flag in ("--upstream", "--dataset", "--panel"))
    cases, _ = freeze_panel(dataset, panel, LEGACY_SEED)
    from env.env_server import app as env_app
    from env.env_systems import travel_env
    from env.env_systems.travel_planner_env import data_loader, eval as official_eval
    from openai import OpenAI
    import run_travel as runner

    frozen = data_loader._convert_row(cases[group])
    data = [frozen]
    source = Path(protocol["raw_logs"]) / f"{HY_MEMORY}-config.json"
    config = json.loads(source.read_bytes())
    model = protocol["model"]
    endpoint = protocol["endpoint"]
    if (config["agent"] != {"model_name": model, "backend": "openai", "base_url": endpoint}
            or config["memory"]["use_step_memory"] != protocol["use_step_memory"]
            or config["task_specific"]["max_steps"] != protocol["max_steps"]
            or config["env"]["env_config"]["judgement_mode"] != protocol["judgement_mode"]):
        raise ValueError("Archived native runner configuration differs from the verified protocol")

    credential = os.environ["BEST_MEMORY_API_KEY"]
    output.mkdir(mode=0o700)
    (output / EXTERNAL_CONTEXTS).mkdir()
    folder = output / CONTROL
    factory = native_long_context_client(upstream)
    memory = None

    def full_context(memory_system_name, user_id, server_url):
        nonlocal memory
        if memory_system_name != CONTROL or memory is not None:
            raise ValueError("Expected one empty native Full Context trajectory")
        memory = ArchivedExternalTravelMemory(factory(user_id), output / EXTERNAL_CONTEXTS, user_id)
        return memory

    with (patch.object(runner, "load_travel_data", return_value=data),
          patch.object(travel_env, "load_travel_data", return_value=data),
          patch.object(official_eval, "load_travel_data", return_value=data),
          patch.object(runner, "get_memory_system", side_effect=full_context),
          serve(env_app) as url,
          OpenAI(base_url=endpoint, api_key=credential, timeout=180, max_retries=0) as client):
        config["env"]["env_server_url"] = url
        config["memory"].update(memory_system_name=CONTROL, server_url=None)
        config["output"]["output_dir"] = str(folder)
        settings = protocol["generation"]["agent"]
        calls, _ = run_agent(runner, config, output, client, settings, final_step, gate, False)
        if not complete_group(folder, frozen, model):
            raise ValueError("Native Full Context did not submit the complete group")
        submission = runner.combine(model_name=model, output_dir=str(folder),
                                    submission_file_dir=str(folder / "submission"), mode="sole_planning")
        truth, _, _ = official_eval.load_ground_truth()
        plans = official_eval.load_submissions(submission)
        grades = [official_eval.check_person_full_pass(truth[frozen["id"], i], plans[frozen["id"], i])
                  for i in range(1, len(frozen["questions"]) + 1)]
        metrics = official_eval.evaluate(submission, model_name=model, memory_system=CONTROL)

    with TemporaryDirectory() as tmp:
        plans = verify_plans(folder, Path(tmp), protocol, CONTROL, cases, set())
    verified = sum(row["verified_response"] and row["response_model"] == model for row in calls)
    if verified != plans["steps"]:
        raise ValueError("Full Context gateway receipts do not cover the native steps")
    original_plan = json.loads((folder / f"generated_plan_{group}.json").read_bytes())
    seed, _ = next(travel_inputs(cases[group], original_plan["scratchpads"]))
    if seed not in memory.replies[0]["memory_prompt"]:
        raise ValueError("Native Full Context did not deliver the initial itinerary")

    # 用已归档的记忆上下文和原生工具结果重建请求，核对每一步实际收件。
    replay = {
        "protocol": protocol, "generation_audit": {CONTROL: calls},
        "external_context_archives": {memory.user_id: digest(memory.path)},
    }
    requests = list(reconstructed_requests(output.parent, replay, CONTROL, cases[group], raw_logs=output))
    if sum(r["verified_requests"] for _, r, _ in requests) != verified:
        raise ValueError("Full Context requests differ from the archived native run")
    write_json(output / "control.json", {
        "scope": "travel_final_response_diagnostic" if final_step else "travel_native_development_control",
        "source_receipt_sha256": audit["receipt_sha256"],
        "group": group, "native_metrics": metrics, "person_passes": grades, "generation": plans,
        "verified_requests": verified, "initial_itinerary_sha256": fingerprint(json.loads(seed)["final_plan"]),
        "initial_itinerary_delivered": True, "contexts_sha256": digest(memory.path),
        "gateway_sha256": digest(output / f"{CONTROL}-gateway.jsonl"),
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--generation-gate", type=Path, required=True)
    args = parser.parse_args()
    run(args.root, args.reference.resolve(), args.output.resolve(), GenerationGate(args.generation_gate))
