"""Exercise tag validation in a disposable repository, without publishing."""

import runpy
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="module")
def checkout(tmp_path_factory):
    directory = tmp_path_factory.mktemp("release")
    script = directory / "scripts/check_release.py"
    script.parent.mkdir()
    shutil.copyfile(
        Path(__file__).resolve().parents[1] / "scripts/check_release.py", script
    )
    for name in ("packages/sandbox/typescript", "packages/sandbox-ui", "adapters/dsh"):
        path = directory / name / "package.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"version":"1.2.3"}')
    (directory / "packages/sandbox/python").mkdir()
    (directory / "packages/sandbox/python/pyproject.toml").write_text('[project]\nversion = "1.2.3"\n')

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=directory, text=True).strip()

    git("init", "-q")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "-c",
        "commit.gpgsign=false",
        "-c",
        "core.hooksPath=/dev/null",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "Release",
    )
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    return script, git("rev-parse", "HEAD")


def test_verified_tag_and_manual_run(checkout):
    script, sha = checkout
    check = runpy.run_path(str(script))["check_release"]
    check("push", "refs/tags/v1.2.3")
    check("workflow_dispatch", "refs/tags/v1.2.3", sha)
    check("workflow_dispatch", "refs/heads/main")


@pytest.mark.parametrize(
    "event,ref,sha",
    [
        ("push", "refs/heads/main", ""),
        ("push", "refs/tags/v1.2.3-rc.1", ""),
        ("push", "refs/tags/v1.2.4", ""),
        ("release", "refs/tags/v1.2.3", ""),
        ("workflow_dispatch", "refs/heads/feature", ""),
        ("workflow_dispatch", "refs/tags/v1.2.3", ""),
        ("workflow_dispatch", "refs/tags/v1.2.3", "0" * 40),
        ("workflow_dispatch", "refs/heads/main", "0" * 40),
    ],
)
def test_unverified_ref(checkout, event, ref, sha):
    script, _ = checkout
    check = runpy.run_path(str(script))["check_release"]
    with pytest.raises(SystemExit):
        check(event, ref, sha)


def test_version_mismatch(checkout, tmp_path):
    script, _ = checkout
    staging = tmp_path / "copy"
    shutil.copytree(script.parents[1], staging, ignore=shutil.ignore_patterns(".git"))
    (staging / "packages/sandbox-ui/package.json").write_text('{"version":"1.2.2"}')
    check = runpy.run_path(str(staging / "scripts/check_release.py"))["check_release"]
    with pytest.raises(SystemExit, match="packages/sandbox-ui/package.json"):
        check("push", "refs/tags/v1.2.3")
