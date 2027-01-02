"""Offline application-level checks. No server, credentials or production traffic."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exercise
import inspect_status as model


class StatusTest(unittest.TestCase):
    def setUp(self):
        self.query, self.view = exercise.setup()
        self.row = self.view.records[0]
        self.hidden = exercise.access.expected("R8", "absent")[1]
        self.visible = exercise.access.expected("R8", "visible")[1]

    def call(self, raw, expected, view=None, **kwargs):
        def snapshot():
            if expected != 200:
                self.fail("invalid requests must not touch the inspection index")
            return self.view if view is None else view

        code, headers, body = model.inspect_status(raw, snapshot, **kwargs)
        self.assertEqual(code, expected)
        self.assertEqual(headers, (("Content-Type", "application/json"), ("Cache-Control", "no-store")))
        response = model.OP["responses"][str(code)]
        schema = response["content"][model.MEDIA]["schema"]
        model.Draft202012Validator(schema).validate(json.loads(body))
        return body

    def test_contract_and_examples(self):
        spec = model.SPEC
        self.assertEqual(spec["openapi"], "3.1.0")
        self.assertEqual(list(spec["paths"]), ["/odap/status"])
        self.assertEqual(list(spec["paths"]["/odap/status"]), ["post"])
        self.assertEqual(model.OP["security"], [{"clientCertificate": []}])
        self.assertEqual(spec["components"]["securitySchemes"]["clientCertificate"]["type"], "mutualTLS")
        request = model.OP["requestBody"]["content"][model.MEDIA]
        self.assertEqual(request["examples"]["delivery"]["value"], self.query)
        responses = model.OP["responses"]
        self.assertEqual(set(responses), {"200", "400", "413", "415", "422"})
        for response in responses.values():
            self.assertEqual(response["headers"]["Cache-Control"],
                             {"required": True, "schema": {"const": "no-store"}})
        for entry in [request, *(r["content"][model.MEDIA] for r in responses.values())]:
            model.Draft202012Validator.check_schema(entry["schema"])
            validator = model.Draft202012Validator(entry["schema"])
            for example in entry["examples"].values():
                validator.validate(example["value"])

    def test_replay_must_check_current_rights(self):
        self.assertTrue(exercise.compare(model.inspect_status)["matched"])
        for frozen in (self.visible, self.hidden):
            def bad(raw, current):
                current()
                return 200, (("Content-Type", "application/json"), ("Cache-Control", "no-store")), frozen

            self.assertFalse(exercise.compare(bad)["matched"])

    def test_same_body_but_disclosing_header_fails(self):
        def bad(raw, current):
            status, headers, body = model.inspect_status(raw, current)
            return status, headers + (("X-History", "exists"),), body

        self.assertFalse(exercise.compare(bad)["matched"])

    def test_inaccessible_missing_and_ambiguous_are_identical(self):
        raw = model.encode(self.query)
        for view in (replace(self.view, permitted=False), replace(self.view, records=()),
                     replace(self.view, records=(self.row, self.row)),
                     replace(self.view, actors=("owner",)),
                     replace(self.view, lookup_ref="other"),
                     replace(self.view, records=(replace(self.row, resource_tenant="other"),)),
                     replace(self.view, records=(replace(self.row, actors=("other",)),))):
            self.assertEqual(self.call(raw, 200, view), self.hidden)
        self.assertEqual(model.inspect_status(raw, lambda: None)[2], self.hidden)
        for field in ("tenantId", "requestId", "intentId", "inReplyTo", "lookupRef"):
            self.assertEqual(self.call(model.encode(dict(self.query, **{field: "other"})), 200), self.hidden)

    def test_lost_claim_requires_unique_authorized_request(self):
        query = dict(self.query, intentId=None, lostClaimAck=True, stage="claim")
        raw = model.encode(query)
        self.assertEqual(self.call(raw, 200), self.visible)
        other = replace(self.row, intent="other")
        self.assertEqual(self.call(raw, 200, replace(self.view, records=(self.row, other))), self.hidden)
        foreign = replace(other, tenant="other", resource_tenant="other")
        self.assertEqual(self.call(raw, 200, replace(self.view, records=(foreign, self.row))), self.visible)
        for change in ({"lostClaimAck": False}, {"stage": "delivery"}):
            self.call(model.encode(dict(query, **change)), 400)

    def test_id_conflict_and_fresh_tip(self):
        remembered = replace(self.view, prior={self.query["messageId"]: self.query})
        self.assertEqual(self.call(model.encode(dict(self.query, stage="dispatch")), 200, remembered), self.hidden)
        self.assertEqual(self.call(model.encode(dict(self.query, messageId="after-decision")), 200), self.hidden)
        changed = replace(remembered, records=(replace(self.row, latest="new-tip"),))
        answer = self.call(json.dumps(self.query, sort_keys=True).encode(), 200, changed)
        self.assertEqual(json.loads(answer)["originalMessageId"], "new-tip")

    def test_known_request_without_reports_returns_only_decision(self):
        before = replace(self.view, records=(replace(self.row, latest="after-decision"),))
        answer = self.call(model.encode(self.query), 200, before)
        self.assertEqual(json.loads(answer), {"outcome": "STATUS_ONLY", "originalMessageId": "after-decision"})

    def test_no_downgrade_or_prefilled_answer(self):
        for field in model.VERSIONS:
            self.call(model.encode(dict(self.query, **{field: "other"})), 422)
            self.call(model.encode({k: v for k, v in self.query.items() if k != field}), 400)
        self.call(model.encode(dict(self.query, requiredExtensions=["extra"])), 422)
        for change in ({"outcome": "STATUS_ONLY"}, {"originalMessageId": None}, {"requestId": "x\n"},
                       {"tenantId": "x" * 129}, {"lostClaimAck": 1}, {"requiredExtensions": None}):
            self.call(model.encode(dict(self.query, **change)), 400)

    def test_wire_errors_do_not_resolve(self):
        raw = model.encode(self.query)
        self.call(raw.ljust(4096), 200)
        self.call(raw.ljust(4097), 413)
        self.call(raw, 415, coded=True)
        self.call(raw, 415, media="text/plain")
        for data in (b"\xef\xbb\xbf" + raw, b"\xff", raw + b"{}", b"NaN", b'"\\ud800"',
                     b'{"\\u0074enantId":"other",' + raw[1:]):
            self.call(data, 400)


if __name__ == "__main__":
    unittest.main()
