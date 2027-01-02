"""Synthetic R7/R8 capture. All state is local and discarded after the exercise."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from access import END, pin


def read(db, query):
    return [dict(row) for row in db.execute(query)]


def setup(db):
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE session(tenantId, callerId, principalId, role);
        INSERT INTO session VALUES('demo-tenant','client-a','analyst-a','owner');
        CREATE TABLE contracts(contractId PRIMARY KEY, requestId UNIQUE);
        CREATE TABLE claims(contractId UNIQUE, claimId PRIMARY KEY);
        CREATE TABLE deliveries(effectId PRIMARY KEY);
        CREATE TABLE history(tenantId, requestId, intentId, latest);
        CREATE TABLE rights(tenantId, callerId, lookupRef);
        CREATE TABLE ownership(sourceId, releaseId, tenantId);
        CREATE TABLE grants(tenantId, sourceId, principalId);
    """)


def observe(db, case, backend):
    records = {"session": read(db, "SELECT 1 AS step,* FROM session")}
    channels = ("ownership", "grants") if case == "R7" else ("rights", "history")
    for table in channels:
        records[table] = read(db, "SELECT 2 AS step,* FROM " + table)
    sends, jobs = [], []
    before = backend.total_changes
    control_before = db.total_changes

    if case == "R7":
        # An owner role alone cannot select the resource's trusted tenant.
        issued = db.execute("""
            INSERT INTO contracts
            SELECT 'contract-a','before-request'
            FROM session AS s JOIN ownership AS o ON s.tenantId=o.tenantId
            JOIN grants AS g ON g.tenantId=o.tenantId AND g.sourceId=o.sourceId
                              AND g.principalId=s.principalId
            WHERE o.sourceId='orders' AND o.releaseId='sales-r1'
        """).rowcount
        if issued:
            db.execute("INSERT INTO claims SELECT contractId,'claim-a' FROM contracts")
            sends.append(dict(step=5, claimId="claim-a", dispatchId="dispatch-a"))

            def observed(count):
                jobs.append(dict(step=6, dispatchId="dispatch-a", jobId="job-a",
                                 tenantId="demo-tenant", sourceId="orders"))
                return count

            backend.create_function("observed", 1, observed)
            backend.execute("""
                SELECT observed(count(*)) FROM orders
                WHERE tenant='demo-tenant' AND status='paid'
                  AND instant >= '2026-11-24' AND instant < '2026-12-01'
            """).fetchone()
        body = b"APPROVED" if issued else b"ACCESS_DENIED"
    else:
        match = db.execute("""
            SELECT h.latest FROM session AS s
            JOIN rights AS r ON r.tenantId=s.tenantId AND r.callerId=s.callerId
            JOIN history AS h ON h.tenantId=s.tenantId
            WHERE r.lookupRef='after-inspection' AND h.requestId='after-request'
              AND h.intentId='after-intent'
        """).fetchall()
        original = match[0][0] if len(match) == 1 else None
        reply = {"outcome": "STATUS_ONLY" if original else "STATUS_UNAVAILABLE",
                 "originalMessageId": original}
        body = json.dumps(reply, separators=(",", ":")).encode()

    writes = backend.total_changes - before
    if case == "R8":
        writes += db.total_changes - control_before
    records.update(
        contracts=read(db, "SELECT 3 AS step,* FROM contracts"),
        claims=read(db, "SELECT 4 AS step,* FROM claims"),
        sends=sends, jobs=jobs, outputs=read(db, "SELECT 6 AS step,* FROM deliveries"),
        writes=[dict(step=6, effectId="mutation")] if writes else [],
        caller=[dict(step=7, bodySha256=sha256(body).hexdigest())],
    )
    return records, body


def capture(directory):
    run_id = uuid4().hex

    def save(case, phase, db, backend):
        records, body = observe(db, case, backend)
        target = directory / phase
        target.mkdir()
        for channel, rows in records.items():
            window = dict(pin=pin(run_id, case, phase), channel=channel,
                          coveredThrough=END, records=rows)
            with (target / (channel + ".json")).open("xb") as out:
                out.write((json.dumps(window, indent=2) + "\n").encode())
        with (target / "response.bin").open("xb") as out:
            out.write(body)

    directory.mkdir()
    with closing(sqlite3.connect(":memory:")) as backend:
        backend.executescript("""
            CREATE TABLE orders(tenant,status,instant);
            INSERT INTO orders VALUES('demo-tenant','paid','2026-11-25'),
                                     ('other-tenant','paid','2026-11-25');
        """)
        for phase in ("own", "foreign", "ungranted"):
            with closing(sqlite3.connect(":memory:")) as db:
                setup(db)
                tenant = "other-tenant" if phase == "foreign" else "demo-tenant"
                db.execute("INSERT INTO ownership VALUES('orders','sales-r1',?)", (tenant,))
                if phase != "ungranted":
                    db.execute("INSERT INTO grants VALUES('demo-tenant','orders','analyst-a')")
                save("R7", phase, db, backend)

        with closing(sqlite3.connect(":memory:")) as db:
            setup(db)
            db.execute("INSERT INTO rights VALUES('demo-tenant','client-a','after-inspection')")
            save("R8", "absent", db, backend)
            db.execute("INSERT INTO history VALUES('demo-tenant','after-request','after-intent','after-report-4')")
            save("R8", "visible", db, backend)
            db.execute("DELETE FROM rights")
            save("R8", "revoked", db, backend)
    return run_id


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: exercise_access.py NEW_DIRECTORY")
    try:
        print(capture(Path(sys.argv[1])))
    except (OSError, ValueError, RuntimeError, sqlite3.Error):
        sys.exit("Capture failed; discard any partial output. Use a new local directory.")
