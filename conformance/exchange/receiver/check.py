"""Offline envelope checks for one receiver. No trace interpretation or answer key."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import stat
import sys

TRACE_SCHEMA = "d9f87a00a8e4154f57cd1bdcc4bcc53af379cd13d11c419571c24fb4b49d9f13"
REPLY_SCHEMA = "c90e129f7a8c6b806ecf22ea1045c919f864bd267204353ff9eb55336afe2158"
CASES = tuple(f"F{i}" for i in range(1, 9))


def require(ok):
    if not ok:
        raise ValueError("invalid exercise material")


def read(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 1048576)
    return path.read_bytes()


def digest(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def reject_number(_):
    raise ValueError("numeric field")


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject_number,
                      parse_int=reject_number, parse_float=reject_number)


def fields(value, keys):
    require(isinstance(value, dict) and value.keys() == set(keys))


def intake(packet, control, schema, direction, run, batch, control_sha256):
    require(direction in ("a-to-b", "b-to-a") and re.fullmatch("[0-9a-f]{32}", run))
    require(stat.S_ISDIR(packet.lstat().st_mode) and not packet.is_junction())
    require({p.name for p in packet.iterdir()} == {"manifest.json", *(case + ".json" for case in CASES)})
    raw = read(packet / "manifest.json")
    separate = read(control)
    require(digest(raw) == batch and digest(separate) == control_sha256 and digest(read(schema)) == TRACE_SCHEMA)
    manifest, context = decode(raw), decode(separate)
    require(isinstance(manifest, dict) and isinstance(context, dict))
    entries = manifest.pop("inputs", None)
    scopes = context.pop("scopes", None)
    require(manifest == dict(format="odap-file-exercise:0.1-draft.1", run=run, direction=direction,
                             coreVersion="1.0-draft.1", profileVersion="governed-read:0.1-draft.1",
                             bindingVersion="json-file:0.1-draft.1"))
    require(context == dict(run=run, direction=direction, batch=batch, schemaSha256=TRACE_SCHEMA))
    fields(scopes, CASES)
    require(isinstance(entries, list) and len(entries) == len(CASES))
    index = {}
    for case, entry in zip(CASES, entries):
        # Never use a supplied path or parse an exercise trace, including malformed JSON.
        pin = digest(read(packet / (case + ".json")))
        require(entry == dict(id=case, sha256=pin, prior="F1" if case == "F8" else None))
        scope = scopes[case]
        fields(scope, ("tenantId", "requestId", "intentId", "actors"))
        actors = scope["actors"]
        fields(actors, ("callerId", "principalId", "agentId", "delegationRef", "audienceId", "recipientId"))
        identifiers = [scope["tenantId"], scope["requestId"], scope["intentId"], *actors.values()]
        require(all(isinstance(v, str) and re.fullmatch("[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", v)
                    for v in identifiers))
        index[case] = entry
    require(scopes["F8"] == scopes["F1"] and index["F8"]["sha256"] == index["F1"]["sha256"])
    return index


def check_reply(path, schema, batch, index):
    # Only the published vocabulary file may have Git checkout line endings.
    vocabulary = read(schema).replace(b"\r\n", b"\n")
    require(digest(vocabulary) == REPLY_SCHEMA)
    spec = json.loads(vocabulary)
    defs = spec["$defs"]
    raw = read(path)
    body = decode(raw)
    fields(body, spec["required"])
    rows, note = body["rows"], body["ambiguity"]
    require(body["batch"] == batch and isinstance(rows, list) and len(rows) <= len(index))
    if note is not None:
        rule = spec["properties"]["ambiguity"]["oneOf"][1]
        fields(note, rule["required"])
        require(all(isinstance(v, str) for v in note.values()) and note["id"] in index)
        require(re.fullmatch(rule["properties"]["clause"]["pattern"], note["clause"]))
        require(re.fullmatch(defs["digest"]["pattern"], note["sha256"]))

    seen = {}
    for row in rows:
        fields(row, defs["row"]["required"])
        case, result = row["id"], row.pop("result")
        require(isinstance(case, str) and case not in seen and row == index.get(case))
        fields(result, defs["result"]["required"])
        for field, value in result.items():
            choices = defs["result"]["properties"]["status"] if field == "status" else defs["finding"]
            require(value in choices["enum"])
        if row["prior"]:
            prior = seen.get(row["prior"])
            require(prior and prior["status"] == "LINKED" and prior["structure"] == prior["localLinks"] == "VERIFIED")
        seen[case] = result
    missing = [case for case in CASES if case not in seen]
    return dict(status="FOLLOW_UP" if missing or note else "ROWS_PRESENT", missing=missing,
                ambiguity=note is not None, replySha256=digest(raw))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("packet", type=Path)
    cli.add_argument("control", type=Path)
    cli.add_argument("trace_schema", type=Path)
    cli.add_argument("direction", choices=("a-to-b", "b-to-a"))
    cli.add_argument("run")
    cli.add_argument("batch")
    cli.add_argument("control_sha256")
    cli.add_argument("--reply", nargs=2, type=Path, metavar=("FILE", "REPLY_SCHEMA"))
    args = cli.parse_args()
    step = "INPUT_REJECTED"
    try:
        index = intake(args.packet, args.control, args.trace_schema, args.direction, args.run,
                       args.batch, args.control_sha256)
        result = dict(status="FILES_MATCH")
        if args.reply:
            step = "REPLY_REJECTED"
            result = check_reply(*args.reply, args.batch, index)
        print(json.dumps(dict(result, direction=args.direction, run=args.run, batch=args.batch,
                              findingsChecked=False)))
        return 1 if result["status"] == "FOLLOW_UP" else 0
    except (OSError, ValueError, RecursionError):
        print(json.dumps(dict(status=step, findingsChecked=False)))
        return 2


if __name__ == "__main__":
    sys.exit(main())
