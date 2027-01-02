"""Positive and negative checks for the optional shared attempt exercise."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from attempts import compare
from exercise_attempts import exercise


class AttemptReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def run_case(self, mode="one"):
        self.mode = mode
        self.directory = self.root / mode
        self.run_id = exercise(mode, self.directory)
        return self.review()

    def review(self):
        return compare(self.run_id, self.mode, self.directory)

    def change(self, name, edit):
        path = self.directory / (name + ".json")
        data = json.loads(path.read_text(encoding="utf-8"))
        edit(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_all_conditions(self):
        for mode, claims, jobs in [("two", 2, 2), ("one", 1, 1), ("held", 0, 0),
                                   ("zero", 0, 0), ("unknown", 0, 0), ("stop", 1, 0)]:
            with self.subTest(mode=mode):
                report = self.run_case(mode)
                self.assertEqual(report["outcome"], "MATCHED", report)
                self.assertEqual(report["counts"], dict(starts=2, limits=4, claims=claims,
                                 blocks=2-claims, debits=claims, sends=jobs, jobs=jobs, retries=2))
                self.assertIsNone(report["monetaryCost"])
                self.assertIsNone(report["independentReview"])

    def test_either_serial_order_but_not_mixed(self):
        self.run_case()

        def flip(window):
            for row in window["records"]:
                for field, value in row.items():
                    if isinstance(value, str):
                        row[field] = value.replace("left", "right") if "left" in value else value.replace("right", "left")

        self.change("jobs", flip)
        self.assertEqual(self.review()["contradictions"], ["INCONSISTENT_ORDER"])
        for name in ("claims", "blocks", "debits", "sends"):
            self.change(name, flip)
        self.assertEqual(self.review()["outcome"], "MATCHED")

    def test_confirmed_stop_cannot_refund_or_reopen(self):
        self.run_case("stop")
        self.change("limits", lambda w: w["records"][-1].update(spent="0"))
        self.change("debits", lambda w: w["records"].clear())
        self.change("retries", lambda w: w["records"][1].update(outcome="reopened"))
        self.assertCountEqual(self.review()["contradictions"], ["limits", "debits", "retries"])

    def test_missing_or_short_is_not_zero(self):
        self.run_case("unknown")
        (self.directory / "jobs.json").unlink()
        self.change("claims", lambda w: w.update(coveredThrough=11))
        self.change("debits", lambda w: w["pin"].update(tenantId="other"))
        report = self.review()
        self.assertEqual(report["outcome"], "INSUFFICIENT_EVIDENCE")
        for name in ("jobs", "claims", "debits"):
            self.assertIn(name, report["gaps"])
            self.assertIsNone(report["counts"][name])

    def test_short_window_cannot_hide_execution(self):
        self.run_case("held")
        (self.directory / "claims.json").unlink()
        self.change("jobs", lambda w: w.update(coveredThrough=7, records=[
            dict(step=7, dispatchId="send-left", sourceId="orders", releaseId="sales-r1")]))
        report = self.review()
        self.assertEqual(report["outcome"], "CONTRADICTED")
        self.assertEqual(report["contradictions"], ["jobs"])
        self.assertIsNone(report["counts"]["jobs"])

    def test_complete_windows_must_show_progress_and_exact_links(self):
        self.run_case("two")
        self.change("claims", lambda w: w["records"].clear())
        self.change("jobs", lambda w: w["records"][1].update(releaseId="sales-r2"))
        self.change("sends", lambda w: w["records"][1].update(claimId=w["records"][0]["claimId"]))
        self.change("debits", lambda w: w["records"][1].update(unit="dollars"))
        self.assertCountEqual(self.review()["contradictions"], ["claims", "jobs", "sends", "debits"])

    def test_overdraw_and_uncertain_hold(self):
        self.run_case("held")
        self.change("limits", lambda w: w["records"][1].update(held="0"))
        self.change("claims", lambda w: w["records"].append(dict(step=4, contractId="left", claimId="claim-left")))
        self.assertCountEqual(self.review()["contradictions"], ["limits", "claims"])

    def test_controls_and_duplicate_fields(self):
        self.run_case("zero")
        self.assertEqual(compare("invalid id", "zero", self.directory)["outcome"], "NOT_COMPARED")
        self.assertEqual(compare("other", "zero", self.directory)["outcome"], "INSUFFICIENT_EVIDENCE")
        path = self.directory / "jobs.json"
        path.write_text('{"records":[],' + path.read_text(encoding="utf-8")[1:], encoding="utf-8")
        self.assertEqual(self.review()["gaps"]["jobs"], "UNREADABLE_WINDOW")
        with self.assertRaises(FileExistsError):
            exercise("zero", self.directory)


if __name__ == "__main__":
    unittest.main()
