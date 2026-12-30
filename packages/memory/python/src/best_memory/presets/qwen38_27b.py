"""面向 qwen38-27b 的官方评估预设定义。"""

from __future__ import annotations

from ..plugins.experience.feedback import EXECUTION_OUTCOME
from .catalog import Preset

# 2.0.0 晋升单套跨基准零退化统一配置（对应 examples/advanced_unified_v2.toml）：
# 1) 执行成功示例与可见工具结果分流（session_cohesion.passthrough）；
# 2) 对话四层组装链（projected_sources_only -> group_adjacent -> retained_neighbor 85% -> source_projection）；
# 3) 宿主提供 PairScorer 时自动启用长文档长度门控局部窗口精排（QWEN_SCORER_OVERRIDES）。
QWEN_SCORER_OVERRIDES = {
    "bindings": {
        "recall": {
            "dependencies": {
                "composition_filters": ["long_focused_shortlist"],
            },
        },
        "long_focused_shortlist": {
            "plugin_id": "long_source.passages",
            "options": {"min_chars": 4096, "min_sources": 4},
            "dependencies": {"delegate": "focused_passage_shortlist"},
        },
        "focused_passage_shortlist": {
            "plugin_id": "cross_encoder.passages",
            "options": {
                "max_pairs": 64,
                "max_passages": 12,
                "min_score_margin": 0.12,
                "expand_before_chars": 300,
                "expand_after_chars": 600,
                "expand_min_unit_chars": 140,
            },
            "dependencies": {
                "scorer": "passage_scorer",
                "candidate_filter": "ranked_passage_links",
            },
        },
        "ranked_passage_links": {
            "plugin_id": "linked.passages",
            "options": {
                "anchors": 12,
                "links": 52,
                "hops": 2,
                "diversify_anchors": True,
                "diversify_link_origins": True,
            },
        },
        "passage_scorer": {
            "plugin_id": "host.scorer",
        },
    },
}

QWEN_PRESET = Preset(
    "qwen38-27b",
    "2.0.2",
    "advanced@1.0.0",
    overrides={
        "processors": ("profile", "evolution", "episodes", "skills", "lessons", "examples"),
        "bindings": {
            "recall": {
                "dependencies": {
                    "retrievers": ["search", "vector", "example_search"],
                    "composer": "example_delivery",
                },
            },
            "example_search": {
                "plugin_id": "lexical.bm25",
                "options": {
                    "layers": ("example",),
                    "include_sources": False,
                    "memory_title_only": True,
                },
                "dependencies": {"store": "store"},
            },
            "action_examples": {
                "plugin_id": "action.example.curate",
                "options": {
                    "outcome_claim": EXECUTION_OUTCOME,
                    "from_trace": True,
                    "compact_request": True,
                },
                "dependencies": {"store": "store"},
            },
            "examples": {
                "plugin_id": "curate.processor",
                "dependencies": {"curator": "action_examples"},
            },
            "execution": {
                "plugin_id": "action.complete",
                "options": {"processors": ("examples",)},
                "dependencies": {"recorder": "actions"},
            },
            "composer": {
                "options": {"layer_limits": {"example": 0, "action_trace": 0}},
            },
            "example_delivery": {
                "plugin_id": "action.example.replace_sources",
                "options": {"max_examples": 2},
                "dependencies": {"delegate": "session_cohesion"},
            },
            "session_cohesion": {
                "plugin_id": "session_cohesion.compose",
                "options": {
                    "max_sessions": 8,
                    "max_followups": 6,
                    "max_session_chars": 4096,
                    "require_tool_result": True,
                },
                "dependencies": {
                    "store": "store",
                    "delegate": "composer",
                    "passthrough": "ordered_excerpts",
                },
            },
            "ordered_excerpts": {
                "plugin_id": "session.compose",
                "options": {"projected_sources_only": True},
                "dependencies": {"store": "store", "delegate": "adjacent_messages"},
            },
            "adjacent_messages": {
                "plugin_id": "session.compose",
                "options": {"group_adjacent": True},
                "dependencies": {"store": "store", "delegate": "retained_neighbors"},
            },
            "retained_neighbors": {
                "plugin_id": "retained_neighbor.compose",
                "options": {"retain_percent": 85},
                "dependencies": {"store": "store", "delegate": "projected_sources"},
            },
            "projected_sources": {
                "plugin_id": "source_projection.compose",
                "options": {
                    "k": 60,
                    "retain_derived": True,
                    "restore_source_rank": True,
                },
                "dependencies": {"delegate": "composer"},
            },
        },
    },
    target_model="qwen38_27b_junlian_tp4",
)
