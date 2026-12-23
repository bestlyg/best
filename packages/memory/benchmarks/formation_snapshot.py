"""开发评估的首次召回前快照。只复制存储文件，绝不复制问题、答案或评分。"""

from contextlib import closing
from functools import cache
from hashlib import file_digest, sha256
from pathlib import Path
import shutil
import sqlite3

from product_baseline import fingerprint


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
def writer_code():
    """允许修改只读排序和组装实现。其他 SDK 源码变化均要求重新冷启动。"""
    root = Path(__file__).resolve().parents[1] / "src/best_memory"
    return fingerprint({str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
                        for path in root.rglob("*.py") if str(path.relative_to(root)) not in
                        ("plugins/retrieval/ranking.py", "plugins/retrieval/composition.py")})


def formation_identity(assembly):
    if assembly["scheduled_processors"]:
        raise ValueError("Scheduled processors cannot be frozen during a live evaluation")
    bindings = [b for b in assembly["bindings"] if b["port"] not in ("ranker", "composer")]
    return fingerprint([writer_code(), dict(assembly, bindings=bindings)])


def snapshot_root(receipt, case, side):
    return receipt.parent / "snapshots" / receipt.stem / fingerprint(case) / side


def freeze_sdk(receipt, case, directory, assembly):
    """用 SQLite 在线备份捕获已提交的 WAL，同时保存正文文件。"""
    identity = formation_identity(assembly)
    target = snapshot_root(receipt, case, "sdk")
    target.mkdir(parents=True, mode=0o700)
    for name in ("memory.sqlite3", "vectors.sqlite3"):
        uri = (directory / name).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as src, closing(sqlite3.connect(target / name)) as dst:
            src.backup(dst)
    bodies = directory / "bodies"
    if bodies.is_dir():
        shutil.copytree(bodies, target / "bodies", symlinks=True)
    return {"sha256": tree_digest(target), "writer": identity}


def restore_tree(receipt, case, side, expected, directory):
    """先核对封存内容，再在独立新目录中复核副本，原库始终不交给运行器。"""
    source = snapshot_root(receipt, case, side)
    if (directory.exists() and any(directory.iterdir())) or tree_digest(source) != expected:
        raise ValueError("Changed snapshot or nonempty target")
    shutil.copytree(source, directory, dirs_exist_ok=True, symlinks=True)
    if tree_digest(directory) != expected:
        raise ValueError("Formation snapshot changed during copy")
