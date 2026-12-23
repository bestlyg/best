"""核验 MemOS 实际使用的 Qdrant 集合。回执只保存健康状态。"""

from urllib.parse import quote

import httpx


STORAGE_AUDIT = "qdrant-collections-v1"
_READY = ("green", "yellow", "grey")


class QdrantNotReady(RuntimeError):
    """Qdrant 集合不可用或缺少本阶段的存储收件。"""


async def collection_snapshot(port):
    """记录本机 Qdrant 集合和优化器状态，不保留集合名或错误正文。"""
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=5) as client:
        try:
            catalog = (await client.get("/collections")).raise_for_status().json()
            collections = []
            for item in catalog["result"]["collections"]:
                name = quote(item["name"], safe="")
                state = (await client.get(f"/collections/{name}")).raise_for_status().json()["result"]
                status = state["status"]
                collections.append({"status": status if status in (*_READY, "red") else "unknown",
                                    "optimizer_ok": state["optimizer_status"] == "ok"})
            return {"collections": collections}
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            return {"error": type(error).__name__}


def ready(snapshot, *, populated=False):
    """开始前可用新库，写入后需至少有一个健康集合。"""
    if not isinstance(snapshot, dict) or not isinstance(collections := snapshot.get("collections"), list):
        return False
    return "error" not in snapshot and (bool(collections) or not populated) and all(
        isinstance(item, dict) and item.get("status") in _READY
        and item.get("optimizer_ok") is True for item in collections
    )


async def record_storage(worker, target, phase, *, populated=False):
    """在继续原生调用之前记录并核验存储收件。"""
    storage = target.setdefault("storage_audit", {})
    try:
        storage[phase] = (await worker.get("/benchmark-storage", timeout=10)).raise_for_status().json()
    except (httpx.HTTPError, ValueError) as error:
        storage[phase] = {"error": type(error).__name__}
    if not ready(storage[phase], populated=populated):
        raise QdrantNotReady(phase)


def storage_verified(policy, formation, recall):
    """用归档收件重算资格，旧版回执沿用其原有审计口径。"""
    return policy is None or (
        policy == STORAGE_AUDIT
        and ready(formation.get("storage_audit", {}).get("before_formation"))
        and ready(formation.get("storage_audit", {}).get("after_formation"), populated=True)
        and ready(recall.get("storage_audit", {}).get("after_recall"), populated=True)
    )
