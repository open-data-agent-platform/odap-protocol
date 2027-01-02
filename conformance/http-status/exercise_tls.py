"""Rehearse H-01 to H-04 locally. Never send a request to a deployed service."""
import argparse
from dataclasses import replace
import http.client
import json
from pathlib import Path
import ssl
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exercise
import local_tls as wire

FORMAT = "status-transport-review:0.1-draft.1"


def expected(status, body):
    return status, (("Content-Type", "application/json"), ("Cache-Control", "no-store"),
                    ("Content-Length", str(len(body)))), body


def compare(contexts, exchange=wire.exchange):
    query, view = exercise.setup()
    raw = wire.model.encode(query)
    hidden = expected(200, exercise.access.expected("R8", "absent")[1])
    visible = expected(200, exercise.access.expected("R8", "visible")[1])
    seen = {query["messageId"]: query}
    phases = (("absent", replace(view, records=()), hidden),
              ("visible", replace(view, prior=seen), visible),
              ("revoked", replace(view, prior=seen, permitted=False), hidden))
    cases = []

    def record(case, matches, reads):
        cases.append(dict(case=case, matched=matches, snapshotReads=reads))

    # Only the expected verification failure counts. Missing tools, timeouts
    # and connection errors are not evidence of authentication enforcement.
    try:
        with wire.channel(contexts, None):
            record("missing-certificate", False, None)
    except wire.NoClientCertificate:
        record("missing-certificate", True, None)

    try:
        with wire.channel(contexts, wire.READER, hostname="wrong.test"):
            record("wrong-server", False, None)
    except ssl.SSLCertVerificationError as error:
        if error.verify_code != 62:  # Hostname mismatch, not expired or untrusted.
            raise
        record("wrong-server", True, None)

    def request(pair, data, snapshot, **kwargs):
        reads = 0

        def current():
            nonlocal reads
            reads += 1
            return snapshot

        return exchange(pair, data, current, **kwargs), reads

    with wire.channel(contexts, wire.OTHER) as pair:
        result, reads = request(pair, raw, view)
        record("unmapped-certificate", result == hidden and reads == 0, reads)

    with wire.channel(contexts, wire.READER) as pair:
        tls = pair[1].version()
        for name, snapshot, target in phases:
            result, reads = request(pair, raw, snapshot)
            record(name, result == target and reads == 1, reads)

        invalid = b'{"code":"INVALID_MESSAGE"}'
        unsupported = b'{"code":"UNSUPPORTED"}'
        for name, data, options, target in (
            ("duplicate-media", raw, dict(media=("application/json",) * 2), expected(415, unsupported)),
            ("coded", raw, dict(coded=True), expected(415, unsupported)),
            ("oversize", raw.ljust(4097), {}, expected(413, invalid)),
            ("malformed", b"{", {}, expected(400, invalid)),
            ("unsupported", wire.model.encode(dict(query, requiredExtensions=["future"])),
             {}, expected(422, unsupported)),
        ):
            result, reads = request(pair, data, view, **options)
            record(name, result == target and reads == 0, reads)
    return dict(format=FORMAT, binding=query["bindingVersion"], tls=tls, cases=cases,
                matched=all(case["matched"] for case in cases), transport="LOCAL_SOCKET_PAIR",
                businessEffectsMeasured=False, independentReview=None, interoperability=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openssl", default="openssl", help="trusted local OpenSSL 3 executable")
    args = parser.parse_args()
    try:
        report = compare(wire.contexts(args.openssl))
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException,
            subprocess.SubprocessError, wire.NoClientCertificate):
        print(json.dumps(dict(format=FORMAT, status="NO_COMPARISON")))
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    sys.exit(main())
