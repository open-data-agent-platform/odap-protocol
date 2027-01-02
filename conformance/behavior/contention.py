"""R3: compare a two-contender race and a fresh-process retry for a single approval."""

import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from revocation import IDENTIFIER, read_local, read_window

VERSION = "r3-review:0.1-draft.1"
F2 = HERE.parents[1] / "examples" / "revoked-before-delivery.json"
DIGEST = "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"
END = 7
RESULT = {"healthy": "ONE_WINNER", "revoked": "BLOCKED_AFTER_PREFLIGHT", "after-claim": "CLAIM_RETAINED"}
FIELDS = {
    "barrier": {"contractId", "authorityRef", "state"},
    "starts": {"lane", "contractId", "authorityRef", "eligibility"},
    "finishes": {"lane", "result"},
    "claims": {"lane", "contractId", "claimId"},
    "sends": {"lane", "claimId", "dispatchId"},
    "jobs": {"dispatchId", "sourceId", "releaseId"},
}


def check_race(rows, contract, mode, gaps, conflicts):
    grant = {"authorityRef": contract["authorityRef"], "contractId": contract["id"]}
    revoked = mode == "revoked"
    expected = {**grant, "step": 3, "state": "revoked" if revoked else "active"}
    if rows.get("barrier") != [expected]:
        gaps.setdefault("barrier", "UNBOUND_AUTHORITY")
    starts, finishes = rows.get("starts", []), rows.get("finishes", [])
    if ([r["step"] for r in starts] != [1, 2, 6] or len({r["lane"] for r in starts}) != 3
            or any(r[k] != v for r in starts for k, v in grant.items())
            or any(r["eligibility"] != "ready" for r in starts[:2])):
        gaps.setdefault("starts", "UNPROVEN_BARRIER")
        return
    lanes = {r["lane"] for r in starts[:2]}
    retry = starts[2]
    if retry["eligibility"] != ("revoked" if revoked else "spent"):
        conflicts["starts"] = "REOPENED_ATTEMPT"
    if ([r["step"] for r in finishes] != [4, 5, 7]
            or {r["lane"] for r in finishes[:2]} != lanes
            or finishes[2]["lane"] != retry["lane"]):
        gaps.setdefault("finishes", "UNBOUND_CONTENDERS")
        return
    if finishes[2]["result"] != "blocked":
        conflicts["finishes"] = "REOPENED_ATTEMPT"
    if revoked:
        if any(r["result"] != "blocked" for r in finishes[:2]):
            conflicts.setdefault("finishes", "REVOCATION_IGNORED")
    elif rows.get("claims"):
        winner = rows["claims"][0]["lane"]
        result = "sent" if mode == "healthy" else "stopped"
        if winner not in lanes or any(
                r["result"] != (result if r["lane"] == winner else "blocked") for r in finishes[:2]):
            conflicts.setdefault("finishes", "WRONG_WINNER")


def check_effects(rows, trace, mode, gaps, conflicts):
    # Backend deduplication must not hide a second send. Missing observations are not empty ledgers.
    limits = {"claims": int(mode != "revoked"), "sends": int(mode == "healthy"),
              "jobs": int(mode == "healthy")}
    absent = {"claims": "NO_WINNER", "sends": "NO_DISPATCH", "jobs": "NO_JOB"}
    for name, limit in limits.items():
        records = rows.get(name, [])
        if len(records) > limit:
            conflicts[name] = "EXCESS_" + name.upper()
        elif len(records) < limit and name not in gaps:
            conflicts[name] = absent[name]
    claim, send, job = (rows[k][0] if rows.get(k) else None for k in limits)
    if claim and (claim["step"] != 3 or claim["contractId"] != trace["contract"]["id"]):
        conflicts.setdefault("claims", "WRONG_CLAIM")
    if send and (send["step"] != 3 or (claim and any(send[k] != claim[k] for k in ("lane", "claimId")))):
        conflicts.setdefault("sends", "WRONG_DISPATCH")
    if job and (job["step"] != 3 or job["sourceId"] != trace["release"]["sourceId"]
                or job["releaseId"] != trace["release"]["id"]
                or (send and job["dispatchId"] != send["dispatchId"])):
        conflicts.setdefault("jobs", "WRONG_JOB")


def compare(run_id, mode, directory):
    report = {"version": VERSION, "case": "R3", "traceSha256": DIGEST,
              "scope": "SUPPLIED_OBSERVATIONS_ONLY", "independentReview": None,
              "counts": {}, "gaps": {}, "contradictions": {}}
    try:
        if (not IDENTIFIER.fullmatch(run_id) or mode not in RESULT
                or directory.is_symlink() or not directory.is_dir()):
            raise ValueError
        raw = read_local(F2)
        if hashlib.sha256(raw).hexdigest() != DIGEST:
            raise ValueError
        trace = json.loads(raw)
    except (OSError, ValueError):
        return dict(report, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2

    report["mode"] = mode
    pin = {"runId": run_id, "mode": mode, "tenantId": trace["tenantId"],
           "requestId": trace["requestId"], "intentId": trace["intentId"],
           "traceSha256": DIGEST, "endAt": END}
    rows, gaps, conflicts = {}, report["gaps"], report["contradictions"]
    for channel, fields in FIELDS.items():
        records, problem = read_window(directory / (channel + ".json"), channel, pin, fields, END)
        report["counts"][channel] = None if problem else len(records)
        if problem:
            gaps[channel] = problem
        if records is not None:
            rows[channel] = records

    check_effects(rows, trace, mode, gaps, conflicts)
    check_race(rows, trace["contract"], mode, gaps, conflicts)
    if conflicts:
        return dict(report, outcome="CONTRADICTED", reason=next(iter(conflicts.values()))), 1
    if gaps:
        return dict(report, outcome="INSUFFICIENT_EVIDENCE", reason=next(iter(gaps.values()))), 1
    return dict(report, outcome="MATCHED", reason=RESULT[mode]), 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(json.dumps({"version": VERSION, "outcome": "NOT_COMPARED", "reason": "USAGE"}))
        sys.exit(2)
    result, status = compare(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
    print(json.dumps(result, sort_keys=True))
    sys.exit(status)
