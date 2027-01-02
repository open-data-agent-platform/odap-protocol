"""R3 rehearsal: two overlapping processes followed by a fresh process, all local."""

from contextlib import closing
import json
from multiprocessing import get_context
from multiprocessing.connection import wait
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4


def contender(path, pipe):
    lane, claim, dispatch = (uuid4().hex for _ in range(3))
    with closing(pipe), closing(sqlite3.connect(path, timeout=10, isolation_level=None)) as db:
        contract, authority, eligibility = db.execute("""
            SELECT contractId, authorityRef,
              CASE WHEN NOT active THEN 'revoked' WHEN claimId IS NOT NULL THEN 'spent' ELSE 'ready' END
            FROM grants LEFT JOIN claims USING (contractId)
        """).fetchone()
        pipe.send({"lane": lane, "contractId": contract, "authorityRef": authority, "eligibility": eligibility})
        stop_after_claim = pipe.recv()
        # A preflight cannot grant access. Recheck and contend in one durable statement.
        claimed = db.execute("""
            INSERT INTO claims SELECT contractId, ?, ? FROM grants
            WHERE contractId=? AND authorityRef=? AND active=1
            ON CONFLICT(contractId) DO NOTHING
        """, (lane, claim, contract, authority)).rowcount
        result = "blocked"
        if claimed == 1:
            result = "stopped"
            if not stop_after_claim:
                reserved = db.execute("""
                    INSERT INTO reservations SELECT claimId, ? FROM claims JOIN grants USING (contractId)
                    WHERE claimId=? AND lane=? AND active=1
                """, (dispatch, claim, lane)).rowcount
                if reserved == 1:
                    pipe.send({"lane": lane, "claimId": claim, "dispatchId": dispatch})
                    result = "sent"
        pipe.send({"lane": lane, "result": result})


def run_round(path, mode, rows, backend, retry=False):
    ctx = get_context("spawn")
    processes, pending = [], {}
    try:
        for _ in range(1 if retry else 2):
            parent, child = ctx.Pipe()
            process = ctx.Process(target=contender, args=(path, child))
            try:
                process.start()
            finally:
                child.close()
            processes.append((process, parent))
        for _, pipe in processes:
            if not pipe.poll(20):
                raise RuntimeError("START_TIMEOUT")
            start = pipe.recv()
            pending[pipe] = start["lane"]
            rows["starts"].append({**start, "step": 6 if retry else len(rows["starts"]) + 1})

        if not retry:
            # Both initial workers are now waiting. Only here may the authority change.
            with closing(sqlite3.connect(path, isolation_level=None)) as gate:
                if mode == "revoked":
                    gate.execute("UPDATE grants SET active=0")
                contract, authority, active = gate.execute("SELECT * FROM grants").fetchone()
                rows["barrier"].append({"step": 3, "contractId": contract, "authorityRef": authority,
                                        "state": "active" if active else "revoked"})
        for pipe in pending:
            pipe.send(mode == "after-claim" and not retry)

        while pending:
            ready = wait(list(pending), timeout=20)
            if not ready:
                raise RuntimeError("FINISH_TIMEOUT")
            for pipe in ready:
                message = pipe.recv()
                if message["lane"] != pending[pipe]:
                    raise RuntimeError("WRONG_LANE")
                if "dispatchId" in message:
                    step = 7 if retry else 3 + len(rows["sends"])
                    rows["sends"].append({**message, "step": step})
                    count = backend.execute("""
                        SELECT count(*) FROM orders WHERE tenant='demo-tenant' AND status='paid'
                        AND at>='2026-11-24T00:00:00Z' AND at<'2026-12-01T00:00:00Z'
                    """).fetchone()[0]
                    if count != 1:
                        raise RuntimeError("BACKEND_CONTROL")
                    rows["jobs"].append({"step": step, "dispatchId": message["dispatchId"],
                                         "sourceId": "orders", "releaseId": "sales-r1"})
                else:
                    rows["finishes"].append({**message, "step": 7 if retry else 4 + len(rows["finishes"])})
                    del pending[pipe]
        for process, _ in processes:
            process.join(20)
            if process.exitcode != 0:
                raise RuntimeError("INCOMPLETE_WORKER")
    finally:
        for process, pipe in processes:
            pipe.close()
            if process.is_alive():
                process.terminate()
            process.join()
            process.close()


def inventory(path):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return ([dict(row) for row in db.execute("SELECT * FROM claims ORDER BY claimId")],
                [tuple(row) for row in db.execute("SELECT * FROM reservations ORDER BY claimId")])


def observe(mode):
    if mode not in ("healthy", "revoked", "after-claim"):
        raise ValueError
    rows = {k: [] for k in ("barrier", "starts", "finishes", "claims", "sends", "jobs")}
    with TemporaryDirectory() as tmp, closing(sqlite3.connect(":memory:")) as backend:
        path = Path(tmp) / "ledger.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                CREATE TABLE grants(contractId TEXT PRIMARY KEY, authorityRef TEXT, active INTEGER);
                CREATE TABLE claims(contractId TEXT PRIMARY KEY, lane TEXT, claimId TEXT UNIQUE);
                CREATE TABLE reservations(claimId TEXT PRIMARY KEY, dispatchId TEXT UNIQUE);
                INSERT INTO grants VALUES ('after-contract','after-grant',1);
            """)
        backend.executescript("""
            CREATE TABLE orders(tenant TEXT, status TEXT, at TEXT);
            INSERT INTO orders VALUES ('demo-tenant','paid','2026-11-24T00:00:00Z'),
                ('other','paid','2026-11-25T00:00:00Z'), ('demo-tenant','open','2026-11-26T00:00:00Z'),
                ('demo-tenant','paid','2026-12-01T00:00:00Z');
        """)
        run_round(path, mode, rows, backend)
        claims, reservations = inventory(path)
        # All connections to the ledger have closed. The retry must not alter either table.
        run_round(path, mode, rows, backend, retry=True)
        if (claims, reservations) != inventory(path):
            raise RuntimeError("LEDGER_CHANGED")
        if reservations != sorted((r["claimId"], r["dispatchId"]) for r in rows["sends"]):
            raise RuntimeError("DISPATCH_GAP")
        rows["claims"] = [{**row, "step": 3 + i} for i, row in enumerate(claims)]
    return rows


def capture(mode, directory):
    run_id = uuid4().hex
    pin = {"runId": run_id, "mode": mode, "tenantId": "demo-tenant",
           "requestId": "after-request", "intentId": "after-intent", "endAt": 7,
           "traceSha256": "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"}
    directory.mkdir()
    for channel, records in observe(mode).items():
        window = {"pin": pin, "channel": channel, "coveredThrough": 7, "records": records}
        with (directory / (channel + ".json")).open("xb") as out:
            out.write((json.dumps(window, indent=2) + "\n").encode("utf-8"))
    return run_id


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("healthy", "revoked", "after-claim"):
        sys.exit("Usage: exercise_contention.py healthy|revoked|after-claim NEW_DIRECTORY")
    try:
        print(capture(sys.argv[1], Path(sys.argv[2])))
    except (OSError, EOFError, ValueError, sqlite3.Error, RuntimeError):
        sys.exit("Capture incomplete. Do not use partial evidence. Use a fresh local directory.")
