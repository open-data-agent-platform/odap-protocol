"""Coordinate a synthetic two-way file exercise. Never run participant code."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import stat
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DIRECTIONS = ("a-to-b", "b-to-a")
FORMAT = "odap-file-exercise:0.1-draft.1"
VERSIONS = dict(coreVersion="1.0-draft.1", profileVersion="governed-read:0.1-draft.1",
                bindingVersion="json-file:0.1-draft.1")
SCHEMA = "d9f87a00a8e4154f57cd1bdcc4bcc53af379cd13d11c419571c24fb4b49d9f13"
CLAIM = "24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed"
DELIVERY = "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"
VERIFIED, UNKNOWN, CONFLICT = "VERIFIED", "INSUFFICIENT_EVIDENCE", "CONTRADICTED"


def digest(raw):
    return sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate member")
    return result


def directory(path):
    if not stat.S_ISDIR(path.lstat().st_mode) or path.is_junction():
        raise ValueError("not a plain directory")


def read(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 1048576:
        raise ValueError("not a bounded single file")
    return path.read_bytes()


def traces():
    first = read(ROOT / "examples/revoked-before-claim.json")
    second = read(ROOT / "examples/revoked-before-delivery.json")
    schema = read(ROOT / "schemas/read-trace.schema.json")
    if (digest(first), digest(second), digest(schema)) != (CLAIM, DELIVERY, SCHEMA):
        raise ValueError("changed draft inputs")
    # F3 must stay raw: a parser could silently discard the repeated member.
    duplicate = first.replace(b'"tenantId":', b'"tenantId":"ignored","tenantId":', 1)
    extension, scope, gap, sequence = map(json.loads, (first, first, second, first))
    extension["requiredExtensions"].append("unknown-feature")
    scope["contract"]["scope"]["recipientId"] = "team-b"
    gap["reports"].pop(0)
    sequence["reports"][0]["receipt"].update(event="DELIVERED", observer="reporter")
    return dict(F1=first, F2=second, F3=duplicate, F4=encode(extension),
                F5=encode(scope), F6=encode(gap), F7=encode(sequence), F8=first)


def context(case):
    prefix = "after" if case in ("F2", "F6") else "before"
    actors = dict(callerId="client-a", principalId="analyst-a", agentId="agent-a",
                  delegationRef="delegation-a", audienceId="reader-a", recipientId="team-a")
    return dict(tenantId="demo-tenant", requestId=prefix + "-request", intentId=prefix + "-intent", actors=actors)


def materials(run):
    if not re.fullmatch("[0-9a-f]{32}", run):
        raise ValueError("invalid round")
    cases = traces()
    inputs = [dict(id=k, sha256=digest(raw), prior="F1" if k == "F8" else None) for k, raw in cases.items()]
    files, pins = {}, {}
    for direction in DIRECTIONS:
        manifest = encode(dict(format=FORMAT, run=run, direction=direction, inputs=inputs, **VERSIONS))
        batch = digest(manifest)
        control = encode(dict(run=run, direction=direction, batch=batch, schemaSha256=SCHEMA,
                              scopes={case: context(case) for case in cases}))
        pins[direction] = dict(batch=batch, controlSha256=digest(control))
        files[direction + ".control.json"] = control
        files[direction + "/manifest.json"] = manifest
        for name, raw in cases.items():
            files[direction + "/" + name + ".json"] = raw
    return files, pins, inputs


def prepare(root):
    run = secrets.token_hex(16)
    files, pins, _ = materials(run)
    root.mkdir(mode=0o700)
    for direction in DIRECTIONS:
        (root / direction).mkdir(mode=0o700)
    for name, data in files.items():
        with (root / name).open("xb") as stream:
            stream.write(data)
    return dict(format=FORMAT, run=run, pins=pins)


def expected(case):
    status, shape, links = {
        "F1": ("LINKED", VERIFIED, VERIFIED), "F2": ("LINKED", VERIFIED, VERIFIED),
        "F3": ("INVALID_MESSAGE", CONFLICT, UNKNOWN), "F4": ("UNSUPPORTED", UNKNOWN, UNKNOWN),
        "F5": ("REFERENCE_CONFLICT", VERIFIED, CONFLICT), "F6": ("HISTORY_GAP", VERIFIED, UNKNOWN),
        "F7": ("INVALID_TRANSITION", VERIFIED, VERIFIED), "F8": ("DUPLICATE", VERIFIED, VERIFIED),
    }[case]
    return dict(status=status, structure=shape, localLinks=links, origin=UNKNOWN, execution=UNKNOWN, delivery=UNKNOWN)


def inspect(raw, batch, inputs, validator):
    body = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if not validator.is_valid(body) or body["batch"] != batch:
        raise ValueError("invalid reply")
    note = body["ambiguity"]
    # Some JSON Schema regex engines allow a terminal LF after a $ anchor.
    if note and any(value.endswith("\n") for value in note.values()):
        raise ValueError("invalid note")
    index = {item["id"]: item for item in inputs}
    seen, differences = {}, []
    for row in body["rows"]:
        case = row["id"]
        if case in seen or case not in index or any(row[k] != v for k, v in index[case].items()):
            raise ValueError("wrong input")
        if row["prior"]:
            prior = seen.get(row["prior"])
            if not prior or (prior["status"], prior["structure"], prior["localLinks"]) != ("LINKED", VERIFIED, VERIFIED):
                raise ValueError("unaccepted prior")
        seen[case] = row["result"]
        for key, value in expected(case).items():
            if seen[case][key] != value:
                differences.append(dict(case=case, field=key, expected=value, observed=seen[case][key]))
    return dict(replySha256=digest(raw), missing=sorted(index.keys() - seen.keys()),
                differences=differences, ambiguity=note, results=seen)


def compare(root, run, hashes):
    from jsonschema import Draft202012Validator

    files, pins, inputs = materials(run)
    directory(root)
    names = {path.name for path in root.iterdir()}
    required = {name.split("/")[0] for name in files}
    for direction, pin in zip(DIRECTIONS, hashes, strict=True):
        directory(root / direction)
        if {p.name for p in (root / direction).iterdir()} != {
                name.split("/")[1] for name in files if name.startswith(direction + "/")}:
            raise ValueError("changed packet")
        if pin != "-":
            required.add(direction + ".reply.json")
    if names != required or any(read(root / name) != raw for name, raw in files.items()):
        raise ValueError("changed exercise")
    validator = Draft202012Validator(json.loads(read(HERE / "reply.schema.json")))
    sides, passed = {}, True
    for direction, pin in zip(DIRECTIONS, hashes, strict=True):
        if pin == "-":
            sides[direction] = None
            passed = False
            continue
        raw = read(root / (direction + ".reply.json"))
        if digest(raw) != pin:
            raise ValueError("changed reply")
        side = inspect(raw, pins[direction]["batch"], inputs, validator)
        sides[direction] = side
        if side["missing"] or side["differences"] or side["ambiguity"]:
            passed = False
    left, right = [(side or {}).get("results", {}) for side in sides.values()]
    disagreements = [dict(case=k, field=field) for k in sorted(left.keys() & right.keys())
                     for field in sorted(left[k]) if left[k][field] != right[k][field]]
    return dict(format=FORMAT, run=run, pins=pins, sides=sides, disagreements=disagreements,
                fileMatch=passed, independentReview=None, interoperability=None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    actions.add_parser("prepare").add_argument("directory", type=Path)
    review = actions.add_parser("compare")
    review.add_argument("directory", type=Path)
    review.add_argument("run")
    review.add_argument("reply_digests", nargs=2, metavar="SHA256")
    args = cli.parse_args()
    try:
        if args.action == "prepare":
            print(json.dumps(prepare(args.directory)))
            return 0
        result = compare(args.directory, args.run, args.reply_digests)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["fileMatch"] else 1
    except (OSError, ValueError, ImportError, RecursionError):
        print(json.dumps({"error": "Check the environment, original files, round, reply format and digests."}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
