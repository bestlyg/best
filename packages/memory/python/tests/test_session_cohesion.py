"""验证 session_cohesion.compose 的同会话聚合、空间隔离、撤回、权限收窄与 HTTP 一致性。"""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime
from importlib.util import find_spec
import json
import os
from pathlib import Path
import secrets
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from best_memory import (
    AccessContext,
    BestMemory,
    EngineConfig,
    Source,
    SourceConnection,
    SourceRef,
    SpaceRef,
)
from best_memory.models import Evidence, TextSpan
from best_memory.plugins.retrieval.composition import BudgetComposer, CompositionConfig
from best_memory.plugins.retrieval.session import (
    SessionCohesionComposer,
    SessionCohesionConfig,
    SessionComposer,
    SessionConfig,
)
from best_memory.recall_session import RecallRequest
from best_memory.runtime import PluginBinding


def _config(root: Path | None = None, *, max_sessions: int = 2, max_followups: int = 2,
            max_session_chars: int = 240) -> EngineConfig:
    store = (PluginBinding("store", "sqlite.store", {"path": str(root / "memory.sqlite3")})
             if root is not None else PluginBinding("store", "memory.store"))
    bindings = [
        store,
        PluginBinding("source", "inline.source"),
        PluginBinding("search", "sqlite.fts", dependencies={"store": "store"}),
        PluginBinding("ranker", "budget.rank"),
        PluginBinding("budget", "budget.compose"),
        PluginBinding("cohesion", "session_cohesion.compose", {
            "max_sessions": max_sessions,
            "max_followups": max_followups,
            "max_session_chars": max_session_chars,
        }, {"store": "store", "delegate": "budget"}),
        PluginBinding("recall", "recall.pipeline", dependencies={
            "retrievers": ["search"], "ranker": "ranker", "composer": "cohesion",
        }),
    ]
    if root is not None:
        bindings.append(PluginBinding("files", "local.files", {"path": str(root / "bodies")}))
    return EngineConfig(
        bindings=tuple(bindings),
        storage="store",
        files="files" if root is not None else None,
        connections=(SourceConnection("inline", "inline"),),
        providers=("source",),
        recall="recall",
    )


def _ev(ref: SourceRef, text: str, score: float, *, group: tuple = ()) -> Evidence:
    return Evidence(ref, text, "", "", "u", datetime(2025, 1, 1, tzinfo=UTC), score,
                    sources=(ref,), delivery_group=group)


@asynccontextmanager
async def _loopback(app):
    import uvicorn

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        address = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        task = asyncio.create_task(server.serve(sockets=[listener]))
        try:
            async with asyncio.timeout(10):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("HTTP test server exited during startup")
                    await asyncio.sleep(0.01)
            yield address
        finally:
            server.should_exit = True
            await task


async def _post(address: str, route: str, body: dict, *, token: str):
    data = json.dumps(body).encode()
    req = Request(address + route, data=data, method="POST",
                  headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})

    def send():
        try:
            res = urlopen(req, timeout=8)
        except HTTPError as error:
            res = error
        with res:
            return res.status, json.load(res)

    return await asyncio.to_thread(send)


