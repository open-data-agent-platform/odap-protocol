"""Inspect the pinned rehearsal wheels without installing or importing them."""
import argparse
from email.parser import BytesParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import stat
import sys
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
LOCK = "requirements-cp312-win_amd64.txt"
LOCK_SHA256 = "855a7e9b48f49aca3940dcbb6c40e598af550423c061247657f3ebd2d8cba6f1"
TARGET = {"implementation_name": "cpython", "python_version": "3.12",
          "sys_platform": "win32", "platform_machine": "AMD64"}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 2**20, "FILE")
    return path.read_bytes()


def pins():
    raw = read(HERE / LOCK).replace(b"\r\n", b"\n")
    require(digest(raw) == LOCK_SHA256, "LOCK")
    files = {}
    for line in raw.decode("ascii").splitlines():
        if line.startswith("#"):
            continue
        match = re.fullmatch(r"([a-z-]+)==([0-9.]+) --hash=sha256:([0-9a-f]{64})", line)
        require(match, "LOCK")
        name, version, value = match.groups()
        tag = "cp312-cp312-win_amd64" if name == "rpds-py" else "py3-none-any"
        filename = f"{name.replace('-', '_')}-{version}-{tag}.whl"
        files[filename] = (name, version, value)
    direct = read(HERE / "requirements.txt").decode("ascii").strip()
    require([f"{n}=={v}" for n, v, _ in files.values() if n == "jsonschema"] == [direct], "DIRECT")
    return files


def canonical(name):
    return re.sub(r"[-_.]+", "-", name.lower())


def component(filename, raw, pin):
    name, version, expected = pin
    # Check the complete archive before interpreting any metadata. Never extract.
    require(digest(raw) == expected, "WHEEL_HASH")
    with ZipFile(BytesIO(raw)) as wheel:
        paths = sorted(wheel.namelist())
        info = f"{name.replace('-', '_')}-{version}.dist-info/"
        meta = BytesParser().parsebytes(wheel.read(info + "METADATA"), headersonly=True)
        require(canonical(meta["Name"]) == name and meta["Version"] == version, "METADATA")
        licenses = [info + "licenses/" + item for item in meta.get_all("License-File", [])]
        require(licenses and meta["License-Expression"], "LICENSE")
        notices = [n for n in paths if n.rsplit("/", 1)[-1].lower().startswith("notice")]
        records = {}
        for member in sorted(licenses + notices):
            data = wheel.read(member)
            require(data.strip(), "NOTICE_OR_LICENSE")
            records[member] = digest(data)
    return dict(name=name, version=version, direct=name == "jsonschema",
                registry=f"https://pypi.org/pypi/{name}/{version}/json",
                file=filename, bytes=len(raw), sha256=expected,
                declaredLicense=meta["License-Expression"], licenseFiles=sorted(licenses),
                noticeFiles=notices, documentSha256=records,
                nativeFiles=[n for n in paths if n.lower().endswith((".pyd", ".dll", ".so"))])


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "DUPLICATE_MEMBER")
    return obj


def check_report(raw, components):
    report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(report["version"] == "1" and isinstance(report["install"], list), "REPORT")
    require(all(report["environment"][k] == v for k, v in TARGET.items()), "TARGET")
    # Compare a complete fresh installation, not an incremental pip transaction.
    remaining = {item["name"]: item for item in components}
    for entry in report["install"]:
        meta = entry["metadata"]
        item = remaining.pop(canonical(meta["name"]), None)
        require(item and entry["is_yanked"] is False and meta["version"] == item["version"], "PACKAGE")
        download = entry["download_info"]
        require(download["archive_info"]["hashes"]["sha256"] == item["sha256"], "REPORT_HASH")
        require(download["url"].startswith("file:///") and
                download["url"].rsplit("/", 1)[-1] == item["file"], "REPORT_FILE")
    require(not remaining, "INCOMPLETE")


def inventory(directory, report=None):
    expected = pins()
    require(stat.S_ISDIR(directory.lstat().st_mode) and not directory.is_junction(), "DIRECTORY")
    require({p.name for p in directory.iterdir()} == expected.keys(), "FILE_SET")
    items = [component(n, read(directory / n), expected[n]) for n in sorted(expected)]
    if report is not None:
        check_report(read(report), items)
    return dict(format="odap-rehearsal-wheels:0.1-draft.1", target=TARGET,
                lockSha256=LOCK_SHA256, runtime=items, developmentOnly=[],
                installationReportMatched=True if report is not None else None,
                vulnerabilityScan=None, nestedNativeComponents=None, independentReview=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        result = inventory(args.directory, args.report)
    except (OSError, BadZipFile, ValueError, TypeError, AttributeError, KeyError, RecursionError) as error:
        # Never echo paths, environment data, package URLs or malformed receipt text.
        reason = str(error) if type(error) is ValueError else ""
        code = reason if re.fullmatch("[A-Z_]{1,32}", reason) else "INVALID_INPUT"
        print(json.dumps({"error": code}))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
