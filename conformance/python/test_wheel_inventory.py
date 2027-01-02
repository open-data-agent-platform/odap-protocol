"""Offline tests for the wheel inventory and installation receipt boundary."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wheel_inventory as audit


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = json.loads((audit.HERE / "wheels-cp312-win_amd64.json").read_bytes())
        self.items = self.snapshot["runtime"]
        self.report = dict(version="1", environment=dict(audit.TARGET), install=[
            dict(metadata=dict(name=item["name"].replace("-", "_"), version=item["version"]),
                 is_yanked=False,
                 download_info=dict(url="file:///private-local-directory/" + item["file"],
                                    archive_info=dict(hashes=dict(sha256=item["sha256"]))))
            for item in reversed(self.items)])

    def check(self):
        audit.check_report(json.dumps(self.report).encode(), self.items)

    def test_snapshot_and_lock_agree_without_implying_installation(self):
        self.assertEqual(self.snapshot["lockSha256"], audit.LOCK_SHA256)
        self.assertEqual(len(self.items), 6)
        self.assertEqual(audit.pins(), {i["file"]: (i["name"], i["version"], i["sha256"])
                                        for i in self.items})
        self.assertEqual([i["name"] for i in self.items if i["direct"]], ["jsonschema"])
        for key in ("installationReportMatched", "vulnerabilityScan", "independentReview",
                    "nestedNativeComponents"):
            self.assertIsNone(self.snapshot[key])
        self.check()

    def test_missing_extra_and_duplicate_installs(self):
        entries = self.report["install"]
        for invalid in ([], entries[:-1], entries + [entries[0]], entries[:-1] + [entries[0]]):
            self.report["install"] = invalid
            with self.assertRaises(ValueError):
                self.check()

    def test_wrong_platform_and_version(self):
        for field in audit.TARGET:
            self.report["environment"] = dict(audit.TARGET, **{field: "other"})
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "TARGET"):
                self.check()
        self.report["environment"] = dict(audit.TARGET)
        self.report["install"][0]["metadata"]["version"] = "0"
        with self.assertRaisesRegex(ValueError, "PACKAGE"):
            self.check()

    def test_changed_or_remote_archive(self):
        entry = self.report["install"][0]
        info = entry["download_info"]
        info["url"] = info["url"].replace("file:///", "https://example.invalid/")
        with self.assertRaisesRegex(ValueError, "REPORT_FILE"):
            self.check()
        info["archive_info"]["hashes"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "REPORT_HASH"):
            self.check()
        entry["is_yanked"] = True
        with self.assertRaisesRegex(ValueError, "PACKAGE"):
            self.check()

    def test_ambiguous_receipt(self):
        with self.assertRaisesRegex(ValueError, "DUPLICATE_MEMBER"):
            audit.check_report(b'{"version":"1","version":"1"}', self.items)

    def test_check_digest_before_opening(self):
        with patch.object(audit, "ZipFile") as opener, self.assertRaisesRegex(ValueError, "WHEEL_HASH"):
            audit.component("fake.whl", b"not a wheel", ("fake", "1", "0" * 64))
        opener.assert_not_called()

    def test_license_and_notice_inventory(self):
        for license_text in (b"synthetic", b""):
            buffer = BytesIO()
            prefix = "demo-1.dist-info/"
            with ZipFile(buffer, "w") as archive:
                archive.writestr(prefix + "METADATA", "Name: demo\nVersion: 1\n"
                                 "License-Expression: MIT\nLicense-File: COPYING\n")
                archive.writestr(prefix + "licenses/COPYING", license_text)
                archive.writestr("demo/NOTICE.txt", b"synthetic notice")
            raw = buffer.getvalue()
            args = ("demo.whl", raw, ("demo", "1", audit.digest(raw)))
            if license_text:
                item = audit.component(*args)
                self.assertEqual(item["noticeFiles"], ["demo/NOTICE.txt"])
                self.assertEqual(item["documentSha256"]["demo/NOTICE.txt"], audit.digest(b"synthetic notice"))
                self.assertEqual(item["licenseFiles"], [prefix + "licenses/COPYING"])
            else:
                with self.assertRaisesRegex(ValueError, "NOTICE_OR_LICENSE"):
                    audit.component(*args)

    def test_reject_directory_drift_without_printing_names(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaisesRegex(ValueError, "FILE_SET"):
                audit.inventory(root)
            for n in audit.pins():
                (root / n).touch()
            (root / "private-local-name").touch()
            output = StringIO()
            with patch.object(sys, "argv", ["inventory", folder]), redirect_stdout(output):
                self.assertEqual(audit.main(), 2)
            self.assertEqual(json.loads(output.getvalue()), {"error": "FILE_SET"})

    def test_reject_rewritten_lock(self):
        with patch.object(audit, "read", return_value=b"replaced"):
            with self.assertRaisesRegex(ValueError, "LOCK"):
                audit.pins()


if __name__ == "__main__":
    unittest.main()
