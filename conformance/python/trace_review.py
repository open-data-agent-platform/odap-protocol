"""Local file checks for the Governed Read draft. Not an authorization service."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json

SCHEMA_HASH = "d9f87a00a8e4154f57cd1bdcc4bcc53af379cd13d11c419571c24fb4b49d9f13"
VERSIONS = {"coreVersion": "1.0-draft.1", "profileVersion": "governed-read:0.1-draft.1",
            "bindingVersion": "json-file:0.1-draft.1"}
LIMIT = 1_048_576
UNKNOWN = "INSUFFICIENT_EVIDENCE"


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def number(text):
    value = Decimal(text)
    if not value.is_finite():
        raise ValueError("invalid number")
    # Only small integers occur in this version. Do not round to binary floats.
    if 0 <= value <= 64 and value == value.to_integral_value():
        return int(value)
    return value


def decode(raw):
    if len(raw) > LIMIT:
        raise ValueError("file too large")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=number,
                       parse_float=number, parse_int=number)
    # Strict re-encoding catches unpaired surrogate escapes, including in keys.
    json.dumps(value, ensure_ascii=False, default=str).encode("utf-8")
    return value


def validator(schema):
    from jsonschema import Draft202012Validator

    if sha256(schema).hexdigest() != SCHEMA_HASH:
        raise ValueError("wrong schema")
    return Draft202012Validator(json.loads(schema))


def valid_shape(doc, schema):
    if not schema.is_valid(doc):
        return False
    # Python's regex $ also matches before a final LF. The ID alphabet does not.
    stack = [doc]
    while stack:
        item = stack.pop()
        if isinstance(item, str) and item.endswith("\n"):
            return False
        if isinstance(item, dict):
            stack.extend(item.values())
        if isinstance(item, list):
            stack.extend(item)
    release, contract = doc["release"], doc["contract"]
    times = [release["start"], release["end"], doc["decision"]["checkedAt"]]
    times.extend(report["receipt"]["recordedAt"] for report in doc["reports"])
    if contract:
        times.extend([contract["validFrom"], contract["expiresAt"]])
    for timestamp in times:
        datetime.fromisoformat(timestamp)
    return True


def linkage(doc):
    request, decision, release = doc["request"], doc["decision"], doc["release"]
    contract, reports, queries = doc["contract"], doc["reports"], doc["queries"]
    conflict = "REFERENCE_CONFLICT"
    if (request["messageId"] == doc["requestId"] or decision["inReplyTo"] != request["messageId"]
            or release["start"] >= release["end"]):
        return conflict
    if decision["decision"] == "allow":
        action = request["action"]
        if (not contract or contract["decisionId"] != decision["messageId"]
                or contract["id"] != decision["contractId"] or action["releaseId"] != release["id"]
                or any(action[k] != release[k] for k in ("target", "status"))
                or any(contract[k] != decision[k] for k in ("issuerId", "policyRevision"))
                or any(contract[k] != request[k] for k in ("action", "scope"))
                or not contract["validFrom"] <= decision["checkedAt"] < contract["expiresAt"]):
            return conflict
    elif contract or decision["contractId"] is not None or reports:
        return conflict

    # A slot is constrained by both its own identity and the next record's links.
    slots = {0: (None, None)}
    previous = 0
    time = decision["checkedAt"]
    for report in reports:
        receipt = report["receipt"]
        n = report["sequence"]
        if (n <= previous or receipt["sequence"] != n or time > receipt["recordedAt"]
                or report["inReplyTo"] != decision["messageId"] or receipt["reportId"] != report["messageId"]
                or receipt["contractId"] != contract["id"] or receipt["releaseId"] != release["id"]
                or receipt["decisionId"] != decision["messageId"]):
            return conflict
        link = report["previousReportId"], receipt["previousReceiptId"]
        if slots.setdefault(n - 1, link) != link or (n > 1 and None in link):
            return conflict
        slots[n] = report["messageId"], receipt["id"]
        previous, time = n, receipt["recordedAt"]
    pointers = [m["messageId"] for m in (request, decision, *queries)]
    pointers.extend(msg for i, (msg, _) in slots.items() if i)
    if len(set(pointers)) != len(pointers) or len({pair[1] for pair in slots.values()}) != len(slots):
        return conflict

    latest = slots[previous][0] if previous else decision["messageId"]
    for query in queries:
        lost = query["intentId"] is None and query["stage"] == "claim" and query["lostClaimAck"]
        target = latest if query["outcome"] == "STATUS_ONLY" else None
        if (query["inReplyTo"] != request["messageId"] or query["originalMessageId"] != target
                or (not lost and query["intentId"] != doc["intentId"])):
            return conflict
    return "HISTORY_GAP" if previous != len(reports) else None


def legal(reports):
    """Read the event stream as a prefix, retaining cancellation and refusal."""
    outcomes = {"JOB_FAILED", "JOB_CANCELLED", "RESULT_OBSERVED", "RESULT_UNOBSERVED"}
    sending = outcomes | {"CANCEL_REQUESTED", "JOB_ACCEPTED"}
    next_events = {
        "CLAIM_UNKNOWN": {"CLAIM_FOUND", "CLAIM_EXCLUDED"},
        "CLAIMED": {"DISPATCH_BLOCKED", "DISPATCH_UNCONFIRMED"},
        "CLAIM_FOUND": sending,
        "DISPATCH_UNCONFIRMED": sending,
        "JOB_ACCEPTED": outcomes | {"CANCEL_REQUESTED"},
        "RESULT_OBSERVED": {"RELEASE_DENIED", "DELIVERY_UNCONFIRMED"},
        "RESULT_UNOBSERVED": {"RELEASE_DENIED", "RESULT_RECOVERED"},
        "RESULT_RECOVERED": {"RELEASE_DENIED", "DELIVERY_UNCONFIRMED"},
        "DELIVERY_UNCONFIRMED": {"DELIVERED"},
    }
    allowed = {"CLAIMED", "CLAIM_BLOCKED", "CLAIM_UNKNOWN"}
    executor = allowed | next_events["CLAIMED"] | {"CANCEL_REQUESTED"}
    blocked = set()
    for report in reports:
        receipt = report["receipt"]
        event = receipt["event"]
        role = "executor" if event in executor else "reporter"
        if event in {"RELEASE_DENIED", "DELIVERY_UNCONFIRMED"}:
            role = "discloser"
        if event not in allowed or event in blocked or role != receipt["observer"]:
            return False
        if event in {"CANCEL_REQUESTED", "RELEASE_DENIED"}:
            blocked.update([event, "DELIVERY_UNCONFIRMED"])
        else:
            allowed = next_events.get(event, set())
    return True


def parse(raw, schema):
    try:
        doc = decode(raw)
        if (not isinstance(doc, dict) or not all(isinstance(doc.get(k), str) for k in VERSIONS)
                or not isinstance(doc.get("requiredExtensions"), list)):
            raise ValueError("missing header")
        if doc["requiredExtensions"] or any(doc[k] != v for k, v in VERSIONS.items()):
            return "UNSUPPORTED", None
        if not valid_shape(doc, schema):
            raise ValueError("bad shape")
    except (ValueError, InvalidOperation, RecursionError):
        return "INVALID_MESSAGE", None
    return None, doc


def review(raw, authorized, schema, accepted=None):
    result = dict(structure=UNKNOWN, localLinks=UNKNOWN, origin=UNKNOWN, execution=UNKNOWN, delivery=UNKNOWN)
    error, doc = parse(raw, schema)
    if error:
        return dict(result, status=error, structure="CONTRADICTED" if error == "INVALID_MESSAGE" else UNKNOWN)

    result["structure"] = "VERIFIED"
    scope = {k: doc[k] for k in ("tenantId", "requestId", "intentId")}
    if authorized != dict(scope, actors=doc["request"]["scope"]):
        return dict(result, status="ACCESS_DENIED")
    issue = linkage(doc)
    if issue == "REFERENCE_CONFLICT":
        return dict(result, status=issue, localLinks="CONTRADICTED")
    if accepted is not None:
        # A stored prefix must stand on its own before comparing values or accepting a suffix.
        error, old = parse(accepted, schema)
        if error or linkage(old) or not legal(old["reports"]):
            return dict(result, status="REFERENCE_CONFLICT")
        projection = dict(doc, **{k: doc[k][:len(old[k])] for k in ("reports", "queries")})
        if projection != old:
            return dict(result, status="REFERENCE_CONFLICT")
        if old == doc:
            return dict(result, status="DUPLICATE", localLinks="VERIFIED")
    if issue:
        return dict(result, status=issue)
    status = "LINKED" if legal(doc["reports"]) else "INVALID_TRANSITION"
    return dict(result, status=status, localLinks="VERIFIED")
