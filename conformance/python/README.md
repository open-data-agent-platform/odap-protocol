# Governed Read: offline file self-check

[Chinese edition](README.zh-CN.md) | [Draft cases](../README.md) | [JSON binding](../../bindings/json.md)

Run the eight file cases for Core 1.0-draft.1 with Python 3.12. Use a clean
checkout and a virtual environment. No Gateway, account, database or API key
is needed. From the repository root, with the environment active:

```sh
python -m pip install -r conformance/python/requirements.txt
python -I -B conformance/python/run.py
```

Only dependency installation needs package access. For an offline install,
supply a prepared wheel directory to pip with `--no-index --find-links DIR`.
Run the second command again to repeat the check. The runner reads only the
bundled schema and examples. Keep their exact LF bytes; a changed input
must fail rather than silently update the expected hash.

## Read the JSON report

- Exit 0: all eight observed outcomes match the draft. Exit 1: a case
  disagreed. Exit 2: check the dependency or the original files. Never count
  a missing report, a nonzero exit or a skipped case as a pass.
- F1 and F2 describe revocation before claim and before delivery. Both
  should be `LINKED`. The second trace records a result but denies release.
- F3-F7 exercise duplicate keys, required extensions, inconsistent scope,
  missing history and an invalid transition. F8 repeats an accepted trace
  in memory. The runner neither executes requests nor persists replay state.
- `origin`, `execution` and `delivery` remain `INSUFFICIENT_EVIDENCE`.
  File checks cannot establish real behavior, zero queries or zero disclosure.

For a reproducible review, record the commit, Python and package versions,
command, elapsed time, exit code and JSON report. Distinguish a rerun of
this tool from a separate implementation exchanging traces in both
directions. Neither this self-check nor a rerun grants certification.
