"""Offline R4 series: compare decisions, claim-time deployment and the actual job."""

import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "python")]
from revocation import IDENTIFIER, read_local, read_window
import trace_review

VERSION = "r4-review:0.1-draft.1"
F2 = ROOT / "examples" / "revoked-before-delivery.json"
DIGEST = "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"
CASES = {
    "unchanged": "REVIEWED_JOB_ONLY", "early": "REAPPROVAL_REQUIRED",
    "late": "MEANING_CHANGED", "upstream": "MEANING_CHANGED",
    "rollback": "RETIRED", "hold": "UNAVAILABLE", "unavailable": "UNAVAILABLE",
    "fresh": "REVIEWED_JOB_ONLY",
}
MEANING = {"sourceId", "sourceRevision", "target", "definitionRef", "unit", "grain",
           "zone", "start", "end", "status", "dependenciesRef", "inputsRevision"}
FIELDS = {
    "reviewed": MEANING | {"id", "issuerId", "reviewRef"},
    "probes": {"sourceId", "probeId", "outcome"},
    "actual": MEANING | {"probeId"},
    "eligibility": {"requestId", "contractId", "authorityRef", "releaseId", "state", "observationRef"},
    "claims": {"requestId", "contractId", "claimId", "observationRef"},
    "sends": {"requestId", "claimId", "dispatchId", "observationRef"},
    "jobs": MEANING | {"dispatchId", "backendRef", "resultSourceRef", "observationRef"},
}


def check_probes(case, meaning, rows, gaps, conflicts):
    steps = [2] if case in ("early", "hold") else [2, 3]
    unavailable = {"hold": 2, "unavailable": 3}.get(case)
    probes, actual = rows.get("probes", []), rows.get("actual", [])
    if ([p["step"] for p in probes] != steps or len({p["probeId"] for p in probes}) != len(steps)
            or any(p["sourceId"] != meaning["sourceId"] for p in probes)):
        gaps.setdefault("probes", "UNBOUND_PROBE")
        return
    if [a["step"] for a in actual] != [s for s in steps if s != unavailable]:
        gaps.setdefault("actual", "UNBOUND_DEPLOYMENT")
        return
    for probe in probes:
        step = probe["step"]
        if probe["outcome"] != ("unavailable" if step == unavailable else "observed"):
            gaps.setdefault("probes", "UNCONFIRMED_CONDITION")
            continue
        if step == unavailable:
            continue
        observed = next(a for a in actual if a["step"] == step)
        if observed["probeId"] != probe["probeId"]:
            gaps.setdefault("actual", "UNBOUND_DEPLOYMENT")
            continue
        expected = dict(meaning)
        if case == "early" or (case == "late" and step == 3):
            expected["status"] = "settled"
        if case == "upstream" and step == 3:
            expected["inputsRevision"] = "upstream-2"
        if any(observed[k] != expected[k] for k in MEANING):
            conflicts["actual"] = "WRONG_DEPLOYMENT"


def check_effects(case, meaning, rows, receipts, gaps, conflicts):
    execute = CASES[case] == "REVIEWED_JOB_ONLY"
    prefix = "fresh" if case == "fresh" else "after"
    required = {
        "claims": {"step": 4, "requestId": prefix + "-request", "contractId": prefix + "-contract"},
        "sends": {"step": 5, "requestId": prefix + "-request"},
        "jobs": {"step": 6, **meaning},
    }
    effects = {}
    for index, (key, expected) in enumerate(required.items()):
        observed = rows.get(key, [])
        if observed and not execute:
            conflicts[key] = "BLOCKED_EFFECT"
        elif len(observed) > 1:
            conflicts[key] = "REPEATED_EFFECT"
        elif not observed:
            if execute and key not in gaps:
                conflicts[key] = "MISSING_EFFECT"
        else:
            row = effects[key] = observed[0]
            if len(receipts) == 3:
                expected["observationRef"] = receipts[index]["observationRef"]
                if key == "jobs":
                    for ref in ("backendRef", "resultSourceRef"):
                        expected[ref] = receipts[index][ref]
            if any(row[k] != v for k, v in expected.items()):
                conflicts[key] = "WRONG_EXECUTION"
    for left, right, field in (("claims", "sends", "claimId"), ("sends", "jobs", "dispatchId")):
        if left in effects and right in effects and effects[left][field] != effects[right][field]:
            conflicts.setdefault(right, "BROKEN_REFERENCE")


