"""开发评估的首次召回前快照。只复制存储文件，绝不复制问题、答案或评分。"""

from contextlib import closing
from functools import cache
from hashlib import file_digest, sha256
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory

from product_baseline import fingerprint


SDK_DATABASES = {
    "python": ("memory.sqlite3", "vectors.sqlite3"),
    "typescript": ("memory.node.sqlite3", "vectors.node.sqlite3"),
}


def tree_digest(root):
    """以相对路径和逐文件内容绑定整份快照，拒绝外部链接及特殊文件。"""
    if root.is_symlink() or not root.is_dir() or root.resolve() != root.absolute():
        raise ValueError("Expected a local snapshot directory")
    files = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("Unexpected link or special file in snapshot")
        if path.is_file():
            with path.open("rb") as stream:
                files[str(path.relative_to(root))] = file_digest(stream, "sha256").hexdigest()
    if not files:
        raise ValueError("Empty formation snapshot")
    return fingerprint(files)


@cache
def writer_code(runtime="python"):
    """绑定候选运行时源码，保留 Python 只读排序和组装的历史豁免。"""
    package = Path(__file__).resolve().parents[1]
    if runtime == "typescript":
        packages = package.parent
        sources = {}
        for component in ("memory", "vfs"):
            root = packages / component / "typescript/src"
            files = sorted(root.rglob("*.mts"))
            if not files:
                raise ValueError(f"Missing TypeScript snapshot writer sources: {root}")
            for path in files:
                sources[str(path.relative_to(packages))] = sha256(path.read_bytes()).hexdigest()
        return fingerprint(sources)
    if runtime != "python":
        raise ValueError(f"Unsupported snapshot runtime: {runtime}")
    root = package / "python/src/best_memory"
    if not root.is_dir():
        root = package / "src/best_memory"
    return fingerprint({str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
                        for path in root.rglob("*.py") if str(path.relative_to(root)) not in
                        ("plugins/retrieval/ranking.py", "plugins/retrieval/composition.py")})


def formation_identity(assembly):
    if assembly["scheduled_processors"]:
        raise ValueError("Scheduled processors cannot be frozen during a live evaluation")
    bindings = [b for b in assembly["bindings"] if b["port"] not in ("ranker", "composer")]
    runtime = assembly.get("engine_runtime", "python")
    return fingerprint([writer_code(runtime), dict(assembly, bindings=bindings)])


def snapshot_root(receipt, case, side):
    return receipt.parent / "snapshots" / receipt.stem / fingerprint(case) / side


def freeze_sdk(receipt, case, directory, assembly):
    """用 SQLite 在线备份捕获已提交的 WAL，同时保存正文文件。"""
    identity = formation_identity(assembly)
    target = snapshot_root(receipt, case, "sdk")
    if target.resolve() != target.absolute():
        raise ValueError("Expected a local snapshot directory")
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    databases = SDK_DATABASES[assembly.get("engine_runtime", "python")]
    target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".sdk-") as temporary:
        staging = Path(temporary).resolve()
        for name in databases:
            database = directory / name
            if database.is_symlink():
                raise ValueError(f"Unexpected link in SDK storage: {name}")
            uri = database.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as src, closing(sqlite3.connect(staging / name)) as dst:
                src.backup(dst)
        bodies = directory / "bodies"
        if bodies.is_symlink():
            raise ValueError("Unexpected link in SDK storage: bodies")
        if bodies.is_dir():
            shutil.copytree(bodies, staging / "bodies", symlinks=True)
        digest = tree_digest(staging)
        staging.rename(target)
    return {"sha256": digest, "writer": identity}


def restore_tree(receipt, case, side, expected, directory):
    """先核对封存内容，再在独立新目录中复核副本，原库始终不交给运行器。"""
    source = snapshot_root(receipt, case, side)
    if (directory.exists() and any(directory.iterdir())) or tree_digest(source) != expected:
        raise ValueError("Changed snapshot or nonempty target")
    shutil.copytree(source, directory, dirs_exist_ok=True, symlinks=True)
    if tree_digest(directory) != expected:
        raise ValueError("Formation snapshot changed during copy")
