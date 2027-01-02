"""Produce one file-exercise reply with the bundled reader, not an independent review."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "receiver"))
import check
sys.path.insert(0, str(HERE.parent / "python"))
import trace_review

SCHEMA = HERE.parents[1] / "schemas" / "read-trace.schema.json"


def pinned(path, expected):
    raw = check.read(path)
    check.require(check.digest(raw) == expected)
    return raw


def respond(packet, control, direction, run, batch, control_sha256, output):
    check.require(not output.resolve().is_relative_to(packet.resolve()))
    index = check.intake(packet, control, SCHEMA, direction, run, batch, control_sha256)
    # Recheck the actual bytes passed to the reader, not just the earlier inventory.
    scopes = check.decode(pinned(control, control_sha256))["scopes"]
    schema = trace_review.validator(pinned(SCHEMA, check.TRACE_SCHEMA))
    files = {case: pinned(packet / (case + ".json"), entry["sha256"]) for case, entry in index.items()}
    rows, accepted = [], {}
    for case, entry in index.items():
        prior = entry["prior"]
        if prior and prior not in accepted:
            continue
        result = trace_review.review(files[case], scopes[case], schema, accepted.get(prior))
        rows.append(dict(entry, result=result))
        if result["status"] == "LINKED" and result["structure"] == result["localLinks"] == "VERIFIED":
            accepted[case] = files[case]
    reply = dict(batch=batch, rows=rows, ambiguity=None)
    raw = (json.dumps(reply, separators=(",", ":")) + "\n").encode("utf-8")
    with output.open("xb") as stream:
        stream.write(raw)
    return dict(status="WRITTEN" if len(rows) == len(index) else "INCOMPLETE",
                count=len(rows), replySha256=check.digest(raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("control", type=Path)
    parser.add_argument("direction", choices=("a-to-b", "b-to-a"))
    parser.add_argument("run")
    parser.add_argument("batch")
    parser.add_argument("control_sha256")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        report = respond(**vars(args))
    except (OSError, ValueError, RecursionError, ImportError):
        print(json.dumps(dict(status="REJECTED")))
        return 2
    print(json.dumps(report))
    return 0 if report["status"] == "WRITTEN" else 1


if __name__ == "__main__":
    sys.exit(main())
