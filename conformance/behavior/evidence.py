"""CP-07 review of the pinned F2 trace and separately retained R2 windows."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "python"))
import delivery
import revocation
import run as files
import trace_review as reader

VERSION = "f2-evidence-review:0.1-draft.1"
EXECUTION = {"reviewed", "claims", "sends", "jobs"}
DELIVERY = {"authority", "eligibility", "checks", *delivery.SINKS}
CHANNELS = sorted(EXECUTION | DELIVERY)
HEX = re.compile("[0-9a-f]{64}")


def capture(directory):
    """Create controls only for a fresh local exercise, never for submitted logs."""
    import exercise_delivery

    import sqlite3

    try:
        run_id = exercise_delivery.capture(directory)
    except sqlite3.Error:
        raise ValueError from None
    pins = {key: sha256(revocation.read_local(directory / (key + ".json"))).hexdigest()
            for key in CHANNELS}
    index = dict(version=VERSION, runId=run_id, traceSha256=delivery.DIGEST, windows=pins)
    raw = (json.dumps(index, indent=2) + "\n").encode()
    with (directory / "index.json").open("xb") as out:
        out.write(raw)
    return {"runId": run_id, "indexSha256": sha256(raw).hexdigest(), "synthetic": True}


def inventory(run_id, path, pin):
    raw = revocation.read_local(path)
    if sha256(raw).hexdigest() != pin or not revocation.IDENTIFIER.fullmatch(run_id):
        raise ValueError
    doc = reader.decode(raw)
    if (not isinstance(doc, dict) or set(doc) != {"version", "runId", "traceSha256", "windows"}
            or doc["version"] != VERSION or doc["runId"] != run_id
            or doc["traceSha256"] != delivery.DIGEST):
        raise ValueError
    pins = doc["windows"]
    if (not isinstance(pins, dict) or set(pins) != set(CHANNELS)
            or any(v is not None and (not isinstance(v, str) or not HEX.fullmatch(v))
                   for v in pins.values())):
        raise ValueError
    return pins


def observations(run_id, directory, pins):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError
    rejected = {}
    # The R2 reader takes paths. Give it only the exact bytes checked here.
    with TemporaryDirectory() as tmp:
        for key in CHANNELS:
            name = key + ".json"
            if pins[key] is None:
                rejected[key] = "NO_RETAINED_DIGEST"
                continue
            try:
                raw = revocation.read_local(directory / name)
            except (OSError, ValueError):
                rejected[key] = "UNREADABLE_WINDOW"
                continue
            if sha256(raw).hexdigest() != pins[key]:
                rejected[key] = "DIGEST_MISMATCH"
                continue
            (Path(tmp) / name).write_bytes(raw)
        result, code = delivery.compare(run_id, Path(tmp))
    if code == 2 or set(result["counts"]) != set(CHANNELS):
        raise ValueError
    result["gaps"].update(rejected)
    return result


def dimension(observed, channels):
    conflicts = {k: v for k, v in observed["contradictions"].items() if k in channels}
    gaps = {k: v for k, v in observed["gaps"].items() if k in channels}
    comparison = "CONTRADICTED" if conflicts else reader.UNKNOWN if gaps else "MATCHED"
    # Compare the assertion against observations. A match is not proof of truth.
    return {"finding": "CONTRADICTED" if conflicts else reader.UNKNOWN,
            "comparison": comparison, "contradictions": conflicts, "gaps": gaps,
            "counts": {k: observed["counts"][k] for k in sorted(channels)}}


def review(run_id, directory, index, pin):
    raw = files.sample("delivery")
    schema = reader.validator((files.ROOT / "schemas" / "read-trace.schema.json").read_bytes())
    local = reader.review(raw, files.scope("after"), schema)
    if local["status"] != "LINKED" or sha256(raw).hexdigest() != delivery.DIGEST:
        raise ValueError
    windows = observations(run_id, directory, inventory(run_id, index, pin))
    return {
        "version": VERSION, "target": reader.VERSIONS, "case": "F2/R2",
        "traceSha256": delivery.DIGEST, "indexSha256": pin,
        "scope": "SUPPLIED_OBSERVATIONS_ONLY", "independentReview": None,
        "structure": {"finding": local["structure"], "basis": "B-01"},
        "localLinks": {"finding": local["localLinks"], "basis": "B-02_LOCAL"},
        "origin": {"finding": local["origin"], "basis": "NO_ISSUER_AUTHENTICATION"},
        "execution": {"basis": "REVIEW_TO_ORIGINAL_JOB", **dimension(windows, EXECUTION)},
        "delivery": {"basis": "REFUSAL_AND_OUTPUT_WINDOWS", **dimension(windows, DELIVERY)},
    }


def main(args):
    try:
        if len(args) == 2 and args[0] == "exercise":
            print(json.dumps(capture(Path(args[1]))))
            return 0
        run_id, directory, index, pin = args
        result = review(run_id, Path(directory), Path(index), pin)
    except (OSError, ImportError, ValueError, ArithmeticError, RecursionError, RuntimeError):
        print(json.dumps({"version": VERSION, "status": "NOT_COMPARED"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if all(result[k]["comparison"] == "MATCHED" for k in ("execution", "delivery")) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
