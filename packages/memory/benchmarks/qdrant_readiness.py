"""核验 MemOS 使用的 Qdrant 集合和 Neo4j 数据库。"""

from asyncio import timeout
from urllib.parse import quote

import httpx

STORAGE_AUDIT = "qdrant-collections-v1"
GRAPH_STORAGE_AUDIT = "qdrant-collections-neo4j-v2"
STORAGE_AUDITS = (STORAGE_AUDIT, GRAPH_STORAGE_AUDIT)
_READY = ("green", "yellow", "grey")


class QdrantNotReady(RuntimeError):
    """Qdrant 集合不可用或缺少本阶段的存储收件。"""


class Neo4jNotReady(RuntimeError):
    """Neo4j 无法执行只读健康查询或缺少本阶段收件。"""


async def neo4j_snapshot(port, password):
    """用生产配置的本机数据库和认证执行只读健康查询。"""
    from neo4j import READ_ACCESS, AsyncGraphDatabase
    from neo4j.exceptions import DriverError, Neo4jError

    try:
        async with (
            timeout(4),
            AsyncGraphDatabase.driver(
                f"bolt://127.0.0.1:{port}", auth=("neo4j", password),
                connection_timeout=2, connection_acquisition_timeout=3,
            ) as driver,
            driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session,
        ):
            result = await session.run("RETURN 1 AS ready")
            record = await result.single(strict=True)
            return {"ready": record["ready"] == 1}
    except (DriverError, Neo4jError, OSError) as error:
        return {"ready": False, "error": type(error).__name__}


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


def graph_ready(snapshot):
    graph = snapshot.get("neo4j") if isinstance(snapshot, dict) else None
    return isinstance(graph, dict) and graph.get("ready") is True and "error" not in graph


async def record_storage(worker, target, phase, *, populated=False, policy=STORAGE_AUDIT):
    """在继续原生调用之前记录并核验存储收件。"""
    storage = target.setdefault("storage_audit", {})
    try:
        storage[phase] = (await worker.get("/benchmark-storage", timeout=10)).raise_for_status().json()
    except (httpx.HTTPError, ValueError) as error:
        storage[phase] = {"error": type(error).__name__}
    if not ready(storage[phase], populated=populated):
        raise QdrantNotReady(phase)
    if policy == GRAPH_STORAGE_AUDIT and not graph_ready(storage[phase]):
        raise Neo4jNotReady(phase)


def storage_verified(policy, formation, recall):
    """用归档收件重算资格，旧版回执沿用其原有审计口径。"""
    if policy is None:
        return True
    if policy not in STORAGE_AUDITS:
        return False
    phases = (
        (formation.get("storage_audit", {}).get("before_formation"), False),
        (formation.get("storage_audit", {}).get("after_formation"), True),
        (recall.get("storage_audit", {}).get("after_recall"), True),
    )
    if policy == GRAPH_STORAGE_AUDIT:
        phases += ((recall.get("storage_audit", {}).get("before_recall"), True),)
    return all(ready(snapshot, populated=populated)
               and (policy == STORAGE_AUDIT or graph_ready(snapshot))
               for snapshot, populated in phases)
