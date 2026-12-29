"""由宿主装配评估候选。工厂只收到部署依赖，不接触评估任务或样本。"""

import asyncio
from argparse import SUPPRESS
from contextlib import asynccontextmanager
from contextvars import ContextVar
from copy import copy
from dataclasses import asdict, is_dataclass
from functools import lru_cache
from hashlib import sha256
from importlib import import_module
from inspect import getsourcefile
import json
import os
from pathlib import Path
import subprocess
import sys

from openai import APIConnectionError, APIStatusError

from best_memory import QWEN_PRESET, BestMemory, builtin_registry, resolve_config
from best_memory.openai_model import OpenAIModel
from best_memory.ports import PairScorer
from best_memory.runtime import EmptyConfig
from generation_transport import FORMATION_MAX_TOKENS, MODEL_ATTEMPTS, retryable_generation
from product_baseline import E5PassageMeter, fingerprint
from smoke import digest

CONFIGURED = "configured"
SHARED_ADVANCED_FACTORY = "examples.evaluation_candidate:advanced_with_shared_reranker"
FREEZE_PATH = "BEST_MEMORY_EVAL_CANDIDATE_FREEZE"
FREEZE_SHA = "BEST_MEMORY_EVAL_CANDIDATE_FREEZE_SHA256"
STRUCTURED_TIMEOUT = 90
background_generation = ContextVar("background_generation", default=False)


def measured_advanced(*, embedding, model, config_file):
    """把评估主机的实际正文分词器传给 Advanced，便于单独对比分块。"""
    if config_file is not None:
        raise ValueError("Measured Advanced uses a fixed SDK preset")
    return BestMemory.advanced(embedding, model, passage_meter=E5PassageMeter(embedding))


def arguments(parser):
    """注册统一入口与原生评估器共用的宿主选项。"""
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--candidate-preset", choices=(QWEN_PRESET.name, QWEN_PRESET.key, "recommended", "advanced"))
    mode.add_argument("--candidate-factory", help="Trusted Python factory as module:function")
    parser.add_argument("--candidate-config", type=Path, help="SDK TOML on the evaluation host")
    parser.add_argument(
        "--candidate-runtime",
        choices=("ts", "python"),
        default=os.environ.get("BEST_MEMORY_CANDIDATE_RUNTIME"),
        help="Candidate SDK runtime: ts (TypeScript/Node 24) or python",
    )
    parser.add_argument("--local-archive", action="store_true", help=SUPPRESS)


def add_json_retry_argument(parser):
    parser.add_argument("--candidate-json-retry-max-tokens", type=int,
                        help="Retry truncated candidate JSON once with this output token limit")


@lru_cache(maxsize=4)
def load_freeze(path, expected):
    """每个进程固定一份清单；派生进程沿用启动方已经核对的字节摘要。"""
    raw = Path(path).read_bytes()
    actual = sha256(raw).hexdigest()
    if expected is not None and actual != expected:
        raise ValueError("Frozen Advanced manifest changed after launch")
    frozen = json.loads(raw)
    evaluation = frozen["evaluation"]
    if (frozen["stage"] != "phase2-preflight-only"
            or evaluation["schema"] != 2 or evaluation["track"] != CONFIGURED
            or evaluation["config_sha256"] != fingerprint(evaluation["config"])
            or evaluation["config"]["candidate"]["factory"] != SHARED_ADVANCED_FACTORY
            or len(frozen["endpoint_sha256"]) != 64
            or frozen["assembly_sha256"] != fingerprint(frozen["realized_assembly"])):
        raise ValueError("Invalid frozen Advanced manifest")
    return actual, frozen


def active_freeze():
    path = os.environ.get(FREEZE_PATH)
    if path is None:
        return None
    actual, frozen = load_freeze(path, os.environ.get(FREEZE_SHA))
    os.environ[FREEZE_SHA] = actual
    return actual, frozen