class SessionCohesionTests(unittest.IsolatedAsyncioTestCase):
    def test_config_rejects_nonpositive_limits(self):
        for kwargs in (
            {"max_sessions": 0},
            {"max_followups": 0},
            {"max_session_chars": 0},
            {"max_sessions": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                SessionCohesionConfig(**kwargs)

    async def test_promotes_top_session_followups_before_lower_sessions_fill_budget(self):
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        async with BestMemory(_config(max_sessions=1, max_followups=2, max_session_chars=240), environ={}) as app:
            sources = [
                Source(SourceRef(space, "inline", "ep1:0", "1"), {"session": "ep1", "ordinal": 0}, "user", None,
                       "Task find mug in kitchen " + "x" * 40),
                Source(SourceRef(space, "inline", "ep2:0", "1"), {"session": "ep2", "ordinal": 0}, "user", None,
                       "Task find lamp in bedroom " + "y" * 40),
                Source(SourceRef(space, "inline", "ep3:0", "1"), {"session": "ep3", "ordinal": 0}, "user", None,
                       "Task find book in study " + "z" * 40),
                Source(SourceRef(space, "inline", "ep1:1", "1"), {"session": "ep1", "ordinal": 1}, "tool", None,
                       "Picked up mug from desk"),
                Source(SourceRef(space, "inline", "ep1:2", "1"), {"session": "ep1", "ordinal": 2}, "tool", None,
                       "Placed mug on counter"),
            ]
            await app.engine.observe(access, space, sources)
            ranked = [
                _ev(sources[0].ref, sources[0].text or "", 1.0),
                _ev(sources[1].ref, sources[1].text or "", 0.9),
                _ev(sources[2].ref, sources[2].text or "", 0.8),
                _ev(sources[3].ref, sources[3].text or "", 0.3),
                _ev(sources[4].ref, sources[4].text or "", 0.2),
            ]
            composer = SessionCohesionComposer(
                app.engine.store, BudgetComposer(CompositionConfig()),
                config=SessionCohesionConfig(max_sessions=1, max_followups=2, max_session_chars=240),
            )
            request = RecallRequest(access, "find mug", 140, 10, None, datetime.now(UTC), False, ())
            selected = await composer.compose(request, ranked)
            self.assertEqual([item.ref for item in selected], [sources[0].ref, sources[3].ref, sources[4].ref])

    async def test_preserves_space_boundary_delivery_group_withdrawal_and_narrowing(self):
        s_a = SpaceRef("t", "alpha")
        s_b = SpaceRef("t", "beta")
        spaces = frozenset({s_a, s_b})
        access = AccessContext("t", "u", spaces, spaces)
        async with BestMemory(_config(max_sessions=1, max_followups=3, max_session_chars=400), environ={}) as app:
            a0 = Source(SourceRef(s_a, "inline", "a:0", "1"), {"session": "shared", "ordinal": 0}, "u", None, "alpha start")
            a1 = Source(SourceRef(s_a, "inline", "a:1", "1"), {"session": "shared", "ordinal": 1}, "u", None, "alpha followup")
            a2 = Source(SourceRef(s_a, "inline", "a:2", "1"), {"session": "shared", "ordinal": 2}, "u", None, "alpha second")
            b0 = Source(SourceRef(s_b, "inline", "b:0", "1"), {"session": "shared", "ordinal": 0}, "u", None, "beta start")
            b1 = Source(SourceRef(s_b, "inline", "b:1", "1"), {"session": "shared", "ordinal": 1}, "u", None, "beta followup")
            await app.engine.observe(access, s_a, [a0, a1, a2])
            await app.engine.observe(access, s_b, [b0, b1])
            composer = SessionCohesionComposer(
                app.engine.store, BudgetComposer(CompositionConfig()),
                config=SessionCohesionConfig(max_sessions=1, max_followups=3, max_session_chars=400),
            )
            ranked = [
                _ev(a0.ref, a0.text or "", 1.0),
                _ev(b0.ref, b0.text or "", 0.9),
                _ev(b1.ref, b1.text or "", 0.4),
                _ev(a1.ref, a1.text or "", 0.3),
                _ev(a2.ref, a2.text or "", 0.2),
            ]
            now = datetime.now(UTC)
            # 1) 空间隔离：alpha 的 "shared" 会话只聚合 alpha 的后续，不混入 beta 的 "shared"
            selected = await composer.compose(RecallRequest(access, "q", 400, 10, None, now, False, ()), ranked)
            self.assertEqual([item.ref for item in selected], [a0.ref, a1.ref, a2.ref, b0.ref, b1.ref])

            # 2) 权限收窄：allowed_refs 不含 a1 时，a1 既不被聚合也不进入交付
            allowed = frozenset({a0.ref, a2.ref, b0.ref, b1.ref})
            narrow = RecallRequest(access, "q", 400, 10, allowed, now, False, ())
            selected_narrow = await composer.compose(narrow, [item for item in ranked if item.ref in allowed])
            self.assertEqual([item.ref for item in selected_narrow], [a0.ref, a2.ref, b0.ref, b1.ref])

            # 3) 撤回：整条 recall 流程下撤回 a1 后，重新召回不再交付或聚合已撤回版本
            await app.engine.observe(
                access, s_a, [replace(a1, ref=replace(a1.ref, source_version="2"), text=None, withdrawn=True)],
            )
            recalled = await app.engine.recall(access, "alpha", budget=400, limit=10)
            self.assertNotIn(a1.ref, [item.ref for item in recalled])

            # 4) 原子交付组不被拆开，也不被拉出原位置
            c0 = Source(SourceRef(s_b, "inline", "c:0", "1"), {"session": "other", "ordinal": 0}, "u", None, "gamma start")
            await app.engine.observe(access, s_b, [c0])
            pair = (b0.ref, b1.ref)
            grouped_ranked = [
                _ev(a0.ref, a0.text or "", 1.0),
                _ev(c0.ref, c0.text or "", 0.95),
                _ev(b0.ref, b0.text or "", 0.9, group=pair),
                _ev(b1.ref, b1.text or "", 0.9, group=pair),
                _ev(a2.ref, a2.text or "", 0.2),
            ]
            selected_grouped = await composer.compose(RecallRequest(access, "q", 400, 10, None, now, False, ()),
                                                      grouped_ranked)
            self.assertEqual([item.ref for item in selected_grouped], [a0.ref, a2.ref, c0.ref, b0.ref, b1.ref])

    @unittest.skipUnless(find_spec("fastapi") and find_spec("uvicorn"), "Requires the server extra")
    async def test_http_and_sdk_recall_parity(self):
        from best_memory_server import create_app
        from best_memory_server.contracts import ref_payload

        space = SpaceRef("local", "default")
        access = AccessContext("local", "token", frozenset({space}), frozenset({space}))
        token = secrets.token_hex(16)
        with TemporaryDirectory() as temp:
            cfg = _config(Path(temp), max_sessions=1, max_followups=2, max_session_chars=300)
            memory = BestMemory(cfg, environ={})
            with patch.dict(os.environ, {"BEST_MEMORY_SERVER_TOKEN": token}):
                async with _loopback(create_app(memory)) as address:
                    s1 = Source(SourceRef(space, "inline", "ep1:0", "1"), {"session": "ep1", "ordinal": 0}, "user",
                                None, "alpha mug quest " + "a" * 35)
                    s2 = Source(SourceRef(space, "inline", "ep2:0", "1"), {"session": "ep2", "ordinal": 0}, "user",
                                None, "alpha mug decoy " + "b" * 35)
                    s3 = Source(SourceRef(space, "inline", "ep1:1", "1"), {"session": "ep1", "ordinal": 1}, "tool",
                                None, "alpha mug found on shelf")
                    await memory.engine.observe(access, space, [s1, s2, s3])
                    sdk = await memory.engine.recall(access, "alpha mug", budget=110, limit=10)
                    status, reply = await _post(
                        address, "/v1/recall", {"query": "alpha mug", "budget": 110, "limit": 10}, token=token,
                    )
                    self.assertEqual(status, 200)
                    self.assertEqual([item["text"] for item in reply["evidence"]], [item.text for item in sdk])
                    self.assertEqual([item["ref"] for item in reply["evidence"]],
                                     [ref_payload(item.ref) for item in sdk])
                    # 权限收窄后，HTTP 与 SDK 同步排除受限后续
                    allowed = frozenset({s1.ref, s2.ref})
                    sdk_narrow = await memory.engine.recall(access, "alpha mug", budget=110, limit=10,
                                                            allowed_refs=allowed)
                    status, reply_narrow = await _post(
                        address, "/v1/recall",
                        {"query": "alpha mug", "budget": 110, "limit": 10,
                         "allowed_refs": [ref_payload(s1.ref), ref_payload(s2.ref)]},
                        token=token,
                    )
                    self.assertEqual(status, 200)
                    self.assertEqual([item["ref"] for item in reply_narrow["evidence"]],
                                     [ref_payload(item.ref) for item in sdk_narrow])
                    self.assertNotIn(ref_payload(s3.ref), [item["ref"] for item in reply_narrow["evidence"]])

    def test_example_toml_merges_into_advanced_config(self):
        from dataclasses import asdict
        import tomllib
        from best_memory.config import merge_engine_config
        from best_memory.presets import advanced_config

        toml_path = Path(__file__).resolve().parents[2] / "examples/configs/advanced_session_cohesion.toml"
        merged = merge_engine_config(asdict(advanced_config(host_ranker=True)), tomllib.loads(toml_path.read_text()))
        bindings = {row["name"]: row["plugin_id"] for row in merged["bindings"]}
        self.assertEqual(bindings["session_cohesion"], "session_cohesion.compose")
        self.assertEqual(bindings["projected_session_cohesion"], "source_projection.compose")

    async def test_ranked_tool_evidence_is_invariant_to_ordinal_encoding(self):
        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        now = datetime(2025, 1, 1, tzinfo=UTC)
        refs = [SourceRef(space, "inline", name, "1") for name in ("a-start", "b-start", "a-result", "b-result")]
        roles = ("user", "user", "tool", "tool")
        texts = ("Inspect the first archive", "Inspect the second archive", "First archive available", "Second archive unavailable")
        ranked = [_ev(ref, text, 1.0 - index / 10) for index, (ref, text) in enumerate(zip(refs, texts, strict=True))]
        request = RecallRequest(access, "archive status", 500, 4, None, now, False, ())
        for ordinals in ((0, 0, 1, 1), (0, 2, 1, 3), (1, 1, 2, 2)):
            with self.subTest(ordinals=ordinals):
                async with BestMemory(_config(), environ={}) as memory:
                    await memory.engine.observe(access, space, [
                        Source(ref, {"session": session, "role": role, "ordinal": ordinal}, role, now, text)
                        for ref, session, role, ordinal, text in zip(
                            refs, ("a", "b", "a", "b"), roles, ordinals, texts, strict=True
                        )
                    ])
                    composer = SessionCohesionComposer(
                        memory.engine.store, BudgetComposer(), config=SessionCohesionConfig(require_tool_result=True),
                    )
                    self.assertEqual([item.ref for item in await composer.compose(request, ranked)],
                                     [refs[0], refs[2], refs[1], refs[3]])

    async def test_tool_evidence_gate_uses_only_authorized_and_current_sources(self):
        for invalid in (0, 1, "true"):
            with self.subTest(require_tool_result=invalid), self.assertRaises(ValueError):
                SessionCohesionConfig(require_tool_result=invalid)  # type: ignore[arg-type]

        space = SpaceRef("t", "s")
        access = AccessContext("t", "u", frozenset({space}), frozenset({space}))
        now = datetime(2025, 1, 1, tzinfo=UTC)
        async with BestMemory(_config(), environ={}) as memory:
            # 对话也可以从 0 开始编号，只有工具结果允许进入受门控的聚合。
            mid_a1 = Source(SourceRef(space, "inline", "chat_a:1", "1"), {"session": "chat_a", "ordinal": 0}, "user",
                            now, "A1 " + "x" * 30)
            mid_b2 = Source(SourceRef(space, "inline", "chat_b:2", "1"), {"session": "chat_b", "ordinal": 0}, "user",
                            now, "B2 " + "y" * 30)
            mid_a2 = Source(SourceRef(space, "inline", "chat_a:2", "1"), {"session": "chat_a", "ordinal": 1}, "assistant",
                            now, "A2 " + "z" * 30)
            # 工具结果可以出现在任意有效编号。
            op_a0 = Source(SourceRef(space, "inline", "ep_a:0", "1"), {"session": "ep_a", "ordinal": 0}, "user",
                           now, "EP_A0 " + "a" * 30)
            op_b0 = Source(SourceRef(space, "inline", "ep_b:0", "1"), {"session": "ep_b", "ordinal": 0}, "user",
                           now, "EP_B0 " + "b" * 30)
            op_a1 = Source(SourceRef(space, "inline", "ep_a:1", "1"), {"session": "ep_a", "ordinal": 1, "role": "tool"}, "tool",
                           now, "EP_A1 " + "c" * 30)
            await memory.engine.observe(access, space, [mid_a1, mid_b2, mid_a2, op_a0, op_b0, op_a1])
            gated = SessionCohesionComposer(
                memory.engine.store,
                BudgetComposer(CompositionConfig()),
                config=SessionCohesionConfig(max_sessions=1, max_followups=2, max_session_chars=300,
                                             require_tool_result=True),
            )
            req = RecallRequest(access, "q", 500, 10, None, now, False, ())
            chat_out = await gated.compose(req, [
                _ev(mid_a1.ref, mid_a1.text or "", 1.0),
                _ev(mid_b2.ref, mid_b2.text or "", 0.9),
                _ev(mid_a2.ref, mid_a2.text or "", 0.2),
            ])
            self.assertEqual([item.ref for item in chat_out], [mid_a1.ref, mid_b2.ref, mid_a2.ref])
            ep_out = await gated.compose(req, [
                _ev(op_a0.ref, op_a0.text or "", 1.0),
                _ev(op_b0.ref, op_b0.text or "", 0.9),
                _ev(op_a1.ref, op_a1.text or "", 0.2),
            ])
            self.assertEqual([item.ref for item in ep_out], [op_a0.ref, op_a1.ref, op_b0.ref])

            # 相同排名包含过期或受限候选时，读取 locator 的权限仍决定聚合资格。
            calls: list[str] = []
            class _TaggedComposer(BudgetComposer):
                def __init__(self, tag: str) -> None:
                    super().__init__(CompositionConfig())
                    self.tag = tag
                async def compose(self, request, ranked):
                    calls.append(self.tag)
                    return await super().compose(request, ranked)

            split_gated = SessionCohesionComposer(
                memory.engine.store,
                _TaggedComposer("cohesive"),
                config=SessionCohesionConfig(max_sessions=1, max_followups=2, max_session_chars=300,
                                             require_tool_result=True),
                passthrough=_TaggedComposer("dialogue"),
            )
            await split_gated.compose(req, [
                _ev(mid_a1.ref, mid_a1.text or "", 1.0),
                _ev(mid_b2.ref, mid_b2.text or "", 0.9),
                _ev(mid_a2.ref, mid_a2.text or "", 0.2),
            ])
            tool_ranked = [
                _ev(op_a0.ref, op_a0.text or "", 1.0),
                _ev(op_b0.ref, op_b0.text or "", 0.9),
                _ev(op_a1.ref, op_a1.text or "", 0.2),
            ]
            await split_gated.compose(req, tool_ranked)
            narrow = replace(req, allowed_refs=frozenset({op_a0.ref, op_b0.ref}))
            await split_gated.compose(narrow, tool_ranked)
            narrowed = await memory.engine.recall(access, "EP", budget=500, limit=10,
                                                  allowed_refs=narrow.allowed_refs)
            self.assertNotIn(op_a1.ref, [item.ref for item in narrowed])

            await memory.engine.observe(access, space, [
                replace(op_a1, ref=replace(op_a1.ref, source_version="2"), text=None, withdrawn=True),
            ])
            available = await memory.engine.read_evidence_batch(access, [item.ref for item in tool_ranked])
            self.assertEqual({item.ref for item in available}, {op_a0.ref, op_b0.ref})
            await split_gated.compose(req, available)
            self.assertEqual(calls, ["dialogue", "cohesive", "dialogue", "dialogue"])

            # 叠加 projected_sources_only 外层后：
            # 1) 截断摘录（带 spans）按原序号恢复时间先后（避免冲突更新倒序）；
            # 2) 完整原话（无 spans）保持 group_adjacent 成对顺序不变。
            s_a0 = Source(SourceRef(space, "inline", "doc:0", "1"), {"session": "doc", "ordinal": 0}, "u", now, "old fact")
            s_a5 = Source(SourceRef(space, "inline", "doc:5", "1"), {"session": "doc", "ordinal": 5}, "u", now, "new fact")
            await memory.engine.observe(access, space, [s_a0, s_a5])
            stacked = SessionComposer(
                memory.engine.store,
                SessionComposer(
                    memory.engine.store,
                    BudgetComposer(CompositionConfig()),
                    config=SessionConfig(group_adjacent=True),
                ),
                config=SessionConfig(projected_sources_only=True),
            )
            excerpts_out = await stacked.compose(req, [
                replace(_ev(s_a5.ref, "new fact", 1.0), spans=(TextSpan(0, 8),)),
                replace(_ev(s_a0.ref, "old fact", 0.9), spans=(TextSpan(0, 8),)),
            ])
            self.assertEqual([item.ref for item in excerpts_out], [s_a0.ref, s_a5.ref])
            full_out = await stacked.compose(req, [
                _ev(mid_a1.ref, mid_a1.text or "", 1.0),
                _ev(mid_b2.ref, mid_b2.text or "", 0.9),
                _ev(mid_a2.ref, mid_a2.text or "", 0.2),
            ])
            self.assertEqual([item.ref for item in full_out], [mid_a1.ref, mid_a2.ref, mid_b2.ref])

if __name__ == "__main__":
    unittest.main()
