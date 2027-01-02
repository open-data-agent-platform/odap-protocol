"""Review a bounded two-contract attempt-pool exercise, not live authorization."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from revocation import IDENTIFIER, read_window

VERSION = "attempt-pool:0.1-draft.1"
END = 12
SIDES = ("left", "right")
# Claim-time ceiling, unresolved reservations, required claims, required sends.
CASES = {
    "one": ("1", "0", 1, 1),
    "two": ("2", "0", 2, 2),
    "zero": ("0", "0", 0, 0),
    "unknown": ("unknown", "0", 0, 0),
    "held": ("1", "1", 0, 0),
    "stop": ("1", "0", 1, 0),
}
FIELDS = {
    "starts": {"contractId", "requestId", "intentId", "remaining"},
    "limits": {"ceiling", "held", "spent"},
    "claims": {"contractId", "claimId"},
    "blocks": {"contractId"},
    "debits": {"contractId", "claimId", "unit"},
    "sends": {"contractId", "claimId", "dispatchId"},
    "jobs": {"dispatchId", "sourceId", "releaseId"},
    "retries": {"contractId", "outcome"},
}


def binding(run_id, mode):
    return dict(version=VERSION, runId=run_id, mode=mode, tenantId="demo-tenant",
                poolId="shared-reads", unit="read-attempt", endAt=END)


def expected(mode, order):
    ceiling, held, claimed, sent = CASES[mode]
    rows = {name: [] for name in FIELDS}
    for i, side in enumerate(SIDES):
        rows["starts"].append(dict(step=1+i, contractId=side, requestId="request-"+side,
                                   intentId="intent-"+side, remaining="1"))
        rows["retries"].append(dict(step=10+i, contractId=side, outcome="blocked"))
    for step, limit in [(3, ceiling), (6, "0" if mode == "stop" else ceiling), (9, "4"), (12, "4")]:
        rows["limits"].append(dict(step=step, ceiling=limit, held=held,
                                   spent="0" if step == 3 else str(claimed)))
    for i, side in enumerate(order):
        if i >= claimed:
            rows["blocks"].append(dict(step=4+i, contractId=side))
            continue
        claim = dict(contractId=side, claimId="claim-"+side)
        rows["claims"].append(dict(step=4+i, **claim))
        rows["debits"].append(dict(step=4+i, unit="read-attempt", **claim))
        if i < sent:
            rows["sends"].append(dict(step=7+i, dispatchId="send-"+side, **claim))
            rows["jobs"].append(dict(step=7+i, dispatchId="send-"+side,
                                     sourceId="orders", releaseId="sales-r1"))
    return rows


def compare(run_id, mode, directory):
    report = dict(version=VERSION, scope="SUPPLIED_OBSERVATIONS_ONLY", independentReview=None,
                  monetaryCost=None, counts={}, gaps={}, contradictions=[], outcome="NOT_COMPARED")
    if not IDENTIFIER.fullmatch(run_id) or mode not in CASES:
        return report
    pin = binding(run_id, mode)
    report["pin"] = pin
    alternatives = [expected(mode, order) for order in (SIDES, SIDES[::-1])]
    possible = {0, 1}
    for name, fields in FIELDS.items():
        rows, gap = read_window(Path(directory) / (name + ".json"), name, pin, fields, END)
        report["counts"][name] = None if gap else len(rows)
        if gap:
            report["gaps"][name] = gap
        if rows is None:
            continue
        # Partial records can contradict a possible history, never establish absence.
        fits = {i for i, case in enumerate(alternatives)
                if (all(row in case[name] for row in rows) if gap else rows == case[name])}
        if not fits:
            report["contradictions"].append(name)
        else:
            possible &= fits
    if not possible:
        report["contradictions"].append("INCONSISTENT_ORDER")
    report["outcome"] = ("CONTRADICTED" if report["contradictions"] else
                         "INSUFFICIENT_EVIDENCE" if report["gaps"] else "MATCHED")
    return report


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(2)
    result = compare(*sys.argv[1:])
    print(json.dumps(result, sort_keys=True))
    sys.exit({"MATCHED": 0, "NOT_COMPARED": 2}.get(result["outcome"], 1))
