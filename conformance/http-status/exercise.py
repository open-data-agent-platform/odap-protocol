"""Compare the draft HTTP application responses with the original R8 controls, offline."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inspect_status as model
sys.path.insert(0, str(HERE.parent / "behavior"))
import access


def setup():
    raw = access.F2.read_bytes()
    if sha256(raw).hexdigest() != access.F2_SHA:
        raise ValueError("expected the original synthetic F2")
    trace = json.loads(raw)
    query = dict(trace["queries"][0])
    del query["outcome"], query["originalMessageId"]
    query.update(coreVersion=trace["coreVersion"], profileVersion=trace["profileVersion"],
                 bindingVersion="http-status:0.1-draft.1", requiredExtensions=[],
                 tenantId=trace["tenantId"], requestId=trace["requestId"])
    # The controller, not the submitted query, fixes the trusted scope and record.
    actors = ("client-a", "analyst-a", "agent-a", "delegation-a", "reader-a", "team-a")
    record = model.Record("demo-tenant", "demo-tenant", actors, "after-request", "after-message",
                          "after-intent", trace["reports"][-1]["messageId"])
    used = frozenset(item["messageId"] for item in [trace["request"], trace["decision"], *trace["reports"]])
    view = model.Snapshot("demo-tenant", actors, "after-inspection", True, (record,), {}, used)
    return query, view


def compare(receive):
    query, view = setup()
    seen = {query["messageId"]: query}
    snapshots = [replace(view, records=()), replace(view, prior=seen),
                 replace(view, prior=seen, permitted=False)]
    body = model.encode(query)
    findings = []
    for phase, snapshot in zip(access.PHASES["R8"], snapshots, strict=True):
        reads = []

        def current():
            reads.append(True)
            return snapshot

        status, headers, raw = receive(body, current)
        expected = access.expected("R8", phase)[1]
        ok = (reads and status == 200 and headers == (("Content-Type", "application/json"),
              ("Cache-Control", "no-store")) and raw == expected)
        findings.append(dict(phase=phase, matches=bool(ok)))
    return dict(binding=query["bindingVersion"], phases=findings, matched=all(r["matches"] for r in findings),
                transportTested=False, businessEffectsMeasured=False, independentReview=None)


if __name__ == "__main__":
    try:
        report = compare(model.inspect_status)
    except (OSError, ValueError, KeyError, TypeError):
        print(json.dumps({"status": "NO_COMPARISON"}))
        sys.exit(2)
    print(json.dumps(report))
    sys.exit(0 if report["matched"] else 1)
