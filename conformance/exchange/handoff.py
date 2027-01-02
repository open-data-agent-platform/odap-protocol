"""Coordinator only: build or recheck one code-free verifier kit."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coordinate as exercise

FORMAT = "odap-verifier-kit:0.1-draft.1"
# Only these published bytes may accompany the selected synthetic packet.
PUBLIC = {
    "spec/core.md": "21405c4a0f3e284d05780160073b3df415d4db3a2c35c36f6a351be5f83c62ed",
    "profiles/governed-read.md": "226d54e3b79d4bb7149d9626881705e79126f4c3969841a33834d82326ab9dee",
    "bindings/json.md": "19520f7e7a4c2df02ce67d900e6ec05fb830b975d2309c8772f04679669da593",
    "schemas/read-trace.schema.json": "d9f87a00a8e4154f57cd1bdcc4bcc53af379cd13d11c419571c24fb4b49d9f13",
    "LICENSE": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    "LICENSE-SPEC": "0bd963437a7a21a41040761d3bdbbd39bd89e58883ca3699706b569e6a5d00b8",
    "TRADEMARKS.md": "69881b5da2b5146de465f10d08e35edab44ec2e8d26786c23b60453927ade326",
    "TRADEMARKS.zh-CN.md": "fb6aa47be67e55a7c7b41ea07418e01893d03b37880b41ea85b2c4e0791af8b9",
    "PATENT-POLICY.md": "1cd4c06f110e65b42ff2dd5bfafdda224615fc8cb3e434af0daa5f5769609d0b",
    "PATENT-POLICY.zh-CN.md": "767bbbf6c4f1c6c221beba374c93d27c998b544334c32b4e722270dae752e1e9",
    "conformance/exchange/reply.schema.json": "c90e129f7a8c6b806ecf22ea1045c919f864bd267204353ff9eb55336afe2158",
    "conformance/exchange/receiver/IMPLEMENT.md": "d1f2fa53130317b0d36bdc10cc11335c7e22a2727702e39bf517811a2baafe31",
    "conformance/exchange/receiver/IMPLEMENT.zh-CN.md": "e1ce1d98d8a5526ce34379dfe90c4af5eacbe58712fd57feb463f65bd9cd731d"
}


def require(condition):
    if not condition:
        raise ValueError("unexpected handoff material")


def check_tree(root, files):
    """Compare exact names before descending. Never follow an extra entry."""
    exercise.directory(root)
    children = {}
    for path, raw in files.items():
        name, _, rest = path.partition("/")
        if rest:
            children.setdefault(name, {})[rest] = raw
        else:
            children[name] = raw
    require({item.name for item in root.iterdir()} == children.keys())
    for name, expected in children.items():
        if isinstance(expected, dict):
            check_tree(root / name, expected)
        else:
            require(exercise.read(root / name) == expected)


def material(direction, run, batch, control_sha256):
    require(direction in exercise.DIRECTIONS)
    originals, pins, _ = exercise.materials(run)
    require(pins[direction] == dict(batch=batch, controlSha256=control_sha256))
    prefix = direction + "/"
    packet = {n.removeprefix(prefix): data for n, data in originals.items() if n.startswith(prefix)}
    files = {"packet/" + name: raw for name, raw in packet.items()}
    for name, pin in PUBLIC.items():
        raw = exercise.read(exercise.ROOT / name).replace(b"\r\n", b"\n")
        require(exercise.digest(raw) == pin)
        target = Path(name).name if name.startswith("conformance/") else name
        files[target] = raw
    index = dict(format=FORMAT, run=run, direction=direction, **pins[direction],
                 files={n: exercise.digest(data) for n, data in sorted(files.items())})
    files["INDEX.json"] = exercise.encode(index)
    receipt = dict(format=FORMAT, run=run, direction=direction, **pins[direction],
                   indexSha256=exercise.digest(files["INDEX.json"]))
    return files, packet, originals[direction + ".control.json"], receipt


def pack(root, direction, run, batch, control_sha256, output):
    files, packet, control, receipt = material(direction, run, batch, control_sha256)
    exercise.directory(root)
    require(not output.resolve().is_relative_to(root.resolve()))
    check_tree(root / direction, packet)
    require(exercise.read(root / (direction + ".control.json")) == control)
    # Write from the checked reconstruction, not a second read of a live directory.
    output.mkdir(mode=0o700)
    for name in sorted({path.split("/")[0] for path in files if "/" in path}):
        (output / name).mkdir(mode=0o700)
    for name, raw in files.items():
        with (output / name).open("xb") as stream:
            stream.write(raw)
    check_tree(output, files)
    return receipt


def verify(root, direction, run, batch, control_sha256, index_sha256):
    files, _, _, receipt = material(direction, run, batch, control_sha256)
    require(receipt["indexSha256"] == index_sha256)
    check_tree(root, files)
    return receipt


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(required=True)
    for action in (pack, verify):
        cmd = actions.add_parser(action.__name__)
        cmd.set_defaults(action=action)
        cmd.add_argument("root", type=Path)
        cmd.add_argument("direction", choices=exercise.DIRECTIONS)
        cmd.add_argument("run")
        cmd.add_argument("batch")
        cmd.add_argument("control_sha256")
        if action is pack:
            cmd.add_argument("output", type=Path)
        else:
            cmd.add_argument("index_sha256")
    args = vars(cli.parse_args())
    action = args.pop("action")
    try:
        print(json.dumps(action(**args)))
        return 0
    except (OSError, ValueError, RuntimeError):
        print(json.dumps({"error": "Check the draft revision, paths, trusted pins and original files."}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
