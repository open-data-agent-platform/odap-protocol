# Reproduce the rehearsal dependencies · Windows x86-64

[Chinese edition](WHEELS.zh-CN.md) | [Offline rehearsal](../SELFCHECK.md) | [Pinned wheels](requirements-cp312-win_amd64.txt) | [Inventory](wheels-cp312-win_amd64.json)

Optional snapshot for **64-bit CPython 3.12 on Windows**. No changes to
the protocol, general requirements or other platforms. Use one trusted
checkout and record its commit. This inventory covers only the six Python
wheels used by the offline rehearsal. It does not ship the wheels.

## Prepare with package access

Run from the repository root. Replace WHEELS with a new local directory
outside the checkout. Keep it stationary; do not mix in other downloads.
Use the same target platform for preparation and installation.

```sh
python -I -m pip --isolated --disable-pip-version-check download --index-url https://pypi.org/simple --only-binary=:all: --require-hashes --dest WHEELS -r conformance/python/requirements-cp312-win_amd64.txt
python -I -B -S conformance/python/wheel_inventory.py WHEELS
```

The standard-library checker verifies the lock, directory contents and
archive hashes before interpreting each wheel. Its JSON should equal
the published inventory. For this snapshot, the six filenames, sizes and
SHA-256 values matched the PyPI release metadata linked in each component.
The checker does not contact the registry or establish publisher identity.
Archive matching alone leaves `installationReportMatched` null.

## Install and compare offline

Activate a **new** virtual environment with SQLite support. Use a fresh
private path outside WHEELS for receipt.json. It can include machine
paths and environment details; do not publish the raw receipt.

```sh
python -I -m pip --isolated --disable-pip-version-check --no-input install --no-index --only-binary=:all: --require-hashes --no-cache-dir --find-links WHEELS --report receipt.json -r conformance/python/requirements-cp312-win_amd64.txt
python -I -m pip --isolated --disable-pip-version-check --no-input check
python -I -B -S conformance/python/wheel_inventory.py WHEELS --report receipt.json
python -I -B conformance/selfcheck.py
```

Check the actual exit of every command. Stop on failure. The inventory
command exits 0 on a match, 2 on rejected input. With a pip v1-format
installation report it requires the specified target and exactly the six
local wheel names, versions and digests in that transaction. Require
`installationReportMatched: true`. An incremental install may omit existing
packages and will not qualify. A report is not authenticated, and the tool
does not inspect an installed environment. Record Python and pip versions,
installation time, rehearsal time, the inventory and the separate rehearsal
outcome. Neither component matching nor a clean dependency check proves
governance behavior.

## Scope and limits

- Runtime: jsonschema directly; attrs, jsonschema-specifications, referencing,
  rpds-py and typing-extensions transitively. No development-only wheels or
  optional extras in this set. Interpreter, SQLite, pip and system libraries
  are environment prerequisites, not components of this download.
- License expressions are package declarations. The inventory hashes the
  declared license files and lists files named with a NOTICE prefix. Retain
  upstream materials with the archives. An empty list does not establish
  that no other notices or obligations apply.
- The native rpds-py extension is listed, not decomposed into its component
  libraries. Vulnerability scanning and independent review are not reported.
  This is not a complete product SBOM or legal assessment.
- Other targets need their own lock and checks. Do not substitute another
  wheel or relax hashes. The [general installation](../SELFCHECK.md) is
  separate and does not reproduce this snapshot.

Regression: `python -I -B -S conformance/python/test_wheel_inventory.py -v`.
