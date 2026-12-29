"""Exercise release gates and recovery without writing to a registry."""

import base64
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def checkout(tmp_path):
    script = tmp_path / "scripts/check_release.py"
    script.parent.mkdir()
    shutil.copyfile(ROOT / "scripts/check_release.py", script)
    for product, version in [
        ("sandbox", "1.2.3"),
        ("vfs", "0.1.2"),
        ("store", "0.1.0"),
    ]:
        root = tmp_path / "packages" / product
        (root / "python").mkdir(parents=True)
        (root / "typescript").mkdir()
        deps = {"best-vfs": "workspace:^"} if product == "sandbox" else {}
        (root / "typescript/package.json").write_text(
            json.dumps(
                {"name": f"best-{product}", "version": version, "dependencies": deps}
            )
        )
        (root / "python/pyproject.toml").write_text(
            f'[project]\nname = "best-{product}"\nversion = "{version}"\n'
            + ('dependencies = ["best-vfs>=0.1.0,<0.2.0"]\n' if deps else "")
        )
    for path, name in [("packages/sandbox-ui", "ui"), ("adapters/dsh", "dsh")]:
        directory = tmp_path / path
        directory.mkdir(parents=True)
        (directory / "package.json").write_text(
            json.dumps(
                {
                    "name": f"@best-sandbox/{name}",
                    "version": "1.2.3",
                    "dependencies": {
                        "best-vfs": "workspace:*",
                        "best-sandbox": "workspace:*",
                        "@best-sandbox/ui": "workspace:*",
                    }
                    if name == "dsh"
                    else {},
                }
            )
        )

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return runpy.run_path(str(script))["check_release"], commit(tmp_path)


@pytest.mark.parametrize("product,version", [("vfs", "0.1.2"), ("sandbox", "1.2.3")])
def test_verified_tag_and_manual_run(checkout, product, version):
    check, sha = checkout
    tag = f"refs/tags/{product}-v{version}"
    expected = {"product": product, "version": version, "vfs_version": "0.1.2"}
    assert check("push", tag) == expected
    assert check("workflow_dispatch", tag, sha, product) == expected
    assert check("workflow_dispatch", "refs/heads/main", product=product) == expected
    with pytest.raises(SystemExit):
        check(
            "workflow_dispatch", tag, sha, "vfs" if product == "sandbox" else "sandbox"
        )


@pytest.mark.parametrize(
    "event,ref,sha",
    [
        ("push", "refs/heads/main", ""),
        ("push", "refs/tags/v1.2.3", ""),
        ("push", "refs/tags/sandbox-v1.2.3-rc.1", ""),
        ("push", "refs/tags/sandbox-v1.2.4", ""),
        ("push", "refs/tags/vfs-v0.1.02", ""),
        ("workflow_dispatch", "refs/heads/feature", ""),
        ("workflow_dispatch", "refs/tags/sandbox-v1.2.3", ""),
        ("workflow_dispatch", "refs/tags/sandbox-v1.2.3", "0" * 40),
        ("workflow_dispatch", "refs/heads/main", "0" * 40),
    ],
)
def test_unverified_ref(checkout, event, ref, sha):
    check, _ = checkout
    with pytest.raises(SystemExit):
        check(event, ref, sha)


@pytest.mark.parametrize(
    "file,old,new",
    [
        ("packages/sandbox-ui/package.json", "1.2.3", "1.2.2"),
        ("adapters/dsh/package.json", "workspace:*", "^1.2.0"),
        ("packages/sandbox/python/pyproject.toml", "0.1.0", "0.1.3"),
        ("packages/sandbox/typescript/package.json", "workspace:^", "workspace:*"),
    ],
)
def test_sandbox_mismatch_does_not_block_vfs(checkout, tmp_path, file, old, new):
    check, _ = checkout
    path = tmp_path / file
    path.write_text(path.read_text().replace(old, new))
    with pytest.raises(SystemExit):
        check("push", "refs/tags/sandbox-v1.2.3")
    check("push", "refs/tags/vfs-v0.1.2")


