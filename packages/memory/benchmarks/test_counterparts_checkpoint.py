"""续跑时防止重复写入已经落盘但未被当前回执确认的会话。"""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from counterparts_bridge.ingest_checkpoint import verify_checkpoint


class CounterpartsCheckpointTests(unittest.TestCase):
    def test_resume_only_the_exact_uncommitted_session_after_a_writer_timeout(self):
        model = "model"
        call = {"role": "background_writer", "model": model, "returned_model": model}
        plan = {"case": "history", "sessions": [{"key": "session_1", "sha256": "first"},
                                                {"key": "session_2", "sha256": "second"}]}
        writes = [{"key": "session_1", "input_sha256": "first", "generation": [call],
                   "write": {"ok": True, "session": "session_1", "memories": 1, "chapters": 0}}]
        meta = {"sessions": ["session_1"], "writerModel": model, "counterparts": "0.4.8",
                "transport": "api", "memories": 1, "chapters": 0}
        failure = [call, {"error_type": "TimeoutError", "status": None}]
        with TemporaryDirectory() as tmp:
            paths = [Path(tmp, name + ".json") for name in ("plan", "writes", "meta", "failure")]
            for path, doc in zip(paths, (plan, writes, meta, failure), strict=True):
                path.write_text(json.dumps(doc))
            options = {"plan_sha256": sha256(paths[0].read_bytes()).hexdigest(), "model": model}
            verified = verify_checkpoint(*paths, **options)
            self.assertEqual((verified["verified_sessions"], verified["resume_from"]), (1, "session_2"))
            paths[2].write_text(json.dumps({**meta, "sessions": ["session_1", "session_2"]}))
            with self.assertRaisesRegex(ValueError, "store moved"):
                verify_checkpoint(*paths, **options)
            paths[2].write_text(json.dumps(meta))
            paths[3].write_text(json.dumps([call, {**failure[-1], "returned_model": model}]))
            with self.assertRaisesRegex(ValueError, "before its response"):
                verify_checkpoint(*paths, **options)
