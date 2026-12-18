"""Decode a workspace ZIP in memory. No archive path is ever extracted to the host."""

import base64
import io
import re
import stat
import zipfile

from .volumes import validate_volume_path

INLINE_LIMIT = 32 << 20


def zip_index(data: bytes) -> tuple[zipfile.ZipFile, dict[str, zipfile.ZipInfo | None]]:
    if len(data) > 2 * INLINE_LIMIT:
        raise ValueError("Archive exceeds limit")
    tree: dict[str, zipfile.ZipInfo | None] = {}
    remaining = INLINE_LIMIT
    z = zipfile.ZipFile(io.BytesIO(data))
    try:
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
            if directory:
                z.read(info)
            remaining -= info.file_size
            tree[path] = None if directory else info
    except BaseException:
        z.close()
        raise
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
    return z, tree


def read_entry(z, info, offset, length):
    # Validate the full entry CRC, retaining only the requested slice.
    out = bytearray()
    position = 0
    with z.open(info) as stream:
        while chunk := stream.read(64 << 10):
            first = max(0, offset - position)
            last = min(len(chunk), offset + length - position)
            if first < last:
                out.extend(chunk[first:last])
            position += len(chunk)
    if position != info.file_size:
        raise ValueError("Invalid file size")
    return bytes(out)


def unpack(data: bytes) -> dict[str, str | None]:
    z, entries = zip_index(data)
    with z:
        return {
            path: None
            if info is None
            else base64.b64encode(read_entry(z, info, 0, info.file_size)).decode()
            for path, info in entries.items()
        }
