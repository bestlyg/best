"""版本化预设目录与官方装配构造器。"""

from .builtin import (
    ADVANCED_COVERAGE_EXEMPT_LAYERS,
    PROFILE_PREDICATES,
    _local_storage,
    advanced_config,
    default_config,
    recommended_config,
)
from .catalog import (
    Preset,
    describe_config,
    preset_chain,
    preset_settings,
)
from .qwen38_27b import QWEN_PRESET

__all__ = [
    "ADVANCED_COVERAGE_EXEMPT_LAYERS",
    "PROFILE_PREDICATES",
    "QWEN_PRESET",
    "Preset",
    "_local_storage",
    "advanced_config",
    "default_config",
    "describe_config",
    "preset_chain",
    "preset_settings",
    "recommended_config",
]
