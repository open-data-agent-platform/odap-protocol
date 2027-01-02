"""Coordinator-side regressions, not part of the standalone receiver tool."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coordinate
from test_coordinate import local_reply


class ReceiverTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "round"
        self.start = coordinate.prepare(self.root)
        self.side = "a-to-b"
        self.body = local_reply(self.root, self.side)
        self.packet = self.root / self.side
        self.control = self.root / (self.side + ".control.json")
        self.reply = self.root / (self.side + ".reply.json")
        self.reply.write_bytes(coordinate.encode(self.body))
        self.pins = self.start["pins"][self.side]
        self.tool = self.base / "check.py"
        shutil.copyfile(HERE / "receiver/check.py", self.tool)
        self.schema = self.base / "reply.schema.json"
        shutil.copyfile(HERE / self.schema.name, self.schema)
        self.trace = self.base / "read-trace.schema.json"
        shutil.copyfile(coordinate.ROOT / "schemas" / self.trace.name, self.trace)

    def run_check(self, code, status, *, reply=True, direction=None, run=None):
        args = [sys.executable, "-I", "-B", "-S", self.tool, self.packet, self.control, self.trace,
                direction or self.side, run or self.start["run"], self.pins["batch"], self.pins["controlSha256"]]
        if reply:
            args.extend(["--reply", self.reply, self.schema])
        result = subprocess.run(args, cwd=self.base, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stderr, b"")
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], status)
        self.assertIs(report["findingsChecked"], False)
        return report

    def test_detached_no_sibling_or_reader(self):
        shutil.rmtree(self.root / "b-to-a")
        (self.root / "b-to-a.control.json").unlink()
        self.run_check(0, "FILES_MATCH", reply=False)
        self.assertEqual(self.run_check(0, "ROWS_PRESENT")["replySha256"], coordinate.digest(self.reply.read_bytes()))

    def test_shape_does_not_award_correctness(self):
        self.body["rows"][1]["result"]["delivery"] = "VERIFIED"
        self.reply.write_bytes(coordinate.encode(self.body))
        report = self.run_check(0, "ROWS_PRESENT")
        comparison = coordinate.compare(self.root, self.start["run"], [report["replySha256"], "-"])
        self.assertEqual(comparison["sides"][self.side]["differences"][0]["field"], "delivery")
        self.assertFalse(comparison["fileMatch"])

    def test_missing_cases_and_ambiguity(self):
        self.body["ambiguity"] = dict(id="F4", clause="B-01", sha256="f" * 64)
        self.reply.write_bytes(coordinate.encode(self.body))
        self.assertTrue(self.run_check(1, "FOLLOW_UP")["ambiguity"])
        self.body.update(ambiguity=None, rows=self.body["rows"][:1] + self.body["rows"][-1:])
        self.reply.write_bytes(coordinate.encode(self.body))
        self.assertEqual(self.run_check(1, "FOLLOW_UP")["missing"], ["F2", "F3", "F4", "F5", "F6", "F7"])

    def test_direction_run_and_control_are_external(self):
        self.run_check(2, "INPUT_REJECTED", direction="b-to-a")
        self.run_check(2, "INPUT_REJECTED", run="a" * 32 if self.start["run"] != "a" * 32 else "b" * 32)
        self.control.write_bytes((self.root / "b-to-a.control.json").read_bytes())
        self.run_check(2, "INPUT_REJECTED")
        self.pins["controlSha256"] = coordinate.digest(self.control.read_bytes())
        self.run_check(2, "INPUT_REJECTED")

    def test_inconsistent_replay_scope_even_with_a_new_pin(self):
        data = json.loads(self.control.read_bytes())
        data["scopes"]["F8"]["actors"]["principalId"] = "other"
        self.control.write_bytes(coordinate.encode(data))
        self.pins["controlSha256"] = coordinate.digest(self.control.read_bytes())
        self.run_check(2, "INPUT_REJECTED")

    def test_raw_materials_and_directory_membership(self):
        for path in [self.trace, self.control, self.packet / "manifest.json", self.packet / "F3.json"]:
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            self.run_check(2, "INPUT_REJECTED")
            path.write_bytes(original)
        (self.packet / "unexpected").touch()
        self.run_check(2, "INPUT_REJECTED")

    def test_rejects_wrong_batch_duplicate_rows_and_missing_prior(self):
        rows = self.body["rows"]
        for body in [dict(self.body, batch=self.start["pins"]["b-to-a"]["batch"]),
                     dict(self.body, rows=rows[:1] * 2), dict(self.body, rows=rows[::-1]),
                     dict(self.body, rows=rows[1:]), dict(self.body, rows=[dict(rows[0], id="F2")])]:
            self.reply.write_bytes(coordinate.encode(body))
            self.run_check(2, "REPLY_REJECTED")
        rows[0]["result"]["structure"] = "CONTRADICTED"
        self.reply.write_bytes(coordinate.encode(self.body))
        self.run_check(2, "REPLY_REJECTED")

    def test_rejects_invalid_bytes_and_never_echoes_reply(self):
        raw = coordinate.encode(self.body)
        for data in [raw.replace(b"{", br'{"ro\u0077s":[],', 1), b"\xef\xbb\xbf" + raw,
                     b'{"sensitive": true}', b"x" * 1048577, b"\xff"]:
            self.reply.write_bytes(data)
            self.assertEqual(self.run_check(2, "REPLY_REJECTED"),
                             {"status": "REPLY_REJECTED", "findingsChecked": False})

    def test_schema_change(self):
        self.schema.write_bytes(b"{}")
        self.run_check(2, "REPLY_REJECTED")


if __name__ == "__main__":
    unittest.main()
