"""Dependency policy regressions. Never edit the real manifests in these tests."""

import json
import runpy
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
policy = runpy.run_path(str(ROOT / "scripts/check_dependencies.py"))


@pytest.mark.parametrize(
    "package,changes",
    [
        ("py:pydantic", {"stars": 9999}),
        ("npm:zod", {"maintained": False}),
        ("py:e2b", {"archived": True}),
        ("py:hypothesis", {"weekly": 999999}),
        ("npm:fast-check", {"stars": 4999}),
        ("npm:fflate", {"scopes": ["core"]}),
        ("npm:yauzl", {"reason": " "}),
        ("py:fsspec", {"weekly": 999999}),
    ],
)
def test_reject_invalid_review(package, changes):
    inventory = tomllib.loads((ROOT / "scripts/dependencies.toml").read_text())
    inventory["review"][package].update(changes)
    with pytest.raises(ValueError, match="Invalid"):
        policy["reviewed"](inventory)


@pytest.mark.parametrize(
    "manifest",
    [
        {"dependencies": {"zod": "npm:some-other-package@4"}},
        {"optionalDependencies": {"koffi": "^3.5.0"}},
        {"peerDependencies": {"fflate": "^0.8.4"}},
    ],
)
def test_reject_hidden_installs(manifest):
    with pytest.raises(ValueError):
        list(policy["node_dependencies"](manifest, "core"))


def test_reject_scope_changes_and_new_examples(tmp_path):
    for pattern in [
        "scripts/dependencies.toml",
        "package.json",
        "pyproject.toml",
        "python/pyproject.toml",
        "typescript/package.json",
        "examples/*/package.json",
        "examples/*/pyproject.toml",
    ]:
        for path in ROOT.glob(pattern):
            target = tmp_path / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    check = policy["check"]
    check(tmp_path)
    py = tmp_path / "python/pyproject.toml"
    py.write_text(
        py.read_text().replace("dependencies = [", 'dependencies = ["httpx", ', 1)
    )
    ts = tmp_path / "typescript/package.json"
    package = json.loads(ts.read_text())
    package["dependencies"]["@daytona/sdk"] = "2.15.0"
    ts.write_text(json.dumps(package))
    example = tmp_path / "examples/new-ts"
    example.mkdir()
    (example / "package.json").write_text('{"dependencies":{"unknown": "1.0.0"}}')
    with pytest.raises(ValueError) as error:
        check(tmp_path)
    for name in ("py:httpx", "npm:@daytona/sdk", "npm:unknown"):
        assert name in str(error.value)
