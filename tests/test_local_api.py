import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing

from unittest.mock import patch
from python_core.trends import Trends
from python_core.health import Health
from network_defaults import profile_from_interfaces
from python_core.policy import Policy, VERSION
from react_dashboard import Handler, FIELDS, LocalServer


class ApiChecks(unittest.TestCase):
    """Exercise the real loopback HTTP handler with isolated local state."""
    def setUp(self):
        """Start a temporary HTTP server and initialize the policy and measurement stores for each test."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.server = LocalServer(("127.0.0.1", 0), Handler)
        self.server.policy = Policy(folder.name)
        self.server.locks = {name:threading.Lock() for name in FIELDS}
        self.server.health = Health(folder.name)
        self.server.trends = Trends(self.server.policy.path.parent)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, path, body=None, headers=None):
        """Send one request and return the status and decoded response body for assertions."""
        with closing(http.client.HTTPConnection(*self.server.server_address, timeout=2)) as client:
            default = {}
            if body is not None:
                default = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.server.server_port}"}
            client.request("GET" if body is None else "POST", path, body,
                           {**default, **(headers or {})})
            response = client.getresponse()
            return response.status, json.loads(response.read())

    def test_origin_and_host(self):
        """Reject unexpected Host and Origin headers."""
        self.assertEqual(self.request("/alive")[0], 200)
        for header in ("Host", "Origin"):
            self.assertEqual(self.request("/alive", headers={header: "example.invalid"})[0], 403)

    def test_browser_isolation(self):
        """Reject cross-site reads and writes lacking an explicit same-origin header."""
        self.assertEqual(self.request("/policy", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request("/accept", json.dumps({"version": VERSION}), {"Origin": "null"})[0], 403)
        with closing(http.client.HTTPConnection(*self.server.server_address, timeout=2)) as client:
            client.request("POST", "/accept", json.dumps({"version": VERSION}), {"Content-Type": "application/json"})
            self.assertEqual(client.getresponse().status, 403)
        self.assertIsNone(self.server.policy.state()["accepted"])

    def test_request_framing(self):
        """Reject chunked JSON and deeply nested input without dispatching a diagnostic."""
        self.assertEqual(self.request("/sample", "{}", {"Transfer-Encoding": "chunked"})[0], 400)
        self.assertEqual(self.request("/sample", "[" * 1500 + "]" * 1500)[0], 400)
        self.assertEqual(self.request("/sample", b"\xff")[0], 400)

    def test_invalid_request(self):
        """Reject malformed JSON, oversized input and an unexpected request content type."""
        for body in ("{", "[]", "x" * 17000):
            self.assertEqual(self.request("/sample", body)[0], 400)
        self.assertEqual(self.request("/sample", "{}", {"Content-Type": "text/plain"})[0], 415)

    def test_policy_and_busy(self):
        """Verify that acknowledgment and concurrency restrictions are enforced."""
        body = json.dumps({"name": "Ping", "options": {"ping": "127.0.0.1", "timeout": 2}})
        self.assertEqual(self.request("/sample", body)[0], 403)
        with self.server.policy.slots, self.server.policy.slots:
            self.assertEqual(self.request("/sample", body)[0], 429)

    def test_audit_minimization(self):
        """Verify that the audit target excludes sensitive URL path and query data."""
        policy = self.server.policy
        policy.accept(VERSION)
        policy.check("/sample", {"name": "Web", "options": {
            "website": "https://example.org/private?token=secret", "other": "unrelated"}})
        with self.assertRaises(ValueError):
            policy.check("/sample", {"name": "unexpected", "options": {}})
        with closing(sqlite3.connect(policy.path)) as db:
            targets = db.execute("select target from audit").fetchall()
        self.assertEqual([json.loads(row[0]) for row in targets], [{"website": "https://example.org:443"}])

    @patch("react_dashboard.measure")
    @patch("react_dashboard.detect_network")
    def test_health_authorization(self, detect, measure):
        """Require acknowledgment and prevent active health checks for stale gateway settings."""
        detect.return_value = profile_from_interfaces([dict(name="Ethernet", status="Connected",
            addresses=["192.0.2.2"], gateways=["192.0.2.1"])])
        self.assertEqual(self.request("/health", "{}")[0], 403)
        self.server.policy.accept(VERSION)
        status, result = self.request("/health", '{"gateway":"192.0.2.3"}')
        self.assertEqual(status, 200)
        self.assertTrue(result["changed"])
        measure.assert_not_called()

    def test_load_requires_authorization(self):
        """Require explicit confirmation before starting a load test."""
        body = json.dumps(dict(name='Speed',mode='load',options=dict(
            speed_url='http://127.0.0.1:8080/',upload_url='http://127.0.0.1:8080/up',timeout=10)))
        self.assertEqual(self.request('/sample',body)[0],403)
        self.server.policy.accept(VERSION)
        with patch('react_dashboard.load_test') as load:
            self.assertEqual(self.request('/sample',body)[0],400)
            load.assert_not_called()

    def test_trend_deletion_requires_confirmation(self):
        """Prevent unconfirmed deletion of locally recorded trend values."""
        self.server.trends.store({'Ping': 50})
        self.assertEqual(self.request('/erase-trends','{}')[0],400)
        self.assertTrue(self.request('/trends')[1])
        self.assertEqual(self.request('/erase-trends','{"confirm":true}')[0],200)
        self.assertFalse(self.request('/trends')[1])
