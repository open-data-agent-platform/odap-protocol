"""Regression checks for the offline report boundary."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import selfcheck as suite
import exercise
import revocation
import run


def invoke(*args):
    output = StringIO()
    with patch.object(sys, "argv", ["selfcheck.py", *args]), redirect_stdout(output):
        code = suite.main()
    result = json.loads(output.getvalue())
    if result["exitCode"] != code or result["matched"] is not (code == 0):
        raise AssertionError("inconsistent exit and report")
    return result


class SuiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as parent:
            dest = Path(parent) / "new"
            cls.report = invoke("--keep", str(dest))
            if not cls.report["matched"]:
                raise AssertionError("incomplete baseline")
            if json.loads((dest / "report.json").read_bytes()) != cls.report:
                raise AssertionError("different retained report")
            cls.records = {row["directory"]: row for row in cls.report["behavior"]}
            first = cls.records["R1"]
            observed, status = revocation.compare(*first["controls"], dest / "R1")
            if observed != first["review"] or status != 0:
                raise AssertionError("cannot replay retained observations")

    def test_coverage_and_scope(self):
        self.assertEqual(len(self.report["files"]["cases"]), 8)
        self.assertEqual(set(self.records), {"R1", "R2", "R3-healthy", "R3-revoked", "R3-after-claim",
                         "R4", "R5", "R6-confirmed", "R6-lost-ack", "R6-lost-transfer", "R7-R8"})
        self.assertTrue(all(r["matched"] and r["reviewerExit"] == 0 for r in self.records.values()))
        for key in ("independentReview", "interoperability", "gatewayVerified"):
            self.assertIsNone(self.report[key])

    def test_unknown_must_not_become_verified(self):
        files = deepcopy(self.report["files"])
        files["cases"][0]["observed"]["execution"] = "VERIFIED"
        self.assertEqual(suite.check_files(files), 1)
        files["cases"][-1] = files["cases"][0]
        with self.assertRaises(ValueError):
            suite.check_files(files)

    def test_incomplete_controls(self):
        report = deepcopy(self.records["R4"]["review"])
        report["cases"].pop("rollback")
        with self.assertRaises(ValueError):
            suite.evaluate("R4", None, None, report, 0)
        report = deepcopy(self.records["R7-R8"]["review"])
        report["cases"]["R8"]["phases"].pop("revoked")
        with self.assertRaises(ValueError):
            suite.evaluate("R7-R8", None, None, report, 0)

    def test_partial_result_cannot_be_hidden_by_top_level_match(self):
        report = deepcopy(self.records["R4"]["review"])
        report["cases"]["late"]["gaps"]["jobs"] = "MISSING"
        self.assertEqual(suite.evaluate("R4", None, None, report, 0), 1)
        report = deepcopy(self.records["R6-lost-ack"]["review"])
        report["acknowledged"] = True
        self.assertEqual(suite.evaluate("R6", "lost-ack", "UNCONFIRMED", report, 0), 1)

    def test_unknown_counts_are_not_zero(self):
        report = deepcopy(self.records["R1"]["review"])
        for missing in (False, None, -1):
            report["counts"]["jobs"] = missing
            self.assertEqual(suite.evaluate("R1", None, "BLOCKED_BEFORE_CLAIM", report, 0), 1)
        report = deepcopy(self.records["R7-R8"]["review"])
        del report["cases"]["R8"]["phases"]["revoked"]["counts"]["claims"]
        self.assertEqual(suite.evaluate("R7-R8", None, None, report, 0), 1)

    def test_failure_and_abnormal_exit(self):
        result = self.records["R1"]["review"]
        for code in (1, 2):
            self.assertEqual(suite.evaluate("R1", None, "BLOCKED_BEFORE_CLAIM", result, code), code)
        for code in (False, None, -1, 128):
            with self.assertRaises(ValueError):
                suite.evaluate("R1", None, "BLOCKED_BEFORE_CLAIM", result, code)

    def test_failed_capture_no_success_or_sensitive_details(self):
        with patch.object(exercise, "capture", side_effect=RuntimeError("not-for-output")):
            result = invoke()
        self.assertEqual(result["stage"], "R1")
        self.assertEqual(result["exitCode"], 2)
        self.assertNotIn("not-for-output", json.dumps(result))

    def test_existing_directory_preserved(self):
        with TemporaryDirectory() as parent:
            first = Path(parent) / "report.json"
            first.write_bytes(b"keep")
            with patch.object(run, "run") as runner:
                result = invoke("--keep", parent)
                runner.assert_not_called()
            self.assertEqual(result["exitCode"], 2)
            self.assertEqual(first.read_bytes(), b"keep")


if __name__ == "__main__":
    unittest.main()
