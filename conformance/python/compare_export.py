"""Compare an unchanged synthetic Gateway export with the draft JSON file binding."""
from hashlib import sha256
import json
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as controls
import trace_review as reader

# Only report known field names, never identifiers, definitions or row data.
NATIVE_KEYS = frozenset("""
definition expiry paid providerExecution reapproved recovery refused replacement
revised revoked rows stale synthetic version
""".split())


COUNT_PROFILE = "odap.gateway.local.postgresql-read-evidence.v1"
COUNT_KEYS = frozenset("""
profile tenantId requestId intentId monetaryCost release contract definition
action source claim observation failure cancellation receipts
""".split())


def count_findings(doc, schema):
    """Recognize only the synthetic pending-count exercise, not general native evidence."""
    if (not isinstance(doc, dict) or doc.keys() != COUNT_KEYS
            or doc["profile"] != COUNT_PROFILE or doc["monetaryCost"] != "unpriced"
            or (doc["tenantId"], doc["requestId"], doc["intentId"]) !=
               ("T1", "monthly-count", "monthly-claim")
            or any(doc[k] is not None for k in ("observation", "failure", "cancellation"))
            or not isinstance(doc["receipts"], list) or len(doc["receipts"]) != 1):
        raise ValueError("unexpected capture")
    release, contract, receipt = doc["release"], doc["contract"], doc["receipts"][0]
    definition, action = doc["definition"], doc["action"]
    expected = {
        "release": "definitionDigest id owner schemaVersion sourceRevision state tenantId",
        "contract": ("actionDigest actionType agentId authority expiresAt id policyRevision principalId "
                     "reservationId schemaVersion semanticReleaseId sourceRevision state target tenantId"),
        "definition": "filters measure metricId profile sourceRevision table target tenantId",
        "action": "metricId parameters profile target",
        "claim": "budgetId claimedAt principalId statementDigest",
        "source": "connectionDigest id ownerId relation roleName target",
        "receipts": "contractId id intentId outcome reason recordedAt schemaVersion semanticReleaseId tenantId",
    }
    for key, names in expected.items():
        item = receipt if key == "receipts" else doc[key]
        if not isinstance(item, dict) or item.keys() != set(names.split()):
            raise ValueError("unexpected capture layout")

    params = action["parameters"]
    if (definition["profile"] != "odap.postgresql-metric.v1"
            or definition["measure"] != {"aggregate": "COUNT_ROWS"}
            or action["profile"] != "odap.metric-read.v1"
            or not isinstance(params, dict) or params.get("flag") is not True
            or params.get("month") != "2026-11-01" or len(params) != 2
            or any(v["metricId"] != "monthly_active_cards" for v in (definition, action))
            or any(v["target"] != "card_month" for v in (definition, action, contract, doc["source"]))):
        raise ValueError("unexpected metric")
    if (any(v["tenantId"] != doc["tenantId"] for v in (definition, release, contract, receipt))
            or release["state"] != "released" or release["id"] != "active-release-v1"
            or any(v["sourceRevision"] != "active-source-v1" for v in (definition, release, contract))
            or doc["source"]["id"] != "active-source-v1" or doc["source"]["ownerId"] != release["owner"]
            or contract["state"] != "authorized" or contract["agentId"] != "active-agent"
            or contract["principalId"] != "google:active-reader"
            or doc["claim"]["principalId"] != contract["principalId"]
            or contract["authority"] != {"mode": "human", "reference": doc["requestId"]}
            or not isinstance(contract["id"], str) or not contract["id"].strip()
            or receipt["contractId"] != contract["id"]
            or any(v["semanticReleaseId"] != release["id"] for v in (receipt, contract))
            or receipt["intentId"] != doc["intentId"] or receipt["id"] != "pg-pending-monthly-claim"
            or receipt["outcome"] != "pending" or receipt["recordedAt"] != doc["claim"]["claimedAt"]
            or receipt["reason"] != "postgresql_claimed_observation_required"):
        raise ValueError("unexpected count links")

    # Detect shape gaps without aliasing a native receipt to a Protocol event.
    defs = schema.schema["$defs"]
    shared = sorted(doc.keys() & schema.schema["properties"].keys())
    return {
        "sharedRootKeys": shared,
        "shapeConflicts": [k for k in shared if not schema.evolve(
            schema=schema.schema["properties"][k]).is_valid(doc[k])],
        "missingObjectKeys": {k: sorted(set(defs[k]["required"]) - doc[k].keys())
                              for k in ("release", "contract")},
        "missingScopeKeys": sorted(set(defs["scope"]["required"]) - contract.keys()),
        "operationOnly": {"definition.measure.aggregate": "COUNT_ROWS"},
        "caseGaps": {"F1": "NO_BLOCKED_CLAIM_HISTORY", "F2": "NO_RESULT_OR_RELEASE_HISTORY",
                     "F5": "NO_RECIPIENT_LINK"},
        "nativeVerification": "REQUIRED_SEPARATELY",
        "execution": reader.UNKNOWN,
        "delivery": reader.UNKNOWN,
    }


def compare(raw, digest, *, monthly_count=False):
    if sha256(raw).hexdigest() != digest:
        raise ValueError("digest mismatch")
    doc = reader.decode(raw)
    schema = reader.validator((controls.ROOT / "schemas" / "read-trace.schema.json").read_bytes())
    if monthly_count:
        findings = count_findings(doc, schema)
        source_format = COUNT_PROFILE
    else:
        if (not isinstance(doc, dict) or doc.keys() != NATIVE_KEYS
                or doc["version"] != "paid-orders-review-2" or doc["synthetic"] is not True
                or doc["providerExecution"] is not False):
            raise ValueError("not the supported synthetic export envelope")
        findings = {}
        source_format = doc["version"]
    cases = controls.run()
    if not cases["passed"]:
        raise ValueError("file control mismatch")

    # B-01 only: no inferred role, caller, permission, or cross-format mapping.
    error, _ = reader.parse(raw, schema)
    return {
        "kind": "native-envelope-comparison",
        "inputSha256": digest,
        "sourceFormat": source_format,
        **findings,
        "target": reader.VERSIONS,
        "direction": "gateway-export-to-json-file",
        "fileControls": {case["case"]: case["observed"]["status"] for case in cases["cases"]},
        "nativeParse": error or "STRUCTURE_ONLY",
        "missingRequiredRootKeys": sorted(set(schema.schema["required"]) - doc.keys()),
        "unmappedRootKeys": sorted(doc),
        "mappingApplied": False,
        "behavior": "NOT_TESTED",
        "origin": reader.UNKNOWN,
        "independentInterop": "NOT_TESTED",
    }


def main(args):
    try:
        monthly_count = args[:1] == ["--monthly-count"]
        name, digest = args[1:] if monthly_count else args
        path = Path(name)
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError("expected a regular file")
        with path.open("rb") as source:
            raw = source.read(reader.LIMIT + 1)
        result = compare(raw, digest, monthly_count=monthly_count)
    except (ValueError, ImportError, OSError, RecursionError, ArithmeticError):
        print(json.dumps({"kind": "native-envelope-comparison", "error": "CHECK_INPUT_OR_CONTROLS"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["nativeParse"] == "STRUCTURE_ONLY" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
