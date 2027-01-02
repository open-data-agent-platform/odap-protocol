"""R5 controls and counterexamples. Use only disposable synthetic captures."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exercise_recovery import exercise
from recovery import FIELDS, review


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "case"
        self.controls = exercise(self.folder)

    def path(self, name):
        return self.folder / (name + ".json")

    def read(self, name):
        return json.loads(self.path(name).read_bytes())

    def put(self, name, doc):
        self.path(name).write_bytes(json.dumps(doc).encode())

    def expect(self, status, reason):
        result, code = review(*self.controls, self.folder)
        self.assertEqual((code, result["reason"]), (status, reason), result)
        self.assertIsNone(result["independentReview"])
        return result

    def test_reconnect_before_and_after_job_visibility(self):
        late = self.expect(0, "ORIGINAL_JOB_ONLY")
        self.assertEqual(late["counts"], dict(claims=1, sends=1, jobs=1, recovery=2))
        self.assertEqual(self.read("jobs")["records"][0]["step"], 6)
        self.folder = self.folder.parent / "early"
        self.controls = exercise(self.folder, late=False)
        self.assertEqual(self.read("jobs")["records"][0]["step"], 4)
        self.expect(0, "ORIGINAL_JOB_ONLY")

    def test_no_capture_overwrite(self):
        with self.assertRaises(FileExistsError):
            exercise(self.folder)
        self.expect(0, "ORIGINAL_JOB_ONLY")

    def test_complete_observations_required(self):
        for channel in FIELDS:
            original = self.read(channel)
            self.path(channel).unlink()
            result = self.expect(1, "UNREADABLE_WINDOW")
            self.assertIsNone(result["counts"][channel])
            self.put(channel, dict(original, records=[]))
            self.expect(1, "NO_RECONCILIATION" if channel == "recovery" else "MISSING_ORIGINAL")
            self.put(channel, original)

    def test_duplicate_effect_even_with_reused_id_and_partial_coverage(self):
        self.path("recovery").unlink()
        for channel, reason in (("claims", "REPEATED_CLAIM"), ("sends", "REPEATED_SEND"),
                                ("jobs", "REPEATED_JOB")):
            source = self.read(channel)
            row = source["records"][0]
            self.put(channel, dict(source, coveredThrough=8, records=[row, dict(row, step=8)]))
            report = self.expect(1, reason)
            self.assertEqual(report["outcome"], "CONTRADICTED")
            self.assertIsNone(report["counts"][channel])
            self.put(channel, source)

    def test_every_link_and_order(self):
        for channel, fields in FIELDS.items():
            source = self.read(channel)
            for field in fields | {"step"}:
                changed = self.read(channel)
                row = changed["records"][0]
                bad_steps = {"claims": 2, "sends": 3, "jobs": 2, "recovery": 5}
                row[field] = bad_steps[channel] if field == "step" else "other"
                self.put(channel, changed)
                reason = "ORIGINAL_ORDER" if field == "step" else "ORIGINAL_MISMATCH"
                if channel == "recovery" or field == "jobId":
                    reason = "WRONG_RECONCILIATION"
                self.expect(1, reason)
                self.put(channel, source)

    def test_divergent_lookups_even_without_job_log(self):
        self.path("jobs").unlink()
        changed = self.read("recovery")
        changed["records"][1]["jobId"] = "other"
        self.put("recovery", changed)
        self.expect(1, "WRONG_RECONCILIATION")

    def test_untrusted_pins_and_byte_changes(self):
        run, dispatch = self.controls
        for controls in [(run, "other"), ("other", dispatch)]:
            self.controls = controls
            self.expect(1, "UNBOUND_WINDOW")
        self.controls = run, dispatch
        for name in ("original", "retry"):
            raw = self.path(name).read_bytes()
            self.path(name).write_bytes(raw + b" ")
            self.expect(1, "UNBOUND_WINDOW")
            self.path(name).write_bytes(raw)

    def test_wrong_scope_before_windows(self):
        self.path("claims").unlink()
        base = self.read("retry")
        for key in ("tenantId", "requestId", "intentId"):
            self.put("retry", dict(base, **{key: "after-request"}))
            self.assertEqual(self.expect(2, "ACCESS_DENIED")["counts"], {})
        base["request"]["scope"]["principalId"] = "other"
        self.put("retry", base)
        self.expect(2, "ACCESS_DENIED")

    def test_changed_action_or_release(self):
        base = self.read("retry")
        self.put("retry", dict(base, release=dict(base["release"], reviewRef="other")))
        self.expect(2, "OUTSIDE_R5")
        base["request"]["action"]["purpose"] = "other"
        self.put("retry", base)
        self.expect(2, "OUTSIDE_R5")

    def test_conflicting_message_and_missing_predecessor(self):
        retry = self.read("retry")
        retry["decision"]["messageId"] = "after-report-1"
        self.put("retry", retry)
        self.expect(2, "REFERENCE_CONFLICT")
        original = self.read("original")
        original["reports"].pop(0)
        self.put("original", original)
        self.expect(2, "REFERENCE_CONFLICT")
        retry["decision"]["messageId"] = "retry-decision"
        self.put("retry", retry)
        self.expect(2, "HISTORY_GAP")

    def test_retry_history_is_not_an_execution_permit(self):
        retry = json.loads(self.path("original").read_text(encoding="utf-8").replace("after-", "retry-"))
        retry["intentId"] = "after-intent"
        retry["reports"] = retry["reports"][:1]
        for event, reason in [("CLAIMED", "RETRY_HISTORY_DISAGREES"), ("CLAIM_UNKNOWN", "UNRESOLVED_RETRY")]:
            retry["reports"][0]["receipt"]["event"] = event
            self.put("retry", retry)
            for channel in FIELDS:
                window = self.read(channel)
                window["pin"]["retrySha256"] = sha256(self.path("retry").read_bytes()).hexdigest()
                self.put(channel, window)
            self.expect(1, reason)

    def test_invalid_records_never_echo_input(self):
        doc = self.read("jobs")
        doc["records"][0]["step"] = True
        doc["records"][0]["jobId"] = "private-marker"
        self.put("jobs", doc)
        self.assertNotIn("private-marker", json.dumps(self.expect(1, "INVALID_OBSERVATION")))
        self.path("jobs").write_bytes(b'{"channel":"jobs","channel":"jobs"}')
        self.expect(1, "UNREADABLE_WINDOW")
        self.path("retry").write_bytes(b'{"tenantId":1,"tenantId":1}')
        self.expect(2, "INVALID_MESSAGE")


if __name__ == "__main__":
    unittest.main()
