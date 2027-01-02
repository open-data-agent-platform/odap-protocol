"""Local R1 rehearsal. No service, persisted database or input trace drives SQL."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4


def observe(*, revoke=True):
    grant = {"requestId": "before-request", "principalId": "analyst-a",
             "authorityRef": "before-grant", "contractId": "before-contract",
             "issuerId": "authority-a"}
    claim_id, dispatch_id = "claim-a", "dispatch-a"
    ref = "before-observation-1"
    sends, jobs = [], []
    with closing(sqlite3.connect(":memory:")) as ledger, closing(sqlite3.connect(":memory:")) as backend:
        ledger.row_factory = sqlite3.Row
        ledger.executescript("""
            CREATE TABLE authority(step INTEGER PRIMARY KEY, action TEXT NOT NULL);
            CREATE TABLE claims(step INTEGER, requestId TEXT, contractId TEXT UNIQUE,
                                claimId TEXT PRIMARY KEY, observationRef TEXT);
            INSERT INTO authority VALUES (1, 'approve');
        """)
        backend.executescript("CREATE TABLE sample(n INTEGER); INSERT INTO sample VALUES (1);")

        def observed(value):
            jobs.append({"step": 123, "dispatchId": dispatch_id, "jobId": "job-a"})
            return value

        backend.create_function("observed", 1, observed)
        if revoke:
            ledger.execute("INSERT INTO authority VALUES (61, 'revoke')")
        # Only one grant exists in this isolated run. Recheck and claim in one statement.
        claimed = ledger.execute("""
            INSERT INTO claims SELECT 121, ?, ?, ?, ?
            WHERE (SELECT action FROM authority ORDER BY step DESC LIMIT 1) = 'approve'
        """, (grant["requestId"], grant["contractId"], claim_id, ref)).rowcount == 1
        check = {**grant, "step": 121, "stage": "claim", "observationRef": ref,
                 "verdict": "current" if claimed else "revoked",
                 "reason": "CURRENT_GRANT" if claimed else "ACCESS_REVOKED"}
        if claimed:
            sends.append({"step": 122, "requestId": grant["requestId"],
                          "claimId": claim_id, "dispatchId": dispatch_id})
            backend.execute("SELECT observed(count(*)) FROM sample").fetchone()
        return {
            "authority": [{**grant, **row} for row in ledger.execute("SELECT * FROM authority ORDER BY step")],
            "checks": [check],
            "claims": [dict(row) for row in ledger.execute("SELECT * FROM claims ORDER BY step")],
            "sends": sends, "jobs": jobs,
        }


def capture(directory):
    run_id = uuid4().hex
    pin = {"runId": run_id, "phase": "before-claim", "tenantId": "demo-tenant",
           "requestId": "before-request", "intentId": "before-intent", "endAt": 181,
           "traceSha256": "24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed"}
    # A separate run without revocation must actually reach the observed database.
    control = observe(revoke=False)
    if any(len(control[k]) != 1 for k in ("claims", "sends", "jobs")):
        raise RuntimeError("INACTIVE_OBSERVER")
    records = observe()
    directory.mkdir()
    for channel, rows in records.items():
        window = {"pin": pin, "channel": channel, "coveredThrough": 181, "records": rows}
        with (directory / (channel + ".json")).open("xb") as out:
            out.write((json.dumps(window, indent=2) + "\n").encode("utf-8"))
    return run_id


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: exercise.py NEW_DIRECTORY")
    try:
        print(capture(Path(sys.argv[1])))
    except (OSError, ValueError, sqlite3.Error, RuntimeError):
        sys.exit("Capture failed; discard any partial output. Use a new local directory.")
