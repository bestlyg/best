"""Decode a workspace ZIP in memory. No archive path is ever extracted to the host."""

import base64
import io
import re
import stat
import zipfile

from .volumes import VOLUME_MAX_BYTES, validate_volume_path


def unpack(data: bytes) -> dict[str, str | None]:
    if len(data) > 2 * VOLUME_MAX_BYTES:
        raise ValueError("Archive exceeds limit")
    tree: dict[str, str | None] = {}
    remaining = VOLUME_MAX_BYTES
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist()) > 4096:
            raise ValueError("Too many entries")
        for info in z.infolist():
            path = validate_volume_path(info.orig_filename.removesuffix("/"))
            directory = info.is_dir()
            mode = stat.S_IFMT(info.external_attr >> 16)
            if (
                re.match("[a-zA-Z]:", path)
                or info.orig_filename != info.filename
                or path in tree
                or info.flag_bits & 1
                or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                or mode not in (0, stat.S_IFDIR if directory else stat.S_IFREG)
                or (directory and info.file_size)
            ):
                raise ValueError("Invalid workspace entry")
            if info.file_size > remaining:
                raise ValueError("Workspace exceeds limit")
            content = z.read(info)
            if len(content) != info.file_size:
                raise ValueError("Invalid file size")
            remaining -= len(content)
            tree[path] = None if directory else base64.b64encode(content).decode()
    # Some ZIP writers omit explicit entries for non-empty directories.
    for path in tuple(tree):
        while "/" in path:
            path = path.rsplit("/", 1)[0]
            if path in tree:
                if tree[path] is not None:
                    raise ValueError("File conflicts with directory")
                break
            if len(tree) >= 4096:
                raise ValueError("Too many entries")
            tree[path] = None
    return tree
