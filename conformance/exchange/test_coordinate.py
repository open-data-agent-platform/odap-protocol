"""Maintainer regression tests. Not part of the receiver handoff."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coordinate as exercise
sys.path.insert(0, str(exercise.HERE.parent / "python"))
import trace_review


def local_reply(root, direction):
    # This uses the repository reader. It is not an independent implementation.
    packet = root / direction
    manifest = json.loads((packet / "manifest.json").read_bytes())
    control = json.loads((root / (direction + ".control.json")).read_bytes())
    schema = trace_review.validator((exercise.ROOT / "schemas/read-trace.schema.json").read_bytes())
    rows, accepted = [], {}
    for entry in manifest["inputs"]:
        key = entry["id"]
        raw = (packet / (key + ".json")).read_bytes()
        prior = accepted[entry["prior"]] if entry["prior"] else None
        result = trace_review.review(raw, control["scopes"][key], schema, prior)
        if result["status"] == "LINKED":
            accepted[key] = raw
        rows.append(dict(entry, result=result))
    return dict(batch=control["batch"], rows=rows, ambiguity=None)


class FileExchange(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "exercise"
        self.start = exercise.prepare(self.root)
        self.run = self.start["run"]
        self.bodies = [local_reply(self.root, d) for d in exercise.DIRECTIONS]

    def save(self):
        pins = []
        for name, body in zip(exercise.DIRECTIONS, self.bodies):
            if body is None:
                pins.append("-")
                continue
            raw = body if isinstance(body, bytes) else exercise.encode(body)
            (self.root / (name + ".reply.json")).write_bytes(raw)
            pins.append(exercise.digest(raw))
        return pins

    def compare(self):
        return exercise.compare(self.root, self.run, self.save())

    def test_local_files_only(self):
        self.assertNotEqual(self.bodies[0]["batch"], self.bodies[1]["batch"])
        result = self.compare()
        self.assertTrue(result["fileMatch"])
        self.assertIsNone(result["independentReview"])
        self.assertIsNone(result["interoperability"])
        with self.assertRaises(FileExistsError):
            exercise.prepare(self.root)

    def test_same_wrong_answer_on_both_sides(self):
        for body in self.bodies:
            body["rows"][1]["result"]["delivery"] = "VERIFIED"
        result = self.compare()
        self.assertFalse(result["fileMatch"])
        self.assertEqual(result["disagreements"], [])
        for side in result["sides"].values():
            self.assertEqual(side["differences"][0]["field"], "delivery")

    def test_one_wrong_answer(self):
        self.bodies[1]["rows"][2]["result"]["status"] = "UNSUPPORTED"
        result = self.compare()
        self.assertFalse(result["fileMatch"])
        self.assertEqual(result["disagreements"], [dict(case="F3", field="status")])

    def test_missing_reply_and_unattempted_case(self):
        self.bodies[0]["rows"].pop(4)
        self.bodies[1] = None
        result = self.compare()
        self.assertFalse(result["fileMatch"])
        self.assertEqual(result["sides"]["a-to-b"]["missing"], ["F5"])
        self.assertIsNone(result["sides"]["b-to-a"])

    def test_pending_ambiguity(self):
        self.bodies[0]["ambiguity"] = dict(id="F7", clause="CP-08", sha256="1" * 64)
        self.assertFalse(self.compare()["fileMatch"])

    def test_wrong_round_direction_or_digest(self):
        pins = self.save()
        for run, hashes in [("f" * 32 if self.run != "f" * 32 else "a" * 32, pins),
                            (self.run, pins[::-1]), (self.run, ["-", pins[1]])]:
            with self.assertRaises(ValueError):
                exercise.compare(self.root, run, hashes)
        self.bodies.reverse()
        with self.assertRaises(ValueError):
            self.compare()

    def test_prior_is_required(self):
        rows = self.bodies[0]["rows"]
        rows[0]["result"]["status"] = "ACCESS_DENIED"
        with self.assertRaises(ValueError):
            self.compare()
        rows.pop(0)
        with self.assertRaises(ValueError):
            self.compare()

    def test_invalid_reply(self):
        good = self.bodies[0]
        for bad in [dict(good, rows=good["rows"][:1] * 2),
                    exercise.encode(good).replace(b'{', b'{"rows":[],', 1),
                    dict(good, ambiguity=dict(id="F1", clause="CP-01\n", sha256="1" * 64)),
                    dict(good, rows=[dict(good["rows"][0], sha256="0" * 64)]),
                    dict(good, extra=True), b"x" * 1048577]:
            self.bodies[0] = bad
            with self.assertRaises(ValueError):
                self.compare()

    def test_changed_control_or_packet(self):
        for name in ("a-to-b.control.json", "b-to-a/F3.json", "a-to-b/manifest.json"):
            path = self.root / name
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                self.compare()
            path.write_bytes(raw)


if __name__ == "__main__":
    unittest.main()
