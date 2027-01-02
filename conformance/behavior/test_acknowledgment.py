"""R6 synthetic controls. No real provider or receiver is contacted."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acknowledgment import SIDE, review
from exercise_acknowledgment import capture
from exercise_delivery import observe


class AcknowledgmentTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.start("confirmed")

    def start(self, route):
        self.route = route
        self.folder = self.root / route
        self.run = capture(route, self.folder)

    def path(self, name):
        return self.folder / (name + ".json")

    def read(self, name):
        return json.loads(self.path(name).read_bytes())

    def put(self, name, doc):
        self.path(name).write_bytes(json.dumps(doc).encode("utf-8"))

    def repin(self, trace):
        self.put("trace", trace)
        digest = sha256(self.path("trace").read_bytes()).hexdigest()
        for path in self.folder.glob("*.json"):
            if path.stem != "trace":
                doc = self.read(path.stem)
                doc["pin"]["traceSha256"] = digest
                self.put(path.stem, doc)

    def expect(self, outcome, reason):
        result, code = review(self.run, self.route, self.folder)
        expected = {"MATCHED": 0, "NOT_COMPARED": 2}.get(outcome, 1)
        self.assertEqual((result["outcome"], result["reason"], code), (outcome, reason, expected), result)
        self.assertIsNone(result["independentReview"])
        if outcome != "MATCHED":
            self.assertIsNone(result["acknowledged"])
        return result

    def test_only_acknowledged_transfer_matches_r6(self):
        report = self.expect("MATCHED", "ACKNOWLEDGED")
        self.assertIs(report["acknowledged"], True)
        self.assertEqual(report["case"], "R6")
        self.assertEqual(len(report["counts"]), 15)
        for key, count in report["counts"].items():
            self.assertEqual(count, 0 if key in SIDE else 1)
        with self.assertRaises(FileExistsError):
            capture("confirmed", self.folder)
        self.expect("MATCHED", "ACKNOWLEDGED")

    def test_identical_unconfirmed_history_different_arrivals(self):
        for route, received in (("lost-ack", 1), ("lost-transfer", 0)):
            self.start(route)
            result = self.expect("MATCHED", "UNCONFIRMED")
            self.assertEqual(result["case"], "R6-control")
            self.assertIs(result["acknowledged"], False)
            self.assertEqual(result["counts"]["receiver"], received)
            self.assertEqual(result["counts"]["acknowledgments"], 0)
            self.assertEqual(result["counts"]["direct"], 1)
        self.assertEqual((self.root / "lost-ack" / "trace.json").read_bytes(),
                         (self.root / "lost-transfer" / "trace.json").read_bytes())
        self.route = "lost-ack"
        self.expect("CONTRADICTED", "MISSING_EFFECT")

    def test_confirmation_needs_every_transfer_observer(self):
        for name in ("direct", "receiver", "acknowledgments"):
            window = self.read(name)
            self.put(name, dict(window, records=[]))
            self.expect("CONTRADICTED", "MISSING_EFFECT")
            self.path(name).unlink()
            result = self.expect("INSUFFICIENT_EVIDENCE", "UNREADABLE_WINDOW")
            self.assertIsNone(result["counts"][name])
            self.put(name, window)

    def test_reissued_ack_cannot_cover_a_missing_reservation(self):
        trace = self.read("trace")
        trace["reports"][3]["receipt"]["deliveryRef"] = "other"
        self.repin(trace)
        self.expect("CONTRADICTED", "WRONG_REFERENCE")

    def test_receipt_must_match_origin_even_when_repinned(self):
        trace = self.read("trace")
        for key in ("backendRef", "resultSourceRef", "deliveryRef", "observationRef", "issuerId"):
            doc = json.loads(json.dumps(trace))
            doc["reports"][4]["receipt"][key] = "other"
            self.repin(doc)
            self.expect("CONTRADICTED", "WRONG_REFERENCE")

    def test_truncated_or_unresolved_history_is_not_confirmation(self):
        trace = self.read("trace")
        trace["reports"][4]["receipt"]["gaps"] = ["receiver-unknown"]
        self.repin(trace)
        self.expect("INSUFFICIENT_EVIDENCE", "UNRESOLVED_GAP")
        trace["reports"].pop()
        self.repin(trace)
        self.expect("INSUFFICIENT_EVIDENCE", "MISSING_REPORT")

    def test_boundary_crossed_twice_even_with_same_identifiers(self):
        self.path("eligibility").unlink()
        for name in ("claims", "sends", "jobs", "direct", "receiver", "acknowledgments"):
            window = self.read(name)
            row = window["records"][0]
            self.put(name, dict(window, records=[row, dict(row, step=10)]))
            self.expect("CONTRADICTED", "REPEATED_EFFECT")
            self.put(name, window)

    def test_all_side_channels_and_short_observations(self):
        self.path("authority").unlink()
        for key in SIDE:
            doc = self.read(key)
            self.put(key, dict(doc, coveredThrough=8, records=[dict(step=7, resultSourceRef="other")]))
            result = self.expect("CONTRADICTED", "SIDE_OUTPUT")
            self.assertIsNone(result["counts"][key])
            self.put(key, doc)

    def test_claim_dispatch_and_transfer_correlations(self):
        for channel, key in (("sends", "claimId"), ("jobs", "dispatchId"),
                             ("direct", "recipientId"), ("receiver", "resultSourceRef"),
                             ("acknowledgments", "deliveryRef"), ("acknowledgments", "observationRef"),
                             ("jobs", "inputsRevision"), ("eligibility", "status"), ("checks", "purpose")):
            original = self.read(channel)
            doc = self.read(channel)
            doc["records"][0][key] = "other"
            self.put(channel, doc)
            reason = "BROKEN_REFERENCE" if key in ("claimId", "dispatchId") else "OBSERVATION_CONFLICT"
            self.expect("CONTRADICTED", reason)
            self.put(channel, original)

    def test_revocation_or_drift_does_not_send(self):
        for options in (dict(revoke=True), dict(revoke=False, job_inputs="upstream-2")):
            rows = observe(route="confirmed", **options)
            self.assertEqual(len(rows["jobs"]), 1)
            self.assertFalse(any(rows[k] for k in ("direct", "receiver", "acknowledgments", *SIDE)))
        authority = self.read("authority")
        authority["records"].append(dict(authority["records"][0], step=5, action="revoke"))
        self.put("authority", authority)
        self.expect("CONTRADICTED", "REPEATED_EFFECT")

    def test_controls_and_exact_trace_bytes(self):
        run = self.run
        self.run = "different"
        self.expect("INSUFFICIENT_EVIDENCE", "UNBOUND_WINDOW")
        self.run = run
        self.path("trace").write_bytes(self.path("trace").read_bytes() + b" ")
        self.expect("INSUFFICIENT_EVIDENCE", "UNBOUND_WINDOW")
        self.route = "other"
        self.expect("NOT_COMPARED", "INVALID_CONTROL")

    def test_expiry_or_actor_change_cannot_authorize_transfer(self):
        trace = self.read("trace")
        trace["contract"]["expiresAt"] = "2026-12-01T09:04:00Z"
        self.repin(trace)
        self.expect("CONTRADICTED", "CHANGED_OPERATION")
        trace["request"]["scope"]["recipientId"] = "other"
        self.put("trace", trace)
        self.assertEqual(self.expect("NOT_COMPARED", "ACCESS_DENIED")["counts"], {})

    def test_malformed_input_does_not_echo_content(self):
        doc = self.read("receiver")
        doc["records"][0]["unexpected"] = "synthetic-private"
        self.put("receiver", doc)
        report = self.expect("INSUFFICIENT_EVIDENCE", "INVALID_OBSERVATION")
        self.assertNotIn("synthetic-private", json.dumps(report))
        self.path("trace").write_bytes(b'{"tenantId":1,"tenantId":1}')
        self.expect("NOT_COMPARED", "INVALID_MESSAGE")


if __name__ == "__main__":
    unittest.main()