def request(args):
    """固定启动选择及配置文件内容。文件名和内容不进入回执。"""
    preset, factory, path = args.candidate_preset, args.candidate_factory, args.candidate_config
    local = getattr(args, "local_archive", False)
    if os.environ.get(FREEZE_PATH) and (preset is not None or factory != SHARED_ADVANCED_FACTORY
                                         or path is not None or not local):
        raise ValueError("Frozen Advanced requires the official shared SDK factory and persistent storage")
    if local and not (preset or factory):
        raise ValueError("Local persistent evaluation requires an SDK preset or a host factory")
    if (preset or factory == SHARED_ADVANCED_FACTORY) and path:
        raise ValueError("Use a host factory to customize a preset")
    if (preset == "recommended" and not local) or not (preset or factory or path):
        return None
    if factory and (len(parts := factory.split(":")) != 2
                    or not all(name.isidentifier() for name in (*parts[0].split("."), parts[1]))):
        raise ValueError("Expected a factory as module:function")
    selection = {"preset": preset, "factory": factory, "toml_sha256": digest(path) if path else None}
    if preset in (QWEN_PRESET.name, QWEN_PRESET.key) or factory == SHARED_ADVANCED_FACTORY:
        selection.update(preset=QWEN_PRESET.name, preset_version=QWEN_PRESET.version)
    if local:
        selection["storage"] = "local-per-history-v1"
    runtime = getattr(args, "candidate_runtime", None) or os.environ.get("BEST_MEMORY_CANDIDATE_RUNTIME")
    if runtime == "ts":
        selection["runtime"] = "ts"
    return selection


def frozen_source_trees(root, selection):
    """Bind the freeze to files from the SDK actually running the candidate."""
    git = ["git", "-C", str(root)]
    if selection.get("runtime") == "ts":
        paths = {"sdk_tree": "./typescript", "vfs_tree": "../vfs/typescript"}
    else:
        source = "./python/src" if (root / "python/src").is_dir() else "./src"
        paths = {"sdk_tree": source}
    paths["factory_tree"] = "./examples"
    return {name: subprocess.check_output([*git, "rev-parse", f"HEAD:{path}"], text=True).strip()
            for name, path in paths.items()}


def verify_frozen_assembly(assembly):
    if guard := active_freeze():
        _, frozen = guard
        if fingerprint(assembly) != frozen["assembly_sha256"]:
            raise ValueError("Runtime plugin assembly differs from the frozen Advanced manifest")


def evaluation(args, selection, *, embedding_sha256=None):
    """记录候选归属和原生预算，独立于历史推荐版的冻结装配。"""
    config = {
        "profile": selection["preset"] or CONFIGURED, "candidate": selection,
        "model": args.model, "budget_chars": args.budget, "limit": args.limit,
        "host_embedding_sha256": embedding_sha256 or digest(args.embedding_dir / "manifest.json"),
        "host_model": {"model": args.model, "max_tokens": FORMATION_MAX_TOKENS, "thinking": False,
                       "connection_attempts": MODEL_ATTEMPTS},
    }
    retry = getattr(args, "candidate_json_retry_max_tokens", None)
    if retry is not None:
        if type(retry) is not int or retry <= FORMATION_MAX_TOKENS:
            raise ValueError(f"Candidate JSON retry limit must exceed {FORMATION_MAX_TOKENS} tokens")
        config["host_model"]["json_retry_max_tokens"] = retry
    shared_advanced = selection["factory"] == SHARED_ADVANCED_FACTORY
    if selection["preset"] == QWEN_PRESET.name and args.model != QWEN_PRESET.target_model:
        raise ValueError("The benchmark model differs from the Qwen preset target")
    if selection.get("runtime") != "ts" and selection["preset"] and (selection["preset"] != "recommended" or selection.get("storage")):
        storage = Path(".") if selection.get("storage") else None
        sdk = asdict(resolve_config(preset=selection["preset"], host_ranker=shared_advanced,
                                    host_scorer=shared_advanced, storage_root=storage, environ={}))
        config["preset_sdk_sha256"] = fingerprint(sdk)
        if selection.get("storage"):
            config["sdk"] = json.loads(json.dumps(sdk))
    root = Path(__file__).resolve().parents[1]
    if shared_advanced and selection.get("runtime") != "ts":
        config["factory_sha256"] = digest(root / "examples/evaluation_candidate.py")
    git = ["git", "-C", str(root)]
    clean_paths = ["src", "python/src", "typescript", "benchmarks", "examples"]
    if selection.get("runtime") == "ts":
        clean_paths.append("../vfs/typescript")
    if subprocess.check_output([*git, "status", "--porcelain", "--", *clean_paths]):
        raise ValueError("Configured evaluation requires a clean SDK and runner checkout")
    contract = {"track": CONFIGURED, "schema": 2, "config": config, "config_sha256": fingerprint(config),
                "commit": subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()}
    if guard := active_freeze():
        freeze_sha, frozen = guard
        trees = frozen_source_trees(root, selection)
        endpoint = getattr(args, "base_url", None) or os.environ.get("MODEL_ENDPOINT", "")
        if (any(frozen.get(name) != revision for name, revision in trees.items())
                or frozen["endpoint_sha256"] != sha256(endpoint.encode()).hexdigest()
                or frozen["evaluation"]["config_sha256"] != contract["config_sha256"]):
            raise ValueError("Candidate SDK, factory, shared models or budget differ from the frozen Advanced manifest")
        contract["candidate_freeze_sha256"] = freeze_sha
    return contract


