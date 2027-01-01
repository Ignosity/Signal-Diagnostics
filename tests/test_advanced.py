import unittest
import threading
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import ThreadingHTTPServer

from diagnostics import Options
from python_core.policy import Policy
from python_core.trends import Trends, loaded_summary, load_test
from test_speed import Peer


class AdvancedTests(unittest.TestCase):
    """Exercise load grading, persistence, and Windows counter adapters with isolated data."""
    def test_load_overlap_and_insufficient_data(self):
        """Require enough idle and loaded probes while excluding non-overlapping samples."""
        probes=[(1,2,150),(2,3,154),(4,5,20),(5,6,20),(2,7,700)]
        intervals={"download":[(1,3),(1,3)],"upload":[(4,6)]}
        data=loaded_summary([15,15,15],probes,intervals)
        self.assertEqual(data["download"]["added_ms"],137)
        self.assertEqual(data["grade"],"F")
        self.assertIsNone(loaded_summary([15,15],probes,intervals)["grade"])

    def test_loopback_load(self):
        """Run both load directions against a paced local peer and verify usable grades."""
        with ThreadingHTTPServer(("127.0.0.1",0),Peer) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            url=f"http://127.0.0.1:{server.server_port}/"
            try:
                result=load_test(Options(speed_url=url,upload_url=url))
                for direction in ("download", "upload"):
                    phase = result.details["load"][direction]
                    self.assertEqual(phase["host"], "127.0.0.1")
                    self.assertEqual(len(phase["idle_samples"]), 4)
                    self.assertGreaterEqual(len(phase["samples"]), 2)
                    self.assertGreater(phase["rate_mbps"], 0)
                self.assertIsNotNone(result.details["load"]["grade"])
            finally:
                server.shutdown()

    def test_trends(self):
        """Check hourly aggregation, city records, route comparison and clearing saved values."""
        with TemporaryDirectory() as folder:
            trends=Trends(Path(folder))
            trends.store({"Ping":25})
            trends.store({"Ping":35})
            row=trends.read()[0]
            self.assertEqual((row["value"],row["count"]),(30,2))
            trends.region("Bahrain",{"median":50,"protocol":"ICMP"})
            self.assertEqual(len(trends.read()),2)
            def route(address):
                """Record one fake responding hop as the route for the test hostname."""
                return trends.route("localhost",[dict(mean_ms=20,address=address)])
            self.assertIsNone(route("192.0.2.1"))
            self.assertEqual(route("192.0.2.2"),[1])
            trends.clear()
            self.assertEqual(trends.read(),[])
            self.assertIsNone(route("192.0.2.2"))

    def test_display(self):
        """Verify that display settings round trip through SQLite and malformed positions are rejected."""
        with TemporaryDirectory() as folder:
            policy=Policy(folder)
            values=dict(theme="OLED",compact=True,redact=True,order=["DNS","History","Speed","Reachability"])
            policy.display(values)
            self.assertEqual(Policy(folder).display(),values)
            with self.assertRaises(ValueError):
                policy.display(dict(values,order=["unknown"]))

    def test_counter_window_is_read_only(self):
        """Check payload rates and skip disabled counters without calling an OS setter."""
        from unittest.mock import patch
        import ctypes as c
        import tcp_inventory as inv
        entry=inv.structure(inv.STATE+inv.IP4+inv.PID+inv.MODULE)
        row=entry()
        row.pid=123
        row.state=5
        row.remote[0]=192
        class FakeTable:
            """Model the small subset of Windows TCP statistics calls used in this test."""
            enabled=1
            n=0
            def GetPerTcpConnectionEStats(self,key,kind,flag,version,size,a,b,d,record,*args):
                """Write predictable counter samples into the supplied native argument buffers."""
                flag._obj.value=self.enabled
                self.n+=1
                record._obj[0]=self.n*125000
                record._obj[2]=self.n*250000
                return 0
        table=FakeTable()
        with patch.object(c,"WinDLL",return_value=table,create=True),patch.object(inv,"read_table",return_value=[row]),patch.object(inv,"process_name",return_value="test"),patch("time.sleep"),patch("time.monotonic",side_effect=[1,2]):
            rates=inv.bandwidth_sample()
            table.enabled=0
            unavailable=inv.bandwidth_sample()
        self.assertEqual(rates["apps"][0]["down"],2)
        self.assertEqual(rates["apps"][0]["up"],1)
        self.assertEqual(unavailable["measured"],0)

    def test_public_ip_change_and_throttle(self):
        """Verify the optional lookup is throttled and only a new IP reports a change."""
        from python_core.health import Health
        from unittest.mock import patch
        with TemporaryDirectory() as folder:
            health=Health(folder)
            with patch("python_core.nearby.fetch",side_effect=[b'<settings><client ip="192.0.2.1"/></settings>',b'<settings><client ip="192.0.2.2"/></settings>']),patch("time.monotonic",side_effect=[0,10,301]):
                self.assertFalse(health.public_change())
                self.assertFalse(health.public_change())
                self.assertTrue(health.public_change())
