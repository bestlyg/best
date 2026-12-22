"""Incremental transport for synchronized volumes. File bodies travel only on cache misses and changes."""

import base64
import re

from .volumes import VOLUME_MAX_BYTES, Volume, sha256_digest, validate_volume_path

# SDK paths include a leading slash. worker trees use the mount name.
BLOCK = 1 << 20


def encoded_size(value):
    # Check the alphabet and round-trip only the tail to verify canonical padding.
    if (
        not isinstance(value, str)
        or len(value) % 4
        or not re.fullmatch(r"[A-Za-z0-9+/]*={0,2}", value)
    ):
        raise ValueError("Invalid Base64 file")
    tail = value[-4:]
    data = base64.b64decode(tail, validate=True)
    if base64.b64encode(data).decode() != tail:
        raise ValueError("Invalid Base64 file")
    return (len(value) - len(tail)) // 4 * 3 + len(data)


def decode_block(value, limit):
    if encoded_size(value) > limit:
        raise ValueError("Block exceeds limit")
    return base64.b64decode(value, validate=True)


class Transfer:
    def __init__(
        self, vfs, max_file=VOLUME_MAX_BYTES, max_total=256 << 20, max_files=4096
    ):
        self.vfs = vfs
        self.max_file = max_file
        self.max_total = max_total
        self.max_files = max_files
        self.entries = 0
        self.source = {}
        self.received = {}
        self.sent_bytes = self.received_bytes = self.size = 0
        self._last = None

    async def describe(self, rel):
        path = "/" + rel
        v, p = self.vfs._resolve(path, "read")
        stat = await v.stat(p)
        size = stat.size
        if (
            type(size) is not int
            or size < 0
            or size > min(self.max_file, self.max_total - self.size)
        ):
            raise ValueError("Workspace exceeds limit")
        self.size += size
        # A provider's opaque version is not necessarily a content digest.
        digest = stat.version if type(v).stat is Volume.stat else None
        if not digest:
            data = await self.vfs.download(path, max_bytes=size)
            if len(data) != size:
                raise ValueError("File size changed")
            digest = sha256_digest(data)
        self.source[rel] = size
        return f"{size}-{digest}", stat.version

    async def dispatch(self, frame):
        path = validate_volume_path(frame["path"])
        offset = frame["offset"]
        if type(offset) is not int or offset < 0:
            raise ValueError("Invalid offset")
        if frame["method"] == "get":
            length = frame["length"]
            size = self.source[path]
            if type(length) is not int or not 0 < length <= min(
                BLOCK, size - offset, self.max_total - self.sent_bytes
            ):
                raise ValueError("Invalid range")
            v, p = self.vfs._resolve("/" + path, "read")
            if type(v).read_range is Volume.read_range:
                if not self._last or self._last[0] != path:
                    self._last = path, await v.read(p, max_bytes=size)
                block = self._last[1][offset : offset + length]
            else:
                block = await v.read_range(p, offset, length)
            if len(block) != length:
                raise ValueError("Incomplete block")
            self.sent_bytes += length
            if offset + length == size:
                self._last = None
            return base64.b64encode(block).decode()
        if frame["method"] != "put":
            raise ValueError("Unknown workspace operation")
        block = decode_block(
            frame["data"],
            min(BLOCK, self.max_file - offset, self.max_total - self.received_bytes),
        )
        data = self.received.setdefault(path, bytearray())
        if len(self.received) > self.max_files or offset != len(data) or not block:
            raise ValueError("Invalid workspace block")
        data.extend(block)
        self.received_bytes += len(block)
        return True

    def verify(self, originals, updates):
        """Verify all writable trees together before any volume receives a change."""
        total = count = 0
        pending = set(self.received)
        for name, (before, _) in originals.items():
            after = updates.get(name)
            if after is None:
                raise ValueError("Missing synchronized mount manifest")
            count += len(after)
            if count > self.max_files:
                raise ValueError("Invalid workspace manifest")
            for rel, key in after.items():
                path = name + "/" + validate_volume_path(rel)
                if key is None:
                    continue
                if before.get(rel) == key:
                    total += self.source[path]
                    continue
                data = self.received.get(path, b"")
                if key != f"{len(data)}-{sha256_digest(data)}":
                    raise ValueError("Workspace digest mismatch")
                pending.discard(path)
                total += len(data)
        if pending or total > self.max_total:
            raise ValueError("Invalid workspace transfer")