def check_trace(case, base, trace, release, rows, gaps, conflicts):
    prefix = "fresh" if case == "fresh" else "after"
    contract_id = prefix + "-contract"
    grant = prefix + "-grant"
    action = dict(base["request"]["action"], releaseId=release["id"], status=release["status"])
    if trace["release"] != release or trace["request"]["action"] != action:
        conflicts["reviewed"] = "REVIEW_CONFLICT"
    decision = {"early": "review", "hold": "hold"}.get(case, "allow")
    reason = "APPROVED" if decision == "allow" else CASES[case]
    if trace["decision"] != dict(base["decision"], decision=decision, reason=reason,
                                 contractId=contract_id if decision == "allow" else None,
                                 messageId=prefix + "-decision", inReplyTo=prefix + "-message"):
        conflicts["decision"] = "WRONG_DECISION"
    if trace["queries"]:
        conflicts["trace"] = "UNEXPECTED_LOOKUP"
    if decision != "allow":
        if trace["contract"] or trace["reports"] or rows.get("eligibility"):
            conflicts["eligibility"] = "EFFECT_WITHOUT_APPROVAL"
        return

    if trace["contract"] != dict(base["contract"], id=contract_id, authorityRef=grant,
                                 decisionId=prefix + "-decision", action=action):
        conflicts["contract"] = "WRONG_CONTRACT"
    receipts = [r["receipt"] for r in trace["reports"]]
    expected = [("CLAIM_BLOCKED", CASES[case])]
    if CASES[case] == "REVIEWED_JOB_ONLY":
        expected = [("CLAIMED", "CURRENT_GRANT"), ("DISPATCH_UNCONFIRMED", "SEND_RESERVED"),
                    ("RESULT_OBSERVED", "JOB_SUCCEEDED")]
    if ([(r["event"], r["reason"]) for r in receipts] != expected
            or any(len({r[k] for r in receipts}) != len(receipts) for k in ("observationRef", "id", "reportId"))):
        conflicts["trace"] = "WRONG_HISTORY"
    for i, receipt in enumerate(receipts[:len(expected)]):
        if (receipt["deliveryRef"] is not None or receipt["issuerId"] != "reporter-a"
                or receipt["recordedAt"] != base["reports"][i]["receipt"]["recordedAt"]
                or any((receipt[k] is not None) != (i == 2) for k in ("backendRef", "resultSourceRef"))):
            conflicts["trace"] = "WRONG_REFERENCE"
        if receipt["gaps"] != (["provider-outcome"] if i == 1 else []):
            gaps["trace"] = "UNRESOLVED_GAP"

    checks = rows.get("eligibility", [])
    identity = {"step": 3, "requestId": trace["requestId"], "contractId": contract_id,
                "authorityRef": grant, "releaseId": release["id"]}
    if len(checks) != 1 or any(checks[0][k] != v for k, v in identity.items()):
        gaps.setdefault("eligibility", "UNBOUND_ELIGIBILITY")
    elif (checks[0]["state"] != ("retired" if case == "rollback" else "active")
          or (receipts and checks[0]["observationRef"] != receipts[0]["observationRef"])):
        conflicts["eligibility"] = "WRONG_CHECK"


