import unittest
from unittest.mock import patch

import diagnostics


class BeaconTests(unittest.TestCase):
    """Check published beacon selection and echo parsing with mocked sockets."""
    def test_catalog(self):
        """Ensure unknown codes are rejected before probing."""
        self.assertEqual(len(diagnostics.BEACONS), 41)
        with self.assertRaises(ValueError):
            diagnostics.beacon_latency("example.com")

    @patch("diagnostics.socket.socket")
    @patch("diagnostics.socket.getaddrinfo")
    def test_echo(self, lookup, factory):
        """Verify only a matching echo is used and an unanswered probe has no latency."""
        lookup.return_value = [(2, 2, 0, "", ("192.0.2.1", 7770))]
        sock = factory.return_value.__enter__.return_value
        sock.recv.side_effect = lambda size: sock.send.call_args.args[0]
        result = diagnostics.beacon_latency("lax.us-west-2")
        self.assertEqual(result["host"], "gamelift-ping-lax.us-west-2.api.aws")
        self.assertEqual(result["count"], 3)
        sock.recv.side_effect = TimeoutError
        result = diagnostics.beacon_latency("ap-south-1")
        self.assertIsNone(result["median"])
        self.assertEqual(result["error"], "No UDP reply")

class CombinedMapTests(unittest.TestCase):
    """Check selection and preservation of results across available regional protocols."""
    def test_unknown(self):
        """Reject city names outside the regional catalog."""
        with self.assertRaises(ValueError):
            diagnostics.map_latency("example.com")

    @patch("diagnostics._map_web")
    @patch("diagnostics._map_icmp")
    @patch("diagnostics.beacon_latency")
    def test_bahrain(self, udp, icmp, web):
        """Keep ICMP, TCP or UDP fallback readings distinct and choose by preferred protocol."""
        web.return_value = [dict(protocol="TCP", median=48, count=1)]
        icmp.return_value = [dict(protocol="ICMP", median=59, count=3)]
        udp.return_value = dict(count=0, median=None, error="No UDP reply")
        row = diagnostics.map_latency("Bahrain")
        self.assertEqual((row["median"], row["protocol"]), (59, "ICMP"))
        self.assertEqual(len(row["checks"]), 3)
        udp.return_value = dict(count=3, median=62)
        self.assertEqual(diagnostics.map_latency("Bahrain")["protocol"], "UDP")
        udp.return_value = dict(count=0, median=None)
        icmp.return_value = []
        self.assertEqual(diagnostics.map_latency("Bahrain")["protocol"], "TCP")
        web.return_value = []
        self.assertIsNone(diagnostics.map_latency("Bahrain")["median"])
