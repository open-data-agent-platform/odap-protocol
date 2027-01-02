"""Same F2 bytes; vary only independently captured R2 review material."""
import contextlib
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evidence
import exercise_delivery


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "round"
        self.control = evidence.capture(self.directory)
        self.index = self.directory / "index.json"
        self.trace = evidence.delivery.F2.read_bytes()
        self.addCleanup(self.assert_trace_unchanged)

    def assert_trace_unchanged(self):
        self.assertEqual(evidence.delivery.F2.read_bytes(), self.trace)

    def window(self, key):
        return self.directory / (key + ".json")

    def set_control(self, raw):
        self.index.write_bytes(raw)
        self.control["indexSha256"] = sha256(raw).hexdigest()

    def replace(self, channel, **changes):
        # Model a different observer's retained original, not a post-capture edit.
        path = self.window(channel)
        raw = json.dumps(json.loads(path.read_bytes()) | changes).encode()
        path.write_bytes(raw)
        index = json.loads(self.index.read_bytes())
        index["windows"][channel] = sha256(raw).hexdigest()
        self.set_control(json.dumps(index).encode())

    def compare(self, expected=1):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = evidence.main([self.control["runId"], str(self.directory),
                                    str(self.index), self.control["indexSha256"]])
        self.assertEqual(status, expected, output.getvalue())
        self.assertNotIn(self.control["runId"], output.getvalue())
        self.assertNotIn("not-for-output", output.getvalue())
        result = json.loads(output.getvalue())
        if status == 2:
            self.assertEqual(result, {"version": evidence.VERSION, "status": "NOT_COMPARED"})
        else:
            self.assertEqual(result["structure"]["finding"], "VERIFIED")
            self.assertEqual(result["localLinks"]["finding"], "VERIFIED")
            self.assertEqual(result["origin"]["finding"], "INSUFFICIENT_EVIDENCE")
            self.assertIsNone(result["independentReview"])
        return result

    def test_complete_is_not_authentication(self):
        result = self.compare(0)
        self.assertEqual(result["traceSha256"], sha256(self.trace).hexdigest())
        for key in ("execution", "delivery"):
            self.assertEqual(result[key]["comparison"], "MATCHED")
            self.assertEqual(result[key]["finding"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(result["execution"]["counts"]["jobs"], 1)
        self.assertEqual(result["delivery"]["counts"]["receiver"], 0)

    def test_missing_observation_is_not_a_zero(self):
        self.window("jobs").unlink()
        result = self.compare()
        self.assertIsNone(result["execution"]["counts"]["jobs"])
        self.assertEqual(result["execution"]["comparison"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(result["delivery"]["comparison"], "MATCHED")

    def test_absent_pin_excludes_even_present_window(self):
        index = json.loads(self.index.read_bytes())
        index["windows"]["checks"] = None
        self.set_control(json.dumps(index).encode())
        self.assertEqual(self.compare()["delivery"]["gaps"], {"checks": "NO_RETAINED_DIGEST"})

    def test_edited_unpinned_output_cannot_make_a_contradiction(self):
        path = self.window("cache")
        path.write_bytes(path.read_bytes() + b" ")
        result = self.compare()["delivery"]
        self.assertEqual(result["gaps"], {"cache": "DIGEST_MISMATCH"})
        self.assertIsNone(result["counts"]["cache"])
        self.assertEqual(result["contradictions"], {})

    def test_index_replacement_and_wrong_round(self):
        original = self.index.read_bytes()
        self.index.write_bytes(original + b" ")
        self.compare(2)
        self.set_control(b'{"runId":"other",' + original[1:])
        self.compare(2)
        for change in ({"runId": "other"}, {"traceSha256": "0" * 64}, {"version": "other"},
                       {"untrusted": "not-for-output"}, {"windows": []}):
            self.set_control(json.dumps(json.loads(original) | change).encode())
            self.compare(2)

    def test_another_runs_job_does_not_join_even_with_retained_digest(self):
        job = json.loads(self.window("jobs").read_bytes())
        self.replace("jobs", pin=job["pin"] | {"runId": "not-for-output"})
        self.assertEqual(self.compare()["execution"]["gaps"], {"jobs": "UNBOUND_WINDOW"})

    def test_different_upstream_conflicts_only_with_execution(self):
        self.replace("jobs", records=exercise_delivery.observe(job_inputs="upstream-2")["jobs"])
        result = self.compare()
        self.assertEqual(result["execution"]["finding"], "CONTRADICTED")
        self.assertEqual(result["delivery"]["comparison"], "MATCHED")

    def test_complete_empty_job_history_differs_from_a_missing_file(self):
        self.replace("jobs", records=[])
        result = self.compare()["execution"]
        self.assertEqual(result["counts"]["jobs"], 0)
        self.assertEqual(result["contradictions"], {"jobs": "MISSING_EXECUTION_EFFECT"})

    def test_valid_short_crossing_survives_other_gaps(self):
        self.window("receiver").unlink()
        self.window("claims").unlink()
        self.replace("traces", coveredThrough=7, records=exercise_delivery.observe(revoke=False)["traces"])
        result = self.compare()
        self.assertEqual(result["execution"]["comparison"], "INSUFFICIENT_EVIDENCE")
        output = result["delivery"]
        self.assertEqual(output["finding"], "CONTRADICTED")
        self.assertEqual(output["contradictions"], {"traces": "SIDE_OUTPUT"})
        self.assertIsNone(output["counts"]["traces"])
        self.assertEqual(set(output["gaps"]), {"traces", "receiver"})

    def test_review_uses_the_checked_snapshot(self):
        original = evidence.delivery.compare

        def swap(run_id, directory):
            self.window("claims").write_bytes(b"not-for-output")
            return original(run_id, directory)

        with patch.object(evidence.delivery, "compare", side_effect=swap):
            self.compare(0)
        self.assertEqual(self.compare()["execution"]["gaps"], {"claims": "DIGEST_MISMATCH"})

    def test_no_overwrite(self):
        before = self.index.read_bytes()
        with self.assertRaises(FileExistsError):
            evidence.capture(self.directory)
        self.assertEqual(self.index.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
