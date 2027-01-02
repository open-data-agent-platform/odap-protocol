"""Compare an unmodified synthetic paid-orders rerun with the JSON file binding."""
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


def compare(raw, digest):
    if sha256(raw).hexdigest() != digest:
        raise ValueError("digest mismatch")
    doc = reader.decode(raw)
    if (not isinstance(doc, dict) or doc.keys() != NATIVE_KEYS
            or doc["version"] != "paid-orders-review-2" or doc["synthetic"] is not True
            or doc["providerExecution"] is not False):
        raise ValueError("not the supported synthetic export envelope")

    schema = reader.validator((controls.ROOT / "schemas" / "read-trace.schema.json").read_bytes())
    cases = controls.run()
    if not cases["passed"]:
        raise ValueError("file control mismatch")

    # B-01 only: no inferred role, caller, permission, or cross-format mapping.
    error, _ = reader.parse(raw, schema)
    return {
        "kind": "native-envelope-comparison",
        "inputSha256": digest,
        "sourceFormat": doc["version"],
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
        name, digest = args
        path = Path(name)
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError("expected a regular file")
        with path.open("rb") as source:
            raw = source.read(reader.LIMIT + 1)
        result = compare(raw, digest)
    except (ValueError, ImportError, OSError, RecursionError, ArithmeticError):
        print(json.dumps({"kind": "native-envelope-comparison", "error": "CHECK_INPUT_OR_CONTROLS"}))
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["nativeParse"] == "STRUCTURE_ONLY" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
