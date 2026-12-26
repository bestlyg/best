"""按实例解析有版本的预设。宿主扩展只声明现有引擎配置的差异。"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from hashlib import sha256
from pathlib import Path

from ..config.schema import EngineConfig
from ..config.sources import merge_engine_config
from .builtin import _local_storage, advanced_config, default_config, recommended_config


@dataclass(frozen=True, slots=True)
class Preset:
    """宿主可继承一个已登记的预设。版本限定在当前安装的 SDK 和宿主扩展内解析。"""

    name: str
    version: str
    extends: str = "default"
    overrides: Mapping = field(default_factory=dict)
    target_model: str | None = None

    @property
    def key(self) -> str:
        return f"{self.name}@{self.version}"


def _builtin_presets() -> tuple[Preset, ...]:
    from .qwen38_27b import QWEN_PRESET

    return (
        Preset("default", "1.0.0", ""),
        Preset("recommended", "1.0.0", ""),
        Preset("advanced", "1.0.0", ""),
        QWEN_PRESET,
    )


def preset_chain(name: str, presets: Sequence[Preset] = ()) -> tuple[Preset, ...]:
    """校验继承链并按先基类后子类的顺序返回，禁止覆盖内置身份。"""
    catalog = {item.name: item for item in _builtin_presets()}
    for item in presets:
        if (not item.name or not item.version or not item.extends or "@" in item.name
                or "@" in item.version or item.name in catalog):
            raise ValueError("Invalid or duplicate preset")
        catalog[item.name] = item
    chain = []
    while True:
        item = catalog.get(name.partition("@")[0]) if isinstance(name, str) else None
        if item is None:
            raise ValueError("Unknown memory preset")
        if name not in (item.name, item.key):
            raise ValueError("Preset version is not installed")
        if item in chain:
            raise ValueError("Cyclic preset inheritance")
        chain.append(item)
        if not item.extends:
            return tuple(reversed(chain))
        name = item.extends


def preset_settings(chain: tuple[Preset, ...], *, storage_root: str | Path | None,
                    offline: bool, host_ranker: bool, options: Mapping, host_scorer: bool = False) -> dict:
    """从同一组配置构造器派生 SDK 和评估的实际装配。"""
    from .qwen38_27b import QWEN_SCORER_OVERRIDES

    root = chain[0].name
    if root == "advanced":
        base = advanced_config(offline=offline and not any(item.target_model for item in chain), host_ranker=host_ranker,
                               storage_root=storage_root, **options)
    elif root == "recommended":
        base = recommended_config(storage_root=storage_root)
    else:
        base = _local_storage(default_config(), storage_root)
    raw = asdict(base)
    for item in chain[1:]:
        raw = merge_engine_config(raw, item.overrides)
    if host_scorer and chain and chain[-1].name == "qwen38-27b":
        raw = merge_engine_config(raw, QWEN_SCORER_OVERRIDES)
    if storage_root is not None and raw.get("files"):
        files_name = raw["files"]
        for binding in raw["bindings"]:
            if binding.get("plugin_id") in ("lexical.bm25", "speaker.bm25"):
                deps = dict(binding.get("dependencies") or {})
                if "files" not in deps:
                    deps["files"] = files_name
                    binding["dependencies"] = deps
    return raw


def describe_config(chain: tuple[Preset, ...], base: Mapping, config: EngineConfig) -> dict:
    """仅报告配置结构及摘要。插件选项、连接内容和模型凭据不出现在明文中。"""
    current = asdict(config)
    raw = json.dumps(current, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str)
    initial = {row["name"]: row for row in base["bindings"]}
    final = {row["name"]: row for row in current["bindings"]}
    return {
        "preset": chain[-1].name if chain else None,
        "version": chain[-1].version if chain else None,
        "extends": [item.key for item in chain[:-1]],
        "target_model": next((item.target_model for item in reversed(chain) if item.target_model), None),
        "config_sha256": sha256(raw.encode()).hexdigest(),
        "plugins": {b.name: b.plugin_id for b in config.bindings},
        "overrides": sorted(k for k in current if current[k] != base[k]),
        "changed_bindings": sorted(k for k in initial.keys() | final.keys() if initial.get(k) != final.get(k)),
        "views": sorted(config.views),
        "scheduled_processors": [s.processor for s in config.schedules],
    }
