"""Exercise release gates and recovery without writing to a registry."""

import base64
import hashlib
import json
import runpy
import shutil
import subprocess
from pathlib import Path
from urllib.error import HTTPError

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def checkout(tmp_path):
    script = tmp_path / "scripts/check_release.py"
    script.parent.mkdir()
    shutil.copyfile(ROOT / "scripts/check_release.py", script)
    for product, version in [("sandbox", "1.2.3"), ("vfs", "0.1.2")]:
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
                        "best-sandbox": "workspace:*",
                        "@best-sandbox/ui": "workspace:*",
                    }
                    if name == "dsh"
                    else {},
                }
            )
        )

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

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
    return runpy.run_path(str(script))["check_release"], git("rev-parse", "HEAD")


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
        publisher.publish("pypi", "vfs", "0.1.2", "0.1.2", directory=tmp_path)
    assert published == [entry(wheel), entry(sdist)]
    published[0]["yanked"] = True
    with pytest.raises(ValueError, match="Withdrawn"):
        publisher.publish("pypi", "vfs", "0.1.2", "0.1.2", directory=tmp_path)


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
        publisher.publish(
            "npm", "sandbox", "1.2.3", "0.1.2", directory=tmp_path, **kwargs
        )

    with pytest.raises(ValueError, match="best-vfs"):
        publish()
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


def test_npm_vfs_selection(publisher, monkeypatch, tmp_path):
    with pytest.raises(ValueError):
        publisher.publish("npm", "vfs", "0.1.2", "0.1.2", directory=tmp_path)
    with pytest.raises(FileNotFoundError, match="best-vfs-0.1.2.tgz"):
        publisher.publish("npm", "vfs", "0.1.2", "0.1.2", "vfs", tmp_path)


def test_registry_errors_and_timeout(publisher, monkeypatch):
    def forbidden(*args, **kwargs):
        raise HTTPError("https://example.org", 403, "Forbidden", {}, None)

    monkeypatch.setattr(publisher, "urlopen", forbidden)
    with pytest.raises(HTTPError):
        publisher.metadata("npm", "@best-sandbox/dsh", "1.2.3")
    monkeypatch.setattr(publisher, "metadata", lambda *args: None)
    with pytest.raises(TimeoutError):
        publisher.wait_for("npm", "best-sandbox", "1.2.3", timeout=0)
