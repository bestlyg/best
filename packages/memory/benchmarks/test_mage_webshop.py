"""购物结账审计保留完整的零购买样本。"""

from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import unittest

from audit_mage_webshop import checkout_log, checkout_prices
from run_mage_webshop import frozen_bundle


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
