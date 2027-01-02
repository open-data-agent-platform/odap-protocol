"""In-process model for the proposed Inspector binding. No listener or identity provider."""
from dataclasses import dataclass
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
SPEC = json.loads((ROOT / "bindings/http-status/openapi.json").read_bytes())
OP = SPEC["paths"]["/odap/status"]["post"]
MEDIA = "application/json"
SCHEMA = OP["requestBody"]["content"][MEDIA]["schema"]
REQUEST = Draft202012Validator(SCHEMA)
IDENTIFIER = Draft202012Validator(SCHEMA["properties"]["requestId"])
VERSIONS = ("coreVersion", "profileVersion", "bindingVersion")


@dataclass(frozen=True)
class Record:
    """Previously trusted local index row, never constructed from the query."""
    resource_tenant: str
    tenant: str
    actors: tuple
    request: str
    message: str
    intent: str
    latest: str


@dataclass(frozen=True)
class Snapshot:
    """One consistent inspection instant, provided by the synthetic controller."""
    tenant: str
    actors: tuple
    lookup_ref: str
    permitted: bool
    records: tuple[Record, ...]
    # Original decoded queries keyed by message ID inside the verified tenant.
    prior: dict
    other_message_ids: frozenset


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def reject(_):
    raise ValueError("invalid number")


def valid_strings(value):
    if isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, list):
        for item in value:
            valid_strings(item)
    elif isinstance(value, dict):
        for key, item in value.items():
            valid_strings(key)
            valid_strings(item)


def encode(body):
    return json.dumps(body, separators=(",", ":"), allow_nan=False).encode("utf-8")


def response(status, **body):
    return status, (("Content-Type", MEDIA), ("Cache-Control", "no-store")), encode(body)


def reference(query, view):
    if (not isinstance(view, Snapshot) or view.permitted is not True
            or len(view.actors) != 6 or not all(IDENTIFIER.is_valid(actor) for actor in view.actors)
            or view.tenant != query["tenantId"] or view.lookup_ref != query["lookupRef"]):
        return None
    message = query["messageId"]
    if (message == query["inReplyTo"] or message in view.other_message_ids
            or (message in view.prior and view.prior[message] != query)):
        return None
    # Establish uniqueness within the authorized scope; do not pick the first row.
    candidates = [r for r in view.records
                  if r.tenant == r.resource_tenant == view.tenant and r.actors == view.actors
                  and r.request == query["requestId"]
                  and (query["intentId"] is None or r.intent == query["intentId"])]
    if len(candidates) != 1:
        return None
    row = candidates[0]
    if (row.message != query["inReplyTo"] or not IDENTIFIER.is_valid(row.intent)
            or not IDENTIFIER.is_valid(row.latest) or row.latest == message):
        return None
    return row.latest


def inspect_status(raw, current, *, media=MEDIA, coded=False):
    """After authenticated routing only. current() supplies a fresh trusted snapshot or None."""
    if coded or media.lower() != MEDIA:
        return response(415, code="UNSUPPORTED")
    if len(raw) > 4096:
        return response(413, code="INVALID_MESSAGE")
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject)
        valid_strings(doc)
    except (ValueError, RecursionError):
        return response(400, code="INVALID_MESSAGE")
    if (not isinstance(doc, dict) or not all(isinstance(doc.get(k), str) for k in VERSIONS)
            or not isinstance(doc.get("requiredExtensions"), list)):
        return response(400, code="INVALID_MESSAGE")
    if doc["requiredExtensions"] or any(doc[k] != SCHEMA["properties"][k]["const"] for k in VERSIONS):
        return response(422, code="UNSUPPORTED")
    if not REQUEST.is_valid(doc):
        return response(400, code="INVALID_MESSAGE")

    # No stored reply is consulted. A repeat is another inspection, not a dispatch.
    ref = reference(doc, current())
    if ref is None:
        return response(200, outcome="STATUS_UNAVAILABLE", originalMessageId=None)
    return response(200, outcome="STATUS_ONLY", originalMessageId=ref)
