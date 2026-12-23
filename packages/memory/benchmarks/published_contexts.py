"""从公开榜单原始检索结果归档回放上下文，旧回答和旧评分不参与评估。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tarfile


PUBLISHED_ARCHIVES = {
    "cachly-public": {
        "kind": "locomo",
        "release": "https://github.com/cachly-dev/OmniMemEval/releases/tag/cachly-locomo-results-20261030",
        "sha256": "fae88340204ed2a2986252d27bc2f4875b310b4bd05248cce44b695f74cf5045",
        "dataset": "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4",
        "member": "cachly-omnimemeval-locomo-20261030/results/cachly_locomo_search_results.json",
        "user_prefix": "locomo_exp_user_",
    },
    "counterparts-public": {
        "kind": "locomo",
        "release": "https://github.com/mlapeter/counterparts-omnimemeval/releases/tag/omnimemeval-runs-2026-12",
        "sha256": "ac6d071b1db5b918f2a673d2361c66cb986523f0b36e2a133ba541116aa58a7e",
        "dataset": "79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4",
        "member": "counterparts-omnimemeval-runs-2026-12/locomo/harness/counterparts_locomo_search_results.json",
        "user_prefix": "locomo_exp_user_",
    },
    "maasv-public": {
        "kind": "longmemeval-s",
        "release": "https://github.com/maasv-ai/omnimemeval-results/releases/tag/lme-20261101-r2",
        "sha256": "a8de7cd36dba930f2dc6518ab0dc7d17f6d1ca569b497c55eba5a1fab030417e",
        "dataset": "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442",
        "member": "maasv-omnimemeval-lme-20261101-r2/results/maasv-maasv_v0448_lme_r2/maasv_lme_search_results.json",
        "user_prefix": "lme_exper_user_maasv_v0448_lme_r2_",
    },
}


def archive_protocol(profile: str, archive: Path, kind: str, dataset_sha: str) -> dict:
    """固定榜单发布版本和原始数据指纹；归档仅作为只读数据源。"""
    spec = PUBLISHED_ARCHIVES[profile]
    with archive.open("rb") as stream:
        archive_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    if (kind, dataset_sha, archive_sha) != (spec["kind"], spec["dataset"], spec["sha256"]):
        raise ValueError("Published search archive or dataset fingerprint mismatch")
    return {"profile": profile, "mode": "published-search-replay", **spec}


def load_contexts(protocol: dict, archive: Path, data, deduplicate, *, case_order=None) -> dict[tuple[str, str], str]:
    """按官方数据行序和问题身份验证每个上下文，再交给当前官方回答入口。"""
    with tarfile.open(archive, "r:gz") as tar:
        with tar.extractfile(protocol["member"]) as stream:
            records = json.load(stream)
    prefix = protocol["user_prefix"]
    order = [case for case, _, _ in data] if case_order is None else case_order
    positions = {case: i for i, case in enumerate(order)}
    if len(positions) != len(order) or set(records) != {f"{prefix}{i}" for i in range(len(order))}:
        raise ValueError("Published search users do not match dataset order")
    contexts = {}
    for case_id, _, questions in data:
        rows = records[f"{prefix}{positions[case_id]}"]
        if len(rows) != len(questions):
            raise ValueError(f"Published search question count differs: {case_id}")
        for row, (index, query, _, category, date) in zip(rows, questions, strict=True):
            if protocol["kind"] == "locomo":
                match = row["query"] == query
                # 采用 OmniMemEval 官方共享会话上下文去重流程。
                context = deduplicate(row["context"])
            else:
                match = (row["question"], row["category"], row["date"]) == (query, category, date)
                context = row["search_context"]
            if not match or row["status"] != "success" or not isinstance(context, str) or not context:
                raise ValueError(f"Invalid published search result: {case_id}:{index}")
            contexts[case_id, index] = context
    return contexts
