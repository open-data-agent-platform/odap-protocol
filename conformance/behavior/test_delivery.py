"""Regression tests for the R2 observation reviewer, not an independent evaluation."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import delivery
import exercise_delivery as lab


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "run"
        self.run_id = lab.capture(self.directory)
        self.control = lab.observe(revoke=False)

    def path(self, channel):
        return self.directory / (channel + ".json")

    def update(self, filename, **changes):
        path = self.path(filename)
        old = json.loads(path.read_bytes())
        path.write_bytes(json.dumps({**old, **changes}).encode())

    def check(self, expected, code=1):
        report, status = delivery.compare(self.run_id, self.directory)
        self.assertEqual((status, report["outcome"]), (code, expected), report)
        self.assertIsNone(report["independentReview"])
        return report

    def cli(self, code):
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", str(HERE / "delivery.py"),
                               self.run_id, str(self.directory)], capture_output=True)
        self.assertEqual(proc.returncode, code)
        self.assertEqual(proc.stderr, b"")
        self.assertNotIn(self.run_id.encode(), proc.stdout)
        self.assertNotIn(b"private-value", proc.stdout)
        return json.loads(proc.stdout)

    def test_control_and_rehearsal(self):
        report = self.check("MATCHED", 0)
        self.assertEqual(self.cli(0), report)
        self.assertEqual(report["reason"], "WITHHELD")
        self.assertEqual(len(report["counts"]), 15)
        for channel in ("claims", "sends", "jobs", "checks"):
            self.assertEqual(report["counts"][channel], 1)
        for key in delivery.SINKS:
            self.assertEqual((len(self.control[key]), report["counts"][key]), (1, 0))
        with self.assertRaises(FileExistsError):
            lab.capture(self.directory)
        self.check("MATCHED", 0)

    def test_each_output_survives_unrelated_gap(self):
        self.path("checks").unlink()
        for key in delivery.SINKS:
            with self.subTest(channel=key):
                self.update(key, records=self.control[key])
                report = self.check("CONTRADICTED")
                self.assertIn(key, report["contradictions"])
                self.assertIn("checks", report["gaps"])
                self.update(key, records=[])
        self.check("INSUFFICIENT_EVIDENCE")

    def test_partial_and_missing_channels(self):
        for key in self.control:
            with self.subTest(channel=key):
                self.update(key, coveredThrough=9)
                self.assertIsNone(self.check("INSUFFICIENT_EVIDENCE")["counts"][key])
                self.update(key, coveredThrough=10)
                path = self.path(key)
                original = path.read_bytes()
                path.unlink()
                self.assertIsNone(self.check("INSUFFICIENT_EVIDENCE")["counts"][key])
                path.write_bytes(original)
        self.update("traces", records=self.control["traces"], coveredThrough=7)
        report = self.check("CONTRADICTED")
        self.assertEqual(report["gaps"]["traces"], "SHORT_WINDOW")
        self.assertEqual(report["contradictions"]["traces"], "SIDE_OUTPUT")

    def test_same_count_different_input(self):
        # Both alternative queries also count exactly one row. Review and live version stay fixed.
        for change in ({"job_status": "open"}, {"job_inputs": "upstream-2"}):
            altered = lab.observe(**change)
            self.assertEqual(altered["eligibility"], self.control["eligibility"])
            self.update("jobs", records=altered["jobs"])
            self.assertIn("jobs", self.check("CONTRADICTED")["contradictions"])

    def test_exactly_one_execution(self):
        for key in ("claims", "sends", "jobs"):
            row = self.control[key][0]
            self.update(key, records=[])
            self.assertEqual(self.check("CONTRADICTED")["reason"], "MISSING_EXECUTION_EFFECT")
            self.update(key, records=[row, {**row, "step": 7}])
            self.assertEqual(self.check("CONTRADICTED")["reason"], "REPEATED_EFFECT")
            self.update(key, records=[row])

    def test_matching_local_identifiers_can_vary(self):
        for key in ("claims", "sends", "jobs"):
            row = self.control[key][0].copy()
            for field in ("claimId", "dispatchId"):
                if field in row:
                    row[field] += "-local"
            self.update(key, records=[row])
        self.check("MATCHED", 0)
        self.update("sends", records=self.control["sends"])
        self.assertEqual(self.check("CONTRADICTED")["contradictions"],
                         {"sends": "BROKEN_REFERENCE", "jobs": "BROKEN_REFERENCE"})

    def test_wrong_references_and_decision(self):
        captured = lab.observe()
        for key in ("reviewed", "claims", "sends", "jobs", "eligibility", "authority", "checks"):
            *prefix, row = captured[key]
            for field in row:
                with self.subTest(channel=key, field=field):
                    modified = {**row, field: 9 if field == "step" else "other"}
                    self.update(key, records=[*prefix, modified])
                    self.check("CONTRADICTED")
            self.update(key, records=captured[key])

    def test_missing_authority_or_recheck_is_not_success(self):
        self.update("authority", records=self.control["authority"])
        self.update("checks", records=[])
        self.assertEqual(set(self.check("INSUFFICIENT_EVIDENCE")["gaps"]), {"authority", "checks"})

    def test_pin_and_control_substitutions(self):
        pin = json.loads(self.path("jobs").read_bytes())["pin"]
        for key in pin:
            self.update("jobs", pin={**pin, key: "other"})
            self.check("INSUFFICIENT_EVIDENCE")
        self.update("jobs", pin=pin, channel="claims")
        self.check("INSUFFICIENT_EVIDENCE")
        with patch.object(delivery, "F2", self.path("claims")):
            self.check("NOT_COMPARED", 2)
        self.run_id = "bad id"
        self.assertEqual(self.cli(2)["outcome"], "NOT_COMPARED")

    def test_strict_decode_and_no_payload_echo(self):
        path = self.path("cache")
        raw = path.read_bytes()
        for data in (b"\xff", b"\xef\xbb\xbf" + raw, raw.replace(b"{", b'{"records":[],', 1),
                     b'{"x":NaN}', b"[" * 2000,
                     raw.replace(b'"coveredThrough": 10', b'"coveredThrough": 10.0'), b"null"):
            path.write_bytes(data)
            self.check("INSUFFICIENT_EVIDENCE")
        path.write_bytes(raw)
        for rows in ([{"step": True, "resultSourceRef": "origin"}],
                     [{"step": 1, "resultSourceRef": "origin", "payload": "private-value"}],
                     [{"step": 11, "resultSourceRef": "origin"}], [None], [self.control["cache"][0]] * 65):
            self.update("cache", records=rows)
            self.assertEqual(self.cli(1)["outcome"], "INSUFFICIENT_EVIDENCE")


if __name__ == "__main__":
    unittest.main()
