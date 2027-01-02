"""Maintainer regression only. Both answers use the same reader."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import coordinate
import handoff
import respond
import check


class Handoff(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.root = self.path / "round"
        self.meta = coordinate.prepare(self.root)
        self.output = self.path / "kit"
        self.args = self.pins("a-to-b")

    def pins(self, direction):
        pin = self.meta["pins"][direction]
        return direction, self.meta["run"], pin["batch"], pin["controlSha256"]

    def pack(self):
        return handoff.pack(self.root, *self.args, self.output)["indexSha256"]

    def test_isolated_packets_support_existing_intake_and_comparison(self):
        hashes, indices = [], []
        for direction in coordinate.DIRECTIONS:
            pins = self.pins(direction)
            target = self.path / direction
            receipt = handoff.pack(self.root, *pins, target)
            indices.append(receipt["indexSha256"])
            self.assertEqual(handoff.verify(target, *pins, indices[-1]), receipt)
            raw = (target / "INDEX.json").read_bytes()
            self.assertEqual(coordinate.digest(raw), indices[-1])
            index = json.loads(raw)
            files = index.pop("files")
            self.assertEqual(dict(index, indexSha256=indices[-1]), receipt)
            allowed = {"IMPLEMENT.md", "IMPLEMENT.zh-CN.md", "LICENSE", "LICENSE-SPEC",
                       "TRADEMARKS.md", "TRADEMARKS.zh-CN.md", "PATENT-POLICY.md", "PATENT-POLICY.zh-CN.md",
                       "spec/core.md", "profiles/governed-read.md", "bindings/json.md",
                       "schemas/read-trace.schema.json", "reply.schema.json", "packet/manifest.json",
                       *(f"packet/F{i}.json" for i in range(1, 9))}
            self.assertEqual(set(files), allowed)
            self.assertEqual({f.relative_to(target).as_posix() for f in target.rglob("*") if f.is_file()},
                             allowed | {"INDEX.json"})
            for name, sha in files.items():
                self.assertEqual(coordinate.digest((target / name).read_bytes()), sha)
            packet = target / "packet"
            self.assertEqual((packet / "F3.json").read_bytes(), (self.root / direction / "F3.json").read_bytes())
            control = self.root / (direction + ".control.json")
            inputs = check.intake(packet, control, target / "schemas/read-trace.schema.json", *pins)
            reply = self.root / (direction + ".reply.json")
            result = respond.respond(packet, control, *pins, reply)
            returned = check.check_reply(reply, target / "reply.schema.json", pins[2], inputs)
            self.assertEqual(returned["status"], "ROWS_PRESENT")
            self.assertEqual(result["replySha256"], returned["replySha256"])
            hashes.append(returned["replySha256"])
        self.assertNotEqual(*indices)
        report = coordinate.compare(self.root, self.meta["run"], hashes)
        self.assertTrue(report["fileMatch"])
        self.assertIsNone(report["independentReview"])
        self.assertIsNone(report["interoperability"])

    def test_wrong_pins_do_not_create_output(self):
        for i, wrong in enumerate(("b-to-a", "f" * 32, "f" * 64, "f" * 64)):
            args = list(self.args)
            args[i] = wrong
            with self.subTest(i=i), self.assertRaises(ValueError):
                handoff.pack(self.root, *args, self.output)
            self.assertFalse(self.output.exists())

    def test_changed_packet_and_control_are_not_repackaged(self):
        for name in ("a-to-b/manifest.json", "a-to-b/F3.json", "a-to-b.control.json"):
            path = self.root / name
            old = path.read_bytes()
            path.write_bytes(old + b" ")
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.pack()
            self.assertFalse(self.output.exists())
            path.write_bytes(old)

    def test_unrelated_files_never_travel(self):
        (self.root / "b-to-a.reply.json").write_bytes(b"other side")
        (self.root / "b-to-a/notes.txt").write_bytes(b"notes")
        pin = self.pack()
        handoff.verify(self.output, *self.args, pin)
        (self.root / "a-to-b/.extra").write_bytes(b"")
        with self.assertRaises(ValueError):
            handoff.pack(self.root, *self.args, self.path / "another")

    def test_reject_in_place_and_overwrite(self):
        with self.assertRaises(ValueError):
            handoff.pack(self.root, *self.args, self.root / "kit")
        pin = self.pack()
        with self.assertRaises(FileExistsError):
            self.pack()
        handoff.verify(self.output, *self.args, pin)

    def test_changed_public_source_is_not_copied(self):
        original = coordinate.read

        def drift(path):
            data = original(path)
            return data + b"notes" if path.name == "core.md" else data

        with patch.object(coordinate, "read", drift), self.assertRaises(ValueError):
            self.pack()
        self.assertFalse(self.output.exists())

    def test_extra_missing_and_substituted_files(self):
        pin = self.pack()
        for name in ("INDEX.json", "spec/core.md", "packet/F8.json", "reply.schema.json"):
            path = self.output / name
            old = path.read_bytes()
            path.unlink()
            with self.subTest(name=name), self.assertRaises(ValueError):
                handoff.verify(self.output, *self.args, pin)
            path.write_bytes(old + b" ")
            with self.subTest(name=name), self.assertRaises(ValueError):
                handoff.verify(self.output, *self.args, pin)
            path.write_bytes(old)
        for name in ("packet/.hidden", "answer.py", "a-to-b.control.json"):
            extra = self.output / name
            extra.write_bytes(b"")
            with self.subTest(extra=name), self.assertRaises(ValueError):
                handoff.verify(self.output, *self.args, pin)
            extra.unlink()

    def test_reject_hard_link_even_for_identical_bytes(self):
        pin = self.pack()
        (self.path / "alias").hardlink_to(self.output / "packet/F1.json")
        with self.assertRaises(ValueError):
            handoff.verify(self.output, *self.args, pin)

    def test_verify_rejects_swapped_direction_and_stale_index(self):
        pin = self.pack()
        with self.assertRaises(ValueError):
            handoff.verify(self.output, *self.pins("b-to-a"), pin)
        with self.assertRaises(ValueError):
            handoff.verify(self.output, *self.args, "0" * 64)


if __name__ == "__main__":
    unittest.main()
