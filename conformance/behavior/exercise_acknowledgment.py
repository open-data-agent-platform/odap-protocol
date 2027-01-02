"""Capture a disposable R6 experiment or one of its two loss controls."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from sqlite3 import Error as DatabaseError
import sys
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from exercise_delivery import observe


def write(path, value):
    raw = (json.dumps(value, indent=2) + "\n").encode("utf-8")
    with path.open("xb") as stream:
        stream.write(raw)
    return sha256(raw).hexdigest()


def history(windows):
    trace = json.loads((HERE.parents[1] / "examples" / "revoked-before-delivery.json").read_bytes())
    trace["queries"] = []
    reservation = trace["reports"][3]
    check = windows["checks"][0]
    transfer = windows["direct"][0]
    reservation["receipt"].update(event="DELIVERY_UNCONFIRMED", reason=check["reason"],
                                  observationRef=check["observationRef"], gaps=["receiver-unknown"],
                                  deliveryRef=transfer["deliveryRef"])
    if windows["acknowledgments"]:
        ack = windows["acknowledgments"][0]
        report = deepcopy(reservation)
        report.update(messageId="after-report-5", sequence=5, previousReportId=reservation["messageId"])
        report["receipt"].update(id="after-receipt-5", reportId=report["messageId"], sequence=5,
                                 previousReceiptId=reservation["receipt"]["id"], observer="reporter",
                                 event="DELIVERED", reason=ack["reason"], observationRef=ack["observationRef"],
                                 deliveryRef=ack["deliveryRef"], recordedAt="2026-12-01T09:05:00Z", gaps=[])
        trace["reports"].append(report)
    return trace


def capture(route, directory):
    if route not in ("confirmed", "lost-ack", "lost-transfer"):
        raise ValueError
    directory.mkdir()
    control = observe(revoke=False)
    if len(control) != 15 or any(len(rows) != 1 for rows in control.values()):
        raise RuntimeError("inactive observer")
    rows = observe(revoke=False, route=route)
    if len(rows["direct"]) != 1:
        raise RuntimeError("unexpected transfer count")
    run_id = uuid4().hex
    pin = dict(runId=run_id, mode="confirmed" if route == "confirmed" else "unconfirmed",
               tenantId="demo-tenant", requestId="after-request", intentId="after-intent",
               endAt=10, traceSha256=write(directory / "trace.json", history(rows)))
    for channel, records in rows.items():
        write(directory / (channel + ".json"), dict(channel=channel, coveredThrough=10, pin=pin, records=records))
    return run_id


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Supply confirmed, lost-ack or lost-transfer and one new directory.")
    try:
        print(capture(sys.argv[1], Path(sys.argv[2])))
    except (ValueError, OSError, RuntimeError, DatabaseError):
        sys.exit("Capture failed; discard partial files and use a new directory.")
