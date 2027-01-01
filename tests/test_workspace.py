import json
from contextlib import closing
import sqlite3
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from adapters.windows.radio import parse_bssids
from local_tools import subnet, wake
from python_core.policy import Policy, VERSION

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceTests(unittest.TestCase):
    """Check local policy, offline math and development fixtures without sending packets."""
    def test_terms_and_repeated_diagnostics(self):
        """Verify notice acceptance gates active tests and repeated checks are audited."""
        with tempfile.TemporaryDirectory() as directory:
            policy = Policy(directory)
            body = {"name":"Ping","options":{"ping":"192.0.2.1"}}
            with self.assertRaises(PermissionError):
                policy.check("/sample",body)
            self.assertTrue(policy.accept(VERSION)["accepted"])
            policy.check("/sample",body)
            policy.check("/sample",body)
            with closing(sqlite3.connect(policy.path)) as db:
                self.assertEqual(db.execute("select tool from audit").fetchall(),[("Ping",),("Ping",)])
            self.assertTrue(Policy(directory).state()["accepted"])

    def test_subnets(self):
        """Verify usable address counts for IPv4 and IPv6 prefix edge cases."""
        for cidr,hosts in [("10.20.4.0/22",1022),("192.0.2.3/32",1),("192.0.2.2/31",2),
                           ("192.0.2.0/30",2),("192.0.2.0/24",254),("2001:db8::/64",2**64-1),
                           ("2001:db8::/48",2**80-1)]:
            self.assertEqual(int(subnet(cidr)["Usable count"]),hosts)

    def test_magic_packet(self):
        """Assert a single mocked send contains the expected Wake-on-LAN bytes and destination."""
        with patch("local_tools.socket.socket") as factory:
            wake("00:11:22:33:44:55","192.0.2.255")
            payload,address=factory.return_value.__enter__.return_value.sendto.call_args.args
            self.assertEqual(payload,bytes.fromhex("ff"*6+"001122334455"*16))
            self.assertEqual(address,("192.0.2.255",9))

    def test_radio(self):
        """Verify Windows WLAN scan text becomes structured observations."""
        rows=parse_bssids("SSID 1 : CorpNet\n Authentication : WPA3\n BSSID 1 : 02:00:00:00:00:04\n Channel : 6\n Signal : 80%")
        self.assertEqual((rows[0]["ssid"],rows[0]["channel"]),("CorpNet","6"))

    def test_capture_fixture(self):
        """Check that the synthetic packet fixture has the expected structure."""
        data=(ROOT/"fixtures/sample.pcap").read_bytes()
        self.assertEqual(data[:4],bytes.fromhex("d4c3b2a1"))
        count,pos=0,24
        while pos<len(data):
            _,_,size,original=struct.unpack_from("<IIII",data,pos)
            self.assertEqual(size,original)
            pos+=16+size
            count+=1
        self.assertEqual((count,pos),(5,len(data)))