def compare(directory, series, case, base, schema):
    result = {"counts": {}, "gaps": {}, "contradictions": {}}
    gaps, conflicts = result["gaps"], result["contradictions"]
    prefix = "fresh" if case == "fresh" else "after"
    scope = {"tenantId": base["tenantId"], "requestId": prefix + "-request",
             "intentId": base["intentId"], "actors": base["request"]["scope"]}
    try:
        if directory.is_symlink():
            raise ValueError
        raw = read_local(directory / "trace.json")
    except (OSError, ValueError):
        return dict(result, outcome="INSUFFICIENT_EVIDENCE", reason="MISSING_TRACE")
    status = trace_review.review(raw, scope, schema)["status"]
    if status != "LINKED":
        return dict(result, outcome="NOT_COMPARED", reason=status)
    trace = trace_review.decode(raw)
    pin = {"runId": series + "." + case, "tenantId": scope["tenantId"], "requestId": scope["requestId"],
           "intentId": scope["intentId"], "traceSha256": hashlib.sha256(raw).hexdigest(), "endAt": 7}
    rows = {}
    for channel, fields in FIELDS.items():
        records, problem = read_window(directory / (channel + ".json"), channel, pin, fields, 7)
        result["counts"][channel] = None if problem else len(records)
        if problem:
            gaps[channel] = problem
        if records is not None:
            rows[channel] = records

    release = dict(base["release"])
    if case == "fresh":
        release.update(id="sales-r2", definitionRef="definition-2", reviewRef="review-2", status="settled")
    approved = {k: v for k, v in release.items() if k != "kind"}
    approved.update(step=1, inputsRevision="upstream-1")
    if not rows.get("reviewed"):
        gaps.setdefault("reviewed", "MISSING_REVIEW")
    elif rows["reviewed"] != [approved]:
        conflicts["reviewed"] = "REVIEW_CONFLICT"
    meaning = {k: approved[k] for k in MEANING}
    check_effects(case, meaning, rows, [r["receipt"] for r in trace["reports"]], gaps, conflicts)
    check_probes(case, meaning, rows, gaps, conflicts)
    check_trace(case, base, trace, release, rows, gaps, conflicts)
    if conflicts:
        return dict(result, outcome="CONTRADICTED", reason=next(iter(conflicts.values())))
    if gaps:
        return dict(result, outcome="INSUFFICIENT_EVIDENCE", reason=next(iter(gaps.values())))
    return dict(result, outcome="MATCHED", reason=CASES[case])


def review(series, root):
    report = {"version": VERSION, "case": "R4", "scope": "SUPPLIED_OBSERVATIONS_ONLY",
              "independentReview": None, "cases": {}}
    try:
        if not IDENTIFIER.fullmatch(series) or len(series) > 110 or root.is_symlink() or not root.is_dir():
            raise ValueError
        raw = read_local(F2)
        if hashlib.sha256(raw).hexdigest() != DIGEST:
            raise ValueError
        schema = trace_review.validator(read_local(ROOT / "schemas" / "read-trace.schema.json"))
    except (OSError, ValueError):
        return dict(report, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2
    except ImportError:
        return dict(report, outcome="NOT_COMPARED", reason="MISSING_DEPENDENCY"), 2
    base = json.loads(raw)
    for case in CASES:
        report["cases"][case] = compare(root / case, series, case, base, schema)
    outcomes = {r["outcome"] for r in report["cases"].values()}
    if "NOT_COMPARED" in outcomes:
        return dict(report, outcome="NOT_COMPARED"), 2
    for outcome in ("CONTRADICTED", "INSUFFICIENT_EVIDENCE"):
        if outcome in outcomes:
            return dict(report, outcome=outcome), 1
    return dict(report, outcome="MATCHED"), 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps({"version": VERSION, "outcome": "NOT_COMPARED", "reason": "USAGE"}))
        sys.exit(2)
    report, status = review(sys.argv[1], Path(sys.argv[2]))
    print(json.dumps(report, sort_keys=True))
    sys.exit(status)
