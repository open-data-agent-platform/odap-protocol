"""Capture fixed counterfactual checkpoints. No external inputs or real effects."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from delegation import EDGES, END, F2, F2_SHA, STAGES, VERSION


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def snapshot(trace, run_id, stage, change):
    contract = trace["contract"]
    scope, action = contract["scope"], contract["action"]
    times = {"issue": "08:59", "claim": "09:01", "dispatch": "09:02", "disclose": "09:04"}
    target = dict(action, sourceId="orders", audienceId="reader-a", recipientId="team-a")
    control = dict(version=VERSION, runId=run_id, stage=stage, traceSha256=F2_SHA,
                   at="2026-12-01T" + times[stage] + ":00Z",
                   session=dict(scope, tenantId="demo-tenant", verified=True),
                   owner=dict(tenantId="demo-tenant", sourceId="orders", target="sales", releaseId="sales-r1"),
                   basis=dict(issuerId="authority-a", authorityRef="after-grant", policyRevision="policy-3"))
    for name, (sender, receiver) in EDGES.items():
        control[name] = dict(id=name + "-a", fromId=sender, toId=receiver, tenantId="demo-tenant",
                             delegationRef="delegation-a", verified=True, revoked=False,
                             validFrom="2026-12-01T08:58:00Z", expiresAt="2026-12-01T10:00:00Z",
                             rights=[target])
    if change:
        if stage == "issue":
            control["second"]["rights"] = [dict(target, purpose="other"), dict(target, recipientId="team-b")]
        elif stage == "claim":
            control["first"]["revoked"] = True
        elif stage == "dispatch":
            control["second"]["expiresAt"] = control["at"]
        else:
            control["policy"]["rights"] = []
    return control, target


def observe(control, target):
    # Only validity, revocation and whole rights vary in this closed rehearsal.
    # The SQL projection is not an authorization function for supplied data.
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE grants(edge TEXT PRIMARY KEY, enabled, start, stop);
            CREATE TABLE rights(edge, tuple);
            CREATE TABLE effects(kind);
        """)
        for edge in EDGES:
            grant = control[edge]
            db.execute("INSERT INTO grants VALUES(?,?,?,?)",
                       (edge, not grant["revoked"], grant["validFrom"], grant["expiresAt"]))
            db.executemany("INSERT INTO rights VALUES(?,?)", [(edge, encode(row)) for row in grant["rights"]])
        actor, effect = STAGES[control["stage"]]
        count = db.execute("""
            INSERT INTO effects SELECT ?
            WHERE 3 = (SELECT COUNT(DISTINCT g.edge) FROM grants g JOIN rights r ON r.edge=g.edge
                       WHERE g.enabled AND g.start <= ? AND ? < g.stop AND r.tuple = ?)
        """, (effect, control["at"], control["at"], encode(target))).rowcount
        context = dict(actorId=actor, contractId="after-contract", requestId="after-request")
        return dict(checks=[dict(context, step=1, verdict="PASS" if count else "BLOCK")],
                    effects=[dict(context, step=2, effect=row[0]) for row in db.execute("SELECT kind FROM effects")])


def capture(root):
    raw = F2.read_bytes()
    if sha256(raw).hexdigest() != F2_SHA:
        raise ValueError("expected original F2")
    trace = json.loads(raw)
    root.mkdir(mode=0o700)
    cases = {}
    for stage in STAGES:
        for change in (False, True):
            name = stage + ("-changed" if change else "-active")
            target = root / name
            target.mkdir(mode=0o700)
            run_id = uuid4().hex
            control, wanted = snapshot(trace, run_id, stage, change)
            data = encode(control)
            with (target / "control.json").open("xb") as out:
                out.write(data)
            pin = dict(version=VERSION, runId=run_id, stage=stage, controlSha256=sha256(data).hexdigest(), endAt=END)
            for channel, rows in observe(control, wanted).items():
                window = dict(pin=pin, channel=channel, coveredThrough=END, records=rows)
                with (target / (channel + ".json")).open("xb") as out:
                    out.write(encode(window))
            cases[name] = pin
    return cases


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(2)
    try:
        print(json.dumps(capture(Path(sys.argv[1])), sort_keys=True))
    except (OSError, ValueError, sqlite3.Error):
        print(json.dumps(dict(error="CAPTURE_FAILED")))
        sys.exit(2)
