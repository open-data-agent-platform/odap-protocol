"""Offline Governed Read rehearsal: one JSON report, no service or external input."""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "python"), str(HERE / "behavior")]

SUITE = "governed-read-self-check:0.1-draft.1"
FILES = ("LINKED", "LINKED", "INVALID_MESSAGE", "UNSUPPORTED", "REFERENCE_CONFLICT",
         "HISTORY_GAP", "INVALID_TRANSITION", "DUPLICATE")
RACES = {"healthy": "ONE_WINNER", "revoked": "BLOCKED_AFTER_PREFLIGHT", "after-claim": "CLAIM_RETAINED"}
DEPLOYMENTS = {"unchanged": "REVIEWED_JOB_ONLY", "early": "REAPPROVAL_REQUIRED",
               "late": "MEANING_CHANGED", "upstream": "MEANING_CHANGED", "rollback": "RETIRED",
               "hold": "UNAVAILABLE", "unavailable": "UNAVAILABLE", "fresh": "REVIEWED_JOB_ONLY"}
TRANSFERS = {"confirmed": "ACKNOWLEDGED", "lost-ack": "UNCONFIRMED", "lost-transfer": "UNCONFIRMED"}
ACCESS = {"R7": {"own", "foreign", "ungranted"}, "R8": {"absent", "visible", "revoked"}}


def check_files(report):
    if (report["kind"] != "file-self-check"
            or report["versions"] != {"coreVersion": "1.0-draft.1", "profileVersion": "governed-read:0.1-draft.1",
                                     "bindingVersion": "json-file:0.1-draft.1"}):
        raise ValueError("wrong file revision")
    rows = report["cases"]
    if [row["case"] for row in rows] != [f"F{i}" for i in range(1, 9)]:
        raise ValueError("incomplete file series")
    for row, expected in zip(rows, FILES, strict=True):
        observed = row["observed"]
        if row["expected"] != expected:
            raise ValueError("unexpected file controls")
        if (row["passed"] is not True or observed["status"] != expected
                or any(observed[k] != "INSUFFICIENT_EVIDENCE" for k in ("origin", "execution", "delivery"))):
            return 1
    return 0 if report["passed"] is True else 1


def measured(result):
    counts = result["counts"]
    return ({"claims", "sends", "jobs"} <= counts.keys()
            and all(type(n) is int and n >= 0 for n in counts.values()))


def check_observation(result, expected, *, revocation=False):
    return (result["outcome"] == "MATCHED" and result["reason"] == expected and measured(result)
            and result["contradictions"] == ([] if revocation else {}) and result["gaps"] == {})


def evaluate(case, mode, expected, report, code):
    if type(code) is not int or code not in (0, 1, 2):
        raise ValueError("invalid reviewer exit")
    if code != 0:
        return code
    if (report["version"] != ("access" if case == "R7-R8" else case.lower()) + "-review:0.1-draft.1"
            or report["scope"] != "SUPPLIED_OBSERVATIONS_ONLY" or report["independentReview"] is not None):
        raise ValueError("unexpected review scope")
    if report["outcome"] != "MATCHED":
        return 1
    if case == "R7-R8":
        cases = report["cases"]
        if cases.keys() != ACCESS.keys():
            raise ValueError("incomplete access series")
        for name, phases in ACCESS.items():
            item = cases[name]
            if item["phases"].keys() != phases:
                raise ValueError("incomplete phase series")
            if item["outcome"] != "MATCHED" or any(
                    not measured(p) or p["contradictions"] != [] or p["gaps"] != {} for p in item["phases"].values()):
                return 1
        return 0
    label = "R6-control" if case == "R6" and mode != "confirmed" else case
    if report["case"] != label:
        raise ValueError("wrong scenario")
    if case == "R4":
        if report["cases"].keys() != DEPLOYMENTS.keys():
            raise ValueError("incomplete deployment series")
        return int(not all(check_observation(report["cases"][k], v) for k, v in DEPLOYMENTS.items()))
    if case == "R3" and report["mode"] != mode:
        raise ValueError("wrong race")
    if case == "R6" and report["acknowledged"] is not (mode == "confirmed"):
        return 1
    return int(not check_observation(report, expected, revocation=case == "R1"))


def perform(root, progress):
    import run as files
    import exercise
    import exercise_delivery
    import exercise_contention
    import exercise_deployment
    import exercise_recovery
    import exercise_acknowledgment
    import exercise_access
    import revocation
    import delivery
    import contention
    import deployment
    import recovery
    import acknowledgment
    import access

    progress["stage"] = "F1-F8"
    file_report = files.run()
    exit_code = check_files(file_report)
    results = []

    def observe(case, capture, review, expected=None, mode=None):
        nonlocal exit_code
        label = case if mode is None else case + "-" + mode
        progress["stage"] = label
        directory = root / label
        start = perf_counter()
        args = () if mode is None else (mode,)
        control = capture(*args, directory)
        # R5 returns the original dispatch ID as a second independent control.
        controls = control if case == "R5" else (control, *args)
        report, code = review(*controls, directory)
        result = evaluate(case, mode, expected, report, code)
        results.append(dict(directory=label, controls=controls, review=report, reviewerExit=code,
                            matched=result == 0, seconds=round(perf_counter() - start, 4)))
        exit_code = max(exit_code, result)

    observe("R1", exercise.capture, revocation.compare, "BLOCKED_BEFORE_CLAIM")
    observe("R2", exercise_delivery.capture, delivery.compare, "WITHHELD")
    for mode, expected in RACES.items():
        observe("R3", exercise_contention.capture, contention.compare, expected, mode)
    observe("R4", exercise_deployment.capture, deployment.review)
    observe("R5", exercise_recovery.exercise, recovery.review, "ORIGINAL_JOB_ONLY")
    for mode, expected in TRANSFERS.items():
        observe("R6", exercise_acknowledgment.capture, acknowledgment.review, expected, mode)
    observe("R7-R8", exercise_access.capture, access.compare)
    required = {"R1", "R2", "R4", "R5", "R7-R8", *("R3-" + m for m in RACES), *("R6-" + m for m in TRANSFERS)}
    if len(results) != 11 or {item["directory"] for item in results} != required:
        raise ValueError("incomplete rehearsal")
    return dict(files=file_report, behavior=results), exit_code


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--keep", type=Path, metavar="NEW_DIRECTORY", help="retain synthetic observations and report")
    target = cli.parse_args().keep
    started = perf_counter()
    progress = dict(stage="setup")
    report = dict(suite=SUITE, scope="BUNDLED_SYNTHETIC_ONLY", independentReview=None,
                  interoperability=None, gatewayVerified=None)
    try:
        report.update(runtime=dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                                   jsonschema=version("jsonschema")))
        if target is None:
            with TemporaryDirectory(prefix="odap-") as tmp:
                results, code = perform(Path(tmp), progress)
        else:
            target.mkdir(mode=0o700)
            results, code = perform(target, progress)
        progress["stage"] = "report"
        report.update(results, matched=code == 0, exitCode=code, seconds=round(perf_counter() - started, 4))
        raw = json.dumps(report, separators=(",", ":"), allow_nan=False)
        if target is not None:
            with (target / "report.json").open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(raw + "\n")
    except Exception as exc:
        # A failed capture, worker or write cannot produce a successful report.
        raw = json.dumps(dict(suite=SUITE, matched=False, exitCode=2, error=type(exc).__name__, **progress))
        code = 2
    print(raw)
    return code


if __name__ == "__main__":
    sys.exit(main())
