"""Throughput regression with a paced loopback peer and deliberately delayed headers."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import ssl
from tempfile import TemporaryDirectory
import threading
from unittest.mock import patch
import time
import unittest

from diagnostics import DiagnosticHTTPConnection, measure_speed, test_https_connection


class Peer(BaseHTTPRequestHandler):
    """Serve paced HTTP loopback responses for repeatable throughput and acknowledgment tests."""
    def log_message(self, *args):
        """Suppress the HTTP request log for the loopback peer."""
        pass

    def do_GET(self):
        """Send chunks at a predictable rate after a deliberate header delay."""
        chunk = bytes(32768)
        time.sleep(0.35)
        self.send_response(200)
        self.send_header("Content-Length", str(32 * len(chunk)))
        self.end_headers()
        start = time.monotonic()
        for index in range(32):
            time.sleep(max(0, start + (index + 1) * len(chunk) / 5_000_000 - time.monotonic()))
            self.wfile.write(chunk)

    def do_POST(self):
        """Read paced upload chunks and wait before acknowledging the request."""
        size = int(self.headers["Content-Length"])
        received = 0
        start = time.monotonic()
        while received < size:
            received += len(self.rfile.read(min(16384, size - received)))
            time.sleep(max(0, start + received / 1_250_000 - time.monotonic()))
        time.sleep(self.server.delays.pop(0) if hasattr(self.server, "delays") else 0.20)  # Fixed acknowledgement delay must not lower the estimated upload rate.
        self.send_response(204)
        self.end_headers()


class SpeedTest(unittest.TestCase):
    """Check download and upload estimates against controlled transfer timing."""
    def test_web_inspection_filters_secrets_and_leaves_redirect_unfollowed(self):
        """Inspect a loopback response without recording redirect tokens or cookies."""
        class RedirectPeer(Peer):
            """Return a redirect carrying synthetic sensitive headers."""
            def do_HEAD(self):
                """Send a local redirect with credentials in response headers."""
                self.send_response(302)
                self.send_header("Location", "/private?token=sensitive")
                self.send_header("Set-Cookie", "session=secret")
                self.end_headers()

        with ThreadingHTTPServer(("127.0.0.1", 0), RedirectPeer) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                result = test_https_connection(f"http://127.0.0.1:{server.server_port}/", 2)
            finally:
                server.shutdown()
        self.assertEqual(result.details["http_status"], 302)
        self.assertEqual(dict(result.details["headers"])["Location"], "[redacted]")
        self.assertEqual(dict(result.details["headers"])["Set-Cookie"], "[redacted]")

    def test_tls_has_certificate_validation_and_no_environment_key_log(self):
        """Construct a real TLS context without dumping session keys, even with the env variable set."""
        with TemporaryDirectory() as folder:
            secret_log = Path(folder) / "tls-keys.log"
            with patch.dict(os.environ, {"SSLKEYLOGFILE": str(secret_log)}), \
                 patch("diagnostics.connect_to"), patch.object(ssl.SSLContext, "wrap_socket", autospec=True) as wrap:
                peer = wrap.return_value
                peer.getpeercert.return_value = {}
                peer.cipher.return_value = ("cipher",)
                conn = DiagnosticHTTPConnection("https", "localhost", 443, time.monotonic() + 5)
                try:
                    conn.connect()
                finally:
                    conn.close()
                wrap.assert_called_once()
                context = wrap.call_args.args[0]
                self.assertTrue(context.check_hostname)
                self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
                self.assertIsNone(context.keylog_filename)
            self.assertFalse(secret_log.exists())

    def test_measured_payload_rates(self):
        """Check that deliberate HTTP overhead stays outside the measured throughput window."""
        with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/"
            try:
                result = measure_speed(url, 10, upload_url=url)
            finally:
                server.shutdown()
        self.assertEqual(result.status, "PASS")
        self.assertAlmostEqual(result.details["download_mbps"], 40, delta=5)
        self.assertAlmostEqual(result.details["upload_mbps"], 10, delta=2)

    def test_variable_acknowledgement_delay_suppresses_upload_estimate(self):
        """Reject an upload estimate when acknowledgment variation dominates."""
        with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server:
            server.delays = [0.05, 0.45, 0.65]
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/"
            try:
                result = measure_speed(url, 12, upload_url=url)
            finally:
                server.shutdown()
        self.assertEqual(result.details["upload_status"], "INCONCLUSIVE")
        self.assertNotIn("upload_mbps", result.details)
        self.assertIn("download_mbps", result.details)

    def test_parallel_download_aggregates_bytes_over_wall_clock(self):
        """Verify that bytes from four streams use one aggregate time window."""
        from diagnostics import measure_parallel_download
        with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                result = measure_parallel_download(f"http://127.0.0.1:{server.server_port}/", 5, 4*1024**2)
            finally:
                server.shutdown()
        self.assertEqual(result.status, "PASS")
        self.assertEqual(result.details["download_connections"], 4)
        self.assertEqual(result.details["download_bytes"], 4*1024**2)
        self.assertGreater(result.details["download_mbps"], 80)
