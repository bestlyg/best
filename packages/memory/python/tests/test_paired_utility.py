"""成对学习与真实召回的授权、预算和反馈边界。"""

import json
import unittest
from dataclasses import asdict, replace

from best_memory import AccessContext, BestMemory, MemoryRef, RecallTrace, Source, SourceRef, SpaceRef
from best_memory.plugins.experience.feedback import ExecutionFeedback
from best_memory.plugins.facts.contracts import MemoryAtom
from best_memory.plugins.retrieval.paired_utility import ExecutionPair, PairedUtility


class PairedUtilityTests(unittest.IsolatedAsyncioTestCase):
    """用有独立观察的成对执行验证学习及部署。"""

    async def asyncSetUp(self):
        self.space = SpaceRef("tenant", "project")
        self.access = AccessContext("tenant", "u", {self.space}, {self.space})
        rows = self.sources(("atlas pin", "atlas pin", "coast seal", "ok", "failed"))
        app = await self.enterAsyncContext(BestMemory.advanced())
        self.engine = app.engine
        inputs = await self.engine.observe(self.access, self.space, rows[:3], processors=())
        results = await self.engine.observe(self.access, self.space, rows[3:], processors=())
        a, b, c = await self.engine.read_evidence_batch(self.access, [row.ref for row in rows[:3]])
        self.late_offset = results[-1].seq
        self.pair = ExecutionPair(
            "atlas coast", (a, b), (a, c),
            ExecutionFeedback("one", False, (rows[4].ref,), environment_id="line"),
            ExecutionFeedback("two", True, (rows[3].ref,), environment_id="line"),
            input_offsets={self.space: inputs[-1].seq},
        )

    def sources(self, bodies):
        return [Source(SourceRef(self.space, "inline", str(i), "1"), {}, "tool", None, body)
                for i, body in enumerate(bodies)]

    async def test_frozen_choice_transfers_without_leaking_rejected_decisions(self):
        model = await PairedUtility.fit(self.engine, self.access, [self.pair])
        frozen = PairedUtility(**json.loads(json.dumps(asdict(model))))
        rows = self.sources(("north clip", "north clip", "south hook", "south dial"))
        async with BestMemory.advanced(paired_utility=frozen) as app:
            await app.engine.observe(self.access, self.space, rows, processors=())
            trace = RecallTrace(composition=True)
            hits = await app.engine.recall(self.access, "north south", 20, limit=2, trace=trace)
            self.assertEqual([hit.text for hit in hits], ["north clip", "south hook"])
            self.assertIn(("paired_utility.alternative", 1), trace.stages)
            self.assertEqual([d.rank for d in trace.composition if d.reason == "selected"], [1, 3])
            self.assertEqual(sum(bool(d.delivered) for d in trace.composition), 2)
            small = await app.engine.recall(self.access, "north south", 20, limit=2, overhead=lambda *_: 1)
            self.assertEqual(len(small), 1)
            trace = RecallTrace()
            more = replace(self.access, read_spaces={self.space, SpaceRef("tenant", "other")})
            original = await app.engine.recall(more, "north south", 20, limit=2, trace=trace)
            self.assertEqual([hit.text for hit in original], ["north clip", "north clip"])
            self.assertIn(("paired_utility.baseline", 1), trace.stages)

    async def test_paired_contrast_uses_outcomes_and_preserves_ties(self):
        pair = self.pair
        reverse = replace(pair, baseline_result=pair.alternative_result, alternative_result=pair.baseline_result)
        tie = replace(pair, alternative_result=replace(pair.alternative_result, succeeded=False))
        gains = []
        for sample in (pair, reverse, tie):
            model = await PairedUtility.fit(self.engine, self.access, [sample])
            gains.append(model.gain(pair.query, pair.baseline, pair.alternative))
        self.assertGreater(gains[0], 0)
        self.assertEqual(gains, [gains[0], -gains[0], 0])

    async def test_rejects_unmatched_duplicate_or_withdrawn_trials(self):
        pair = self.pair
        other = replace(pair.alternative_result, environment_id="another-line")
        forged = replace(pair.baseline[0], text="different evidence")
        for batch in ([pair, pair], [replace(pair, alternative_result=other)],
                      [replace(pair, baseline=(forged,))]):
            with self.assertRaises(ValueError):
                await PairedUtility.fit(self.engine, self.access, batch)
        late_offset = replace(pair, input_offsets={self.space: self.late_offset})
        with self.assertRaisesRegex(ValueError, "observations were not committed after"):
            await PairedUtility.fit(self.engine, self.access, [late_offset])
        late = MemoryAtom(MemoryRef(self.space, "late", 1), "part", "identifier", "discovered later",
                          pair.baseline[0].sources)
        await self.engine.publish(self.access, late.revision("later-extraction"))
        derived = await self.engine.read_evidence(self.access, late.ref)
        with self.assertRaisesRegex(ValueError, "evidence was not committed at"):
            await PairedUtility.fit(self.engine, self.access, [replace(pair, alternative=(derived,))])
        ref = pair.alternative_result.observations[0]
        withdrawn = Source(replace(ref, source_version="2"), {}, "tool", None, None, withdrawn=True)
        await self.engine.observe(self.access, self.space, [withdrawn], processors=())
        with self.assertRaises(PermissionError):
            await PairedUtility.fit(self.engine, self.access, [pair])
