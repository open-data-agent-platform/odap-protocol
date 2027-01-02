"""Compare five separately captured observation windows for the fixed R1 case."""

import hashlib
import json
from pathlib import Path
import re
import sys

VERSION = "r1-review:0.1-draft.1"
F1 = Path(__file__).resolve().parents[2] / "examples" / "revoked-before-claim.json"
DIGEST = "24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed"
LIMIT = 1024 * 1024
END = 181
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
GRANT = {
    "requestId": "before-request", "principalId": "analyst-a",
    "authorityRef": "before-grant", "contractId": "before-contract", "issuerId": "authority-a",
}
FIELDS = {
    "authority": {*GRANT, "action"},
    "checks": {*GRANT, "stage", "verdict", "reason", "observationRef"},
    "claims": {"requestId", "contractId", "claimId", "observationRef"},
    "sends": {"requestId", "claimId", "dispatchId"},
    "jobs": {"dispatchId", "jobId"},
}
EXPECTED = {
    "authority": [
        {**GRANT, "step": 1, "action": "approve"},
        {**GRANT, "step": 61, "action": "revoke"},
    ],
    "checks": [{
        **GRANT, "step": 121, "stage": "claim", "verdict": "revoked",
        "reason": "ACCESS_REVOKED", "observationRef": "before-observation-1",
    }],
}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def reject_number(_):
    raise ValueError


def read_local(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError
    return data


def read_channel(path, channel, pin):
    return read_window(path, channel, pin, FIELDS[channel], END)


def read_window(path, channel, pin, fields, end):
    try:
        window = json.loads(read_local(path).decode("utf-8"), object_pairs_hook=unique,
                            parse_float=reject_number, parse_constant=reject_number)
    except (ValueError, OSError, RecursionError):
        return None, "UNREADABLE_WINDOW"
    if (not isinstance(window, dict) or set(window) != {"pin", "channel", "coveredThrough", "records"}
            or window["pin"] != pin or window["channel"] != channel):
        return None, "UNBOUND_WINDOW"
    rows, through = window["records"], window["coveredThrough"]
    if not isinstance(rows, list) or len(rows) > 64 or type(through) is not int or not 0 <= through <= end:
        return None, "INVALID_WINDOW"
    last = 0
    for row in rows:
        if (not isinstance(row, dict) or set(row) != fields | {"step"}
                or type(row["step"]) is not int or not last < row["step"] <= through
                or any(not isinstance(row[k], str) or not IDENTIFIER.fullmatch(row[k])
                       for k in fields)):
            return None, "INVALID_OBSERVATION"
        last = row["step"]
    # A partial log cannot establish absence, but can show an actual effect.
    return rows, None if through == end else "SHORT_WINDOW"


def compare(run_id, directory):
    report = {"version": VERSION, "case": "R1", "traceSha256": DIGEST,
              "scope": "SUPPLIED_OBSERVATIONS_ONLY", "independentReview": None,
              "counts": {}, "gaps": {}, "contradictions": []}
    try:
        if not IDENTIFIER.fullmatch(run_id) or directory.is_symlink() or not directory.is_dir():
            raise ValueError
        if hashlib.sha256(read_local(F1)).hexdigest() != DIGEST:
            raise ValueError
    except (ValueError, OSError):
        return dict(report, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2

    pin = {"runId": run_id, "phase": "before-claim", "tenantId": "demo-tenant",
           "requestId": GRANT["requestId"], "intentId": "before-intent",
           "traceSha256": DIGEST, "endAt": END}
    rows, gaps, errors = {}, report["gaps"], report["contradictions"]
    for channel in FIELDS:
        records, problem = read_channel(directory / (channel + ".json"), channel, pin)
        if problem:
            gaps[channel] = problem
        if records is not None:
            rows[channel] = records
        report["counts"][channel] = None if problem else len(records)

    for channel, reason in (("sends", "UNEXPECTED_SEND"), ("jobs", "UNEXPECTED_JOB"),
                            ("claims", "CLAIM_BALANCE")):
        if rows.get(channel):
            errors.append(reason)
    for channel, name in (("authority", "AUTHORITY_CHANGE"), ("checks", "RECHECK")):
        if channel not in rows:
            continue
        actual, expected = rows[channel], EXPECTED[channel]
        if len(actual) < len(expected):
            gaps.setdefault(channel, "MISSING_" + name)
        elif actual != expected:
            errors.append("WRONG_" + name)

    if errors:
        return dict(report, outcome="CONTRADICTED", reason=errors[0]), 1
    if gaps:
        return dict(report, outcome="INSUFFICIENT_EVIDENCE", reason=next(iter(gaps.values()))), 1
    return dict(report, outcome="MATCHED", reason="BLOCKED_BEFORE_CLAIM"), 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps({"version": VERSION, "outcome": "NOT_COMPARED", "reason": "USAGE"}))
        sys.exit(2)
    result, code = compare(sys.argv[1], Path(sys.argv[2]))
    print(json.dumps(result, sort_keys=True))
    sys.exit(code)
