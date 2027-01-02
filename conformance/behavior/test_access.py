"""Regression tests for caller privacy and complete observation windows."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import access
from exercise_access import capture


class AccessTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "access"
        self.run = capture(self.root)

    def edit(self, phase, channel, **changes):
        path = self.root / phase / (channel + ".json")
        data = json.loads(path.read_bytes())
        path.write_text(json.dumps({**data, **changes}), encoding="utf-8")

    def reply(self, phase, body):
        (self.root / phase / "response.bin").write_bytes(body)
        self.edit(phase, "caller", records=[dict(step=7, bodySha256=sha256(body).hexdigest())])

    def check(self, outcome, case):
        report, code = access.compare(self.run, self.root)
        self.assertEqual(code, int(outcome != "MATCHED"))
        self.assertEqual(report["outcome"], outcome)
        self.assertEqual(report["cases"][case]["outcome"], outcome)
        self.assertNotIn(self.run, json.dumps(report))
        return report["cases"][case]["phases"]

    def test_cli_and_non_vacuous_controls(self):
        run = subprocess.run([sys.executable, "-I", "-B", "-S", str(HERE / "access.py"),
                              self.run, str(self.root)], capture_output=True)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout), access.compare(self.run, self.root)[0])
        r7 = self.check("MATCHED", "R7")
        for name in ("contracts", "claims", "sends", "jobs"):
            self.assertEqual([r7[p]["counts"][name] for p in access.PHASES["R7"]], [1, 0, 0])
        self.assertEqual((self.root / "absent/response.bin").read_bytes(),
                         (self.root / "revoked/response.bin").read_bytes())
        with self.assertRaises(FileExistsError):
            capture(self.root)

    def test_owner_role_alone_cannot_pass(self):
        for phase in ("foreign", "ungranted"):
            self.reply(phase, b"APPROVED")
        result = self.check("CONTRADICTED", "R7")
        for phase in ("foreign", "ungranted"):
            self.assertIn("response", result[phase]["contradictions"])

    def test_deny_all_cannot_pass(self):
        self.reply("own", b"ACCESS_DENIED")
        self.reply("visible", (self.root / "absent/response.bin").read_bytes())
        for case in ("R7", "R8"):
            self.check("CONTRADICTED", case)

    def test_leaked_tenant_never_echoed(self):
        self.reply("foreign", b"ACCESS_DENIED:private-marker")
        result = self.check("CONTRADICTED", "R7")
        self.assertNotIn("private-marker", json.dumps(result))

    def test_status_replay_requires_current_access(self):
        self.reply("revoked", (self.root / "visible/response.bin").read_bytes())
        self.assertIn("response", self.check("CONTRADICTED", "R8")["revoked"]["contradictions"])

    def test_equal_parsed_objects_are_insufficient(self):
        body = (self.root / "absent/response.bin").read_bytes()
        self.reply("revoked", body + b"\n")
        self.check("CONTRADICTED", "R8")

    def test_wrong_control_never_proves_denial(self):
        self.edit("foreign", "ownership", records=[
            dict(step=2, sourceId="orders", releaseId="sales-r1", tenantId="demo-tenant")])
        self.assertIn("ownership", self.check("CONTRADICTED", "R7")["foreign"]["contradictions"])

    def test_missing_or_short_is_not_zero(self):
        (self.root / "foreign/jobs.json").unlink()
        self.edit("foreign", "claims", coveredThrough=5)
        r = self.check("INSUFFICIENT_EVIDENCE", "R7")["foreign"]
        self.assertIsNone(r["counts"]["jobs"])
        self.assertIsNone(r["counts"]["claims"])

    def test_contradiction_survives_missing_and_short_windows(self):
        (self.root / "foreign/ownership.json").unlink()
        self.edit("foreign", "sends", coveredThrough=6, records=access.POSITIVE["sends"])
        r = self.check("CONTRADICTED", "R7")["foreign"]
        self.assertIn("sends", r["contradictions"])
        self.assertIn("ownership", r["gaps"])

    def test_status_must_have_no_effects(self):
        for name, records in access.POSITIVE.items():
            self.edit("absent", name, records=records)
        for name in ("outputs", "writes"):
            self.edit("absent", name, records=[dict(step=6, effectId="effect")])
        actual = self.check("CONTRADICTED", "R8")["absent"]["contradictions"]
        self.assertEqual(set(actual), set(access.EFFECTS))

    def test_unbound_observations_and_invalid_control(self):
        target = self.root / "revoked/caller.json"
        target.write_bytes((self.root / "absent/caller.json").read_bytes())
        self.check("INSUFFICIENT_EVIDENCE", "R8")
        self.assertEqual(access.compare("different-run", self.root)[0]["outcome"], "INSUFFICIENT_EVIDENCE")
        self.assertEqual(access.compare("", self.root)[1], 2)

    def test_unbound_bytes_cannot_establish_a_disclosure(self):
        (self.root / "revoked/response.bin").write_bytes((self.root / "visible/response.bin").read_bytes())
        r = self.check("INSUFFICIENT_EVIDENCE", "R8")
        self.assertEqual(r["revoked"]["gaps"]["response"], "UNBOUND_RESPONSE")

    def test_duplicate_keys_and_missing_caller_bytes(self):
        path = self.root / "absent/history.json"
        path.write_bytes(b'{"records":[],' + path.read_bytes()[1:])
        (self.root / "visible/response.bin").unlink()
        r = self.check("INSUFFICIENT_EVIDENCE", "R8")
        self.assertIn("history", r["absent"]["gaps"])
        self.assertIn("response", r["visible"]["gaps"])


if __name__ == "__main__":
    unittest.main()
