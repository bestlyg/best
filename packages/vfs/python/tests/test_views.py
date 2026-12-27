import asyncio
import io
import subprocess
import zipfile

import best_vfs as b
import pytest

pytestmark = pytest.mark.asyncio
RW = b.VolumeCapabilities.read_write()


async def test_scoped_tree_and_lazy_generation(tmp_path):
    calls = 0

    async def generate():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return "报告"

    raw = b.MemoryVolume({"reports/a/file": "ok", "private": "no"}, capabilities=RW)
    generated = b.GeneratedVolume(
        {"result": generate, "large": lambda: b"x"}, max_bytes=6
    )
    mount = b.CompositeVolume(
        {
            "scope": b.SubVolume(raw, "reports"),
            "selected": b.ManifestVolume({"report/today": (generated, "result")}),
        }
    )
    fs = b.VirtualFileSystem()
    fs.mount("/assets", mount)
    assert [item.name for item in await fs.listdir("/assets/selected/report")] == [
        "today"
    ]
    assert calls == 0
    assert await fs.read_file("/assets/scope/a/file") == "ok"
    assert (
        await asyncio.gather(
            *[fs.read_file("/assets/selected/report/today") for _ in range(5)]
        )
        == ["报告"] * 5
    )
    assert calls == 1
    with pytest.raises(ValueError):
        await generated.read("large")
    with pytest.raises(ValueError):
        await generated.read("result", max_bytes=2)
    with pytest.raises(FileNotFoundError):
        await mount.read("selected/result")
    with pytest.raises(PermissionError):
        await fs.write_file("/assets/scope/a/file", "no")
    with pytest.raises(ValueError):
        await mount.read("scope/../private")
    with pytest.raises(PermissionError):
        b.ManifestVolume(
            {"p": (b.MemoryVolume(capabilities=b.VolumeCapabilities(read=False)), "x")}
        )
    with pytest.raises(ValueError):
        b.GeneratedVolume({"a/b/c": generate, "a/b": generate})
    with pytest.raises(ValueError):
        b.CompositeVolume({"a/b": raw})


async def test_overlay_is_private_and_compare_and_swap():
    base = b.MemoryVolume({"d/f": "lower", "d/untouched": "ok"})
    vol = b.OverlayVolume(base, max_bytes=405)
    original = (await vol.stat("d/f")).version
    updates = await asyncio.gather(
        *(vol.commit("d/f", b"new", version=original) for _ in range(2)),
        return_exceptions=True,
    )
    assert sum(isinstance(x, FileExistsError) for x in updates) == 1
    assert await vol.read_range("d/f", 1, 2) == b"ew"
    with pytest.raises(FileExistsError):
        await vol.commit("d", b"", version=None)
    await vol.unlink("d/f")
    assert [item.name for item in await vol.listdir("d")] == ["untouched"]
    with pytest.raises(FileNotFoundError):
        await vol.read("d/f")
    await vol.commit("d/f", b"over", version=None)
    await vol.commit("d/g", b"extra", version=None)
    with pytest.raises(ValueError):
        await vol.commit("d/h", b"", version=None)
    assert await base.read("d/f") == b"lower"
    assert await vol.read("d/f") == b"over"


async def test_overlay_edits_existing_file_over_readonly_directory(tmp_path):
    (tmp_path / "note.txt").write_text("lower-disk")
    base = b.DirectoryVolume(tmp_path)
    assert (await base.stat("note.txt")).version is None
    vol = b.OverlayVolume(base)
    info = await vol.stat("note.txt")
    assert info.version
    await vol.commit("note.txt", b"upper-edit", version=info.version)
    assert await vol.read("note.txt") == b"upper-edit"
    assert await base.read("note.txt") == b"lower-disk"


async def test_readonly_zip_and_git(tmp_path):
    def archive(path):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as z:
            z.writestr(path, "123")
            z.writestr("empty/", "")
        return b.ArchiveVolume(stream.getvalue())

    vol = archive("a/b/c")
    assert await vol.read_range("a/b/c", 1, 3) == b"23"
    assert await vol.listdir("empty") == []
    with pytest.raises(ValueError):
        await archive("../secret").listdir("")
    with pytest.raises(ValueError):
        await vol.read("a/b/c", max_bytes=2)

    def git(*args):
        return (
            subprocess.check_output(["git", "-C", str(tmp_path), *args])
            .decode()
            .strip()
        )

    git("init", "-q")
    (tmp_path / "a").write_text("frozen")
    git("add", "a")
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "-c",
        "commit.gpgSign=false",
        "commit",
        "-qm",
        "initial",
    )
    commit_id = git("rev-parse", "HEAD")
    (tmp_path / "a").write_text("dirty")
    repo = b.GitVolume(tmp_path, commit_id)
    assert await repo.read("a") == b"frozen"
    with pytest.raises(ValueError):
        await repo.read("a", max_bytes=2)
    with pytest.raises(ValueError):
        b.GitVolume(tmp_path, "HEAD")


async def test_sqlite_versions_namespace_and_page(tmp_path):
    path = tmp_path / "files.db"
    db = b.DatabaseVolume(path, "one", capabilities=RW)
    other = b.DatabaseVolume(path, "two", capabilities=RW)
    await db.mkdir("logs")
    token = await db.commit("logs/a", b"abcdef", version=None)
    readonly = b.DatabaseVolume(path, "one")
    assert await readonly.read_range("logs/a", 1, 3) == b"bcd"
    assert (await readonly.stat("logs/a")).version == token
    with pytest.raises(PermissionError):
        await readonly.unlink("logs/a")
    with pytest.raises(ValueError):
        await readonly.read("logs/a", max_bytes=4)
    results = await asyncio.gather(
        *(db.commit("logs/a", b"new", version=token) for _ in range(2)),
        return_exceptions=True,
    )
    assert sum(isinstance(x, FileExistsError) for x in results) == 1
    assert await other.listdir("") == []
    with pytest.raises(OSError):
        await db.rmdir("logs")
    await db.rename("logs/a", "a")
    await db.rmdir("logs")
    await db.unlink("a")
    for i in range(129):
        await db.commit(str(i), b"", version=None)
    assert len(await db.listdir("")) == 129 and await db.read("0") == b""
    cursor = db.iterdir("")
    for _ in range(128):
        await anext(cursor)
    await db.unlink("0")
    with pytest.raises(ValueError, match="changed"):
        await anext(cursor)
