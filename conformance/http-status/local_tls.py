"""Test-only mutual TLS over a local socket pair. No configurable destination."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPSConnection
from http.server import BaseHTTPRequestHandler
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inspect_status as model

HOST = "inspector.test"
READER = "reader.test"
OTHER = "other.test"


def contexts(openssl):
    """Use only fresh synthetic identities. Discard the directory before use."""
    binary = shutil.which(openssl)
    if not binary:
        raise FileNotFoundError
    binary = str(Path(binary).resolve())
    with TemporaryDirectory() as folder:
        def issue(name, purpose=None):
            args = [binary, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                    "-config", os.devnull, "-noenc", "-days", "1", "-subj", "/CN=" + name,
                    "-keyout", name + ".key", "-out", name + ".crt"]
            if purpose is None:
                args += ["-addext", "basicConstraints=critical,CA:TRUE",
                         "-addext", "keyUsage=critical,keyCertSign"]
            else:
                args += ["-CA", "root.crt", "-CAkey", "root.key",
                         "-addext", "basicConstraints=critical,CA:FALSE",
                         "-addext", "subjectAltName=DNS:" + name, "-addext", "extendedKeyUsage=" + purpose]
            subprocess.run(args, cwd=folder, check=True, timeout=15, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def context(name):
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if name == HOST else ssl.PROTOCOL_TLS_CLIENT)
            ctx.verify_mode = ssl.CERT_REQUIRED
            ctx.load_verify_locations(cafile=str(Path(folder, "root.crt")))
            if name:
                ctx.load_cert_chain(Path(folder, name + ".crt"), Path(folder, name + ".key"))
            return ctx

        issue("root")
        issue(HOST, "serverAuth")
        issue(READER, "clientAuth")
        issue(OTHER, "clientAuth")
        return {name: context(name) for name in (HOST, READER, OTHER, None)}


class NoClientCertificate(Exception):
    pass


@contextmanager
def channel(contexts, identity, hostname=HOST):
    left, right = socket.socketpair()
    with left, right:
        left.settimeout(5)
        right.settimeout(5)
        with contexts[HOST].wrap_socket(left, server_side=True, do_handshake_on_connect=False) as server, \
                contexts[identity].wrap_socket(right, server_hostname=hostname, do_handshake_on_connect=False) as client:
            with ThreadPoolExecutor(max_workers=1) as worker:
                pending = worker.submit(server.do_handshake)
                client_failure = None
                try:
                    client.do_handshake()
                except ssl.SSLError as error:
                    client_failure = error
                try:
                    pending.result()
                except ssl.SSLError as error:
                    if isinstance(client_failure, ssl.SSLCertVerificationError):
                        raise client_failure from error
                    if error.reason == "PEER_DID_NOT_RETURN_A_CERTIFICATE":
                        raise NoClientCertificate from error
                    raise
                if client_failure:
                    raise client_failure
            connection = HTTPSConnection(hostname, context=contexts[identity])
            # Never reconnect over the network, even after an unexpected close.
            connection.auto_open = False
            connection.sock = client
            try:
                yield connection, server
            finally:
                connection.close()


class Inspector(BaseHTTPRequestHandler):
    """One request per invocation on an already authenticated fixture stream."""
    protocol_version = "HTTP/1.1"

    def handle(self):
        self.handle_one_request()

    def log_message(self, *args):
        pass

    def do_POST(self):
        lengths = self.headers.get_all("Content-Length", [])
        if (self.path != "/odap/status" or self.headers.get_all("Host") != [HOST]
                or "Transfer-Encoding" in self.headers or len(lengths) != 1
                or not lengths[0].isdigit() or int(lengths[0]) > 4097):
            raise ValueError("outside fixed exercise")
        size = int(lengths[0])
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError("incomplete request")
        media = self.headers.get_all("Content-Type", [])
        peer = self.connection.getpeercert()["subjectAltName"]

        def current():
            # A certificate must match the configured reader. Its inspection
            # permission still comes from a fresh, separately supplied snapshot.
            if peer != (("DNS", READER),):
                return None
            view = self.server()
            if (not isinstance(view, model.Snapshot) or len(view.actors) != 6
                    or view.actors[0] != "client-a" or view.actors[4] != "reader-a"):
                return None
            return view

        status, headers, body = model.inspect_status(raw, current, media=media[0] if len(media) == 1 else "",
                                                     coded="Content-Encoding" in self.headers)
        self.send_response_only(status)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def exchange(pair, raw, current, media=(model.MEDIA,), coded=False):
    """Use fixed local HTTP framing; no listener, forwarding, redirects or retries."""
    client, server = pair
    client.putrequest("POST", "/odap/status", skip_accept_encoding=True)
    for value in media:
        client.putheader("Content-Type", value)
    if coded:
        client.putheader("Content-Encoding", "identity")
    client.putheader("Content-Length", str(len(raw)))
    client.endheaders(raw)
    Inspector(server, ("local", 0), current)
    with client.getresponse() as reply:
        body = reply.read()
        return reply.status, tuple(reply.getheaders()), body
