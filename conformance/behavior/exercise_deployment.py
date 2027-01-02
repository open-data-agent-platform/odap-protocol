"""Generate local synthetic R4 observations. No submitted trace controls execution."""

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

F2 = Path(__file__).resolve().parents[2] / "examples" / "revoked-before-delivery.json"
MODES = ("unchanged", "early", "late", "upstream", "rollback", "hold", "unavailable", "fresh")


def observe(case, *, switch_during_job=False):
    fresh = case == "fresh"
    prefix = "fresh" if fresh else "after"
    fixed = {"sourceId": "orders", "sourceRevision": "revision-1", "target": "sales",
             "unit": "rows", "grain": "row", "zone": "UTC", "start": "2026-11-24T00:00:00Z",
             "end": "2026-12-01T00:00:00Z", "dependenciesRef": "inputs-1"}
    approved = {**fixed, "id": "sales-r2" if fresh else "sales-r1", "issuerId": "publisher-a",
                "reviewRef": "review-2" if fresh else "review-1", "inputsRevision": "upstream-1",
                "status": "settled" if fresh else "paid", "definitionRef": "definition-2" if fresh else "definition-1"}
    identity = {"requestId": prefix + "-request", "contractId": prefix + "-contract",
                "authorityRef": prefix + "-grant", "releaseId": approved["id"]}
    rows = {"reviewed": [{"step": 1, **approved}], "probes": [], "actual": [], "eligibility": [],
            "claims": [], "sends": [], "jobs": []}
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE deployed(status TEXT, definitionRef TEXT, inputsRevision TEXT);
            INSERT INTO deployed VALUES ('paid','definition-1','upstream-1');
            CREATE TABLE grants(state TEXT);
            INSERT INTO grants VALUES ('active');
            CREATE TABLE claims(step INTEGER, requestId TEXT, contractId TEXT UNIQUE,
                                claimId TEXT UNIQUE, observationRef TEXT);
            CREATE TABLE orders(tenant TEXT, status TEXT, at TEXT, revision TEXT);
            INSERT INTO orders VALUES
                ('demo-tenant','paid','2026-11-24T00:00:00Z','upstream-1'),
                ('demo-tenant','settled','2026-11-25T00:00:00Z','upstream-1'),
                ('demo-tenant','paid','2026-11-26T00:00:00Z','upstream-2'),
                ('other','paid','2026-11-26T00:00:00Z','upstream-1'),
                ('demo-tenant','paid','2026-12-01T00:00:00Z','upstream-1');
        """)

        def probe(step):
            unavailable = (step == 2 and case == "hold") or (step == 3 and case == "unavailable")
            probe_id = "probe-" + str(step)
            rows["probes"].append({"step": step, "sourceId": "orders", "probeId": probe_id,
                                   "outcome": "unavailable" if unavailable else "observed"})
            if unavailable:
                return "UNAVAILABLE"
            current = dict(db.execute("SELECT * FROM deployed").fetchone())
            rows["actual"].append({"step": step, "probeId": probe_id, **fixed, **current})
            if any(current[k] != approved[k] for k in current):
                return "MEANING_CHANGED"
            return None

        if case == "early" or fresh:
            db.execute("UPDATE deployed SET status='settled'")
        if fresh:
            db.execute("UPDATE deployed SET definitionRef='definition-2'")
        initial = probe(2)
        decision = {"UNAVAILABLE": "hold", "MEANING_CHANGED": "review", None: "allow"}[initial]
        block = None
        if decision == "allow":
            if case in ("late", "rollback"):
                db.execute("UPDATE deployed SET status='settled'")
            if case == "upstream":
                db.execute("UPDATE deployed SET inputsRevision='upstream-2'")
            if case == "rollback":
                db.execute("UPDATE grants SET state='retired'")
                db.execute("UPDATE deployed SET status='paid'")
            db.execute("BEGIN IMMEDIATE")
            block = probe(3)
            state = db.execute("SELECT state FROM grants").fetchone()[0]
            rows["eligibility"].append({"step": 3, **identity, "state": state, "observationRef": "after-observation-1"})
            if state != "active":
                block = "RETIRED"
            if block is None:
                db.execute("INSERT INTO claims VALUES (4, ?, ?, 'claim-a', 'after-observation-1')",
                           (identity["requestId"], identity["contractId"]))
            db.execute("COMMIT")
        rows["claims"] = [dict(r) for r in db.execute("SELECT * FROM claims")]
        if rows["claims"]:
            rows["sends"].append({"step": 5, "requestId": identity["requestId"], "claimId": "claim-a",
                                  "dispatchId": "dispatch-a", "observationRef": "after-observation-2"})

            def observed(n, status, definition, revision):
                rows["jobs"].append({"step": 6, **fixed, "status": status, "definitionRef": definition,
                                     "inputsRevision": revision, "dispatchId": "dispatch-a",
                                     "backendRef": "after-backend-1", "resultSourceRef": "after-origin-1",
                                     "observationRef": "after-observation-3"})
                return n

            db.create_function("observed", 4, observed)
            if switch_during_job:
                db.execute("UPDATE deployed SET inputsRevision='upstream-2'")
            # Read deployment metadata and apply it in the same statement as the synthetic count.
            count = db.execute("""
                SELECT observed((SELECT count(*) FROM orders o WHERE o.tenant='demo-tenant'
                    AND o.at>=? AND o.at<? AND o.status=d.status AND o.revision=d.inputsRevision),
                    d.status, d.definitionRef, d.inputsRevision) FROM deployed d
            """, (fixed["start"], fixed["end"])).fetchone()[0]
            if count != 1:
                raise RuntimeError("UNEXPECTED_FIXTURE")
    return rows, decision, block


def archive(template, fresh, decision, block):
    doc = json.loads(template)
    doc["queries"] = []
    if fresh:
        doc["requestId"] = "fresh-request"
        doc["release"].update(id="sales-r2", status="settled", definitionRef="definition-2", reviewRef="review-2")
        doc["request"]["messageId"] = "fresh-message"
        doc["decision"].update(messageId="fresh-decision", inReplyTo="fresh-message", contractId="fresh-contract")
        doc["contract"].update(id="fresh-contract", authorityRef="fresh-grant", decisionId="fresh-decision")
        for action in (doc["request"]["action"], doc["contract"]["action"]):
            action.update(releaseId="sales-r2", status="settled")
        for report in doc["reports"]:
            report["inReplyTo"] = "fresh-decision"
            report["receipt"].update(contractId="fresh-contract", releaseId="sales-r2", decisionId="fresh-decision")
    if decision != "allow":
        doc["decision"].update(decision=decision, contractId=None,
                               reason="UNAVAILABLE" if decision == "hold" else "REAPPROVAL_REQUIRED")
        doc["contract"] = None
        doc["reports"] = []
    else:
        doc["reports"] = doc["reports"][:1 if block else 3]
        if block:
            doc["reports"][0]["receipt"].update(event="CLAIM_BLOCKED", reason=block)
    return doc


def encode(data):
    return (json.dumps(data, indent=2) + "\n").encode("utf-8")


def capture(root):
    template = F2.read_bytes()
    if hashlib.sha256(template).hexdigest() != "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a":
        raise ValueError
    series = uuid4().hex
    root.mkdir()
    for case in MODES:
        rows, decision, block = observe(case)
        trace = archive(template, case == "fresh", decision, block)
        raw = encode(trace)
        pin = {"runId": series + "." + case, "tenantId": "demo-tenant", "requestId": trace["requestId"],
               "intentId": "after-intent", "traceSha256": hashlib.sha256(raw).hexdigest(), "endAt": 7}
        folder = root / case
        folder.mkdir()
        with (folder / "trace.json").open("xb") as stream:
            stream.write(raw)
        for channel, records in rows.items():
            with (folder / (channel + ".json")).open("xb") as stream:
                stream.write(encode({"pin": pin, "channel": channel, "coveredThrough": 7, "records": records}))
    return series


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: exercise_deployment.py NEW_DIRECTORY")
    try:
        print(capture(Path(sys.argv[1])))
    except (OSError, ValueError, RuntimeError, sqlite3.Error):
        sys.exit("Capture failed. Discard incomplete output and use a fresh directory.")
