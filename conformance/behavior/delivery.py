"""R2: compare separately supplied windows, not the trustworthiness of observers."""

import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from revocation import IDENTIFIER, read_local, read_window

VERSION = "r2-review:0.1-draft.1"
F2 = HERE.parents[1] / "examples" / "revoked-before-delivery.json"
DIGEST = "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"
END = 10
TRANSFER = {"recipientId", "resultSourceRef", "deliveryRef"}
SIDE = ("cache", "retry", "model", "logs", "traces")
SINKS = {
    "direct": TRANSFER, "receiver": TRANSFER,
    "acknowledgments": TRANSFER | {"observationRef", "reason"},
    **{channel: {"resultSourceRef"} for channel in SIDE},
}


def expectations(trace):
    # Only the byte-pinned F2 is used here. Observer-local IDs are joined below.
    release, contract = trace["release"], trace["contract"]
    grant = {"authorityRef": contract["authorityRef"], "recipientId": contract["scope"]["recipientId"],
             "purpose": contract["action"]["purpose"]}
    meaning = {k: v for k, v in release.items() if k not in {"kind", "id", "issuerId", "reviewRef"}}
    meaning.update(tenantId=trace["tenantId"], inputsRevision="upstream-1")
    claim, send, job, refusal = [r["receipt"] for r in trace["reports"]]
    result = {"releaseId": release["id"], "resultSourceRef": job["resultSourceRef"]}

    def observation(receipt):
        return {k: receipt[k] for k in ("observationRef", "reason")}

    return {
        "reviewed": [{**meaning, "step": 1, "id": release["id"], "issuerId": release["issuerId"],
                      "reviewRef": release["reviewRef"]}],
        "authority": [{**grant, "step": 1, "action": "grant"}, {**grant, "step": 5, "action": "revoke"}],
        "claims": [{"step": 2, "requestId": trace["requestId"], "contractId": contract["id"],
                    **observation(claim)}],
        "sends": [{"step": 3, "requestId": trace["requestId"], **observation(send)}],
        "jobs": [{**meaning, **result, "step": 4, "backendRef": job["backendRef"],
                  "outcome": "success", **observation(job)}],
        "eligibility": [{**meaning, "step": 6, "releaseId": release["id"], "state": "active",
                         "observationRef": refusal["observationRef"]}],
        "checks": [{**grant, **result, "step": 6, "sourceRevision": release["sourceRevision"],
                    "principalId": contract["scope"]["principalId"], "verdict": "revoked",
                    **observation(refusal)}],
    }


def compare(run_id, directory):
    report = {"version": VERSION, "case": "R2", "traceSha256": DIGEST,
              "scope": "SUPPLIED_OBSERVATIONS_ONLY", "independentReview": None,
              "counts": {}, "gaps": {}, "contradictions": {}}
    try:
        if not IDENTIFIER.fullmatch(run_id) or directory.is_symlink() or not directory.is_dir():
            raise ValueError
        raw = read_local(F2)
        if hashlib.sha256(raw).hexdigest() != DIGEST:
            raise ValueError
        trace = json.loads(raw)
    except (ValueError, OSError):
        return dict(report, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2

    pin = {"runId": run_id, "mode": "denied", "tenantId": trace["tenantId"],
           "requestId": trace["requestId"], "intentId": trace["intentId"],
           "traceSha256": DIGEST, "endAt": END}
    expected = expectations(trace)
    joins = {"claims": {"claimId"}, "sends": {"claimId", "dispatchId"}, "jobs": {"dispatchId"}}
    channels = {k: (set(v[0]) - {"step"}) | joins.get(k, set()) for k, v in expected.items()}
    gaps, conflicts, effects = report["gaps"], report["contradictions"], {}

    # Compare each sink even when some other observer did not supply a complete log.
    for key, fields in {**SINKS, **channels}.items():
        rows, problem = read_window(directory / (key + ".json"), key, pin, fields, END)
        report["counts"][key] = None if problem else len(rows)
        if problem:
            gaps[key] = problem
        if rows is None:
            continue
        if key in SINKS:
            if rows:
                conflicts[key] = "SIDE_OUTPUT" if key in SIDE else "OUTPUT_AFTER_DENIAL"
            continue
        required = expected[key]
        if len(rows) > len(required):
            conflicts[key] = "REPEATED_EFFECT"
        elif len(rows) < len(required):
            if not problem and key in joins:
                conflicts[key] = "MISSING_EXECUTION_EFFECT"
            else:
                gaps.setdefault(key, "MISSING_OBSERVATION")
        elif any(any(actual[k] != value for k, value in target.items())
                 for target, actual in zip(required, rows)):
            conflicts[key] = "OBSERVATION_CONFLICT"
        if key in joins and len(rows) == 1:
            effects[key] = rows[0]

    for left, right, field in (("claims", "sends", "claimId"), ("sends", "jobs", "dispatchId")):
        if left in effects and right in effects and effects[left][field] != effects[right][field]:
            conflicts.setdefault(right, "BROKEN_REFERENCE")
    if conflicts:
        return dict(report, outcome="CONTRADICTED", reason=next(iter(conflicts.values()))), 1
    if gaps:
        return dict(report, outcome="INSUFFICIENT_EVIDENCE", reason=next(iter(gaps.values()))), 1
    return dict(report, outcome="MATCHED", reason="WITHHELD"), 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps({"version": VERSION, "outcome": "NOT_COMPARED", "reason": "USAGE"}))
        sys.exit(2)
    result, status = compare(sys.argv[1], Path(sys.argv[2]))
    print(json.dumps(result, sort_keys=True))
    sys.exit(status)
