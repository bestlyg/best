"""Portable BestStore v1 objects. Identity covers uncompressed typed bytes."""

import asyncio
import hashlib
import json
import os
import re
import struct
import tempfile
import zlib
from pathlib import Path

KEY = re.compile("[0-9a-f]{64}")
GEAR = [
    int.from_bytes(hashlib.sha256(bytes([i])).digest()[:4], "big") for i in range(256)
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(kind, fields):
    return kind + json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode()


def split(data):
    """Gear CDC with an 8 KiB minimum, 16 KiB target mask and 64 KiB cap."""
    start = state = 0
    for end, byte in enumerate(data, 1):
        state = ((state << 1) + GEAR[byte]) & 0xFFFFFFFF
        size = end - start
        if size >= 65536 or (size >= 8192 and state & 16383 == 0):
            yield data[start:end]
            start = end
            state = 0
    if start < len(data):
        yield data[start:]


def pack(raw, prior):
    compressed = zlib.compress(raw, 3)
    full = b"z" + compressed if len(compressed) < len(raw) else b"r" + raw
    if not prior:
        return full, None
    key, old = prior
    common = min(len(old), len(raw))
    prefix = suffix = 0
    while prefix < common and raw[prefix] == old[prefix]:
        prefix += 1
    while suffix < common - prefix and raw[-suffix - 1] == old[-suffix - 1]:
        suffix += 1
    delta = struct.pack(">II", prefix, suffix) + zlib.compress(
        raw[prefix : len(raw) - suffix], 3
    )
    return (delta, key) if len(delta) + 64 < len(full) else (full, None)


def unpack(data, old):
    if old is None:
        if data[:1] == b"r":
            return data[1:]
        if data[:1] == b"z":
            return zlib.decompress(data[1:])
        raise ValueError("Unknown representation")
    left, right = struct.unpack(">II", data[:8])
    if left + right > len(old):
        raise ValueError("Invalid delta")
    return old[:left] + zlib.decompress(data[8:]) + old[len(old) - right :]


def links(raw):
    if raw[:1] == b"B":
        return []
    fields = json.loads(raw[1:])
    if raw[:1] == b"T":
        return [entry[2] for entry in fields]
    if raw[:1] == b"F":
        return [chunk[0] for chunk in fields[1]]
    if raw[:1] == b"C":
        return [fields[0], *fields[1]]
    raise ValueError("Unknown object")


class DiskBlobs:
    """本机独占目录中的不可变块。目录由宿主控制，每个数据库使用单独前缀。"""

    def __init__(self, path):
        self.root = Path(path).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)

    def _path(self, key, *, directory=False):
        pattern = r"[0-9a-f]{32}/" + ("" if directory else r"[0-9a-f]{64}")
        if not re.fullmatch(pattern, key):
            raise ValueError("Invalid blob path")
        return self.root / key

    async def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    async def write(self, key: str, data: bytes):
        path = self._path(key)
        path.parent.mkdir(mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            try:
                tmp.write(data)
                tmp.flush()
                os.fsync(tmp.fileno())
                tmp.close()
                os.replace(tmp.name, path)
                if os.name == "posix":
                    fd = os.open(path.parent, os.O_RDONLY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
            finally:
                Path(tmp.name).unlink(missing_ok=True)

    async def keys(self, prefix: str):
        for path in self._path(prefix, directory=True).glob("*"):
            if KEY.fullmatch(path.name):
                yield prefix + path.name

    async def delete(self, key: str):
        self._path(key).unlink(missing_ok=True)


class S3Blobs:
    """通过宿主传入的 boto3 S3 客户端保存不可变块，bucket 需要读写、列举和删除权限。"""

    def __init__(self, client, bucket: str):
        self.client = client
        self.bucket = bucket

    async def read(self, key: str) -> bytes:
        def fetch():
            body = self.client.get_object(Bucket=self.bucket, Key=key)["Body"]
            try:
                return body.read()
            finally:
                body.close()

        return await asyncio.to_thread(fetch)

    async def write(self, key: str, data: bytes):
        await asyncio.to_thread(
            self.client.put_object, Bucket=self.bucket, Key=key, Body=data
        )

    async def keys(self, prefix: str):
        args = {"Bucket": self.bucket, "Prefix": prefix}
        while True:
            page = await asyncio.to_thread(self.client.list_objects_v2, **args)
            for item in page.get("Contents", []):
                yield item["Key"]
            if not page.get("IsTruncated"):
                return
            args["ContinuationToken"] = page["NextContinuationToken"]

    async def delete(self, key: str):
        await asyncio.to_thread(self.client.delete_object, Bucket=self.bucket, Key=key)
