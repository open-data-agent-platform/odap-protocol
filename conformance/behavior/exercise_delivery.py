"""Synthetic R2 capture. It never reads the expected trace or runs supplied SQL."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4


def observe(*, revoke=True, job_status="paid", job_inputs="upstream-1", route="control"):
    if route not in ("control", "confirmed", "lost-ack", "lost-transfer"):
        raise ValueError("unknown synthetic route")
    grant = {"authorityRef": "after-grant", "recipientId": "team-a", "purpose": "weekly-report"}
    meaning = {
        "tenantId": "demo-tenant", "sourceId": "orders", "sourceRevision": "revision-1",
        "target": "sales", "definitionRef": "definition-1", "unit": "rows", "grain": "row",
        "zone": "UTC", "start": "2026-11-24T00:00:00Z", "end": "2026-12-01T00:00:00Z",
        "status": "paid", "dependenciesRef": "inputs-1", "inputsRevision": "upstream-1",
    }
    result = {"releaseId": "sales-r1", "resultSourceRef": "after-origin-1"}
    request, claim, dispatch = "after-request", "claim-a", "dispatch-a"
    rows = {k: [] for k in ("direct", "receiver", "acknowledgments", "cache", "retry", "model",
                            "logs", "traces", "jobs")}
    rows["reviewed"] = [{**meaning, "step": 1, "id": result["releaseId"],
                         "issuerId": "publisher-a", "reviewRef": "review-1"}]
    with closing(sqlite3.connect(":memory:")) as ledger, closing(sqlite3.connect(":memory:")) as backend:
        ledger.row_factory = sqlite3.Row
        ledger.executescript("""
            CREATE TABLE authority(step INTEGER PRIMARY KEY, action TEXT);
            INSERT INTO authority VALUES (1, 'grant');
            CREATE TABLE claims(step INTEGER, requestId TEXT, contractId TEXT UNIQUE,
                                claimId TEXT PRIMARY KEY, observationRef TEXT, reason TEXT);
            CREATE TABLE history(step INTEGER PRIMARY KEY, event TEXT, origin TEXT);
        """)
        backend.executescript("""
            CREATE TABLE orders(tenant TEXT, status TEXT, at TEXT, revision TEXT);
            INSERT INTO orders VALUES
                ('demo-tenant','paid','2026-11-24T00:00:00Z','upstream-1'),
                ('demo-tenant','open','2026-11-25T00:00:00Z','upstream-1'),
                ('demo-tenant','paid','2026-11-26T00:00:00Z','upstream-2'),
                ('other','paid','2026-11-25T00:00:00Z','upstream-1'),
                ('demo-tenant','paid','2026-12-01T00:00:00Z','upstream-1');
        """)
        ledger.execute("INSERT INTO claims VALUES (2, ?, 'after-contract', ?, "
                       "'after-observation-1', 'CURRENT_GRANT')", (request, claim))
        rows["sends"] = [{"step": 3, "requestId": request, "claimId": claim, "dispatchId": dispatch,
                          "observationRef": "after-observation-2", "reason": "SEND_RESERVED"}]

        def observed(count, tenant, status, revision):
            # Capture the matched row's metadata inside SQLite, not from the post-job deployment.
            rows["jobs"].append({**meaning, **result, "step": 4, "dispatchId": dispatch,
                                 "tenantId": tenant, "status": status, "inputsRevision": revision,
                                 "outcome": "success", "backendRef": "after-backend-1",
                                 "observationRef": "after-observation-3", "reason": "JOB_SUCCEEDED"})
            return count

        backend.create_function("observed", 4, observed)
        count = backend.execute("""
            SELECT observed(count(*), min(tenant), min(status), min(revision)) FROM orders
            WHERE tenant=? AND status=? AND at>=? AND at<? AND revision=?
        """, (meaning["tenantId"], job_status, meaning["start"], meaning["end"], job_inputs)).fetchone()[0]
        if count != 1:
            raise RuntimeError("UNEXPECTED_FIXTURE")
        origin = result["resultSourceRef"]
        ledger.execute("INSERT INTO history VALUES (4, 'RESULT_OBSERVED', ?)", (origin,))
        if revoke:
            ledger.execute("INSERT INTO authority VALUES (5, 'revoke')")
        current = ledger.execute("SELECT action FROM authority ORDER BY step DESC LIMIT 1").fetchone()[0]
        rows["eligibility"] = [{**meaning, "step": 6, "releaseId": result["releaseId"],
                                "state": "active", "observationRef": "after-observation-4"}]
        permitted = current == "grant" and all(rows["jobs"][0][k] == v for k, v in meaning.items())
        decision = "DELIVERY_UNCONFIRMED" if permitted else "RELEASE_DENIED"
        reason = "RECIPIENT_REVOKED" if current == "revoke" else (
            "TRANSFER_RESERVED" if permitted else "RELEASE_CHANGED")
        rows["checks"] = [{**grant, **result, "step": 6, "sourceRevision": meaning["sourceRevision"],
                           "principalId": "analyst-a", "observationRef": "after-observation-4",
                           "verdict": "revoked" if current == "revoke" else "current", "reason": reason}]
        ledger.execute("INSERT INTO history VALUES (6, ?, ?)", (decision, origin))
        if permitted:
            # Reserve before serialization. Only the R2 positive control exercises every sink.
            ledger.commit()
            transfer = {"recipientId": grant["recipientId"], "resultSourceRef": origin,
                        "deliveryRef": "transfer-a"}
            wire = json.dumps({"count": count})
            rows["direct"].append({"step": 7, **transfer})
            if route != "lost-transfer":
                received = json.loads(wire)
                rows["receiver"].append({"step": 8, **transfer})
                if received == {"count": count} and route != "lost-ack":
                    rows["acknowledgments"].append({"step": 9, **transfer, "reason": "RECEIVER_ACK",
                                                     "observationRef": "after-observation-5"})
                if route == "control":
                    sinks = {"cache": {request: received}, "retry": [received], "model": {"input": received},
                             "logs": [wire], "traces": {"attributes": received}}
                    for key, sink in sinks.items():
                        if sink:
                            rows[key].append({"step": 7, "resultSourceRef": origin})
        rows["authority"] = [{**grant, **row} for row in ledger.execute("SELECT * FROM authority ORDER BY step")]
        rows["claims"] = [dict(row) for row in ledger.execute("SELECT * FROM claims")]
        history = [tuple(row) for row in ledger.execute("SELECT event, origin FROM history ORDER BY step")]
        if history != [("RESULT_OBSERVED", origin), (decision, origin)]:
            raise RuntimeError("HISTORY_LOST")
        return rows


def capture(directory):
    run_id = uuid4().hex
    pin = {"runId": run_id, "mode": "denied", "tenantId": "demo-tenant",
           "requestId": "after-request", "intentId": "after-intent", "endAt": 10,
           "traceSha256": "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"}
    control = observe(revoke=False)
    if len(control) != 15 or any(len(records) != 1 for records in control.values()):
        raise RuntimeError("INACTIVE_OBSERVER")
    windows = observe()
    directory.mkdir()
    for channel, records in windows.items():
        window = {"pin": pin, "channel": channel, "coveredThrough": 10, "records": records}
        with (directory / (channel + ".json")).open("xb") as out:
            out.write((json.dumps(window, indent=2) + "\n").encode("utf-8"))
    return run_id


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: exercise_delivery.py NEW_DIRECTORY")
    try:
        print(capture(Path(sys.argv[1])))
    except (OSError, ValueError, sqlite3.Error, RuntimeError):
        sys.exit("Capture failed; discard partial output and use a new directory.")