def assembly_stats(document):
    """核对候选的已生效装配和阶段计数，供主入口与评分复核共用。"""
    contract = document["protocol"]["evaluation"]
    config = contract["config"]
    selection = config["candidate"]
    assembly = document.get("candidate_assembly") or document["protocol"]["candidate_assembly"]
    is_ts = selection.get("runtime") == "ts" or assembly.get("engine_runtime") == "typescript"
    preset_matches = True
    if not is_ts and (selection["preset"] == "advanced" or (selection["preset"] and selection.get("storage"))
            or "preset_sdk_sha256" in config):
        preset_matches = (assembly["eager_processors"] == ["profile"] if contract["schema"] == 1
                          else config["preset_sdk_sha256"] == assembly["settings_sha256"])
    if selection["preset"] == QWEN_PRESET.name:
        preset_matches = (preset_matches and selection.get("preset_version") is not None
                          and assembly.get("preset") == selection["preset"]
                          and assembly.get("preset_version") == selection["preset_version"]
                          and config["model"] == QWEN_PRESET.target_model)
    if ((not is_ts and bool(assembly["factory_sha256"]) != bool(selection["factory"]))
            or ("factory_sha256" in config and config["factory_sha256"] != assembly["factory_sha256"])
            or not preset_matches
            or any(type(row[key]) is not int or row[key] < 0
                   for row in document["rows"] for key in ("formation_calls", "recall_calls"))):
        raise ValueError("Configured candidate assembly or usage differs from protocol")
    return {"candidate_assembly": assembly, "candidate_assembly_sha256": fingerprint(assembly)}


def full_dialogue_assembly(document):
    """核对 Omni 全量候选实际使用的装配、模型和逐题调用计数。"""
    protocol = document["protocol"]
    contract = protocol["evaluation"]
    config = contract["config"]
    control = protocol["published_replay"]
    if (protocol["split"] != "full" or not control or protocol["concurrency"] != 1
            or protocol["profiles"] != [control["profile"], CONFIGURED]
            or contract["track"] != "configured" or contract["schema"] != 2
            or contract["config_sha256"] != fingerprint(config) or contract["commit"] != protocol["engine_commit"]
            or (config["model"], config["budget_chars"], config["limit"], config["host_embedding_sha256"])
            != (protocol["model"], protocol["budget"], protocol["limit"], protocol["embedding_manifest"])):
        raise ValueError("Configured full run differs from the frozen evaluation protocol")
    stats = assembly_stats(document)
    if stats["candidate_assembly"]["scheduled_processors"]:
        raise ValueError("Configured full runs require deterministic processor triggers")
    for row in document["rows"]:
        arm = row["arms"][CONFIGURED]
        for key in ("formation_calls", "recall_calls"):
            if arm[key] != row[key] or any(
                    type(previous[CONFIGURED][key]) is not int or previous[CONFIGURED][key] < 0
                    for previous in row.get("previous_attempts", ())):
                raise ValueError("Configured candidate usage differs from the receipt")
    return stats


