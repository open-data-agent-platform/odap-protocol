# Governed Read offline rehearsal

[Chinese edition](SELFCHECK.zh-CN.md) | [Draft cases](README.md) | [Separate implementation exercise](exchange/README.md)

Run the bundled [file reader](python/README.md) and synthetic behavior
exercises together. This is a check of the published kit, **not a test of
your implementation**. No Gateway, service, account or existing database
is required. It does not test the separate HTTP proposal.

For CPython 3.12 on Windows x86-64, the optional [pinned installation](python/WHEELS.md)
checks all six wheel digests and the offline installation report.

## Run

Use a clean checkout with the original LF examples and schema. From the
repository root, activate a Python 3.12 virtual environment with SQLite
support. The concurrency exercise requires permission to start local
worker processes. Use a trusted local temporary directory.

```sh
python -m pip install -r conformance/python/requirements.txt
python -I -B conformance/selfcheck.py
```

Only installation needs package access. For offline installation, add
`--no-index --find-links WHEELS` to the first command with a prepared wheel
directory. The second command prints one JSON object and uses disposable
local observations. Time installation separately from the rehearsal.

## Read the report

Require **both** exit 0 and `matched: true` for this rehearsal. Exit 1
indicates a difference or insufficient observations. Exit 2 means the
run could not be fully evaluated. A crash, missing output or partial
directory is not a pass. A failed capture may report only its stage and
error class. Never replace unknown counts with zero.

- `files.cases` lists F1–F8 with expected and observed findings. A correct
  rejection counts as a match. Origin, execution and delivery remain unproven.
- `behavior` contains eleven capture groups for R1–R8. Each preserves
  the original review, exit status, controls and elapsed seconds. Inspect
  `gaps`, `contradictions` and individual counts, not just the summary.
- [R1](behavior/README.md) and [R2](behavior/DELIVERY.md) distinguish
  revocation before claim from refusal after a successful job.
  [R3](behavior/CONTENTION.md) covers three races, and
  [R4](behavior/DEPLOYMENT.md) retains eight deployment variants.
- [R5](behavior/RECOVERY.md) tests lost dispatch acknowledgment.
  [R6](behavior/ACKNOWLEDGMENT.md) compares confirmed delivery, lost
  acknowledgment and lost transfer. [R7–R8](behavior/ACCESS.md) share
  one capture with three phases per case. These groups are not a score.
- Record the checkout commit, environment, command, actual process exit
  and report. `seconds` measures the local run, not installation, end-user
  onboarding or Gateway performance. Null independent review, interoperability
  and Gateway findings are intentional.

## Retain and recheck

Use a **new** output directory with a trusted parent. Replace RUN_ID below
with the first element of `controls` in the R1 row of `observations/report.json`.

```sh
python -I -B conformance/selfcheck.py --keep observations
python -I -B conformance/behavior/revocation.py RUN_ID observations/R1
```

Each behavior reviewer takes its group's `controls` in order, then the
group directory. R4 uses a series ID; R5 also requires its lost dispatch
ID. Preserve the original controls separately. Anyone able to replace
the entire directory can replace the report too. Do not run code from
untrusted submissions or treat retained files as authenticated observations.

Maintainer regression: `python -I -B conformance/test_selfcheck.py -v`.
