"""Regression tests for the optional first-party reply tool."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coordinate
import respond


class ReplyTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "round"
        start = coordinate.prepare(self.root)
        self.run, self.pins = start["run"], start["pins"]

    def args(self, direction="a-to-b"):
        pins = self.pins[direction]
        return [self.root / direction, self.root / (direction + ".control.json"), direction, self.run,
                pins["batch"], pins["controlSha256"], self.root / (direction + ".reply.json")]

    def test_complete(self):
        hashes = []
        for direction in coordinate.DIRECTIONS:
            args = self.args(direction)
            result = respond.respond(*args)
            self.assertEqual(result["count"], 8)
            hashes.append(result["replySha256"])
            rows = json.loads(args[-1].read_bytes())["rows"]
            self.assertEqual(rows[4]["result"]["status"], "REFERENCE_CONFLICT")
            self.assertEqual(rows[7]["result"]["status"], "DUPLICATE")
        report = coordinate.compare(self.root, self.run, hashes)
        self.assertTrue(report["fileMatch"])
        self.assertIsNone(report["independentReview"])
        self.assertIsNone(report["interoperability"])

    def test_unaccepted_prior(self):
        args = self.args()
        control = json.loads(args[1].read_bytes())
        for case in ("F1", "F8"):
            control["scopes"][case]["tenantId"] = "other-tenant"
        data = coordinate.encode(control)
        args[1].write_bytes(data)
        args[5] = coordinate.digest(data)
        self.assertEqual(respond.respond(*args)["status"], "INCOMPLETE")
        rows = json.loads(args[-1].read_bytes())["rows"]
        self.assertEqual(rows[0]["result"]["status"], "ACCESS_DENIED")
        self.assertEqual([row["id"] for row in rows], list(respond.check.CASES[:-1]))

    def test_pins_direction_and_late_file(self):
        for field, invalid in [(2, "b-to-a"), (3, "1" * 32), (4, "1" * 64), (5, "2" * 64)]:
            args = self.args()
            args[field] = invalid
            with self.assertRaises(ValueError):
                respond.respond(*args)
            self.assertFalse(args[-1].exists())
        args = self.args()
        (args[0] / "F8.json").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            respond.respond(*args)
        self.assertFalse(args[-1].exists())

    def test_no_overwrite_or_packet_write(self):
        args = self.args()
        args[-1].write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            respond.respond(*args)
        self.assertEqual(args[-1].read_bytes(), b"keep")
        args[-1] = args[0] / "reply.json"
        with self.assertRaises(ValueError):
            respond.respond(*args)
        self.assertFalse(args[-1].exists())


if __name__ == "__main__":
    unittest.main()