def reference(ref):
    """派生记忆和外部来源与原文共享交付入口，保留类型、作用域和版本的摘要。"""
    return fingerprint([type(ref).__name__, asdict(ref)])


class MeasuredModel(OpenAIModel):
    """统计宿主模型的实际请求，包括模型适配器内部重新发起的请求。"""

    def __init__(self, client, model, *, structured_timeout=None, max_tokens=FORMATION_MAX_TOKENS,
                 text_retry_max_tokens=None, json_retry_max_tokens=None):
        super().__init__(client, model, max_tokens=max_tokens, structured_timeout=structured_timeout,
                         text_retry_max_tokens=text_retry_max_tokens, json_retry_max_tokens=json_retry_max_tokens,
                         extra_body={"chat_template_kwargs": {"enable_thinking": False}})
        self.calls = 0
        self.background_calls = 0
        self.background_received = 0

    async def _complete(self, system, prompt, body, max_tokens):
        for attempt in range(MODEL_ATTEMPTS):
            self.calls += 1
            background = background_generation.get()
            self.background_calls += background
            try:
                result = await super()._complete(system, prompt, body, max_tokens)
                self.background_received += background
                return result
            except (APIConnectionError, APIStatusError) as error:
                if not retryable_generation(error):
                    raise
                if attempt + 1 == MODEL_ATTEMPTS:
                    raise
                await asyncio.sleep(2 ** attempt)


