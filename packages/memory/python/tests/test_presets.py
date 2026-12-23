"""验证预设隔离、任务选路与视图交付边界。"""

import asyncio
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from best_memory import (
    AccessContext,
    BestMemory,
    MemoryRecord,
    MemoryRef,
    Preset,
    Revision,
    Source,
    SourceRef,
    SpaceRef,
    builtin_registry,
)
from best_memory.plugins.injection import ContextRequest
from best_memory.plugins.views.contracts import DirectoryRef, Mount, ViewPlan
from best_memory.plugins.views.index import SummaryIndexConfig, SummaryIndexRenderer
from best_memory.plugins.views.planning import StaticViewStrategy
from best_memory.plugins.views.service import open_view
from best_memory.plugins.views.sql_directory import SQLDirectoryProvider
from best_memory.ports import EmbeddingModel, Model, RecallStrategy
from best_memory.runtime import EmptyConfig, ProcessingSchedule


HOST = Preset("host-model", "1.0.0", "advanced@1.0.0", target_model="test-model")


class PresetTests(unittest.IsolatedAsyncioTestCase):
    """用真实的插件运行时检查覆盖及授权，不向线上模型发请求。"""

    async def test_inherited_preset_keeps_explicit_overrides_isolated(self):
        registry = builtin_registry()
        plan = StaticViewStrategy(ViewPlan(()))
        child = Preset("company", "1", "host-model@1.0.0", {"bindings": {"chunker": {"options": {"overlap": 50}}}})
        model, encoder = AsyncMock(spec=Model), AsyncMock(spec=EmbeddingModel)
        env = {"BEST_MEMORY_CONFIG": json.dumps({"preset": "company", "bindings": {
            "chunker": {"options": {"max_chars": 300, "overlap": 20}}}})}
        with TemporaryDirectory() as directory:
            file = Path(directory) / "test.toml"
            file.write_text('preset = "default"\n[bindings.chunker.options]\nmax_chars = 200\n')
            config = {"bindings": {"chunker": {"options": {"overlap": 10}}, "audit": {"plugin_id": "test.local"}},
                      "connections": {"inline": {"config": {"private": "hidden option"}}}}
            async with BestMemory(
                config, registry, presets=[HOST, child], config_file=file, environ=env, model=model, embedding=encoder,
                views={"workspace": plan}, plugins=[lambda r: r.add("test.local", "audit", EmptyConfig, lambda _: 42)],
            ) as app:
                self.assertEqual(app.runtime.get("audit", int), 42)
                self.assertEqual(next(b.options for b in app.config.bindings if b.name == "chunker"),
                                 {"max_chars": 300, "overlap": 10})
                self.assertEqual(app.describe()["extends"][-1], "host-model@1.0.0")
                self.assertNotIn("hidden option", json.dumps(app.describe()))
                self.assertEqual(await (await app.open_view("workspace", AccessContext("t", "u", set()), None)).list(), ())
            self.assertNotIn("host.model", registry.plugins)
            self.assertNotIn("test.local", registry.plugins)
            pinned = BestMemory(presets=[HOST], preset="host-model", environ=env, model=model, embedding=encoder)
            self.assertEqual(pinned.describe()["preset"], "host-model")
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            BestMemory(preset="bad", presets=[Preset("bad", "1", "bad")])
        with self.assertRaisesRegex(ValueError, "version"):
            BestMemory(presets=[HOST], preset="host-model@999")
        with self.assertRaisesRegex(TypeError, "host.embedding"):
            BestMemory(presets=[HOST], preset="host-model", environ={})

    async def test_named_preset_schedule_requires_distinct_authorized_consumers(self):
        space = SpaceRef("t", "notes")
        grant = AccessContext("t", "u", {space}, {space})
        schedule = ProcessingSchedule(space, "episodes", 3600, "on_change")
        hosts = {"model": AsyncMock(spec=Model), "embedding": AsyncMock(spec=EmbeddingModel), "environ": {}}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            BestMemory(presets=[HOST], preset="host-model", schedules=[schedule, schedule], **hosts)
        authorize = AsyncMock(return_value=grant)
        async with BestMemory(presets=[HOST], preset="host-model", schedules=[schedule], authorize=authorize, **hosts) as app:
            scheduler = app.scheduler
            await asyncio.sleep(0)
            authorize.assert_awaited_with(space)
            self.assertEqual(app.describe()["scheduled_processors"], ["episodes"])
        self.assertTrue(all(task.done() for task in scheduler.tasks))

    async def test_view_task_filters_by_layer_before_ranking_and_write_never_fans_out(self):
        a, b = SpaceRef("tenant", "private"), SpaceRef("tenant", "shared")
        access = AccessContext("tenant", "reader", {a, b}, {a, b})
        policy = AsyncMock(spec=RecallStrategy)
        policy.consumer_ids = ()
        policy.recall.return_value = ()
        plan = StaticViewStrategy(ViewPlan((
            Mount("/personal", (DirectoryRef("sql-memory", a, "fact"),), tasks=("review",), recall=policy),
            Mount("/all", tuple(DirectoryRef("sql-memory", x) for x in (a, b)), write_space=a),
        )))
        request = ContextRequest("id", "topic", task="review")
        async with BestMemory(views={"workspace": plan}, environ={}) as app:
            view = await app.open_view("workspace", access, request)
            note = Source(SourceRef(a, "inline", "note", "1"), {}, "user", None, "topic")
            outsider = Source(SourceRef(b, "inline", "note", "1"), {}, "user", None, "shared")
            with self.assertRaises(PermissionError):
                await view.observe("/all", [note, outsider])
            self.assertIsNone(await app.engine.store.current(note.ref))
            await view.observe("/all", [note])
            self.assertIsNone(await app.engine.store.current(outsider.ref))
            for layer in ("fact", "episode"):
                record = MemoryRecord(MemoryRef(a, layer, 1), layer, "Topic", "user", "topic", None, "topic",
                                      sources=(note.ref,))
                await app.engine.publish(access, Revision(record, 0, layer))
            with patch.object(SQLDirectoryProvider, "list_entries", side_effect=AssertionError("walked the tree")):
                self.assertEqual(await view.search("topic", 100), ())
                self.assertEqual(policy.recall.await_args.args[0].request.allowed_refs, {MemoryRef(a, "fact", 1)})
                self.assertEqual(len(await view.references("/all")), 2)
            limited = await app.open_view("workspace", access, request, allowed_refs=frozenset({note.ref}))
            self.assertFalse(await limited.references("/all"))
            with self.assertRaises(PermissionError):
                await limited.observe("/all", [note])
            readonly = await app.open_view("workspace", access.narrow((a,)), request)
            with self.assertRaises(PermissionError):
                readonly.write_target("/all")
            with self.assertRaises(PermissionError):
                view.write_target("/all/fact")

    async def test_summary_index_uses_only_eligible_titles_and_rechecks_after_render(self):
        space = SpaceRef("t", "notes")
        access = AccessContext("t", "u", {space}, {space})
        strategy = StaticViewStrategy(ViewPlan((Mount("/", (DirectoryRef("sql-memory", space, "fact"),)),)))
        for indexable in (True, False):
            model = AsyncMock(spec=Model)
            config = {"connections": {"inline": {"policy": {"index_content": indexable}}}}
            async with BestMemory(config, environ={}) as app:
                view = await open_view(app.engine, access, None, strategy, [SQLDirectoryProvider(app.engine.store)],
                                       renderer=SummaryIndexRenderer(SummaryIndexConfig(), model))
                note = Source(SourceRef(space, "inline", "x", "1"), {}, "user", None, "private body")
                await app.engine.observe(access, space, [note])
                record = MemoryRecord(MemoryRef(space, "key", 1), "fact", "Title", "user", "topic", None,
                                      "private body", sources=(note.ref,))
                await app.engine.publish(access, Revision(record, 0, "fact"))
                model.complete.return_value = "Overview"
                page = await view.read("/index.md")
                self.assertEqual("Overview" in page, indexable)
                if not indexable:
                    model.complete.assert_not_awaited()
                    continue
                self.assertEqual(json.loads(model.complete.await_args.args[1]), ["Title"])

                async def revoke(*_):
                    await app.engine.observe(access, space, [Source(SourceRef(space, "inline", "x", "2"),
                                                                   {}, "user", None, None, True)])
                    return "Stale"

                model.complete.side_effect = revoke
                with self.assertRaises(PermissionError):
                    await view.read("/index.md")
