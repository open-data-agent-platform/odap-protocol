"""Synthetic envelope tests, not evidence of Gateway behavior."""
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_export as probe


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.doc = dict.fromkeys(probe.NATIVE_KEYS)
        self.doc.update(version="paid-orders-review-2", synthetic=True,
                        providerExecution=False, rows=["no-echo-marker"])

    def invoke(self, raw, digest=None):
        with TemporaryDirectory() as d:
            path = Path(d) / "rerun.json"
            path.write_bytes(raw)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = probe.main([str(path), digest or sha256(raw).hexdigest()])
            self.assertEqual(path.read_bytes(), raw)
            self.assertNotIn("no-echo-marker", buf.getvalue())
            return rc, json.loads(buf.getvalue())

    def test_native_failure_is_not_a_control_failure(self):
        rc, result = self.invoke(json.dumps(self.doc).encode())
        self.assertEqual(rc, 1)
        self.assertEqual(result["nativeParse"], "INVALID_MESSAGE")
        self.assertFalse(result["mappingApplied"])
        self.assertEqual(result["behavior"], "NOT_TESTED")
        self.assertIn("coreVersion", result["missingRequiredRootKeys"])
        self.assertEqual(set(result["unmappedRootKeys"]), probe.NATIVE_KEYS)
        self.assertEqual([result["fileControls"][k] for k in ("F1", "F2", "F5")],
                         ["LINKED", "LINKED", "REFERENCE_CONFLICT"])

    def test_wrong_digest_or_wrong_artifact_is_not_a_negative_result(self):
        raw = json.dumps(self.doc).encode()
        self.assertEqual(self.invoke(raw, "0" * 64)[0], 2)
        self.assertEqual(self.invoke(b'{"synthetic":true,' + raw[1:])[0], 2)
        self.assertEqual(self.invoke(probe.controls.sample("claim"))[0], 2)
        for edit in ({"synthetic": 1}, {"providerExecution": True},
                     {"version": "other"}, {"extra": "no-echo-marker"}):
            self.assertEqual(self.invoke(json.dumps(self.doc | edit).encode())[0], 2)


if __name__ == "__main__":
    unittest.main()
