"""Regression tests for the local-only transport rehearsal."""
import argparse
from contextlib import redirect_stdout
from dataclasses import replace
import http.client
from io import StringIO
import json
from pathlib import Path
import socket
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import exercise_tls as review
import local_tls as wire

OPENSSL = "openssl"


class TransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contexts = wire.contexts(OPENSSL)
        query, cls.view = review.exercise.setup()
        cls.body = wire.model.encode(query)
        cls.hidden = review.expected(200, review.exercise.access.expected("R8", "absent")[1])

    def test_handshakes_replay_and_input_errors(self):
        report = review.compare(self.contexts)
        self.assertTrue(report["matched"])
        self.assertEqual({c["case"]: c["snapshotReads"] for c in report["cases"]}, {
            "missing-certificate": None, "wrong-server": None, "unmapped-certificate": 0,
            "absent": 1, "visible": 1, "revoked": 1,
            "duplicate-media": 0, "coded": 0, "oversize": 0, "malformed": 0, "unsupported": 0})
        self.assertFalse(report["businessEffectsMeasured"])
        self.assertIsNone(report["independentReview"])
        self.assertIsNone(report["interoperability"])

    def test_stale_visible_reply_is_not_a_match(self):
        prior = None

        def replay(*args, **kwargs):
            nonlocal prior
            result = wire.exchange(*args, **kwargs)
            if result[2] == review.exercise.access.expected("R8", "visible")[1]:
                prior = result
            elif result == self.hidden and prior is not None:
                return prior
            return result

        report = review.compare(self.contexts, replay)
        self.assertFalse(report["matched"])
        self.assertEqual([c["case"] for c in report["cases"] if not c["matched"]], ["revoked"])

    def test_headers_are_part_of_the_comparison(self):
        def extra(*args, **kwargs):
            code, headers, raw = wire.exchange(*args, **kwargs)
            return code, headers + (("ETag", "unexpected"),), raw

        report = review.compare(self.contexts, extra)
        self.assertFalse(report["matched"])
        self.assertTrue(all(not row["matched"] for row in report["cases"] if row["snapshotReads"] is not None))

    def test_no_implicit_caller_or_audience(self):
        with wire.channel(self.contexts, wire.READER) as pair:
            for index in (0, 4):
                actors = list(self.view.actors)
                actors[index] = "other"
                view = replace(self.view, actors=tuple(actors), records=(
                    replace(self.view.records[0], actors=tuple(actors)),))
                self.assertEqual(wire.exchange(pair, self.body, lambda: view), self.hidden)

    def test_duplicate_media_before_lookup_and_boundary_length(self):
        with wire.channel(self.contexts, wire.READER) as pair:
            for values in ((), ("application/json", "text/plain")):
                result = wire.exchange(pair, self.body, lambda: self.fail("unexpected read"), media=values)
                self.assertEqual(result, review.expected(415, b'{"code":"UNSUPPORTED"}'))
            visible = review.exercise.access.expected("R8", "visible")[1]
            self.assertEqual(wire.exchange(pair, self.body.ljust(4096), lambda: self.view,
                                           media=("Application/JSON",)), review.expected(200, visible))

    def test_lost_connection_does_not_open_another(self):
        with wire.channel(self.contexts, wire.READER) as pair:
            pair[0].close()
            with patch.object(socket, "create_connection", side_effect=AssertionError("new connection")):
                with self.assertRaises(http.client.NotConnected):
                    wire.exchange(pair, self.body, lambda: self.fail("unexpected read"))

    def test_missing_dependency_and_timeout_are_not_passes(self):
        for error in (FileNotFoundError("local-path"), TimeoutError("local-path")):
            output = StringIO()
            with patch.object(sys, "argv", ["exercise_tls"]), redirect_stdout(output), \
                    patch.object(wire, "contexts", side_effect=error):
                self.assertEqual(review.main(), 2)
            self.assertEqual(json.loads(output.getvalue()), dict(format=review.FORMAT, status="NO_COMPARISON"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--openssl", default=OPENSSL)
    args, remaining = parser.parse_known_args()
    OPENSSL = args.openssl
    unittest.main(argv=[sys.argv[0], *remaining])
