"""购物结账审计保留完整的零购买样本。"""

from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from io import StringIO
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from audit_mage_webshop import checkout_log, checkout_prices
from mage_webshop_store import configure_catalog, load_product_catalog
from run_mage_webshop import STORE_START_TIMEOUT, frozen_bundle, run_store


class NativeStoreTests(unittest.TestCase):
    def test_store_can_publish_address_after_ninety_seconds(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = SimpleNamespace(worker_python=root / "python", assets=root,
                                   human_attributes=root, dataset=root, stream_product_catalog=True,
                                   preclean_product_catalog=False)
            process = Mock()
            process.poll.side_effect = [None, None, -9]
            process.wait.return_value = -9

            def publish_address(_):
                (root / "store-address.json").write_text('{"port": 8123}')

            with (patch("run_mage_webshop.subprocess.Popen", return_value=process) as start,
                  patch("run_mage_webshop.monotonic", side_effect=[0, 97, 98]),
                  patch("run_mage_webshop.sleep", side_effect=publish_address)):
                with run_store(args, root, root) as address:
                    self.assertEqual(address, "http://127.0.0.1:8123")
            self.assertEqual(start.call_args.args[0][-1], "--stream-product-catalog")
            process.terminate.assert_not_called()
            receipt = json.loads((root / "store-process.json").read_bytes())
            self.assertEqual(receipt, {"startup_timeout_seconds": STORE_START_TIMEOUT, "ready_seconds": 98,
                                       "exit_before_cleanup": -9, "process_exit": -9})

    def test_startup_deadline_records_intentional_cleanup(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            args = SimpleNamespace(worker_python=root / "python", assets=root,
                                   human_attributes=root, dataset=root, stream_product_catalog=False,
                                   preclean_product_catalog=False)
            process = Mock()
            process.poll.return_value = None
            process.wait.return_value = -15
            with (patch("run_mage_webshop.subprocess.Popen", return_value=process) as start,
                  patch("run_mage_webshop.monotonic", side_effect=[0, STORE_START_TIMEOUT])):
                with self.assertRaisesRegex(TimeoutError, "store did not bind"):
                    with run_store(args, root, root):
                        self.fail("Store unexpectedly reached evaluation")
            self.assertNotIn("--stream-product-catalog", start.call_args.args[0])
            process.terminate.assert_called_once()
            receipt = json.loads((root / "store-process.json").read_bytes())
            self.assertEqual(receipt, {"startup_timeout_seconds": STORE_START_TIMEOUT, "ready_seconds": None,
                                       "exit_before_cleanup": None, "process_exit": -15})


class CatalogTests(unittest.TestCase):
    def test_parser_matches_native_json_across_read_boundaries(self):
        source = (' \r\n[ {"id": "1", "O": "报价🙂 \\" } ] ,", "id": "2", '
                  '"nested": [{"price": -4.5e-8}, true, null]}, {"id": "3"}] \t\n')
        for chunk_size in (1, 2, 9, 64):
            with self.subTest(chunk_size=chunk_size):
                products = load_product_catalog(StringIO(source), chunk_size=chunk_size)
                self.assertEqual(products, json.loads(source))
                self.assertIs(next(iter(products[0])), next(iter(products[1])))

    def test_parser_validates_the_entire_catalog(self):
        self.assertEqual(load_product_catalog(StringIO("[ \n ] \r\n"), chunk_size=2), [])
        for invalid in ("[{}", "[{},]", "[1]", "[{} {}]", "[{}] true", '[{"truncated":'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                load_product_catalog(StringIO(invalid), chunk_size=3)

    def test_streaming_applies_only_to_the_product_file(self):
        with TemporaryDirectory() as directory:
            catalog = Path(directory) / "items_shuffle.json"
            catalog.write_text('[{"asin": "test"}]')
            attributes = Path(directory) / "attributes.json"
            attributes.write_text('{"test": ["fiction"]}')
            engine = SimpleNamespace(json=json)
            configure_catalog(engine, catalog, stream_catalog=True)
            with (catalog.open() as products, attributes.open() as attrs,
                  patch("mage_webshop_store.load_product_catalog", wraps=load_product_catalog) as streamed):
                self.assertEqual(engine.json.load(products), [{"asin": "test"}])
                self.assertEqual(engine.json.load(attrs), {"test": ["fiction"]})
                self.assertEqual(engine.json.loads('{"id": "test"}'), {"id": "test"})
            streamed.assert_called_once_with(products, clean_products=None)

    def test_precleaning_uses_the_native_cleaner_in_batches(self):
        rows = [{"id": i, "unused": str(i), "nested": {"unused": i}} for i in range(8193)]
        raw = json.dumps(rows)

        def clean(products):
            for product in products:
                product.pop("unused", None)
            return products

        with TemporaryDirectory() as directory:
            catalog = Path(directory) / "items_shuffle.json"
            catalog.write_text(raw)
            engine = SimpleNamespace(json=json, clean_product_keys=Mock(wraps=clean))
            configure_catalog(engine, catalog, stream_catalog=False, preclean_catalog=True)
            with catalog.open() as products:
                actual = engine.json.load(products)

        self.assertEqual(actual, clean(json.loads(raw)))
        self.assertEqual(actual, clean(actual))
        self.assertEqual([len(call.args[0]) for call in engine.clean_product_keys.call_args_list], [4096, 4096, 1])


class CheckoutAuditTests(unittest.TestCase):
    def test_native_runner_only_exposes_questions_for_a_paired_development_group(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            task = root / "task.json"
            task.write_text(json.dumps({"steps": [{"target_asin": "A123456789"}]}))
            dataset = root / "dataset.jsonl"
            dataset.write_text(json.dumps({
                "id": 8, "questions": ["Find a book"], "answers": [{"target_asin": "A123456789"}],
            }) + "\n")
            entry = {"id": 8, "task_file": task.name, "sha256": sha256(task.read_bytes()).hexdigest()}
            panel = {"panels": {"dev": [entry], "holdout": [{"id": 11}]},
                     "dataset_sha256": sha256(dataset.read_bytes()).hexdigest()}
            receipt = {"split": "dev", "protocol": {"memory_profile": "configured", "panel_sha256": "panel"},
                       "rows": [{"id": 8, "arms": {"best-memory-hybrid": {"valid": True}}}]}
            model_input, answers = frozen_bundle(8, receipt, root / "panel.json", panel, "panel", dataset)
            self.assertEqual(model_input["answers"], [{"target_asin": ""}])
            self.assertEqual(answers, ["A123456789"])
            with self.assertRaisesRegex(ValueError, "completed frozen Advanced development group"):
                frozen_bundle(11, receipt, root / "panel.json", panel, "panel", dataset)
            plan = {**receipt, "stage": "shopping-dispatch", "smoke": False, "selected_groups": [8], "rows": [],
                    "protocol": {**receipt["protocol"], "evaluation": {"candidate_freeze_sha256": "freeze"}}}
            self.assertEqual(frozen_bundle(8, plan, root / "panel.json", panel, "panel", dataset),
                             (model_input, answers))
            plan["selected_groups"].append(11)
            with self.assertRaisesRegex(ValueError, "differs from the frozen Shopping dispatch"):
                frozen_bundle(11, plan, root / "panel.json", panel, "panel", dataset)

    def test_opened_steps_without_successful_checkouts_remain_in_denominator(self):
        with TemporaryDirectory() as directory:
            log = Path(directory) / "store.log"
            log.write_text(
                '"GET /bundle_8_0_w0123abcd HTTP/1.1" 200 -\n'
                '"GET /bundle_8_1_w0123abcd HTTP/1.1" 200 -\n'
                '"GET /done/bundle_8_0_w0123abcd/A123456789/%7B%7D HTTP/1.1" 503 -\n'
            )
            steps, events, _ = checkout_log(log, 8, 2)
            self.assertEqual(steps, [[], []])
            self.assertEqual(events, [])

    def test_replayed_checkout_prices_follow_the_store_session(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "checkout-prices.jsonl"
            events = [(0, "bundle_8_0_w0123abcd", "A123456789"),
                      (2, "bundle_8_2_w0123abcd", "B123456789"),
                      (0, "bundle_8_0_w0123abcd", "C123456789")]
            rows = [{"session": session, "asin": asin, "price": price}
                    for (_, session, asin), price in zip(events, (10, 20, 30), strict=True)]
            path.write_text("\n".join(map(json.dumps, rows)))
            purchases, _ = checkout_prices(path, events, 3)
            self.assertEqual(purchases, [
                {"step": 1, "purchased_asin": "C123456789", "purchased_price": 30},
                {"step": 2, "purchased_asin": None},
                {"step": 3, "purchased_asin": "B123456789", "purchased_price": 20},
            ])
            path.write_text("\n".join(map(json.dumps, rows[::-1])))
            with self.assertRaisesRegex(ValueError, "Checkout price does not match"):
                checkout_prices(path, events, 3)
