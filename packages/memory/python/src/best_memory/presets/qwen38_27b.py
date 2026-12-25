"""面向 qwen38-27b 的官方评估预设定义。"""

from __future__ import annotations

from .catalog import Preset

QWEN_PRESET = Preset(
    "qwen38-27b",
    "1.0.0",
    "advanced@1.0.0",
    target_model="qwen38_27b_junlian_tp4",
)
