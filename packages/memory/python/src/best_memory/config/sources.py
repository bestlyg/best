"""部署配置的输入边界。只在实例构造时读取指定的环境变量。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any


def environment_config(environ: Mapping[str, str]) -> dict:
    """读取 JSON 配置对象，错误信息只包含变量名。"""
    raw = environ.get("BEST_MEMORY_CONFIG")
    if raw is None:
        return {}
    try:
        value = json.loads(raw)
    except ValueError:
        raise ValueError("BEST_MEMORY_CONFIG must contain a JSON object") from None
    if not isinstance(value, dict):
        raise ValueError("BEST_MEMORY_CONFIG must contain a JSON object")
    return value


def merge_config(base: Mapping[str, Any], overrides: Mapping[str, Any]) -> dict[str, Any]:
    """映射逐键合并，列表整体替换，空列表或显式 None 均有覆盖语义。"""
    result = dict(base)
    for key, value in overrides.items():
        previous = result.get(key)
        if isinstance(previous, Mapping) and isinstance(value, Mapping):
            result[key] = merge_config(previous, value)
        else:
            result[key] = value
    return result


def merge_engine_config(base: Mapping[str, Any], overrides: Mapping[str, Any]) -> dict[str, Any]:
    """数组声明完整组件集合，按名称提供的映射只修改相应组件。"""
    if overrides.keys() - base.keys():
        raise ValueError("Unknown top-level memory configuration field")
    values = dict(overrides)
    for field, identity in (("bindings", "name"), ("connections", "connection_id")):
        patches = values.get(field)
        if not isinstance(patches, Mapping):
            continue
        rows = {row[identity]: row for row in base[field]}
        if len(rows) != len(base[field]):
            raise ValueError(f"Duplicate entry in {field}")
        for name, patch in patches.items():
            if not isinstance(patch, Mapping) or identity in patch:
                raise ValueError(f"Invalid named entry in {field}")
            row = rows.get(name, {identity: name})
            if (
                field == "bindings"
                and "plugin_id" in row
                and "plugin_id" in patch
                and patch["plugin_id"] != row["plugin_id"]
            ):
                # 新插件拥有独立的选项模型和依赖声明。
                row = {identity: name}
            elif (
                field == "connections"
                and "provider_id" in row
                and "provider_id" in patch
                and patch["provider_id"] != row["provider_id"]
            ):
                # 更换提供方时保留留存策略，只向新提供方交付它自己的连接参数。
                row = {k: v for k, v in row.items() if k != "config"}
            rows[name] = merge_config(row, patch)
        values[field] = list(rows.values())
    return merge_config(base, values)
