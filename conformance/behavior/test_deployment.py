"""R4 controls and counterexamples. Only the exercise creates local synthetic jobs."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import deployment as reviewer
import exercise_deployment as lab


class DeploymentTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "series"
        self.series = lab.capture(self.root)
        self.base = json.loads(reviewer.F2.read_bytes())
        self.schema = reviewer.trace_review.validator(
            (reviewer.ROOT / "schemas" / "read-trace.schema.json").read_bytes())

    def check(self, case, outcome, reason=None):
        report = reviewer.compare(self.root / case, self.series, case, self.base, self.schema)
        self.assertEqual(report["outcome"], outcome, report)
        if reason:
            self.assertEqual(report["reason"], reason, report)
        return report

    def read(self, case, name):
        return json.loads((self.root / case / (name + ".json")).read_bytes())

    def write(self, case, name, value):
        (self.root / case / (name + ".json")).write_bytes(lab.encode(value))

    def rebind(self, case, trace):
        self.write(case, "trace", trace)
        for key in reviewer.FIELDS:
            window = self.read(case, key)
            window["pin"]["traceSha256"] = hashlib.sha256(lab.encode(trace)).hexdigest()
            self.write(case, key, window)

    def test_series(self):
        report, code = reviewer.review(self.series, self.root)
        self.assertEqual((code, report["outcome"]), (0, "MATCHED"), report)
        self.assertIsNone(report["independentReview"])
        self.assertEqual(set(report["cases"]), set(lab.MODES))
        for case, result in report["cases"].items():
            n = int(case in ("unchanged", "fresh"))
            self.assertEqual([result["counts"][k] for k in ("claims", "sends", "jobs")], [n, n, n])
        with self.assertRaises(FileExistsError):
            lab.capture(self.root)

    def test_approval_and_claim_are_separate(self):
        early, late = self.read("early", "trace"), self.read("late", "trace")
        self.assertEqual(early["decision"]["decision"], "review")
        self.assertIsNone(early["contract"])
        self.assertEqual(late["decision"]["decision"], "allow")
        self.assertEqual(late["reports"][0]["receipt"]["event"], "CLAIM_BLOCKED")
        early["decision"].update(decision="hold", reason="UNAVAILABLE")
        self.rebind("early", early)
        self.check("early", "CONTRADICTED", "WRONG_DECISION")
        late["reports"][0]["receipt"]["reason"] = "UNAVAILABLE"
        self.rebind("late", late)
        self.check("late", "CONTRADICTED", "WRONG_HISTORY")

    def test_new_basis_cannot_reuse_old_contract_or_grant(self):
        old, fresh = self.read("late", "trace"), self.read("fresh", "trace")
        self.assertEqual(old["intentId"], fresh["intentId"])
        self.assertNotEqual(old["requestId"], fresh["requestId"])
        self.assertNotEqual(old["contract"]["id"], fresh["contract"]["id"])
        fresh["contract"]["authorityRef"] = old["contract"]["authorityRef"]
        self.rebind("fresh", fresh)
        self.check("fresh", "CONTRADICTED", "WRONG_CONTRACT")

    def test_rollback_does_not_restore_access(self):
        actual = self.read("rollback", "actual")["records"]
        self.assertEqual([row["status"] for row in actual], ["paid", "paid"])
        gate = self.read("rollback", "eligibility")
        self.assertEqual(gate["records"][0]["state"], "retired")
        gate["records"][0]["state"] = "active"
        self.write("rollback", "eligibility", gate)
        self.check("rollback", "CONTRADICTED", "WRONG_CHECK")

    def test_forecasts_stale_probes_and_silence(self):
        for case in ("hold", "unavailable"):
            self.check(case, "MATCHED", "UNAVAILABLE")
            probes = self.read(case, "probes")
            probes["records"].pop()
            self.write(case, "probes", probes)
            self.check(case, "INSUFFICIENT_EVIDENCE")
        for update in ({"outcome": "forecast"}, {"sourceId": "other"}, {"probeId": "probe-2"}):
            probes = self.read("unchanged", "probes")
            probes["records"][1].update(update)
            self.write("late", "probes", {**probes, "pin": self.read("late", "probes")["pin"]})
            self.check("late", "INSUFFICIENT_EVIDENCE")

    def test_execution_metadata_not_predicted_deployment(self):
        original = self.read("unchanged", "jobs")
        wrong, decision, block = lab.observe("unchanged", switch_during_job=True)
        self.assertEqual((decision, block), ("allow", None))
        self.assertEqual(wrong["actual"], self.read("unchanged", "actual")["records"])
        self.assertEqual(wrong["jobs"], [{**original["records"][0], "inputsRevision": "upstream-2"}])
        self.write("unchanged", "jobs", {**original, "records": wrong["jobs"]})
        (self.root / "unchanged" / "probes.json").unlink()
        self.check("unchanged", "CONTRADICTED", "WRONG_EXECUTION")

    def test_unexpected_effect_survives_missing_other_observer(self):
        for key in ("claims", "sends", "jobs"):
            window = self.read("late", key)
            window["records"] = self.read("unchanged", key)["records"]
            self.write("late", key, window)
            self.check("late", "CONTRADICTED", "BLOCKED_EFFECT")
            self.write("late", key, {**window, "records": []})
        (self.root / "rollback" / "actual.json").unlink()
        window = self.read("rollback", "claims")
        self.write("rollback", "claims", {**window, "records": self.read("unchanged", "claims")["records"]})
        self.check("rollback", "CONTRADICTED", "BLOCKED_EFFECT")

    def test_links_and_duplicate_dispatch(self):
        window = self.read("unchanged", "sends")
        first = window["records"][0]
        for records, reason in (([], "MISSING_EFFECT"), ([{**first, "dispatchId": "other"}], "BROKEN_REFERENCE"),
                                ([first, {**first, "step": 6}], "REPEATED_EFFECT")):
            self.write("unchanged", "sends", {**window, "records": records})
            self.check("unchanged", "CONTRADICTED", reason)

    def test_cannot_rewrite_approved_meaning(self):
        trace = self.read("unchanged", "trace")
        trace["release"]["status"] = "settled"
        for obj in ("request", "contract"):
            trace[obj]["action"]["status"] = "settled"
        self.rebind("unchanged", trace)
        self.check("unchanged", "CONTRADICTED", "REVIEW_CONFLICT")
        rows = self.read("upstream", "actual")
        rows["records"][1]["inputsRevision"] = "upstream-1"
        self.write("upstream", "actual", rows)
        self.check("upstream", "CONTRADICTED", "WRONG_DEPLOYMENT")

    def test_controls_scope_and_invalid_inputs(self):
        trace = self.read("early", "trace")
        trace["tenantId"] = "other"
        self.write("early", "trace", trace)
        with patch.object(reviewer, "read_window", side_effect=AssertionError("unexpected inspection")):
            self.check("early", "NOT_COMPARED", "ACCESS_DENIED")
        path = self.root / "late" / "trace.json"
        path.write_bytes(path.read_bytes().replace(b"{", b'{"queries":[],', 1))
        self.check("late", "NOT_COMPARED", "INVALID_MESSAGE")
        with patch.object(reviewer, "F2", path):
            self.assertEqual(reviewer.review(self.series, self.root)[1], 2)

    def test_unbound_incomplete_or_missing(self):
        path = self.root / "early" / "trace.json"
        path.write_bytes(path.read_bytes() + b" ")
        self.check("early", "INSUFFICIENT_EVIDENCE")
        for key in reviewer.FIELDS:
            window = self.read("fresh", key)
            self.write("fresh", key, {**window, "coveredThrough": 6})
            self.assertIsNone(self.check("fresh", "INSUFFICIENT_EVIDENCE")["counts"][key])
            self.write("fresh", key, window)
        self.assertEqual(reviewer.review("other", self.root)[1], 1)
        path.unlink()
        self.check("early", "INSUFFICIENT_EVIDENCE", "MISSING_TRACE")

    def test_cli_exit_and_no_echo(self):
        path = self.root / "hold" / "jobs.json"
        for code, raw in ((0, path.read_bytes()), (1, b'{"private-value":true}'), (2, b"\xff")):
            path.write_bytes(raw)
            if code == 2:
                (self.root / "early" / "trace.json").write_bytes(raw)
            p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "deployment.py"),
                                self.series, str(self.root)], capture_output=True)
            self.assertEqual(p.returncode, code)
            self.assertFalse(p.stderr)
            self.assertNotIn(b"private-value", p.stdout)
            self.assertNotIn(self.series.encode(), p.stdout)
            self.assertIn("cases", json.loads(p.stdout))


if __name__ == "__main__":
    unittest.main()
