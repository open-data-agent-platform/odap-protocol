"""Offline R6 reviewer: a transfer is not a receiver acknowledgment."""

from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "python")]
from delivery import DIGEST, END, F2, SIDE, SINKS, expectations
from revocation import IDENTIFIER, read_local, read_window
import trace_review

VERSION = "r6-review:0.1-draft.1"
ROUTES = ("confirmed", "lost-ack", "lost-transfer")
JOINS = {"claims": {"claimId"}, "sends": {"claimId", "dispatchId"}, "jobs": {"dispatchId"}}


def check_history(base, trace, confirmed, conflicts, gaps):
    # Hold the reviewed operation and successful execution constant across the controls.
    if any(trace[k] != base[k] for k in ("release", "request", "decision", "contract")):
        conflicts["operation"] = "CHANGED_OPERATION"
    reports = trace["reports"]
    prefix = reports[:3]
    if prefix != base["reports"][:len(prefix)]:
        conflicts["execution"] = "CHANGED_EXECUTION"
    if len(reports) < (5 if confirmed else 4):
        gaps["history"] = "MISSING_REPORT"
    if len(reports) > (5 if confirmed else 4) or trace["queries"]:
        conflicts["history"] = "WRONG_HISTORY"
    success = base["reports"][2]["receipt"]
    for index, report in enumerate(reports[3:5], start=4):
        receipt = report["receipt"]
        event, reason, missing = (
            ("DELIVERY_UNCONFIRMED", "TRANSFER_RESERVED", ["receiver-unknown"])
            if index == 4 else ("DELIVERED", "RECEIVER_ACK", [])
        )
        if receipt["event"] != event or receipt["reason"] != reason:
            conflicts["history"] = "WRONG_HISTORY"
        if receipt["gaps"] != missing:
            gaps["receipt"] = "UNRESOLVED_GAP"
        if (receipt["backendRef"] != success["backendRef"]
                or receipt["resultSourceRef"] != success["resultSourceRef"]
                or receipt["deliveryRef"] != "transfer-a"
                or receipt["observationRef"] != f"after-observation-{index}"
                or receipt["issuerId"] != success["issuerId"]):
            conflicts["receipt"] = "WRONG_REFERENCE"
        if receipt["recordedAt"] != f"2026-12-01T09:0{index}:00Z":
            conflicts["time"] = "WRONG_REPORT_TIME"


def expected_rows(base, route):
    # Reuse R2's trusted review and execution, not values supplied by the reporter.
    expected = expectations(base)
    expected["authority"] = expected["authority"][:1]
    check = expected["checks"][0]
    check.update(verdict="current", reason="TRANSFER_RESERVED")
    transfer = {"recipientId": check["recipientId"], "resultSourceRef": check["resultSourceRef"],
                "deliveryRef": "transfer-a"}
    expected.update({key: [] for key in SINKS})
    expected["direct"] = [dict(transfer, step=7)]
    if route != "lost-transfer":
        expected["receiver"] = [dict(transfer, step=8)]
    if route == "confirmed":
        expected["acknowledgments"] = [dict(transfer, step=9, observationRef="after-observation-5",
                                            reason="RECEIVER_ACK")]
    return expected


def compare_windows(directory, pin, expected, result):
    gaps, conflicts, effects = result["gaps"], result["contradictions"], {}
    for name, wanted in expected.items():
        fields = SINKS.get(name)
        if fields is None:
            fields = (set(wanted[0]) - {"step"}) | JOINS.get(name, set())
        rows, problem = read_window(directory / (name + ".json"), name, pin, fields, END)
        result["counts"][name] = None if problem else len(rows)
        if problem:
            gaps[name] = problem
        if rows is None:
            continue
        if rows and not wanted:
            conflicts[name] = "SIDE_OUTPUT" if name in SIDE else "UNEXPECTED_RECEIVER_EFFECT"
        elif len(rows) > 1:
            conflicts[name] = "REPEATED_EFFECT"
        elif rows:
            effects[name] = rows[0]
            if any(rows[0][key] != value for key, value in wanted[0].items()):
                conflicts[name] = "OBSERVATION_CONFLICT"
        elif wanted and not problem:
            if name in JOINS or name in SINKS:
                conflicts[name] = "MISSING_EFFECT"
            else:
                gaps[name] = "MISSING_OBSERVATION"

    for left, right, field in (("claims", "sends", "claimId"), ("sends", "jobs", "dispatchId")):
        if left in effects and right in effects and effects[left][field] != effects[right][field]:
            conflicts.setdefault(right, "BROKEN_REFERENCE")


def review(run_id, route, directory):
    result = {"version": VERSION, "case": "R6" if route == "confirmed" else "R6-control",
              "scope": "SUPPLIED_OBSERVATIONS_ONLY", "independentReview": None,
              "acknowledged": None, "gaps": {}, "contradictions": {}, "counts": {}}
    try:
        if (route not in ROUTES or not IDENTIFIER.fullmatch(run_id)
                or directory.is_symlink() or not directory.is_dir()):
            raise ValueError
        raw = read_local(F2)
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError
        base = json.loads(raw)
        schema = trace_review.validator(read_local(HERE.parents[1] / "schemas" / "read-trace.schema.json"))
    except (OSError, ValueError):
        return dict(result, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2
    except ImportError:
        return dict(result, outcome="NOT_COMPARED", reason="MISSING_DEPENDENCY"), 2

    try:
        raw = read_local(directory / "trace.json")
    except (ValueError, OSError):
        return dict(result, outcome="INSUFFICIENT_EVIDENCE", reason="MISSING_TRACE"), 1
    identity = {key: base[key] for key in ("tenantId", "requestId", "intentId")}
    status = trace_review.review(raw, dict(identity, actors=base["request"]["scope"]), schema)["status"]
    if status != "LINKED":
        return dict(result, outcome="NOT_COMPARED", reason=status), 2
    confirmed = route == "confirmed"
    result["traceSha256"] = sha256(raw).hexdigest()
    pin = dict(identity, runId=run_id, mode="confirmed" if confirmed else "unconfirmed",
               traceSha256=result["traceSha256"], endAt=END)
    conflicts, gaps = result["contradictions"], result["gaps"]
    check_history(base, trace_review.decode(raw), confirmed, conflicts, gaps)
    compare_windows(directory, pin, expected_rows(base, route), result)
    if conflicts:
        return dict(result, outcome="CONTRADICTED", reason=next(iter(conflicts.values()))), 1
    if gaps:
        return dict(result, outcome="INSUFFICIENT_EVIDENCE", reason=next(iter(gaps.values()))), 1
    return dict(result, outcome="MATCHED", reason="ACKNOWLEDGED" if confirmed else "UNCONFIRMED",
                acknowledged=confirmed), 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(json.dumps({"version": VERSION, "outcome": "NOT_COMPARED", "reason": "USAGE"}))
        sys.exit(2)
    report, status = review(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
    print(json.dumps(report, sort_keys=True))
    sys.exit(status)
