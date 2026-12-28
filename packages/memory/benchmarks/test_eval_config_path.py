"""Remote evaluation resolves configs against the committed Git tree."""

import runpy
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("layout", [".", "packages/memory"])
def test_remote_config_path_uses_package_prefix(tmp_path, layout):
    package = tmp_path / layout
    config = Path("benchmarks/shared.toml")
    path = package / config
    path.parent.mkdir(parents=True)
    path.write_text("enabled = true\n")
    (package / "linked.toml").symlink_to(config)
    if layout != ".":
        # A repository-root file must not validate an absent package-relative one.
        (tmp_path / "root-only.toml").write_text("enabled = true\n")

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init")
    git("add", "--", ".")
    git("-c", "user.name=Evaluation Test", "-c", "user.email=eval@example.invalid",
        "-c", "core.hooksPath=/dev/null", "commit", "-m", "test fixture")
    path.unlink()  # Validation must read the commit, not the worktree.
    (package / "untracked.toml").touch()
    script = Path(__file__).resolve().parents[1] / "scripts" / "eval.py"
    resolve = runpy.run_path(str(script))["evaluation_config_path"]
    resolve.__globals__["REPO"] = package

    assert resolve(config, remote=True, revision="HEAD") == config
    for invalid in (Path("linked.toml"), Path("untracked.toml"), Path("../outside.toml"),
                    Path("root-only.toml"), Path("benchmarks")):
        with pytest.raises(ValueError):
            resolve(invalid, remote=True, revision="HEAD")


@pytest.mark.parametrize("layout", [".", "packages/memory"])
def test_local_clone_uses_git_repository_root(tmp_path, layout):
    repo = tmp_path / "repo"
    package = repo / layout
    (package / "scripts").mkdir(parents=True)
    (package / "scripts/marker.txt").write_text("ok")

    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

    git("init")
    git("add", "--", ".")
    git("-c", "user.name=Evaluation Test", "-c", "user.email=eval@example.invalid",
        "-c", "core.hooksPath=/dev/null", "commit", "-m", "test fixture")
    ns = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "eval.py"))
    git_root = ns["git_repository_root"]
    git_root.__globals__["REPO"] = package
    clone_source = git_root()
    assert clone_source.resolve() == repo.resolve()
    checkout = tmp_path / "checkout"
    subprocess.run(["git", "clone", "--quiet", "--local", "--no-checkout", str(clone_source), str(checkout)], check=True)
    subprocess.run(["git", "-C", str(checkout), "checkout", "-q", "--detach", "HEAD"], check=True)
    assert (ns["checkout_root"](checkout) / "scripts/marker.txt").read_text() == "ok"


@pytest.mark.parametrize("panel", ["math", "shopping", "search"])
def test_arena_command_includes_vfs_source_on_pythonpath(tmp_path, panel):
    import os
    import sys

    benchmarks_dir = str(Path(__file__).resolve().parent)
    if benchmarks_dir not in sys.path:
        sys.path.insert(0, benchmarks_dir)
    from full_protocol import arena_command

    _, pythonpath, _ = arena_command(panel, tmp_path)
    entries = pythonpath.split(os.pathsep)
    expected_vfs = str(Path(__file__).resolve().parents[2] / "vfs" / "python" / "src")
    assert expected_vfs in entries
    assert str(tmp_path / "arena-deps") in entries
    if panel == "search":
        assert str(tmp_path / "memoryagentbench-deps") in entries


@pytest.mark.parametrize("runtime", ["ts", "python"])
def test_persona_memos_preserves_explicit_candidate_runtime(monkeypatch, tmp_path, runtime):
    launch = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "eval.py"))["run_matched_memos"]
    received = []
    monkeypatch.setenv("BEST_MEMORY_CANDIDATE_RUNTIME", "python" if runtime == "ts" else "ts")
    monkeypatch.setitem(launch.__globals__, "run", lambda *args, **kwargs: received.append((args, kwargs)))
    launch(SimpleNamespace(root=tmp_path, output=tmp_path / "out", base_url="https://example.invalid/v1",
                           candidate_runtime=runtime, candidate_freeze=None, auxiliary_config=None,
                           memos_worker_pool=None, memos_audit_file=tmp_path / "memos.json",
                           memos_worker_url=None, memos_resume=False, memos_count=1, memos_skip=0,
                           memos_answer_no_thinking=False, memos_resume_evaluator_update=False), "test-key")
    assert received[-1][0][1] == "benchmarks/omni_persona_matched_memos.py"
    assert received[-1][1]["env"]["BEST_MEMORY_CANDIDATE_RUNTIME"] == runtime


def test_lexical_control_binds_committed_python_and_runner_trees():
    import evaluation_tiers

    package = Path(evaluation_tiers.__file__).resolve().parents[1]
    revision, sdk, order, assembly = subprocess.check_output(
        ["git", "-C", str(package), "rev-parse", "HEAD", "HEAD:./python/src/best_memory",
         "HEAD:./benchmarks/benchmark_order.py", "HEAD:./benchmarks/product_baseline.py"],
        text=True,
    ).splitlines()
    args = SimpleNamespace(
        screen="dev-pool", split="dev", reuse_control=None, session_order=False,
        selection={"method": "stratified"}, shared_auxiliary=True,
    )
    protocol = {"kind": "longmemeval-s", "engine_commit": revision,
                "evaluation": {"track": "configured", "commit": revision}}
    assert evaluation_tiers.bind(args, protocol, "lexical") == {}
    assert protocol["screening"]["control_sources"] == {"sdk": sdk, "arm_order": order, "assembly": assembly}


def test_dbbench_recorded_database_resolves_fixture_and_user():
    import sys

    benchmarks_dir = str(Path(__file__).resolve().parent)
    if benchmarks_dir not in sys.path:
        sys.path.insert(0, benchmarks_dir)
    from replay_dbbench import recorded_database

    obs = "Error: execute command denied to user 'eval_aaaaaaaaaaaaaaaa'@'localhost' for routine 'fixture_bbbbbbbbbbbbbbbb.rowid'"
    rec = "Error: execute command denied to user 'eval_51ee4e03521b5fbf'@'localhost' for routine 'fixture_fdb1c0ee7c1c4eed.rowid'"
    assert recorded_database("fixture_bbbbbbbbbbbbbbbb", obs, rec, generated_user="eval_aaaaaaaaaaaaaaaa") == (
        "fixture_fdb1c0ee7c1c4eed",
        "eval_51ee4e03521b5fbf",
    )
    assert recorded_database("fixture_bbbbbbbbbbbbbbbb", obs, rec.replace("rowid", "other"), generated_user="eval_aaaaaaaaaaaaaaaa") is None
