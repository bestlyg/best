"""Remote evaluation resolves configs against the committed Git tree."""

import runpy
import subprocess
from pathlib import Path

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
