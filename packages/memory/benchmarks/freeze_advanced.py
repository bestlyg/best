"""冻结跨任务配对共用的 Qwen 预设装配、辅助模型和交付预算。"""

import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from auxiliary_models import open_shared_auxiliary
from configured_candidate import (
    FREEZE_PATH, SHARED_ADVANCED_FACTORY, add_json_retry_argument, evaluation, frozen_source_trees, open_candidate, request,
)
from product_baseline import MODEL, fingerprint
from smoke import digest


async def freeze(args):
    """启动本地持久化 SDK 核验实际装配，无需发送形成或答题请求。"""
    args.candidate_factory = SHARED_ADVANCED_FACTORY
    args.candidate_preset = args.candidate_config = None
    args.local_archive = True
    args.model = MODEL
    selection = request(args)
    auxiliary_sha256 = digest(args.auxiliary_manifest)
    contract = evaluation(args, selection, embedding_sha256=auxiliary_sha256)
    async with open_shared_auxiliary(args.auxiliary_manifest) as embedding:
        with TemporaryDirectory(prefix="best-memory-freeze-") as storage:
            async with open_candidate(args, selection, embedding, storage_root=Path(storage)) as (_, model, assembly):
                if model.calls:
                    raise ValueError("Advanced assembly must not call the generation model before dispatch")
    if selection.get("runtime") == "ts":
        identity_matches = (assembly.get("engine_runtime") == "typescript"
                            and bool(assembly.get("node_version"))
                            and bool(assembly.get("settings_sha256")))
    else:
        identity_matches = (contract["config"]["preset_sdk_sha256"] == assembly["settings_sha256"]
                            and contract["config"]["factory_sha256"] == assembly["factory_sha256"])
    if (digest(args.auxiliary_manifest) != auxiliary_sha256 or not identity_matches
            or assembly["preset"] != selection["preset"] or assembly["preset_version"] != selection["preset_version"]):
        raise ValueError("The installed Advanced assembly or auxiliary manifest differs from the candidate contract")
    root = Path(__file__).resolve().parents[1]
    record = {
        "stage": "phase2-preflight-only",
        "evaluation": contract,
        **frozen_source_trees(root, selection),
        "endpoint_sha256": sha256(args.base_url.encode()).hexdigest(),
        "realized_assembly": assembly,
        "assembly_sha256": fingerprint(assembly),
    }
    with args.output.open("x", encoding="utf-8") as target:
        json.dump(record, target, ensure_ascii=False, indent=2)
        target.write("\n")
    return digest(args.output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auxiliary-manifest", type=Path, required=True, help="Shared models manifest from a verified run")
    parser.add_argument("--output", type=Path, required=True, help="New manifest file for --candidate-freeze")
    parser.add_argument("--base-url", default=os.environ.get("MODEL_ENDPOINT"))
    parser.add_argument("--candidate-runtime", choices=("ts", "python"),
                        default=os.environ.get("BEST_MEMORY_CANDIDATE_RUNTIME", "ts"))
    parser.add_argument("--budget", type=int, default=48000)
    parser.add_argument("--limit", type=int, default=160)
    add_json_retry_argument(parser)
    options = parser.parse_args()
    if os.environ.get(FREEZE_PATH):
        parser.error("Create the manifest before selecting a candidate freeze")
    if not options.base_url or options.budget < 1 or options.limit < 1:
        parser.error("A model endpoint and positive budget and limit are required")
    if options.output.exists():
        parser.error("A new manifest file is required")
    print(asyncio.run(freeze(options)))
