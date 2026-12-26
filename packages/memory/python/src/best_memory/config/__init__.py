"""配置模型、外部输入合并、运行时装配与快速工厂。"""

from .factory import create_memory
from .layer_graph import (
    EagerOrderIssue,
    LayerContractReport,
    LayerNode,
    MissingUpstream,
    SOURCE_LAYER,
    validate_layer_contracts,
)
from .loader import (
    BestMemory,
    assemble,
    config_from_mapping,
    load_config,
    resolve_config,
)
from .schema import EngineConfig
from .sources import environment_config, merge_config, merge_engine_config

__all__ = [
    "BestMemory",
    "EagerOrderIssue",
    "EngineConfig",
    "LayerContractReport",
    "LayerNode",
    "MissingUpstream",
    "SOURCE_LAYER",
    "assemble",
    "config_from_mapping",
    "create_memory",
    "environment_config",
    "load_config",
    "merge_config",
    "merge_engine_config",
    "resolve_config",
    "validate_layer_contracts",
]
