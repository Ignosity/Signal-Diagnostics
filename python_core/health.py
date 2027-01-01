"""Read-only network health checks. Store transitions, never packet contents."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import threading
import time

from diagnostics import ping_host, test_tcp_connection, PASS

TARGETS = ("1.1.1.1", "8.8.8.8")


def measure(profile, gateway):
    """Measure an authorized gateway and the fixed external TCP targets in parallel.

    Rejects stale gateway input. Returns a gateway RTT and peer timings, or empty values without a routed adapter.
    """
    if profile.detection_failed:
        raise ValueError("Adapter detection failed. Retry the check.")
    if profile.gateway and profile.gateway != gateway:
        raise ValueError("The gateway changed. Restore detected targets in Settings before continuing.")
    if not profile.adapter:
        return None, {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        local = pool.submit(ping_host, profile.gateway, 3, 2) if profile.gateway else None
        remote = {ip: pool.submit(test_tcp_connection, ip, 443, 2) for ip in TARGETS}
        peers = {}
        for ip, task in remote.items():
            result = task.result()
            peers[ip] = result.details.get("elapsed_ms") if result.status == PASS else None
        return local.result().details["average_ms"] if local else None, peers


class Health:
    """Store Windows link observations and track possible external outage and recovery transitions."""
    def __init__(self, directory):
        """Initialize link and event tables and start a new session's in-memory monitoring state."""
        self.path = Path(directory) / "link-events.sqlite"
        self.lock = threading.Lock()
        self.started = False
        self.failed_since = self.last = self.outage = None
        self.route = None
        self.public_ip = None
        self.lookup_at = None
        self.ip_status = 'Off'
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS links(id TEXT PRIMARY KEY, rate REAL, peak REAL);
                CREATE TABLE IF NOT EXISTS events(stamp TEXT, description TEXT);
            """)

    def public_change(self):
        """Compare public IP observations, throttling directory lookups to five minutes.

        Retains the address in memory and returns True only for a detected change.
        """
        from python_core.nearby import fetch, ElementTree
        import ipaddress
        import http.client
        now = time.monotonic()
        if self.lookup_at is not None and now-self.lookup_at < 300:
            return False
        self.lookup_at = now
        try:
            client = ElementTree.fromstring(fetch("www.speedtest.net",443,"/speedtest-config.php",262144,4)).find("client")
            address = ipaddress.ip_address(client.get("ip") if client is not None else None)
        except (OSError,ValueError,ElementTree.ParseError,http.client.HTTPException):
            self.ip_status = "Unavailable"
            return False
        previous, self.public_ip = self.public_ip, address
        self.ip_status = "Watching"
        return previous is not None and previous != address

    def observe(self, profile, measurements=None, watch_ip=False):
        """Record link or connectivity changes, then return current readings and recent events.

        A lock serializes observations. Measurements are optional for read-only adapter snapshots.
        """
        with self.lock, closing(sqlite3.connect(self.path)) as db, db:
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            def log(message):
                """Add one timestamped transition description using the active observation transaction."""
                db.execute("INSERT INTO events VALUES (?,?)", (stamp, message))

            if watch_ip and self.public_change():
                log("Public IP changed")
            wired = profile.link_type in {"Ethernet", "GigabitEthernet", "FastEthernetT", "FastEthernetFx"}
            rate = profile.link_mbps
            peak = None
            if not profile.detection_failed:
                route = (profile.adapter_id, profile.adapter, profile.gateway, profile.resolvers)
                if self.route and route != self.route:
                    if route[:2] != self.route[:2]:
                        log(f"Active adapter changed from {self.route[1] or 'none'} to {profile.adapter or 'none'}")
                    if route[2] != self.route[2]:
                        log("Default gateway changed")
                    if route[3] != self.route[3]:
                        log("Configured DNS servers changed")
                self.route = route
                if wired and rate and profile.adapter_id:
                    previous = db.execute("SELECT rate,peak FROM links WHERE id=?", (profile.adapter_id,)).fetchone()
                    peak = max(rate, previous[1]) if previous else rate
                    if not previous or previous[0] != rate:
                        when = "At launch" if not self.started else "Observed"
                        old = f" (previously {previous[0]:g} Mbps)" if previous else ""
                        log(f"{when} · {profile.adapter} · {rate:g} Mbps{old}")
                        db.execute("INSERT OR REPLACE INTO links VALUES(?,?,?)", (profile.adapter_id, rate, peak))
                self.started = True
            state = "Not checked"
            gateway, peers = None, {}
            if measurements is not None:
                gateway, peers = measurements
                now = time.monotonic()
                if self.last is None or now-self.last > 75:
                    self.outage = self.failed_since = None
                self.last = now
                successes = sum(v is not None for v in peers.values())
                if successes:
                    if self.outage is not None:
                        log(f"External connectivity recovered after about {round(now-self.outage)} s")
                    self.failed_since = self.outage = None
                    state = "Reachable" if successes == 2 else "Partial reachability"
                else:
                    if self.failed_since is None:
                        self.failed_since = now
                    if self.outage is None and now-self.failed_since >= 20:
                        self.outage = self.failed_since
                        log("Possible outage · consecutive external checks failed")
                    state = "Possible outage" if self.outage is not None else "No external replies"
            db.execute("DELETE FROM events WHERE rowid NOT IN (SELECT rowid FROM events ORDER BY rowid DESC LIMIT 250)")
            events = db.execute("SELECT stamp,description FROM events ORDER BY rowid DESC LIMIT 40").fetchall()
            return dict(ip_status=self.ip_status if watch_ip else "Off", adapter=profile.adapter, gateway=profile.gateway, wired=wired, rate=rate,
                        peak=peak, stamp=stamp, gateway_ms=gateway, peers=peers, state=state,
                        events=events, detection_failed=profile.detection_failed)
