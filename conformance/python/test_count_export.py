"""Comparator controls only. Not native verification or external evidence."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_export as probe


def capture():
    # Only the fields needed to exercise layout and selected links are meaningful.
    src = dict(tenantId="T1", sourceRevision="active-source-v1")
    metric = dict(target="card_month", metricId="monthly_active_cards")
    ref = dict(semanticReleaseId="active-release-v1", tenantId="T1")
    at = "2026-11-01T00:00:00Z"
    return dict(
        profile=probe.COUNT_PROFILE, tenantId="T1", requestId="monthly-count", intentId="monthly-claim",
        monetaryCost="unpriced", observation=None, failure=None, cancellation=None,
        action=dict(**metric, profile="odap.metric-read.v1", parameters=dict(month="2026-11-01", flag=True)),
        definition=dict(**src, **metric, profile="odap.postgresql-metric.v1",
                        measure=dict(aggregate="COUNT_ROWS"), filters={}, table={}),
        release=dict(**src, id=ref["semanticReleaseId"], state="released", schemaVersion="0.1",
                     definitionDigest="unused", owner="no-echo-marker"),
        source=dict(id=src["sourceRevision"], target=metric["target"], ownerId="no-echo-marker",
                    connectionDigest="unused", relation={}, roleName="unused"),
        claim=dict(principalId="google:active-reader", claimedAt=at, statementDigest="unused", budgetId="active"),
        contract=dict(**ref, id="one", target=metric["target"], state="authorized", sourceRevision=src["sourceRevision"],
                      principalId="google:active-reader", agentId="active-agent", reservationId="one",
                      authority=dict(mode="human", reference="monthly-count"), expiresAt="unused",
                      policyRevision="unused", actionDigest="unused", actionType="data.read", schemaVersion="0.1"),
        receipts=[dict(**ref, contractId="one", intentId="monthly-claim", id="pg-pending-monthly-claim",
                       outcome="pending", reason="postgresql_claimed_observation_required",
                       recordedAt=at, schemaVersion="0.1")])


class CountTests(unittest.TestCase):
    def invoke(self, raw, pin=None, mode=True):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "count.json"
            path.write_bytes(raw)
            args = ["--monthly-count"] if mode else []
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = probe.main(args + [str(path), pin or sha256(raw).hexdigest()])
            self.assertEqual(path.read_bytes(), raw)
            self.assertNotIn("no-echo-marker", buf.getvalue())
            return rc, json.loads(buf.getvalue())

    def test_shared_names_are_not_compatible_objects(self):
        rc, result = self.invoke(json.dumps(capture()).encode())
        self.assertEqual(rc, 1)
        self.assertEqual(result["nativeParse"], "INVALID_MESSAGE")
        self.assertEqual(result["shapeConflicts"], ["contract", "release"])
        self.assertEqual(len(result["missingRequiredRootKeys"]), 8)
        self.assertEqual(result["missingScopeKeys"], ["audienceId", "callerId", "delegationRef", "recipientId"])
        self.assertIn("scope", result["missingObjectKeys"]["contract"])
        self.assertIn("reviewRef", result["missingObjectKeys"]["release"])
        self.assertEqual(set(result["caseGaps"]), {"F1", "F2", "F5"})
        self.assertEqual(set(result["unmappedRootKeys"]), set(capture()))
        self.assertFalse(result["mappingApplied"])
        self.assertEqual(result["nativeVerification"], "REQUIRED_SEPARATELY")
        for key in ("execution", "delivery", "origin"):
            self.assertEqual(result[key], probe.reader.UNKNOWN)

    def test_wrong_pin_mode_duplicate_or_other_input(self):
        raw = json.dumps(capture()).encode()
        self.assertEqual(self.invoke(raw, "0" * 64)[0], 2)
        self.assertEqual(self.invoke(raw, mode=False)[0], 2)
        self.assertEqual(self.invoke(b'{"tenantId":"T1",' + raw[1:])[0], 2)
        self.assertEqual(self.invoke(probe.controls.sample("delivery"))[0], 2)

    def test_rejects_out_of_scope_even_with_fresh_checksum(self):
        for path, value in [
            (["profile"], "other"), (["intentId"], "other"), (["observation"], {}),
            (["contract", "recipientId"], "no-echo-marker"), (["contract", "agentId"], "other"),
            (["release", "tenantId"], "T2"), (["definition", "measure", "aggregate"], "SUM"),
            (["action", "parameters", "flag"], 1), (["action", "parameters", "month"], "2026-12-01"),
            (["claim", "principalId"], "other"), (["receipts"], [None]),
            (["receipts", 0, "outcome"], "succeeded"), (["receipts", 0, "contractId"], "other"),
            (["receipts", 0, "semanticReleaseId"], "other"), (["receipts", 0, "recordedAt"], "other"),
        ]:
            with self.subTest(path=path):
                doc = item = capture()
                for part in path[:-1]:
                    item = item[part]
                item[path[-1]] = value
                self.assertEqual(self.invoke(json.dumps(doc).encode())[0], 2)


if __name__ == "__main__":
    unittest.main()
