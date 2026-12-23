"""以已归档的候选、正文和格式费用复算证据组装。"""

from datetime import datetime
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from time import perf_counter

from best_memory import BestMemory, EngineConfig, MemoryRef, ReadScope, SourceConnection, SourceRef, SpaceRef
from best_memory.models import Candidate, TextSpan, utcnow
from best_memory.ports import PassageFilter
from best_memory.recall_session import RecallSession
from best_memory.runtime import PluginBinding


async def compose(question_file, saved, query, space, protocol, build_composers, overhead, *,
                  bindings=(), store_name="store", limits=None, delivery_filters=None, composition_filters=None):
    """两臂只共享冻结输入，各自从受限范围复核原文、版本和总预算。"""
    scope = ReadScope(space.tenant_id, space.space_id, {space})
    limits = limits or {}
    delivery_filters = delivery_filters or {}
    composition_filters = composition_filters or {}
    archive = saved["recall"]
    if archive.get("archive_state") == "retention_blocked":
        raise ValueError("The recall candidate trace is unavailable under the source retention policy")
    stamp = archive.get("composition_at")
    at = datetime.fromisoformat(stamp) if stamp else utcnow()
    ranking = []
    for row in archive["composition_candidates"]:
        fields = dict(row["ref"])
        if SpaceRef(**fields.pop("space")) != space:
            raise ValueError("Archived candidate is outside the evaluated history")
        cls = SourceRef if "source_id" in fields else MemoryRef
        ranking.append(Candidate(cls(space, **fields), row["score"], "frozen",
                                 tuple(TextSpan(**span) for span in row["spans"])))

    source = question_file.parent.parent
    with TemporaryDirectory() as temp:
        snapshot = Path(temp) / "history"
        # SDK 打开数据库会初始化连接与日志，始终在副本上运行。
        copytree(source, snapshot, ignore=lambda _, names: set(names) & {"vectors.sqlite3", "questions"})
        config = EngineConfig(bindings=(
            PluginBinding(store_name, "sqlite.store", {"path": str(snapshot / "memory.sqlite3")}),
            PluginBinding("replay_files", "local.files", {"path": str(snapshot / "bodies")}),
            PluginBinding("replay_inline", "inline.source"),
            *bindings,
        ), storage=store_name, files="replay_files", connections=(SourceConnection("inline", "inline"),),
            providers=("replay_inline",))
        allowed_refs = frozenset(row.ref for row in ranking)
        expected = [(hit.ref, hit.spans, row["layer"])
                    for hit, row in zip(ranking, archive["composition_candidates"], strict=True)]
        async with BestMemory(config, environ={}) as app:
            result = {}
            for name, composer in build_composers(app).items():
                session = RecallSession(app.engine, scope, query, protocol["budget"],
                                        limits.get(name, protocol["limit"]), allowed_refs, at, False, overhead=overhead)
                visible = await session.eligible(await session.resolve(ranking))
                projected = session.project(visible, session.matches(visible))
                if [(item.ref, item.spans, item.layer) for item in projected] != expected:
                    raise ValueError("Archived candidate versions, spans or layers differ from the snapshot")
                start = perf_counter()
                if names := composition_filters.get(name):
                    policies = tuple(app.runtime.get(binding, PassageFilter) for binding in names)
                    if any(policy.uses_model for policy in policies):
                        raise ValueError("Frozen composition replay requires local passage filters")
                    projected = await session.refine_for_composition(projected, policies)
                picked = await composer.compose(session.composition_request(projected), projected)
                if filters := delivery_filters.get(name):
                    picked = await session.refine_delivery(picked, filters)
                ms = (perf_counter() - start) * 1000
                result[name] = await session.finalize(picked), ms
    return result
