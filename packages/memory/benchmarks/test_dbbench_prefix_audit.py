from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import replay_dbbench as runner
from benchmark_online import read_checkpoint, save_checkpoint, task_orders
from benchmark_order import ARM_ORDER


def test_dbbench_reuses_only_the_audited_committed_prefix(tmp_path):
    protocol = {
        "mode": "online", "split": "dev", "smoke": False, "seed": "example",
        "baseline": "skill_nudge_stream_icl",
        "arm_order": ARM_ORDER,
        "panel": [{"case": "database", "index": index} for index in range(3)],
        "screening": {"tier": "dev-pool", "formal": False},
    }
    rows = []
    for index, order in task_orders(protocol).items():
        arms = {name: {"correct": name == "best_memory", "steps": 2} for name in order}
        rows.append({"case": "database", "index": index, "arms": arms})
    snapshot, full, audit = (tmp_path / name for name in ("snapshot.json", "full.json", "verified.json"))
    save_checkpoint(snapshot, protocol, rows[:2], {}, pending=rows[2])
    save_checkpoint(full, protocol, rows, {})
    frozen = read_checkpoint(full.read_bytes())
    checked = {
        "scope": runner.PREFIX_AUDIT, "replay_sha256": runner.digest(Path(runner.__file__)),
        "receipt_sha256": sha256(snapshot.read_bytes()).hexdigest(), "attempted": 2, "planned": 3,
        "excluded_pending": True, "split": "dev", "screening": "dev-pool",
        **runner.replay_totals(rows[:2], None),
    }
    audit.write_text(json.dumps(checked))
    assert runner.load_verified_prefix(snapshot, audit, frozen)["count"] == 2

    wrong_score = {**checked, "best_memory": 1}
    audit.write_text(json.dumps(wrong_score))
    with pytest.raises(ValueError, match="does not verify"):
        runner.load_verified_prefix(snapshot, audit, frozen)

    audit.write_text(json.dumps(checked))
    frozen["rows"][0]["arms"]["best_memory"]["steps"] += 1
    with pytest.raises(ValueError, match="not a committed prefix"):
        runner.load_verified_prefix(snapshot, audit, frozen)


def test_dbbench_prefix_is_explicit_and_checks_task_identity(tmp_path, monkeypatch):
    import evaluation_tiers

    def frozen_draw(draw, _panel, population, **_):
        draw.selection = {"tier": "dev-pool", "rotation": "fixed", "formal": False}
        return population

    panel_file = tmp_path / "panel.json"
    panel_file.write_text("{}")
    expected = [{"case": "table", "index": 0}, {"case": "table", "index": 1}]
    monkeypatch.setattr(runner, "freeze_panel", lambda *_: ({"dev": [0, 1]}, ["table", "table"]))
    monkeypatch.setattr(evaluation_tiers, "sample", frozen_draw)
    monkeypatch.setattr(runner, "digest", lambda _: "fixture")
    protocol = {
        "panel": expected, "panel_sha": "fixture", "dataset": runner.DATA_SHA256,
        "mode": "online", "split": "dev", "smoke": False, "bench": "dbbench-std",
        "seed": "test", "baseline": "skill_nudge_stream_icl", "arm_order": ARM_ORDER,
        "screening": {"tier": "dev-pool", "rotation": "fixed", "formal": False},
        **dict.fromkeys(("checkpoint_sha", "order_helper_sha", "session_sha", "harness_sha", "fixture_sha"), "fixture"),
    }
    state = {"protocol": protocol, "rows": expected[:1], "pending": expected[1]}
    args = SimpleNamespace(panel=panel_file, dataset=None, transfer_panel=None, transfer_dataset=None,
                           training_receipt=None, completed_prefix=False)
    with pytest.raises(ValueError, match="incomplete or differs"):
        runner.verify_panel(args, state)
    args.completed_prefix = True
    runner.verify_panel(args, state)
    with pytest.raises(ValueError, match="incomplete or differs"):
        runner.verify_panel(args, {**state, "rows": expected[1:]})
