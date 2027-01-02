"""开发筛选的行为契约。用最小的内存回执验证，不接触模型服务或保留题目。"""

from argparse import Namespace
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import evaluation_tiers as tiers


class FormalReasoningAuxiliaryTests(unittest.TestCase):
    def test_shared_manifest_and_native_control_are_bound_to_sdk_receipts(self):
        from dataclasses import asdict
        from hashlib import sha256

        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from official_memoryarena_math import SDK_ARM, verify_reasoning_auxiliary
        from product_baseline import fingerprint

        verify_reasoning_auxiliary({"protocol": {}})
        spec = AuxiliaryModels.load(DEFAULT_PATH)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            raw = json.dumps({"configuration": asdict(spec)}).encode()
            (root / "auxiliary-manifest.json").write_bytes(raw)
            manifest_sha = sha256(raw).hexdigest()
            protocol = {"raw_logs": directory, "embedding": manifest_sha, "auxiliary_manifest": manifest_sha,
                        "evaluation": {"config": {"host_embedding_sha256": manifest_sha}}}
            document = {"protocol": protocol, "rows": [{"jointly_valid": True, "sessions": 2}]}
            records = [{"role": "embedding", "requested_model": spec.embedding_model,
                        "response_model": spec.embedding_response_model, "rows": 1}]
            trace = {"protocol_sha256": fingerprint(protocol), "auxiliary_audit": {SDK_ARM: records}}

            def write_trace():
                raw_trace = json.dumps(trace).encode()
                (root / "sdk-deliveries.json").write_bytes(raw_trace)
                document["sdk_delivery_sha256"] = sha256(raw_trace).hexdigest()

            write_trace()
            verify_reasoning_auxiliary(document)
            trace["auxiliary_audit"][SDK_ARM] = []
            write_trace()
            with self.assertRaisesRegex(ValueError, "lacks verified embedding"):
                verify_reasoning_auxiliary(document)
            trace["auxiliary_audit"]["long_context"] = records
            write_trace()
            with self.assertRaisesRegex(ValueError, "frozen SDK arms"):
                verify_reasoning_auxiliary(document)
            trace["auxiliary_audit"] = {SDK_ARM: records}
            write_trace()
            (root / "sdk-deliveries.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "delivery trace differs"):
                verify_reasoning_auxiliary(document)
            (root / "auxiliary-manifest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "configuration differs"):
                verify_reasoning_auxiliary(document)


class FormalReasoningResumeTests(unittest.TestCase):
    def test_cached_arm_reuses_verified_logs_without_opening_memory_service(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from official_memoryarena_math import SDK_ARM, digest, run_paper_arm

        with TemporaryDirectory() as directory:
            attempt = Path(directory) / "paper" / SDK_ARM / "attempt-previous"
            attempt.mkdir(parents=True)
            result = attempt / "result.jsonl"
            saved = {"query_id": 0, "response": "cached response", "is_correct": True}
            result.write_text(json.dumps(saved) + "\n")
            action_file = attempt / "actions.json"
            action_file.write_text('{"actions": []}')
            attempts = [{"directory": str(attempt), "status": "valid", "sha256": digest(result),
                         "actions_sha256": digest(action_file)}]
            runner = SimpleNamespace(_get_paper_result_file=lambda cfg, _: Path(cfg["output"]["json_output_dir"])
                                     / "result.jsonl")
            cfg = {"output": {"json_output_dir": directory}, "memory": {"memory_system_name": SDK_ARM}}
            start = Mock(side_effect=RuntimeError("auxiliary catalog unavailable"))
            checkpoint = Mock()
            self.assertEqual(run_paper_arm(runner, cfg, "paper", [None], attempts, checkpoint, start_memory=start),
                             [saved])
            start.assert_not_called()
            checkpoint.assert_called_once()
            action_file.write_text('{}')
            with self.assertRaisesRegex(ValueError, "checkpoint fingerprint differs"):
                run_paper_arm(runner, cfg, "paper", [None], attempts, checkpoint, start_memory=start)
            start.assert_not_called()

    def test_unscored_arm_opens_memory_service_before_creating_a_new_attempt(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        from official_memoryarena_math import SDK_ARM, run_paper_arm

        with TemporaryDirectory() as directory:
            runner = SimpleNamespace(MathAgent=SimpleNamespace(act=Mock()), EnvironmentClient=Mock(),
                                     _get_paper_result_file=lambda cfg, _: Path(cfg["output"]["json_output_dir"])
                                     / "result.jsonl")
            cfg = {"output": {"json_output_dir": directory}, "memory": {"memory_system_name": SDK_ARM}}
            checkpoint = Mock()
            attempts = []
            start = Mock(side_effect=RuntimeError("auxiliary catalog unavailable"))
            with self.assertRaisesRegex(RuntimeError, "auxiliary catalog unavailable"):
                run_paper_arm(runner, cfg, "paper", [None], attempts, checkpoint, start_memory=start)
            start.assert_called_once()
            checkpoint.assert_not_called()
            self.assertEqual(attempts, [])

            def run_task(request, tasks, key):
                self.assertEqual(request["memory"]["base_url"], "http://127.0.0.1:12345")
                result = Path(request["output"]["json_output_dir"]) / "result.jsonl"
                result.write_text('{"query_id": 0, "response": "new response", "is_correct": false}\n')

            runner.run_task_with_memory_and_env = run_task
            start = Mock(return_value="http://127.0.0.1:12345")
            self.assertEqual(run_paper_arm(runner, cfg, "paper", [None], attempts, checkpoint, start_memory=start),
                             [{"query_id": 0, "response": "new response", "is_correct": False}])
            start.assert_called_once()
            self.assertEqual(attempts[0]["status"], "valid")


class MABRecallExportTests(unittest.TestCase):
    def test_fixed_range_uses_the_native_query_from_the_matching_packet(self):
        from hashlib import sha256

        from freeze_mab_recall import freeze_recall_queries
        from official_memoryagentbench import SDK_RECALL_INPUT
        from product_baseline import fingerprint

        with TemporaryDirectory() as directory:
            receipt = Path(directory) / "public.json"
            query_hash = sha256(b"raw lookup").hexdigest()
            row = {"case": "history", "index": 3, "arms": {
                "configured": {"correct": True, "recall_query_sha256": query_hash},
            }}
            receipt.write_text(json.dumps({
                "protocol": {"split": "dev", "sdk_recall_input": SDK_RECALL_INPUT, "screening": {
                    "formal": False, "panel": "public", "units": [["history", 2], ["history", 3]],
                }},
                "rows": [row],
            }))
            history = receipt.parent / "tasks" / receipt.stem / ("history-" + fingerprint("history")[:20])
            path = history / "questions" / (fingerprint(3)[:20] + ".json")
            path.parent.mkdir(parents=True)
            packet = {"index": 3, "results": row, "recall": {"recall_query_sha256": query_hash},
                      "question": {"raw": "raw lookup", "text": "Answer raw lookup briefly", "reference": ["gold"]}}
            path.write_text(json.dumps(packet))
            result = freeze_recall_queries(receipt, start=1, count=1)
            self.assertEqual([sample["query"] for sample in result["samples"]], ["raw lookup"])
            self.assertNotIn("gold", json.dumps(result))
            packet["question"]["raw"] = packet["question"]["text"]
            path.write_text(json.dumps(packet))
            with self.assertRaisesRegex(ValueError, "does not match the SDK recall input"):
                freeze_recall_queries(receipt, start=1, count=1)
            packet["question"]["raw"] = "raw lookup"
            packet["results"] = {**row, "arms": {}}
            path.write_text(json.dumps(packet))
            with self.assertRaises(ValueError):
                freeze_recall_queries(receipt, start=1, count=1)


class PhaseLatencyTests(unittest.TestCase):
    def test_preparation_and_answer_timing_exclude_duplicates_and_judging(self):
        from evaluation_display import phase_latency

        document = {"rows": [
            {"case": "same", "formation_seconds": 3, "recall_seconds": .01,
             "recall_timing_ms": {"fusion": [1, 2]},
             "arms": {"best_memory": {"seconds": .05, "correct": False, "judge_ms": 700}}},
            {"case": "same", "formation_seconds": 3, "recall_seconds": .02,
             "arms": {"best_memory": {"seconds": .08, "correct": True}}},
        ]}
        metrics = phase_latency("persona", document, "best_memory")
        self.assertEqual(metrics["preparation"], {"n": 1, "p50": 3000, "p95": 3000, "p99": 3000})
        self.assertEqual(metrics["recall"]["p99"], 20)
        self.assertAlmostEqual(metrics["answer_completion"]["p99"], 100)
        self.assertEqual(metrics["recall.fusion"], {"n": 1, "p50": 3, "p95": 3, "p99": 3})
        self.assertIsNone(metrics["first_token"])


class RoutingReportTests(unittest.TestCase):
    def test_requests_without_a_complete_trace_do_not_count_as_untriggered(self):
        from evaluation_display import routing_counts

        passing = {"recall_ms": 10, "recall_stages": [["retrievers_skipped", 2], ["retrievers_skipped", 1]]}
        quiet = {"recall_ms": 20, "recall_stages": [["resolved", 4]]}
        missing = {"recall_ms": 30}
        failed = {"error_stage": "recall", "recall_stages": [["retrievers_resumed", 1]]}
        rows = [{"arms": {"configured": arm}} for arm in (passing, quiet, missing, failed)]
        self.assertEqual(routing_counts(rows, "configured"), (2, {"retrievers_skipped": 1, "resolved": 1}))


class ALFWorldExecutionReceiptTests(unittest.TestCase):
    def test_receipt_preserves_the_proposal_and_requires_its_own_tool_observation(self):
        from official_alfworld import executed_tool_calls

        proposal = {"name": "take_action", "arguments": '{"action": "inspect shelf"}'}
        response = {"role": "tool", "tool_call_id": "call-1",
                    "content": "The drawer is open. Available actions follow."}
        history = [{"role": "assistant", "tool_calls": [{"id": "call-1", "function": proposal}]}, response]
        step = {"round": 1, "output": "inspect shelf", "action": "open drawer",
                "observation": "The drawer is open."}
        game = {"history": history, "native": {"log": [step]}}

        actual = executed_tool_calls(game)
        self.assertEqual(json.loads(actual["call-1"]["arguments"]), {"action": "open drawer"})
        self.assertEqual(json.loads(proposal["arguments"]), {"action": "inspect shelf"})
        self.assertNotIn("executed_call", response)

        for wrong in (dict(response, tool_call_id="call-2"), dict(response, content="The drawer is closed.")):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "recorded tool exchange"):
                executed_tool_calls(dict(game, history=[history[0], wrong]))


    def test_action_retry_reports_queue_and_http_separately(self):
        from contextlib import nullcontext
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from httpx import Request
        from openai import APIConnectionError

        from generation_transport import native_answer_generation
        from official_alfworld import answer_generation_report

        model = "shared-model"
        parameters = {"model": model, "temperature": 0, "max_tokens": 256,
                      "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}}
        failure = APIConnectionError(request=Request("POST", "http://localhost"))
        completions = SimpleNamespace(create=Mock(side_effect=[failure, SimpleNamespace(model=model)]))
        client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
        gate = SimpleNamespace(request=nullcontext)
        messages = [{"role": "user", "content": "Inspect the room."}]
        with (patch("generation_transport.perf_counter", side_effect=[1.0, 1.01, 1.04, 2.0, 2.005, 2.010]),
              native_answer_generation(client, model, gate) as calls):
            with self.assertRaises(APIConnectionError):
                client.chat.completions.create(messages=messages, **parameters)
            client.chat.completions.create(messages=messages, **parameters)
        arm = {"answer_calls": 2, "initial_messages_sha": calls[0]["messages_sha"],
               "history": [*messages, {"role": "assistant"}], "seconds": 1.1,
               "answer_generation": calls}
        report = answer_generation_report([{"arms": {"advanced": arm}}], parameters)["advanced"]
        self.assertEqual((report["requests"], report["verified"]), (2, 1))
        self.assertAlmostEqual(report["queue_ms"]["p95"], 10.0)
        self.assertAlmostEqual(report["http_ms"]["p95"], 30.0)
        self.assertEqual(report["failed_http_ms"]["n"], 1)
        self.assertEqual(calls[0]["request_sha256"], calls[1]["request_sha256"])
        with self.assertRaisesRegex(ValueError, "native trajectory"):
            answer_generation_report([{"arms": {"advanced": dict(arm, initial_messages_sha="wrong")}}], parameters)


class DBBenchExecutionReceiptTests(unittest.TestCase):
    def test_query_requires_a_committed_result_delivered_to_the_same_call(self):
        from official_dbbench import DBToolSession

        session = DBToolSession(None, None, None, None, "dbbench-std")
        query = {"name": "execute_sql", "arguments": '{"query": "SELECT 1"}'}
        other = {"name": "execute_sql", "arguments": '{"query": "SELECT 2"}'}
        session.history = [{"role": "assistant", "tool_calls": [
            {"id": "accepted", "function": query}, {"id": "other", "function": other},
        ]}]
        accepted = {"role": "tool", "tool_call_id": "accepted", "content": "[(1,)]"}
        session._confirm_query(accepted)
        self.assertFalse(session.executed_calls)
        session.completed_query = ("SELECT 1", "[(1,)]")
        session._confirm_query(dict(accepted, tool_call_id="other"))
        session._confirm_query(accepted)
        self.assertFalse(session.executed_calls)
        session.completed_query = ("SELECT 1", "[(1,)]")
        session._confirm_query(accepted)
        self.assertEqual(session.executed_calls, {"accepted": query})
        self.assertNotIn("executed_call", accepted)


class DialogueArchiveTests(unittest.TestCase):
    def test_parallel_snapshot_accepts_independent_history_prefixes_in_frozen_order(self):
        from replay_dialogue_composition import frozen_rows

        units = [("a", 0), ("b", 0), ("a", 1), ("b", 1)]
        protocol = {"questions": len(units), "history_jobs": 2, "screening": {"formal": False, "units": units}}

        def document(indices):
            return {"protocol": protocol, "rows": [
                {"case": units[i][0], "index": units[i][1]} for i in indices
            ]}

        partial = document((0, 1, 3))
        self.assertEqual(frozen_rows(partial, 3, allow_parallel=True), partial["rows"])
        with self.assertRaisesRegex(ValueError, "frozen execution prefix"):
            frozen_rows(partial, 3)
        for indices in ((0, 3), (1, 0), (0, 1, 1)):
            with self.assertRaisesRegex(ValueError, "frozen execution prefix"):
                frozen_rows(document(indices), len(indices), allow_parallel=True)


class ShoppingAssetVerificationTests(unittest.TestCase):
    def test_matching_receipt_reuses_hashes_but_same_size_asset_replacement_forces_full_check(self):
        from hashlib import sha256
        import os
        from unittest.mock import patch

        import shopping_assets

        with TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / "assets"
            assets.mkdir()
            names = ("items_shuffle.json", "items_ins_v2.json", "domain_data.json",
                     "product_catalog/test.json", "search_engine/indexes-full/index")
            original = b"first"
            files = []
            for name in names:
                path = assets / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(original)
                files.append({"rfilename": name, "size": len(original), "lfs": {"sha256": sha256(original).hexdigest()}})
            manifest = assets / "manifest.json"
            manifest.write_text(json.dumps({"repo": shopping_assets.SHOPPING_ASSETS_REPO,
                                            "revision": shopping_assets.SHOPPING_ASSETS_REVISION, "files": files}))
            manifest_sha256 = sha256(manifest.read_bytes()).hexdigest()
            receipt = root / "verified.json"
            with patch.object(shopping_assets, "verify_assets", wraps=shopping_assets.verify_assets) as verify:
                full = shopping_assets.verify_asset_receipt(assets, manifest_sha256, receipt)
                reused = shopping_assets.verify_asset_receipt(assets, manifest_sha256, receipt)
                self.assertEqual((full["mode"], reused["mode"]), ("full_hashes", "reused_verified_assets"))
                self.assertEqual(full["receipt_sha256"], reused["receipt_sha256"])
                self.assertEqual(verify.call_count, 1)
                changed = assets / names[0]
                prior = changed.stat()
                replacement = changed.with_suffix(".replacement")
                replacement.write_bytes(b"other")
                os.utime(replacement, ns=(prior.st_atime_ns, prior.st_mtime_ns))
                replacement.replace(changed)
                with self.assertRaisesRegex(ValueError, "checksum differs"):
                    shopping_assets.verify_asset_receipt(assets, manifest_sha256, receipt)
                self.assertEqual(verify.call_count, 2)
                self.assertEqual(sha256(receipt.read_bytes()).hexdigest(), full["receipt_sha256"])

                foreign = root / "another-evaluation.json"
                foreign.write_text('{"rows": []}')
                with self.assertRaisesRegex(ValueError, "Expected an existing WebShop asset verification receipt"):
                    shopping_assets.verify_asset_receipt(assets, manifest_sha256, foreign)
                self.assertEqual(foreign.read_text(), '{"rows": []}')
                self.assertEqual(verify.call_count, 2)


class PersonaMemOSReceiptTests(unittest.IsolatedAsyncioTestCase):
    async def test_resume_rechecks_completed_pairs_and_preserves_partial_history(self):
        from copy import copy
        import os
        from unittest.mock import AsyncMock, patch
        import omni_persona_matched_memos as runner

        with TemporaryDirectory() as directory:
            root = Path(directory)
            tasks = []
            for i in range(4):
                path = root / f"history-{i}"
                path.write_text("x" * (i + 1))
                tasks.append(({"case": str(i), "index": 0, "row_idx": i}, path, "query", [], None, None))
            native = {"seed": "seed", "units_sha256": "units", "task_inputs": runner.persona.NATIVE_TASKS}
            auxiliary = root / "aux.toml"
            auxiliary.write_text("")
            output = root / "run/paired.json"
            started = []
            audited = []

            async def run_case(case, _native, _task, *, advanced_first, gate):
                ordinal = int(case.output.parent.name)
                started.append(ordinal)
                case.output.parent.mkdir(parents=True, exist_ok=False)
                if ordinal == 3 and started.count(3) == 1:
                    (case.output.parent / "partial.log").write_text("original partial attempt")
                    raise InterruptedError("interrupted before signing a pair receipt")
                order = ["configured", "memos-oss"]
                arms = {name: {"correct": name == "configured", "formation_ms": 1, "recall_ms": 2}
                        for name in order}
                doc = {"protocol": {"execution_order": order if advanced_first else order[::-1],
                                     "memos": {}, "evaluation": {}, "auxiliary": {}},
                       "candidate_assembly": {"bindings": [{"options": {"predicates": ("owner", "office")}}]},
                       "shared_roles_verified": ordinal != 2, "rows": [{"arms": arms}],
                       "auxiliary_audit": {name: [{"role": "embedding"}] for name in order}}
                runner.write_json(case.output, doc)
                return doc

            async def verify_case(case, _native, _task):
                audited.append(int(case.output.parent.name))
                return json.loads(case.output.read_bytes())

            args = Namespace(root=root, output=output, resume=False, verify=False, prepare_only=False, count=3,
                             skip=0, answer_no_thinking=True, worker_pool=None, auxiliary_config=auxiliary,
                             reuse_advanced_from=None)
            with (patch.dict(os.environ, {"MODEL_ENDPOINT": "https://model.example/v1"}),
                  patch.object(runner.persona, "inputs", return_value=(native, tasks)),
                  patch.object(runner, "run_pair", new=AsyncMock(side_effect=run_case)),
                  patch.object(runner, "verify_pair", new=AsyncMock(side_effect=verify_case))):
                with self.assertRaises(InterruptedError):
                    await runner.run(args)
                saved = tuple((output.parent / "tasks" / f"{i:03d}" / "paired.json").read_bytes() for i in (1, 2))
                self.assertEqual(json.loads(output.read_bytes())["summary"]["attempted"], 2)
                resume = copy(args)
                resume.resume, resume.count, resume.answer_no_thinking = True, 1, False
                with patch.dict(os.environ, {"MODEL_ENDPOINT": "https://different.example/v1"}):
                    with self.assertRaisesRegex(ValueError, "Resume requires the original"):
                        await runner.run(resume)
                await runner.run(resume)
            self.assertEqual(started, [1, 2, 3, 3])
            self.assertEqual(audited, [1, 2])
            self.assertEqual(
                tuple((output.parent / "tasks" / f"{i:03d}" / "paired.json").read_bytes() for i in (1, 2)), saved,
            )
            partial, = (output.parent / "interrupted").glob("*/partial.log")
            self.assertEqual(partial.read_text(), "original partial attempt")
            stats = json.loads(output.read_bytes())["summary"]
            self.assertEqual((stats["attempted"], stats["valid"], stats["invalid"]), (3, 2, 1))

    def test_batch_score_excludes_a_native_grade_with_incomplete_model_receipts(self):
        from omni_persona_matched_memos import summarize_batch

        def receipt(checked, advanced, memos):
            return {"protocol": {"evaluation": {}}, "candidate_assembly": {},
                    "shared_roles_verified": checked, "rows": [{"arms": {
                "configured": {"correct": advanced, "formation_ms": 1, "recall_ms": 2},
                "memos-oss": {"correct": memos, "formation_ms": 3, "recall_ms": 4},
            }}]}

        result = summarize_batch(3, [receipt(True, True, False), receipt(False, False, True)])
        self.assertEqual((result["planned"], result["attempted"], result["valid"], result["invalid"]), (3, 2, 1, 1))
        self.assertEqual((result["wins"], result["losses"]), (1, 0))
        self.assertEqual(result["timings_ms"]["configured"]["recall_ms"]["n"], 1)

    def test_batch_rejects_mixing_verified_advanced_assemblies(self):
        from omni_persona_matched_memos import summarize_batch

        evaluation = {"commit": "frozen-commit", "config_sha256": "same-input-config"}
        original = {"protocol": {"evaluation": evaluation}, "candidate_assembly": {"settings_sha256": "original"},
                    "shared_roles_verified": True}
        replay = {**original, "candidate_assembly": {"settings_sha256": "changed"}}
        with self.assertRaisesRegex(ValueError, "different Advanced revisions or assemblies"):
            summarize_batch(2, [original, replay])

    def test_evaluator_update_requires_an_unchanged_sdk_and_frozen_candidate(self):
        from hashlib import sha256
        import subprocess

        from omni_persona_matched_memos import evaluation_identity, evaluator_transition

        with TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            git = ["git", "-C", str(repo), "-c", "user.name=Persona Test",
                   "-c", "user.email=persona-test@example.invalid"]

            def run(*args):
                return subprocess.check_output([*git, *args], text=True, stderr=subprocess.STDOUT).strip()

            run("init", "-q")
            runner = repo / "benchmarks/omni_persona_matched_memos.py"
            runner.parent.mkdir()
            runner.write_text("original")
            engine = repo / "engine.py"
            engine.write_text("original sdk")
            run("add", ".")
            run("commit", "-qm", "freeze SDK and evaluator")
            original = run("rev-parse", "HEAD")
            plan = root / "plan.json"
            plan.write_text('{"selected": [1, 2]}')
            runner.write_text("normalize duplicate contract fields")
            run("add", str(runner))
            run("commit", "-qm", "repair evaluator")
            receipt = {"1": sha256(b"original pair").hexdigest()}
            transition = evaluator_transition(repo, original, plan, "freeze", receipt)
            previous = {"commit": original, "candidate_freeze_sha256": "freeze", "budget": 48000}
            resumed = {**previous, "commit": run("rev-parse", "HEAD")}
            self.assertEqual(evaluation_identity(resumed, transition), previous)
            with self.assertRaisesRegex(ValueError, "approved evaluator transition"):
                evaluation_identity({**resumed, "candidate_freeze_sha256": "other freeze"}, transition)

            engine.write_text("changed sdk")
            run("add", ".")
            run("commit", "--amend", "-q", "--no-edit")
            with self.assertRaisesRegex(ValueError, "changing only the Persona evaluator"):
                evaluator_transition(repo, original, plan, "freeze", receipt)

    async def test_memos_formation_timeout_retains_unverified_model_receipt(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        from httpx import ReadTimeout
        import omni_persona_matched_memos as runner

        contract = {"model": "model", "endpoint_sha256": "endpoint", "temperature": 0, "max_tokens": 2048,
                    "top_p": 1, "thinking": False, "timeout_seconds": 180}
        model_failure = {**contract, "verified_response": False, "error": "APITimeoutError"}

        with TemporaryDirectory() as directory:
            audit_file = Path(directory) / "models.jsonl"
            audit_file.touch()
            audit_file.with_suffix(".auxiliary.jsonl").touch()

            async def timed_out(*args):
                audit_file.write_text(json.dumps(model_failure) + "\n")
                raise ReadTimeout("worker request timed out")

            native = SimpleNamespace(pm_response=AsyncMock(), extract_choice_answer=None)
            with (
                patch.dict(sys.modules, {"personamem_v2.pm_responses": native}),
                patch.object(runner.persona, "history", return_value=[]),
                patch.object(runner, "MemOSMemory") as memory,
            ):
                memory.return_value.ingest = timed_out
                args = SimpleNamespace(worker_audit=audit_file, limit=5, budget=100)
                task = (None, None, "question", ["A"], "A", None)
                arm, _, audit = await runner.run_competitor(
                    args, None, SimpleNamespace(audit=[]), {"memos": contract}, task,
                )

        self.assertEqual(arm, {"error": "ReadTimeout", "error_stage": "formation"})
        self.assertEqual(audit["formation"], [model_failure])
        self.assertFalse(runner.verified_gateway_calls(audit["formation"], runner.GATEWAY_AUDIT))

    async def test_memos_history_is_ingested_once_and_search_failure_stays_local(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        from httpx import ReadTimeout
        import omni_persona_matched_memos as runner

        with TemporaryDirectory() as directory:
            audit = Path(directory) / "models.jsonl"
            audit.touch()
            audit.with_suffix(".auxiliary.jsonl").touch()
            native = SimpleNamespace(pm_response=AsyncMock(return_value=("A", None)),
                                     extract_choice_answer=lambda *_: (True, None))
            with (
                patch.dict(sys.modules, {"personamem_v2.pm_responses": native}),
                patch.object(runner.persona, "history", return_value=[]),
                patch.object(runner, "MemOSMemory") as memory,
            ):
                memory.return_value.ingest = AsyncMock()
                memory.return_value.search = AsyncMock(side_effect=["first", ReadTimeout("timeout"), "third"])
                args = SimpleNamespace(worker_audit=audit, limit=5, budget=100, model="model")
                tasks = [(None, None, query, ["A"], "A", None) for query in ("first", "second", "third")]
                protocol = {"memos": {}, "model": "model", "answer_thinking": False, "answer_max_tokens": 100}
                _, questions = await runner.competitor_history(args, None, SimpleNamespace(audit=[]), protocol, tasks)
            memory.return_value.ingest.assert_awaited_once()
            self.assertEqual([call.args for call in memory.return_value.search.await_args_list],
                             [("first",), ("second",), ("third",)])
            self.assertEqual([arm.get("correct") for arm, _, _ in questions], [True, None, True])
            self.assertEqual(questions[1][0]["error_stage"], "recall")

    async def test_memos_storage_failure_after_successful_search_does_not_reach_answer(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        import httpx
        import omni_persona_matched_memos as runner
        from qdrant_readiness import STORAGE_AUDIT, storage_verified

        healthy = {"collections": [{"status": "green", "optimizer_ok": True}]}
        damaged = {"collections": [{"status": "red", "optimizer_ok": False}]}
        states = iter([{"collections": []}, healthy, damaged])
        native = SimpleNamespace(pm_response=AsyncMock(), extract_choice_answer=None)
        with TemporaryDirectory() as directory:
            audit = Path(directory) / "models.jsonl"
            audit.touch()
            audit.with_suffix(".auxiliary.jsonl").touch()
            with (
                patch.dict(sys.modules, {"personamem_v2.pm_responses": native}),
                patch.object(runner.persona, "history", return_value=[]),
                patch.object(runner, "MemOSMemory") as memory,
            ):
                memory.return_value.ingest = AsyncMock()
                memory.return_value.search = AsyncMock(return_value="MemOS context")
                args = SimpleNamespace(worker_audit=audit, limit=5, budget=100)
                async with httpx.AsyncClient(base_url="http://127.0.0.1", transport=httpx.MockTransport(
                    lambda request: httpx.Response(200, json=next(states)),
                )) as worker:
                    arm, _, _ = await runner.run_competitor(
                        args, worker, SimpleNamespace(audit=[]), {"memos": {"storage_audit": STORAGE_AUDIT}},
                        (None, None, "question", ["A"], "A", None),
                    )
            memory.return_value.search.assert_awaited_once()
            native.pm_response.assert_not_awaited()
            self.assertEqual((arm["error_stage"], arm["error"]), ("recall", "QdrantNotReady"))
            self.assertEqual(arm["storage_audit"]["after_recall"], damaged)
            self.assertFalse(storage_verified(STORAGE_AUDIT, arm, arm))

    async def test_empty_answer_is_recorded_and_next_task_can_complete(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        from best_memory.openai_model import EmptyLengthLimitError
        import omni_persona_memos as runner

        native = SimpleNamespace(
            pm_response=AsyncMock(side_effect=[EmptyLengthLimitError("No answer text"), ("A", None)]),
            extract_choice_answer=lambda answer, label: (answer == label, None),
        )
        identity = {"case": "user", "index": 0, "row_idx": 5}
        reference = {"correct": True}
        task = ((identity, None, None, None, None, None), (None, "question", ["A"], "A", None),
                {"arms": {runner.persona.PRODUCT: reference}})
        protocol = {"baseline": {"model": "model", "answer_thinking": True, "answer_max_tokens": 32}}
        with (
            patch.dict(sys.modules, {"personamem_v2.pm_responses": native}),
            patch.object(runner.persona, "history", return_value=[]),
            patch.object(runner, "MemOSMemory") as memory,
        ):
            memory.return_value.ingest = AsyncMock()
            memory.return_value.search = AsyncMock(return_value="retrieved context")
            failed = await runner.dispatch(task, protocol, None, None)
            completed = await runner.dispatch(task, protocol, None, None)

        arm = failed["arms"][runner.MEMOS]
        self.assertEqual((arm["error_stage"], arm["error"]), ("answer", "EmptyLengthLimitError"))
        self.assertEqual(arm["context"], "retrieved context")
        self.assertNotIn("correct", arm)
        self.assertEqual(failed["arms"][runner.persona.PRODUCT], reference)
        self.assertIs(completed["arms"][runner.MEMOS]["correct"], True)


class NativeMemOSDialogueTests(unittest.TestCase):
    def test_graph_readiness_blocks_formation_or_recall_and_preserves_legacy_receipts(self):
        from datetime import UTC, datetime
        from unittest.mock import patch

        import httpx
        import answer_dialogue_memos as native
        from qdrant_readiness import GRAPH_STORAGE_AUDIT, STORAGE_AUDIT, storage_verified

        empty = {"collections": [], "neo4j": {"ready": True}}
        healthy = {"collections": [{"status": "green", "optimizer_ok": True}], "neo4j": {"ready": True}}
        unavailable = {"ready": False, "error": "ServiceUnavailable"}
        contract = {"storage_audit": GRAPH_STORAGE_AUDIT, "audit_file": "worker.jsonl",
                    "auxiliary_audit_file": "worker.auxiliary.jsonl"}
        for storage, expected_posts, failure in (
            ([{**empty, "neo4j": unavailable}], [], "formation"),
            ([empty, healthy, {**healthy, "neo4j": unavailable}], ["/product/add"], "recall"),
        ):
            with self.subTest(failure=failure), TemporaryDirectory() as directory:
                root = Path(directory)
                audit = root / contract["audit_file"]
                audit.touch()
                (root / contract["auxiliary_audit_file"]).touch()
                args = Namespace(worker="http://127.0.0.1:8000", worker_audit=audit, output=root)
                histories = {"case": [("session", "ref", datetime(2026, 1, 1, tzinfo=UTC), "user", "history")]}
                prepared = {("case", "0"): (("0", "question"), "Advanced context")}
                states = iter(storage)
                posts = []
                client = httpx.AsyncClient

                def worker(request, states=states, posts=posts):
                    if request.url.path == "/benchmark-contract":
                        return httpx.Response(200, json=contract)
                    if request.url.path == "/benchmark-storage":
                        return httpx.Response(200, json=next(states))
                    posts.append(request.url.path)
                    return httpx.Response(200, json={"code": 200, "message": "Memory added successfully", "data": {}})

                with (
                    patch.object(native.httpx, "AsyncClient", side_effect=lambda client=client, **options: client(
                        **options, transport=httpx.MockTransport(worker))),
                    patch.object(native, "validate_worker"),
                    patch.object(native, "audit_tail", return_value=[]),
                ):
                    result = asyncio.run(native.retrieve(args, histories, prepared, {"limit": 2, "budget": 120}))

                self.assertEqual(posts, expected_posts)
                self.assertEqual(result["rows"][0]["error"], failure + ":Neo4jNotReady")
                failed_stage = (result["histories"]["case"]["storage_audit"]["before_formation"]
                                if failure == "formation" else result["rows"][0]["storage_audit"]["before_recall"])
                self.assertEqual(failed_stage["neo4j"], unavailable)

        formation = {"storage_audit": {"before_formation": empty, "after_formation": healthy}}
        recall = {"storage_audit": {"after_recall": healthy}}
        self.assertTrue(storage_verified(STORAGE_AUDIT, formation, recall))
        self.assertFalse(storage_verified(GRAPH_STORAGE_AUDIT, formation, recall))
        recall["storage_audit"]["before_recall"] = healthy
        self.assertTrue(storage_verified(GRAPH_STORAGE_AUDIT, formation, recall))
        recall["storage_audit"]["after_recall"] = {**healthy, "neo4j": unavailable}
        self.assertFalse(storage_verified(GRAPH_STORAGE_AUDIT, formation, recall))

    def test_native_dialogue_recall_binds_the_query_sent_to_memos(self):
        from datetime import UTC, datetime
        from hashlib import sha256
        from unittest.mock import AsyncMock, patch

        import httpx
        import answer_dialogue_memos as native
        from qdrant_readiness import STORAGE_AUDIT

        with TemporaryDirectory() as directory:
            root = Path(directory)
            audit = root / "worker.jsonl"
            auxiliary = audit.with_suffix(".auxiliary.jsonl")
            audit.touch()
            auxiliary.touch()
            args = Namespace(worker="http://127.0.0.1:8000", worker_audit=audit, output=root)
            histories = {"history": [("turn", "ref", datetime(2026, 1, 1, tzinfo=UTC), "user", "visible source")]}
            gold, category = "GOLD_ONLY_MARKER", "CATEGORY_ONLY_MARKER"
            prepared = {("history", "0"): (("0", "仓库在哪？", gold, category, None), "Advanced context")}
            protocol = {"limit": 2, "budget": 120}
            client = httpx.AsyncClient
            calls = []

            def worker(request):
                self.assertNotIn(gold.encode(), request.content)
                self.assertNotIn(category.encode(), request.content)
                if request.url.path == "/benchmark-contract":
                    return httpx.Response(200, json={"audit_file": audit.name, "auxiliary_audit_file": auxiliary.name,
                                                     "storage_audit": STORAGE_AUDIT})
                if request.url.path == "/product/add":
                    return httpx.Response(200, json={"code": 200, "message": "Memory added successfully", "data": {}})
                self.assertEqual(request.url.path, "/product/search")
                calls.append(json.loads(request.content)["query"])
                return httpx.Response(200, json={"code": 200, "message": "Search completed successfully", "data": {
                    "text_mem": [{"memories": [{"memory": "MemOS context"}]}], "pref_mem": [], "pref_note": None,
                }})

            post = native.MemOSMemory.post

            async def replace_query(memory, operation, body, message):
                if operation == "search":
                    body = dict(body, query="仓库在哪？ Additional unauthorized hint.")
                return await post(memory, operation, body, message)

            with (
                patch.object(native.httpx, "AsyncClient", side_effect=lambda **opts: client(
                    **opts, transport=httpx.MockTransport(worker))),
                patch.object(native, "validate_worker"),
                patch.object(native, "record_storage", new=AsyncMock()),
                patch.object(native, "audit_tail", return_value=[]),
            ):
                record = asyncio.run(native.retrieve(args, histories, prepared, protocol))
                self.assertEqual(record["memos_recall_input"], native.MEMOS_RECALL_INPUT)
                self.assertEqual(record["rows"][0]["recall_query_sha256"], sha256(calls[0].encode()).hexdigest())
                with patch.object(native.MemOSMemory, "post", replace_query):
                    with self.assertRaisesRegex(ValueError, "differs from the frozen query"):
                        asyncio.run(native.retrieve(args, histories, prepared, protocol))
                self.assertEqual(calls, ["仓库在哪？", "仓库在哪？ Additional unauthorized hint."])

    def test_native_dialogue_audit_uses_recorded_concurrency(self):
        from unittest.mock import AsyncMock, patch

        import answer_dialogue_memos as native

        with TemporaryDirectory() as directory:
            root = Path(directory)
            expected = {"formal": False, "planned": 2, "retrieval_excluded": []}
            (root / "retrieval.json").write_text(json.dumps({"protocol": {"concurrency": 3}}))
            (root / "verification.json").write_text(json.dumps(expected))
            args = Namespace(audit_only=True, answer_jobs=32, reanswer_incomplete_from=None,
                             prefetch_retrieval=False, prefetched_retrieval=None, reuse_memos_from=None,
                             reuse_advanced_answer=False, reuse_prefetched_retrieval=False, output=root,
                             generation_gate=root / "gate", count=2)

            async def inputs(config, **options):
                return {}, {}, {"concurrency": config.answer_jobs}, None, {}, None

            def compare(record, protocol, *_):
                self.assertEqual(record["protocol"]["concurrency"], protocol["concurrency"])
                return [], []

            with (
                patch.object(native, "frozen_inputs", new=AsyncMock(side_effect=inputs)),
                patch.object(native, "comparison_plan", side_effect=compare),
            ):
                self.assertEqual(asyncio.run(native.main(args)), 1)

    def test_pair_requires_actual_reranker_receipt_from_native_search(self):
        from datetime import UTC, datetime
        from hashlib import sha256

        from answer_dialogue_memos import (
            MEMOS, MEMOS_RECALL_INPUT, archived_competitor, comparison_plan, prefetch_protocol, read_prefetch,
        )
        from auxiliary_models import AUXILIARY_RETRY_POLICY, AuxiliaryModels, DEFAULT_PATH
        from generation_transport import GENERATION_TRANSPORT
        from product_baseline import fingerprint
        from qdrant_readiness import STORAGE_AUDIT

        spec = AuxiliaryModels.load(DEFAULT_PATH)
        protocol = {"model": "qwen", "worker_endpoint_sha256": "shared-qwen",
                    "auxiliary_config_sha256": "shared-auxiliary", "generation_gate_sha256": "shared-gate",
                    "seed": "frozen", "budget": 160}
        contract = {"model": "qwen", "endpoint_sha256": "shared-qwen", "auxiliary_config_sha256": "shared-auxiliary",
                    "generation_gate": "shared-gate", "max_tokens": 2048, "temperature": 0, "top_p": 1,
                    "thinking": False, "timeout_seconds": 180, "generation_transport": GENERATION_TRANSPORT,
                    "auxiliary_transport": AUXILIARY_RETRY_POLICY, "memos_runtime": {"version": "2"}}
        at = datetime(2026, 1, 1, tzinfo=UTC)
        histories = {"case": [("session", "ref", at, "user", "visible source")]}
        prepared = {("case", "0"): (("0", "Question", "Answer", "type", None), "Advanced context")}
        embedding = {"role": "embedding", "requested_model": spec.embedding_model,
                     "response_model": spec.embedding_response_model, "rows": 1}
        rerank = {"role": "rerank", "requested_model": spec.reranker_model, "response_model": None, "rows": 1}
        formation = {"cube": "single", "history_sha256": fingerprint(
            [["session", "ref", at.isoformat(), "user", "visible source"]]),
            "source_rows": 1, "generation": [{"verified_response": True}], "auxiliary": [embedding]}
        row = {"case": "case", "index": "0", "context": "MemOS context", "generation": [],
               "context_sha256": sha256(b"MemOS context").hexdigest(), "auxiliary": [rerank]}
        record = {"protocol": protocol, "worker": contract, "histories": {"case": formation}, "rows": [row]}
        plan, excluded = comparison_plan(record, protocol, prepared, histories, spec)
        self.assertEqual((len(plan), excluded), (1, []))

        record["memos_recall_input"] = MEMOS_RECALL_INPUT
        row["recall_query_sha256"] = sha256(b"Question").hexdigest()
        plan, excluded = comparison_plan(record, protocol, prepared, histories, spec)
        self.assertEqual((len(plan), excluded), (1, []))
        row["recall_query_sha256"] = sha256(b"Other question").hexdigest()
        with self.assertRaisesRegex(ValueError, "differs from the original question"):
            comparison_plan(record, protocol, prepared, histories, spec)
        row["recall_query_sha256"] = sha256(b"Question").hexdigest()

        contract["storage_audit"] = STORAGE_AUDIT
        healthy = {"collections": [{"status": "green", "optimizer_ok": True}]}
        formation["storage_audit"] = {"before_formation": {"collections": []}, "after_formation": healthy}
        row["storage_audit"] = {"after_recall": {"collections": [{"status": "red", "optimizer_ok": False}]}}
        plan, excluded = comparison_plan(record, protocol, prepared, histories, spec)
        self.assertEqual(plan, [])
        self.assertEqual(excluded[0]["reason"], "unverified_storage_receipt")
        row["storage_audit"]["after_recall"] = healthy
        plan, excluded = comparison_plan(record, protocol, prepared, histories, spec)
        self.assertEqual((len(plan), excluded), (1, []))

        scoring = {**protocol, "frozen_candidate_protocol_sha256": "frozen", "source_sha256": "completed-archive",
                   "concurrency": 2}
        with TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "retrieval.json"
            checkpoint.write_text(json.dumps({**record, "protocol": prefetch_protocol(scoring)}))
            _, plan, excluded, host = read_prefetch(checkpoint, scoring, prepared, histories, spec)
            self.assertEqual((len(plan), excluded, host), (1, [], None))
            _, strict_plan, strict_excluded, _ = read_prefetch(
                checkpoint, scoring, prepared, histories, spec, require_query_provenance=True,
            )
            self.assertEqual((strict_plan, strict_excluded), (plan, excluded))
            for invalid_query_digest in (None, sha256(b"Question plus an injected hint").hexdigest()):
                wrong = dict(row, recall_query_sha256=invalid_query_digest)
                checkpoint.write_text(json.dumps({**record, "rows": [wrong], "protocol": prefetch_protocol(scoring)}))
                with self.assertRaisesRegex(ValueError, "differs from the original question"):
                    read_prefetch(checkpoint, scoring, prepared, histories, spec, require_query_provenance=True)
            worker = dict(contract, environment={"host": "T440-24"})
            checkpoint.write_text(json.dumps({**record, "worker": worker, "protocol": prefetch_protocol(scoring)}))
            _, plan, excluded, host = read_prefetch(checkpoint, scoring, prepared, histories, spec)
            self.assertEqual((len(plan), excluded, host), (1, [], "T440-24"))
            changed = dict(scoring, frozen_candidate_protocol_sha256="different", advanced_configuration="advanced",
                           advanced_archive_mode="contexts-only", driver_sha256="new-driver")
            with self.assertRaisesRegex(ValueError, "contract changed"):
                read_prefetch(checkpoint, changed, prepared, histories, spec)
            raw, plan, excluded, host = read_prefetch(checkpoint, changed, prepared, histories, spec, reuse=True)
            self.assertEqual((raw, len(plan), excluded, host), (checkpoint.read_bytes(), 1, [], "T440-24"))
            with self.assertRaisesRegex(ValueError, "contract changed"):
                read_prefetch(checkpoint, dict(changed, budget=159), prepared, histories, spec, reuse=True)
            with self.assertRaisesRegex(ValueError, "write input"):
                read_prefetch(checkpoint, changed, prepared,
                              {"case": [("session", "ref", at, "user", "different source")]}, spec, reuse=True)
            checkpoint.write_text(json.dumps({**record, "protocol": prefetch_protocol(scoring), "rows": []}))
            with self.assertRaises(ValueError):
                read_prefetch(checkpoint, scoring, prepared, histories, spec)

        protocol.update(expected_endpoint_sha256="endpoint", advanced_configuration="original")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            raw = json.dumps(record).encode()
            (root / "retrieval.json").write_bytes(raw)
            answer = {"correct": False, "context_sha256": row["context_sha256"],
                      "generation_audit": [{"verified_response": True}]}
            answers = json.dumps({
                "protocol": dict(protocol, memos_receipt_sha256=sha256(raw).hexdigest(), endpoint_sha256="endpoint"),
                "rows": [{"case": "case", "index": "0", "arms": {MEMOS: answer}}],
            }).encode()
            (root / "native.json").write_bytes(answers)
            (root / "verification.json").write_text(json.dumps({
                "receipt_sha256": sha256(answers).hexdigest(), "formal": False, "valid": 1,
            }))
            updated = dict(protocol, advanced_configuration="new")
            cached = archived_competitor(root, updated, prepared, histories, spec)
            self.assertEqual(cached[3], {("case", "0"): answer})
            with self.assertRaisesRegex(ValueError, "protocol changed"):
                archived_competitor(root, dict(updated, budget=321), prepared, histories, spec)
            (root / "retrieval.json").write_bytes(raw + b" ")
            with self.assertRaisesRegex(ValueError, "Unverified competitor"):
                archived_competitor(root, updated, prepared, histories, spec)

        # 工作者已配置同一个重排模型，但没在此次真实检索中收到该模型的响应。
        row["auxiliary"] = [embedding]
        plan, excluded = comparison_plan(record, protocol, prepared, histories, spec)
        self.assertEqual(plan, [])
        self.assertEqual(excluded[0]["reason"], "unverified_model_receipt")

        row["auxiliary"] = [rerank]
        question, _ = prepared[("case", "0")]
        prepared[("case", "0")] = (question, None)
        plan, excluded = comparison_plan(record, protocol, prepared, histories, spec)
        self.assertEqual(plan, [])
        self.assertEqual(excluded, [{"case": "case", "index": "0", "reason": "missing_validated_advanced_context"}])



    def test_prefetch_verdict_requires_original_query_worker_host_and_fresh_answers(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import AsyncMock, patch

        import answer_dialogue_memos as native
        from product_baseline import MODEL, fingerprint

        endpoint = "http://model.example/v1"
        protocol = {"expected_endpoint_sha256": fingerprint(endpoint), "kind": "locomo", "model": MODEL}
        spec = native.AuxiliaryModels.load(native.DEFAULT_PATH)
        proof = {"valid": 1, "candidate_correct": 1, "baseline_correct": 0, "wins": 1, "losses": 0,
                 "all_attempted_difference_bounds": [1.0, 1.0]}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            gate = native.GenerationGate(root / "gate")
            gate.set_limit(1)
            for index, (worker_host, reuse, query_provenance, expected) in enumerate((
                ("T440-24", False, True, True), ("T440-24", False, False, False),
                ("T440-14", False, True, False), (None, False, True, False),
                ("T440-24", True, True, False),
            )):
                with self.subTest(worker_host=worker_host, reuse=reuse, query_provenance=query_provenance):
                    receipt = {"memos_recall_input": native.MEMOS_RECALL_INPUT} if query_provenance else {}
                    raw = json.dumps(receipt).encode()
                    args = Namespace(
                        prefetch_retrieval=False, prefetched_retrieval=root / "prefetch.json",
                        reuse_memos_from=None, reanswer_incomplete_from=None, reuse_advanced_answer=reuse,
                        reuse_prefetched_retrieval=False,
                        audit_only=False, count=2, generation_gate=gate.directory,
                        output=root / f"case-{index}", omni=root,
                    )
                    with (
                        patch.dict(native.os.environ, {"MODEL_ENDPOINT": endpoint, "BEST_MEMORY_API_KEY": "fixture"}),
                        patch.object(native.platform, "node", return_value="T440-24"),
                        patch.object(native, "frozen_inputs", new=AsyncMock(
                            return_value=({}, {}, dict(protocol, source_sha256="source"), spec, {}, "T440-24")
                        )),
                        patch.object(native, "read_prefetch", return_value=(raw, [("question",)], ["excluded"], worker_host)),
                        patch.object(native, "load_omni"),
                        patch.object(native, "run", new=AsyncMock()),
                        patch.object(native, "audit", new=AsyncMock(return_value=proof)),
                        redirect_stderr(StringIO()) as console,
                    ):
                        self.assertEqual(asyncio.run(native.main(args)), 0)
                    report = (args.output / "report.md").read_text()
                    self.assertEqual("本轮 SOTA（项目口径）" in report, expected)
                    self.assertIn("计划 2 对，实际评分 1 对，检索阶段排除 1 对，评分无效 0 对，共同有效 1/2 对", report)
                    self.assertIn("计入检索排除的情形界限为 +0.00 至 +100.00 个百分点", report)
                    self.assertIn("候选 1 胜、0 平、0 负", report)
                    message = ("已核对成功检索的实际出站查询摘要" if query_provenance
                               else "检索回执缺少实际出站查询溯源")
                    self.assertIn(message, report)
                    self.assertIn("Advanced 1/1，MemOS OSS 0/1", report)
                    self.assertIn("+100.00 至 +100.00 个百分点；不含检索阶段排除，不是置信区间", report)
                    self.assertIn("开发批次判定（不等同于正式留出验收）", report)
                    self.assertIn("距 100 个共同有效配对还差 99 对，本批不能用于正式验收", report)
                    self.assertIn("开发批次判定（不等同于正式留出验收）", console.getvalue())
                    self.assertIn("距 100 个共同有效配对还差 99 对", console.getvalue())


class AdaptiveGenerationTests(unittest.IsolatedAsyncioTestCase):
    def test_local_receipt_also_counts_each_request_once_in_shared_admission(self):
        from generation_gate import GenerationGate

        with TemporaryDirectory() as root:
            controller = GenerationGate(root)
            controller.set_limit(2)
            worker = GenerationGate(root)
            worker.metrics = Path(root) / "task.jsonl"
            with worker.request():
                pass
            with self.assertRaises(TimeoutError), worker.request():
                raise TimeoutError
            self.assertEqual(controller.metrics_since(0), worker.metrics_since(0))
            _, latency, failed = controller.metrics_since(0)
            self.assertEqual((len(latency), failed), (1, 1))

    async def test_dialogue_parallel_histories_keep_order_and_isolate_formation_audits(self):
        from contextlib import nullcontext
        from unittest.mock import patch
        from best_memory.ports import EmbeddingModel
        import omni_dialogue as dialogue

        both_started = asyncio.Barrier(2)

        class Encoder(EmbeddingModel):
            def __init__(self):
                self.audit, self.transport_failures = [], []

            async def embed(self, texts):
                self.audit.append(texts[0])
                if texts[0].startswith("query "):
                    await both_started.wait()
                return [(1.0, 0.0)] * len(texts)

        async def answer(_, client, model, context, query):
            return context, None

        async def grade(client, model, query, gold, answer, slots):
            return gold in answer

        with TemporaryDirectory() as root:
            args = Namespace(output=Path(root) / "panel.json", omni=None, kind="locomo", screen="quick",
                             candidate_preset="recommended", local_archive=True, candidate_factory=None,
                             candidate_config=None, candidate_http=False, model="test", base_url=None, seed="test",
                             evidence_only=False, embedding_dir=Path(root), baseline="lexical", session_order=False,
                             evidence_plugin=None, control={}, concurrency=1, budget=500, limit=10, split="dev")
            protocol = dict(profiles=["lexical", "configured"], history_jobs=2, published_replay=None,
                            auxiliary_manifest="shared", model="test", planning=None, query_expansion=None,
                            passage_selection=None, answer_thinking=False, answer_max_tokens=10,
                            judge_thinking=False, judge_max_tokens=10)
            selected = [("first", "0"), ("second", "0"), ("first", "1")]
            data = [(case, [("s", "0", None, "user", "query " + case)],
                     [(i, "query", case, "test", None) for key, i in selected if key == case])
                    for case in ("first", "second")]
            with (patch.object(dialogue, "load_omni", return_value=(answer, grade, None, None)),
                  patch.object(dialogue, "open_shared_auxiliary", side_effect=lambda *a, **kw: nullcontext(Encoder())),
                  patch.object(dialogue, "AsyncOpenAI", return_value=nullcontext()),
                  patch.object(dialogue.getpass, "getpass", return_value="")):
                # 这个超时仅用于发现屏障死锁。持久化归档会受验证机的文件系统负载影响。
                await asyncio.wait_for(dialogue.run(args, data, selected, protocol), timeout=20)
            rows = json.loads(args.output.read_bytes())["rows"]
            self.assertEqual([(r["case"], r["index"]) for r in rows], selected)
            self.assertEqual([r["arms"]["configured"]["auxiliary_audit"] for r in rows],
                             [["query first", "query"], ["query second", "query"], ["query"]])
            self.assertTrue(all(all(arm["correct"] for arm in r["arms"].values()) for r in rows))

    async def test_native_archive_keeps_healthy_histories_after_formation_bridge_failure(self):
        from contextlib import nullcontext
        from unittest.mock import AsyncMock, patch

        from best_memory.ports import EmbeddingModel
        import omni_dialogue as dialogue
        from local_evaluation import read_archived_question

        class Encoder(EmbeddingModel):
            def __init__(self):
                self.audit, self.transport_failures = [], []

            async def embed(self, texts):
                return [(1.0, 0.0)] * len(texts)

        native_ingest, native_save_history = dialogue.ingest, dialogue.save_history

        async def ingest(engine, access, space, history, *, vectors):
            if history[0][-1] == "unavailable":
                raise RuntimeError("bridge stopped during formation")
            await native_ingest(engine, access, space, history, vectors=vectors)

        async def save_history(directory, case, engine, access):
            if case == "broken":
                raise RuntimeError("bridge cannot read back failed formation")
            await native_save_history(directory, case, engine, access)

        answer, grade = AsyncMock(), AsyncMock()
        with TemporaryDirectory() as root:
            output = Path(root) / "locomo.json"
            args = Namespace(output=output, omni=None, kind="locomo", screen="quick", split="dev",
                             candidate_preset="recommended", local_archive=True, candidate_factory=None,
                             candidate_config=None, candidate_http=False, model="test", base_url=None, seed="test",
                             evidence_only=False, embedding_dir=Path(root), baseline="lexical", session_order=False,
                             evidence_plugin=None, control={}, concurrency=1, budget=500, limit=10)
            protocol = dict(profiles=["configured"], native_answer_archive=dialogue.NATIVE_ANSWER_ARCHIVE,
                            published_replay=None, auxiliary_manifest="shared", model="test", history_jobs=2,
                            planning=None, query_expansion=None, passage_selection=None)
            units = [("broken", "0"), ("healthy", "0"), ("next", "0")]
            data = [(case, [("s", "0", None, "user", "unavailable" if case == "broken" else case)],
                     [(index, "query", case, "test", None)]) for case, index in units]
            with (
                patch.object(dialogue, "load_omni", return_value=(answer, grade, None, None)),
                patch.object(dialogue, "open_shared_auxiliary", side_effect=lambda *a, **kw: nullcontext(Encoder())),
                patch.object(dialogue, "AsyncOpenAI", return_value=nullcontext()),
                patch.object(dialogue.getpass, "getpass", return_value=""),
                patch.object(dialogue, "ingest", side_effect=ingest),
                patch.object(dialogue, "save_history", side_effect=save_history) as saved,
            ):
                await dialogue.run(args, data, units, protocol)

            rows = json.loads(output.read_bytes())["rows"]
            self.assertEqual([(row["case"], row["index"]) for row in rows], units)
            broken, *healthy = rows
            self.assertEqual(broken["formation_error"], "RuntimeError")
            arm = broken["arms"]["configured"]
            self.assertEqual((arm["error"], arm["error_stage"]), ("RuntimeError", "recall"))
            self.assertNotIn("context_sha256", arm)
            self.assertEqual({call.args[1] for call in saved.await_args_list}, {"healthy", "next"})
            _, _, archived = read_archived_question(output, broken["case"], broken["index"], broken)
            self.assertEqual(archived["context"], {})
            for row in healthy:
                _, _, archived = read_archived_question(output, row["case"], row["index"], row)
                self.assertIn(row["case"], archived["context"]["configured"])
                self.assertIn("context_sha256", row["arms"]["configured"])
            answer.assert_not_awaited()
            grade.assert_not_awaited()

    async def test_native_answer_archive_keeps_persisted_context_and_never_requests_grades(self):
        from contextlib import nullcontext
        from hashlib import sha256
        from unittest.mock import AsyncMock, patch

        from benchmark_order import ARM_ORDER
        from best_memory.ports import EmbeddingModel
        from generation_transport import Gateway
        import omni_dialogue as dialogue
        from product_baseline import fingerprint
        from replay_omni_contexts import local_dialogue_context

        class Encoder(EmbeddingModel):
            def __init__(self):
                self.audit, self.transport_failures = [], []

            async def embed(self, texts):
                return [(1.0, 0.0)] * len(texts)

        answer, grade = AsyncMock(), AsyncMock()
        with TemporaryDirectory() as root:
            output = Path(root) / "cold" / "locomo.json"
            units = [("public", "0")]
            args = Namespace(output=output, omni=None, kind="locomo", screen="quick",
                             candidate_preset="recommended", local_archive=True, candidate_factory=None,
                             candidate_config=None, candidate_http=False, model="test", base_url=None, seed="test",
                             evidence_only=False, embedding_dir=Path(root), baseline="lexical", session_order=False,
                             evidence_plugin=None, reuse_control=None, shared_auxiliary=True, save_snapshots=True,
                             concurrency=1, budget=500, limit=10, split="dev")
            protocol = dict(profiles=["configured"], native_answer_archive=dialogue.NATIVE_ANSWER_ARCHIVE,
                            published_replay=None, auxiliary_manifest="shared", model="test",
                            planning=None, query_expansion=None, passage_selection=None, kind="locomo",
                            split="dev", questions=1, engine_commit="v1", arm_order=ARM_ORDER,
                            evaluation={"track": "configured", "commit": "v1"})
            data = [("public", [("s", "0", None, "user", "The blue ledger is in the archive.")],
                     [("0", "Where is the blue ledger?", "archive", "test", None)])]

            def bind():
                args.selection = dict(panel="locomo", units=units, units_sha256=fingerprint(units),
                                      formal=False, method="stratified", tier="quick", rotation="one")
                contract = dict(protocol)
                with patch.object(tiers.subprocess, "check_output", return_value="v1\nsdk\norder\nassembly"):
                    args.control = tiers.bind(args, contract, "lexical")
                return contract

            with (
                patch.object(dialogue, "load_omni", return_value=(answer, grade, None, None)),
                patch.object(dialogue, "open_shared_auxiliary", return_value=nullcontext(Encoder())),
                patch.object(dialogue, "AsyncOpenAI", return_value=nullcontext()),
                patch("generation_transport.Gateway", wraps=Gateway) as gateways,
                patch.object(dialogue.getpass, "getpass", return_value=""),
            ):
                await dialogue.run(args, data, units, bind())
                source = json.loads(output.read_bytes())
                review = dict(receipt_sha256=sha256(output.read_bytes()).hexdigest(),
                              candidate_assembly_sha256=fingerprint(source["candidate_assembly"]),
                              valid=0, verified_grades=0, verified_archived_contexts=1, verified_contexts=1)
                path = output.with_suffix(".native-review.json")
                path.write_text(json.dumps(review))
                args.output = Path(root) / "restored" / "locomo.json"
                args.compare_from, args.save_snapshots = output, False
                with patch.object(dialogue, "ingest", side_effect=AssertionError("Snapshot repeated ingestion")):
                    await dialogue.run(args, data, units, bind())
                path.write_text(json.dumps(dict(review, verified_archived_contexts=0)))
                with self.assertRaisesRegex(ValueError, "fully verified native"):
                    bind()

            self.assertEqual(gateways.call_count, 2)
            self.assertTrue(all(call.kwargs["measure"] for call in gateways.call_args_list))
            delivered = []
            for archive in (output, args.output):
                row, = json.loads(archive.read_bytes())["rows"]
                arm = row["arms"]["configured"]
                self.assertNotIn("correct", arm)
                delivered.append(local_dialogue_context(archive, row, arm, args.budget))
            self.assertIn("blue ledger", delivered[0])
            self.assertEqual(delivered[0], delivered[1])
            answer.assert_not_awaited()
            grade.assert_not_awaited()

    async def test_fast_and_compare_verify_cold_source_and_keep_question_isolation(self):
        from contextlib import nullcontext
        from unittest.mock import patch
        from best_memory.ports import EmbeddingModel
        from benchmark_order import ARM_ORDER
        from product_baseline import fingerprint
        import omni_dialogue as dialogue

        class Encoder(EmbeddingModel):
            def __init__(self):
                self.audit, self.transport_failures = [], []

            async def embed(self, texts):
                self.audit.extend(texts)
                return [(1.0, 0.0)] * len(texts)

        async def answer(_, client, model, context, query):
            return context, None

        async def grade(client, model, query, gold, answer, slots):
            return gold in answer

        with TemporaryDirectory() as root:
            units = [("one", "0")]
            data = [("one", [("s", "0", None, "user", "blue ledger")],
                     [("0", "ledger", "blue", "test", None)])]
            source = Path(root) / "snapshot" / "locomo.json"

            async def run(mode, model="test", sdk="sdk"):
                output = Path(root) / mode / "locomo.json"
                args = Namespace(output=output, omni=None, kind="locomo", screen="quick", split="dev",
                                 candidate_preset="recommended", candidate_config=None, candidate_factory=None,
                                 candidate_http=False, local_archive=True, evidence_only=False, shared_auxiliary=True,
                                 model=model, seed="a", baseline="lexical", base_url=None, session_order=False,
                                 embedding_dir=Path(root), concurrency=1, budget=500, limit=10, evidence_plugin=None,
                                 reuse_control=None, save_snapshots=mode == "snapshot",
                                 compare_from=source if mode.startswith("compare") else None,
                                 fast_from=source if mode == "fast" else None,
                                 selection=dict(panel="locomo", units=units, units_sha256=fingerprint(units),
                                                formal=False, method="stratified", tier="quick", rotation="one"))
                protocol = dict(kind="locomo", profiles=["lexical", "configured"], published_replay=None,
                                evaluation=dict(track="configured", commit="v1"), engine_commit="v1", seed="a",
                                arm_order=ARM_ORDER, auxiliary_manifest="test", model=model, planning=None,
                                query_expansion=None, passage_selection=None, answer_thinking=False,
                                answer_max_tokens=10, judge_thinking=False, judge_max_tokens=10)
                with patch.object(tiers.subprocess, "check_output", return_value=f"v1\n{sdk}\norder\nassembly"):
                    args.control = tiers.bind(args, protocol, "lexical")
                with (patch.object(dialogue, "load_omni", return_value=(answer, grade, None, None)),
                      patch.object(dialogue, "open_shared_auxiliary", return_value=nullcontext(Encoder())),
                      patch.object(dialogue, "AsyncOpenAI", return_value=nullcontext()),
                      patch.object(dialogue.getpass, "getpass", return_value="")):
                    await dialogue.run(args, data, units, protocol)
                result = tiers.summarize(output, "lexical", "configured")
                if mode == "snapshot":
                    output.with_suffix(".verified.json").write_text(json.dumps(result))
                row = json.loads(output.read_bytes())["rows"][0]
                self.assertEqual(result["valid"], 1)
                return result["reused"], row["arms"]["configured"]["auxiliary_audit"]

            self.assertEqual(await run("snapshot"), (0, ["blue ledger", "ledger"]))
            self.assertEqual(await run("fast"), (1, ["blue ledger", "ledger"]))
            self.assertEqual(await run("compare", sdk="changed-ranker"), (0, ["ledger"]))
            with self.assertRaises(ValueError):
                await run("fast", sdk="changed-ranker")
            with self.assertRaises(ValueError):
                await run("compare-model-change", model="changed")
            database = next((source.parent / "snapshots").rglob("vectors.sqlite3"))
            database.write_bytes(b"damaged")
            with self.assertRaises(ValueError):
                await run("compare-changed")

    async def test_pair_cache_keeps_positions_and_invalidates_on_query_change(self):
        from unittest.mock import AsyncMock
        from examples.evaluation_candidate import HistoryPairScorer

        delegate = AsyncMock()
        delegate.score.side_effect = [[.2, .8], [.1], [.9]]
        scorer = HistoryPairScorer(delegate)
        self.assertEqual(await scorer.score("x", ["a", "b", "a"]), [.2, .8, .2])
        self.assertEqual(await scorer.score("x", ["c", "a"]), [.1, .2])
        self.assertEqual(await scorer.score("y", ["a"]), [.9])
        self.assertEqual([call.args[1] for call in delegate.score.await_args_list], [["a", "b"], ["c"], ["a"]])

    def test_shared_gate_blocks_idle_probes_and_backs_off_on_disk_pressure(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from speed_policy import SpeedPolicy
        policy = SpeedPolicy.from_file(Path(__file__).with_name("speed_policy.toml"))
        self.assertEqual((policy.settings.night_start, policy.settings.night_end), (22, 9))
        shanghai = ZoneInfo("Asia/Shanghai")
        for hour, minute, expected in (
            (21, 59, "normal"),
            (22, 0, "boost"),
            (8, 59, "boost"),
            (9, 0, "normal"),
        ):
            probe = SpeedPolicy.from_file(Path(__file__).with_name("speed_policy.toml"))
            decision = probe.observe(
                cpu_busy=.1, cpu_pressure=0, available_gib=64, completed=0, elapsed=30,
                now=datetime(2026, 12, 24, hour, minute, tzinfo=shanghai),
            )
            self.assertEqual(decision.mode, expected)
        host = dict(cpu_busy=.1, cpu_pressure=0, available_gib=64, completed=8, elapsed=180)
        self.assertEqual(policy.observe(**host, saturated=False).reason, "spare_capacity")
        self.assertEqual(policy.observe(**host).reason, "probe")
        self.assertEqual(policy.observe(**host).reason, "no_gain")
        self.assertEqual(policy.observe(**host, io_pressure=.35).llm_limit, 1)

    def test_native_evidence_checks_bound_memos_receipt_and_uses_equal_literal_rules(self):
        from hashlib import sha256
        from audit_native_evidence import memos_archives, paired_literals

        with TemporaryDirectory() as root:
            path = Path(root) / "retrieval.json"
            row = {"case": "c", "index": "1", "context": "The label is blue. Atlas 24."}
            path.write_text(json.dumps({"rows": [row]}))
            digest = sha256(path.read_bytes()).hexdigest()
            receipt_protocol, bound = memos_archives([path], {digest})[digest]
            self.assertIsNone(receipt_protocol)
            history = {"quote": ("s", "quote", None, "u", "The label is blue.")}
            actual = paired_literals("the label is \n blue. Atlas 2.", bound["c", "1"]["context"],
                                     history, {"quote"}, "Atlas 2")
            self.assertEqual(actual, {"marked_both": 1, "answer_advanced_only": 1})
            path.write_text(json.dumps({"rows": [{**row, "context": "Unbound context."}]}))
            with self.assertRaisesRegex(ValueError, "Unexpected or duplicate"):
                memos_archives([path], {digest})

    def test_native_evidence_accepts_only_the_bound_scoring_snapshot(self):
        from hashlib import sha256
        from audit_native_evidence import native_rows

        with TemporaryDirectory() as root:
            directory = Path(root)
            protocol = {"kind": "locomo", "model": "test-model", "budget": 100, "limit": 20}
            native = {"protocol": dict(protocol, source_sha256="candidate", memos_receipt_sha256="retrieval",
                                       formal=False), "rows": [{}]}
            data = json.dumps(native).encode()
            (directory / "native.json").write_bytes(data)
            snapshot = {"native_sha256": sha256(data).hexdigest(), "formal": False, "attempted": 1, "valid": 1}
            proof = {"stage": "retrieval", "formal": False, "retrieval_sha256": "retrieval",
                     "scoring_snapshot": snapshot}
            verifier = directory / "verification.json"
            verifier.write_text(json.dumps(proof))
            _, checked, _ = native_rows(directory, "candidate", protocol)
            self.assertEqual(checked["receipt_sha256"], snapshot["native_sha256"])
            verifier.write_text(json.dumps(dict(proof, retrieval_sha256="other")))
            with self.assertRaisesRegex(ValueError, "mismatched native scoring snapshot"):
                native_rows(directory, "candidate", protocol)

    def test_native_evidence_rejects_combining_different_judge_settings(self):
        from hashlib import sha256
        from audit_native_evidence import run

        with TemporaryDirectory() as root:
            root = Path(root)
            dataset, source = root / "dataset.json", root / "candidate.json"
            dataset.write_text("[]")
            protocol = {"kind": "longmemeval-s", "model": "test-model", "budget": 160, "limit": 10}
            source.write_text(json.dumps({"protocol": {
                **protocol, "split": "dev", "screening": {"formal": False, "units": []},
                "profiles": ["configured"], "dataset": sha256(dataset.read_bytes()).hexdigest(),
            }, "rows": []}))
            source_sha = sha256(source.read_bytes()).hexdigest()
            shards = []
            for judge_limit in (512, 256):
                directory = root / str(judge_limit)
                directory.mkdir()
                native = json.dumps({"protocol": {**protocol, "formal": False, "source_sha256": source_sha,
                                                  "judge_max_tokens": judge_limit}, "rows": []}).encode()
                (directory / "native.json").write_bytes(native)
                (directory / "verification.json").write_text(json.dumps({
                    "receipt_sha256": sha256(native).hexdigest(), "attempted": 0, "valid": 0,
                }))
                shards.append(directory)
            with self.assertRaisesRegex(ValueError, "scoring contract changed: judge_max_tokens"):
                run(source, dataset, shards)

    async def test_unhealthy_worker_skips_write_and_repeated_missing_rerank_pauses_only_its_slot(self):
        from time import monotonic
        from unittest.mock import AsyncMock, Mock, patch

        from adaptive_evaluation import Worker, dispatch
        from generation_gate import GenerationGate
        from qdrant_readiness import QdrantNotReady

        with TemporaryDirectory() as root:
            gate = GenerationGate(root)
            workers = [Worker(str(i), Path(root) / str(i), 9000 + i) for i in range(3)]
            admission = Mock(last_at=monotonic())
            admission.refresh.return_value = 1
            handled = []

            async def run(worker, item):
                handled.append((worker.url, item))
                return (False, "missing_rerank") if worker == workers[1] else (True, None)

            snapshot = AsyncMock(side_effect=lambda port: {"error": "timeout"} if port == 9000
                                 else {"collections": []})
            with patch("adaptive_evaluation.collection_snapshot", snapshot):
                await dispatch(workers, range(5), gate, admission, run)
                self.assertEqual(handled, [("1", 0), ("2", 1), ("1", 2), ("2", 3), ("2", 4)])
                with self.assertRaises(QdrantNotReady):
                    await dispatch(workers[:1], [5], gate, admission, run)

    async def test_worker_pool_follows_existing_gate_without_taking_control(self):
        from fcntl import LOCK_EX, flock
        from unittest.mock import AsyncMock

        from adaptive_evaluation import Admission, Worker, dispatch
        from generation_gate import GenerationGate

        with TemporaryDirectory() as root:
            root = Path(root)
            gate = GenerationGate(root / "gate")
            gate.set_limit(8)
            policy = Path(__file__).with_name("speed_policy.toml")
            worker = Worker("worker", root / "model.jsonl")
            operation = AsyncMock(return_value=(True, None))
            admission = Admission(policy, gate, root / "schedule.jsonl", follow_gate=True)
            with (gate.directory / "controller.lock").open("a+b") as controller:
                flock(controller, LOCK_EX)
                await dispatch((worker,), (1, 2), gate, admission, operation, follow_gate=True)
            self.assertEqual(operation.await_count, 2)
            self.assertEqual((gate.directory / "limit").read_text(), "8\n")

    async def test_downgrade_waits_for_existing_slots_before_admitting_a_new_request(self):
        import asyncio
        from tempfile import TemporaryDirectory

        from generation_gate import GenerationGate

        with TemporaryDirectory() as directory:
            gate = GenerationGate(directory)
            gate.set_limit(2)
            first, second = gate.request_async(), GenerationGate(directory).request_async()
            await first.__aenter__()
            await second.__aenter__()
            gate.set_limit(1)
            queued = gate.request_async()
            waiting = asyncio.create_task(queued.__aenter__())
            try:
                await first.__aexit__(None, None, None)
                await asyncio.sleep(0.13)
                self.assertFalse(waiting.done())
            finally:
                await second.__aexit__(None, None, None)
                await asyncio.wait_for(waiting, timeout=2)
                await queued.__aexit__(None, None, None)
            self.assertEqual(len(gate.metrics.read_text().splitlines()), 3)


    async def test_async_admission_does_not_let_a_new_request_pass_a_queued_one(self):
        from generation_gate import GenerationGate

        async def run(name):
            async with gate.request_async():
                admitted.append(name)

        with TemporaryDirectory() as directory:
            gate = GenerationGate(directory)
            gate.set_limit(1)
            admitted = []
            async with gate.request_async():
                cancelled = asyncio.create_task(run("cancelled"))
                await asyncio.sleep(0)
                oldest = asyncio.create_task(run("oldest"))
                await asyncio.sleep(0)
                cancelled.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await cancelled
                await asyncio.sleep(0)
            await asyncio.wait_for(asyncio.gather(run("new"), oldest), 2)
            self.assertEqual(admitted, ["oldest", "new"])

    async def test_admission_timeout_does_not_consume_or_leak_a_slot(self):
        from generation_gate import GenerationGate

        with TemporaryDirectory() as directory:
            shared = GenerationGate(directory)
            shared.set_limit(1)
            bounded = GenerationGate(directory, max_wait_seconds=0.02)

            with shared.request():
                with self.assertRaises(TimeoutError):
                    with bounded.request():
                        self.fail("saturated sync gate admitted another request")
                with self.assertRaises(TimeoutError):
                    async with bounded.request_async():
                        self.fail("saturated async gate admitted another request")
                self.assertFalse(shared.metrics.exists())

            async with bounded.request_async():
                await asyncio.sleep(0.03)
            with bounded.request():
                pass
            self.assertEqual(len(shared.metrics.read_text().splitlines()), 3)


class CandidateFormationRetryTests(unittest.IsolatedAsyncioTestCase):
    def test_shared_auxiliary_counts_require_confirmed_client_delivery(self):
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from omni_persona_matched_memos import matched_calls

        spec = AuxiliaryModels.load(DEFAULT_PATH)
        answered = {"verified_response": True}
        model_audit = {"configured": [answered], "memos-oss": {"formation": [answered], "answer": [answered]}}
        received = [
            {"role": "embedding", "requested_model": spec.embedding_model,
             "response_model": spec.embedding_response_model, "rows": 1},
            {"role": "rerank", "requested_model": spec.reranker_model, "response_model": None, "rows": 1},
        ]
        usage = {"configured": received, "memos-oss": received}
        failed = {**usage, "memos-oss": [*received, {"role": "embedding", "verified_response": False}]}
        self.assertFalse(matched_calls({"valid": 1}, model_audit, failed, spec))
        self.assertTrue(matched_calls({"valid": 1}, model_audit, usage, spec))

    async def test_auxiliary_retries_same_body_after_disconnect_and_requires_valid_response(self):
        from unittest.mock import AsyncMock, patch

        import httpx
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH, SharedAuxiliaryModels

        spec = AuxiliaryModels.load(DEFAULT_PATH)
        requests = []
        vector = [1.0] * spec.dimensions

        def handle(req):
            requests.append(req.content)
            if len(requests) == 1:
                raise httpx.RemoteProtocolError("disconnected", request=req)
            body = {"model": spec.embedding_response_model, "data": [{"index": 0, "embedding": vector}]}
            return httpx.Response(200, json=body)

        async with httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(handle)) as client:
            models = SharedAuxiliaryModels(client, spec, retry_transport=True)
            with patch("auxiliary_models.sleep", AsyncMock()):
                self.assertEqual(await models.embed(["same passage"]), [vector])
            self.assertEqual(requests, [requests[0]] * 2)
            self.assertEqual(spec.verified_roles(models.audit), {"embedding"})
            self.assertEqual(models.audit[0]["first_transport_error"], "RemoteProtocolError")

    async def test_unreceived_auxiliary_batch_has_diagnostics_and_no_success_receipt(self):
        import httpx

        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH, SharedAuxiliaryModels

        def timeout(request):
            raise httpx.ReadTimeout("timed out", request=request)

        spec = AuxiliaryModels.load(DEFAULT_PATH)
        async with httpx.AsyncClient(base_url="http://test", transport=httpx.MockTransport(timeout)) as client:
            models = SharedAuxiliaryModels(client, spec)
            with self.assertLogs("auxiliary_models", level="WARNING") as log:
                with self.assertRaises(httpx.ReadTimeout):
                    await models.embed(["private passage", "other private passage"])
            self.assertFalse(models.audit)
            failure, = models.transport_failures
            self.assertEqual((failure["operation"], failure["rows"], failure["error"], failure["transport_attempts"]),
                             ("embeddings", 2, "ReadTimeout", 1))
            self.assertNotIn("private passage", str(failure) + str(log.output))

    def test_shared_auxiliary_transport_recovery_is_bounded(self):
        from unittest.mock import Mock, patch

        import httpx
        from requests import ReadTimeout

        from auxiliary_models import TRANSPORT_ERRORS, receive_auxiliary

        request = {"model": "shared", "input": ["same input"]}
        with patch("auxiliary_models.blocking_sleep"):
            send = Mock(side_effect=[ReadTimeout(), "received"])
            result, receipt = receive_auxiliary(send, ReadTimeout, "embeddings", request, retry_transport=True)
            self.assertEqual((result, send.call_count), ("received", 2))
            self.assertEqual(receipt["first_transport_error"], "ReadTimeout")
            broken = Mock(side_effect=ReadTimeout)
            with self.assertRaises(ReadTimeout):
                receive_auxiliary(broken, ReadTimeout, "embeddings", request, retry_transport=True)
            self.assertEqual(broken.call_count, 2)
            refused = Mock(side_effect=ValueError("Unexpected embedding dimensions"))
            with self.assertRaises(ValueError):
                receive_auxiliary(refused, TRANSPORT_ERRORS, "embeddings", request, retry_transport=True)
            refused.assert_called_once()
            dropped = Mock(side_effect=[httpx.RemoteProtocolError("disconnected"), "received"])
            _, attempt = receive_auxiliary(dropped, TRANSPORT_ERRORS, "embeddings", request, retry_transport=True)
            self.assertEqual(attempt["request_sha256"], receipt["request_sha256"])
            self.assertEqual(attempt["first_transport_error"], "RemoteProtocolError")

    def test_hy_memory_retries_identical_reranking_requests(self):
        from unittest.mock import patch

        import httpx
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from hy_memory_travel import HyModels

        spec = AuxiliaryModels.load(DEFAULT_PATH)
        requests = []

        def handle(req):
            requests.append(req.content)
            if len(requests) == 1:
                raise httpx.ReadTimeout("timed out", request=req)
            return httpx.Response(200, json={"results": [{"index": 0, "relevance_score": 0.5}]})

        with httpx.Client(base_url=spec.base_url, transport=httpx.MockTransport(handle)) as client:
            model = HyModels(client, spec)
            with patch("hy_memory_travel.sleep"):
                self.assertEqual(model.score("query", ["text"]), [0.5])
            self.assertEqual(requests, [requests[0]] * 2)
            self.assertEqual(spec.verified_roles(model.audit), {"rerank"})
            self.assertEqual(model.audit[0]["first_transport_error"], "ReadTimeout")

    def test_auxiliary_contract_distinguishes_embedding_alias_from_rerank_identity(self):
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH

        spec = AuxiliaryModels.load(DEFAULT_PATH)
        vector = [1.0] * spec.dimensions
        self.assertEqual(spec.embeddings({"model": spec.embedding_response_model,
                                         "data": [{"index": 0, "embedding": vector}]}, 1), [vector])
        with self.assertRaises(ValueError):
            spec.embeddings({"model": spec.embedding_model, "data": [{"index": 0, "embedding": vector}]}, 1)
        self.assertEqual(spec.scores({"results": [{"index": 0, "relevance_score": .5}]}, 1), [.5])
        with self.assertRaises(ValueError):
            spec.scores({"model": "different", "results": [{"index": 0, "relevance_score": .5}]}, 1)

    def test_gateway_failure_requires_a_later_verified_response_to_the_same_request(self):
        from omni_persona_matched_memos import GATEWAY_AUDIT, verified_gateway_calls

        timeout = {"request_sha256": "one", "verified_response": False, "retryable_transport": True}
        valid = {"request_sha256": "one", "verified_response": True}
        self.assertTrue(verified_gateway_calls([timeout, valid], GATEWAY_AUDIT))
        self.assertFalse(verified_gateway_calls([timeout, {**valid, "request_sha256": "two"}], GATEWAY_AUDIT))
        self.assertFalse(verified_gateway_calls([valid, timeout], GATEWAY_AUDIT))
        self.assertFalse(verified_gateway_calls([{**timeout, "response_model": "wrong"}, valid], GATEWAY_AUDIT))
        self.assertFalse(verified_gateway_calls([timeout, valid], None))
        first = {**timeout, "operation_id": "a"}
        self.assertTrue(verified_gateway_calls([first, {**valid, "operation_id": "a"}], GATEWAY_AUDIT))
        self.assertFalse(verified_gateway_calls([first, {**valid, "operation_id": "b"}], GATEWAY_AUDIT))


    async def test_matched_gateway_rejects_a_different_response_model(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock

        from omni_persona_matched_memos import Gateway

        create = AsyncMock(return_value=SimpleNamespace(model="another-model"))
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        gateway = Gateway(client, "qwen-27b")
        with self.assertRaisesRegex(ValueError, "response model"):
            await gateway.create(model="qwen-27b", temperature=0, max_tokens=2048,
                                 extra_body={"chat_template_kwargs": {"enable_thinking": False}})
        self.assertEqual(create.await_args.kwargs["top_p"], 1)
        self.assertFalse(gateway.audit[0]["verified_response"])

    async def test_retries_gateway_timeout_without_repeating_a_permanent_error(self):
        from unittest.mock import AsyncMock, patch
        from httpx import Request, Response
        from openai import APIStatusError
        from best_memory.openai_model import OpenAIModel
        from configured_candidate import MeasuredModel

        request = Request("POST", "https://model.invalid/v1/chat/completions")
        timeout = APIStatusError("Gateway timeout", response=Response(504, request=request), body=None)
        rejected = APIStatusError("Unauthorized", response=Response(401, request=request), body=None)
        model = MeasuredModel(None, "model")
        operation = AsyncMock(side_effect=[timeout, ("verified", "stop"), rejected])
        backoff = AsyncMock()
        with patch.object(OpenAIModel, "_complete", operation), patch("configured_candidate.asyncio.sleep", backoff):
            self.assertEqual(await model.complete("system", "source"), "verified")
            with self.assertRaises(APIStatusError) as caught:
                await model.complete("system", "source")
        self.assertIs(caught.exception, rejected)
        self.assertEqual(model.calls, 3)
        backoff.assert_awaited_once_with(1)

    async def test_configured_ts_host_retries_truncated_json_with_the_frozen_limit(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        import configured_candidate as candidate

        def completion(content, reason):
            return SimpleNamespace(model="model", choices=[
                SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=reason),
            ])

        create = AsyncMock(side_effect=[completion('{"items":', "length"), completion('{"items":[]}', "stop")])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        args = Namespace(candidate_preset="advanced", candidate_factory=None, candidate_config=None,
                         candidate_runtime="ts", local_archive=True, model="model", candidate_json_retry_max_tokens=4096)
        with (TemporaryDirectory() as directory, patch("ts_candidate.TsBestMemoryApp") as adapter,
              patch.object(candidate, "active_freeze", return_value=None)):
            async with candidate.open_candidate(args, candidate.request(args), None, client,
                                                storage_root=Path(directory)) as (_, model, _):
                self.assertIs(model, adapter.call_args.kwargs["model"])
                self.assertEqual(await model.complete_json("system", "source", schema={"type": "object"}),
                                 {"items": []})
                self.assertEqual(model.calls, 2)

        first, second = (dict(call.kwargs) for call in create.await_args_list)
        self.assertEqual((first.pop("max_tokens"), second.pop("max_tokens")), (candidate.FORMATION_MAX_TOKENS, 4096))
        self.assertEqual(first, second)


class CompleteAdvancedTests(unittest.IsolatedAsyncioTestCase):
    async def test_counterparts_retains_unverified_recall_in_the_planned_denominator(self):
        from unittest.mock import AsyncMock, Mock, patch

        import score_counterparts as runner

        with TemporaryDirectory() as directory:
            root = Path(directory)
            keys = [("public", "0"), ("public", "1")]
            rows = [{"case": case, "index": index, "arms": {
                "configured": {"recall_ms": 12.0, "auxiliary_audit": []},
            }} for case, index in keys]
            source, dataset = root / "candidate.json", root / "dataset.json"
            source.write_text(json.dumps({"rows": rows, "protocol": {"screening": {
                "all_development_histories": True, "units": keys,
            }}}))
            dataset.write_text(json.dumps([{"sample_id": "public"}]))
            args = Namespace(source=source, dataset=dataset, generation_gate=root / "gate", control=[root],
                             reuse_advanced_from=None, omni=root, audit_only=False, prepare_only=True,
                             output=root / "prepared")
            prepared = {key: ((key[1], "official question"), None) for key in keys}
            protocol = {"seed": "frozen", "budget": 200}
            models = Mock()
            models.verify_receipts.return_value = True
            with (patch.object(runner, "frozen_inputs", AsyncMock(return_value=(
                      prepared, {}, protocol, models, {}, "host"))),
                  patch.object(runner, "read_control", return_value=(
                      {key: ("competitor evidence", 5.0) for key in keys}, {"case": "public"})),
                  patch.object(runner, "frozen_rows", return_value=rows),
                  patch.object(runner, "verified_candidate_dialogue_context", side_effect=[None, "candidate text"]),
                  patch.object(runner, "load_omni"), patch.object(runner, "run", AsyncMock()) as live):
                self.assertEqual(await runner.main(args), 0)
                live.assert_not_awaited()
            saved = json.loads((args.output / "plan.json").read_bytes())
            trace = json.loads((args.output / "contexts.json").read_bytes())
            self.assertEqual(saved["count"], 2)
            self.assertEqual(saved["retrieval_excluded"], [
                {"case": "public", "index": "0", "reason": "unverified_candidate_delivery"},
            ])
            self.assertEqual([row["unit"] for row in trace], [["public", "1"]])

    async def test_replays_facts_after_the_formation_model_hits_its_output_limit(self):
        from unittest.mock import AsyncMock

        from agentmemorybench_adapter import ReplayableFormationModel
        from best_memory import AccessContext, Source, SourceRef, SpaceRef, WaitFor
        from best_memory.ports import EmbeddingModel, Model, ModelOutputLimitError
        from examples.evaluation_candidate import complete_advanced

        space = SpaceRef("tenant", "trajectory")
        access = AccessContext("tenant", "person", {space}, {space})
        sources = [
            Source(SourceRef(space, "inline", subject, "1"), {}, "tool", None, f"{subject} is inside the cabinet.")
            for subject in ("Atlas", "Orion")
        ]
        model = AsyncMock(spec=Model)
        model.complete_json.side_effect = [
            ModelOutputLimitError("Partial response must not be archived"),
            *({"facts": [{"subject": src.ref.source_id, "predicate": "is inside", "value": "cabinet",
                          "quote": src.text}]} for src in sources),
        ]

        async def form_facts(formation):
            async with complete_advanced(embedding=AsyncMock(spec=EmbeddingModel), model=formation,
                                         config_file=None) as app:
                await app.engine.observe(access, space, sources, wait_for=WaitFor.ACCEPTED)
                receipts = await app.engine.run_processor(access, space, "fact_formation")
                return [(await app.engine.store.record(receipt.ref)).sources for receipt in receipts]

        recorded = ReplayableFormationModel(model, ())
        recorded.finish_replay()
        citations = await form_facts(recorded)
        self.assertCountEqual(citations, [(src.ref,) for src in sources])
        self.assertEqual(len(recorded.records), 3)
        self.assertEqual(recorded.records[0].keys(), {"request_sha", "error"})

        replay = ReplayableFormationModel(None, recorded.records)
        self.assertEqual(await form_facts(replay), citations)
        replay.finish_replay()

    async def test_forms_a_cited_fact_from_a_trajectory_without_an_event_time(self):
        from unittest.mock import AsyncMock

        from best_memory import AccessContext, Source, SourceRef, SpaceRef, WaitFor
        from best_memory.ports import EmbeddingModel, Model
        from examples.evaluation_candidate import complete_advanced

        embedding = AsyncMock(spec=EmbeddingModel)
        model = AsyncMock(spec=Model)
        text = "Atlas is inside the cabinet."
        model.complete_json.return_value = {"facts": [{
            "subject": "Atlas", "predicate": "is inside", "value": "cabinet", "quote": text,
        }]}
        space = SpaceRef("tenant", "trajectory")
        access = AccessContext("tenant", "person", {space}, {space})
        source = Source(SourceRef(space, "inline", "observation", "1"), {}, "tool", None, text)
        async with complete_advanced(embedding=embedding, model=model, config_file=None) as app:
            await app.engine.observe(access, space, [source], wait_for=WaitFor.ACCEPTED)
            receipt, = await app.engine.run_processor(access, space, "fact_formation")
            record = await app.engine.store.record(receipt.ref)
            self.assertEqual(record.sources, (source.ref,))
            self.assertIsNone(record.effective_from)
            self.assertEqual(record.claims[0].value, "cabinet")


class ArenaBackgroundTests(unittest.IsolatedAsyncioTestCase):
    async def test_pending_formation_delivers_short_source_and_exact_long_excerpt(self):
        from unittest.mock import AsyncMock, patch

        from best_memory.ports import EmbeddingModel, Model
        from configured_candidate import background_generation, request
        from memoryarena_backend import ArenaMemory

        class FixedEmbedding(EmbeddingModel):
            async def embed(self, texts):
                return [(1.0, 0.0) for _ in texts]

        in_flight = asyncio.Event()
        cancelled = asyncio.Event()
        model = AsyncMock(spec=Model)
        model.calls = model.background_calls = model.background_received = 0

        async def form(*args, **kwargs):
            self.assertTrue(background_generation.get())
            model.calls += 1
            model.background_calls += 1
            in_flight.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        model.complete_json.side_effect = form
        config = Path(__file__).resolve().parents[1] / "examples/configs/complete_background.toml"
        with TemporaryDirectory() as directory, patch("configured_candidate.MeasuredModel", return_value=model):
            args = Namespace(candidate_preset=None, candidate_factory="examples.evaluation_candidate:complete_advanced",
                             candidate_config=config, local_archive=True, output=Path(directory) / "travel.json",
                             model="test")
            deliveries = []
            memory = ArenaMemory("history", FixedEmbedding(), 2_000, 20, assembly=(args, request(args), None),
                                 background=True, deliveries=deliveries)
            await memory.start()
            try:
                async with asyncio.timeout(3):
                    # 跳过模型重排只为模拟前台通过已提交原文回答，保留其余真实召回和调度。
                    from best_memory.plugins.retrieval.ranking import BudgetRanker
                    memory.engine.recall_strategy.ranker = BudgetRanker()
                    await memory.add("Open the existing ledger.")
                    await in_flight.wait()
                    long_source = "the account ledger " + "detail " * 8_000
                    await memory.add(long_source)
                    await memory.wrap_user_prompt("ledger")
                    question, = (memory.archive_directory / "questions").glob("*.json")
                    archive = json.loads(question.read_bytes())
                    delivered = archive["evidence"]
                    self.assertEqual({e["ref"]["source_id"] for e in delivered}, {"0", "1"})
                    excerpt, = [e for e in delivered if e["ref"]["source_id"] == "1"]
                    span, = excerpt["spans"]
                    quote = long_source[span["start_char"]:span["end_char"]]
                    self.assertEqual(len(quote), 1600)
                    self.assertCountEqual(archive["context"].splitlines(), ["Open the existing ledger.", quote])
                    step, = deliveries
                    self.assertEqual((step["formation_calls"], step["recall_calls"]), (0, 0))
                    background = step["background_before_recall"]
                    self.assertGreaterEqual(background["model_attempts"], 1)
                    self.assertEqual(background["consumers"]["fact_formation"]["offset"], 0)
            finally:
                await asyncio.wait_for(memory.close(), 3)
            self.assertTrue(cancelled.is_set())
            saved = json.loads((memory.archive_directory / "background-before-close.json").read_bytes())
            self.assertEqual(saved["model_received"], 0)
            self.assertGreater(saved["source_seq"], 0)


class NativeDialogueArchiveTests(unittest.IsolatedAsyncioTestCase):
    async def test_locomo_prefetch_selects_whole_histories_before_candidate_completion(self):
        from dataclasses import asdict
        from unittest.mock import patch

        from answer_dialogue_memos import frozen_inputs
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from benchmark_order import ARM_ORDER, hash_key
        from configured_candidate import CONFIGURED
        from omni_dialogue import all_development_dialogues, digest
        from product_baseline import MODEL, fingerprint

        seed = "best-memory-omni-v1"
        cases = sorted((f"history-{i}" for i in range(5)), key=lambda case: hash_key(seed, case))
        # The reserved history would fail ingestion if it were ever selected.
        public = [{"sample_id": cases[0]}]
        public.extend({"sample_id": case, "conversation": {}, "qa": [
            {"question": "Where?", "answer": "West", "category": 1},
            {"question": "When?", "answer": "Later", "category": 2},
        ]} for case in cases[1:])
        data, units, isolation = all_development_dialogues(public, seed)
        features = {(case, index): (category, 0, len(question)) for case, _, questions in data
                    for index, question, _, category, _ in questions}
        screen = Namespace(screen="dev-pool", rotation="locomo-prefetch", all_development_histories=True)
        tiers.sample(screen, "locomo", [(unit, *features[unit]) for unit in units])
        expected_case = list(dict.fromkeys(case for case, _ in units))[1]
        expected = [unit for unit in units if unit[0] == expected_case]

        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = Namespace(source=root / "source.json", dataset=root / "dataset.json", panels=root / "panel.json",
                             auxiliary_config=DEFAULT_PATH, count=len(expected), answer_jobs=1, history_offset=1)
            args.dataset.write_text(json.dumps(public))
            args.panels.write_text(json.dumps({
                "kind": "locomo", "seed": seed, "dataset_sha256": digest(args.dataset),
                "panels": {"dev": units}, "evidence_isolation": isolation,
            }))
            manifest = root / "auxiliary" / "manifest.json"
            manifest.parent.mkdir()
            manifest.write_text(json.dumps({"configuration": asdict(AuxiliaryModels.load(DEFAULT_PATH))}))
            protocol = dict(kind="locomo", split="dev", model=MODEL, profiles=[CONFIGURED], arm_order=ARM_ORDER,
                            questions=len(units), native_answer_archive="frozen", screening=screen.selection,
                            evidence_isolation=isolation, panel=digest(args.panels), dataset=digest(args.dataset),
                            seed=seed, budget=1000, limit=10, answer_thinking=False, judge_thinking=False,
                            answer_max_tokens=512, judge_max_tokens=512, omni_commit="fixture",
                            base_url="https://example.invalid", evaluation={"config_sha256": "sdk"},
                            environment={"host": "fixture"})
            args.source.write_text(json.dumps({"protocol": protocol, "rows": []}))
            with patch("answer_dialogue_memos.verify_shared_models"):
                prepared, histories, scoring, *_ = await frozen_inputs(args, prefetch=True)
                self.assertEqual(list(prepared), expected)
                self.assertEqual(list(histories), [expected_case])
                self.assertEqual(scoring["history_offset"], 1)
                self.assertEqual(scoring["selected_units_sha256"], fingerprint(expected))
                self.assertEqual(scoring["frozen_candidate_protocol_sha256"], fingerprint(protocol))
                args.count = 1
                with self.assertRaisesRegex(ValueError, "split a frozen history"):
                    await frozen_inputs(args, prefetch=True)

    async def test_longmem_prefetch_replays_the_public_draw_before_a_candidate_has_rows(self):
        from dataclasses import asdict
        from unittest.mock import patch

        from answer_dialogue_memos import frozen_inputs
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from benchmark_order import ARM_ORDER
        from configured_candidate import CONFIGURED
        from omni_dialogue import cases, digest
        from product_baseline import MODEL, fingerprint

        size = tiers.TIERS["dev-pool"]["longmemeval-s"]
        examples = [
            {"question_id": str(i), "question": "Where?", "answer": "Home", "question_type": "location",
             "question_date": "2025/01/02 (Thu) 12:00", "haystack_session_ids": ["session"],
             "haystack_dates": ["2025/01/01 (Wed) 12:00"],
             "haystack_sessions": [[{"role": "user", "content": "I am home."}]]}
            for i in range(size + 1)
        ]
        kind = "longmemeval-s"
        data = list(cases(kind, examples))
        population = [((case, group[0][0]), group[0][3], len(history[0][-1]), len(group[0][1]))
                      for case, history, group in data]
        sample = Namespace(screen="dev-pool", rotation="longmem-prefetch", development_prefix=2)
        planned = tiers.sample(sample, kind, population[:size])
        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = Namespace(source=root / "source.json", dataset=root / "dataset.json", panels=root / "panel.json",
                             auxiliary_config=DEFAULT_PATH, count=len(planned), answer_jobs=1)
            args.dataset.write_text(json.dumps(examples))
            args.panels.write_text(json.dumps({
                "kind": kind, "seed": "fixed", "dataset_sha256": digest(args.dataset),
                "panels": {"dev": [unit for unit, *_ in population[:size]], "holdout": [population[-1][0]]},
            }))
            manifest = root / "auxiliary" / "manifest.json"
            manifest.parent.mkdir()
            manifest.write_text(json.dumps({"configuration": asdict(AuxiliaryModels.load(DEFAULT_PATH))}))
            protocol = dict(kind=kind, split="dev", model=MODEL, profiles=[CONFIGURED], arm_order=ARM_ORDER,
                            questions=len(planned), native_answer_archive="frozen", screening=sample.selection,
                            panel=digest(args.panels), dataset=digest(args.dataset), seed="fixed", budget=1000,
                            limit=10, answer_thinking=True, judge_thinking=False, answer_max_tokens=512,
                            judge_max_tokens=512, omni_commit="fixture", base_url="https://example.invalid",
                            evaluation={"config_sha256": "sdk"}, environment={"host": "fixture"})
            args.source.write_text(json.dumps({"protocol": protocol, "rows": []}))
            # 此用例只验证前置检索的题单边界，辅助模型契约由已有原生测试覆盖。
            with patch("answer_dialogue_memos.verify_shared_models"):
                prepared, histories, scoring, *_ = await frozen_inputs(args, prefetch=True)
                self.assertEqual(list(prepared), planned)
                self.assertEqual([group[0][0] for group in histories.values()], ["session:0"] * len(planned))
                self.assertEqual(scoring["frozen_candidate_protocol_sha256"], fingerprint(protocol))
                changed = [planned[0], population[-1][0]]
                protocol["screening"] = dict(sample.selection, units=changed, units_sha256=fingerprint(changed))
                args.source.write_text(json.dumps({"protocol": protocol, "rows": []}))
                with self.assertRaisesRegex(ValueError, "Development draw differs"):
                    await frozen_inputs(args, prefetch=True)

                protocol["screening"] = sample.selection
                protocol.pop("native_answer_archive")
                rows = [{"case": case, "index": index, "arms": {CONFIGURED: {}}} for case, index in planned]
                args.source.write_text(json.dumps({"protocol": protocol, "rows": rows}))
                args.omni, args.published_archive = root, None
                args.count, args.history_offset = 1, 1
                with (patch("answer_dialogue_memos.check_arm_order"), patch("answer_dialogue_memos.replay_rows"),
                      patch("answer_dialogue_memos.verified_candidate_dialogue_context", return_value="verified")):
                    prepared, histories, scoring, *_ = await frozen_inputs(args)
                    self.assertEqual(list(prepared), planned[1:])
                    self.assertEqual(list(histories), [planned[1][0]])
                    self.assertEqual(scoring["selected_units_sha256"], fingerprint(planned[1:]))
                    args.count = 2
                    with self.assertRaisesRegex(ValueError, "slice exceeds"):
                        await frozen_inputs(args)
                    extra = (planned[-1][0], "more")
                    protocol["screening"] = dict(sample.selection, units=(*planned, extra))
                    rows.append({"case": extra[0], "index": extra[1], "arms": {CONFIGURED: {}}})
                    args.source.write_text(json.dumps({"protocol": protocol, "rows": rows}))
                    args.count = 1
                    with self.assertRaisesRegex(ValueError, "split a frozen history"):
                        await frozen_inputs(args)
                    first_extra = (planned[0][0], "more")
                    protocol["screening"] = dict(sample.selection, units=(*planned, first_extra))
                    rows[-1] = {"case": first_extra[0], "index": first_extra[1], "arms": {CONFIGURED: {}}}
                    args.source.write_text(json.dumps({"protocol": protocol, "rows": rows}))
                    args.count, args.history_offset = 2, 0
                    interleaved_data = [(case, history, [*group, ('more', *group[0][1:])]
                                         if case == first_extra[0] else group)
                                        for case, history, group in data]
                    with patch("answer_dialogue_memos.cases", return_value=interleaved_data):
                        prepared, histories, scoring, *_ = await frozen_inputs(args)
                        del args.history_offset
                        prefix, _, prefix_protocol, *_ = await frozen_inputs(args)
                    self.assertEqual(list(prepared), [planned[0], first_extra])
                    self.assertEqual(list(histories), [planned[0][0]])
                    self.assertEqual(scoring['history_offset'], 0)
                    self.assertEqual(scoring['selected_units_sha256'], fingerprint([planned[0], first_extra]))
                    self.assertEqual(list(prefix), planned)
                    self.assertNotIn("history_offset", prefix_protocol)
                    self.assertNotIn("selected_units_sha256", prefix_protocol)

    async def test_committed_dialogue_reuses_only_same_graded_arms_and_needs_no_client_for_a_full_hit(self):
        from hashlib import sha256
        from unittest.mock import AsyncMock, patch

        from answer_dialogue_limit import run
        from compare_committed_dialogue import ARMS
        from paired_round_report import paired
        from product_baseline import fingerprint
        from score_committed_dialogue import unchanged_answers

        endpoint = "https://example.invalid"
        protocol = {"kind": "locomo", "advanced_configuration": "new", "model": "fixed", "formal": False,
                    "archive_mode": "closed-development-histories-v1", "concurrency": 1,
                    "shared_gateway": True, "expected_endpoint_sha256": fingerprint(endpoint), "budget": 48_000,
                    "driver_sha256": "current-entry"}
        memos, configured = ARMS
        prior = {**protocol, "advanced_configuration": "old", "concurrency": 4, "driver_sha256": "past-entry",
                 "endpoint_sha256": fingerprint(endpoint)}
        key = ("history", 0)
        contexts = {memos: "earlier speaker", configured: "later speaker"}
        arms = {name: {"context_sha256": sha256(content.encode()).hexdigest(),
                       "answer_exchange": {}, "answer": "same", "correct": True}
                for name, content in contexts.items()}
        rows = [{"case": key[0], "index": key[1], "arm_order": list(contexts), "arms": arms}]
        original = json.dumps({"protocol": prior, "rows": rows}).encode()
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "native.json").write_bytes(original)
            (root / "verification.json").write_text(json.dumps({
                "formal": False, "receipt_sha256": sha256(original).hexdigest(), **paired(rows, *ARMS),
            }))
            prepared = [(key, (0, "when", "date", [], None), contexts, arms)]
            current = {**arms, configured: {"context_sha256": sha256(b"new context").hexdigest()}}
            reused, plan = unchanged_answers(root, [(key, prepared[0][1], contexts, current)], protocol)
            self.assertEqual(reused, {key: {memos: arms[memos]}})
            self.assertEqual(plan["fully_reused"], 0)
            with self.assertRaisesRegex(ValueError, "same native scoring protocol"):
                unchanged_answers(root, prepared, dict(protocol, budget=47_999))

            reused, plan = unchanged_answers(root, prepared, protocol)
            self.assertEqual(plan["fully_reused"], 1)
            output = root / "output.json"
            with patch("answer_dialogue_limit.verify_grade", new_callable=AsyncMock) as verify, \
                    patch("answer_dialogue_limit.AsyncOpenAI", side_effect=AssertionError("offline")):
                await run(output, prepared, protocol, (None,) * 4, endpoint, reused=reused)
            self.assertEqual(verify.await_count, 2)
            self.assertEqual(list(json.loads(output.read_bytes())["rows"][0]["arms"].values()),
                             [dict(arms[name], reused_answer=True) for name in contexts])

    async def test_dialogue_snapshot_counts_only_receipts_reused_in_audited_rows(self):
        from unittest.mock import AsyncMock, patch

        from answer_dialogue_limit import audit_record

        key = ("history", 1)
        contexts = {"original": "earlier evidence", "candidate": "revised evidence"}
        stored = {"context_sha256": "before", "correct": True, "answer": "June",
                  "answer_exchange": "saved", "answer_calls": 2}
        current = {"context_sha256": "after", "correct": True, "answer": "June",
                   "answer_exchange": "current", "answer_calls": 1}
        prepared = [(key, (1, "when", "date", [], None), contexts, {"original": stored, "candidate": current})]
        protocol = {"kind": "locomo", "formal": False}
        record = {
            "protocol": dict(protocol, endpoint_sha256="a" * 64), "elapsed_seconds": 1,
            "rows": [{"case": key[0], "index": key[1], "arm_order": list(contexts),
                      "arms": {"original": dict(stored, reused_answer=True), "candidate": current}}],
        }
        reusable = {key: {"original": stored}, ("history", 2): {"original": stored}}
        with patch("answer_dialogue_limit.verify_grade", new_callable=AsyncMock):
            proof = await audit_record(record, prepared, protocol, (None,) * 4,
                                       profiles=tuple(contexts), reused=reusable)
        self.assertEqual(proof["reused_arms"], 1)
        self.assertEqual(proof["historical_calls"], {"original": 2})
        self.assertEqual(proof["live_calls"], {"original": 0, "candidate": 1})

    async def test_archived_dialogue_answer_failure_counts_as_invalid_without_regeneration(self):
        from hashlib import sha256
        from unittest.mock import AsyncMock, patch

        from answer_dialogue_limit import audit_record, run

        key = ("history", 1)
        contexts = {"original": "earlier evidence", "candidate": "revised evidence"}
        failed = {"context_sha256": sha256(contexts["original"].encode()).hexdigest(),
                  "answer_calls": 3, "error": "EmptyLengthLimitError", "error_stage": "answer"}
        passed = {"context_sha256": sha256(contexts["candidate"].encode()).hexdigest(),
                  "answer_calls": 1, "answer_exchange": {}, "answer": "June", "correct": True}
        arms = {"original": failed, "candidate": passed}
        prepared = [(key, (1, "when", "date", [], None), contexts, arms)]
        protocol = {"kind": "locomo", "formal": False, "concurrency": 1}
        official = (None,) * 4
        with TemporaryDirectory() as directory, \
                patch("answer_dialogue_limit.AsyncOpenAI", side_effect=AssertionError("offline")), \
                patch("answer_dialogue_limit.verify_grade", new_callable=AsyncMock) as verify:
            output = Path(directory) / "native.json"
            await run(output, prepared, protocol, official, "https://example.invalid", reused={key: arms})
            proof = await audit_record(json.loads(output.read_bytes()), prepared, protocol, official,
                                       profiles=tuple(contexts), reused={key: arms})
            self.assertEqual((proof["attempted"], proof["valid"], proof["invalid"]), (1, 0, 1))
            self.assertEqual(proof["historical_calls"], {"original": 3, "candidate": 1})
            self.assertEqual(proof["live_calls"], {"original": 0, "candidate": 0})
            self.assertEqual(verify.await_count, 2)
            forged = dict(arms, original=dict(failed, context_sha256="different"))
            with self.assertRaisesRegex(ValueError, "Reused answer context"):
                await run(output, prepared, protocol, official, "https://example.invalid", reused={key: forged})

    def test_cross_version_dialogue_keeps_same_context_variation_and_rejects_control_drift(self):
        from hashlib import sha256

        from compare_committed_dialogue import ARMS, compare
        from paired_round_report import paired

        def save(directory, configuration, correct, rival="shared", control_missing=False):
            protocol = {"advanced_configuration": configuration, "model": "fixed", "formal": False,
                        "archive_mode": "closed-development-histories-v1"}
            row = {"case": "known", "index": 0, "arm_order": list(ARMS), "arms": {
                ARMS[0]: {"context_sha256": rival, "answer": "fixed", "correct": True},
                ARMS[1]: {"context_sha256": "same-evidence", "answer": str(correct), "correct": correct},
            }}
            partial = {**row, "index": 1, "arms": {
                **row["arms"],
                ARMS[0]: {"context_sha256": rival, "error_stage": "answer"} if control_missing else row["arms"][ARMS[0]],
            }}
            rows = [row, partial]
            original = json.dumps({"protocol": protocol, "rows": rows}).encode()
            (directory / "native.json").write_bytes(original)
            (directory / "verification.json").write_text(json.dumps({
                "formal": False, "receipt_sha256": sha256(original).hexdigest(),
                **paired(rows, *ARMS),
            }))

        with TemporaryDirectory() as directory:
            before, after = (Path(directory) / name for name in ("before", "after"))
            before.mkdir()
            after.mkdir()
            save(before, "previous", False)
            save(after, "current", True, control_missing=True)
            proof = compare(before, after)
            self.assertEqual(proof["joint_histories"], 1)
            self.assertEqual(proof["joint"]["pairs"], 1)
            self.assertEqual(proof["joint_by_history"]["known"]["configured_wins"], 1)
            self.assertIsNone(proof["joint_group_bootstrap_95"]["relative_to_control"])
            self.assertEqual(proof["by_arm"]["configured"]["same_context"]["wins"], 2)
            self.assertEqual(proof["by_arm"]["configured"]["same_context"]["changed_answer_grade_changes"], 2)
            self.assertFalse(proof["by_arm"]["configured"]["changed_context"])
            save(after, "current", True, rival="different")
            with self.assertRaisesRegex(ValueError, "competitor context"):
                compare(before, after)

    def test_persona_reused_baseline_is_bound_to_question_archive_and_protocol(self):
        from hashlib import sha256
        from replay_persona_composition import BASELINE, load_baseline_answers

        protocol = {"model": "example", "answer_thinking": False}
        questions = [{"row_idx": 12, "sha256": "archived-input"}]
        baseline = {"correct": False, "gateway": [{"verified_response": True}]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "answers.json"
            plan = json.dumps({"scope": "composition-replay-development",
                               "protocol": protocol, "questions": questions}).encode()
            path.with_name("plan.json").write_bytes(plan)
            path.write_text(json.dumps({"plan_sha256": sha256(plan).hexdigest(),
                                        "rows": [{"row_idx": 12, "arms": {BASELINE: baseline}}]}))
            arms, proof = load_baseline_answers(path, protocol, questions)
            self.assertEqual(arms, {12: baseline})
            self.assertEqual(proof["count"], 1)
            with self.assertRaisesRegex(ValueError, "same protocol and question archives"):
                load_baseline_answers(path, protocol, [{"row_idx": 12, "sha256": "changed-input"}])
            with self.assertRaisesRegex(ValueError, "same protocol and question archives"):
                load_baseline_answers(path, dict(protocol, answer_thinking=True), questions)

    async def test_order_only_native_pair_passes_longmem_date_and_audits_both_arms(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        from answer_dialogue_chronology import PROFILES
        from answer_dialogue_limit import audit, run
        from generation_gate import GenerationGate
        from product_baseline import fingerprint

        model, endpoint = "test-model", "https://example.invalid"
        seen = []

        async def lme_answer(client, model, context, query, date):
            reply = await client.chat.completions.create(model=model, messages=[{
                "role": "user", "content": f"{date}\n{context}\n{query}",
            }], temperature=0)
            return reply.choices[0].message.content, None

        async def lme_grade(client, model, query, gold, answer, slots):
            reply = await client.chat.completions.create(model=model, messages=[{
                "role": "user", "content": f"{query}\n{gold}\n{answer}",
            }], temperature=0)
            return reply.choices[0].message.content == "yes"

        async def complete(*, model, messages, max_tokens, **_):
            content = messages[0]["content"]
            seen.append((max_tokens, content))
            await asyncio.sleep(0)
            reply = ("correct" if "\nB\nA\n" in content else "incorrect") if max_tokens == 8 else (
                "yes" if content.endswith("\ncorrect") else "no"
            )
            usage = SimpleNamespace(prompt_tokens=21, completion_tokens=3) if max_tokens == 8 else None
            return SimpleNamespace(model=model, choices=[SimpleNamespace(message=SimpleNamespace(content=reply))],
                                   usage=usage)

        fake = AsyncMock()
        fake.__aenter__.return_value = SimpleNamespace(chat=SimpleNamespace(
            completions=SimpleNamespace(create=complete),
        ))
        wrong_panel = AsyncMock(side_effect=AssertionError("Wrong upstream dialogue functions"))
        official = (wrong_panel, wrong_panel, lme_answer, lme_grade)
        protocol = {"kind": "longmemeval-s", "concurrency": 2, "model": model, "answer_max_tokens": 8,
                    "judge_max_tokens": 4, "answer_thinking": False, "judge_thinking": False,
                    "shared_gateway": True, "options": {"composer": {"coverage_exempt_layers": ("fact",)}}}
        contexts = {"timeline": "B\nA", "original": "A\nB"}
        pools = {arm: {"context_sha256": fingerprint(context)} for arm, context in contexts.items()}
        gold_marker, category_marker = "GOLD_ONLY_MARKER", "CATEGORY_ONLY_MARKER"
        prepared = [((case, "0"), ("0", "When?", gold_marker, category_marker, date), contexts, pools)
                    for case, date in (("first", "2025/07/01"), ("second", "2025/07/02"))]
        with TemporaryDirectory() as root:
            path = Path(root) / "paired.json"
            gate = GenerationGate(Path(root) / "shared")
            gate.set_limit(2)
            with patch("answer_dialogue_limit.AsyncOpenAI", return_value=fake), patch.dict(
                "os.environ", {"BEST_MEMORY_API_KEY": "synthetic-key"},
            ):
                await run(path, prepared, protocol, official, endpoint, generation_gate=gate)
            result = await audit(path, prepared, protocol, official, profiles=PROFILES,
                                 endpoint_sha256=fingerprint(endpoint))
            altered = dict(protocol, options={"composer": {"coverage_exempt_layers": ("source",)}})
            with self.assertRaisesRegex(ValueError, "Unexpected dialogue answer protocol"):
                await audit(path, prepared, altered, official, profiles=PROFILES)
            metrics = [json.loads(row) for row in gate.metrics.read_text().splitlines()]
            self.assertEqual([row["ok"] for row in metrics], [True] * 8)
            checkpoint = Path(root) / "interrupted.json"
            archive = json.loads(path.read_bytes())
            checkpoint.write_text(json.dumps({**archive, "rows": archive["rows"][1:]}))
            resumed = Path(root) / "resumed.json"
            completed_calls = len(seen)
            with patch("answer_dialogue_limit.AsyncOpenAI", return_value=fake), patch.dict(
                "os.environ", {"BEST_MEMORY_API_KEY": "synthetic-key"},
            ):
                with self.assertRaisesRegex(ValueError, "Unexpected dialogue answer protocol"):
                    await run(resumed, prepared, altered, official, endpoint, generation_gate=gate,
                              resume_from=checkpoint)
                self.assertEqual(len(seen), completed_calls)
                await run(resumed, prepared, protocol, official, endpoint, generation_gate=gate,
                          resume_from=checkpoint)
            # 并发时落盘的题可能不在计划前缀，只有尚未完成的另一题需要两臂重新调用。
            self.assertEqual(len(seen) - completed_calls, 4)
            self.assertEqual([call for call in seen[completed_calls:] if call[0] == 8], [
                (8, f"2025/07/01\n{value}\nWhen?") for value in contexts.values()
            ])
            after = await audit(resumed, prepared, protocol, official, profiles=PROFILES,
                                endpoint_sha256=fingerprint(endpoint))
            self.assertEqual((after["valid"], after["wins"], after["resumed_from"]["completed_pairs"]), (2, 2, 1))
            self.assertEqual(json.loads(resumed.read_bytes())["rows"][-1], archive["rows"][-1])
            del seen[completed_calls:]
            arm_names = (*PROFILES, "drop")
            three_arm_protocol = dict(protocol, profiles=list(arm_names))
            three_arm_inputs = []
            for key, question, _, _ in prepared:
                third_context = "B\nA\nextra" if key[0] == "first" else "unavailable"
                deliveries = {**contexts, "drop": third_context}
                receipts = {name: {"context_sha256": fingerprint(text)} for name, text in deliveries.items()}
                three_arm_inputs.append((key, question, deliveries, receipts))

            async def complete_with_failure(**kwargs):
                if "\nunavailable\n" in kwargs["messages"][0]["content"]:
                    raise TimeoutError("Missing third arm response")
                return await complete(**kwargs)

            fake.__aenter__.return_value.chat.completions.create = complete_with_failure
            trial = Path(root) / "three-arm.json"
            with patch("answer_dialogue_limit.AsyncOpenAI", return_value=fake), patch.dict(
                "os.environ", {"BEST_MEMORY_API_KEY": "synthetic-key"},
            ):
                await run(trial, three_arm_inputs, three_arm_protocol, official, endpoint, generation_gate=gate)
            three = await audit(trial, three_arm_inputs, three_arm_protocol, official)
            self.assertEqual((three["attempted"], three["common_valid"], three["common_invalid"]), (2, 1, 1))
            self.assertEqual(three["common_correct"], {"original": 0, "timeline": 1, "drop": 1})
            self.assertEqual([(item["profiles"], item["valid"]) for item in three["comparisons"]], [
                (["original", "timeline"], 2), (["original", "drop"], 1), (["timeline", "drop"], 1),
            ])
            self.assertEqual(three["verified_answer_exchanges"], 5)
            del seen[completed_calls:]
        self.assertCountEqual([v for cap, v in seen if cap == 8], [
            f"{date}\n{value}\nWhen?" for date in ("2025/07/01", "2025/07/02") for value in contexts.values()
        ])
        self.assertTrue(all(gold_marker in content for cap, content in seen if cap == 4))
        self.assertTrue(all(category_marker not in content for _, content in seen))
        self.assertEqual((result["valid"], result["wins"], result["verified_answer_exchanges"]), (2, 2, 4))
        for cost in result["generation_cost"].values():
            self.assertEqual(cost["answer"]["prompt_tokens"], 42)
            self.assertEqual(cost["answer"]["completion_tokens"], 6)
            self.assertEqual(cost["answer"]["http_ms"]["n"], 2)
            self.assertIsNone(cost["judge"]["prompt_tokens"])
            self.assertEqual(cost["judge"]["usage_responses"], 0)
            self.assertEqual(cost["judge"]["queue_ms"]["n"], 2)

    def test_derived_quotation_counts_only_for_its_exact_source_and_visible_evidence(self):
        from dataclasses import asdict, replace
        from best_memory import Evidence, MemoryRef, SourceRef, SpaceRef
        from configured_candidate import reference
        from replay_dialogue_composition import archived_misses, measure

        space = SpaceRef("evaluation", "shipment")
        text = 'Use "Atlas".\nConfirm custody.'
        original = SourceRef(space, "inline", "same", "1")
        other = SourceRef(space, "inline", "different", "1")
        selected = (
            Evidence(MemoryRef(space, "fact", 1), json.dumps(text), "fact", "user", "user", None, 1.0,
                     sources=(original,)),
            Evidence(MemoryRef(space, "similar", 1), text, "fact", "user", "user", None, 1.0,
                     sources=(SourceRef(space, "inline", "different", "2"),)),
        )
        history = {ref.source_id: ("one", ref.source_id, None, "user", text) for ref in (original, other)}
        uncovered = set()
        scores = measure(selected, {reference(item.ref) for item in selected}, history, history.keys(),
                         uncovered=uncovered)
        self.assertEqual((scores["missing"], scores["full_text_via_derived"], scores["full_text_available"]),
                         (2, 1, 1))
        self.assertEqual(scores["questions_with_all_full_text"], 0)
        decision = {"attempt": 1, "selection_pass": 1, "reason": "item_limit", "remaining": 250,
                    "delivered": False}
        archive = {"composition_candidates": [{"ref": asdict(ref)} for ref in (
            original, replace(other, source_version="2"), other,
        )], "composition_decisions": [{**decision, "input_rank": 3}]}
        self.assertEqual(archived_misses(archive, space, uncovered), [
            {"reference": reference(other), "candidates": [{"input_rank": 3, "decisions": [decision]}]},
        ])
        self.assertEqual(archived_misses({}, space, uncovered), [
            {"reference": reference(other), "candidates": None},
        ])
        self.assertEqual(archived_misses({"composition_candidates": []}, space, uncovered), [
            {"reference": reference(other), "candidates": []},
        ])

    async def test_unselected_live_source_cannot_leave_its_ref_in_the_saved_trace(self):
        from dataclasses import replace
        from hashlib import sha256
        from best_memory import (
            AccessContext, BestMemory, Source, SourceConnection, SourcePolicy, SourceQuery, SourceRef, SpaceRef,
            builtin_registry, default_config,
        )
        from best_memory.runtime import EmptyConfig, PluginBinding, PluginSpec
        from examples.demos.dynamic_source import HostMessages
        from local_evaluation import RecallArchive, save_question
        from product_baseline import fingerprint

        space = SpaceRef("evaluation", "shipment")
        access = AccessContext("evaluation", "reader", {space}, {space})
        source = Source(SourceRef(space, "inline", "regular", "1"), {}, "user", None, "draft persisted news")
        provider = HostMessages()
        provider.text = "draft synthetic private statement"
        registry = builtin_registry()
        registry.register(PluginSpec("evaluation.dynamic-message", 1, "source", EmptyConfig), lambda cfg: provider)
        config = default_config()
        config = replace(
            config, bindings=(*config.bindings, PluginBinding("temporary", "evaluation.dynamic-message")),
            providers=(*config.providers, "temporary"),
            connections=(*config.connections, SourceConnection(
                "volatile", "host-message", {"dataset": "demo"},
                SourcePolicy(persist_reference=False, persist_content=False, index_content=False,
                             persist_derivations=False, recheck_access_on_use=True),
            )),
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            async with BestMemory(config, registry, environ={}) as app:
                await app.engine.observe(access, space, (source,))
                archive = RecallArchive(app.engine.recall_strategy, public_recall_input=True)
                with archive.capture() as (trace, public_state):
                    await app.engine.recall(access, "draft", 80, trace=trace)
                self.assertEqual(public_state["recall_query_sha256"], sha256(b"draft").hexdigest())
                with archive.capture() as (trace, state):
                    evidence = await app.engine.recall(access, "draft", 80, trace=trace,
                                                       source_queries=[SourceQuery(space, "volatile")],
                                                       overhead=lambda item, index: 100 if item.request_only else 0)
                self.assertEqual([row.ref for row in evidence], [source.ref])
                self.assertTrue(trace.has_request_only_candidates)
                save_question(root, "q", question={"text": "draft"}, context=evidence[0].text,
                              selected=evidence, recall=state, requests={}, results={})
            raw = (root / "questions" / (fingerprint("q")[:20] + ".json")).read_text()
            saved = json.loads(raw)
            self.assertEqual(saved["context"], source.text)
            self.assertEqual(saved["recall"]["reason"], "request_only_candidates")
            self.assertNotIn("rounds", saved["recall"])
            self.assertNotIn("composition_candidates", saved["recall"])
            self.assertNotIn("recall_query_sha256", saved["recall"])
            self.assertNotIn("msg-1", raw)
            self.assertNotIn(provider.text, raw)

    def test_archive_checks_group_order_and_keeps_request_only_groups_out_of_storage(self):
        from dataclasses import replace

        from audit_local_archive import verify_delivery_groups
        from best_memory import Evidence, MemoryRef, SourceRef, SourceSelector, SpaceRef, TextSpan
        from local_evaluation import save_question

        space = SpaceRef("evaluation", "shipment")
        group = tuple(SourceRef(space, "inline", key, "1") for key in ("request", "response"))
        evidence = tuple(Evidence(ref, ref.source_id, "", "", "", None, 1, delivery_group=group) for ref in group)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            arguments = {"question": {}, "context": "delivery", "recall": {}, "requests": {}, "results": {}}
            save_question(root, "q", selected=evidence, **arguments)
            (path,) = (root / "questions").glob("*.json")
            rows = json.loads(path.read_bytes())["evidence"]
            self.assertEqual(verify_delivery_groups(rows), 1)
            with self.assertRaisesRegex(ValueError, "Invalid archived evidence delivery group"):
                verify_delivery_groups(tuple(reversed(rows)))
            with self.assertRaisesRegex(ValueError, "Invalid archived evidence delivery group"):
                verify_delivery_groups(rows[:1])
            save_question(root, "q", selected=(evidence[0], replace(evidence[1], request_only=True)), **arguments)
            self.assertEqual(json.loads(path.read_bytes()), {
                "index": "q", "archive_state": "retention_blocked", "reason": "request_only_evidence",
            })

            source = group[0]
            fact = MemoryRef(space, "confirmed", 1)
            citation = (SourceSelector(source, {"start_char": 2, "end_char": 8}),)
            quoted_group = (fact, source)
            quoted = (
                replace(evidence[0], ref=fact, sources=(source,), source_selectors=citation, delivery_group=quoted_group),
                replace(evidence[0], spans=(TextSpan(2, 8),), delivery_group=quoted_group),
            )
            save_question(root, "q", selected=quoted, **arguments)
            rows = json.loads(path.read_bytes())["evidence"]
            self.assertEqual(verify_delivery_groups(rows), 1)
            rows[-1]["spans"][0]["end_char"] = 7
            with self.assertRaisesRegex(ValueError, "Invalid archived evidence delivery group"):
                verify_delivery_groups(rows)

    async def test_frozen_composition_counts_timestamp_cost_before_crediting_a_marked_window(self):
        from dataclasses import asdict
        from hashlib import sha256
        from best_memory import AccessContext, BestMemory, SpaceRef, advanced_config
        from best_memory.models import utcnow
        from best_memory.ports import EmbeddingModel
        from best_memory.recall_session import RecallRequest
        from configured_candidate import reference
        from local_evaluation import RecallArchive, history_directory, save_question
        from omni_delivery import render_context
        from omni_dialogue import cases, digest, history_source
        from product_baseline import fingerprint, selection_digest
        from replay_dialogue_composition import CONFIGURED_COMPOSER, run

        class StableEmbedding(EmbeddingModel):
            async def embed(self, texts):
                return [(1.0, 0.0) for _ in texts]

        bodies = ("Atlas overview", "preface " * 50 + "target quote" + " remainder" * 43, "Short appendix")
        raw = [{
            "sample_id": "shipment",
            "conversation": {"session_1_date_time": "12:00 pm on 1 January, 2025", "session_1": [
                {"dia_id": str(i), "speaker": "user", "text": text} for i, text in enumerate(bodies)
            ]},
            "qa": [{"category": 1, "question": "Where is the target?", "answer": "Here", "evidence": ["1"]}] * 2,
        }]
        case, history, questions = next(cases("locomo", raw))
        _, query, gold, category, date = questions[0]
        space = SpaceRef("evaluation", case)
        access = AccessContext("evaluation", case, {space}, {space})
        sdk = asdict(advanced_config(storage_root=Path(".")))
        sources = tuple(history_source(space, i, row) for i, row in enumerate(history))
        with TemporaryDirectory() as root:
            receipt = Path(root) / "locomo.json"
            dataset = Path(root) / "dataset.json"
            dataset.write_text(json.dumps(raw))
            directory = history_directory(Namespace(local_archive=True, output=receipt), case)
            async with BestMemory.recommended(StableEmbedding(), storage_root=directory) as app:
                await app.engine.observe(access, space, sources)
                ranked = [await app.engine.read_evidence(access, source.ref) for source in sources]
                def overhead(evidence, _):
                    return len(evidence.occurred_at.isoformat()) + len(evidence.speaker) + 4

                budget = len(bodies[0]) + overhead(ranked[0], 0) + 480 + overhead(ranked[1], 1)
                request = RecallRequest(access, query, budget, 3, None, utcnow(), False, (), overhead)
                pipeline = app.engine.recall_strategy
                archive = RecallArchive(pipeline)
                with archive.capture() as (_, state):
                    chosen = await pipeline.composer.compose(request, ranked)
                context, refs = render_context(chosen, budget, None, ref_name=reference)
                arm = {"evidence": refs, "context_sha256": sha256(context.encode()).hexdigest(),
                       "selection_sha256": selection_digest(chosen)}
                rows = []
                for index, *_ in questions:
                    row = {"case": case, "index": index, "category": category, "arms": {"configured": arm}}
                    rows.append(row)
                    save_question(directory, index, question={"text": query, "reference": gold, "date": date},
                                  context={"configured": context}, selected=chosen, recall=state, requests={}, results=row)
            receipt.write_text(json.dumps({
                "rows": rows, "protocol": {
                    "kind": "locomo", "split": "dev", "dataset": digest(dataset), "questions": len(rows),
                    "budget": budget, "limit": 3, "evaluation": {"config": {
                        "candidate": {"storage": "local-per-history-v1"}, "preset_sdk_sha256": fingerprint(sdk),
                        "sdk": sdk,
                    }},
                },
            }, default=str))
            result = await run(receipt, dataset, 256)
            registered = await run(receipt, dataset, 0, candidate=CONFIGURED_COMPOSER, composer_config=b"""
[bindings.composer.options]
fit_min_chars = 256

[bindings.order]
plugin_id = "session.compose"

[bindings.order.dependencies]
store = "store"
delegate = "composer"

[bindings.recall.dependencies]
composer = "order"
""")
            filtered = await run(receipt, dataset, 0, candidate=CONFIGURED_COMPOSER, composer_config=b"""
[bindings.recall.dependencies]
composition_filters = ["windows"]

[bindings.windows]
plugin_id = "lexical_window.passages"

[bindings.windows.options]
max_chars = 128

[bindings.windows.dependencies]
locator = "locator"

[bindings.locator]
plugin_id = "term.window"
""")
        self.assertEqual((result["valid"], result["changed"], result["answer_calls"]), (2, 2, 0))
        self.assertEqual(result["coverage"]["baseline"]["messages"]["missing"], 2)
        self.assertEqual(result["coverage"]["ranked_excerpt"]["messages"]["partial"], 2)
        self.assertEqual([r["arms"][CONFIGURED_COMPOSER]["context_sha256"] for r in registered["rows"]],
                         [r["arms"]["ranked_excerpt"]["context_sha256"] for r in result["rows"]])
        self.assertEqual([binding["name"] for binding in registered["options"][CONFIGURED_COMPOSER]["bindings"]],
                         ["order", "composer"])

        self.assertEqual(filtered["coverage"][CONFIGURED_COMPOSER]["messages"]["partial"], 2)
        self.assertEqual(filtered["coverage"]["baseline"]["messages"]["missing"], 2)
        self.assertEqual(filtered["options"][CONFIGURED_COMPOSER]["composition_filters"], ["windows"])

    def test_reopens_typescript_omni_archive_with_unicode_and_effective_dates(self):
        from hashlib import sha256
        import sqlite3

        from audit_local_archive import archived_omni_delivery, archived_omni_question
        from audit_native_evidence import covered_evidence
        from product_baseline import fingerprint

        case = "入库记录"
        scope = {"tenant_id": "evaluation", "space_id": case}
        source = {"space": scope, "connection_id": "inline", "source_id": "原话", "source_version": "1"}
        memory = {"space": scope, "memory_id": "当前记录", "version": 1}
        body = "The original shipment arrived."
        digest = sha256(body.encode()).hexdigest()
        with TemporaryDirectory() as temporary:
            receipt = Path(temporary) / "longmemeval-s.json"
            history = receipt.parent / "tasks" / receipt.stem / f"history-{fingerprint(case)[:20]}"
            (history / "questions").mkdir(parents=True)
            (history / "bodies").mkdir()
            (history / "bodies" / f"{digest}.md").write_text(body, encoding="utf-8")

            def key(value):
                return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

            space_key = key(["evaluation", case])
            rows = [
                (["source", "inline", source["source_id"]], "1",
                 {"text": body, "speaker": "user", "occurredAt": "2024-05-14T00:00:00Z"}),
                (["memory", memory["memory_id"]], 1,
                 {"fileKey": f"{digest}.md", "contentHash": digest,
                  "effectiveFrom": "2024-05-13T00:00:00.000Z", "speaker": "user"}),
            ]
            database = history / "memory.node.sqlite3"
            with sqlite3.connect(database) as db:
                db.execute("CREATE TABLE versions(space, object, id, data, withdrawn)")
                for obj, version, content in rows:
                    db.execute("INSERT INTO versions VALUES (?, ?, ?, ?, 0)",
                               (space_key, key(obj), key([space_key, key(obj), version]), json.dumps(content)))
            packet = {"evidence": [
                {"ref": source, "sources": [source], "spans": []},
                {"ref": memory, "sources": [source], "spans": [],
                 "valid_from": "2024-05-13T00:00:00+00:00", "valid_until": None},
            ]}
            question = history / "questions" / f"{fingerprint('0')[:20]}.json"
            question.write_text(json.dumps(packet))
            self.assertEqual(archived_omni_question(receipt, case, "0"), (history.resolve(), packet))
            context, refs = archived_omni_delivery(history, packet["evidence"], case, 1000)
            self.assertIn(body, context)
            self.assertEqual(list(refs), [fingerprint(["SourceRef", source]), fingerprint(["MemoryRef", memory])])
            self.assertEqual([row.text for row in covered_evidence(history, packet)], [body, body])
            packet["evidence"][1]["valid_from"] = "2024-05-14T00:00:00+00:00"
            with self.assertRaisesRegex(ValueError, "validity differs"):
                archived_omni_delivery(history, packet["evidence"], case, 1000)
            packet["evidence"][1]["valid_from"] = "2024-05-13T00:00:00+00:00"
            (history / "bodies" / f"{digest}.md").write_text("Changed body")
            with self.assertRaisesRegex(ValueError, "Body digest mismatch"):
                archived_omni_delivery(history, packet["evidence"], case, 1000)

    async def test_rebuilds_derived_evidence_from_storage_and_rejects_a_modified_body(self):
        from datetime import UTC, datetime
        from hashlib import sha256

        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from best_memory import AccessContext, BestMemory, MemoryRecord, MemoryRef, Revision, Source, SourceRef, SpaceRef
        from best_memory.ports import EmbeddingModel
        from configured_candidate import reference
        from local_evaluation import history_directory, save_question
        from omni_delivery import render_context
        from replay_omni_contexts import verified_candidate_dialogue_context

        class StableEmbedding(EmbeddingModel):
            async def embed(self, texts):
                return [(1.0, 0.0) for _ in texts]

        case = "shipment"
        space = SpaceRef("evaluation", case)
        access = AccessContext("evaluation", case, {space}, {space})
        source = Source(SourceRef(space, "inline", "notice", "1"), {}, "user", None, "Atlas arrived.")
        starts = datetime(2024, 5, 13, tzinfo=UTC)
        recorded = datetime(2024, 5, 15, tzinfo=UTC)
        record = MemoryRecord(MemoryRef(space, "overview", 1), "scene", "Delivery", "warehouse", "user", recorded,
                              "The atlas shipment arrived before the meeting.", sources=(source.ref,),
                              effective_from=starts)
        spec = AuxiliaryModels.load(DEFAULT_PATH)
        with TemporaryDirectory() as root:
            receipt = Path(root) / "longmemeval-s.json"
            history = history_directory(Namespace(local_archive=True, output=receipt), case)
            async with BestMemory.recommended(StableEmbedding(), storage_root=history) as app:
                await app.engine.observe(access, space, [source])
                await app.engine.publish(access, Revision(record, 0, "New overview"))
                evidence = [await app.engine.read_evidence(access, ref) for ref in (source.ref, record.ref)]
                context, refs = render_context(evidence, 200, None, ref_name=reference)
                arm = {
                    "evidence": refs, "context_sha256": sha256(context.encode()).hexdigest(),
                    "auxiliary_audit": [{"role": "embedding", "requested_model": spec.embedding_model,
                                         "response_model": spec.embedding_response_model, "rows": 1}],
                    "auxiliary_transport_failures": [],
                }
                row = {"case": case, "index": "0", "arms": {"configured": arm}}
                save_question(history, "0", question={}, context={"configured": context}, selected=evidence,
                              recall={}, requests={}, results=row)
            self.assertEqual(verified_candidate_dialogue_context(receipt, row, spec, 200), context)
            packet, = (history / "questions").glob("*.json")
            original = packet.read_text()
            document = json.loads(original)
            source_item, fact_item = document["evidence"]
            self.assertNotIn("valid_from", source_item)
            self.assertEqual((fact_item["valid_from"], fact_item["valid_until"]), (starts.isoformat(), None))
            fact_item["valid_from"] = recorded.isoformat()
            packet.write_text(json.dumps(document))
            with self.assertRaisesRegex(ValueError, "validity differs from the stored version"):
                verified_candidate_dialogue_context(receipt, row, spec, 200)
            packet.write_text(original)
            timeout = dict(row, arms={"configured": dict(arm, recall_stages=[["model_ranker_timed_out", 1]])})
            self.assertIsNone(verified_candidate_dialogue_context(receipt, timeout, spec, 200))
            body, = (history / "bodies").glob("*.md")
            body.write_text("Modified summary")
            with self.assertRaisesRegex(ValueError, "Body digest mismatch"):
                verified_candidate_dialogue_context(receipt, row, spec, 200)


class MemoryArenaReasoningMergeTests(unittest.TestCase):
    def test_completed_reasoning_papers_preserve_full_panel_and_original_shards(self):
        from merge_memoryarena_shards import UPSTREAM, load_shards

        selected = ["math-a", "phys:b", "math-c", "phys:d", "phys:e"]
        with TemporaryDirectory() as work:
            root = Path(work)
            paths = []
            for index in (2, 0):
                papers = selected[index::3]
                protocol = {
                    "upstream": UPSTREAM, "dataset": "dataset", "panel": "panel", "split": "dev",
                    "smoke": False, "papers": papers, "shard_count": 3, "shard_index": index,
                    "raw_logs": str(root / f"shard-{index}"),
                }
                path = root / f"{index}.json"
                path.write_text(json.dumps({"protocol": protocol, "rows": [{"case": key} for key in papers],
                                            "official_metrics": {}, "jointly_valid": 0}))
                paths.append(path)

            def load(inputs, split="dev"):
                return load_shards(inputs, selected, "papers", "panel", split, "dataset", completed_papers=True)

            with self.assertRaisesRegex(ValueError, "Invalid, duplicate or incomplete shard"):
                load_shards(paths, selected, "papers", "panel", "dev", "dataset")
            protocol, shards = load(paths)
            self.assertEqual(protocol["papers"], selected)
            self.assertEqual(protocol["completed_papers"], ["math-a", "math-c", "phys:d"])
            self.assertEqual(protocol["planned_shards"], 3)
            self.assertEqual([shard["protocol"]["shard_index"] for shard in shards], [0, 2])
            with self.assertRaisesRegex(ValueError, "formal reasoning development panel"):
                load(paths, split="holdout")
            with self.assertRaisesRegex(ValueError, "duplicate or incomplete shard"):
                load([paths[0], paths[0]])
            truncated = json.loads(paths[1].read_text())
            truncated["rows"].pop()
            paths[1].write_text(json.dumps(truncated))
            with self.assertRaisesRegex(ValueError, "does not cover its assigned groups"):
                load(paths)


class HyMemoryTravelTests(unittest.TestCase):
    def test_travel_memory_deadline_is_set_before_the_native_client_initializes(self):
        from types import ModuleType
        from unittest.mock import Mock, patch

        from official_memoryarena_travel import CANDIDATE, HY_MEMORY, travel_memory_client

        module = ModuleType("memory.client")
        module.MemoryClient = Mock()
        factory = Mock()
        endpoint = "http://127.0.0.1:8765"
        self.assertIs(travel_memory_client(factory, HY_MEMORY, "person", endpoint, None), factory.return_value)
        factory.assert_called_once_with(HY_MEMORY, "person", endpoint)
        with patch.dict("sys.modules", {"memory.client": module}):
            for arm in (HY_MEMORY, CANDIDATE):
                with self.subTest(arm=arm):
                    self.assertIs(travel_memory_client(factory, arm, "person", endpoint, 1800),
                                  module.MemoryClient.return_value)
                    module.MemoryClient.assert_called_with(
                        user_id="person", memory_system_name=arm, base_url=endpoint, timeout=1800,
                    )
        factory.assert_called_once()

    def test_travel_only_requires_the_full_denominator_for_unsharded_runs(self):
        from official_memoryarena_travel import require_full_travel_denominator

        require_full_travel_denominator(7, screen="dev-pool", smoke=False, shard_count=20)
        require_full_travel_denominator(7, screen="quick", smoke=False, shard_count=1)
        require_full_travel_denominator(100, screen="dev-pool", smoke=False, shard_count=1)
        with self.assertRaisesRegex(RuntimeError, "Fewer than 100 jointly valid travel tasks"):
            require_full_travel_denominator(99, screen="dev-pool", smoke=False, shard_count=1)

    def test_travel_shards_replay_the_same_development_draw_with_distinct_controls(self):
        from types import SimpleNamespace

        from evaluation_tiers import bind
        from hy_memory_travel import METHOD
        from merge_memoryarena_shards import UPSTREAM, load_shards

        selected = ["a", "b"]
        travelers = {"a": 7, "b": 8}
        draw = {"tier": "dev-pool", "panel": "travel", "rotation": "2026-W52", "method": "stratified",
                "units": selected, "formal": False}
        with TemporaryDirectory() as work:
            root = Path(work)
            paths = []
            controls = []
            for index, case in enumerate(selected):
                protocol = {"upstream": UPSTREAM, "dataset": "dataset", "panel": "panel", "split": "dev",
                            "smoke": False, "groups": [case], "shard_count": 2, "shard_index": index,
                            "raw_logs": str(root / case), "external_memory": {"method": METHOD},
                            "evaluation": {"track": "configured", "commit": "frozen",
                                           "config": {"candidate": {"runtime": "ts"}}}}
                args = SimpleNamespace(screen="dev-pool", split="dev", shared_auxiliary=True,
                                       reuse_control=None, session_order=False,
                                       selection={**draw, "travelers": travelers[case]})
                bind(args, protocol, METHOD)
                controls.append(protocol["screening"]["control_sha256"])
                path = root / f"{case}.json"
                path.write_text(json.dumps({"protocol": protocol, "rows": [{"case": case}],
                                            "official_metrics": {}, "jointly_valid": travelers[case]}))
                paths.append(path)
            self.assertNotEqual(*controls)
            protocol, shards = load_shards(paths[::-1], selected, "groups", "panel", "dev", "dataset",
                                           travel_screen=(draw, travelers))
            self.assertEqual(protocol["screening"]["travelers"], 15)
            self.assertEqual([d["protocol"]["groups"] for d in shards], [["a"], ["b"]])
            incorrect = json.loads(paths[1].read_bytes())
            incorrect["protocol"]["screening"]["control_sha256"] = controls[0]
            paths[1].write_text(json.dumps(incorrect))
            with self.assertRaisesRegex(ValueError, "control fingerprint differs"):
                load_shards(paths, selected, "groups", "panel", "dev", "dataset", travel_screen=(draw, travelers))

    def test_external_travel_archive_preserves_full_memory_before_agent_truncates_logs(self):
        from unittest.mock import Mock
        from official_memoryarena_travel import ArchivedExternalTravelMemory

        native = Mock()
        first = "<memory_context>\n" + "Long original itinerary. " * 120 + "\n</memory_context>\nUser: First"
        second = "<memory_context>\nSecond context.\n</memory_context>\nUser: Second"
        native.wrap_user_prompt.side_effect = [first, second]
        with TemporaryDirectory() as directory:
            archive = ArchivedExternalTravelMemory(native, Path(directory), "group-a")
            archive.add("base itinerary")
            self.assertEqual(archive.wrap_user_prompt("First"), first)
            self.assertEqual(archive.wrap_user_prompt("Second"), second)
            saved = json.loads(archive.path.read_bytes())
        native.add.assert_called_once_with("base itinerary")
        self.assertEqual([row["memory_prompt"] for row in saved["rounds"]], [first, second])

    def test_travel_projection_keeps_native_tool_exchange_and_routes_the_starting_plan(self):
        from hy_memory_travel import travel_messages

        first = {"query": "Plan a train trip", "final_plan": "Take the daytime train"}
        self.assertEqual(travel_messages(json.dumps(first))[0], "chat")
        first["scratchpad"] = [{
            "tool_calls": [{"id": "native-17", "name": "TrainSearch", "args": {"day": "Monday"}}],
            "tool_results": [{"tool_call_id": "native-17", "name": "TrainSearch", "result": ["AB123"]}],
        }]
        scene, messages = travel_messages(json.dumps(first))
        self.assertEqual(scene, "working")
        self.assertEqual(messages[1]["tool_calls"][0]["id"], messages[2]["tool_call_id"])
        self.assertEqual(json.loads(messages[2]["content"]), ["AB123"])
        first["scratchpad"][0]["tool_results"].clear()
        with self.assertRaisesRegex(ValueError, "do not match"):
            travel_messages(json.dumps(first))


    def test_travel_gateway_retries_the_same_request_and_keeps_both_receipts(self):
        from unittest.mock import Mock, patch

        from httpx import Request
        from openai import APITimeoutError
        from types import SimpleNamespace

        from generation_gate import GenerationGate
        from official_memoryarena_math import GatewayChatClient

        response = SimpleNamespace(model="model", choices=[SimpleNamespace(
            finish_reason="stop", message=SimpleNamespace(content="Complete", tool_calls=[]),
        )])
        truncated = SimpleNamespace(model="model", choices=[SimpleNamespace(
            finish_reason="length", message=SimpleNamespace(content=None, tool_calls=[]),
        )])
        create = Mock(side_effect=[APITimeoutError(request=Request("POST", "http://localhost/v1")), response, truncated])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        with TemporaryDirectory() as directory, patch("official_memoryarena_math.sleep"):
            receipt = Path(directory) / "travel-gateway.jsonl"
            gate = GenerationGate(Path(directory) / "shared")
            gate.set_limit(1)
            audit = []
            gateway = GatewayChatClient(client, "model", 24, True, audit=audit, receipt=receipt, generation_gate=gate)
            self.assertIs(gateway.create(model="model", temperature=0, messages=[{"role": "user", "content": "Plan"}]),
                          response)
            with self.assertRaisesRegex(RuntimeError, "finish_reason=length"):
                gateway.create(model="model", temperature=0, messages=[{"role": "user", "content": "Plan"}])
            records = [json.loads(line) for line in receipt.read_text().splitlines()]
            admitted = [json.loads(line)["ok"] for line in gate.metrics.read_text().splitlines()]
        self.assertEqual(create.call_args_list[0], create.call_args_list[1])
        self.assertEqual(admitted, [False, True, True])
        self.assertTrue(all(0 <= row["admission_ms"] <= row["elapsed_ms"] for row in records))
        self.assertEqual([row["verified_response"] for row in records], [False, True, True])
        self.assertEqual(records[0]["request_sha256"], records[1]["request_sha256"])
        self.assertEqual((records[2]["finish_reason"], records[2]["visible_chars"], records[2]["tool_calls"]),
                         ("length", 0, 0))

    def test_travel_final_step_preserves_prior_tools_and_resets_for_the_next_person(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from travel_final_step import FINAL_REQUEST, FinalStepTravelGateway

        normal = SimpleNamespace(model="model", choices=[SimpleNamespace(
            finish_reason="tool_calls", message=SimpleNamespace(content=None, tool_calls=["tool-call"]),
        )])
        empty = SimpleNamespace(model="model", choices=[SimpleNamespace(
            finish_reason="stop", message=SimpleNamespace(content=None, tool_calls=[]),
        )])
        create = Mock(side_effect=[normal, empty, normal])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        audit = []
        gateway = FinalStepTravelGateway(client, "model", 24, False, audit=audit, final_step=2)
        base = {"model": "model", "temperature": 0.0, "tools": [{"type": "function"}], "tool_choice": "auto"}
        first = [{"role": "user", "content": "Plan"}]
        past = [*first, {"role": "assistant", "tool_calls": ["t"]}, {"role": "tool", "content": "Result"}]
        gateway.create(**base, messages=first)
        self.assertIs(gateway.create(**base, messages=past), empty)
        gateway.create(**base, messages=[{"role": "user", "content": "Next person"}])
        original, final, next_person = (call.kwargs for call in create.call_args_list)
        self.assertEqual(original["tools"], next_person["tools"])
        self.assertEqual(final["messages"], [*past, {"role": "user", "content": FINAL_REQUEST}])
        self.assertIsNone(final["tools"])
        self.assertEqual([row.get("final_response", False) for row in audit], [False, True, False])

    def test_travel_terminal_replay_only_drops_complete_read_only_duplicates(self):
        from diagnose_travel_finalization import compact_tool_history

        def exchange(key, result, name="CitySearch", text=None):
            return [
                {"role": "assistant", "content": text, "tool_calls": [
                    {"id": key, "function": {"name": name, "arguments": "{}"}},
                ]},
                {"role": "tool", "tool_call_id": key, "content": result},
            ]

        request = {"role": "user", "content": "Plan"}
        first = exchange("first", "A")
        changed = exchange("updated", "B")
        duplicate = exchange("duplicate", "A")
        explained = exchange("explained", "A", text="Relevant observation")
        outside_scope = exchange("write", "A", name="Book")
        after_write = exchange("after-write", "A")
        messages = [request, *first, *changed, *duplicate, *explained, *outside_scope, *after_write]
        self.assertEqual(compact_tool_history(messages),
                         ([request, *first, *changed, *explained, *outside_scope, *after_write], 1))
        with self.assertRaisesRegex(ValueError, "complete tool exchanges"):
            compact_tool_history([request, *first, duplicate[0], first[1]])

    def test_travel_draft_review_preserves_evidence_and_does_not_enable_tools(self):
        from diagnose_travel_finalization import review_final_request

        history = [{"role": "user", "content": "Requirements"}, {"role": "tool", "content": "Known results"}]
        request = {"messages": history, "tools": [{"type": "function"}], "tool_choice": "auto", "model": "shared"}
        reviewed = review_final_request(request, "Recorded draft")
        self.assertEqual(reviewed["messages"][:len(history)], history)
        self.assertEqual(reviewed["messages"][-2], {"role": "assistant", "content": "Recorded draft"})
        self.assertEqual(reviewed["model"], "shared")
        self.assertIsNone(reviewed["tools"])
        self.assertIsNone(reviewed["tool_choice"])
        self.assertEqual(len(request["messages"]), 2)
        with self.assertRaisesRegex(ValueError, "recorded terminal answer"):
            review_final_request(request, "")

    def test_travel_slot_patch_requires_visible_evidence_and_keeps_other_days(self):
        from travel_slot_revision import apply_slot_revision

        draft = "Day 1:\nlunch: A\n\nDay 2:\nlunch: B"
        target = "Day 1:\nlunch: A\n\nDay 2:\nlunch: Cafe Z"
        target_with_city = "Day 1:\nlunch: A\n\nDay 2:\nlunch: Cafe Z, P"
        native_days = {
            draft: [{"day": 1, "lunch": "A"}, {"day": 2, "lunch": "B"}],
            target: [{"day": 1, "lunch": "A"}, {"day": 2, "lunch": "Cafe Z"}],
            target_with_city: [{"day": 1, "lunch": "A"}, {"day": 2, "lunch": "Cafe Z, P"}],
        }
        messages = [{"role": "tool", "content": "Available: Cafe   Z, lunch"}]
        edit = {"day": 2, "field": "lunch", "value": "Cafe Z", "evidence": "Cafe Z"}
        text, report = apply_slot_revision(draft, json.dumps({"edits": [edit]}), messages, native_days.get)
        self.assertEqual((text, report["applied"]), (target, 1))
        full_row = dict(edit, value="Cafe Z, P", evidence="Cafe Z  10  P")
        rows = [{"role": "tool", "content": "Cafe Z  10  P\nCafe Z2  12  P"}]
        text, report = apply_slot_revision(draft, json.dumps({"edits": [full_row]}), rows, native_days.get)
        self.assertEqual((text, report["applied"]), (target_with_city, 1))
        wrong_row = dict(full_row, evidence="Cafe Z2  12  P")
        self.assertEqual(apply_slot_revision(draft, json.dumps({"edits": [wrong_row]}), rows, native_days.get)[1],
                         {"status": "unsupported_edit", "proposed": 1})
        wrong_day = dict(edit, day=3)
        self.assertEqual(apply_slot_revision(draft, json.dumps({"edits": [wrong_day]}), messages, native_days.get)[0],
                         draft)
        invented = dict(edit, value="Cafe X", evidence="Cafe X")
        assistant_claim = {"role": "assistant", "content": "Cafe X"}
        text, report = apply_slot_revision(draft, json.dumps({"edits": [edit, invented]}),
                                           [*messages, assistant_claim], native_days.get)
        self.assertEqual((text, report["status"]), (draft, "duplicate_target"))
        text, report = apply_slot_revision(draft, json.dumps({"edits": [invented]}),
                                           [*messages, assistant_claim], native_days.get)
        self.assertEqual((text, report["status"]), (draft, "unsupported_edit"))


    def test_travel_frontloaded_constraints_keep_the_current_target_and_verbatim_reference(self):
        from travel_constraints import constraint_response_request, extraction_request, parse_targets

        requirement = "For dinner on the second day, I want a price under $20 and lower than Sam's lunch on day 3."
        other = "On day 4, for breakfast, I prefer an early place."
        query = f"I am Alex.\n{requirement}\n\n{other}"
        proposal = json.dumps({"targets": [
            {"day": 2, "field": "dinner", "scope": "For dinner on the second day"},
            {"day": 3, "field": "lunch", "scope": "Sam's lunch on day 3"},
            {"day": 4, "field": "breakfast", "scope": "On day 4, for breakfast"},
            {"day": 3, "field": "dinner", "scope": requirement},
        ]})
        targets, stats = parse_targets(query, proposal)
        self.assertEqual(targets, [{"day": 2, "field": "dinner", "requirement": requirement},
                                  {"day": 4, "field": "breakfast", "requirement": other}])
        self.assertEqual(stats["retained"], 2)
        extraction = extraction_request(query, "shared")
        self.assertEqual(extraction["messages"][-1], {"role": "user", "content": query})
        self.assertTrue(extraction["response_format"]["json_schema"]["strict"])
        original = {"messages": [{"role": "user", "content": "Retrieved evidence"}], "model": "shared"}
        terminal = constraint_response_request(original, targets)
        self.assertEqual(terminal["messages"][0], original["messages"][0])
        self.assertIn(requirement, terminal["messages"][-2]["content"])
        self.assertIsNone(terminal["tools"])


class NamedCandidateTests(unittest.IsolatedAsyncioTestCase):
    """同一预设的本地和共享装配须与预检契约一致。"""

    async def test_local_and_shared_qwen_match_runtime_without_ambient_plugins(self):
        import os
        from unittest.mock import patch

        import configured_candidate as candidate
        from auxiliary_models import SharedAuxiliaryModels
        from evaluation_display import arm_names, call_chain
        from product_baseline import MODEL

        for shared in (False, True):
            args = Namespace(candidate_preset=None if shared else candidate.QWEN_PRESET.key, candidate_config=None,
                             candidate_factory=candidate.SHARED_ADVANCED_FACTORY if shared else None,
                             local_archive=True, model=MODEL, budget=48000, limit=160)
            selection = candidate.request(args)
            with patch.object(candidate.subprocess, "check_output", side_effect=[b"", "revision"]):
                contract = candidate.evaluation(args, selection, embedding_sha256="embedding")
            with TemporaryDirectory() as directory, patch.dict(os.environ, {"BEST_MEMORY_CONFIG": "untrusted"}):
                async with candidate.open_candidate(args, selection, SharedAuxiliaryModels(None, None),
                                                    storage_root=Path(directory)) as (app, model, assembly):
                    self.assertEqual(model.calls, 0)
                    self.assertEqual(assembly["preset"], app.describe()["preset"])
                    self.assertEqual(app.describe()["plugins"]["ranker"], "host.ranker" if shared else "budget.rank")
                    self.assertTrue((Path(directory) / "memory.sqlite3").exists())
                    candidate.assembly_stats({"protocol": {"evaluation": contract},
                                              "candidate_assembly": assembly, "rows": []})
            name = arm_names(("bm25", "configured"), contract["config"])[1]
            self.assertIn(candidate.QWEN_PRESET.key, name)
            chain = call_chain("persona", "benchmarks/official_persona.py", False, selection=selection)
            self.assertIn(candidate.QWEN_PRESET.name, chain[-1][1])
            args.model = "other-model"
            with self.assertRaisesRegex(ValueError, "model differs"):
                candidate.evaluation(args, selection, embedding_sha256="embedding")


class ConfiguredNativeMergeTests(unittest.TestCase):
    def test_shared_advanced_rejects_changes_to_the_frozen_assembly(self):
        from unittest.mock import patch

        import configured_candidate as candidate

        args = Namespace(candidate_preset=None, candidate_factory=candidate.SHARED_ADVANCED_FACTORY,
                         candidate_config=None, local_archive=True, model=candidate.QWEN_PRESET.target_model, budget=48000, limit=160)
        with patch.object(candidate.subprocess, "check_output", side_effect=[b"", "revision\n"]):
            contract = candidate.evaluation(args, candidate.request(args), embedding_sha256="shared")
        config = contract["config"]
        assembly = {"factory_sha256": config["factory_sha256"], "settings_sha256": config["preset_sdk_sha256"],
                    "preset": candidate.QWEN_PRESET.name, "preset_version": candidate.QWEN_PRESET.version}
        doc = {"protocol": {"evaluation": contract}, "candidate_assembly": assembly,
               "rows": [{"formation_calls": 0, "recall_calls": 0}]}
        candidate.assembly_stats(doc)
        for key in ("settings_sha256", "factory_sha256", "preset_version", "preset"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "differs from protocol"):
                candidate.assembly_stats({**doc, "candidate_assembly": {**assembly, key: "unexpected"}})

    def test_candidate_freeze_binds_the_launched_sdk_gateway_and_budget(self):
        from hashlib import sha256
        import os
        from unittest.mock import patch

        import configured_candidate as candidate
        from product_baseline import fingerprint

        args = Namespace(candidate_preset=None, candidate_factory=candidate.SHARED_ADVANCED_FACTORY,
                         candidate_config=None, local_archive=True, model=candidate.QWEN_PRESET.target_model, budget=48000, limit=160,
                         base_url="https://example.invalid/v1")
        with patch.object(candidate.subprocess, "check_output", side_effect=[b"", "revision\n"]):
            baseline = candidate.evaluation(args, candidate.request(args), embedding_sha256="shared")
        assembly = {"settings_sha256": baseline["config"]["preset_sdk_sha256"]}
        manifest = {"stage": "phase2-preflight-only", "evaluation": baseline,
                    "sdk_tree": "sdk", "factory_tree": "factory", "realized_assembly": assembly,
                    "assembly_sha256": fingerprint(assembly),
                    "endpoint_sha256": sha256(args.base_url.encode()).hexdigest()}

        with TemporaryDirectory() as root:
            path = Path(root) / "manifest.json"
            path.write_text(json.dumps(manifest))
            with patch.dict(os.environ, {candidate.FREEZE_PATH: str(path)}):
                with patch.object(candidate.subprocess, "check_output",
                                  side_effect=[b"", "new runner revision\n", "sdk\n", "factory\n"]):
                    frozen = candidate.evaluation(args, candidate.request(args), embedding_sha256="shared")
                self.assertEqual(frozen["candidate_freeze_sha256"], sha256(path.read_bytes()).hexdigest())
                for change in ({"budget": 50000}, {"base_url": "https://other.invalid/v1"},
                               {"candidate_json_retry_max_tokens": 4096}):
                    changed = Namespace(**{**vars(args), **change})
                    with (
                        patch.object(candidate.subprocess, "check_output",
                                     side_effect=[b"", "new runner revision\n", "sdk\n", "factory\n"]),
                        self.assertRaisesRegex(ValueError, "differ from the frozen Advanced"),
                    ):
                        candidate.evaluation(changed, candidate.request(changed), embedding_sha256="shared")

            retry = Namespace(**vars(args), candidate_json_retry_max_tokens=4096)
            with patch.object(candidate.subprocess, "check_output", side_effect=[b"", "revision\n"]):
                changed = candidate.evaluation(retry, candidate.request(retry), embedding_sha256="shared")
            self.assertNotEqual(changed["config_sha256"], baseline["config_sha256"])
            self.assertEqual(changed["config"]["host_model"],
                             {**baseline["config"]["host_model"], "json_retry_max_tokens": 4096})
            path = path.with_name("retry-manifest.json")
            path.write_text(json.dumps({**manifest, "evaluation": changed}))
            with (patch.dict(os.environ, {candidate.FREEZE_PATH: str(path)}),
                  patch.object(candidate.subprocess, "check_output",
                               side_effect=[b"", "new runner revision\n", "sdk\n", "factory\n"])):
                frozen = candidate.evaluation(retry, candidate.request(retry), embedding_sha256="shared")
            self.assertEqual(frozen["candidate_freeze_sha256"], sha256(path.read_bytes()).hexdigest())

    def test_local_archive_configuration_matches_its_serialized_native_receipt(self):
        from unittest.mock import patch

        import configured_candidate as candidate

        with TemporaryDirectory() as directory:
            embedding = Path(directory)
            (embedding / "manifest.json").write_text("{}")
            args = Namespace(candidate_preset="advanced", candidate_factory=None, candidate_config=None,
                             local_archive=True, model="test", budget=48000, limit=160, embedding_dir=embedding)
            with patch.object(candidate.subprocess, "check_output", side_effect=[b"", "revision\n"]):
                expected = candidate.evaluation(args, candidate.request(args))
            self.assertEqual(expected, json.loads(json.dumps(expected)))

    def test_local_arena_archives_isolated_history_and_reconstructs_wrapped_prompt(self):
        from fastapi.testclient import TestClient

        from audit_local_archive import audit
        from best_memory.ports import EmbeddingModel
        import configured_candidate as candidate
        from local_evaluation import history_directory, write_json
        from memoryarena_backend import make_app

        class StableEmbedding(EmbeddingModel):
            async def embed(self, texts):
                return [(1.0, 0.0) for _ in texts]

        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = Namespace(candidate_preset="advanced", candidate_factory=None, candidate_config=None,
                             local_archive=True, output=root / "travel.json", base_url="http://127.0.0.1:1/v1",
                             model="local-test")
            selection = candidate.request(args)
            write_json(root / "configuration.json", {"evaluation": {"config": {"candidate": selection},
                                                                   "config_sha256": "test-config"}})
            args.output.write_text("{}")
            app = make_app(embedding=StableEmbedding(), configured=(args, selection, "test-token"),
                           logical_timestamps=True)
            with TestClient(app) as http:
                def call(operation, user, **fields):
                    response = http.post(f"/memory/{operation}", json={"user_id": user,
                                         "memory_system_name": "best-memory-hybrid", **fields})
                    response.raise_for_status()
                    return response.json()

                call("initialize", "trip-a")
                call("initialize", "trip-b")
                call("add", "trip-a", chunk="Atlas flight leaves at noon.")
                call("add", "trip-b", chunk="Boreal ferry leaves at dusk.")
                first = call("wrap_user_prompt", "trip-a", question="When does Atlas leave?")["prompt"]
                call("add", "trip-a", chunk="Atlas now leaves at three.")
                second = call("wrap_user_prompt", "trip-a", question="When does Atlas leave now?")["prompt"]
                call("wrap_user_prompt", "trip-b", question="When does Boreal leave?")
            self.assertIn("at noon", first)
            self.assertNotIn("at three", first)
            self.assertIn("at three", second)
            self.assertNotIn("Boreal ferry", second)

            history = history_directory(args, "trip-a")
            original = root / "native-plan.json"
            original.write_text('"official plan"')
            from smoke import digest

            write_json(history / "trajectory.json", {"receipt": "../../../travel.json",
                "native_logs": {"candidate": {"path": "../../../native-plan.json", "sha256": digest(original)}}})
            verified = audit(root)
            self.assertEqual((verified["histories"], verified["contexts"], verified["native_artifacts"]), (2, 3, 1))
            original.write_text('"wrong plan"')
            with self.assertRaisesRegex(ValueError, "artifact differs"):
                audit(root)

    def test_complete_shared_candidate_applies_one_formation_override(self):
        from dataclasses import asdict

        from auxiliary_models import SharedAuxiliaryModels
        from best_memory.ports import Model
        from best_memory.plugins.experience.lessons import ObservedActionLessonProcessor
        from best_memory.plugins.retrieval.ranking import CrossEncoderRanker
        from examples.evaluation_candidate import complete_with_shared_reranker

        class NoGeneration(Model):
            async def complete(self, system, prompt):
                raise AssertionError("Configuration startup must not generate")

        async def verify(config, folder):
            auxiliary = SharedAuxiliaryModels(None, None)
            inputs = {"embedding": auxiliary, "model": NoGeneration(), "storage_root": folder}
            before = complete_with_shared_reranker(config_file=None, **inputs)
            after = complete_with_shared_reranker(config_file=config, **inputs)
            left, right = (asdict(app.config) for app in (before, after))
            baseline = left.pop("bindings")
            changed = right.pop("bindings")
            self.assertEqual(left, right)
            self.assertEqual([binding["name"] for a, binding in zip(baseline, changed, strict=True)
                              if a != binding], ["lessons"])

            async with after:
                lesson = after.runtime.get("lessons", ObservedActionLessonProcessor)
                ranker = after.runtime.get("ranker", CrossEncoderRanker)
                self.assertEqual(lesson.config.max_chars, 4000)
                self.assertIs(ranker.scorer, auxiliary)

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            config = folder / "candidate.toml"
            config.write_text('[bindings.lessons]\nplugin_id = "action.observed_lesson.processor"\n'
                              'options = { max_chars = 4000 }\ndependencies = { model = "model" }\n')
            asyncio.run(verify(config, folder))

    def test_local_agent_sequence_archives_trace_across_sync_runner_and_binds_native_request(self):
        from unittest.mock import patch

        from agentmemorybench_adapter import AgentMemoryBenchMemory, TrajectoryModel
        from audit_local_archive import audit
        from benchmark_online import messages_digest
        from best_memory.ports import EmbeddingModel, Model
        import configured_candidate as candidate
        from local_evaluation import write_json
        from product_baseline import fingerprint

        class FixedEmbedding(EmbeddingModel):
            async def embed(self, texts):
                return [(1.0, 0.0) for _ in texts]

        class NoModel(Model):
            calls = 0

            async def complete(self, system, prompt):
                raise AssertionError("This trace does not contain profile input")

        async def resolve_dialogue_assembly(args, selection, model, storage):
            async with candidate.open_candidate(
                args, selection, FixedEmbedding(), model=model, storage_root=storage,
            ) as (_, _, assembly):
                return fingerprint(assembly)

        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = Namespace(candidate_preset="advanced", candidate_factory=None, candidate_config=None,
                             local_archive=True, output=root / "alfworld.json")
            selection = candidate.request(args)
            write_json(root / "configuration.json", {"evaluation": {"config": {"candidate": selection},
                                                                   "config_sha256": "test-config"}})
            model = NoModel()
            assembly_sha = asyncio.run(resolve_dialogue_assembly(args, selection, model, root / "dialogue"))
            with (
                patch("onnx_embedding.LocalE5", return_value=FixedEmbedding()),
                patch.object(candidate, "active_freeze", return_value=("freeze", {"assembly_sha256": assembly_sha})),
            ):
                memory = AgentMemoryBenchMemory({"candidate": (args, selection), "profile": candidate.CONFIGURED,
                    "archive_task": "household", "embedding_dir": root, "curator_model": TrajectoryModel(model, [])})
            try:
                memory.update_memory("household", [{"role": "assistant", "content": "The mug is near the sink."}], {})
                memory.set_archive_episode(7)
                messages = memory.use_memory("household", [{"role": "user", "content": "Find the mug"}])
                self.assertIn("near the sink", messages[0]["content"])
                write_json(args.output, {"rows": [{"index": 7, "arms": {"best_memory": {
                    "initial_messages_sha": messages_digest(messages), "correct": True}}}]})
            finally:
                memory.close()
            (question,) = tuple((memory.archive_directory / "questions").glob("*.json"))
            self.assertTrue(json.loads(question.read_text())["recall"]["rounds"])
            verified = audit(root)
            self.assertEqual((verified["contexts"], verified["native_message_fingerprints"]), (1, 1))

    def test_capture_restricts_delivered_text_to_public_sources(self):
        from dataclasses import replace

        from best_memory import Evidence, MemoryRef, SourceRef, SpaceRef
        from configured_candidate import reference
        from official_memoryagentbench import capture_candidate_delivery

        space = SpaceRef("test", "public-panel")
        public = SourceRef(space, "inline", "0", "1")
        private = SourceRef(space, "external", "outside", "1")
        hit = Evidence(MemoryRef(space, "note", 1), "Grounded fact.", "", "", "", None, 1, sources=(public,))
        ref = reference(hit.ref)
        self.assertEqual(capture_candidate_delivery([hit], [ref], {public}), [hit.text])
        for denied in (replace(hit, request_only=True), replace(hit, sources=(public, private))):
            self.assertEqual(capture_candidate_delivery([denied, hit], [], {public}), [])
            with self.assertRaisesRegex(ValueError, "outside the public evaluation sources"):
                capture_candidate_delivery([denied], [ref], {public})

    def test_factcon_native_restore_waits_for_search_and_verified_vectors(self):
        from auxiliary_models import AuxiliaryModels
        from factcon_agentmemory import restored_search_stage

        spec = AuxiliaryModels("http://unused.test", "embed", "embed-version", 2, 512, "rerank", 30)
        ready = "[agentmemory] Ready. Triple-stream search active."
        rebuilt = ready + "\n[agentmemory] Search index rebuilt: 2 entries"
        response = {"role": "embedding", "requested_model": "embed", "response_model": "embed-version",
                    "rows": 2, "dimensions": 2}

        self.assertIsNone(restored_search_stage(ready, 2, [response], spec))
        self.assertEqual(restored_search_stage(rebuilt, 2, [response], spec), "rebuilt")
        with self.assertRaisesRegex(ValueError, "did not rebuild every fact"):
            restored_search_stage(rebuilt, 2, [response, {"error": "TimeoutError"}], spec)

        persisted = "[agentmemory] Loaded persisted BM25 index (2 docs)\n"
        self.assertEqual(restored_search_stage(
            persisted + "[agentmemory] Loaded persisted vector index (2 vectors)\n" + ready, 2, [], spec,
        ), "persisted")
        with self.assertRaisesRegex(ValueError, "search index is incomplete"):
            restored_search_stage(persisted + ready, 2, [], spec)

    def test_shared_factcon_control_accepts_the_same_draw_and_rejects_protocol_changes(self):
        from unittest.mock import patch

        import factcon_agentmemory
        import merge_memoryagentbench_shards
        import official_memoryagentbench as runner

        units = [("example-history", 0)]
        row = {"case": "example-history", "index": 0,
               "arms": {"agentmemory": {"correct": True}, "configured": {"correct": False}}}
        previous = {"arms": ["agentmemory", "configured"], "smoke": False, "shard_count": 1,
                    "model": "shared", "screening": {"units": [["example-history", 0]], "control_sha256": "old"}}
        current = {**previous, "screening": {"units": units, "control_sha256": "new"}}
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "previous" / "factcon.json"
            target = root / "current" / "factcon.json"
            origin = {"protocol": previous, "rows": [row]}
            with (patch.object(tiers, "read_control", return_value=(origin, {"receipt_sha256": "verified"})),
                  patch.object(merge_memoryagentbench_shards, "regrade", return_value=2),
                  patch.object(factcon_agentmemory, "import_receipts") as import_receipts):
                reused = runner.load_shared_native_control(source, target, current, units, root, root, root)
                self.assertEqual(reused, {units[0]: row})
                import_receipts.assert_called_once_with(source.parent, target.parent, origin)
                import_receipts.reset_mock()
                with self.assertRaisesRegex(ValueError, "model"):
                    runner.load_shared_native_control(source, target, {**current, "model": "other"},
                                                      units, root, root, root)
                import_receipts.assert_not_called()

    def test_shared_bm25_control_reverifies_the_complete_frozen_draw(self):
        from unittest.mock import patch

        import merge_memoryagentbench_shards
        import official_memoryagentbench as runner
        from benchmark_order import ARM_ORDER, candidate_first_questions

        units = [("history", 0), ("history", 1)]
        arms = ["bm25", "configured"]
        before = {
            "arms": arms, "arm_order": ARM_ORDER, "arm_order_seed": "frozen", "model": "shared",
            "questions": 2, "primary_metric": "substring_exact_match", "split": "dev", "smoke": False,
            "shard_count": 1, "screening": {"units": units, "formal": False, "initial_state": "empty",
                                           "rotation": "2027-W01", "control_sha256": "source"},
        }
        candidate_first = candidate_first_questions(units, before["arm_order_seed"])
        rows = [{"case": case, "index": index,
                 "arm_order": arms[::-1] if (case, index) in candidate_first else arms,
                 "arms": {"bm25": {"correct": True}, "configured": {"correct": False}}}
                for case, index in units]
        current = {**before, "screening": {**before["screening"], "control_sha256": "current"}}
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "origin.json"
            target = root / "current" / "result.json"
            source.write_text(json.dumps({"protocol": before, "rows": rows}))
            with patch.object(merge_memoryagentbench_shards, "regrade", return_value=4) as regrade:
                result = runner.load_shared_bm25_control(source, target, current, units, root, root, root)
                self.assertEqual(result, dict(zip(units, rows, strict=True)))
                self.assertEqual(current["bm25_control"]["reused_questions"], 2)
                self.assertEqual(regrade.call_args.kwargs, {"local_receipt": source, "verify_bm25_request": True})
                regrade.reset_mock()
                with self.assertRaisesRegex(ValueError, "model"):
                    runner.load_shared_bm25_control(source, target, {**current, "model": "different"},
                                                   units, root, root, root)
                with self.assertRaisesRegex(ValueError, "separate development run"):
                    runner.load_shared_bm25_control(source, root / "result.json", current, units, root, root, root)
                source.write_text(json.dumps({"protocol": before, "rows": rows[::-1]}))
                with self.assertRaisesRegex(ValueError, "complete cold native BM25"):
                    runner.load_shared_bm25_control(source, target, current, units, root, root, root)
                regrade.assert_not_called()

    def test_native_reference_coverage_counts_contiguous_delivered_text_and_output_exhaustion(self):
        from collections import Counter

        from merge_memoryagentbench_shards import count_reference_presence

        stats = {"agentmemory": Counter(), "configured": Counter()}
        rows = [{"index": 0, "arms": {
            "agentmemory": {"correct": True, "finish_reason": "stop"},
            "configured": {"correct": False, "finish_reason": "length"},
        }}]
        count_reference_presence(
            stats, rows, ["The office is in New York."], [("Where?", ["New York"], "example")],
            ["Where?"], str.casefold, None,
            {(0, "agentmemory"): ["New", "The office is in New York."], (0, "configured"): ["New", "York"]},
        )
        self.assertEqual(stats["agentmemory"]["history_only_visible"], 1)
        self.assertEqual(stats["agentmemory"]["history_only_visible_quartile_3"], 1)
        self.assertEqual(sum(v for k, v in stats["configured"].items() if "_quartile_" in k), 0)
        self.assertEqual(stats["configured"]["history_only_visible"], 0)
        self.assertEqual(stats["configured"]["history_only_errors_missing"], 1)
        self.assertEqual(stats["configured"]["history_only_length_errors_missing"], 1)

    def test_factcon_native_recall_is_audited_in_both_arm_orders(self):
        from contextlib import asynccontextmanager, nullcontext
        from importlib import import_module
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch

        import factcon_agentmemory
        import official_memoryagentbench as runner
        from best_memory import BestMemory

        # 保留先导入的 C 扩展。模块替身退出时不应把 NumPy 一并移出缓存。
        import_module("numpy")
        phase_calls = []

        def capture(service, phase, identity, operation, *args):
            phase_calls.append((phase, identity))
            return operation(*args), {"phase": phase}

        @asynccontextmanager
        async def candidate(*args, **kwargs):
            async with BestMemory() as app:
                yield app, SimpleNamespace(calls=0), {}

        client = SimpleNamespace(add=lambda _: None, flush=lambda: {"facts": 1},
                                 query=lambda *_: ["The workshop is on Friday."])
        native = SimpleNamespace(AgentMemoryClient=lambda *_: client)
        query = "When is the workshop?"
        history = ([client.query()[0]], [(query, ["Friday"], str(i)) for i in range(2)], [query, query])
        case = "synthetic-history"
        units = [(case, 0), (case, 1)]
        protocol = dict(primary_metric="accuracy", arms=["agentmemory", "configured"],
                        memory_profiles={"configured": "configured"}, model="synthetic", thinking=False,
                        generation_max_length=10, planning=None, passage_selection=None, shared_passage_prefix=0,
                        embedding_manifest=None)
        official = (None, None, None, None, lambda *_: "", None)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            aux = root / "manifest.json"
            aux.write_text("{}")
            args = Namespace(output=root / "receipt.json", compare_source_order=False, candidate_preset="advanced",
                             candidate_factory=None, candidate_config=None, local_archive=False, control={},
                             factcon_agentmemory_runtime=root, embedding_dir=root, shared_auxiliary=False,
                             passage_cache=None, evidence_only=True, budget=1000, limit=5, baseline="agentmemory")
            modules = {"methods.agentmemory": native, "rank_bm25": SimpleNamespace(BM25Okapi=None)}
            with (patch.dict(sys.modules, modules),
                  patch.object(factcon_agentmemory, "start", return_value=nullcontext(("local",))),
                  patch.object(factcon_agentmemory, "capture", side_effect=capture),
                  patch.object(runner, "official_conversation", return_value=history),
                  patch.object(runner.configured, "open_candidate", new=candidate)):
                asyncio.run(runner.run(args, {"sub_dataset": "synthetic"}, {case: {}}, units, protocol,
                                       official, {units[1]}))
            arms = [row["arms"]["agentmemory"] for row in json.loads(args.output.read_bytes())["rows"]]
        self.assertEqual(phase_calls, [("formation", [case]), ("recall", [case, 0]), ("recall", [case, 1])])
        self.assertTrue(all(arm["native_recall_embedding_receipt"] == {"phase": "recall"} for arm in arms))

    def test_bm25_snapshot_restores_each_history_before_native_recall(self):
        from contextlib import asynccontextmanager
        from hashlib import sha256
        from types import SimpleNamespace
        from unittest.mock import patch

        from benchmark_order import ARM_ORDER
        from best_memory.ports import EmbeddingModel
        from local_evaluation import read_archived_question
        import official_memoryagentbench as runner
        from product_baseline import fingerprint

        class Encoder(EmbeddingModel):
            def __init__(self):
                self.audit, self.transport_failures = [], []

            async def embed(self, texts):
                self.audit.extend(texts)
                return [(1.0, 0.0)] * len(texts)

        @asynccontextmanager
        async def auxiliary(*args, **kwargs):
            yield Encoder()

        @asynccontextmanager
        async def client(*args, **kwargs):
            async def create(**request):
                choice = SimpleNamespace(message=SimpleNamespace(content="Friday"), finish_reason="stop")
                return SimpleNamespace(model="fixture", choices=[choice], usage=None)
            yield SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

        async def exercise(root):
            histories = {case: ([f"The {case} workshop is on Friday."], [("When?", ["Friday"], 0)], ["workshop"])
                         for case in ("blue", "red")}
            units = [(case, 0) for case in histories]
            cold = root / "cold" / "eventqa-full.json"
            official = (None, None, lambda message, **_: [{"content": message}], None, lambda *_: "", None)

            async def run(cold_start, manifest="verified"):
                output = cold if cold_start else root / "restored" / cold.name
                args = Namespace(output=output, compare_source_order=False, candidate_preset="recommended",
                                 candidate_factory=None, candidate_config=None, local_archive=True,
                                 factcon_agentmemory_runtime=None, shared_auxiliary=True, embedding_dir=root,
                                 evidence_only=False, generation_gate=None, base_url="unused", budget=1000,
                                 limit=5, baseline="bm25", model="fixture", split="dev", screen="l2-3",
                                 dataset=root, reuse_control=None, session_order=False, save_snapshots=cold_start,
                                 compare_from=None if cold_start else cold,
                                 selection=dict(panel="eventqa-full", units=units, units_sha256=fingerprint(units),
                                                formal=False, method="stratified", tier="l2-3", rotation="fixed"))
                protocol = dict(primary_metric="exact_match", arms=["bm25", "configured"],
                                memory_profiles={"configured": "configured"}, model="fixture", thinking=False,
                                generation_max_length=10, planning=None, passage_selection=None, shared_passage_prefix=0,
                                auxiliary_manifest=manifest, embedding_manifest=manifest, assigned_cases=list(histories),
                                evaluation={"track": "configured", "commit": "fixture"},
                                sdk_recall_input=runner.SDK_RECALL_INPUT,
                                temperature=0, budget=1000, arm_order=ARM_ORDER, arm_order_seed="fixed")
                args.control = tiers.bind(args, protocol, args.baseline)
                await runner.run(args, {"sub_dataset": "synthetic"}, histories, units, protocol, official,
                                 runner.candidate_first_questions(units, "fixed"))
                receipt = json.loads(output.read_bytes())
                stats = tiers.summarize(output, "bm25", "configured")
                self.assertEqual(stats["valid"], len(units))
                for row in receipt["rows"]:
                    _, _, packet = read_archived_question(output, row["case"], row["index"], row)
                    actual_query = row["arms"]["configured"]["recall_query_sha256"]
                    self.assertEqual(actual_query, sha256(b"workshop").hexdigest())
                    self.assertEqual(packet["recall"]["recall_query_sha256"], actual_query)
                if cold_start:
                    output.with_suffix(".verified.json").write_text(json.dumps(stats))
                return receipt["rows"]

            with (patch.dict("os.environ", {"BEST_MEMORY_API_KEY": "fixture"}),
                  patch("openai.AsyncOpenAI", client),
                  patch.object(runner, "official_conversation", side_effect=lambda _m, _n, _c, data: data),
                  patch.object(runner, "open_shared_auxiliary", new=auxiliary),
                  patch.object(runner, "native_grade", return_value={"correct": True})):
                stored = await run(True)
                restored = await run(False)
                with self.assertRaisesRegex(ValueError, "frozen panel or execution contract"):
                    await run(False, manifest="different")

            self.assertEqual([row["formation_auxiliary_audit"] for row in stored],
                             [[history[0][0]] for history in histories.values()])
            self.assertEqual([row["formation_auxiliary_audit"] for row in restored], [[], []])
            for old, new in zip(stored, restored, strict=True):
                for arm in old["arms"]:
                    self.assertEqual(old["arms"][arm]["context_sha256"], new["arms"][arm]["context_sha256"])
                    self.assertEqual(new["arms"][arm]["answer_calls"], 1)

        with TemporaryDirectory() as directory:
            asyncio.run(exercise(Path(directory)))

    def test_native_answer_concurrency_preserves_per_question_order_and_receipt_counts(self):
        import asyncio
        from contextlib import asynccontextmanager
        from types import SimpleNamespace
        from unittest.mock import patch

        import official_memoryagentbench as runner
        from best_memory import BestMemory

        class Baseline:
            def __init__(self, tokens):
                pass

            def get_scores(self, tokens):
                return [1.0]

        async def exercise(root):
            slow = asyncio.Event()
            starts, persisted = [], []
            active, peak = 0, 0

            async def create(**kwargs):
                nonlocal active, peak
                question = kwargs["messages"][0]["content"].splitlines()[-1]
                starts.append(question)
                active += 1
                peak = max(peak, active)
                if question == "slow":
                    await slow.wait()
                active -= 1
                choice = SimpleNamespace(message=SimpleNamespace(content="Friday"), finish_reason="stop")
                return SimpleNamespace(model="synthetic", choices=[choice], usage=None)

            @asynccontextmanager
            async def client(*args, **kwargs):
                yield SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

            @asynccontextmanager
            async def candidate(*args, **kwargs):
                async with BestMemory() as app:
                    yield app, SimpleNamespace(calls=0), {}

            def persist(path, receipt):
                persisted.append([row["index"] for row in receipt["rows"]])
                runner_save(path, receipt)
                if persisted == [[1]]:
                    slow.set()

            unit = "synthetic-history"
            units = [(unit, 0), (unit, 1)]
            args = Namespace(output=root / "receipt.json", compare_source_order=False, candidate_preset="advanced",
                             candidate_factory=None, candidate_config=None, local_archive=False, control={},
                             factcon_agentmemory_runtime=None, shared_auxiliary=False, passage_cache=None,
                             evidence_only=False, generation_gate=None, base_url="unused", budget=1000, limit=5,
                             baseline="bm25", shard_count=1, screen="l2-2", dataset=root)
            protocol = dict(primary_metric="exact_match", arms=["bm25", "configured"],
                            memory_profiles={"configured": "configured"}, model="synthetic", thinking=False,
                            generation_max_length=10, planning=None, passage_selection=None, shared_passage_prefix=0,
                            embedding_manifest=None, temperature=0, budget=1000, answer_jobs=2)
            history = (["The workshop is on Friday."], [("slow", ["Friday"], 0), ("fast", ["Friday"], 1)],
                       ["slow", "fast"])
            official = (None, None, lambda message, **_: [{"content": message}], None, lambda *_: "", None)
            runner_save = runner.atomic_json
            with (patch.dict("sys.modules", {"rank_bm25": SimpleNamespace(BM25Okapi=Baseline)}),
                  patch.dict("os.environ", {"BEST_MEMORY_API_KEY": "fixture"}),
                  patch("openai.AsyncOpenAI", client),
                  patch.object(runner, "official_conversation", return_value=history),
                  patch.object(runner.configured, "open_candidate", new=candidate),
                  patch.object(runner, "native_grade", return_value={"correct": True}),
                  patch.object(runner, "atomic_json", side_effect=persist)):
                await asyncio.wait_for(runner.run(args, {"sub_dataset": "synthetic"}, {unit: {}}, units,
                                                  protocol, official, {units[1]}), timeout=5)
            receipt = json.loads(args.output.read_bytes())
            self.assertEqual(persisted, [[1], [0, 1]])
            self.assertEqual(starts, ["slow", "fast", "fast", "slow"])
            self.assertEqual(peak, 2)
            for row, order in zip(receipt["rows"], (["bm25", "configured"], ["configured", "bm25"]), strict=True):
                self.assertEqual(row["arm_order"], order)
                self.assertEqual(list(row["arms"]), order)
                self.assertEqual([arm["answer_calls"] for arm in row["arms"].values()], [1, 1])

        with TemporaryDirectory() as directory:
            asyncio.run(exercise(Path(directory)))

    def test_merge_checks_the_complete_ordered_development_screen(self):
        from merge_memoryagentbench_shards import merge
        from omni_dialogue import digest

        units = [["a:0", 0], ["a:0", 1], ["a:0", 2]]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "redial.json"
            panel = root / "panel.json"
            panel.write_text(json.dumps({"panels": {"dev": units}}))
            screen = {"units": [units[0], units[2]], "formal": False}
            protocol = {"split": "dev", "smoke": False, "panel_sha": digest(panel),
                        "screening": screen, "shard_count": 1, "shard_index": 0,
                        "questions": 2, "assigned_cases": ["a:0"], "arms": ["bm25", "full_context"]}
            selected = [{"case": case, "index": index} for case, index in screen["units"]]
            receipt = {"protocol": protocol, "rows": selected}

            path.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                merge([path], panel, "dev")
            actual, rows = merge([path], panel, "dev", development_screen=True)
            self.assertEqual(rows, selected)
            self.assertEqual(actual["screening"], screen)
            self.assertEqual(actual["questions"], 2)

            for selected_units in ([units[2], units[0]], [units[0], units[0]], [units[0], ["b:0", 0]]):
                screen["units"] = selected_units
                path.write_text(json.dumps(receipt))
                with self.assertRaisesRegex(ValueError, "differs from its frozen panel"):
                    merge([path], panel, "dev", development_screen=True)

            screen["units"] = [units[0], units[2]]
            receipt["rows"] = selected[:1]
            path.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                merge([path], panel, "dev", development_screen=True)

    def test_development_prefix_preserves_the_native_plan_and_rejects_gaps(self):
        from merge_memoryagentbench_shards import merge
        from omni_dialogue import digest

        units = [["a:0", 0], ["a:0", 2], ["b:0", 1]]
        with TemporaryDirectory() as directory:
            panel = Path(directory) / "panel.json"
            panel.write_text(json.dumps({"panels": {"dev": units}}))
            path = panel.with_name("redial.json")
            protocol = {"split": "dev", "smoke": False, "panel_sha": digest(panel),
                        "screening": {"units": units, "formal": False}, "shard_count": 1, "shard_index": 0,
                        "questions": 3, "assigned_cases": ["a:0", "b:0"], "arms": ["bm25", "full_context"]}
            expected = [{"case": case, "index": index} for case, index in units]
            path.write_text(json.dumps({"protocol": protocol, "rows": expected[:2]}))
            actual, rows = merge([path], panel, "dev", development_screen=True, completed_prefix=True)
            self.assertEqual(rows, expected[:2])
            self.assertEqual(actual["questions"], 3)
            self.assertEqual(actual["screening"]["units"], units)
            self.assertTrue(actual["completed_prefix"])
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                merge([path], panel, "dev", development_screen=True)
            for rows in ([], expected[1:], [expected[0], expected[2]], [expected[0]] * 2):
                path.write_text(json.dumps({"protocol": protocol, "rows": rows}))
                with self.assertRaisesRegex(ValueError, "frozen evaluation window"):
                    merge([path], panel, "dev", development_screen=True, completed_prefix=True)

    def test_rejects_different_effective_assemblies_across_shards(self):
        from merge_memoryagentbench_shards import merge
        from omni_dialogue import digest
        from product_baseline import fingerprint

        settings = {"candidate": {"preset": None, "factory": None}, "model": "model", "budget_chars": 48000,
                    "limit": 10, "host_embedding_sha256": "embedding"}
        contract = {"track": "configured", "schema": 2, "commit": "sdk", "config": settings,
                    "config_sha256": fingerprint(settings)}
        assembly = {"factory_sha256": None, "settings_sha256": "agreed", "eager_processors": ["form"]}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            panel = root / "panel.json"
            cases = ["a:0", "b:0"]
            panel.write_text(json.dumps({"panels": {"dev": [[case, 0] for case in cases]}}))
            receipts = []
            for i, case in enumerate(cases):
                path = root / f"shard-{i}.json"
                path.write_text(json.dumps({
                    "protocol": {
                        "split": "dev", "smoke": False, "panel_sha": digest(panel), "engine_commit": "sdk",
                        "model": "model", "budget": 48000, "limit": 10, "embedding_manifest": "embedding",
                        "evaluation": contract, "shard_count": 2, "shard_index": i, "assigned_cases": [case],
                        "questions": 1, "arms": ["agentmemory", "configured"],
                    },
                    "candidate_assembly": assembly,
                    "rows": [{"case": case, "index": 0, "formation_calls": 1, "recall_calls": 0}],
                }))
                receipts.append(path)
            protocol, _ = merge(receipts, panel, "dev")
            self.assertEqual(protocol["candidate_assembly_sha256"], fingerprint(assembly))
            changed = json.loads(receipts[1].read_text())
            changed["candidate_assembly"]["settings_sha256"] = "different"
            receipts[1].write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError, "assembly differs"):
                merge(receipts, panel, "dev")


class ShoppingReceiptTests(unittest.IsolatedAsyncioTestCase):
    def test_native_store_detects_worker_exit_after_readiness(self):
        from io import BytesIO
        from unittest.mock import Mock, patch

        from official_memoryarena_shopping import native_store

        process = Mock()
        process.poll.side_effect = [None, None, -9, -9]
        with TemporaryDirectory() as work, \
                patch("official_memoryarena_shopping.subprocess.Popen", return_value=process), \
                patch("official_memoryarena_shopping.urlopen", return_value=BytesIO(b'"ok"')):
            root = Path(work)
            with native_store(root, root / "python", root, root, "fixture.store", 1) as (url, require_running):
                self.assertTrue(url.startswith("http://127.0.0.1:"))
                require_running()
                with self.assertRaisesRegex(RuntimeError, "Official WebShop exited with status -9"):
                    require_running()
        process.terminate.assert_not_called()

    def test_mage_gateway_audit_requires_native_call_count_and_response_model(self):
        from audit_mage_webshop import audit_gateway
        from product_baseline import fingerprint

        protocol = {"model": "qwen", "endpoint": "http://test/v1", "panel_sha256": "panel",
                    "temperature": 1.0, "agent_budget": 4096, "generation_gate": "shared"}
        contract = {"group": 1, "model": "qwen", "endpoint_sha256": fingerprint(protocol["endpoint"]),
                    "panel_sha256": "panel", "gate": "shared", "original_shopping_receipt_sha256": "run",
                    "temperature": 1.0, "top_p": 1, "thinking": False, "output_tokens": 4096, "timeout": 180}
        request = {"model": "qwen", "temperature": 1.0, "top_p": 1, "thinking": False,
                   "max_tokens": 4096, "timeout_seconds": 180, "request_sha256": "a" * 64}
        skipped = dict(request, verified_response=False, error="APITimeoutError")
        received = dict(request, verified_response=True, response_model="qwen", visible_chars=10)
        with TemporaryDirectory() as work:
            directory = Path(work)
            (directory / "contract.json").write_text(json.dumps(contract))
            requests = directory / "qwen.jsonl"
            requests.write_text("\n".join(map(json.dumps, (skipped, received))))
            self.assertEqual(audit_gateway(directory, protocol, 1, "run", 1)["transport_errors"], 1)
            with self.assertRaisesRegex(ValueError, "differ from native model calls"):
                audit_gateway(directory, protocol, 1, "run", 2)
            requests.write_text(json.dumps(dict(received, response_model="other")))
            with self.assertRaisesRegex(ValueError, "Unexpected MAGE gateway response"):
                audit_gateway(directory, protocol, 1, "run", 1)

    def test_shopping_empty_stop_is_retried_as_the_same_unusable_request(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch

        from audit_mage_webshop import audit_gateway
        from official_memoryarena_math import GatewayChatClient
        from product_baseline import fingerprint

        def completion(content, reason):
            return SimpleNamespace(model="qwen", choices=[SimpleNamespace(
                finish_reason=reason, message=SimpleNamespace(content=content, tool_calls=[]),
            )])

        empty = completion("  ", "stop")
        received = completion("Done", "stop")
        create = Mock(side_effect=[empty, received, completion(None, "length")])
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        protocol = {"model": "qwen", "endpoint": "http://test/v1", "panel_sha256": "panel",
                    "temperature": 1.0, "agent_budget": 4096, "generation_gate": "shared"}
        contract = {"group": 1, "model": "qwen", "endpoint_sha256": fingerprint(protocol["endpoint"]),
                    "panel_sha256": "panel", "gate": "shared", "original_shopping_receipt_sha256": "run",
                    "temperature": 1.0, "top_p": 1, "thinking": False, "output_tokens": 4096,
                    "timeout": 180, "retry_empty_stop": True}
        request = {"model": "qwen", "temperature": 1.0, "messages": [{"role": "user", "content": "Shop"}]}
        with TemporaryDirectory() as work, patch("official_memoryarena_math.sleep"):
            directory = Path(work)
            (directory / "contract.json").write_text(json.dumps(contract))
            path = directory / "qwen.jsonl"
            gateway = GatewayChatClient(client, "qwen", 4096, False, audit=[], receipt=path,
                                        temperature=1.0, retry_empty_stop=True)
            self.assertIs(gateway.create(**request), received)
            self.assertEqual(create.call_args_list[0], create.call_args_list[1])
            verified = audit_gateway(directory, protocol, 1, "run", 1)
            self.assertEqual((verified["attempts"], verified["verified_responses"], verified["empty_stop_retries"],
                              verified["transport_errors"]), (2, 1, 1, 0))
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            rows[1]["request_sha256"] = "a" * 64
            path.write_text("\n".join(map(json.dumps, rows)) + "\n")
            with self.assertRaisesRegex(ValueError, "retry of an empty MAGE response"):
                audit_gateway(directory, protocol, 1, "run", 1)
            with self.assertRaisesRegex(RuntimeError, "finish_reason=length"):
                gateway.create(**request)
            self.assertEqual(create.call_count, 3)

    def test_shopping_delivery_audit_rejects_a_different_native_prompt(self):
        from audit_shopping_delivery import verify_prompt
        from product_baseline import fingerprint

        source = {"source_id": "0", "source_version": "1", "connection_id": "inline",
                  "space": {"tenant_id": "memoryarena", "space_id": "shopping-1"}}
        query = "Find another bag."
        context = "The previous bag was blue."
        prompt = f"<memory_context>\n{context}\n</memory_context>\nUser: {query}"
        packet = {"question": {"text": query}, "context": context, "evidence": [{"ref": source}],
                  "requests": {"memory_prompt": prompt},
                  "results": {"history_size": 1, "context_sha256": fingerprint(context)}}
        delivery = {"history_size": 1, "question_sha256": fingerprint(query), "chars": len(context) + 1,
                    "context_sha256": fingerprint(context), "order": [fingerprint(["SourceRef", source])]}
        self.assertTrue(verify_prompt(packet, delivery, prompt))
        with self.assertRaisesRegex(ValueError, "Native Shopping prompt differs"):
            verify_prompt(packet, delivery, prompt.replace("blue", "red"))

    def test_shopping_episode_batch_preserves_original_writes_and_next_step_visibility(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch

        from evaluation_display import phase_latency
        from official_memoryarena_shopping import evaluate_arm

        batches = []
        native_writes = []
        clock = 0.0

        class Environment:
            def reset(self):
                nonlocal clock
                clock += .1

            def step(self):
                nonlocal clock
                clock += .01

        def episode(*, memory, step_num):
            self.assertEqual(len(batches), step_num - 1)
            env = Environment()
            env.reset()
            memory.wrap_user_prompt(f"step-{step_num}")
            entries = [f"action-{step_num}", f"observation-{step_num}"]
            for entry in entries:
                env.step()
                memory.add(entry)
            self.assertEqual(len(batches), step_num - 1)
            return {"memory_entries": entries, "turns": [None, None], "done": True, "error": None}

        def task(args, task_file, dirs):
            result = []
            for step in range(1, 7):
                runner.run_episode(memory=runner.get_memory_system(), step_num=step)
                result.append({"step": step, "log_file": str(task_file)})
            return {"task_id": "shopping", "steps": result, "result_file": str(task_file)}

        runner = SimpleNamespace(EnvironmentClient=Environment, run_episode=episode, ensure_output_dirs=lambda *a, **kw: {},
                                 get_memory_system=lambda: None, process_task_file=task)
        memory = SimpleNamespace(add=native_writes.append, wrap_user_prompt=lambda query: query,
                                 add_many=lambda items: batches.append(tuple(items)))
        scorer = SimpleNamespace(compute_reward_for_step=lambda *a, **kw: {
            "components": {"attribute_judge": {"error": False}},
        })
        with TemporaryDirectory() as root, patch("official_memoryarena_shopping.monotonic", side_effect=lambda: clock), patch(
            "official_memoryarena_shopping.run_opening",
            side_effect=lambda _, run, kwargs, seed: (run(**kwargs), {}),
        ):
            path = Path(root) / "task.json"
            path.write_text(json.dumps({"steps": [{} for _ in range(6)]}))
            result = evaluate_arm(runner, memory, SimpleNamespace(), path, Path(root), scorer, {}, None, None,
                                  batch_episode=True)
        self.assertTrue(result["valid"])
        self.assertEqual(native_writes, [])
        self.assertEqual(batches, [(f"action-{step}", f"observation-{step}") for step in range(1, 7)])
        timing = phase_latency("shopping", {"rows": [{"arms": {"candidate": result}}]}, "candidate")
        for stage, (count, milliseconds) in {
            "environment_reset": (6, 100), "environment_action": (12, 10), "interaction_completion": (6, 120),
        }.items():
            with self.subTest(stage=stage):
                self.assertEqual(timing[stage]["n"], count)
                self.assertAlmostEqual(timing[stage]["p95"], milliseconds)

    def test_screening_balances_whole_development_groups(self):
        from prepare_memoryarena_shopping_panel import minimum_paired_steps, select_groups

        dev = [{"id": index, "family": family} for index, family in enumerate(("a", "a", "b", "b", "c", "c"))]
        holdout = [{"id": 10, "family": "d"}]
        panel = {"panels": {"dev": dev, "holdout": holdout}}
        self.assertEqual([row["id"] for row in select_groups(panel, "dev", screen_groups=4)], [0, 2, 4, 1])
        self.assertEqual(select_groups(panel, "dev"), dev)
        self.assertEqual(select_groups(panel, "holdout"), holdout)
        with self.assertRaisesRegex(ValueError, "partial development panel"):
            select_groups(panel, "holdout", screen_groups=2)
        self.assertEqual(minimum_paired_steps(False, 20), 100)

    async def test_completed_receipt_reserves_the_same_context_budget(self):
        from contextlib import asynccontextmanager
        from functools import partial
        from unittest.mock import AsyncMock, patch

        from best_memory import BestMemory
        from best_memory.plugins.injection import resolve_context
        from product_baseline import BUDGET, LIMIT, ProductSession
        from shopping_receipts import ShoppingReceiptMemory

        observe = AsyncMock()
        recall = AsyncMock(return_value=())

        @asynccontextmanager
        async def recommended(embedding, *, allow_host_reservation, **options):
            self.assertTrue(allow_host_reservation)
            async with BestMemory(environ={}) as app:
                async def retain(*args, **kwargs):
                    await observe(*args, **kwargs)
                    return await app.engine.observe(*args, **kwargs)

                yield ProductSession(retain, AsyncMock(), recall, partial(resolve_context, app.engine))

        receipt = "  Purchase #1: B123456789 ($11.00)"
        observation = f"Step 1:\nEnv Observation: checkout\n{receipt}\nScore: 1\nDone: "
        with patch("memoryarena_backend.product_memory", recommended):
            memory = ShoppingReceiptMemory("session", None, BUDGET, LIMIT)
            await memory.start()
            try:
                await memory.add(observation + "False")
                self.assertNotIn(receipt, await memory.wrap_user_prompt("next step"))
                self.assertEqual(recall.await_args.args[2], BUDGET)
                await memory.add(observation + "True")
                prompt = await memory.wrap_user_prompt("next step")
                self.assertIn(receipt, prompt)
                self.assertNotIn("Score: 1", prompt)
                self.assertEqual(recall.await_args.args[2], BUDGET - len(receipt) - 1)
                self.assertEqual(recall.await_args.kwargs["limit"], LIMIT - 1)
                self.assertEqual(observe.await_count, 2)
            finally:
                await memory.close()


    async def test_configured_receipts_keep_advanced_settings_and_archive_evidence(self):
        from best_memory.ports import EmbeddingModel
        from configured_candidate import request
        from memoryarena_backend import ArenaMemory
        from product_baseline import BUDGET, LIMIT
        from shopping_receipts import ShoppingReceiptMemory

        class FixedEmbedding(EmbeddingModel):
            async def embed(self, texts):
                return [(1.0, 0.0) for _ in texts]

        receipt = "  Purchase #1: B123456789 ($11.00)"
        chunk = f"Step 1:\nEnv Observation: checkout\n{receipt}\nDone: True"
        with TemporaryDirectory() as directory:
            args = Namespace(candidate_preset="advanced", candidate_factory=None, candidate_config=None,
                             local_archive=True, output=Path(directory) / "shopping.json", model="unused")
            host = (args, request(args), None)
            control = ArenaMemory("history", FixedEmbedding(), BUDGET, LIMIT, assembly=host,
                                  archive_attempt="control")
            variant = ShoppingReceiptMemory("history", FixedEmbedding(), BUDGET, LIMIT, assembly=host,
                                            deliveries=[], archive_attempt="variant")
            await control.start()
            await variant.start()
            try:
                self.assertEqual(control.configured_assembly, variant.configured_assembly)
                self.assertNotEqual(control.archive_directory, variant.archive_directory)
                self.assertEqual(await control.wrap_user_prompt("next"), await variant.wrap_user_prompt("next"))
                path, = (variant.archive_directory / "questions").glob("*.json")
                opening = json.loads(path.read_text())
                self.assertEqual(opening["results"]["injected_count"], 0)
                await variant.add(chunk)
                prompt = await variant.wrap_user_prompt("What was purchased?")
                self.assertTrue(prompt.startswith("<memory_context>\n" + receipt + "\n"))
            finally:
                await variant.close()
                await control.close()

            questions = [json.loads(path.read_text()) for path in
                         (variant.archive_directory / "questions").glob("*.json")]
            delivered, = [row for row in questions if row["index"] == 2]
            self.assertEqual(delivered["results"]["injected_count"], 1)
            self.assertEqual(delivered["requests"]["memory_prompt"], prompt)
            evidence = delivered["evidence"][0]
            self.assertEqual(evidence["ref"]["source_id"], "0")
            span, = evidence["spans"]
            self.assertEqual(chunk[span["start_char"]:span["end_char"]], receipt)


class ConfiguredPassageCacheTests(unittest.TestCase):
    def test_batch_reuse_preserves_values_and_isolated_candidate_namespaces(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        import numpy as np

        from development_passages import PassageCache
        from product_baseline import E5_SHA

        def encoder(value):
            instance = SimpleNamespace(
                manifest_sha256=E5_SHA, cache_queries=False, np=np, batch_size=16, cache={},
            )
            instance._calculate = Mock(side_effect=lambda texts: instance.cache.update(
                {text: (value,) * 384 for text in texts}
            ))
            return instance

        with TemporaryDirectory() as directory:
            root = Path(directory)
            texts = ("first", "second")
            original = encoder(0.25)
            PassageCache(root, candidate_scope=("checkout", "config-a")).encode(original, texts)
            warm = PassageCache(root, candidate_scope=("checkout", "config-a"))
            cached = encoder(0.5)
            warm.encode(cached, texts)
            cached._calculate.assert_not_called()
            self.assertEqual(cached.cache, original.cache)
            self.assertEqual(warm.reused, len(texts))

            other = PassageCache(root, candidate_scope=("checkout", "config-b"))
            separate = encoder(0.75)
            other.encode(separate, texts)
            separate._calculate.assert_called_once_with(texts)
            self.assertNotEqual(separate.cache, original.cache)
            warm.encode(cached, texts[::-1])
            cached._calculate.assert_called_once_with(texts[::-1])


class OmniEvidenceReplayTests(unittest.IsolatedAsyncioTestCase):
    async def test_persona_run_and_native_replay_use_the_persisted_episode(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch

        from best_memory.ports import EmbeddingModel, PairScorer
        from configured_candidate import request
        from omni_persona_candidate import run_history, verify

        class Encoder(EmbeddingModel, PairScorer):
            async def embed(self, texts):
                return [(1.0, 0.0)] * len(texts)

            async def score(self, query, texts):
                return [1.0] * len(texts)

        async def answer(client, model, context, query, options):
            result = await client.chat.completions.create(model=model, temperature=0,
                messages=[{"role": "user", "content": f"{context}\n{query}\n{options}"}])
            return result.choices[0].message.content, None

        note = {"notes": [{"title": "Evening delivery", "content": "Use the north entrance at night.",
                           "subject": "user", "evidence": [{"index": 0, "quote": "use the north entrance"}],
                           "restriction": None}]}
        replies = [SimpleNamespace(model="model", usage=None,
                                  choices=[SimpleNamespace(message=SimpleNamespace(content=payload), finish_reason="stop")])
                   for payload in (json.dumps(note), "A")]
        create = AsyncMock(side_effect=replies)
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        native = SimpleNamespace(pm_response=answer, extract_choice_answer=lambda output, label: (output == label, None))
        history = [("conversation", "message", None, "user", "For night deliveries use the north entrance.")]
        protocol = {"model": "model", "answer_thinking": False, "answer_max_tokens": 64,
                    "budget": 1000, "count": 1}
        identity = {"case": "case", "index": 0, "row_idx": 8}
        task = (identity, None, "Which entrance for night deliveries?", ["north", "east"], "A", None)
        with (
            TemporaryDirectory() as temporary,
            patch.dict(sys.modules, {"personamem_v2.pm_responses": native}),
            patch("omni_persona_candidate.persona.history", return_value=history),
        ):
            root = Path(temporary)
            config = root / "candidate.toml"
            config.write_text('''processors = ["semantic_events"]
eager_processors = ["semantic_events"]

[bindings.semantic_events]
plugin_id = "review.processor"
dependencies.reviewer = "semantic"

[bindings.semantic]
plugin_id = "semantic.episode.review"
dependencies = { store = "store", model = "model" }

[bindings.composer.options]
coverage = false
coverage_exempt_layers = []
''')
            args = Namespace(output=root / "paired.json", model="model", candidate_preset=None,
                candidate_factory="examples.evaluation_candidate:shared_advanced_from_config", candidate_config=config,
                local_archive=True, budget=1000, limit=12)
            rows, _ = await run_history(args, request(args), protocol, [task], Encoder(), client)
            self.assertTrue(any("Use the north entrance at night." in str(call.kwargs["messages"])
                                for call in create.await_args_list[1:]))
            arm = rows[0]["arms"]["configured"]
            self.assertTrue(arm["correct"])
            self.assertIn("delivery_archive", arm)
            selected = [(task, {"context": ""})]
            report = await verify(protocol, selected, {8: rows[0]}, receipt=args.output)
            self.assertEqual(report["verified"]["candidate_grades"], 1)
            question, = root.glob("tasks/paired/history-*/questions/*.json")
            saved = json.loads(question.read_bytes())
            episode = next(item for item in saved["evidence"] if item["layer"] == "episode")
            episode["ref"]["space"]["space_id"] = "different-case"
            question.write_text(json.dumps(saved))
            with self.assertRaisesRegex(ValueError, "different dialogue history"):
                await verify(protocol, selected, {8: rows[0]}, receipt=args.output)

    async def test_live_profile_fact_and_original_replay_without_body_in_receipt(self):
        from dataclasses import replace
        from datetime import UTC, datetime
        from unittest.mock import AsyncMock

        from best_memory import AccessContext, BestMemory, MemoryRef, SpaceRef, TextSpan
        from best_memory.ports import EmbeddingModel, Model
        from best_memory.text import project_spans
        from configured_candidate import reference
        from omni_dialogue import history_source
        from omni_delivery import delivery_recipe, render_context, replay_delivery

        space = SpaceRef("evaluation", "example")
        access = AccessContext("evaluation", "user", {space}, {space})
        body = 'I prefer "PDF" for long reports.'
        row = ("session", "message", datetime(2026, 12, 1, tzinfo=UTC), "user", body)
        history = {"message": row}
        source = history_source(space, 0, row)
        model = AsyncMock(spec=Model)
        model.complete_json.return_value = {"reports": [{"index": 0, "predicate": "preference"}]}
        async with BestMemory.advanced(AsyncMock(spec=EmbeddingModel), model) as app:
            receipts = await app.engine.observe(access, space, [source])
            fact_ref, = (receipt.ref for receipt in receipts if isinstance(receipt.ref, MemoryRef))
            fact = await app.engine.read_evidence(access, fact_ref)
            original = await app.engine.read_evidence(access, source.ref)
        hits = (project_spans(fact, (TextSpan(0, 12), TextSpan(18, 30))),
                project_spans(original, (TextSpan(2, 10),)))
        context, refs = render_context(hits, 1000, None, ref_name=reference)
        recipe = delivery_recipe(hits, refs, context, space, history, 1000)
        self.assertIsNotNone(recipe)
        self.assertNotIn(body, json.dumps(recipe))
        wire = json.loads(json.dumps(recipe))
        self.assertEqual(replay_delivery(wire, space, history, 1000), (context, refs))
        self.assertIsNone(delivery_recipe((hits[0], replace(hits[1], request_only=True)),
                                          refs, context, space, history, 1000))
        wire[0][4] = [0, 1]
        with self.assertRaisesRegex(ValueError, "Invalid profile fact recipe"):
            replay_delivery(wire, space, history, 1000)

    async def test_conditioned_profile_replays_from_inside_confirmed_quote(self):
        from best_memory import AccessContext, BestMemory, SourceSelector, SpaceRef
        from best_memory.plugins.facts.contracts import MemoryAtom
        from best_memory.plugins.facts.profile import profile_fact_ref
        from configured_candidate import reference
        from omni_dialogue import history_source
        from omni_delivery import delivery_recipe, render_context, replay_delivery

        space = SpaceRef("evaluation", "example")
        access = AccessContext("evaluation", "user", {space}, {space})
        prefix, statement = "For invoices I use PDF. ", "For draft reports I prefer CSV."
        row = ("session", "message", None, "user", prefix + statement)
        history = {row[1]: row}
        source = history_source(space, 0, row)
        quote = (len(prefix), len(row[4]))
        conditions = {"context": "draft reports"}
        ref = profile_fact_ref(source.ref, quote, conditions=conditions)
        selector = SourceSelector(source.ref, dict(zip(("start_char", "end_char"), quote, strict=True)))
        atom = MemoryAtom(ref, "user", "preference", statement, (source.ref,),
                          source_selectors=(selector,), conditions=conditions)
        async with BestMemory(environ={}) as app:
            await app.engine.observe(access, space, [source])
            await app.engine.publish(access, atom.revision("conditioned-profile"))
            profile = await app.engine.read_evidence(access, ref)

        context, refs = render_context((profile,), 1000, None, ref_name=reference)
        recipe = delivery_recipe((profile,), refs, context, space, history, 1000)
        packed = json.dumps(recipe)
        self.assertNotIn(statement, packed)
        self.assertNotIn("draft reports", packed)
        wire = json.loads(packed)
        self.assertEqual(replay_delivery(wire, space, history, 1000), (context, refs))
        wire[0][-1]["context"] = [4, 12]
        with self.assertRaisesRegex(ValueError, "outside its confirmed quote"):
            replay_delivery(wire, space, history, 1000)


class ConfiguredFullTests(unittest.TestCase):
    def test_full_shopping_checks_native_scores_and_counts_post_opening_steps(self):
        from unittest.mock import patch

        from full_protocol import full_receipt
        from official_memoryarena_shopping import ARMS, summarize
        from product_baseline import fingerprint

        config = {"candidate": {"factory": "example:factory", "preset": None}}
        contract = {"track": "configured", "schema": 2, "config": config,
                    "config_sha256": fingerprint(config), "commit": "checkout", "candidate_freeze_sha256": "freeze"}
        score = {"reward": .25, "success": False}
        rows = [{"arms": {ARMS[0]: {"valid": True, "scores": [score] * 6},
                          ARMS[1]: {"valid": i != 20, "scores": [score] * 6, "formation_calls": 1,
                                    "recall_calls": 0}}} for i in range(21)]
        receipt = {"split": "dev", "development_sha256": None, "rows": rows,
                   "summary": summarize(rows),
                   "candidate_assembly": {"factory_sha256": "factory"},
                   "protocol": {"evaluation": contract, "memory_profile": "configured", "transition_fields": None,
                                "generation_gate": "shared"}}
        with TemporaryDirectory() as directory, patch("full_protocol.verify_scope", return_value="manifest"):
            path = Path(directory) / "shopping.json"
            args = (path, "shopping", ARMS, "checkout", ["--split", "dev"])
            path.write_text(json.dumps(receipt))
            result = full_receipt(*args, configured_contract=contract)
            self.assertEqual((result["attempted"], result["failed"], result["valid"]), (21, 1, 100))
            self.assertEqual(result["shopping_metrics"]["valid_steps"], 120)
            self.assertTrue(result["native_audit_pending"])

            receipt["summary"]["arms"][ARMS[1]]["ps"] = .5
            path.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "Invalid WebShop paired steps"):
                full_receipt(*args, configured_contract=contract)
            receipt["screen_groups"] = 21
            path.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "frozen Advanced Shopping"):
                full_receipt(*args, configured_contract=contract)

    def test_full_dialogue_binds_configured_receipt_to_requested_assembly(self):
        from copy import deepcopy
        from unittest.mock import patch

        from full_protocol import full_receipt
        from product_baseline import fingerprint

        arms = ("maasv-public", "configured")
        config = {"candidate": {"factory": "example:factory", "preset": None}, "model": "test-model",
                  "budget_chars": 60000, "limit": 160, "host_embedding_sha256": "embedding"}
        contract = {"track": "configured", "schema": 2, "config": config,
                    "config_sha256": fingerprint(config), "commit": "checkout"}
        row = {"formation_calls": 1, "recall_calls": 0, "arms": {
            arms[0]: {"correct": False},
            arms[1]: {"correct": True, "formation_calls": 1, "recall_calls": 0},
        }}
        receipt = {"protocol": {"evaluation": contract, "model": "test-model", "split": "full",
                                "budget": 60000, "limit": 160, "embedding_manifest": "embedding",
                                "published_replay": {"profile": arms[0]}, "profiles": list(arms),
                                "engine_commit": "checkout", "concurrency": 1},
                   "candidate_assembly": {"factory_sha256": "factory", "scheduled_processors": []},
                   "rows": [deepcopy(row) for _ in range(100)]}
        failed = deepcopy(row)
        failed["arms"][arms[0]] = {"error": "NoAnswer"}
        receipt["rows"].append(failed)
        with TemporaryDirectory() as directory, patch("full_protocol.verify_scope", return_value="manifest"):
            path = Path(directory) / "longmemeval-s.json"
            path.write_text(json.dumps(receipt))
            args = (path, "longmemeval-s", arms, "checkout", [])
            result = full_receipt(*args, configured_contract=contract)
            self.assertEqual((result["attempted"], result["valid"], result["failed"]), (101, 100, 1))
            self.assertEqual(result["candidate_assembly"], receipt["candidate_assembly"])
            self.assertFalse(result["independence_verified"])
            with self.assertRaisesRegex(ValueError, "frozen product"):
                full_receipt(*args)
            with self.assertRaisesRegex(ValueError, "requested dialogue candidate"):
                full_receipt(*args, configured_contract=dict(contract, schema=1))
            receipt["rows"][0]["arms"][arms[1]]["formation_calls"] = 0
            path.write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "usage differs"):
                full_receipt(*args, configured_contract=contract)


class EvaluationDisplayTests(unittest.TestCase):
    def test_project_verdict_is_scoped_to_the_matched_primary_control(self):
        from project_sota import verdict

        def classify(score, *, valid=2, matched=True, opponent="memos-oss"):
            return verdict("locomo", opponent, "准确率", valid, .5, score, matched=matched)

        self.assertIn("本轮 SOTA", classify(.50001))
        self.assertNotIn("本轮 SOTA", classify(.5))
        self.assertNotIn("本轮 SOTA", classify(.4))
        self.assertNotIn("本轮 SOTA", classify(1., matched=False))
        self.assertNotIn("本轮 SOTA", classify(1., opponent="full_context"))
        self.assertNotIn("本轮 SOTA", classify(None, valid=0))

    def test_travel_project_win_does_not_transfer_across_metrics_or_probes(self):
        from dataclasses import asdict
        from hashlib import sha256
        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from product_baseline import MODEL
        from project_sota import panel_verdicts

        arms = ("hy-memory", "best-memory-hybrid")
        stats = {"valid": 5, "arms": {a: {"score": 0.} for a in arms},
                 "native_metrics": {a: {"sps": i, "ps": 0., "sr": 0.} for i, a in enumerate(arms)},
                 "auxiliary_receipts": {"embedding": {"verified": True, "requests": 1}},
                 "external_comparison": {"name": arms[0], "recall_errors": [], "verified_generation": 1},
                 "native_generation": {a: {"verified": 1} for a in arms}}
        runtime = {"host": "T440-24", "evaluation": {"config": {"model": MODEL}}}
        with TemporaryDirectory() as root:
            path = Path(root) / "auxiliary/manifest.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"configuration": asdict(AuxiliaryModels.load(DEFAULT_PATH))}))
            protocol = {"auxiliary_manifest": sha256(path.read_bytes()).hexdigest()}

            def results():
                return panel_verdicts(Path(root), "travel", stats, arms, protocol, runtime)

            self.assertEqual([line.split()[0] for line in results() if "本轮 SOTA" in line], ["SPS"])
            runtime["host"] = "other"
            self.assertFalse(any("本轮 SOTA" in line for line in results()))
            runtime["host"] = "T440-24"
            protocol["agent_final_response"] = {"step": 30}
            self.assertFalse(any("本轮 SOTA" in line for line in results()))

    """展示层不能泄露鉴权数据，也不能把复用的历史耗时算进本轮。"""

    def test_travel_retries_empty_response_without_advancing_the_native_agent(self):
        import sys
        from types import ModuleType, SimpleNamespace
        from unittest.mock import Mock, patch

        from official_memoryarena_travel import agent_generation_settings, audit_agent_generation, run_agent

        def completion(body, reason="stop"):
            return SimpleNamespace(model="qwen", choices=[SimpleNamespace(
                finish_reason=reason, message=SimpleNamespace(content=body, tool_calls=[]),
            )])

        clients = ModuleType("env.env_systems.travel_planner_env.clients")
        clients.openai_client = SimpleNamespace(OpenAI=None)
        request = {"model": "qwen", "temperature": 0, "messages": [{"role": "user", "content": "Plan a trip."}]}
        with TemporaryDirectory() as work, patch.dict(sys.modules, {clients.__name__: clients}), \
                patch("official_memoryarena_math.sleep"):
            for reason in ("stop", "length"):
                enabled = reason == "length"
                settings = agent_generation_settings(thinking=False, development=True, retry_empty_length=enabled)
                expected = {"requests": 2, "verified": 1, "empty_stop_retries": int(not enabled)}
                if enabled:
                    expected["empty_length_retries"] = 1
                for name in ("best-memory-hybrid", "hy-memory"):
                    with self.subTest(name=name, finish_reason=reason):
                        returned = completion("Itinerary")
                        create = Mock(side_effect=[completion("", reason), returned])
                        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

                        def official_step():
                            result = clients.openai_client.OpenAI().chat.completions.create(**request)
                            self.assertIs(result, returned)

                        runner = SimpleNamespace(main=Mock(side_effect=official_step))
                        config = {"memory": {"memory_system_name": name}, "agent": {"model_name": "qwen"}}
                        calls, error = run_agent(runner, config, Path(work), client, settings, False, None, False)
                        runner.main.assert_called_once_with()
                        self.assertIsNone(error)
                        self.assertEqual(create.call_count, 2)
                        self.assertEqual(*create.call_args_list)
                        self.assertEqual(audit_agent_generation(calls, settings, "qwen"),
                                         expected)
                        if reason == "length":
                            unconfigured = agent_generation_settings(thinking=False, development=True)
                            with self.assertRaisesRegex(ValueError, "Unverified retry of an empty Travel response"):
                                audit_agent_generation(calls, unconfigured, "qwen")
                        calls[1]["request_sha256"] = "0" * 64
                        with self.assertRaisesRegex(ValueError, "Unverified retry of an empty Travel response"):
                            audit_agent_generation(calls, settings, "qwen")

    def test_repeat_travel_command_preserves_the_frozen_generation_options(self):
        from shlex import split

        from evaluation_display import repeat_command

        gate = Path("/data/shared gate")
        args = Namespace(tier="quick", rotation="frozen", jobs=1, root=Path("/data/assets"), generation_gate=gate,
                         travel_no_agent_thinking=True, travel_validation_probe=True, travel_retry_empty_length=True,
                         travel_hy_memory_url="http://127.0.0.1:18953")
        command = split(repeat_command(args, ["travel"]))
        self.assertEqual(command[command.index("--generation-gate") + 1], str(gate))
        self.assertIn("--travel-no-agent-thinking", command)
        self.assertIn("--travel-retry-empty-length", command)
        self.assertIn("--travel-validation-probe", command)
        self.assertEqual(command[command.index("--travel-hy-memory-url") + 1], args.travel_hy_memory_url)

        args.travel_validation_probe = False
        args.travel_agent_timeout_seconds = 300
        args.travel_memory_timeout_seconds = 1800
        args.candidate_freeze = Path("/data/frozen advanced.json")
        command = split(repeat_command(args, ["travel"]))
        self.assertEqual(command[command.index("--travel-agent-timeout-seconds") + 1], "300")
        self.assertEqual(command[command.index("--travel-memory-timeout-seconds") + 1], "1800")
        self.assertEqual(command[command.index("--candidate-freeze") + 1], str(args.candidate_freeze))

    def test_shopping_displays_group_success_and_six_step_progress_separately(self):
        from evaluation_display import result_lines

        arms = ("long_context", "best-memory-hybrid")
        stats = {"attempted": 2, "valid": 1, "failed": 1, "shopping_metrics": {"valid_groups": 1, "valid_steps": 6, "arms": {
            arms[0]: {"sr": 0, "ps": .50}, arms[1]: {"sr": 0, "ps": .25},
        }}}
        doc = {"protocol": {"evaluation": {"config": {"candidate": {"preset": "advanced"}}}},
               "rows": [{"arms": {arms[1]: {"formation_calls": 1, "recall_calls": 0}}}]}
        report = "\n".join(result_lines("shopping", stats, arms, doc))
        self.assertIn("共同有效 1/2 组", report)
        self.assertIn("有效步骤 6", report)
        self.assertIn("PS  长上下文 50.00% · BestMemory Advanced 25.00% · 候选相对对照 -25.00 个百分点", report)
        self.assertIn("SR  长上下文 0.00% · BestMemory Advanced 0.00%", report)

    def test_shopping_generation_audit_keeps_agent_and_judge_sampling_distinct(self):
        from official_memoryarena_shopping import ARMS, generation_counts

        protocol = {"model": "shared", "temperature": 1.0, "agent_budget": 4096, "judge_budget": 4096,
                    "evaluation": {"config": {"host_model": {"max_tokens": 2048}}}}
        common = {"model": "shared", "top_p": 1, "thinking": False, "max_tokens": 4096,
                  "verified_response": True, "response_model": "shared"}
        audit = {"agent": [dict(common, temperature=1)], "judge": [dict(common, temperature=0)], "memory": []}
        self.assertEqual(generation_counts({"generation_audit": audit}, ARMS[0], protocol)["judge"],
                         {"requests": 1, "verified": 1})
        audit["judge"][0]["temperature"] = 1
        with self.assertRaisesRegex(ValueError, "role contract"):
            generation_counts({"generation_audit": audit}, ARMS[0], protocol)

    def test_published_context_reanswer_does_not_establish_a_strongest_competitor(self):
        from evaluation_display import result_lines

        arms = ("counterparts-public", "configured")
        stats = {"attempted": 2, "valid": 1, "failed": 1, "reused": 0, "arms": {
            arms[0]: {"score": 1.0, "answer_judge_calls": None},
            arms[1]: {"score": 0.0, "answer_judge_calls": None},
        }}
        document = {
            "protocol": {"evaluation": {"config": {"candidate": {"preset": "advanced"}}},
                         "published_replay": {"profile": arms[0]}},
            "rows": [{"arms": {arms[0]: {"correct": True}, arms[1]: {"correct": False}}},
                     {"arms": {arms[0]: {"correct": True}, arms[1]: {"correct": None}}}],
        }
        report = "\n".join(result_lines("locomo", stats, arms, document))
        self.assertIn("发布上下文同环境重答", report)
        self.assertIn("最强对照待验证", report)
        self.assertIn("BestMemory Advanced 0.0%（0/1）", report)

    def test_travel_uses_official_percentage_points_for_native_metrics(self):
        from evaluation_display import result_lines

        arms = ("long_context", "best-memory-hybrid")
        stats = {"attempted": 7, "valid": 7, "failed": 0, "reused": 0, "arms": {
            name: {"score": 1/7, "answer_judge_calls": None} for name in arms
        }, "native_metrics": {
            arms[0]: {"sps": 100.0, "ps": 14.285714285714285, "sr": 0.0},
            arms[1]: {"sps": 65.03401360544217, "ps": 14.285714285714285, "sr": 0.0},
        }}
        document = {
            "protocol": {"evaluation": {"config": {}}},
            "rows": [{"case": "travel-group", "arms": {name: {"correct": i == 0} for name in arms}}
                     for i in range(7)],
        }
        report = "\n".join(result_lines("travel", stats, arms, document))
        self.assertIn("100.00% · best-memory-hybrid 65.03%", report)
        self.assertIn("-34.97 个百分点 · 共同有效 1 组 / 7 人", report)
        self.assertIn("原生 PS  长上下文 14.29%", report)

    def test_travel_reports_background_calls_once_per_group_and_separates_host_lifecycle(self):
        from evaluation_display import assembly_lines

        stats = {"candidate_assembly_sha256": "fixture", "candidate_assembly": {
            "host_lifecycle": {"write_wait": "accepted"}, "storage": "store", "recall": "recall",
            "eager_processors": ["form"], "scheduled_processors": ["form"], "bindings": [],
        }}
        rows = [{"case": case, "arms": {}, "formation_calls": 0, "recall_calls": 0, "delivery": {
            "background_before_recall": {"model_attempts": attempts, "model_received": received},
        }} for case, attempts, received in (("first", 2, 1), ("first", 7, 4), ("second", 5, 5))]
        document = {"protocol": {"evaluation": {"candidate_freeze_sha256": "frozen"}}, "rows": rows}
        report = "\n".join(assembly_lines("travel", stats, (), document, answer_usage=False))
        self.assertIn("统一装配清单摘要  frozen", report)
        self.assertIn("候选后台形成收件  9/12 次", report)
        self.assertIn("同步处理器  无", report)
        self.assertIn("定时处理器  form", report)

    def test_factcon_reports_output_limit_on_jointly_valid_arms_with_receipts(self):
        from evaluation_display import result_lines

        arms = ("agentmemory", "configured")
        units = [["history", i] for i in range(3)]
        screen = {"panel": "factcon-sh262k", "formal": False, "method": "stratified", "units": units,
                  "units_sha256": tiers.fingerprint(units), "tier": "dev-pool", "rotation": "fixed",
                  "control_sha256": "test"}
        stopped = {"correct": True, "finish_reason": "stop"}
        capped = {"correct": False, "finish_reason": "length"}
        outcomes = [(stopped, capped), ({**stopped, "finish_reason": "length"}, {"correct": True}),
                    (capped, {"error": "Interrupted"})]
        document = {
            "protocol": {"evaluation": {"track": "development", "config": {}}, "screening": screen,
                         "generation_max_length": 10},
            "rows": [{"case": "history", "index": i, "arms": dict(zip(arms, result, strict=True))}
                     for i, result in enumerate(outcomes)],
        }
        with TemporaryDirectory() as directory:
            receipt = Path(directory) / "factcon-sh262k.json"
            receipt.write_text(json.dumps(document))
            stats = tiers.summarize(receipt, *arms)
        self.assertEqual(stats["answer_completion"]["arms"], {
            "agentmemory": {"observed": 2, "finish_reasons": {"stop": 1, "length": 1}, "length_incorrect": 0},
            "configured": {"observed": 1, "finish_reasons": {"length": 1}, "length_incorrect": 1},
        })
        stats["baseline_auxiliary_receipts"] = {"formation_requests": 3, "formation_vectors": 3,
                                                "recall_requests": 1, "rerank_requests": 0, "audited_questions": 1}
        report = "\n".join(result_lines("factcon-sh262k", stats, arms, document))
        self.assertIn("原生 agentmemory 形成向量 3 次 · 召回向量 1 次 · 已核对 1 题", report)
        self.assertIn("1/2（其中 0 题答错）", report)
        self.assertIn("1/1（其中 1 题答错）", report)

    def test_progress_only_emits_completed_counters_once(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from evaluation_display import Progress

        with TemporaryDirectory() as directory, redirect_stdout(StringIO()) as console:
            progress = Progress(Path(directory))
            with (Path(directory) / "locomo.log").open("wb", buffering=0) as log:
                log.write(b"1 / 5 private-data")
                progress.update(["locomo"])
                self.assertFalse(console.getvalue())
                log.write(b"\n")
                progress.update(["locomo"])
                progress.update(["locomo"])
            self.assertEqual(len(console.getvalue().splitlines()), 1)
            self.assertNotIn("private-data", console.getvalue())

    def test_gateway_strips_credentials_and_private_routes(self):
        from evaluation_display import gateway

        self.assertEqual(gateway("https://user:secret@host:4000/private/secret?token=secret#secret"),
                         "https://host:4000")

    def test_persona_time_excludes_cached_answers(self):
        from evaluation_display import persona_details

        row = dict(category="preference", requested_arms=["best_memory"], recall_seconds=0.1,
                   source_refs=[], evidence_count=0, arms={"full_context": dict(correct=True, seconds=80),
                                                          "best_memory": dict(correct=True, seconds=1.5)})
        highlights, _ = persona_details({"rows": [row]}, ("full_context", "best_memory"))
        self.assertIn("1.500", " ".join(highlights))


class ArenaDeliveryTests(unittest.TestCase):
    """区分原生输入中的历史、占位与嵌套轨迹，不从裁判或日志摘要推断交付。"""

    def test_travel_selection_can_change_only_after_history_diverges(self):
        from compare_screens import travel_delivery_audit

        def step(case, i, history, selected, order):
            return {"case": case, "index": i,
                    "delivery": {"history_size": i, "history_sha256": history, "question_sha256": str(i),
                                 "selection_sha256": selected, "order": order, "ranges": [], "context_sha256": str(order)}}

        start = step("a", 1, "base", "plan", [0])
        other = step("b", 1, "second", "plan", [0])
        left = [start, step("a", 2, "same", "both", [1, 0]), step("a", 3, "old", "last", [2]), other]
        right = [start, step("a", 2, "same", "both", [0, 1]), step("a", 3, "new", "all", [0, 1, 2]), other]
        self.assertEqual(travel_delivery_audit(left, right), {
            "unchanged": 2, "order": 1, "selection": 0, "different_history": 1, "first_different_history": {"a": 3},
        })
        right[2]["delivery"]["history_sha256"] = "old"
        with self.assertRaises(ValueError):
            travel_delivery_audit(left, right)
        self.assertEqual(travel_delivery_audit(left, right, plugin="boundary.compose")["selection"], 1)
        right[2]["delivery"]["selection_sha256"] = "last"
        with self.assertRaises(ValueError):
            travel_delivery_audit(left, right, plugin="boundary.compose")
        original = step("projection", 1, "same", "full", [0])
        projected = step("projection", 1, "same", "groups", [0])
        projected["delivery"].update(ranges=[["0", 5, 25]], context_sha256="projected")
        with self.assertRaises(ValueError):
            travel_delivery_audit([original], [projected], plugin="boundary.compose")
        self.assertEqual(travel_delivery_audit([original], [projected], plugin="travel.fields")["selection"], 1)

    def test_travel_role_labels_change_rendering_without_changing_projected_ranges(self):
        from compare_screens import travel_delivery_audit
        from product_baseline import TRAVEL_FIELDS, TRAVEL_ROLES

        context = dict(history_size=1, history_sha256="base", question_sha256="question",
                       selection_sha256="fields", order=[0], ranges=[["0", 1, 10]], context_sha256="fields-only")
        left = dict(case="a", index=1, delivery=context)
        right = dict(left, delivery=dict(context, context_sha256="labeled"))
        changes = travel_delivery_audit([left], [right], plugin=TRAVEL_ROLES)
        self.assertEqual((changes["rendering"], changes["selection"], changes["order"]), (1, 0, 0))
        with self.assertRaises(ValueError):
            travel_delivery_audit([left], [right], plugin=TRAVEL_FIELDS)

    def test_search_excerpt_must_bind_the_observed_version_and_offsets(self):
        from audit_search_windows import verify_delivery
        from best_memory import Evidence, SourceRef, SpaceRef, TextSpan
        from product_baseline import selection_digest

        space = SpaceRef("replay", "history")
        ref = SourceRef(space, "inline", "0", "1")
        item = Evidence(ref, "aa", "", "", "", None, 0, (ref,), spans=(TextSpan(0, 2),))
        record = dict(order=[0], ms=1, cost=3, ranges=1, sources=1, offsets=[["0", 0, 2]],
                      selection=selection_digest([item]))
        self.assertEqual(verify_delivery(record, space, ["aaaa"], 2), {0})
        # 相同文字但不同原文位置，或证据尚未发生，都不能通过。
        with self.assertRaises(ValueError):
            verify_delivery(dict(record, offsets=[["0", 2, 4]]), space, ["aaaa"], 2)
        with self.assertRaises(ValueError):
            verify_delivery(record, space, [], 2)

    def test_search_word_counts_distinguish_whole_sources_and_cut_words(self):
        from audit_search_windows import query_coverage

        record = dict(order=[0, 1], offsets=[["1", 0, 8]], headers=0, query_terms=3, matched_terms=1)
        history = ["cat dog", "cat barnacle"]
        query = {"cat", "dog", "barn"}
        self.assertEqual(query_coverage(record, history, query), ({"cat"}, {"cat", "dog"}))
        with self.assertRaises(ValueError):
            query_coverage(dict(record, matched_terms=2), history, query)

    def test_placeholder_order_does_not_count_as_solution_order(self):
        from audit_arena_delivery import delivery, summarize

        history = {0: "initial", 1: "one\n</memory_context>\nUser: nested", 2: "two"}
        steps = [
            {**delivery("\n".join(history[i] for i in order), history, 100, "\n"), "control_body_chars": 1}
            for order in ((1, 0), (2, 0, 1))
        ]
        sources = [{"chars": len(history[i]), "trace_chars": 0} for i in (1, 2)]
        summary = summarize([{"steps": steps, "sources": sources}], 100)
        self.assertEqual((summary["inverted"], summary["only_placeholder_inverted"]), (1, 1))

    def test_only_complete_unique_visible_sources_can_explain_a_delivery(self):
        from audit_arena_delivery import delivery

        history = {1: "aaa", 2: "bbb"}
        self.assertEqual(delivery("None", history, 3, " ")["fits"], [])
        for body in ("aaa bb", "aaa aaa", "aaa future"):
            with self.assertRaises(ValueError):
                delivery(body, history, 32, " ")
        with self.assertRaises(ValueError):
            delivery("aaa bbb", history, 7, " ")


class FrozenProductRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_json_array_options_preserve_the_frozen_runtime_check(self):
        from dataclasses import replace
        from unittest.mock import patch

        from product_baseline import BudgetComposer, E5_SHA, LocalE5, product_memory

        embedding = object.__new__(LocalE5)
        embedding.cache_queries, embedding.manifest_sha256 = False, E5_SHA
        async with product_memory(embedding):
            pass

        init = BudgetComposer.__init__

        def changed(composer, config, **kwargs):
            init(composer, replace(config, timeline=True), **kwargs)

        with patch.object(BudgetComposer, "__init__", changed):
            with self.assertRaisesRegex(ValueError, "Changed composer options"):
                async with product_memory(embedding):
                    self.fail("A changed composer reached the frozen product entry point")


class EvaluationTierTests(unittest.TestCase):
    def test_os_native_replay_accepts_only_the_exact_completed_prefix(self):
        from replay_os_interaction import verify_sequence

        panel = [18, 73, 4]
        prefix = [{"index": 18}, {"index": 73}]
        verify_sequence(panel, prefix, completed_prefix=True)
        verify_sequence(panel, [*prefix, {"index": 4}], completed_prefix=False)
        for records in ([], [{"index": 73}], [{"index": 18}, {"index": 4}], prefix * 2):
            with self.subTest(records=records), self.assertRaisesRegex(ValueError, "frozen development sequence"):
                verify_sequence(panel, records, completed_prefix=True)
        with self.assertRaisesRegex(ValueError, "frozen development sequence"):
            verify_sequence(panel, prefix, completed_prefix=False)

    def test_os_native_replay_reuses_only_an_unchanged_verified_prefix(self):
        from hashlib import sha256
        from replay_os_interaction import ORIGINAL_REPLAY_SHA, load_verified_prefix

        protocol = {"panel": [7, 8], "split": "dev", "baseline": "skill_nudge_stream_icl"}
        row = {"index": 7, "arms": {"best_memory": {"correct": True}, "skill_nudge_stream_icl": {"correct": False}},
               "traces": {"best_memory": [{"role": "assistant"}],
                          "skill_nudge_stream_icl": [{"role": "assistant"}, {"role": "assistant"}]}}
        current = {"protocol": protocol, "rows": [row, {"index": 8}]}
        with TemporaryDirectory() as directory:
            prefix = Path(directory) / "snapshot.json"
            audit = Path(directory) / "verified.json"
            prefix.write_text(json.dumps({"protocol": protocol, "rows": [row]}))
            previous = {"receipt_sha256": sha256(prefix.read_bytes()).hexdigest(), "replay_sha256": ORIGINAL_REPLAY_SHA,
                        "completed_prefix": True, "attempted": 1, "planned": 2, "verified_arms": 2,
                        "exact_trace_arms": 1, "actions": 3, "ungraded": 0, "valid": 1, "best_memory": 1,
                        "skill_nudge_stream_icl": 0, "changed_arms": [{"index": 7, "arm": "best_memory"}]}
            audit.write_text(json.dumps(previous))
            counts, changed, reuse = load_verified_prefix(prefix, audit, current)
            self.assertEqual(counts["actions"], 3)
            self.assertEqual(changed, previous["changed_arms"])
            self.assertEqual(reuse["attempted"], 1)
            changed_row = {**row, "traces": {**row["traces"], "best_memory": []}}
            with self.assertRaisesRegex(ValueError, "same frozen run"):
                load_verified_prefix(prefix, audit, {**current, "rows": [changed_row, {"index": 8}]})
            for change in ({"actions": 4}, {"replay_sha256": "wrong"}, {"receipt_sha256": "wrong"},
                           {"changed_arms": [{"index": 8, "arm": "best_memory"}]}):
                audit.write_text(json.dumps({**previous, **change}))
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Prior OS audit"):
                    load_verified_prefix(prefix, audit, current)

    """抽样、缓存和正式验收必须彼此隔离。"""

    def test_release_stage_keeps_full_development_scope_and_requires_frozen_controls(self):
        import sys
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        with patch.object(sys, "path", [str(Path(__file__).parents[1]), *sys.path]):
            from scripts import eval as launch

        def resolve(stage, panel, *options):
            command = ["eval.py", "--remote", "unused", "--stage", stage, "--panels", panel,
                       "--base-url", "https://example.invalid", *options]
            with patch.object(sys, "argv", command), patch.object(launch, "run_remote") as send, \
                    redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                launch.main()
                native = send.call_args.args[2]
                return native[native.index("--tier") + 1]

        shared = ("--auxiliary-config", "/shared.toml", "--generation-gate", "/gate", "--candidate-freeze", "/frozen")
        self.assertEqual(resolve("candidate", "factcon-sh32k"), "check-20")
        self.assertEqual(resolve("release", "factcon-sh32k", *shared,
                                 "--factcon-agentmemory-runtime", "/worker"), "dev-pool")
        with self.assertRaises(SystemExit):
            resolve("release", "factcon-sh32k", *shared)
        with self.assertRaises(SystemExit):
            resolve("release", "longmemeval-s", *shared, "--development-prefix=3")
        with self.assertRaises(SystemExit):
            resolve("release", "longmemeval-s", *shared, "--tier", "full")

    def test_coverage_counts_valid_pairs_only_in_the_same_frozen_run(self):
        from dataclasses import asdict
        from hashlib import sha256

        from auxiliary_models import DEFAULT_PATH, AuxiliaryModels
        from preset_coverage import panel_coverage
        from product_baseline import MODEL

        manifest = json.dumps({"configuration": asdict(AuxiliaryModels.load(DEFAULT_PATH))}).encode()
        config = {"model": MODEL, "host_embedding_sha256": sha256(manifest).hexdigest()}
        contract = {"commit": "a", "config": config, "track": "configured"}
        frozen = {"evaluation": contract, "assembly_sha256": "installed", "endpoint_sha256": "gateway"}
        runtime = {"host": "T440-24", "endpoint_sha256": "gateway",
                   "evaluation": dict(contract, track="development", candidate_freeze_sha256="fixed")}
        stats = {"valid": 99, "attempted": 120, "failed": 21, "arms": {"skill_nudge_stream_icl": {}, "best_memory": {}},
                 "candidate_assembly_sha256": "installed"}
        run = {"runtime": runtime, "tier": "dev-pool", "phase": "development", "formal": False, "panels": ["alfworld"],
               "evidence_only": False, "commit": "a", "failures": {}, "results": {"alfworld": stats}}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "auxiliary").mkdir()
            (root / "auxiliary/manifest.json").write_bytes(manifest)
            (root / "status.json").write_text('{"state":"partial"}')

            def covered():
                (root / "summary.json").write_text(json.dumps(run))
                return panel_coverage(root, "alfworld", "fixed", frozen)[1]

            self.assertFalse(covered())
            stats.update(valid=100, failed=20)
            self.assertTrue(covered())
            stats["candidate_assembly_sha256"] = "different"
            self.assertFalse(covered())
            stats["candidate_assembly_sha256"] = "installed"
            runtime["evaluation"]["candidate_freeze_sha256"] = "older"
            self.assertFalse(covered())

    def test_grouping_audit_rejects_order_only_drift_when_selection_matches(self):
        from compare_screens import contiguous_delivery
        from unittest.mock import patch

        def row(order):
            arm = dict(evidence=order, selection_sha256="same", evidence_ranges={k: [[0, 1]] for k in order})
            return [{"case": "a", "index": "0", "arms": {"recommended": arm}}]

        history = [("s", "a"), ("s", "b"), ("s", "gap"), ("s", "c"), ("s2", "d")]
        with TemporaryDirectory() as root, patch("omni_dialogue.cases", return_value=[("a", history, [])]):
            path = Path(root) / "data.json"
            path.write_text("[]")
            before = row(["b", "d", "a", "c"])
            ok = contiguous_delivery("locomo", path, before, row(["a", "b", "d", "c"]))
            self.assertEqual((ok["adjacent"], ok["reversed"]), (1, 1))
            with self.assertRaises(ValueError):
                contiguous_delivery("locomo", path, before, row(["a", "b", "c", "d"]))

    def test_screen_report_keeps_only_joint_scores_and_groups_duplicate_histories(self):
        from screen_report import paired_metrics

        def row(case, control, candidate):
            return {"case": case, "arms": {"base": {"score": control}, "sdk": {"score": candidate}}}

        doc = {"protocol": {"screening": {"method": "stratified"}, "primary_metric": "recsys_recall@5"},
               "rows": [row("same:0", 0.25, 1), row("same:1", 0.75, 0.5), row("excluded:2", None, 1)]}
        result = paired_metrics("redial", doc, ("base", "sdk"), Path("."))
        self.assertEqual((result["difference"], result["wins"], result["losses"]), (0.25, 1, 1))
        self.assertEqual(result["groups"], 1)
        self.assertIsNone(result["group_bootstrap_95"])

    def test_search_screen_keeps_native_progress_for_complete_groups_only(self):
        units = [["a", 0], ["b", 0]]
        screen = {"panel": "search", "formal": False, "method": "stratified", "units": units,
                  "units_sha256": tiers.fingerprint(units), "tier": "dev-pool", "rotation": "fixed",
                  "control_sha256": "test"}
        left = {"correct": False, "progress": 0.5, "steps": [{}, {}]}
        right = {"correct": True, "progress": 1.0, "steps": [{}, {}]}
        protocol = {"screening": screen, "evaluation": {"track": "development"}}
        rows = [{"case": "a", "index": 0, "arms": {"bm25": left, "candidate": right}},
                {"case": "b", "index": 0, "arms": {"bm25": right, "candidate": {"error": "Interrupted"}}}]
        metrics = {"bm25": {"sr": 0.0, "ps": 0.5}, "candidate": {"sr": 1.0, "ps": 1.0}}
        document = {"protocol": protocol, "rows": rows, "jointly_valid": 1, "official_metrics": metrics}
        with TemporaryDirectory() as directory:
            path = Path(directory) / "search.json"
            path.write_text(json.dumps(document))
            stats = tiers.summarize(path, "bm25", "candidate")
            self.assertEqual((stats["valid"], stats["paired_steps"], stats["native_metrics"]), (1, 2, metrics))
            document["official_metrics"] = {**metrics, "candidate": {"sr": 1.0, "ps": 0.75}}
            path.write_text(json.dumps(document))
            with self.assertRaisesRegex(ValueError, "complete task groups"):
                tiers.summarize(path, "bm25", "candidate")

    def test_turn_order_does_not_count_partial_or_cross_session_pairs_as_reversible(self):
        from audit_delivery_order import adjacent_turns

        history = [(s, i, None, "user" if i % 2 == 0 else "assistant", "ab")
                   for i, s in enumerate("aaabbbbb")]
        arm = {"evidence": [1, 0, 3, 2, 5, 4, 7]}
        arm["evidence_ranges"] = {i: [[0, 2]] for i in arm["evidence"]}
        arm["evidence_ranges"][5] = [[0, 1]]
        self.assertEqual(adjacent_turns(history, arm),
                         {"reversed": 1, "cross_session": 1, "partial_pair": 1, "second_only": 1})

    def test_truncated_offsets_count_only_text_unseen_in_every_window(self):
        from dataclasses import replace
        from types import SimpleNamespace
        from audit_encoder_coverage import coverage
        from best_memory.plugins.retrieval.chunking import SlidingTextChunker

        def encode(text):
            # 含前缀、特殊 token 和多段溢出。每窗只能看到两个正文字位。
            offsets = [(i, i + 1) for i in range(len(text))]
            return SimpleNamespace(offsets=[(0, 0), *offsets[:3], (0, 0)],
                                   overflowing=[SimpleNamespace(offsets=[o]) for o in offsets[3:]])

        text = "甲乙丙 丁戊己"
        chunks = list(SlidingTextChunker(max_chars=4, overlap=2).split(text))
        counts = coverage(text, chunks, SimpleNamespace(encode=encode), "P")
        self.assertEqual((counts["overflow_chars"], counts["recovered_chars"], counts["missed_chars"]), (4, 3, 1))
        # 只有第一窗带语境，恰好填满编码器。第二窗能找回丙，但甲乙不能被语境冒充。
        chunks[0] = replace(chunks[0], embedding_context="人")
        counts = coverage(text, chunks, SimpleNamespace(encode=encode), "P")
        self.assertEqual(counts["missed_chars"], 3)

    def test_query_collisions_exclude_duplicates_and_normalization(self):
        from types import SimpleNamespace
        from audit_encoder_coverage import query_counts

        def encode(text):
            parts = [SimpleNamespace(ids=[0, ord(c), 1], special_tokens_mask=[1, 0, 1]) for c in text.lower()]
            return SimpleNamespace(**vars(parts[0]), overflowing=parts[1:])

        counts = query_counts(["ab", "ab", "ac", "d", "D"], SimpleNamespace(encode=encode), "")
        self.assertEqual((counts["distinct_texts"], counts["distinct_full_inputs"], counts["distinct_inputs"]),
                         (4, 3, 2))
        self.assertEqual((counts["collision_groups"], counts["affected_queries"], counts["omitted_tokens"]),
                         (1, 3, 3))

    def test_parallel_tool_calls_count_only_observed_partners_as_missing(self):
        from types import SimpleNamespace
        from agentmemorybench_adapter import trajectory_locator
        from replay_pairs import pair_transitions
        from replay_product_history import budget_rejections, tool_delivery, tool_links

        messages = [{"role": "assistant", "tool_calls": [{"id": key} for key in ("x", "y", "end")]},
                    {"role": "tool", "tool_call_id": "y"}, {"role": "tool", "tool_call_id": "x"}]
        shared = trajectory_locator("s", 0, messages[0])
        self.assertNotIn("pair_id", shared)
        self.assertEqual(shared["pair_ids"], ["x", "y", "end"])
        single = {"role": "assistant", "tool_calls": [{"id": "x"}]}
        self.assertEqual(trajectory_locator("s", 0, single)["pair_id"], trajectory_locator("s", 2, messages[2])["pair_id"])
        links = tool_links([SimpleNamespace(ref=i, text=json.dumps(m)) for i, m in enumerate(messages)])
        self.assertEqual(pair_transitions(links + [(3, 4)], {1, 2, 4}, {0, 1}),
                         {"result_only->tool_pairs": 1, "result_only->call_only": 1, "result_only->absent": 1})
        hits = [SimpleNamespace(ref=i) for i in (1, 0)]
        skipped, stopped = budget_rejections({1: (0, 2), 2: (1, 6), 0: (1, 3)}, hits, 3, 5, 2)
        delivered = tool_delivery(links, {1: 0, 0: 1}, skipped, stopped)
        self.assertEqual((delivered["tool_pairs"], delivered["reversed_pairs"], delivered["call_only"],
                          delivered["no_native_result"]), (1, 1, 1, 1))
        self.assertEqual(delivered["call_only_over_budget"], 1)
        self.assertEqual(tool_delivery(links, {2: 0}, set(), False)["result_only_before_budget"], 1)
        skipped, stopped = budget_rejections({1: (0, 2)}, hits[:1], 3, 5, 1)
        self.assertEqual(tool_delivery(links, {1: 0}, skipped, stopped)["result_only_unresolved_at_limit"], 1)

    def test_same_history_requires_exact_selection_and_interleaved_session_slots(self):
        from replay_product_history import verify_order

        before = ("selected", [("a", 4), ("b", 0), ("a", 1)])
        after = ("selected", [("a", 1), ("b", 0), ("a", 4)])
        self.assertTrue(verify_order(before, after, True))
        self.assertFalse(verify_order(after, after, False))
        for changed in (("excerpt", after[1]), ("selected", sorted(after[1])), before):
            with self.assertRaises(ValueError):
                verify_order(before, changed, True)
        with self.assertRaises(ValueError):
            verify_order(after, after, True)

    def test_tool_id_renaming_still_forks_the_next_request(self):
        from compare_screens import online_trajectory

        def task(ids, reply, injection):
            history = [{"role": "user", "content": "task"},
                       {"role": "assistant", "tool_calls": [{"id": i} for i in ids]},
                       {"role": "tool", "tool_call_id": reply, "content": "same"}]
            return {"arms": {"best_memory": {"history": history, "initial_messages_sha": injection}}}

        a = task(["a", "b"], "a", "first")
        b = task(["x", "y"], "x", "first")
        swapped = task(["x", "y"], "y", "second")
        result = online_trajectory("db", [a, a, a], [b, swapped, a])
        self.assertEqual((result["first_different_history"], result["first_difference_beyond_ids"]), (2, 3))
        self.assertEqual(result["trajectories_differ_only_in_tool_ids"], 1)
        self.assertEqual(result["changed_injections_on_shared_prefix"], 0)
        self.assertEqual(a["arms"]["best_memory"]["history"][2]["tool_call_id"], "a")

    def test_equal_message_totals_do_not_hide_regressions_or_change_the_denominator(self):
        from compare_screens import message_changes

        before = {("user", 0): ({"a", "b"}, {"a"}), ("user", 1): ({"a"}, set())}
        after = {("user", 0): ({"a", "b"}, {"b"}), ("user", 1): ({"a"}, set())}
        result = message_changes(before, after)
        messages = result["full_messages"]
        self.assertEqual((messages["improved"], messages["regressed"], messages["eligible"]), (1, 1, 3))
        self.assertEqual(result["complete_questions"]["ties"], 2)
        del after["user", 1]
        with self.assertRaises(ValueError):
            message_changes(before, after)

    def test_native_dialogue_prefix_rejects_a_different_suffix_from_the_same_pool(self):
        from product_baseline import fingerprint
        from screen_sampling_audit import verify_draw

        args = Namespace(screen="dev-pool", rotation="public-pair", development_prefix=3)
        population = [(i, i % 2, i, 1) for i in reversed(range(tiers.TIERS["dev-pool"]["longmemeval-s"]))]
        self.assertEqual(tiers.sample(args, "longmemeval-s", population), [row[0] for row in population[:3]])
        verify_draw(args.selection, "longmemeval-s", population)
        changed = [row[0] for row in population[1:4]]
        with self.assertRaises(ValueError):
            verify_draw(dict(args.selection, units=changed, units_sha256=fingerprint(changed)),
                        "longmemeval-s", population)

    def test_sampling_separates_history_groups_from_ordered_tasks(self):
        from screen_sampling_audit import verify_draw

        args = Namespace(screen="quick", rotation="batch-a", split="dev")
        population = [(i, i % 2, 100 + i, i % 5) for i in range(60)]
        selected = tiers.sample(args, "locomo", population)
        self.assertEqual(selected, tiers.sample(args, "locomo", population))
        first = args.selection
        args.rotation = "batch-b"
        self.assertNotEqual(selected, tiers.sample(args, "locomo", population))
        verify_draw(args.selection, "locomo", population)
        # 旧题目都在原池内，且题单摘要正确，仍不属于新批次。
        with self.assertRaises(ValueError):
            verify_draw(dict(args.selection, units=first["units"], units_sha256=first["units_sha256"]),
                        "locomo", population)
        args.screen = "l2-3"
        small = tiers.sample(args, "locomo", population)
        self.assertEqual(len(small), 3)
        verify_draw(args.selection, "locomo", population)
        with self.assertRaises(ValueError):
            verify_draw(dict(args.selection, tier="l2-5"), "locomo", population)
        args.screen = "dev-pool"
        pool = [(i, i % 2, i, 1) for i in reversed(range(tiers.TIERS[args.screen]["locomo"]))]
        self.assertEqual(tiers.sample(args, "locomo", pool), [row[0] for row in pool])
        verify_draw(args.selection, "locomo", pool)
        with self.assertRaises(ValueError):
            tiers.sample(args, "locomo", pool + [(len(pool), 0, 1, 1)])
        args.screen = "l2-3"
        sequence = list(reversed(range(30)))
        prefix = tiers.sample(args, "db", sequence, online=True)
        self.assertEqual(prefix, sequence[:len(prefix)])
        args.split = "holdout"
        with self.assertRaises(ValueError):
            tiers.sample(args, "db", sequence, online=True)

    def test_complete_locomo_development_preserves_history_boundary(self):
        from benchmark_order import hash_key
        from omni_dialogue import all_development_dialogues
        from screen_sampling_audit import verify_draw

        seed = "best-memory-omni-v1"
        identifiers = sorted((f"conversation-{i}" for i in range(10)), key=lambda value: hash_key(seed, value))
        # 封存行只有会话标识。任何读取封存消息或问题的路径都会失败。
        raw = [{"sample_id": name} for name in identifiers[:2]]
        raw.extend({"sample_id": name, "conversation": {}, "qa": [
            {"question": "q", "answer": "a", "category": 1},
            {"question": "q", "answer": "a", "category": 5},
            {"question": "q", "answer": "a", "category": 4},
        ]} for name in identifiers[2:])
        data, units, isolation = all_development_dialogues(raw, seed)
        self.assertEqual({case for case, _, _ in data}, set(identifiers[2:]))
        self.assertEqual(set(units), {(case, index) for case in identifiers[2:] for index in ("0", "2")})
        self.assertEqual(isolation["excluded_histories"], 2)
        args = Namespace(screen="dev-pool", rotation="fixed", all_development_histories=True)
        population = [(key, "1", 10, 1) for key in units]
        self.assertEqual(tiers.sample(args, "locomo", population), units)
        verify_draw(args.selection, "locomo", population)

    def test_public_dialogue_replay_preserves_original_user_positions_on_filtered_histories(self):
        import io
        import tarfile

        from published_contexts import load_contexts

        protocol = {"kind": "locomo", "user_prefix": "u_", "member": "contexts.json"}
        records = {"u_0": [{"query": "first?", "context": "first context", "status": "success"}],
                   "u_1": [],
                   "u_2": [{"query": "third?", "context": "third context", "status": "success"}]}
        data = [("third", [], [("0", "third?", "", "1", None)]),
                ("first", [], [("0", "first?", "", "1", None)])]
        with TemporaryDirectory() as root:
            archive = Path(root) / "release.tar.gz"
            body = json.dumps(records).encode()
            member = tarfile.TarInfo(protocol["member"])
            member.size = len(body)
            with tarfile.open(archive, "w:gz") as stream:
                stream.addfile(member, io.BytesIO(body))
            contexts = load_contexts(protocol, archive, data, str.strip, case_order=["first", "sealed", "third"])
        self.assertEqual(contexts, {("first", "0"): "first context", ("third", "0"): "third context"})

    def test_cache_binds_initial_state_protocol_and_ordered_history(self):
        with TemporaryDirectory() as root:
            directory = Path(root)
            receipt = directory / "db.json"

            def lookup(version, model="model", order=range(30), *, rotation="batch", source=directory, seed="native"):
                args = Namespace(screen="quick", rotation=rotation, reuse_control=source, session_order=False)
                indices = tiers.sample(args, "db", list(order), online=True)
                protocol = {"evaluation": {"track": "product", "commit": version}, "model": model, "seed": seed}
                return protocol, indices, tiers.bind(args, protocol, "control")

            protocol, indices, cached = lookup("v1")
            self.assertFalse(cached)
            rows = [{"index": i, "arms": {"control": {"correct": False, "answer_calls": 1},
                                          "candidate": {"correct": True}}} for i in indices]
            receipt.write_text(json.dumps({"protocol": protocol, "rows": rows}))
            stats = tiers.summarize(receipt, "control", "candidate")
            tiers.register_control(directory, receipt, stats, "control")
            next_protocol, _, replay = lookup("v2", rotation="next")
            self.assertEqual(list(replay), indices)
            self.assertEqual(next_protocol["screening"]["control_rotation"], "batch")
            self.assertEqual(next_protocol["screening"]["rotation"], "next")
            self.assertFalse(lookup("v2", rotation="next", seed="other")[2])
            self.assertFalse(lookup("v2", rotation="next", source=None)[2])
            with self.assertRaises(ValueError):
                lookup("v2", rotation="next", source=receipt)
            self.assertEqual(next_protocol["screening"]["saved_calls"], len(indices))
            paired = directory / "paired.json"
            paired.write_text(json.dumps({"protocol": next_protocol, "rows": rows}))
            self.assertEqual(tiers.summarize(paired, "control", "candidate")["arms"]["control"]["answer_judge_calls"], 0)
            for target, key, value in ((rows[0]["arms"]["control"], "correct", True),
                                       (next_protocol["screening"], "saved_calls", len(indices) + 1),
                                       (next_protocol["screening"], "reused", len(indices) + 1)):
                original = target[key]
                target[key] = value
                paired.write_text(json.dumps({"protocol": next_protocol, "rows": rows}))
                with self.assertRaises(ValueError):
                    tiers.summarize(paired, "control", "candidate")
                target[key] = original
            self.assertFalse(lookup("v2", model="other")[2])
            self.assertFalse(lookup("v2", order=reversed(range(30)))[2])
            rows[0]["arms"]["control"]["correct"] = True
            receipt.write_text(json.dumps({"protocol": protocol, "rows": rows}))
            with self.assertRaises(ValueError):
                lookup("v2")

    def test_fixed_history_reuse_keeps_question_order_and_verified_controls_across_tiers(self):
        from benchmark_order import ARM_ORDER, candidate_first_questions

        with TemporaryDirectory() as root:
            directory = Path(root)
            pool = [((str(i), 0), "kind", 100, 20) for i in range(60)]

            def draw(tier, source=directory, dataset="history"):
                args = Namespace(screen=tier, rotation="week", reuse_control=source, session_order=False)
                keys = tiers.sample(args, "locomo", pool)
                p = {"evaluation": {"track": "product", "commit": "rev"}, "dataset": dataset,
                     "questions": len(keys), "arm_order": ARM_ORDER, "seed": "native"}
                cached = tiers.bind(args, p, "base")
                first = candidate_first_questions(keys, p["seed"])
                rows = [{"case": k[0], "index": k[1], "arms": {"base": {"answer_calls": 2, "correct": False},
                         "candidate": {"correct": True}}, "arm_order": ["candidate", "base"] if k in first
                         else ["base", "candidate"]} for k in keys]
                return {"protocol": p, "rows": rows}, cached

            prior, _ = draw("quick")
            current, _ = draw("standard")
            order = {(r["case"], r["index"]): r["arm_order"] for r in current["rows"]}
            eligible = [r for r in prior["rows"] if order[r["case"], r["index"]] == r["arm_order"]]
            self.assertLess(len(eligible), len(prior["rows"]))
            eligible.pop()["arms"]["base"] = {"error": "timeout"}
            receipt = directory / "quick.json"
            receipt.write_text(json.dumps(prior))
            tiers.register_control(directory, receipt, tiers.summarize(receipt, "base", "candidate"), "base")
            # 同批命中时原先超时的一题重新答，不能将新请求也计入节省量。
            retry, reused = draw("quick")
            retry_path = directory / "retry.json"
            retry_path.write_text(json.dumps(retry))
            retry_stats = tiers.summarize(retry_path, "base", "candidate")
            self.assertEqual(len(reused), len(retry["rows"]) - 1)
            self.assertEqual(retry_stats["arms"]["base"]["answer_judge_calls"], 2)
            current, cached = draw("standard")
            self.assertTrue(cached)
            self.assertEqual(set(cached), {(r["case"], r["index"]) for r in eligible})
            self.assertFalse(draw("standard", dataset="changed")[1])
            with self.assertRaises(ValueError):
                draw("standard", source=receipt)
            later = directory / "standard.json"
            later.write_text(json.dumps(current))
            stats = tiers.summarize(later, "base", "candidate")
            self.assertEqual(stats["saved_calls"], 2 * len(cached))
            for row in current["rows"]:
                if (row["case"], row["index"]) in cached:
                    row["arms"]["base"]["correct"] = True
                    break
            later.write_text(json.dumps(current))
            with self.assertRaises(ValueError):
                tiers.summarize(later, "base", "candidate")

    def test_full_checks_the_actual_manifest_even_after_a_hundred_pairs(self):
        from unittest.mock import patch
        from full_protocol import DIALOGUE_FULL, verify_scope

        with TemporaryDirectory() as root, patch.dict(DIALOGUE_FULL):
            path = Path(root) / "manifest.json"
            keys = [["history", i] for i in range(101)]
            manifest = {"dataset_sha256": "dataset", "panels": {"full": keys}}
            path.write_text(json.dumps(manifest))
            DIALOGUE_FULL["locomo"] = tiers.sha256(path.read_bytes()).hexdigest()
            cmd = ["--panels", str(path), "--split", "full"]
            rows = [{"case": case, "index": index} for case, index in keys]
            doc = {"protocol": {"panel": tiers.sha256(path.read_bytes()).hexdigest(),
                                "kind": "locomo", "dataset": "dataset", "split": "full",
                                "questions": len(keys)}, "rows": rows}
            verify_scope(doc, "locomo", cmd)
            rows[-1]["index"] = 300
            with self.assertRaises(ValueError):
                verify_scope(doc, "locomo", cmd)
            rows.pop()
            doc["protocol"]["questions"] = len(rows)
            with self.assertRaises(ValueError):
                verify_scope(doc, "locomo", cmd)
            # 同步缩短清单和回执，二者仍自洽，但已经不是原先冻结的全量。
            keys.pop()
            path.write_text(json.dumps(manifest))
            doc["protocol"]["panel"] = tiers.sha256(path.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                verify_scope(doc, "locomo", cmd)

    def test_reordering_alfworld_games_preserves_count_but_changes_the_online_history(self):
        from unittest.mock import patch
        from full_protocol import full_options, verify_scope
        from official_alfworld import order_tasks

        with TemporaryDirectory() as root:
            path = Path(root) / "data/alfworld/train_valid.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"scene": ["first", "second"]}))
            cmd = ["--agentbench", root, "--seed", "fixed", "--count", "1", "--split", "train_valid"]
            args = Namespace(validation_from=None)
            ids = [{"index": i} for i in order_tasks(range(2), "fixed", 2)]
            digest = tiers.sha256(path.read_bytes()).hexdigest()
            p = {"split": "train_valid", "seed": "fixed", "official_sha": {path.name: digest}, "panel": ids}
            doc = {"protocol": p, "rows": ids}
            with patch("full_protocol.ALFWORLD_TRAIN_SHA", digest):
                full_options(cmd, "alfworld", args)
                verify_scope(doc, "alfworld", cmd)
                path.write_text(json.dumps({"scene": ["second", "first"]}))
                p["official_sha"][path.name] = tiers.sha256(path.read_bytes()).hexdigest()
                with self.assertRaises(ValueError):
                    full_options(cmd, "alfworld", args)
                with self.assertRaises(ValueError):
                    verify_scope(doc, "alfworld", cmd)

    def test_sealed_alfworld_scene_panel_requires_matching_order_and_disjoint_training(self):
        from unittest.mock import patch
        from benchmark_online import ARM_ORDER, save_checkpoint, task_orders
        from official_alfworld import load_alfworld_training, load_scene_panel, order_tasks

        with TemporaryDirectory() as temp:
            root = Path(temp)
            catalogue = root / "train_valid.json"
            training_indices = order_tasks(range(200), "frozen", 100)
            training_set = set(training_indices)
            games = [f"world/layout/game-{'train' if i in training_set else 'reserved'}/{i}" for i in range(200)]
            catalogue.write_text(json.dumps({"games": games}))
            catalog_sha = tiers.sha256(catalogue.read_bytes()).hexdigest()
            indices = [i for i in reversed(range(200)) if i not in training_set]
            manifest = root / "scene-panel.json"
            panel = {"official_split": "train_valid", "dataset_sha256": catalog_sha,
                     "scene_sizes": {"reserved": 100}, "indices": indices}
            manifest.write_text(json.dumps(panel))
            panel_sha = tiers.sha256(manifest.read_bytes()).hexdigest()
            train = {"mode": "online", "split": "train_valid", "seed": "frozen",
                     "baseline": "skill_nudge", "arm_order": ARM_ORDER, "official_sha": {catalogue.name: catalog_sha},
                     "panel": [{"case": "alfworld", "index": i} for i in training_indices]}
            source = root / "train.json"
            orders = task_orders(train)
            rows = [{"index": i, "arms": {arm: {"correct": True} for arm in orders[i]}} for i in training_indices]
            save_checkpoint(source, train, rows, {"skills": []})
            holdout = dict(train, mode="frozen-holdout", scene_panel_sha256=panel_sha,
                           panel=[{"case": "alfworld", "index": i} for i in indices])
            with patch("official_alfworld.SCENE_PANEL_SHA256", panel_sha):
                self.assertEqual(load_scene_panel(manifest, root), (indices, panel_sha))
                self.assertEqual(load_alfworld_training(source, holdout, root, scene_indices=indices)[:2],
                                 (rows, {"skills": []}))
                with self.assertRaisesRegex(ValueError, "sealed scene panel"):
                    load_alfworld_training(source, dict(holdout, panel=holdout["panel"][::-1]),
                                           root, scene_indices=indices)
                with self.assertRaisesRegex(ValueError, "scenes overlap"):
                    load_alfworld_training(source, dict(holdout, panel=train["panel"]),
                                           root, scene_indices=training_indices)

                config = {"candidate": {"preset": None, "factory": "example:build", "toml_sha256": None}}
                contract = {"track": "configured", "schema": 2, "config": config,
                            "config_sha256": tiers.fingerprint(config), "commit": "frozen"}
                assembly = {"factory_sha256": "factory-sha", "settings_sha256": "settings-sha"}
                candidate_train = dict(train, evaluation=contract)
                candidate_rows = [dict(row, formation_calls=0, recall_calls=0) for row in rows]
                draw = Namespace(screen="dev-pool", rotation="frozen", split="train_valid",
                                 session_order=False, reuse_control=None)
                with patch.dict(tiers.TIERS["dev-pool"], {"alfworld": 100}):
                    tiers.sample(draw, "alfworld", training_indices, online=True)
                    tiers.bind(draw, candidate_train, "skill_nudge")
                    candidate_train["candidate_assembly"] = assembly
                    save_checkpoint(source, candidate_train, candidate_rows, {"skills": []})
                    configured_holdout = dict(holdout, evaluation=contract, candidate_assembly=assembly)
                    self.assertEqual(load_alfworld_training(source, configured_holdout, root,
                                                           scene_indices=indices)[3], assembly)
                    changed = dict(configured_holdout, candidate_assembly={**assembly, "settings_sha256": "wrong"})
                    with self.assertRaisesRegex(ValueError, "changed the training assembly"):
                        load_alfworld_training(source, changed, root, scene_indices=indices)
                    candidate_train["screening"]["rotation"] = "changed"
                    save_checkpoint(source, candidate_train, candidate_rows, {"skills": []})
                    with self.assertRaisesRegex(ValueError, "differs from the frozen protocol"):
                        load_alfworld_training(source, configured_holdout, root, scene_indices=indices)
                manifest.write_text(json.dumps(dict(panel, indices=indices[::-1])))
                with self.assertRaisesRegex(ValueError, "panel digest"):
                    load_scene_panel(manifest, root)

    def test_configured_dbbench_holdout_restores_only_matching_full_development_state(self):
        from unittest.mock import patch

        from benchmark_online import save_checkpoint, task_orders
        from benchmark_order import ARM_ORDER
        from official_dbbench import DATA_SHA256, load_dbbench_training

        panel = {"dev": list(range(100)), "holdout": [100, 101]}
        tables = {i: f"table-{i}" for i in range(102)}
        config = {"candidate": {"preset": None, "factory": "example:build", "toml_sha256": None}}
        contract = {"track": "configured", "schema": 2, "config": config,
                    "config_sha256": tiers.fingerprint(config), "commit": "same-checkout"}
        train = {"mode": "online", "split": "dev", "seed": "fixed", "baseline": "stream_icl",
                 "arm_order": ARM_ORDER, "evaluation": contract, "budget": 24_000,
                 "dataset": DATA_SHA256, "panel_sha": "standard-panel",
                 "panel": [{"case": tables[i], "index": i} for i in panel["dev"]]}
        holdout = dict(train, mode="frozen-holdout", split="holdout",
                       panel=[{"case": tables[i], "index": i} for i in panel["holdout"]])
        draw = Namespace(screen="dev-pool", rotation="fixed", split="dev", session_order=False, reuse_control=None)
        with TemporaryDirectory() as directory, patch.dict(tiers.TIERS["dev-pool"], {"db": 100}):
            path = Path(directory) / "training.json"
            tiers.sample(draw, "db", panel["dev"], online=True)
            tiers.bind(draw, train, "stream_icl")
            assembly = {"factory_sha256": "factory", "settings_sha256": "settings"}
            train["candidate_assembly"] = assembly
            rows = [{"index": i, "case": tables[i], "arms": {name: {"correct": True} for name in order},
                     "formation_calls": 0, "recall_calls": 0} for i, order in task_orders(train).items()]
            state = {"trajectories": "saved"}
            save_checkpoint(path, train, rows, state)
            expected = (rows, state, tiers.sha256(path.read_bytes()).hexdigest(), assembly)
            self.assertEqual(load_dbbench_training(path, holdout, panel, tables), expected)
            targets = [{"case": "new-table", "index": 250}]
            transfer = dict(holdout, panel=targets, dataset="transfer-data", panel_sha="transfer-panel",
                            transfer={"training_panel_sha256": train["panel_sha"]})
            self.assertEqual(load_dbbench_training(path, transfer, panel, tables, transfer_targets=targets), expected)
            with self.assertRaisesRegex(ValueError, "frozen table panel"):
                load_dbbench_training(path, transfer, panel, tables)
            with self.assertRaisesRegex(ValueError, "training assembly"):
                load_dbbench_training(path, dict(holdout, candidate_assembly={}), panel, tables)
            with self.assertRaisesRegex(ValueError, "frozen protocol"):
                load_dbbench_training(path, dict(holdout, budget=12_000), panel, tables)
            with self.assertRaisesRegex(ValueError, "tables overlap"):
                load_dbbench_training(path, holdout, panel, tables | {100: tables[0]})
            save_checkpoint(path, train, rows[:-1], state)
            with self.assertRaisesRegex(ValueError, "complete development receipt"):
                load_dbbench_training(path, holdout, panel, tables)

    def test_same_size_tasks_cannot_exchange_manifests_or_configurations(self):
        from unittest.mock import patch
        from full_protocol import MAB, verify_scope

        with TemporaryDirectory() as root, patch.dict(MAB):
            path = Path(root) / "panel.json"
            config, data = Path(root) / "config", Path(root) / "dataset"
            config.write_bytes(b"single")
            data.write_bytes(b"both tasks")
            cmd = ["--official-full", "--panels", str(path), "--config", str(config),
                   "--dataset", str(data), "--count", "1"]
            frozen = {"config": tiers.sha256(config.read_bytes()).hexdigest(), "revision": "v1",
                      "dataset": tiers.sha256(data.read_bytes()).hexdigest(), "panels": {"dev": [["a", 0]]}}
            path.write_text(json.dumps(frozen))
            digest = tiers.sha256(path.read_bytes()).hexdigest()
            MAB["single"] = ("single.yaml", 1, digest)
            protocol = {"panel_sha": digest, "panel_mode": "official-full", "split": "dev", "questions": 1,
                        "config": frozen["config"], "dataset": frozen["dataset"], "data_revision": "v1"}
            doc = {"protocol": protocol, "rows": [{"case": "a", "index": 0}]}
            verify_scope(doc, "single", cmd)
            config.write_bytes(b"multi")
            with self.assertRaises(ValueError):
                verify_scope(doc, "single", cmd)
            frozen["config"] = protocol["config"] = tiers.sha256(config.read_bytes()).hexdigest()
            path.write_text(json.dumps(frozen))
            protocol["panel_sha"] = tiers.sha256(path.read_bytes()).hexdigest()
            with self.assertRaises(ValueError):
                verify_scope(doc, "single", cmd)

    def test_full_search_requires_all_steps_but_keeps_explicit_failures(self):
        from unittest.mock import patch
        from full_protocol import SEARCH_TRUTH_SHA, verify_scope
        from official_memoryarena_search import ANSWER_EXTRACTION, JUDGE_TOKENS, MODEL_CONTEXT_TOKENS, TOKENIZER_SHA

        with TemporaryDirectory() as root:
            path = Path(root) / "panel.json"
            path.write_text(json.dumps({"dataset_sha256": "data", "panels": {
                "dev": [{"native_id": "a", "questions": 2}]}}))
            step = {"judgment": {"correct": False, "parse_error": False}}
            arm = {"correct": False, "steps": [step, step]}
            doc = {"protocol": {"panel": tiers.sha256(path.read_bytes()).hexdigest(), "groups": ["a"],
                                "answer_extraction": ANSWER_EXTRACTION, "model_context_tokens": MODEL_CONTEXT_TOKENS,
                                "judge_tokens": JUDGE_TOKENS, "tokenizer_sha256": TOKENIZER_SHA,
                                "ground_truth_sha256": SEARCH_TRUTH_SHA,
                                "dataset": "data", "split": "dev"},
                   "rows": [{"case": "a", "arms": {"left": arm, "right": {"error": "Timeout"}}}]}
            with patch("full_protocol.read_manifest", return_value=(path, path.read_bytes())):
                verify_scope(doc, "search", ["--panels", root])
                arm["steps"].pop()
                with self.assertRaises(ValueError):
                    verify_scope(doc, "search", ["--panels", root])
                # 不能通过补一个错误标签排除已获完整判分的样本。
                arm.pop("correct")
                arm.update(error="InvalidOfficialJudgment", steps=[step, step])
                with self.assertRaises(ValueError):
                    verify_scope(doc, "search", ["--panels", root])
                arm["steps"][0] = {"judgment": {"correct": None, "parse_error": True}}
                verify_scope(doc, "search", ["--panels", root])
                del doc["protocol"]["answer_extraction"]
                with self.assertRaises(ValueError):
                    verify_scope(doc, "search", ["--panels", root])

    def test_search_model_calls_hold_shared_admission(self):
        from contextlib import contextmanager
        from types import SimpleNamespace

        from official_memoryarena_search import Gateway

        calls = []
        response = object()

        @contextmanager
        def admit():
            calls.append("acquired")
            try:
                yield
            finally:
                calls.append("released")

        def request(**kwargs):
            self.assertEqual(calls[-1], "acquired")
            calls.append(kwargs)
            return response

        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=request)))
        gate = SimpleNamespace(request=admit)
        gateway = Gateway(client, None, gate)
        sent = {"model": "fixture", "messages": [{"role": "user", "content": "query"}], "max_tokens": 100}
        for stage in ("agent", "judge"):
            self.assertIs(gateway.complete(stage, **sent), response)
        expected = dict(sent, extra_body={"chat_template_kwargs": {"enable_thinking": False}})
        self.assertEqual(calls, ["acquired", expected, "released"] * 2)

    def test_search_transport_discards_older_duplicate_before_unique_tool_results(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        import official_memoryarena_search as search

        tokenizer = SimpleNamespace(encode=lambda text, **options: range(len(text)))
        original = [
            {"role": "user", "content": "Investigate a public example."},
            {"role": "assistant", "tool_calls": []},
            {"role": "tool", "tool_call_id": "unique", "content": "one " * 110},
            {"role": "assistant", "tool_calls": []},
            {"role": "tool", "tool_call_id": "older", "content": "repeated " * 50},
            {"role": "assistant", "tool_calls": []},
            {"role": "tool", "tool_call_id": "newest", "content": "repeated " * 50},
        ]
        tools = []
        policy = search.DUPLICATE_FIRST_TOOL_OMISSION
        unchanged, initial = search.bound_agent_context(original, tools, tokenizer, tool_omission_policy=policy)
        self.assertEqual(unchanged, original)
        self.assertEqual(initial["omitted_tool_indices"], [])
        request = {"messages": original, "tools": tools, "max_completion_tokens": 15}
        calls = [{"raw_request": request, "raw_response": {"usage": {"prompt_tokens": 30}}}]
        metadata = {"max_output_tokens": 15, "prompt_tokens": 30}

        budget = initial["input_estimate_before"] - 200
        with patch.object(search, "AGENT_INPUT_BUDGET", budget):
            legacy, previous = search.bound_agent_context(original, tools, tokenizer)
            changed, measured = search.bound_agent_context(original, tools, tokenizer, tool_omission_policy=policy)
            count_tokens = search.ContextTokenCounter(tokenizer)
            for _ in range(2):
                self.assertEqual(search.bound_agent_context(original, tools, tokenizer, count_tokens=count_tokens),
                                 (legacy, previous))
                self.assertEqual(search.bound_agent_context(original, tools, tokenizer, tool_omission_policy=policy,
                                                            count_tokens=count_tokens), (changed, measured))
            self.assertEqual(previous["omitted_tool_indices"], [2])
            self.assertEqual(measured["omitted_tool_indices"], [4])
            self.assertEqual(legacy[2]["content"], search.OMITTED_TOOL_RESULT)
            self.assertEqual(changed[4], {**original[4], "content": search.OMITTED_TOOL_RESULT})
            self.assertEqual(changed[2], original[2])
            self.assertEqual(changed[6], original[6])
            self.assertEqual(original[4]["content"], original[6]["content"])
            search.verify_search_transport(calls, [{**measured, **metadata}], budget, tokenizer=tokenizer,
                                           tool_omission_policy=policy)
            with self.assertRaisesRegex(ValueError, "deterministic replay"):
                search.verify_search_transport(calls, [{**previous, **metadata}], budget, tokenizer=tokenizer,
                                               tool_omission_policy=policy)

        budget = initial["input_estimate_before"] - 650
        with patch.object(search, "AGENT_INPUT_BUDGET", budget):
            changed, measured = search.bound_agent_context(original, tools, tokenizer, tool_omission_policy=policy)
            self.assertEqual(measured["omitted_tool_indices"], [2, 4])
            self.assertEqual(changed[6], original[6])
            search.verify_search_transport(calls, [{**measured, **metadata}], budget, tokenizer=tokenizer,
                                           tool_omission_policy=policy)

    def test_search_resume_compares_the_serialized_protocol(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import patch

        import official_memoryarena_search as search

        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = Namespace(upstream=root, panels=root, assets=root, index=root, embedding=root, tokenizer=root,
                             output=root / "search.json", memory_profile="full-source", shared_auxiliary=False,
                             candidate_evidence_plugin=None, evidence_plugin=None)
            protocol = {"raw_logs": str(root), "arms": ("control", "candidate"),
                        "groups": ["case", "another"], "screening": {"units": [("case", 0), ("another", 0)]}}
            receipt = {"protocol": json.loads(json.dumps(protocol)), "rows": []}
            args.output.write_text(json.dumps(receipt))
            judge = SimpleNamespace(parse_judge_response=None)
            environment = SimpleNamespace(load_ground_truth=lambda _path: {})
            native = (None, None, environment, None)
            index = SimpleNamespace(encoder=None)
            with (patch.dict(sys.modules, {"evaluate_with_openai": judge}),
                  patch.object(search, "load_native", return_value=native),
                  patch.object(search.configured, "request", return_value=None),
                  patch.object(search, "BrowseCompSearchIndex", return_value=index),
                  patch.object(search, "ToolTokenizer"),
                  patch.object(search, "verify_search_auxiliary", side_effect=RuntimeError("verified checkpoint")) as verify):
                with self.assertRaisesRegex(RuntimeError, "verified checkpoint"):
                    search.run(args, [], protocol)
                verify.assert_called_once_with(None, receipt)
                receipt["protocol"]["screening"]["units"].reverse()
                args.output.write_text(json.dumps(receipt))
                with self.assertRaisesRegex(ValueError, "different progressive-search protocol"):
                    search.run(args, [], protocol)
                self.assertEqual(verify.call_count, 1)

    def test_search_shared_auxiliary_verifies_only_candidate_memory_receipts(self):
        from dataclasses import asdict
        from hashlib import sha256

        from auxiliary_models import AuxiliaryModels, DEFAULT_PATH
        from official_memoryarena_search import verify_search_auxiliary

        spec = AuxiliaryModels.load(DEFAULT_PATH)
        raw = json.dumps({"configuration": asdict(spec)}).encode()
        digest = sha256(raw).hexdigest()
        protocol = {"arms": ["bm25", "best-memory-hybrid"], "auxiliary_manifest": digest,
                    "evaluation": {"config": {"host_embedding_sha256": digest}}}
        baseline = {}
        row = {"arms": {"bm25": baseline}}
        document = {"protocol": protocol, "rows": [row]}
        with TemporaryDirectory() as root:
            manifest = Path(root) / "manifest.json"
            manifest.write_bytes(raw)
            verify_search_auxiliary(manifest, document)
            candidate = {"correct": True, "steps": [{}, {}], "auxiliary_audit": []}
            row["arms"]["best-memory-hybrid"] = candidate
            with self.assertRaisesRegex(ValueError, "missing shared memory embedding receipts"):
                verify_search_auxiliary(manifest, document)
            receipt = {"role": "embedding", "requested_model": spec.embedding_model,
                       "response_model": spec.embedding_response_model, "rows": 1}
            candidate["auxiliary_audit"].append(receipt)
            verify_search_auxiliary(manifest, document)
            baseline["auxiliary_audit"] = [receipt]
            with self.assertRaisesRegex(ValueError, "control cannot claim"):
                verify_search_auxiliary(manifest, document)
            baseline.clear()
            manifest.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "different auxiliary manifests"):
                verify_search_auxiliary(manifest, document)

    def test_search_top_k_preserves_ties_and_original_ordinals(self):
        import numpy as np

        from browsecomp_search_index import ranked_ordinals

        scores = np.array([0.5, 1.0, 0.5, 0.25, 1.0, np.inf, np.nan, -np.inf, 0.5], dtype=np.float32)
        for k in range(1, len(scores) + 2):
            with self.subTest(k=k):
                np.testing.assert_array_equal(ranked_ordinals(scores, k), np.argsort(-scores, kind="stable")[:k])

    def test_search_context_token_counts_use_bounded_exact_serializations(self):
        from types import SimpleNamespace

        from official_memoryarena_search import ContextTokenCounter

        calls = []

        def encode(text, *, add_special_tokens):
            self.assertFalse(add_special_tokens)
            calls.append(text)
            return range(len(text.encode("utf-8")))

        counter = ContextTokenCounter(SimpleNamespace(encode=encode), max_entries=2, max_chars=5)
        self.assertEqual([counter(text) for text in ("甲乙", "礼", "甲乙", "a", "礼")], [6, 3, 6, 1, 3])
        self.assertEqual(calls, ["甲乙", "礼", "a", "礼"])
        self.assertEqual([counter(text) for text in ("abcdef", "abcdef", "礼", "bcde", "z", "礼")], [6, 6, 3, 4, 1, 3])
        self.assertEqual(calls[-5:], ["abcdef", "abcdef", "bcde", "z", "礼"])
        counter.clear()
        self.assertEqual(counter("礼"), 3)
        self.assertEqual(calls[-2:], ["礼", "礼"])

    def test_search_transport_restores_native_logged_tool_objects(self):
        from openai.types.chat import ChatCompletion

        from official_memoryarena_search import restore_search_request

        completion = ChatCompletion.model_validate({
            "id": "response", "created": 0, "model": "fixture", "object": "chat.completion",
            "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": None, "tool_calls": [{
                    "id": "call", "type": "function", "function": {"name": "search", "arguments": "{}"},
                }],
            }}],
        })
        messages = [{"role": "user", "content": "query"}, {
            "role": "assistant", "content": "", "tool_calls": completion.choices[0].message.tool_calls,
        }, {"role": "tool", "content": "observation"}]
        archived = json.loads(json.dumps(messages, default=str))
        previous = [{"raw_response": completion.model_dump()}]
        self.assertEqual(restore_search_request(archived, previous), messages)
        archived[1]["tool_calls"][0] = "different tool"
        with self.assertRaisesRegex(ValueError, "preceding native response"):
            restore_search_request(archived, previous)

    def test_search_uses_last_text_even_when_the_last_call_is_a_tool(self):
        from official_memoryarena_search import native_search_answer

        tool = {"type": "tool_call", "output": "observation"}
        result = {"result": [{"type": "output_text", "output": "earlier"},
                             {"type": "output_text", "output": "latest"}, tool]}
        self.assertEqual(native_search_answer(result), "latest")
        result["result"] = [tool]
        self.assertEqual(native_search_answer(result), str(result))

    def test_search_bounds_keep_known_finals_and_weight_complete_groups_equally(self):
        from merge_memoryarena_shards import search_diagnostics

        yes = {"judgment": {"correct": True, "parse_error": False}}
        no = {"judgment": {"correct": False, "parse_error": False}}
        unknown = {"judgment": {"correct": False, "parse_error": True}}
        rows = [
            {"case": "a", "arms": {"control": {"error": "Timeout"}, "candidate": {"steps": [yes, no]}}},
            {"case": "b", "arms": {
                "control": {"error": "InvalidOfficialJudgment", "steps": [unknown, yes, no, no]},
                "candidate": {"steps": [yes, yes, no, yes]},
            }},
        ]
        result = search_diagnostics(rows, {"a": {"questions": 2}, "b": {"questions": 4}},
                                    {"arms": ["control", "candidate"]})
        self.assertEqual(result["ps"]["all_group_difference_bounds"], [-0.125, 0.5])
        self.assertEqual(result["sr"]["all_group_difference_bounds"], [0, 0.5])
        self.assertEqual(result["paired_steps"], 0)

    def test_first_delivery_change_separates_earlier_wins_from_possible_downstream_effects(self):
        from replay_pair_histories import delivery_boundary

        # 跨轮的前史已经分叉。只有在同一份历史内换插件才算发生了交付变化。
        old = dict(query_sha256="q", before_sha256="a", after_sha256="a", native_correct=False)
        new = dict(query_sha256="q", before_sha256="b", after_sha256="b", native_correct=True)
        left = [old, old, dict(old, native_correct=True)]
        right = [new, dict(new, after_sha256="c"), dict(new, native_correct=False)]
        result = delivery_boundary(left, right)
        self.assertEqual(result["first_change_by_history"], {"before": None, "after": 2})
        self.assertEqual(result["before_change"], dict(pairs=1, improved=1, regressed=0))
        self.assertEqual(result["from_change"], dict(pairs=2, improved=1, regressed=1))

    def test_source_window_requires_the_frozen_width_and_exact_location(self):
        from best_memory import Evidence, SourceRef, SpaceRef, TextSpan
        from product_baseline import frozen_settings, selection_digest, verify_source_selection

        config = frozen_settings(evidence_plugin="term.window")
        width = next(b["options"]["span_chars"] for b in config["sdk"]["bindings"] if b["name"] == "search")
        ref = SourceRef(SpaceRef("evaluation", "case"), "inline", "x", "1")
        sources = {"x": "a" * (width + 2)}
        hit = Evidence(ref, "a" * width, "", "", "", None, 0, (ref,), spans=(TextSpan(1, 1 + width),))
        arm = dict(evidence=["x"], evidence_ranges={"x": [[1, 1 + width]]}, selection_sha256=selection_digest([hit]))
        verify_source_selection(arm, "case", sources, config)
        verify_source_selection(arm, "case", sources, frozen_settings(evidence_plugin="remainder.compose"))
        with self.assertRaises(ValueError):
            verify_source_selection(arm, "case", sources, frozen_settings())
        # 偏移后正文仍相同，选材摘要必须能检出来源位置变化。
        arm["evidence_ranges"]["x"] = [[0, width]]
        with self.assertRaises(ValueError):
            verify_source_selection(arm, "case", sources, config)

        # 相邻两窗口只记一个合并区间，离散窗口中间的分隔符仍须计入真实选材。
        from best_memory.text import SPAN_SEPARATOR

        two = frozen_settings(evidence_plugin="whole_first.spans:2")
        sources["x"] = "a" * (width * 2 + 2)
        for ranges in ([[0, width * 2]], [[0, width], [width + 1, 2 * width + 1]]):
            body = SPAN_SEPARATOR.join(sources["x"][a:b] for a, b in ranges)
            hit = Evidence(ref, body, "", "", "", None, 0, (ref,), spans=tuple(TextSpan(*r) for r in ranges))
            arm = dict(evidence=["x"], evidence_ranges={"x": ranges}, selection_sha256=selection_digest([hit]))
            verify_source_selection(arm, "case", sources, two)
            with self.assertRaises(ValueError):
                verify_source_selection(arm, "case", sources, config)

    def test_recovery_keeps_all_complete_controls_even_when_sdk_failed(self):
        from unittest.mock import patch
        from compare_screens import omitted_controls

        run = {"panels": ["locomo", "eventqa-full", "longmemeval-s"]}
        rows = [{"arms": {"cachly-public": {"error": "Timeout"}, "recommended": {"correct": False}}}]
        stats = {"attempted": 1, "receipt_sha256": "original"}
        with patch("compare_screens.read_panel", return_value=({"rows": rows}, stats)):
            keep = run["panels"][1:]
            omitted = omitted_controls(Path(), run, keep, Path())
            self.assertEqual(omitted, {"locomo": {**stats, "failed_controls": 1}})
            with self.assertRaises(ValueError):
                omitted_controls(Path(), run, keep[::-1], Path())
            rows[0]["arms"] = {"cachly-public": {"correct": False}, "recommended": {"error": "Timeout"}}
            with self.assertRaises(ValueError):
                omitted_controls(Path(), run, keep, Path())

    def test_dialogue_failure_bounds_retain_known_unpaired_grades(self):
        from compare_dialogue_candidate import scores

        yes = {"correct": True, "context_sha256": "same", "answer": "x"}
        no = {"correct": False, "context_sha256": "same", "answer": "y"}
        missing = {"error": "Timeout", "context_sha256": "new"}
        rows = [{"case": "history", "arms": {"a": a, "b": b}}
                for a, b in [(no, yes), (yes, missing), (missing, no), (missing, {"error": "Recall"})]]
        summary = scores(rows, "a", "b")
        self.assertEqual((summary["valid"], summary["wins"]), (1, 1))
        self.assertEqual(summary["all_attempted_difference_bounds"], [-0.5, 0.5])
        groups = summary["by_context"]
        self.assertEqual((groups["same"]["wins"], groups["same"]["answer_changed"]), (1, 1))
        self.assertEqual((groups["changed"]["attempted"], groups["unrecorded"]["attempted"]), (2, 1))
        self.assertIsNone(summary["group_bootstrap_95"])

    def test_dialogue_projection_preserves_interleaved_slots_even_with_identical_text(self):
        from best_memory import Evidence, SourceRef, SpaceRef
        from omni_dialogue import expected_dialogue_delivery, render_context, session_delivery_digest

        history = [("A", "first"), ("A", "last"), ("B", "middle")]
        ordinal = {ref: i for i, (_, ref) in enumerate(history)}
        hits = []
        for key in ("last", "middle", "first"):
            ref = SourceRef(SpaceRef("tenant", "space"), "inline", key, "1")
            hits.append(Evidence(ref, "same", "", "", "user", None, 1.0, (ref,)))
        expected = expected_dialogue_delivery(hits, history, ordinal, 1000)
        self.assertEqual(expected, session_delivery_digest(*render_context(hits[::-1], 1000, None)))
        self.assertNotEqual(expected, session_delivery_digest(*render_context(hits, 1000, None)))

    def test_session_order_pairs_one_revision_and_rejects_evidence_drift(self):
        from compare_screens import paired
        from product_baseline import frozen_settings, selection_digest
        from best_memory import Evidence, SourceRef, SpaceRef

        def selection(version):
            ref = SourceRef(SpaceRef("tenant", "space"), "inline", "message", version)
            return selection_digest([Evidence(ref, "body", "", "", "user", None, 1.0, (ref,))])

        with TemporaryDirectory() as directory:
            path = Path(directory) / "before.json"
            config = frozen_settings()
            arms = ("full_context", "best_memory")

            def run(revision, order):
                args = Namespace(screen="quick", rotation="batch", session_order=order,
                                 reuse_control=path if order else None)
                units = tiers.sample(args, "persona", [(("user", i), "kind", 1, 1) for i in range(20)])
                p = {"evaluation": {"track": "product", "commit": revision, "config": config,
                                    "config_sha256": tiers.fingerprint(config)}}
                cached = tiers.bind(args, p, arms[0])
                rows = [{"case": u, "index": i, "selection_sha256": selection("1"),
                         "delivery": dict(selected_sha256="same", ordered_sha256=str(order), context_sha256=str(order)),
                         "arms": {arms[0]: cached[u, i]["arms"][arms[0]] if order else {"correct": True},
                                  arms[1]: {"answer": "x", "correct": False}}} for u, i in units]
                if not order:
                    for row in rows:
                        row["session_delivery_sha256"] = tiers.fingerprint(["True", "True"])
                output = path.with_name("after.json") if order else path
                output.write_text(json.dumps({"protocol": p, "rows": rows}))
                stats = tiers.summarize(output, *arms)
                if not order:
                    tiers.register_control(path.parent, output, stats, arms[0])
                return json.loads(output.read_bytes()), stats

            before = run("v1", False)
            with self.assertRaises(ValueError):
                run("v2", True)
            after = run("v1", True)
            with self.assertRaises(ValueError):
                paired("persona", arms, before, after)
            with self.assertRaises(ValueError):
                paired("persona", arms, before, after, pairs=True)
            result = paired("persona", arms, before, after, session_order=True)
            self.assertEqual(result["delivery"]["order"]["pairs"], before[1]["valid"])
            delivery = after[0]["rows"][0]["delivery"]
            for field in ("ordered_sha256", "context_sha256"):
                delivery[field] = "unexpected"
                with self.assertRaises(ValueError):
                    paired("persona", arms, before, after, session_order=True)
                delivery[field] = "True"
            after[0]["rows"][0]["selection_sha256"] = selection("2")
            with self.assertRaises(ValueError):
                paired("persona", arms, before, after, session_order=True)

    def test_shared_subquestions_affect_the_whole_chain_even_with_distinct_finals(self):
        from audit_native_overlap import repeated_steps

        dev = [[("Earlier step", ""), ("last", "context")]]
        reserved = [[("Earlier  STEP", ""), ("different", "")], [("other", "context")], [("new", "")]]
        stats = repeated_steps(dev, reserved)
        self.assertEqual((stats["shared_questions"], stats["shared_final_questions"]), (1, 0))
        self.assertEqual((stats["affected_groups"], stats["steps_in_affected_groups"]), (2, 3))

    def test_exposure_includes_unfinished_groups_in_distinct_full_directories(self):
        from audit_native_overlap import group_history

        with TemporaryDirectory() as root:
            directory = Path(root)
            manifest = directory / "panel.json"
            manifest.write_text(json.dumps({"dataset_sha256": "dataset", "panels": {
                "holdout": [{"native_id": "a"}, {"native_id": "b"}],
            }}))
            for group in ("a", "b"):
                run = directory / group / "validation"
                run.mkdir(parents=True)
                (run / "summary.json").write_text(json.dumps({"tier": "full", "panels": ["search"]}))
                checkpoint = run / "search.json"
                checkpoint.write_text(json.dumps({"protocol": {"dataset": "dataset", "groups": [group]}, "rows": []}))
            cmd = ["--panels", root]
            evidence = group_history("search", cmd, directory)
            self.assertEqual((evidence["status"], evidence["protocols"], evidence["overlapping_groups"]),
                             ("public_replay", 2, 2))
            doc = json.loads(checkpoint.read_bytes())
            doc["rows"].append({"case": "undeclared"})
            checkpoint.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                group_history("search", cmd, directory)

    def test_scheduled_holdout_cannot_become_unseen_after_interruption_or_resplit(self):
        from audit_native_overlap import group_history

        with TemporaryDirectory() as root:
            directory = Path(root)
            manifest = directory / "panel.json"
            cmd = ["--panel", str(manifest)]
            manifest.write_text(json.dumps({"dataset_sha": "math", "holdout": ["a", "b"]}))
            self.assertEqual(group_history("math", cmd, directory)["protocols"], 0)
            first = group_history("math", cmd, directory, register=True)
            self.assertEqual((first["status"], first["previously_scheduled"]), ("unverified", 0))
            manifest.write_text(json.dumps({"dataset_sha": "math", "holdout": ["c", "a"]}))
            retry = group_history("math", cmd, directory, register=True)
            self.assertEqual((retry["status"], retry["overlapping_groups"]), ("public_replay", 1))
            self.assertEqual(group_history("math", cmd, directory)["overlapping_groups"], 2)

    def test_travel_reuses_only_matching_whole_groups_when_expanding_a_batch(self):
        from travel_panels import register_groups, reuse_groups

        with TemporaryDirectory() as root:
            directory = Path(root)
            receipt = directory / "travel.json"
            cases = {str(i): {"questions": ["first", "second"]} for i in range(1, 5)}

            def draw(tier, model):
                args = Namespace(screen=tier, rotation="week", session_order=False, reuse_control=directory)
                selected = tiers.sample(args, "travel", [(key, "travel", 2, 10) for key in cases])
                args.selection["travelers"] = 2 * len(selected)
                protocol = {"split": "dev", "groups": selected, "raw_logs": root, "model": model,
                            "evaluation": {"track": "product", "config": {"profile": "recommended"}}}
                self.assertFalse(tiers.bind(args, protocol, "long_context"))
                return protocol

            quick = draw("quick", "same")
            key, = quick["groups"]
            plan = directory / f"long_context/generated_plan_{key}.json"
            plan.parent.mkdir()
            plan.write_bytes(b"complete")
            rows = [{"case": key, "index": i, "arms": {"long_context": {"correct": False}, "sdk": {"correct": True}}}
                    for i in (1, 2)]
            receipt.write_text(json.dumps({"protocol": quick, "rows": rows, "official_metrics": {}}))
            stats = tiers.summarize(receipt, "long_context", "sdk")
            tiers.register_control(directory, receipt, stats, "long_context")
            register_groups(directory, receipt)
            standard = draw("standard", "same")
            self.assertEqual(reuse_groups(directory, standard, cases), {plan.name: plan.read_bytes()})
            self.assertEqual(standard["screening"]["reused"], 2)
            self.assertFalse(reuse_groups(directory, draw("standard", "other"), cases))
            plan.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                reuse_groups(directory, draw("standard", "same"), cases)

    def test_travel_resume_requires_complete_native_groups_and_recorded_deliveries(self):
        from unittest.mock import patch

        from official_memoryarena_travel import CANDIDATE, DELIVERY_CHECKPOINT, resume_groups
        from product_baseline import fingerprint

        with TemporaryDirectory() as root:
            receipt = Path(root) / "travel.json"
            previous = receipt.parent / "travel-native-logs"
            plans = previous / CANDIDATE
            plans.mkdir(parents=True)
            metadata = {"model_name": "model", "memory_system": CANDIDATE, "max_steps": 30, "judgement_mode": "none"}
            protocol = {"raw_logs": str(previous), "model": "model", "max_steps": 30, "judgement_mode": "none"}
            receipt.write_text(json.dumps({"protocol": protocol, "rows": []}))
            case_ids = (1, 2)
            for key, length in zip(case_ids, (2, 1), strict=True):
                order = range(1, length + 1)
                (plans / f"generated_plan_{key}.json").write_text(json.dumps({
                    "metadata": metadata,
                    "model_sole-planning_results": [{"person_idx": i} for i in order],
                    "scratchpads": [{"round": i} for i in order],
                }))
            groups = [{"id": key, "questions": ["first", "second"]} for key in case_ids]
            cases = {str(g["id"]): g for g in groups}
            target = Path(root) / "new" / CANDIDATE
            current = dict(protocol, raw_logs=str(target.parent))
            snapshot = previous / DELIVERY_CHECKPOINT
            user = f"data_1_model_{CANDIDATE}"
            recorded = [{"history_size": 1}, {"history_size": 2}]
            snapshot.write_text(json.dumps({"protocol_sha256": fingerprint(protocol), "deliveries": {user: recorded}}))
            restored = {}
            with patch("replay_travel_screen.verify_delivery") as verify:
                result = resume_groups(receipt, current, groups, cases, target, restored)
                verify.assert_called_once_with(
                    current, "1", cases["1"], [{"round": 1}, {"round": 2}],
                    [{"index": 1, "delivery": recorded[0]}, {"index": 2, "delivery": recorded[1]}],
                )
            self.assertEqual(set(result["candidate_plans"]), {"1"})
            self.assertEqual(restored, {user: recorded})
            self.assertEqual([f.name for f in target.iterdir()], ["generated_plan_1.json"])
            with self.assertRaisesRegex(ValueError, "same protocol"):
                resume_groups(receipt, dict(current, model="other"), groups, cases, target, {})

    def test_travel_reuses_the_frozen_configured_candidate_arm_only(self):
        from unittest.mock import patch

        from official_memoryarena_travel import (CANDIDATE, CANDIDATE_CHECKPOINT, candidate_checkpoint_files,
                                                  preserve_candidate_arm, restore_candidate_arm)
        from product_baseline import fingerprint

        with TemporaryDirectory() as directory:
            previous = Path(directory) / "travel.json"
            old_root = previous.with_name("travel-native-logs")
            destination = previous.parent / "retry-native-logs"
            destination.mkdir()
            group = {"id": 1, "questions": ["first"]}
            protocol = {"raw_logs": str(old_root), "model": "model", "max_steps": 30, "judgement_mode": "none",
                        "evaluation": {"config": {"candidate": {"runtime": "ts"}}}, "generation": {"agent": {}}}
            previous.write_text(json.dumps({"protocol": protocol, "rows": []}))
            paths = candidate_checkpoint_files(old_root, 1)
            paths["plan"].parent.mkdir(parents=True)
            paths["plan"].write_text(json.dumps({
                "metadata": {"model_name": "model", "memory_system": CANDIDATE,
                             "max_steps": 30, "judgement_mode": "none"},
                "model_sole-planning_results": [{"person_idx": 1}],
                "scratchpads": [{"round": 1, "total_steps": 2}],
            }))
            delivery = {"formation_calls": 1, "recall_calls": 2}
            calls = [{"attempt": 1}, {"attempt": 1}]
            user = f"data_1_model_{CANDIDATE}"
            paths["delivery"].write_text(json.dumps({"protocol_sha256": fingerprint(protocol),
                                                      "deliveries": {user: [delivery]}}))
            paths["gateway"].write_text("".join(json.dumps(call) + "\n" for call in calls))
            paths["usage"].parent.mkdir()
            paths["usage"].write_text(json.dumps({"total_input_tokens": 40, "total_output_tokens": 20,
                                                  "duration_seconds": 3}))
            state = Namespace(candidate_assembly={"settings_sha256": "settings"}, auxiliary_audit=[{"role": "embedding"}])
            preserve_candidate_arm(old_root, protocol, group, state, calls, [30.0])
            self.assertTrue((old_root / CANDIDATE_CHECKPOINT).is_file())

            current = {**protocol, "raw_logs": str(destination)}
            deliveries = {}
            with (patch("replay_travel_screen.verify_delivery") as verify,
                  patch("official_memoryarena_travel.audit_agent_generation", return_value={"verified": 2})):
                saved, restored = restore_candidate_arm(previous, current, group, {"1": group}, destination, deliveries)
                verify.assert_called_once_with(current, "1", group, [{"round": 1, "total_steps": 2}],
                                               [{"index": 1, "delivery": delivery, **delivery}])
            self.assertEqual(deliveries, {user: [delivery]})
            self.assertEqual(saved["candidate_assembly"], state.candidate_assembly)
            self.assertEqual(saved["auxiliary_audit"], state.auxiliary_audit)
            self.assertEqual(saved["recall_ms"], [30.0])
            self.assertIn("candidate_arm_checkpoint_sha256", restored)
            self.assertEqual(restored["candidate_usage_sha256"], saved["files"]["usage"])
            for name in ("gateway", "plan", "usage"):
                self.assertEqual(candidate_checkpoint_files(destination, 1)[name].read_bytes(),
                                 paths[name].read_bytes())
            usage = paths["usage"].read_bytes()
            paths["usage"].write_text("{}")
            with self.assertRaisesRegex(ValueError, "checkpoint differs"):
                restore_candidate_arm(previous, current, group, {"1": group}, destination, {})
            paths["usage"].write_bytes(usage)
            checkpoint = old_root / CANDIDATE_CHECKPOINT
            legacy = {**saved, "files": {name: value for name, value in saved["files"].items() if name != "usage"}}
            checkpoint.write_text(json.dumps(legacy))
            legacy_destination = previous.parent / "legacy-retry-native-logs"
            legacy_protocol = {**current, "raw_logs": str(legacy_destination)}
            with (patch("replay_travel_screen.verify_delivery"),
                  patch("official_memoryarena_travel.audit_agent_generation", return_value={"verified": 2})):
                _, legacy_restored = restore_candidate_arm(
                    previous, legacy_protocol, group, {"1": group}, legacy_destination, {},
                )
            self.assertEqual(legacy_restored["candidate_usage_sha256"], saved["files"]["usage"])
            self.assertEqual(candidate_checkpoint_files(legacy_destination, 1)["usage"].read_bytes(), usage)
            paths["gateway"].write_text("")
            with self.assertRaisesRegex(ValueError, "checkpoint differs"):
                restore_candidate_arm(previous, current, group, {"1": group}, destination, {})

    def test_travel_keeps_variants_of_seen_itineraries_out_of_both_reserved_splits(self):
        from travel_panels import plan_split

        cases = {str(i): {"base_person": {"daily_plans": [i // 2], "query": f"origin {i}"},
                          "questions": [f"traveler {i}"]} for i in range(10)}
        previous = {"dev": ["0"], "holdout": ["2"], "dataset_sha": "fixture"}
        manifest, origins, _, _ = plan_split(cases, previous)
        self.assertEqual(manifest["dev"], ["0", "1", "2", "3"])
        self.assertCountEqual(manifest["dev"] + manifest["validation"] + manifest["test"], cases)
        self.assertTrue(manifest["validation"] and manifest["test"])
        self.assertFalse({origins[k] for k in manifest["validation"]} & {origins[k] for k in manifest["test"]})
        cases["8"]["questions"] = [" TRAVELER   0 "]
        with self.assertRaises(ValueError):
            plan_split(cases, previous)

    def test_travel_validation_probe_reserves_the_whole_itinerary_without_opening_final_test(self):
        from unittest.mock import patch

        from travel_panels import register_validation_probe, usage_record

        cases = {str(i): {"base_person": {"daily_plans": [i // 2]}} for i in range(6)}
        panel = {"validation": ["0", "1", "2"], "test": ["4", "5"]}
        with TemporaryDirectory() as tmp, patch("travel_panels.ITINERARY_SHA", tiers.fingerprint(panel)):
            directory = Path(tmp)
            receipt = register_validation_probe(directory, cases, panel, ["0"], directory / "first")
            with self.assertRaisesRegex(ValueError, "already been reserved"):
                register_validation_probe(directory, cases, panel, ["1"], directory / "different-group")
            with self.assertRaisesRegex(ValueError, "registered Travel validation"):
                register_validation_probe(directory, cases, panel, ["4"], directory / "test")
            self.assertFalse(usage_record(directory, "test").exists())
            full_marker = usage_record(directory, "validation")
            self.assertEqual(full_marker.with_name(f"probe-{receipt['itinerary']}").read_text(), receipt["run_sha256"])
            full_marker.touch()
            with self.assertRaisesRegex(ValueError, "full Travel validation"):
                register_validation_probe(directory, cases, panel, ["2"], directory / "after-full")

    def test_candidate_comparison_uses_only_common_pairs_and_preserves_regressions(self):
        from compare_screens import paired

        def run(values):
            rows = [{"case": str(i), "index": i, "arms": {"base": {"correct": True},
                    "candidate": {"error": "timeout"} if value is None else {"correct": value}}}
                    for i, value in enumerate(values)]
            protocol = {"evaluation": {"config": {}, "config_sha256": tiers.fingerprint({})},
                        "screening": {"method": "stratified"}}
            stats = {"control_sha256": "control", "control_history_sha256": tiers.control_history(rows, "base"),
                     "units_sha256": "units", "receipt_sha256": tiers.fingerprint(rows), "reused": 0,
                     "attempted": len(values), "failed": values.count(None), "saved_calls": 0}
            return {"protocol": protocol, "rows": rows}, stats

        before = run([True, False, None, True])
        after = run([False, True, True, None])
        result = paired("persona", ("base", "candidate"), before, after)
        self.assertEqual((result["valid"], result["improved"], result["regressed"]), (2, 1, 1))
        self.assertEqual(result["difference"], 0)
        self.assertEqual(result["delivery"]["unrecorded"]["pairs"], 2)
        for doc, _ in (before, after):
            for row in doc["rows"]:
                row["delivery"] = dict(selected_sha256="set", ordered_sha256="order", context_sha256="text")
                row["arms"]["candidate"]["answer"] = str(row["arms"]["candidate"].get("correct"))
        after[0]["rows"][1]["delivery"]["ordered_sha256"] = "reversed"
        changes = paired("persona", ("base", "candidate"), before, after)["delivery"]
        self.assertEqual(changes["unchanged"]["answer_changed"], 1)
        self.assertEqual(changes["unchanged"]["regressed"], 1)
        self.assertEqual(changes["order"]["improved"], 1)
        after[0]["rows"][0]["case"] = "other"
        with self.assertRaises(ValueError):
            paired("persona", ("base", "candidate"), before, after)