@asynccontextmanager
async def open_candidate(args, selection, embedding, client=None, *, model=None, checkpointed=False,
                         lifecycle=None, storage_root=None):
    """为独立历史创建 SDK 实例和模型计数器，并记录实际生效的插件装配。"""
    if request(args) != selection:
        raise ValueError("Candidate configuration changed since launch")
    if bool(storage_root) != bool(selection.get("storage")):
        raise ValueError("Candidate storage directory differs from the evaluation contract")
    if embedding is not None:
        embedding = copy(embedding)
        embedding.cache = {}
        embedding.passage_cache = getattr(args, "passage_cache", None)
    if model is None:
        model = MeasuredModel(client, args.model, structured_timeout=getattr(args, "structured_timeout", None),
                              json_retry_max_tokens=getattr(args, "candidate_json_retry_max_tokens", None))
    if selection.get("runtime") == "ts":
        from ts_candidate import TsBestMemoryApp

        if lifecycle is not None:
            raise ValueError("TypeScript runtime bridge does not support custom Python HTTP lifecycle wrappers")
        packages_root = Path(__file__).resolve().parents[2]
        ts_preset = selection["preset"] or QWEN_PRESET.name
        shared_ranker = selection["factory"] == SHARED_ADVANCED_FACTORY or isinstance(embedding, PairScorer)
        app = TsBestMemoryApp(
            packages_root=packages_root,
            preset=ts_preset,
            embedding=embedding,
            model=model,
            host_ranker=shared_ranker,
            storage_root=storage_root,
            config_file=args.candidate_config,
        )
        async with app:
            verify_frozen_assembly(app.assembly)
            yield app, model, app.assembly
        return
    factory_source = None
    if selection["factory"]:
        module, symbol = selection["factory"].split(":")
        factory = getattr(import_module(module), symbol)
        factory_source = digest(Path(getsourcefile(factory)))
        inputs = {"embedding": embedding, "model": model, "config_file": args.candidate_config}
        if storage_root:
            inputs["storage_root"] = storage_root
        app = factory(**inputs)
    elif selection["preset"] == QWEN_PRESET.name:
        app = BestMemory(preset=QWEN_PRESET.name, embedding=embedding, model=model,
                         storage_root=storage_root, environ={})
    elif selection["preset"] == "advanced":
        app = BestMemory.advanced(embedding, model, storage_root=storage_root)
    elif selection["preset"] == "recommended":
        app = BestMemory.recommended(embedding, storage_root=storage_root)
    else:
        registry = builtin_registry()
        registry.add("host.embedding", "embedding", EmptyConfig, lambda cfg: embedding)
        registry.add("host.model", "model", EmptyConfig, lambda cfg: model)
        app = BestMemory(config_file=args.candidate_config, registry=registry)
    if not isinstance(app, BestMemory):
        raise TypeError("Candidate factory must return BestMemory")
    if selection["preset"] == QWEN_PRESET.name:
        info = app.describe()
        if (info["preset"] != selection["preset"] or info["version"] != selection["preset_version"]
                or args.model != info["target_model"]
                or (isinstance(model, OpenAIModel) and model.model != args.model)):
            raise ValueError("Runtime preset or model differs from the benchmark contract")
    if storage_root and selection["factory"]:
        bindings = {b.name: b for b in app.config.bindings}
        recall = bindings[app.config.recall]
        expected = ((app.config.storage, "sqlite.store", "memory.sqlite3"),
                    (app.config.files, "local.files", "bodies"),
                    (recall.dependencies.get("vectors"), "sqlite.vector", "vectors.sqlite3"))
        if any((binding := bindings.get(name)) is None or binding.plugin_id != plugin
               or Path(binding.options.get("path", "")).resolve() != (storage_root / filename).resolve()
               for name, plugin, filename in expected):
            raise ValueError("Host factory must keep all persistent backends in the evaluation directory")
    if checkpointed and app.config.schedules:
        raise ValueError("Checkpoint replay requires deterministic processor triggers")
    async with (lifecycle(app) if lifecycle else app):
        config = asdict(app.config)
        if storage_root:
            for binding in config["bindings"]:
                if binding["plugin_id"] in {"sqlite.store", "sqlite.vector", "local.files"}:
                    binding["options"]["path"] = str(Path(binding["options"]["path"]).relative_to(storage_root))
        bindings = []
        for binding, spec, _, options in app.runtime.plan:
            values = (asdict(options) if is_dataclass(options) else options.model_dump(mode="json")
                      if hasattr(options, "model_dump") else vars(options))
            if storage_root and spec.plugin_id in {"sqlite.store", "sqlite.vector", "local.files"}:
                values["path"] = str(Path(values["path"]).relative_to(storage_root))
            instance = type(app.runtime.instances[binding.name])
            source = getattr(sys.modules.get(instance.__module__), "__file__", None)
            bindings.append({
                "name": binding.name, "plugin_id": binding.plugin_id, "port": spec.port,
                "version": spec.contract_version, "depends_on": dict(binding.dependencies),
                "implementation": f"{instance.__module__}.{instance.__qualname__}",
                "source_sha256": digest(Path(source)) if source and Path(source).is_file() else None,
                "options_sha256": fingerprint(values),
            })
        # 回执展示装配和触发方式。宿主插件可以在任意字段传入密钥，选项仅保留摘要。
        assembly = {
            "factory_sha256": factory_source, "settings_sha256": fingerprint(config),
            "storage": app.config.storage, "recall": app.config.recall, "processors": app.config.processors,
            "eager_processors": app.config.eager_processors, "scheduled_processors": [s.processor for s in app.config.schedules],
            "bindings": bindings,
        }
        if selection["preset"] == QWEN_PRESET.name:
            assembly.update(preset=info["preset"], preset_version=info["version"])
        verify_frozen_assembly(assembly)
        yield app, model, assembly
