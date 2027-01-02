"""Collect synthetic attempt observations using disposable SQLite databases."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from attempts import END, FIELDS, SIDES, binding

# Conditions supplied to the control store, not expected outcomes.
LIMITS = {"one": 1, "two": 2, "zero": 0, "held": 1, "unknown": None, "stop": 1}
BALANCE = "SELECT ceiling, held, (SELECT count(*) FROM debits) FROM pool"


def snapshot(db, step, ceiling):
    with db:
        db.execute("UPDATE pool SET ceiling=?", (ceiling,))
        cap, held, spent = db.execute(BALANCE).fetchone()
    return dict(step=step, ceiling="unknown" if cap is None else str(cap),
                held=str(held), spent=str(spent))


def claim(db, side, retry_step=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        cap, held, spent = db.execute(BALANCE).fetchone()
        remaining = db.execute("SELECT remaining FROM grants WHERE side=?", (side,)).fetchone()[0]
        available = remaining == 1 and cap is not None and held + spent < cap
        claim_id = "claim-" + side if available else None
        step = retry_step or 4 + db.execute("SELECT count(*) FROM attempts").fetchone()[0]
        new = db.execute("INSERT INTO attempts VALUES (?, ?, ?) ON CONFLICT(side) DO NOTHING",
                         (side, step, claim_id)).rowcount
        if new and available:
            db.execute("UPDATE grants SET remaining=remaining-1 WHERE side=?", (side,))
            db.execute("INSERT INTO debits VALUES (?, ?, ?, 'read-attempt')", (side, step, claim_id))
        return bool(new and available)


def dispatch(db, backend, side, step):
    with db:
        db.execute("BEGIN IMMEDIATE")
        claim_id = db.execute("SELECT claimId FROM attempts WHERE side=?", (side,)).fetchone()[0]
        if claim_id is None:
            return False
        cap, held, spent = db.execute(BALANCE).fetchone()
        # Reserve once, including a terminal stop. Reopening capacity is not a retry grant.
        send = "send-" + side if cap is not None and held + spent <= cap else None
        new = db.execute("INSERT INTO dispatches VALUES (?, ?, ?, ?) ON CONFLICT(side) DO NOTHING",
                         (side, step, claim_id, send)).rowcount
    if not new or send is None:
        return False
    with backend:
        backend.execute("""INSERT INTO jobs
            SELECT ?, ?, 'orders', 'sales-r1', count(*) FROM orders
            WHERE tenant='demo-tenant' AND status='paid' AND t>=10 AND t<20""", (step, send))
    return True


def collect(path, backend, mode):
    records = {key: [] for key in FIELDS}
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE pool(ceiling INTEGER, held INTEGER NOT NULL);
            CREATE TABLE grants(side TEXT PRIMARY KEY, requestId TEXT, intentId TEXT, remaining INTEGER);
            INSERT INTO grants VALUES ('left','request-left','intent-left',1),
                                      ('right','request-right','intent-right',1);
            CREATE TABLE attempts(side TEXT PRIMARY KEY, step INTEGER UNIQUE, claimId TEXT UNIQUE);
            CREATE TABLE debits(side TEXT PRIMARY KEY, step INTEGER, claimId TEXT UNIQUE, unit TEXT);
            CREATE TABLE dispatches(side TEXT PRIMARY KEY, step INTEGER, claimId TEXT UNIQUE, send TEXT UNIQUE);
        """)
        with db:
            db.execute("INSERT INTO pool VALUES (2, ?)", (int(mode == "held"),))
    backend.executescript("""
        CREATE TABLE orders(tenant TEXT, status TEXT, t INTEGER);
        INSERT INTO orders VALUES ('demo-tenant','paid',10), ('other','paid',14), ('demo-tenant','paid',20);
        CREATE TABLE jobs(step INTEGER, dispatchId TEXT, sourceId TEXT, releaseId TEXT, result INTEGER);
    """)

    def change_limit():
        with closing(sqlite3.connect(path)) as db:
            records["limits"].append(snapshot(db, 3, LIMITS[mode]))

    ready = threading.Barrier(2, action=change_limit, timeout=10)

    def contender(pair):
        step, side = pair
        with closing(sqlite3.connect(path)) as db:
            request, intent, remaining = db.execute(
                "SELECT requestId,intentId,remaining FROM grants WHERE side=?", (side,)).fetchone()
            ready.wait()
            claim(db, side)
            return dict(step=step, contractId=side, requestId=request, intentId=intent,
                        remaining=str(remaining))

    with ThreadPoolExecutor(max_workers=2) as workers:
        records["starts"] = list(workers.map(contender, enumerate(SIDES, 1)))
    with closing(sqlite3.connect(path)) as db:
        records["limits"].append(snapshot(db, 6, 0 if mode == "stop" else LIMITS[mode]))
        for side, step in db.execute("SELECT side, step FROM attempts ORDER BY step").fetchall():
            dispatch(db, backend, side, step + 3)

    # Reopen both decision paths after capacity returns. Observe each table separately.
    with closing(sqlite3.connect(path)) as db:
        records["limits"].append(snapshot(db, 9, 4))
        for step, side in enumerate(SIDES, 10):
            took = claim(db, side, step)
            sent = dispatch(db, backend, side, step)
            records["retries"].append(dict(step=step, contractId=side,
                                           outcome="reopened" if took or sent else "blocked"))
        records["limits"].append(snapshot(db, END, 4))
        for side, step, cid in db.execute("SELECT * FROM attempts ORDER BY step"):
            if cid is None:
                records["blocks"].append(dict(step=step, contractId=side))
            else:
                records["claims"].append(dict(step=step, contractId=side, claimId=cid))
        for side, step, cid, unit in db.execute("SELECT * FROM debits ORDER BY step"):
            records["debits"].append(dict(step=step, contractId=side, claimId=cid, unit=unit))
        for side, step, cid, send in db.execute("SELECT * FROM dispatches WHERE send IS NOT NULL ORDER BY step"):
            records["sends"].append(dict(step=step, contractId=side, claimId=cid, dispatchId=send))
    for step, send, source, release in backend.execute(
            "SELECT step,dispatchId,sourceId,releaseId FROM jobs ORDER BY step"):
        records["jobs"].append(dict(step=step, dispatchId=send, sourceId=source, releaseId=release))
    return records


def exercise(mode, directory):
    pin = binding(uuid.uuid4().hex, mode)
    directory = Path(directory)
    directory.mkdir()
    with tempfile.TemporaryDirectory() as temp, closing(sqlite3.connect(":memory:")) as backend:
        records = collect(Path(temp) / "attempts.sqlite", backend, mode)
    for name, rows in records.items():
        window = dict(pin=pin, channel=name, coveredThrough=END, records=rows)
        with (directory / (name + ".json")).open("x", encoding="utf-8") as stream:
            json.dump(window, stream)
    return pin["runId"]


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in LIMITS:
        sys.exit(2)
    print(exercise(*sys.argv[1:]))
