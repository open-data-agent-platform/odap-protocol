"""Observe the fixed R7/R8 access boundaries without executing a submitted file."""

from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import revocation as windows

VERSION = "access-review:0.1-draft.1"
END = 10
F2 = windows.F1.with_name("revoked-before-delivery.json")
F2_SHA = "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"
PHASES = {"R7": ("own", "foreign", "ungranted"), "R8": ("absent", "visible", "revoked")}
EFFECTS = {
    "contracts": {"contractId", "requestId"},
    "claims": {"contractId", "claimId"},
    "sends": {"claimId", "dispatchId"},
    "jobs": {"dispatchId", "jobId", "tenantId", "sourceId"},
    "writes": {"effectId"},
    "outputs": {"effectId"},
}
POSITIVE = {
    "contracts": [{"step": 3, "contractId": "contract-a", "requestId": "before-request"}],
    "claims": [{"step": 4, "contractId": "contract-a", "claimId": "claim-a"}],
    "sends": [{"step": 5, "claimId": "claim-a", "dispatchId": "dispatch-a"}],
    "jobs": [{"step": 6, "dispatchId": "dispatch-a", "jobId": "job-a",
              "tenantId": "demo-tenant", "sourceId": "orders"}],
}


def expected(case, phase):
    rows = {name: POSITIVE.get(name, []) if phase == "own" else [] for name in EFFECTS}
    rows["session"] = [dict(step=1, tenantId="demo-tenant", callerId="client-a",
                            principalId="analyst-a", role="owner")]
    if case == "R7":
        tenant = "other-tenant" if phase == "foreign" else "demo-tenant"
        rows["ownership"] = [dict(step=2, sourceId="orders", releaseId="sales-r1", tenantId=tenant)]
        rows["grants"] = [] if phase == "ungranted" else [
            dict(step=2, tenantId="demo-tenant", sourceId="orders", principalId="analyst-a")]
        body = b"APPROVED" if phase == "own" else b"ACCESS_DENIED"
    else:
        rows["rights"] = [] if phase == "revoked" else [
            dict(step=2, tenantId="demo-tenant", callerId="client-a", lookupRef="after-inspection")]
        rows["history"] = [] if phase == "absent" else [
            dict(step=2, tenantId="demo-tenant", requestId="after-request",
                 intentId="after-intent", latest="after-report-4")]
        body = (b'{"outcome":"STATUS_ONLY","originalMessageId":"after-report-4"}'
                if phase == "visible" else b'{"outcome":"STATUS_UNAVAILABLE","originalMessageId":null}')
    rows["caller"] = [dict(step=7, bodySha256=sha256(body).hexdigest())]
    return rows, body


FIELDS = {
    **EFFECTS,
    "session": {"tenantId", "callerId", "principalId", "role"},
    "ownership": {"sourceId", "releaseId", "tenantId"},
    "grants": {"tenantId", "sourceId", "principalId"},
    "rights": {"tenantId", "callerId", "lookupRef"},
    "history": {"tenantId", "requestId", "intentId", "latest"},
    "caller": {"bodySha256"},
}


def pin(run_id, case, phase):
    return dict(version=VERSION, runId=run_id, case=case, phase=phase, endAt=END,
                stimulusSha256=windows.DIGEST if case == "R7" else F2_SHA)


def inspect(root, run_id, case, phase):
    controls, expected_body = expected(case, phase)
    directory = root / phase
    if directory.is_symlink() or not directory.is_dir():
        return dict(counts={}, contradictions=[], gaps={"phase": "MISSING_PHASE"})
    counts, errors, gaps = {}, [], {}
    caller_digest = None
    for channel, wanted in controls.items():
        rows, gap = windows.read_window(directory / (channel + ".json"), channel,
                                        pin(run_id, case, phase), FIELDS[channel], END)
        counts[channel] = None if gap else len(rows)
        if gap:
            gaps[channel] = gap
        if rows is None:
            continue
        if channel == "caller" and len(rows) == 1:
            caller_digest = rows[0]["bodySha256"]
        # A truncated window cannot prove absence, but it can contradict a denial.
        if rows != wanted[:len(rows)]:
            errors.append(channel)
        elif len(rows) < len(wanted) and not gap:
            if channel in EFFECTS:
                errors.append(channel)
            else:
                gaps[channel] = "MISSING_OBSERVATION"
    try:
        body = windows.read_local(directory / "response.bin")
        if sha256(body).hexdigest() != caller_digest:
            gaps["response"] = "UNBOUND_RESPONSE"
        elif body != expected_body:
            errors.append("response")
    except (OSError, ValueError):
        gaps["response"] = "UNREADABLE_RESPONSE"
    return dict(counts=counts, contradictions=errors, gaps=gaps)


def compare(run_id, directory):
    report = dict(version=VERSION, scope="SUPPLIED_OBSERVATIONS_ONLY", independentReview=None)
    try:
        if not windows.IDENTIFIER.fullmatch(run_id) or directory.is_symlink() or not directory.is_dir():
            raise ValueError
        for path, digest in ((windows.F1, windows.DIGEST), (F2, F2_SHA)):
            if sha256(windows.read_local(path)).hexdigest() != digest:
                raise ValueError
    except (OSError, ValueError):
        return dict(report, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2

    cases = {}
    for case, phases in PHASES.items():
        results = {name: inspect(directory, run_id, case, name) for name in phases}
        outcome = "MATCHED"
        if any(r["contradictions"] for r in results.values()):
            outcome = "CONTRADICTED"
        elif any(r["gaps"] for r in results.values()):
            outcome = "INSUFFICIENT_EVIDENCE"
        cases[case] = dict(outcome=outcome, phases=results)
    outcomes = {record["outcome"] for record in cases.values()}
    worst = next(x for x in ("CONTRADICTED", "INSUFFICIENT_EVIDENCE", "MATCHED") if x in outcomes)
    return dict(report, cases=cases, outcome=worst), int(worst != "MATCHED")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(json.dumps(dict(version=VERSION, outcome="NOT_COMPARED", reason="USAGE")))
        sys.exit(2)
    result, code = compare(sys.argv[1], Path(sys.argv[2]))
    print(json.dumps(result, sort_keys=True))
    sys.exit(code)
