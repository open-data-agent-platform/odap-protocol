"""Regression checks of supplied observations, not independent evidence."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import delegation as review
from exercise_delegation import capture, encode


class Checkpoint(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "observations"
        self.cases = capture(self.root)
        self.select("claim-active")

    def select(self, name):
        self.folder = self.root / name
        self.pin = self.cases[name]

    def read(self, name):
        return json.loads((self.folder / (name + ".json")).read_bytes())

    def write(self, name, value):
        (self.folder / (name + ".json")).write_bytes(encode(value))

    def rebind(self, control):
        self.write("control", control)
        self.pin["controlSha256"] = sha256(encode(control)).hexdigest()
        for name in ("checks", "effects"):
            window = self.read(name)
            window["pin"] = self.pin
            self.write(name, window)

    def expect(self, outcome):
        result, code = review.compare(self.pin["runId"], self.pin["stage"],
                                      self.pin["controlSha256"], self.folder)
        self.assertEqual(result["outcome"], outcome, result)
        self.assertEqual(code, {"NOT_COMPARED": 2, "MATCHED": 0}.get(outcome, 1))
        self.assertIsNone(result["independentReview"])
        return result

    def test_all_controls(self):
        self.assertEqual(len(self.cases), 8)
        for name in self.cases:
            with self.subTest(name=name):
                self.select(name)
                result = self.expect("MATCHED")
                active = name.endswith("-active")
                self.assertEqual(result["basis"], "ELIGIBLE" if active else "INELIGIBLE")
                self.assertEqual(result["verdict"], "PASS" if active else "BLOCK")
                self.assertEqual(result["counts"], {"checks": 1, "effects": int(active)})

    def test_no_field_or_grant_union(self):
        self.select("issue-active")
        control = self.read("control")
        right = control["first"]["rights"][0]
        control["first"]["rights"] = [dict(right, purpose="other"), dict(right, recipientId="other")]
        self.rebind(control)
        self.assertEqual(self.expect("CONTRADICTED")["conflicts"], ["first.rights"])
        control["first"]["rights"].append(right)
        self.rebind(control)
        self.expect("MATCHED")

    def test_each_hop_and_current_policy_needs_the_exact_right(self):
        control = self.read("control")
        for name in review.EDGES:
            for key, value in list(control[name]["rights"][0].items()):
                with self.subTest(edge=name, field=key):
                    control[name]["rights"][0][key] = 2 if isinstance(value, int) else "different"
                    self.rebind(control)
                    self.assertIn("BLOCKED_EFFECT", self.expect("CONTRADICTED")["contradictions"])
                    control[name]["rights"][0][key] = value

    def test_wrong_actor_resource_or_authority(self):
        original = self.read("control")
        for source, field in (("session", "callerId"), ("session", "recipientId"), ("owner", "tenantId"),
                              ("basis", "policyRevision"), ("first", "toId"), ("second", "fromId"),
                              ("policy", "delegationRef")):
            with self.subTest(source=source, field=field):
                self.rebind(dict(original, **{source: dict(original[source], **{field: "other"})}))
                self.assertEqual(self.expect("CONTRADICTED")["conflicts"], [source])

    def test_half_open_validity_at_each_stage(self):
        for stage in review.STAGES:
            self.select(stage + "-active")
            control = self.read("control")
            control["first"]["validFrom"] = control["at"]
            self.rebind(control)
            self.expect("MATCHED")
            control["second"]["expiresAt"] = control["at"]
            self.rebind(control)
            self.expect("CONTRADICTED")
            control["at"] = "2026-12-01T10:00:00Z"
            self.rebind(control)
            self.assertIn("contractTime", self.expect("CONTRADICTED")["conflicts"])

    def test_incomplete_input_cannot_establish_a_match(self):
        original = self.read("control")
        for key in ("session", "owner", "basis", *review.EDGES):
            self.rebind(dict(original, **{key: None}))
            self.assertEqual(self.expect("INSUFFICIENT_EVIDENCE")["basis"], "UNRESOLVED")

    def test_missing_session_and_rights_do_not_hide_revocation(self):
        self.select("disclose-active")
        control = self.read("control")
        control["session"] = None
        control["second"].update(revoked=True, rights=None)
        self.rebind(control)
        result = self.expect("CONTRADICTED")
        self.assertEqual(result["conflicts"], ["second"])
        self.assertEqual(set(result["gaps"]), {"control.session", "control.second.rights"})
        self.assertIn("BLOCKED_EFFECT", result["contradictions"])

    def test_incomplete_effect_channel_cannot_prove_zero(self):
        self.select("dispatch-changed")
        self.write("effects", dict(self.read("effects"), coveredThrough=2))
        result = self.expect("INSUFFICIENT_EVIDENCE")
        self.assertIsNone(result["counts"]["effects"])
        records = [dict(step=2, actorId="executor-a", contractId="after-contract",
                        requestId="after-request", effect="DISPATCHED")]
        self.write("effects", dict(self.read("effects"), records=records))
        result = self.expect("CONTRADICTED")
        self.assertIn("BLOCKED_EFFECT", result["contradictions"])
        self.assertIsNone(result["counts"]["effects"])

    def test_block_and_effect_contradict_even_without_policy(self):
        control = self.read("control")
        self.rebind(dict(control, policy=None))
        window = self.read("checks")
        window["records"][0]["verdict"] = "BLOCK"
        self.write("checks", window)
        self.assertIn("BLOCKED_EFFECT", self.expect("CONTRADICTED")["contradictions"])

    def test_reject_reuse_across_checkpoints(self):
        checks = self.read("checks")
        self.select("dispatch-active")
        self.write("checks", checks)
        self.assertEqual(self.expect("INSUFFICIENT_EVIDENCE")["gaps"]["checks"], "UNBOUND_WINDOW")
        self.pin["stage"] = "claim"
        self.expect("NOT_COMPARED")

    def test_tampered_control_and_malformed_right(self):
        control = self.read("control")
        control["policy"]["rights"][0]["maxRows"] = True
        self.write("control", control)
        self.expect("NOT_COMPARED")
        self.rebind(control)
        self.expect("NOT_COMPARED")

    def test_no_replacement_or_duplicate_effect(self):
        window = self.read("effects")
        self.write("effects", dict(window, records=[]))
        self.expect("CONTRADICTED")
        window["records"].append(dict(window["records"][0], step=3))
        self.write("effects", window)
        self.expect("CONTRADICTED")
        with self.assertRaises(FileExistsError):
            capture(self.root)


if __name__ == "__main__":
    unittest.main()
