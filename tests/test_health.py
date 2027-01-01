import tempfile
import unittest
from unittest.mock import patch

from network_defaults import profile_from_interfaces
from python_core.health import Health, measure


def profile(speed=100, adapter="a"):
    """Build a deterministic Windows-style adapter profile for link monitoring tests."""
    return profile_from_interfaces([dict(name="Ethernet", status="Connected",
        addresses=["192.0.2.2"], gateways=["192.0.2.1"], link_mbps=speed,
        adapter_id=adapter, link_type="Ethernet")])


class HealthTests(unittest.TestCase):
    """Exercise link history and outage recognition using local fixtures."""
    def setUp(self):
        """Create a fresh SQLite-backed health monitor in a temporary directory."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        self.health = Health(self.root)

    def test_link_persists_and_never_crosses_adapters(self):
        """Verify recorded speeds survive restarts and adapter baselines stay separate."""
        self.health.observe(profile())
        after = Health(self.root)
        result = after.observe(profile(10))
        self.assertEqual(result["peak"], 100)
        self.assertIn("At launch",result["events"][0][1])
        self.assertIn("previously 100 Mbps",result["events"][0][1])
        self.assertEqual(len(after.observe(profile(10))["events"]), 2)
        self.assertEqual(after.observe(profile(10,"other"))["peak"], 10)

    def test_in_session_drop(self):
        """Verify a speed decrease after startup is logged as a new observation."""
        self.health.observe(profile())
        self.assertIn("Observed", self.health.observe(profile(10))["events"][0][1])

    def test_no_network_on_changed_gateway(self):
        """Reject an active check that would probe a different gateway."""
        with self.assertRaises(ValueError):
            measure(profile(), "192.0.2.10")

    def test_outage_and_recovery(self):
        """Use a fake clock to test failed observations, outage inference and recovery."""
        down = (1, {"a": None, "b": None})
        up = (None, {"a": 11, "b": 13})
        with patch("python_core.health.time.monotonic", side_effect=[0,30,60,90,120,240]):
            observe = lambda m: self.health.observe(profile(),m)
            self.assertEqual(observe(down)["state"],"No external replies")
            self.assertEqual(observe(down)["state"],"Possible outage")
            observe(down)
            result = observe(up)
            self.assertEqual(result["state"],"Reachable")
            self.assertIn("90 s",result["events"][0][1])
            self.assertEqual(len(result["events"]),3)
            observe(down)
            self.assertEqual(observe(down)["state"],"No external replies")
