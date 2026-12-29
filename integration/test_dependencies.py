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
        "packages/*/python/pyproject.toml",
        "packages/*/typescript/package.json",
        "packages/sandbox-ui/package.json",
        "adapters/dsh/package.json",
        "adapters/pi/package.json",
        "adapters/pi-memory/package.json",
        "packages/*/examples/*/package.json",
        "packages/*/examples/*/pyproject.toml",
    ]:
        for path in ROOT.glob(pattern):
            target = tmp_path / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    check = policy["check"]
    check(tmp_path)
    py = tmp_path / "packages/sandbox/python/pyproject.toml"
    py.write_text(
        py.read_text().replace("dependencies = [", 'dependencies = ["httpx", ', 1)
    )
    ts = tmp_path / "packages/sandbox/typescript/package.json"
    package = json.loads(ts.read_text())
    package["dependencies"]["@daytona/sdk"] = "2.15.0"
    ts.write_text(json.dumps(package))
    example = tmp_path / "packages/sandbox/examples/new-ts"
    example.mkdir()
    (example / "package.json").write_text('{"dependencies":{"unknown": "1.0.0"}}')
    with pytest.raises(ValueError) as error:
        check(tmp_path)
    for name in ("py:httpx", "npm:@daytona/sdk", "npm:unknown"):
        assert name in str(error.value)


def test_live_review_detects_flags_and_separates_unavailable(capsys):
    from datetime import date

    review = runpy.run_path(str(ROOT / "scripts/review_upstream.py"))["review"]
    today = date(2026, 12, 18)
    entries = {
        "a": {"repo": "org/src", "tier": "P2"},
        "b": {"repo": "org/src", "tier": "P1"},
    }
    info = {
        "stargazers_count": 10000,
        "archived": False,
        "disabled": False,
        "pushed_at": "2026-12-17T00:00:00Z",
    }
    assert review(entries, today, lambda _: info) == 0
    assert capsys.readouterr().out.count("github.com/org/src") == 1
    assert (
        review(
            entries,
            today,
            lambda _: dict(
                info, archived=True, pushed_at="2025-12-18", stargazers_count=9999
            ),
        )
        == 1
    )
    out = capsys.readouterr().out
    assert "archived" in out and "365 days" in out and "star threshold" in out

    def unavailable(_):
        raise TimeoutError("sensitive detail")

    assert review(entries, today, unavailable) == 2
    out = capsys.readouterr().out
    assert "sensitive" not in out and "0 flagged, 1 unavailable" in out


def test_quota_stops_further_requests(capsys):
    from datetime import date
    from urllib.error import HTTPError

    review = runpy.run_path(str(ROOT / "scripts/review_upstream.py"))["review"]
    items = {key: {"repo": f"org/{key}", "tier": "P2"} for key in ["a", "b"]}
    calls = []

    def limited(repo):
        calls.append(repo)
        raise HTTPError("url", 403, "API quota", {"X-RateLimit-Remaining": "0"}, None)

    assert review(items, date(2026, 12, 18), limited) == 2
    assert calls == ["org/a"]
    assert "2 unavailable" in capsys.readouterr().out
