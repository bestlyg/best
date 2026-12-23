"""共享原生购物运行及复核的冻结数据校验。"""

from hashlib import file_digest, sha1, sha256
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


SHOPPING_ASSETS_REVISION = "46120a5c931d04a47bd791965d757207b7372b62"
SHOPPING_ASSETS_REPO = "ai-hyz/MemoryArena-product-db"


def verify_assets(assets, manifest_sha):
    """按固定清单逐文件核对 LFS 或 Git blob 内容，使用流式摘要读取商品库。"""
    manifest_path = assets / "manifest.json"
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if sha256(raw).hexdigest() != manifest_sha or (manifest["repo"], manifest["revision"]) != (
        SHOPPING_ASSETS_REPO, SHOPPING_ASSETS_REVISION
    ):
        raise ValueError("Unexpected WebShop product assets")
    paths = {entry["rfilename"] for entry in manifest["files"]}
    if (len(paths) != len(manifest["files"])
        or not {"items_shuffle.json", "items_ins_v2.json", "domain_data.json"} <= paths
        or not any(name.startswith("product_catalog/") for name in paths)
        or not any(name.startswith("search_engine/indexes-full/") for name in paths)):
        raise ValueError("Incomplete WebShop product manifest")
    for entry in manifest["files"]:
        path = (assets / entry["rfilename"]).resolve()
        if not path.is_relative_to(assets) or path.stat().st_size != entry["size"]:
            raise ValueError(f"WebShop asset size or path differs: {entry['rfilename']}")
        lfs = entry.get("lfs")
        with path.open("rb") as stream:
            checksum = file_digest(stream, "sha256") if lfs else file_digest(
                stream, lambda: sha1(f"blob {entry['size']}\0".encode(), usedforsecurity=False),
            )
        if checksum.hexdigest() != (lfs["sha256"] if lfs else entry["blobId"]):
            raise ValueError(f"WebShop asset checksum differs: {entry['rfilename']}")


def _asset_snapshot(assets: Path, manifest_sha: str) -> dict:
    """记录同一商品清单中可复用校验的文件身份和修改状态。"""
    raw = (assets / "manifest.json").read_bytes()
    if sha256(raw).hexdigest() != manifest_sha:
        raise ValueError("Unexpected WebShop product manifest")
    stamps = {}
    for entry in json.loads(raw)["files"]:
        name = entry["rfilename"]
        path = (assets / name).resolve()
        if not path.is_relative_to(assets):
            raise ValueError(f"WebShop asset path differs: {name}")
        state = path.stat()
        stamps[name] = [str(path), state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns, state.st_ctime_ns]
    return {"format": "webshop-assets-v1", "manifest_sha256": manifest_sha,
            "verifier_sha256": sha256(Path(__file__).read_bytes()).hexdigest(), "files": stamps}


def verify_asset_receipt(assets: Path, manifest_sha: str, receipt: Path | None) -> dict | None:
    """显式提供校验回执时复用原验证器的结果，文件状态变化后重新逐文件校验。"""
    if receipt is None:
        verify_assets(assets, manifest_sha)
        return None
    before = _asset_snapshot(assets, manifest_sha)
    encoded = (json.dumps(before, ensure_ascii=False, sort_keys=True) + "\n").encode()
    previous = receipt.read_bytes() if receipt.is_file() else None
    reused = previous == encoded
    if not reused:
        if previous is not None:
            existing = json.loads(previous)
            if not isinstance(existing, dict) or existing.get("format") != before["format"]:
                raise ValueError("Expected an existing WebShop asset verification receipt")
        verify_assets(assets, manifest_sha)
        if _asset_snapshot(assets, manifest_sha) != before:
            raise ValueError("WebShop assets changed during independent verification")
        receipt.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with NamedTemporaryFile(dir=receipt.parent, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(encoded)
                stream.flush()
                temporary.replace(receipt)
            finally:
                temporary.unlink(missing_ok=True)
    return {"mode": "reused_verified_assets" if reused else "full_hashes",
            "receipt_sha256": sha256(encoded).hexdigest(), "files": len(before["files"])}


