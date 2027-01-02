"""Synthetic R5 exercise. No network, configured database or business query."""

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

F2 = Path(__file__).resolve().parents[2] / "examples" / "revoked-before-delivery.json"


def write(path, value):
    raw = (json.dumps(value, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return sha256(raw).hexdigest()


def submit(path, attempt, step, observed, backend):
    key = attempt["tenantId"], attempt["intentId"]
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS pending(
            tenant, intent, original, claim, dispatch, PRIMARY KEY(tenant, intent))""")
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT original, dispatch FROM pending WHERE tenant=? AND intent=?", key).fetchone()
        if prior:
            return prior
        if attempt["decision"]["decision"] != "allow":
            raise ValueError("no pending attempt")
        request = attempt["requestId"]
        claim, dispatch = uuid4().hex, uuid4().hex
        db.execute("INSERT INTO pending VALUES (?,?,?,?,?)", (*key, request, claim, dispatch))

    observed["claims"].append(dict(step=step, requestId=request,
                                   contractId=attempt["contract"]["id"], claimId=claim))
    observed["sends"].append(dict(step=step + 1, requestId=request, claimId=claim, dispatchId=dispatch))
    with backend:
        backend.execute("INSERT INTO inbox VALUES (?)", (dispatch,))
    # The backend accepted the send. The executor never receives its acknowledgment.
    raise TimeoutError("synthetic lost acknowledgment")


def exercise(directory, *, late=True):
    directory.mkdir()
    original = json.loads(F2.read_bytes())
    original.update(reports=original["reports"][:2], queries=[])
    retry = json.loads(F2.read_bytes())
    retry.update(requestId="retry-request", contract=None, reports=[], queries=[])
    retry["request"]["messageId"] = "retry-message"
    retry["decision"].update(messageId="retry-decision", inReplyTo="retry-message",
                             decision="hold", reason="UNAVAILABLE", contractId=None,
                             checkedAt="2026-12-01T09:03:00Z")

    run_id = uuid4().hex
    observed = {key: [] for key in ("claims", "sends", "jobs", "recovery")}
    with TemporaryDirectory() as temp, closing(sqlite3.connect(":memory:")) as backend:
        path = Path(temp) / "executor.db"
        backend.execute("CREATE TABLE inbox(dispatch)")
        backend.execute("CREATE TABLE jobs(dispatch, job)")
        try:
            submit(path, original, 1, observed, backend)
        except TimeoutError:
            lost = observed["sends"][0]["dispatchId"]
        else:
            raise ValueError("expected lost acknowledgment")

        for step in range(4, 10):
            if step == (6 if late else 4):
                with backend:
                    backend.execute("INSERT INTO jobs SELECT dispatch, ? FROM inbox", (uuid4().hex,))
                for dispatch, job in backend.execute("SELECT dispatch, job FROM jobs"):
                    observed["jobs"].append(dict(step=step, dispatchId=dispatch, jobId=job))
            if step == 5:
                # Reopen the durable ledger. Only a matched pending intent permits lookup here.
                first, target = submit(path, retry, step, observed, backend)
            if step in (7, 9) or (step == 5 and late):
                for (job,) in backend.execute("SELECT job FROM jobs WHERE dispatch=?", (target,)):
                    observed["recovery"].append(dict(step=step, requestId=retry["requestId"],
                                                     originalRequestId=first, dispatchId=target, jobId=job))

    pin = dict(runId=run_id, lostDispatchId=lost, lostAt=3, retryAt=5, endAt=9,
               tenantId=original["tenantId"], intentId=original["intentId"],
               originalSha256=write(directory / "original.json", original),
               retrySha256=write(directory / "retry.json", retry))
    for name, records in observed.items():
        write(directory / (name + ".json"), dict(channel=name, pin=pin, coveredThrough=9, records=records))
    return run_id, lost


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Supply one new output directory.")
    try:
        run, dispatch = exercise(Path(sys.argv[1]))
    except (OSError, ValueError, sqlite3.Error):
        sys.exit("Exercise failed. Use a fresh directory; discard any partial capture.")
    print(json.dumps(dict(runId=run, lostDispatchId=dispatch)))
