"""在同一冻结公开开发组上运行 MAGE 原生 Shopping。"""

import argparse
from contextlib import contextmanager
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch

from audit_mage_webshop import audit, audit_gateway, checkout_log, checkout_prices, development_entry, read_json
from generation_gate import GenerationGate
from local_evaluation import write_json
from official_memoryarena_math import GatewayChatClient
from product_baseline import fingerprint
from shopping_assets import verify_asset_receipt


MAGE_REVISION = "868e36bd3bdb378250f2f7457af5960193c9598c"
MAGE_ARCHIVE_SHA = "d21ef83465f5aa4690b09210bb77bcd3302f9f25ce30e8c779e5d4c8d5d172d2"
MAGE_ATTRIBUTES_SHA = "cf78667548a71786e1d9049c24b802e48e1084ad4bb021cae56ce1f6d96954a3"
TURN_LIMIT = 20
TIMEOUT = 180
STORE_START_TIMEOUT = 180


class ShoppingGateway(GatewayChatClient):
    """MAGE 借用由宿主管理的模型连接，组上下文退出时由宿主统一释放。"""

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


def frozen_bundle(group, own, panel_path, panel, panel_sha, dataset):
    """按开发派发或已完成回执验证题目，仅将原问题交给 MAGE。"""
    entry = development_entry(group, own, panel, panel_sha)
    raw = dataset.read_bytes()
    if sha256(raw).hexdigest() != panel["dataset_sha256"]:
        raise ValueError("Shopping dataset differs from the frozen panel")
    task, _ = read_json(panel_path.parent / entry["task_file"], entry["sha256"])
    bundle = next(row for line in raw.splitlines() if (row := json.loads(line))["id"] == group)
    expected = [item["target_asin"] for item in bundle["answers"]]
    if (len(expected) != len(bundle["questions"]) or not expected or not all(expected)
            or expected != [item["target_asin"] for item in task["steps"]]):
        raise ValueError("Incomplete Shopping bundle")
    model_input = {"id": group, "questions": bundle["questions"],
                   "answers": [{"target_asin": ""} for _ in expected]}
    return model_input, expected


@contextmanager
def run_store(args, mage, native):
    """隔离原生环境进程，子进程只继承运行 Java 和 Python 所需配置。"""
    worker = Path(__file__).with_name("mage_webshop_store.py")
    address_file = native / "store-address.json"
    env = {key: os.environ[key] for key in ("PATH", "LANG", "JAVA_HOME") if key in os.environ}
    env.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1")
    command = [str(args.worker_python.absolute()), "-B", str(worker), str(mage), str(args.assets),
               str(args.human_attributes), str(args.dataset), str(address_file)]
    if args.preclean_product_catalog:
        command.append("--preclean-product-catalog")
    elif args.stream_product_catalog:
        command.append("--stream-product-catalog")
    with (native / "store.log").open("wb") as log:
        process = subprocess.Popen(command, cwd=native, env=env, stdout=log, stderr=log)
        started = monotonic()
        ready_seconds = None
        try:
            deadline = started + STORE_START_TIMEOUT
            while True:
                if (exit_code := process.poll()) is not None:
                    raise RuntimeError(f"Native MAGE store exited with status {exit_code} before evaluation")
                if address_file.is_file():
                    break
                if monotonic() >= deadline:
                    raise TimeoutError(f"Native MAGE store did not bind within {STORE_START_TIMEOUT} seconds")
                sleep(0.2)
            port = json.loads(address_file.read_bytes())["port"]
            ready_seconds = round(monotonic() - started, 3)
            yield f"http://127.0.0.1:{port}"
        finally:
            exit_before_cleanup = process.poll()
            if exit_before_cleanup is None:
                process.terminate()
            try:
                exit_code = process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                exit_code = process.wait()
            write_json(native / "store-process.json", {
                "startup_timeout_seconds": STORE_START_TIMEOUT, "ready_seconds": ready_seconds,
                "exit_before_cleanup": exit_before_cleanup, "process_exit": exit_code,
            })


