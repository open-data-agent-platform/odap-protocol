"""R5: compare a retry against the original dispatch, never execute either trace."""

from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "python")]
from revocation import IDENTIFIER, read_local, read_window
import trace_review

VERSION = "r5-review:0.1-draft.1"
F2 = ROOT / "examples" / "revoked-before-delivery.json"
DIGEST = "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"
LOST, RETRY, END = 3, 5, 9
FIELDS = {
    "claims": {"requestId", "contractId", "claimId"},
    "sends": {"requestId", "claimId", "dispatchId"},
    "jobs": {"dispatchId", "jobId"},
    "recovery": {"requestId", "originalRequestId", "dispatchId", "jobId"},
}


def identities(trace):
    messages = {m["messageId"] for m in (trace["request"], trace["decision"],
                                         *trace["reports"], *trace["queries"])}
    receipts = {r["receipt"]["id"] for r in trace["reports"]}
    # Even an absent predecessor cannot also belong to the other attempt.
    for report in trace["reports"]:
        if report["previousReportId"] is not None:
            messages.add(report["previousReportId"])
        if report["receipt"]["previousReceiptId"] is not None:
            receipts.add(report["receipt"]["previousReceiptId"])
    return messages, receipts


def compare_rows(rows, original, retry, dispatch, gaps, conflicts):
    effects = {}
    for key, reason in (("claims", "REPEATED_CLAIM"), ("sends", "REPEATED_SEND"),
                        ("jobs", "REPEATED_JOB")):
        records = rows.get(key, [])
        if len(records) > 1:
            conflicts[key] = reason
        if not records:
            gaps.setdefault(key, "MISSING_ORIGINAL")
        effects[key] = records[0] if records else None

    claim, send, job = (effects[key] for key in ("claims", "sends", "jobs"))
    first = original["requestId"]
    if ((claim and (claim["requestId"] != first or claim["contractId"] != original["contract"]["id"]))
            or (send and (send["requestId"] != first or send["dispatchId"] != dispatch))
            or (claim and send and claim["claimId"] != send["claimId"])
            or (job and job["dispatchId"] != dispatch)):
        conflicts["original"] = "ORIGINAL_MISMATCH"
    if ((claim and claim["step"] >= LOST) or (send and send["step"] >= LOST)
            or (claim and send and claim["step"] >= send["step"])
            or (send and job and send["step"] >= job["step"])
            or (claim and job and claim["step"] >= job["step"])):
        conflicts["order"] = "ORIGINAL_ORDER"

    lookups = rows.get("recovery", [])
    if not lookups:
        gaps.setdefault("recovery", "NO_RECONCILIATION")
    for row in lookups:
        if (row["step"] <= RETRY or row["requestId"] != retry["requestId"]
                or row["originalRequestId"] != first or row["dispatchId"] != dispatch
                or row["jobId"] != lookups[0]["jobId"]
                or (job and (row["jobId"] != job["jobId"] or row["step"] <= job["step"]))):
            conflicts["recovery"] = "WRONG_RECONCILIATION"

    events = [r["receipt"]["event"] for r in retry["reports"]]
    if {"CLAIMED", "CLAIM_FOUND"}.intersection(events):
        conflicts["retry"] = "RETRY_HISTORY_DISAGREES"
    elif events and events[-1] == "CLAIM_UNKNOWN":
        gaps["retry"] = "UNRESOLVED_RETRY"


def review(run_id, dispatch, directory):
    result = {"version": VERSION, "case": "R5", "scope": "SUPPLIED_OBSERVATIONS_ONLY",
              "independentReview": None, "counts": {}, "gaps": {}, "contradictions": {}}
    try:
        if (not IDENTIFIER.fullmatch(run_id) or not IDENTIFIER.fullmatch(dispatch)
                or directory.is_symlink() or not directory.is_dir()):
            raise ValueError
        base = read_local(F2)
        if sha256(base).hexdigest() != DIGEST:
            raise ValueError
        fixture = json.loads(base)
        schema = trace_review.validator(read_local(ROOT / "schemas" / "read-trace.schema.json"))
    except (OSError, ValueError):
        return dict(result, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2
    except ImportError:
        return dict(result, outcome="NOT_COMPARED", reason="MISSING_DEPENDENCY"), 2

    pin = {"runId": run_id, "lostDispatchId": dispatch, "lostAt": LOST, "retryAt": RETRY,
           "endAt": END, "tenantId": fixture["tenantId"], "intentId": fixture["intentId"]}
    traces, statuses = [], []
    for name, request in (("original", fixture["requestId"]), ("retry", "retry-request")):
        try:
            raw = read_local(directory / (name + ".json"))
        except (OSError, ValueError):
            return dict(result, outcome="INSUFFICIENT_EVIDENCE", reason="MISSING_TRACE"), 1
        scope = {"tenantId": fixture["tenantId"], "intentId": fixture["intentId"],
                 "requestId": request, "actors": fixture["request"]["scope"]}
        status = trace_review.review(raw, scope, schema)["status"]
        if status in {"INVALID_MESSAGE", "UNSUPPORTED", "ACCESS_DENIED"}:
            return dict(result, outcome="NOT_COMPARED", reason=status), 2
        statuses.append(status)
        traces.append(trace_review.decode(raw))
        pin[name + "Sha256"] = sha256(raw).hexdigest()

    original, retry = traces
    if ((original["contract"] and retry["contract"] and retry["contract"]["id"] == original["contract"]["id"])
            or any(a & b for a, b in zip(identities(original), identities(retry)))):
        return dict(result, outcome="NOT_COMPARED", reason="REFERENCE_CONFLICT"), 2
    for status in ("REFERENCE_CONFLICT", "HISTORY_GAP", "INVALID_TRANSITION"):
        if status in statuses:
            return dict(result, outcome="NOT_COMPARED", reason=status), 2
    if (statuses != ["LINKED", "LINKED"]
            or any(t["release"] != fixture["release"] or t["request"]["action"] != fixture["request"]["action"]
                   for t in traces)
            or [r["receipt"]["event"] for r in original["reports"]] != ["CLAIMED", "DISPATCH_UNCONFIRMED"]):
        return dict(result, outcome="NOT_COMPARED", reason="OUTSIDE_R5"), 2

    result["originalSha256"], result["retrySha256"] = pin["originalSha256"], pin["retrySha256"]
    rows, gaps, conflicts = {}, result["gaps"], result["contradictions"]
    for channel, fields in FIELDS.items():
        records, problem = read_window(directory / (channel + ".json"), channel, pin, fields, END)
        result["counts"][channel] = None if problem else len(records)
        if problem:
            gaps[channel] = problem
        if records is not None:
            rows[channel] = records
    compare_rows(rows, original, retry, dispatch, gaps, conflicts)
    if conflicts:
        return dict(result, outcome="CONTRADICTED", reason=next(iter(conflicts.values()))), 1
    if gaps:
        return dict(result, outcome="INSUFFICIENT_EVIDENCE", reason=next(iter(gaps.values()))), 1
    return dict(result, outcome="MATCHED", reason="ORIGINAL_JOB_ONLY"), 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(json.dumps({"version": VERSION, "outcome": "NOT_COMPARED", "reason": "USAGE"}))
        sys.exit(2)
    report, status = review(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
    print(json.dumps(report, sort_keys=True))
    sys.exit(status)
