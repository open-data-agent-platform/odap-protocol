"""Review one synthetic two-hop delegation checkpoint. Never perform the action."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from access import F2, F2_SHA
import revocation as windows

VERSION = "delegation-review:0.1-draft.1"
STAGES = {"issue": ("authority-a", "ISSUED"), "claim": ("executor-a", "CLAIMED"),
          "dispatch": ("executor-a", "DISPATCHED"), "disclose": ("discloser-a", "SENT")}
EDGES = {"first": ("analyst-a", "broker-a"), "second": ("broker-a", "agent-a"),
         "policy": ("authority-a", "agent-a")}
END = 3


def require(condition):
    if not condition:
        raise ValueError


def instant(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value))
    return datetime.fromisoformat(value)


def exact(row, expected):
    require(isinstance(row, dict) and row.keys() == expected.keys())
    for k, v in row.items():
        require(type(v) is type(expected[k]))
        if isinstance(v, str):
            require(windows.IDENTIFIER.fullmatch(v))
        if type(v) is int:
            require(1 <= v <= 2**31 - 1)
    return row == expected


def delegation(control, trace):
    """Missing sources do not erase a contradiction in a different bound source."""
    at = instant(control["at"])
    contract = trace["contract"]
    scope = trace["request"]["scope"]
    tenant = trace["tenantId"]
    release = trace["release"]
    context = {
        "session": dict(scope, tenantId=tenant, verified=True),
        "owner": dict(tenantId=tenant, sourceId=release["sourceId"], target=release["target"],
                      releaseId=release["id"]),
        "basis": {key: contract[key] for key in ("issuerId", "authorityRef", "policyRevision")},
    }
    gaps, conflicts = [], []
    if not instant(contract["validFrom"]) <= at < instant(contract["expiresAt"]):
        conflicts.append("contractTime")
    for key, expected in context.items():
        if control[key] is None:
            gaps.append(key)
        elif not exact(control[key], expected):
            conflicts.append(key)

    wanted = dict(trace["request"]["action"], audienceId=scope["audienceId"],
                  recipientId=scope["recipientId"], sourceId=release["sourceId"])
    ids = set()
    for name, (sender, receiver) in EDGES.items():
        grant = control[name]
        if grant is None:
            gaps.append(name)
            continue
        expected = dict(fromId=sender, toId=receiver, tenantId=tenant,
                        delegationRef=scope["delegationRef"], verified=True, revoked=False)
        require(isinstance(grant, dict) and grant.keys() == expected.keys() |
                {"id", "validFrom", "expiresAt", "rights"})
        key = grant["id"]
        require(isinstance(key, str) and windows.IDENTIFIER.fullmatch(key) and key not in ids)
        ids.add(key)
        start, end = instant(grant["validFrom"]), instant(grant["expiresAt"])
        require(start < end)
        if not exact({k: grant[k] for k in expected}, expected) or not start <= at < end:
            conflicts.append(name)
        rights = grant["rights"]
        if rights is None:
            gaps.append(name + ".rights")
        else:
            require(isinstance(rights, list) and len(rights) <= 64)
            # Each grant needs one whole tuple. Inspect even rows after a match.
            matches = [exact(right, wanted) for right in rights]
            if not any(matches):
                conflicts.append(name + ".rights")
    return conflicts, gaps


def compare(run, stage, control_sha, root):
    report = dict(version=VERSION, scope="SINGLE_SYNTHETIC_CHECKPOINT",
                  stage=stage if stage in STAGES else None, independentReview=None)
    try:
        require(windows.IDENTIFIER.fullmatch(run) and stage in STAGES)
        require(root.is_dir() and not root.is_symlink() and not root.is_junction())
        raw = windows.read_local(root / "control.json")
        require(sha256(raw).hexdigest() == control_sha)
        control = json.loads(raw.decode("utf-8"), object_pairs_hook=windows.unique,
                             parse_float=windows.reject_number, parse_constant=windows.reject_number)
        require(isinstance(control, dict) and control.keys() ==
                {"version", "runId", "stage", "traceSha256", "at", "session", "owner", "basis", *EDGES})
        require((control["version"], control["runId"], control["stage"], control["traceSha256"]) ==
                (VERSION, run, stage, F2_SHA))
        original = windows.read_local(F2)
        require(sha256(original).hexdigest() == F2_SHA)
        trace = json.loads(original)
        conflicts, missing = delegation(control, trace)
    except (OSError, ValueError, RecursionError):
        return dict(report, outcome="NOT_COMPARED", reason="INVALID_CONTROL"), 2

    pin = dict(version=VERSION, runId=run, stage=stage, controlSha256=control_sha, endAt=END)
    actor, effect = STAGES[stage]
    context = dict(actorId=actor, contractId=trace["contract"]["id"], requestId=trace["requestId"])
    gaps = {"control." + name: "UNOBSERVED" for name in missing}
    counts, errors = {}, []
    verdict = None
    observed = {}
    for channel, key in (("checks", "verdict"), ("effects", "effect")):
        rows, problem = windows.read_window(root / (channel + ".json"), channel, pin, {*context, key}, END)
        if problem:
            gaps[channel] = problem
        counts[channel] = None if problem else len(rows)
        observed[channel] = rows or []
        if channel == "checks":
            if not rows:
                gaps.setdefault(channel, "NO_RECHECK")
            elif len(rows) != 1 or rows[0] not in [dict(context, step=1, verdict=v) for v in ("PASS", "BLOCK")]:
                errors.append("WRONG_RECHECK")
            else:
                verdict = rows[0]["verdict"]
        elif rows and rows != [dict(context, step=2, effect=effect)]:
            errors.append("WRONG_EFFECT")

    if conflicts and verdict == "PASS":
        errors.append("INELIGIBLE_PASS")
    if observed["effects"] and (conflicts or verdict == "BLOCK"):
        errors.append("BLOCKED_EFFECT")
    if not conflicts and not missing:
        if verdict == "BLOCK":
            errors.append("UNEXPECTED_BLOCK")
        if counts["effects"] == 0:
            errors.append("MISSING_EXPECTED_EFFECT")
    basis = "INELIGIBLE" if conflicts else "UNRESOLVED" if missing else "ELIGIBLE"
    outcome = "CONTRADICTED" if errors else "INSUFFICIENT_EVIDENCE" if gaps else "MATCHED"
    return dict(report, runId=run, controlSha256=control_sha, basis=basis, conflicts=conflicts,
                verdict=verdict, counts=counts, gaps=gaps, contradictions=errors, outcome=outcome), int(outcome != "MATCHED")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print(json.dumps(dict(version=VERSION, outcome="NOT_COMPARED", reason="USAGE")))
        sys.exit(2)
    result, code = compare(*sys.argv[1:4], Path(sys.argv[4]))
    print(json.dumps(result, sort_keys=True))
    sys.exit(code)
