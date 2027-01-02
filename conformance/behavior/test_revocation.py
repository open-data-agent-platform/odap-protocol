"""Regression checks for the controlled before-claim case, not certification."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import exercise
import revocation


class RevocationTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "capture"
        self.run_id = exercise.capture(self.directory)

    def channel(self, key):
        return self.directory / (key + ".json")

    def edit(self, key, **updates):
        path = self.channel(key)
        window = json.loads(path.read_bytes())
        path.write_bytes(json.dumps({**window, **updates}).encode())

    def review(self, outcome, code=1):
        report, status = revocation.compare(self.run_id, self.directory)
        self.assertEqual((status, report["outcome"]), (code, outcome))
        self.assertIsNone(report["independentReview"])
        return report

    def cli(self, code):
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", str(HERE / "revocation.py"),
                               self.run_id, str(self.directory)], capture_output=True)
        self.assertEqual(proc.returncode, code)
        self.assertFalse(proc.stderr)
        self.assertNotIn(self.run_id.encode(), proc.stdout)
        return json.loads(proc.stdout)

    def test_cli_and_separate_control(self):
        self.assertEqual(self.cli(0), self.review("MATCHED", 0))
        self.assertEqual(self.cli(0)["counts"], dict(authority=2, checks=1, claims=0, sends=0, jobs=0))
        control = exercise.observe(revoke=False)
        self.assertEqual([len(control[k]) for k in ("claims", "sends", "jobs")], [1, 1, 1])
        with self.assertRaises(FileExistsError):
            exercise.capture(self.directory)
        self.review("MATCHED", 0)

    def test_effects_survive_missing_other_channels(self):
        control = exercise.observe(revoke=False)
        for k in ("sends", "jobs", "claims"):
            self.edit(k, records=control[k])
        self.assertEqual(self.review("CONTRADICTED")["contradictions"],
                         ["UNEXPECTED_SEND", "UNEXPECTED_JOB", "CLAIM_BALANCE"])
        self.channel("sends").unlink()
        self.assertEqual(self.cli(1)["reason"], "UNEXPECTED_JOB")
        self.channel("jobs").unlink()
        self.assertEqual(self.review("CONTRADICTED")["reason"], "CLAIM_BALANCE")

    def test_incomplete_windows(self):
        for key in revocation.FIELDS:
            with self.subTest(channel=key):
                self.edit(key, coveredThrough=180)
                report = self.review("INSUFFICIENT_EVIDENCE")
                self.assertIsNone(report["counts"][key])
                self.edit(key, coveredThrough=181)
        self.edit("jobs", records=exercise.observe(revoke=False)["jobs"], coveredThrough=123)
        self.assertEqual(self.review("CONTRADICTED")["gaps"]["jobs"], "SHORT_WINDOW")

    def test_missing_is_not_zero(self):
        self.channel("jobs").unlink()
        self.assertIsNone(self.review("INSUFFICIENT_EVIDENCE")["counts"]["jobs"])
        self.edit("checks", records=[])
        self.edit("authority", records=[])
        self.assertEqual(len(self.review("INSUFFICIENT_EVIDENCE")["gaps"]), 3)

    def test_control_and_bytes(self):
        self.assertEqual(revocation.compare("other", self.directory)[0]["outcome"], "INSUFFICIENT_EVIDENCE")
        with patch.object(revocation, "F1", self.channel("checks")):
            self.review("NOT_COMPARED", 2)
        self.run_id = "invalid run"
        self.assertEqual(self.cli(2)["outcome"], "NOT_COMPARED")

    def test_no_substitution(self):
        wrong = json.loads(self.channel("sends").read_bytes())
        pin = wrong["pin"]
        for key in pin:
            with self.subTest(field=key):
                self.edit("sends", pin={**pin, key: "changed"})
                self.review("INSUFFICIENT_EVIDENCE")
        self.edit("sends", pin=pin, channel="jobs")
        self.review("INSUFFICIENT_EVIDENCE")

    def test_wrong_recheck_or_grant(self):
        rows = exercise.observe()
        original = rows["checks"][0]
        for key in original:
            with self.subTest(field=key):
                self.edit("checks", records=[{**original, key: 122 if key == "step" else "other"}])
                self.assertEqual(self.review("CONTRADICTED")["reason"], "WRONG_RECHECK")
        self.edit("checks", records=[original, {**original, "step": 122}])
        self.review("CONTRADICTED")
        self.edit("checks", records=[original])
        rows["authority"][1]["principalId"] = "other"
        self.edit("authority", records=rows["authority"])
        self.assertEqual(self.review("CONTRADICTED")["reason"], "WRONG_AUTHORITY_CHANGE")

    def test_bad_inputs_do_not_leak(self):
        path = self.channel("claims")
        raw = path.read_bytes()
        for data in (b"\xff", b"\xef\xbb\xbf" + raw, raw.replace(b"{", b'{"records":[],', 1),
                     b'{"a":NaN}', b"[" * 3000, b" " * (revocation.LIMIT + 1), b"null"):
            path.write_bytes(data)
            self.assertEqual(self.cli(1)["outcome"], "INSUFFICIENT_EVIDENCE")
        self.edit("checks", records=[{**exercise.observe()["checks"][0], "private": "never-echo"}])
        self.assertNotIn("never-echo", json.dumps(self.cli(1)))

    def test_strict_row_shape_and_order(self):
        first, second = exercise.observe()["authority"]
        for rows in ([{**first, "step": True}, second], [{**first, "step": 1.0}, second],
                     [second, first], [first, first], [first, {**second, "step": 182}],
                     [first] * 65, [None], [{}], None):
            self.edit("authority", records=rows)
            self.assertIn("authority", self.review("INSUFFICIENT_EVIDENCE")["gaps"])


if __name__ == "__main__":
    unittest.main()