def run(args):
    """保留 MAGE 自己的动作及状态，固定生成参数和评分协议。"""
    panel, panel_sha = read_json(args.panel)
    own, own_sha = read_json(args.best_memory_receipt)
    model_input, expected = frozen_bundle(args.group, own, args.panel, panel, panel_sha, args.dataset)
    protocol = own["protocol"]
    gate = GenerationGate(args.generation_gate)
    if gate.identity != protocol["generation_gate"] or not (gate.directory / "limit").is_file():
        raise ValueError("MAGE requires the same initialized generation gate as Advanced")
    for asset, pinned in ((args.mage_archive, MAGE_ARCHIVE_SHA), (args.human_attributes, MAGE_ATTRIBUTES_SHA)):
        with asset.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != pinned:
                raise ValueError(f"Unexpected MAGE artifact: {asset.name}")
    asset_proof = verify_asset_receipt(args.assets, protocol["assets_sha256"], args.asset_verification_receipt)
    endpoint = protocol["endpoint"]
    contract = {
        "group": args.group, "model": protocol["model"], "endpoint_sha256": fingerprint(endpoint),
        "temperature": protocol["temperature"], "top_p": 1, "thinking": False,
        "output_tokens": protocol["agent_budget"], "timeout": TIMEOUT, "gate": gate.identity,
        "panel_sha256": panel_sha, "original_shopping_receipt_sha256": own_sha,
        "mage_revision": MAGE_REVISION, "mage_source_sha256": MAGE_ARCHIVE_SHA,
        "mage_attributes_sha256": MAGE_ATTRIBUTES_SHA, "asset_verification": asset_proof,
        "native_steps_per_subtask": TURN_LIMIT, "judge_retries": 0, "retry_empty_stop": True,
    }
    if args.stream_product_catalog or args.preclean_product_catalog:
        worker = Path(__file__).with_name("mage_webshop_store.py")
        contract["product_catalog_loader"] = {
            "mode": "streaming-preclean" if args.preclean_product_catalog else "streaming",
            "worker_sha256": sha256(worker.read_bytes()).hexdigest(),
        }
    args.output.mkdir(mode=0o700)
    write_json(args.output / "contract.json", contract)
    if args.preflight:
        return

    from openai import OpenAI

    with tarfile.open(args.mage_archive) as archive:
        archive.extractall(args.output / "source", filter="data")
    mage = args.output / "source" / f"MAGE-{MAGE_REVISION}"
    sys.path.insert(0, str(mage))
    from agentcore.llm import LLMBackend as backend
    from benchmark import evaluate

    original_init = backend.VLLMLLM.__init__

    def aligned_init(llm, config):
        if config.llm_name != protocol["model"] or config.base_url != endpoint:
            raise ValueError("Unexpected MAGE model configuration")
        config.temperature = protocol["temperature"]
        config.top_p = 1
        config.enable_thinking = False
        config.max_output_tokens = protocol["agent_budget"]
        original_init(llm, config)

    options = SimpleNamespace(dataset="webshop", llm=protocol["model"], base_url=endpoint,
                              max_steps=TURN_LIMIT, max_retry_num=0, debug=False)
    native = args.output / "native-run"
    native.mkdir(mode=0o700)
    gate.metrics = args.output / "gate-generation.jsonl"
    started = monotonic()
    os.environ["OPENAI_API_KEY"] = key = os.environ["BEST_MEMORY_API_KEY"]
    webshop = evaluate.dataset_module("webshop", "webshop_env")
    shopping_agent = evaluate.dataset_module("webshop", "shop_mage_agent")
    with (run_store(args, mage, native) as address,
          OpenAI(api_key=key, base_url=endpoint, max_retries=0, timeout=TIMEOUT) as client):
        gateway = ShoppingGateway(client, protocol["model"], protocol["agent_budget"], False,
                                  temperature=protocol["temperature"], timeout=TIMEOUT, audit=[],
                                  receipt=args.output / "qwen.jsonl", generation_gate=gate, retry_empty_stop=True)
        store = webshop.Webshop(address)
        denied = RuntimeError("The terminal scorer must not feed answers back to the agent")
        with (patch.object(backend, "OpenAI", return_value=gateway),
              patch.object(backend.VLLMLLM, "__init__", aligned_init),
              patch.object(webshop, "Webshop", return_value=store),
              patch.object(shopping_agent.ShoppingMAGEAgent, "_run_judge", side_effect=denied)):
            result = evaluate.evaluate_task(model_input, options, native, 0, {})
    if any(reference != "" for reference, _ in result["answer_pairs"]):
        raise ValueError("Unexpected MAGE answer source")
    exact = [target == purchased for (_, purchased), target in zip(result["answer_pairs"], expected, strict=True)]
    result.update(exact=exact, exact_steps=sum(exact), exact_success=all(exact), model=options.llm,
                  steps_per_subtask=TURN_LIMIT, max_judge_retries=0, panels_sha256=panel_sha,
                  elapsed_seconds=round(monotonic() - started, 3))
    write_json(native / "result.json", result)
    prices = native / "checkout-prices.jsonl"
    if own.get("stage") == "shopping-dispatch":
        usage, _ = read_json(native / f"task_{args.group}_token_usage.json")
        gateway_review = audit_gateway(args.output, protocol, args.group, own_sha, usage["num_calls"])
        _, events, store_sha = checkout_log(native / "store.log", args.group, len(expected))
        _, prices_sha = checkout_prices(prices, events, len(expected))
        write_json(args.output / "native-audit.json", {
            "stage": "awaiting-paired-review", "group": args.group, "dispatch_sha256": own_sha,
            "gateway": gateway_review, "store_sha256": store_sha, "checkout_prices_sha256": prices_sha,
        })
    else:
        write_json(args.output / "gateway-audit.json", audit(
            args.dataset, args.panel, native, args.best_memory_receipt, mage_gateway_audit=args.output,
            mage_checkout_prices=prices,
        ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("panel", "dataset", "best-memory-receipt", "mage-archive", "assets", "human-attributes",
                 "worker-python", "generation-gate", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--asset-verification-receipt", type=Path)
    parser.add_argument("--group", type=int, required=True)
    catalog = parser.add_mutually_exclusive_group()
    catalog.add_argument("--stream-product-catalog", action="store_true",
                         help="Decode product records incrementally in the native store")
    catalog.add_argument("--preclean-product-catalog", action="store_true",
                         help="Apply the native product cleaner as each batch of records is decoded")
    parser.add_argument("--preflight", action="store_true", help="Verify frozen inputs without starting the model or store")
    args = parser.parse_args()
    for key in ("dataset", "assets", "human_attributes", "output"):
        setattr(args, key, getattr(args, key).resolve())
    run(args)
