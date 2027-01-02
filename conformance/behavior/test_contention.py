"""R3 regression tests. Only class setup starts workers and creates disposable databases."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contention
import exercise_contention as lab


class ContentionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.ids = {mode: lab.capture(mode, cls.root / mode) for mode in contention.RESULT}

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        for mode in self.ids:
            shutil.copytree(self.root / mode, self.base / mode)

    def path(self, key, mode="healthy"):
        return self.base / mode / (key + ".json")

    def edit(self, key, change, mode="healthy"):
        path = self.path(key, mode)
        window = json.loads((self.root / mode / path.name).read_bytes())
        change(window["records"])
        path.write_bytes(json.dumps(window).encode())

    def check(self, outcome, mode="healthy", code=1):
        report, status = contention.compare(self.ids[mode], mode, self.base / mode)
        self.assertEqual((status, report["outcome"]), (code, outcome), report)
        self.assertIsNone(report["independentReview"])
        return report

    def cli(self, mode, code):
        p = subprocess.run([sys.executable, "-I", "-B", "-S", str(HERE / "contention.py"),
                            self.ids["healthy"], mode, str(self.base / "healthy")], capture_output=True)
        self.assertEqual(p.returncode, code)
        self.assertFalse(p.stderr)
        self.assertNotIn(self.ids["healthy"].encode(), p.stdout)
        self.assertNotIn(b"private-value", p.stdout)
        return json.loads(p.stdout)

    def test_race_and_restart(self):
        for mode, totals in (("healthy", (1, 1, 1)), ("revoked", (0, 0, 0)), ("after-claim", (1, 0, 0))):
            report = self.check("MATCHED", mode, 0)
            self.assertEqual(tuple(report["counts"][k] for k in ("claims", "sends", "jobs")), totals)
            self.assertEqual(report["reason"], contention.RESULT[mode])
            self.assertEqual(report["counts"]["starts"], 3)
            self.assertEqual(report["counts"]["finishes"], 3)
        self.assertEqual(self.cli("healthy", 0)["reason"], "ONE_WINNER")
        with self.assertRaises(FileExistsError):
            lab.capture("healthy", self.base / "healthy")

    def test_zero_winners_never_pass_healthy(self):
        for key in ("claims", "sends", "jobs"):
            self.edit(key, list.clear)
        self.edit("finishes", lambda rows: [r.update(result="blocked") for r in rows])
        self.assertEqual(self.check("CONTRADICTED")["reason"], "NO_WINNER")

    def test_duplicate_observed_despite_other_gap(self):
        self.path("finishes").unlink()
        for key in ("claims", "sends", "jobs"):
            self.edit(key, lambda rows: rows.append({**rows[0], "step": 4}))
            report = self.check("CONTRADICTED")
            self.assertEqual(report["contradictions"][key], "EXCESS_" + key.upper())
            self.assertIn("finishes", report["gaps"])

    def test_no_reuse_after_restart(self):
        for mode in self.ids:
            self.edit("finishes", lambda rows: rows[2].update(result="sent"), mode)
            self.assertEqual(self.check("CONTRADICTED", mode)["reason"], "REOPENED_ATTEMPT")
        for mode in ("revoked", "after-claim"):
            self.edit("sends", lambda rows: rows.append(
                {"step": 7, "lane": "retry", "claimId": "late", "dispatchId": "late"}), mode)
            self.assertEqual(self.check("CONTRADICTED", mode)["reason"], "EXCESS_SENDS")

    def test_same_counts_broken_links(self):
        for key, field in (("claims", "lane"), ("claims", "contractId"), ("sends", "claimId"),
                           ("sends", "lane"), ("jobs", "sourceId"), ("jobs", "releaseId"),
                           ("jobs", "dispatchId")):
            with self.subTest(channel=key, field=field):
                self.edit(key, lambda rows: rows[0].update({field: "other"}))
                self.check("CONTRADICTED")
                shutil.copyfile(self.root / "healthy" / (key + ".json"), self.path(key))

    def test_overlap_and_authority_must_be_observed(self):
        for key, change in (
            ("starts", lambda rows: rows[1].update(lane=rows[0]["lane"])),
            ("starts", lambda rows: rows[0].update(authorityRef="other")),
            ("starts", lambda rows: rows[1].update(eligibility="spent")),
            ("barrier", lambda rows: rows[0].update(state="revoked")),
            ("finishes", lambda rows: rows[2].update(lane=rows[0]["lane"])),
        ):
            self.edit(key, change)
            self.assertIn(key, self.check("INSUFFICIENT_EVIDENCE")["gaps"])
            shutil.copyfile(self.root / "healthy" / (key + ".json"), self.path(key))

    def test_partial_and_missing_windows(self):
        for key in contention.FIELDS:
            path = self.path(key)
            raw = path.read_bytes()
            path.unlink()
            self.assertIsNone(self.check("INSUFFICIENT_EVIDENCE")["counts"][key])
            path.write_bytes(raw)
        self.path("claims").write_bytes(json.dumps(
            {**json.loads(self.path("claims").read_bytes()), "coveredThrough": 2, "records": []}).encode())
        self.assertIsNone(self.check("INSUFFICIENT_EVIDENCE")["counts"]["claims"])
        path = self.path("sends")
        window = json.loads(path.read_bytes())
        window["records"].append({**window["records"][0], "step": 4})
        path.write_bytes(json.dumps({**window, "coveredThrough": 4}).encode())
        self.assertEqual(self.check("CONTRADICTED")["reason"], "EXCESS_SENDS")

    def test_independent_controls(self):
        self.assertEqual(self.cli("invalid", 2)["outcome"], "NOT_COMPARED")
        with patch.object(contention, "F2", self.path("jobs")):
            self.check("NOT_COMPARED", code=2)
        path = self.path("jobs")
        original = json.loads(path.read_bytes())
        for key in original["pin"]:
            changed = {**original, "pin": {**original["pin"], key: "other"}}
            path.write_bytes(json.dumps(changed).encode())
            self.assertEqual(self.check("INSUFFICIENT_EVIDENCE")["gaps"]["jobs"], "UNBOUND_WINDOW")

    def test_strict_input_no_echo(self):
        path = self.path("sends")
        raw = path.read_bytes()
        for data in (b"\xff", b"\xef\xbb\xbf" + raw, raw.replace(b"{", b'{"records":[],', 1),
                     b"null", b'{"a":NaN}', raw.replace(b'"step": 3', b'"step": true')):
            path.write_bytes(data)
            self.check("INSUFFICIENT_EVIDENCE")
        self.edit("sends", lambda rows: rows[0].update(extra="private-value"))
        self.assertEqual(self.cli("healthy", 1)["outcome"], "INSUFFICIENT_EVIDENCE")


if __name__ == "__main__":
    unittest.main()
