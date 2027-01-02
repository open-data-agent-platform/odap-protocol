"""F1-F8 self-check for the published draft examples. No network or Gateway."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trace_review as reader

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = {
    "claim": "24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed",
    "delivery": "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a",
}


def sample(name):
    raw = (ROOT / "examples" / f"revoked-before-{name}.json").read_bytes()
    if sha256(raw).hexdigest() != EXAMPLES[name]:
        raise ValueError("published example changed")
    return raw


def scope(prefix):
    # Test controls are independent of the submitted message.
    actors = dict(callerId="client-a", principalId="analyst-a", agentId="agent-a",
                  delegationRef="delegation-a", audienceId="reader-a", recipientId="team-a")
    return dict(tenantId="demo-tenant", requestId=prefix + "-request", intentId=prefix + "-intent", actors=actors)


def change(raw, edit):
    doc = reader.decode(raw)
    edit(doc)
    return json.dumps(doc, separators=(",", ":")).encode()


def run():
    schema = reader.validator((ROOT / "schemas" / "read-trace.schema.json").read_bytes())
    first, second = sample("claim"), sample("delivery")
    before, after = scope("before"), scope("after")
    cases = []

    def check(case, raw, control, expected, *, accepted=None, events=None):
        result = reader.review(raw, control, schema, accepted)
        ok = result["status"] == expected and all(result[k] == reader.UNKNOWN
                                                  for k in ("origin", "execution", "delivery"))
        if expected in {"LINKED", "DUPLICATE"}:
            ok = ok and result["structure"] == result["localLinks"] == "VERIFIED"
        if events is not None:
            doc = reader.decode(raw)
            ok = ok and doc["decision"]["decision"] == "allow"
            ok = ok and [r["receipt"]["event"] for r in doc["reports"]] == events
        if case == "F5":
            ok = ok and result["structure"] == "VERIFIED" and result["localLinks"] == "CONTRADICTED"
        cases.append(dict(case=case, expected=expected, observed=result, passed=ok))
        return ok

    linked = check("F1", first, before, "LINKED", events=["CLAIM_BLOCKED"])
    check("F2", second, after, "LINKED",
          events=["CLAIMED", "DISPATCH_UNCONFIRMED", "RESULT_OBSERVED", "RELEASE_DENIED"])
    duplicate = first.replace(b'{', b'{"tenantId":"demo-tenant",', 1)
    check("F3", duplicate, before, "INVALID_MESSAGE")
    check("F4", change(first, lambda d: d["requiredExtensions"].append("unknown-feature")), before, "UNSUPPORTED")
    check("F5", change(first, lambda d: d["contract"]["scope"].update(recipientId="team-b")),
          before, "REFERENCE_CONFLICT")
    check("F6", change(second, lambda d: d["reports"].pop(0)), after, "HISTORY_GAP")
    check("F7", change(first, lambda d: d["reports"][0]["receipt"].update(event="DELIVERED", observer="reporter")),
          before, "INVALID_TRANSITION")
    check("F8", first, before, "DUPLICATE", accepted=first if linked else None)
    return dict(versions=reader.VERSIONS, kind="file-self-check", cases=cases,
                passed=len(cases) == 8 and all(c["passed"] for c in cases))


if __name__ == "__main__":
    try:
        report = run()
    except (OSError, ImportError, ValueError) as exc:
        print(json.dumps({"error": type(exc).__name__, "passed": False,
                          "hint": "Check requirements.txt and the unmodified LF schema and examples."}))
        sys.exit(2)
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["passed"] else 1)