@pytest.fixture
def publisher(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import publish_packages

    return publish_packages


def test_partial_pypi_release(publisher, monkeypatch, tmp_path):
    wheel = tmp_path / "best_vfs-0.1.2-py3-none-any.whl"
    sdist = tmp_path / "best_vfs-0.1.2.tar.gz"
    for path in [wheel, sdist]:
        path.write_bytes(b"test")

    def entry(path):
        return {
            "filename": path.name,
            "digests": {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
        }

    published = [entry(wheel)]
    monkeypatch.setattr(publisher, "metadata", lambda *args: {"urls": published})

    def upload(args, check):
        assert args[0] == "uv" and args[-1] == str(sdist) and check
        published.append(entry(sdist))

    monkeypatch.setattr(publisher.subprocess, "run", upload)
    for _ in range(2):
        publisher.publish(
            "pypi",
            {"packages": ["vfs"], "versions": {"vfs": "0.1.2"}},
            directory=tmp_path,
        )
    assert published == [entry(wheel), entry(sdist)]
    published[0]["yanked"] = True
    with pytest.raises(ValueError, match="Withdrawn"):
        publisher.publish(
            "pypi",
            {"packages": ["vfs"], "versions": {"vfs": "0.1.2"}},
            directory=tmp_path,
        )


def test_npm_recovery_and_order(publisher, monkeypatch, tmp_path):
    calls = []
    names = ["best-sandbox", "@best-sandbox/ui", "@best-sandbox/dsh"]
    paths = [
        tmp_path / f"{p}-1.2.3.tgz"
        for p in ["best-sandbox", "best-sandbox-ui", "best-sandbox-dsh"]
    ]
    for path in paths:
        path.write_bytes(path.name.encode())

    def record(path):
        integrity = base64.b64encode(
            hashlib.sha512(path.read_bytes()).digest()
        ).decode()
        return {"dist": {"integrity": "sha512-" + integrity}}

    published = {names[0]: record(paths[0])}
    monkeypatch.setattr(
        publisher, "metadata", lambda registry, name, version: published.get(name)
    )

    def upload(args, check):
        assert check and args[:2] == ["pnpm", "publish"]
        path = Path(args[2])
        calls.append(path)
        published[names[paths.index(path)]] = record(path)

    monkeypatch.setattr(publisher.subprocess, "run", upload)

    def publish(**kwargs):
        plan = {
            "packages": ["sdk", "ui", "dsh"],
            "versions": {"vfs": "0.1.2", "sdk": "1.2.3", "ui": "1.2.3", "dsh": "1.2.3"},
            "vfs": {"npm": "0.1.2", "pypi": "0.1.2"},
        }
        publisher.publish("npm", plan, directory=tmp_path, **kwargs)

    published["best-vfs"] = {}
    with pytest.raises(ValueError, match="Missing published"):
        publish(check_only=True)
    published[names[2]] = record(paths[1])
    with pytest.raises(ValueError, match="differs"):
        publish()
    assert not calls
    del published[names[2]]
    publish()
    publish()
    assert calls == paths[1:]


def test_npm_vfs_selection(publisher, tmp_path):
    with pytest.raises(ValueError):
        publisher.publish(
            "npm", {"packages": ["unknown"], "versions": {}}, directory=tmp_path
        )
    with pytest.raises(FileNotFoundError, match="best-vfs-0.1.2.tgz"):
        publisher.publish(
            "npm",
            {"packages": ["vfs"], "versions": {"vfs": "0.1.2"}},
            directory=tmp_path,
        )


def test_registry_errors_and_timeout(publisher, monkeypatch):
    def forbidden(*args, **kwargs):
        raise HTTPError("https://example.org", 403, "Forbidden", {}, None)

    monkeypatch.setattr(publisher, "urlopen", forbidden)
    with pytest.raises(HTTPError):
        publisher.metadata("npm", "@best-sandbox/dsh", "1.2.3")
    monkeypatch.setattr(publisher, "metadata", lambda *args: None)
    with pytest.raises(TimeoutError):
        publisher.wait_for("npm", "best-sandbox", "1.2.3", timeout=0)


def commit(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    git("add", ".")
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
        "Update",
    )
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    return git("rev-parse", "HEAD")


def plan_for(root, registry, before, sha, **kwargs):
    script = root / "scripts/check_release.py"
    return runpy.run_path(str(script))["release_plan"](
        registry,
        kwargs.pop("event", "push"),
        kwargs.pop("ref", "refs/heads/main"),
        sha,
        before=before,
        **kwargs,
    )


def replace(root, file, old, new):
    path = root / file
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


@pytest.mark.parametrize(
    "path,old,new,registry,key",
    [
        ("packages/vfs/typescript/package.json", "0.1.2", "0.1.10", "npm", "vfs"),
        ("packages/vfs/python/pyproject.toml", "0.1.2", "0.1.3", "pypi", "vfs"),
        ("packages/store/typescript/package.json", "0.1.0", "0.2.0", "npm", "store"),
        ("packages/store/python/pyproject.toml", "0.1.0", "0.1.1", "pypi", "store"),
        ("packages/sandbox/typescript/package.json", "1.2.3", "1.3.0", "npm", "sdk"),
        ("packages/sandbox/python/pyproject.toml", "1.2.3", "2.0.0", "pypi", "sandbox"),
        ("packages/sandbox-ui/package.json", "1.2.3", "1.2.4", "npm", "ui"),
        ("adapters/dsh/package.json", "1.2.3", "1.2.4", "npm", "dsh"),
    ],
)
def test_single_manifest_bump(checkout, tmp_path, path, old, new, registry, key):
    _, before = checkout
    replace(tmp_path, path, old, new)
    sha = commit(tmp_path)
    result = plan_for(tmp_path, registry, before, sha)
    assert result["packages"] == [key]
    assert result["versions"][key] == new
    if key in ("sdk", "sandbox"):
        assert result["vfs"] == {registry: "0.1.2"}
    other = "npm" if registry == "pypi" else "pypi"
    assert plan_for(tmp_path, other, before, sha)["packages"] == []


def test_push_range_and_summary(checkout, tmp_path):
    _, before = checkout
    replace(tmp_path, "packages/sandbox-ui/package.json", "1.2.3", "1.2.4")
    replace(tmp_path, "packages/store/typescript/package.json", "0.1.0", "0.2.0")
    commit(tmp_path)
    replace(tmp_path, "packages/sandbox-ui/package.json", "1.2.4", "1.2.5")
    middle = commit(tmp_path)
    # A final commit without any bumps must not hide earlier changes.
    (tmp_path / "package.json").write_text('{"private":true,"version":"9.0.0"}')
    replace(tmp_path, "packages/sandbox/typescript/package.json", "{", "{ ")
    sha = commit(tmp_path)
    for base, scope, packages in [(before, "all", ["store", "ui"]), (middle, "", [])]:
        output = tmp_path / "out"
        output.write_text("")
        subprocess.run(
            [sys.executable, "scripts/check_release.py"],
            cwd=tmp_path,
            check=True,
            env={
                **os.environ,
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_SHA": sha,
                "BEFORE": base,
                "RELEASE_REGISTRY": "npm",
                "GITHUB_OUTPUT": str(output),
                "GITHUB_STEP_SUMMARY": str(tmp_path / "summary"),
            },
        )
        outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
        assert outputs["scope"] == scope
        plan = json.loads(outputs["plan"])
        assert plan["packages"] == packages
        assert plan["versions"]["ui"] == "1.2.5"
    summary = (tmp_path / "summary").read_text()
    assert (
        "@best-sandbox/ui 1.2.5" in summary and "No package version changes" in summary
    )


@pytest.mark.parametrize(
    "registry,path,old,new",
    [
        ("npm", "packages/sandbox-ui/package.json", "1.2.3", "1.2.2"),
        ("npm", "packages/sandbox-ui/package.json", "1.2.3", "1.3.0-beta.1"),
        (
            "npm",
            "packages/sandbox-ui/package.json",
            '"name"',
            '"private": true, "name"',
        ),
        ("pypi", "packages/store/python/pyproject.toml", "best-store", "my-store"),
        (
            "pypi",
            "packages/store/python/pyproject.toml",
            "[project]",
            '[project]\nclassifiers = ["Private :: Do Not Upload"]',
        ),
    ],
)
def test_unsafe_main_change(checkout, tmp_path, registry, path, old, new):
    _, before = checkout
    replace(tmp_path, path, old, new)
    with pytest.raises(SystemExit):
        plan_for(tmp_path, registry, before, commit(tmp_path))


def test_push_boundaries_and_manual_recovery(checkout, tmp_path):
    _, before = checkout
    replace(tmp_path, "packages/sandbox-ui/package.json", "1.2.3", "1.2.4")
    sha = commit(tmp_path)
    for options in [
        {"before": "0" * 40},
        {"before": "HEAD~1"},
        {"sha": before},
        {"event": "pull_request"},
        {"ref": "refs/heads/dev"},
    ]:
        with pytest.raises(SystemExit):
            plan_for(tmp_path, "npm", **({"before": before, "sha": sha} | options))
    for registry, key in [("npm", "ui"), ("npm", "store"), ("pypi", "store")]:
        assert plan_for(
            tmp_path, registry, "", sha, event="workflow_dispatch", target=key
        )["packages"] == [key]
    with pytest.raises(SystemExit):
        plan_for(
            tmp_path,
            "npm",
            "",
            sha,
            event="workflow_dispatch",
            target="all",
            ref="refs/tags/sandbox-v1.2.3",
            release_sha=sha,
        )


def test_mixed_versions_and_dependencies(publisher, monkeypatch, tmp_path):
    plan = {
        "packages": ["vfs", "store", "sdk", "ui", "dsh"],
        "versions": {
            "vfs": "0.1.3",
            "store": "0.1.1",
            "sdk": "1.3.0",
            "ui": "1.2.4",
            "dsh": "2.0.0",
        },
        "vfs": {"npm": "0.1.3", "pypi": "0.1.2"},
    }
    for *_, path in publisher.archives("npm", plan, tmp_path):
        path.touch()
    monkeypatch.setattr(publisher, "metadata", lambda *args: None)
    calls = []

    def wait(registry, name, version, archive=None):
        if not archive:
            calls.append((registry, name, version))

    monkeypatch.setattr(publisher, "wait_for", wait)
    monkeypatch.setattr(
        publisher.subprocess,
        "run",
        lambda args, check: calls.append(Path(args[2]).name),
    )
    publisher.publish("npm", plan, tmp_path)
    assert calls == [
        "best-vfs-0.1.3.tgz",
        "best-store-0.1.1.tgz",
        ("npm", "best-vfs", "0.1.3"),
        ("pypi", "best-vfs", "0.1.2"),
        "best-sandbox-1.3.0.tgz",
        "best-sandbox-ui-1.2.4.tgz",
        ("npm", "best-vfs", "0.1.3"),
        ("npm", "best-sandbox", "1.3.0"),
        ("npm", "@best-sandbox/ui", "1.2.4"),
        "best-sandbox-dsh-2.0.0.tgz",
    ]


def test_do_not_move_latest_backwards(publisher, monkeypatch, tmp_path):
    (tmp_path / "best-store-0.1.0.tgz").touch()
    monkeypatch.setattr(
        publisher,
        "metadata",
        lambda registry, name, v: {"version": "0.2.0"} if v == "latest" else None,
    )
    with pytest.raises(ValueError, match="latest"):
        publisher.publish(
            "npm", {"packages": ["store"], "versions": {"store": "0.1.0"}}, tmp_path
        )


def test_npm_first_release_after_staging(publisher, monkeypatch, tmp_path):
    archive = tmp_path / "best-store-0.1.0.tgz"
    archive.touch()
    calls = []
    monkeypatch.setattr(
        publisher,
        "metadata",
        lambda registry, name, v: {"version": "0.0.0-stage"} if v == "latest" else None,
    )
    monkeypatch.setattr(publisher, "wait_for", lambda *args: None)
    monkeypatch.setattr(
        publisher.subprocess, "run", lambda args, check: calls.append(args)
    )
    publisher.publish(
        "npm", {"packages": ["store"], "versions": {"store": "0.1.0"}}, tmp_path
    )
    assert len(calls) == 1 and calls[0][2] == str(archive.resolve())


def test_missing_vfs_blocks_sandbox_upload(publisher, monkeypatch, tmp_path):
    (tmp_path / "best-sandbox-1.2.3.tgz").touch()
    monkeypatch.setattr(publisher, "metadata", lambda *args: None)

    def unavailable(registry, name, version):
        if registry == "pypi":
            raise TimeoutError(name)

    monkeypatch.setattr(publisher, "wait_for", unavailable)
    monkeypatch.setattr(
        publisher.subprocess, "run", lambda *a, **kw: pytest.fail("unexpected upload")
    )
    plan = {
        "packages": ["sdk"],
        "versions": {"sdk": "1.2.3"},
        "vfs": {"npm": "0.1.2", "pypi": "0.1.3"},
    }
    with pytest.raises(TimeoutError, match="best-vfs"):
        publisher.publish("npm", plan, tmp_path)


def test_tag_dispatch_selection(checkout, tmp_path):
    _, sha = checkout
    for registry, target, selected in [
        ("npm", "all", ["sdk", "ui", "dsh"]),
        ("pypi", "sandbox", ["sandbox"]),
    ]:
        plan = plan_for(
            tmp_path,
            registry,
            "",
            sha,
            event="workflow_dispatch",
            target=target,
            ref="refs/tags/sandbox-v1.2.3",
            release_sha=sha,
        )
        assert plan["packages"] == selected
        assert plan["vfs"] == {"npm": "0.1.2", "pypi": "0.1.2"}
        with pytest.raises(SystemExit):
            plan_for(
                tmp_path,
                registry,
                "",
                sha,
                event="workflow_dispatch",
                target=target,
                ref="refs/tags/sandbox-v1.2.3",
                release_sha="0" * 40,
            )


def test_vfs_coordination_only_for_dual_release(checkout, tmp_path):
    _, before = checkout
    replace(tmp_path, "packages/vfs/typescript/package.json", "0.1.2", "0.1.3")
    replace(tmp_path, "packages/sandbox/typescript/package.json", "1.2.3", "1.3.0")
    sha = commit(tmp_path)
    assert plan_for(tmp_path, "npm", before, sha)["vfs"] == {"npm": "0.1.3"}
    replace(tmp_path, "packages/vfs/python/pyproject.toml", "0.1.2", "0.1.4")
    replace(tmp_path, "packages/sandbox/python/pyproject.toml", "1.2.3", "1.3.1")
    sha = commit(tmp_path)
    for registry in ["npm", "pypi"]:
        assert plan_for(tmp_path, registry, before, sha)["vfs"] == {
            "npm": "0.1.3",
            "pypi": "0.1.4",
        }
