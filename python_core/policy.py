"""Local acceptance, preferences and diagnostic audit."""
from diagnostics import public_url, normalize_host
import json
from contextlib import closing
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

VERSION = "2026-12-09.1"
SAMPLE_FIELDS = {"Interfaces": (), "DNS": ("dns", "dns_servers"), "Ping": ("ping",),
                 "TCP": ("tcp_host", "tcp_port"), "Web": ("website",), "Speed": ("speed_url",)}
FOOTER = "Authorized Diagnostic Use Only - Executed by User"
NOTICE = ("For legitimate administration, diagnostics, auditing and education. You are solely responsible "
          "for obtaining explicit authorization from the network, system or hardware owner before any active "
          "test, capture, wake packet or bandwidth transfer. Unauthorized access, interception, disruption "
          "and policy evasion are prohibited. To the extent permitted by applicable law, the developers and "
          "publishers assume no liability for misuse, disruption, IDS/IPS/NAC actions or legal or policy violations.")


def now():
    """Return the current UTC timestamp in ISO 8601 format."""
    return datetime.now(timezone.utc).isoformat()


class Policy:
    """Manage local acceptance, display preferences, audit entries and request slots."""
    def __init__(self, directory):
        """Open or initialize the local settings database and create diagnostic semaphores."""
        self.path = Path(directory) / "diagnostic-state.sqlite"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.beacon_slot = threading.BoundedSemaphore(1)
        self.slots = threading.BoundedSemaphore(2)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("CREATE TABLE IF NOT EXISTS terms(version TEXT PRIMARY KEY,accepted TEXT);"
                             "CREATE TABLE IF NOT EXISTS audit(time TEXT,tool TEXT,target TEXT,safe INTEGER);"
                             "CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY,value INTEGER NOT NULL);")

    def state(self):
        """Read the current notice acceptance and UI preferences used by the dashboard."""
        with closing(sqlite3.connect(self.path)) as db, db:
            row = db.execute("SELECT accepted FROM terms WHERE version=?", (VERSION,)).fetchone()
            skip = db.execute("SELECT value FROM preferences WHERE key='skip_clear'").fetchone()
            sidebar = dict(db.execute(
                "SELECT substr(key,9), value FROM preferences WHERE key LIKE 'sidebar:%'"
            ))
        return {"version":VERSION,"accepted":row[0] if row else None,"notice":NOTICE,
                "skip_clear":bool(skip and skip[0]),
                "collapsed_groups": [key for key, value in sidebar.items() if value]}

    def accept(self, version):
        """Record acceptance once for the current notice version and return the new state."""
        if version != VERSION:
            raise ValueError("Review the current terms version.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR IGNORE INTO terms VALUES(?,?)",(VERSION,now()))
        return self.state()

    def display(self, body=None):
        """Read display preferences or validate and persist the supplied preference object."""
        with closing(sqlite3.connect(self.path)) as db, db:
            if body is None:
                row = db.execute("SELECT value FROM preferences WHERE key='display'").fetchone()
                return json.loads(row[0]) if row else {}
            if (body.get("theme") not in ("Dark","Light","OLED") or
                    not isinstance(body.get("order"), list) or
                    sorted(body["order"]) != ["DNS","History","Reachability","Speed"] or
                    any(type(body.get(k)) is not bool for k in ("compact","redact"))):
                raise ValueError("Invalid display preferences")
            value = {k:body[k] for k in ("theme","order","compact","redact")}
            db.execute("INSERT OR REPLACE INTO preferences VALUES('display',?)",(json.dumps(value),))
            return value

    def set_skip_clear(self, enabled):
        """Persist whether the user skips the clear-results confirmation and return the new state."""
        if not isinstance(enabled, bool):
            raise ValueError("Invalid confirmation preference.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO preferences VALUES('skip_clear',?)", (int(enabled),))
        return self.state()

    def set_sidebar_group(self, group, collapsed):
        """Save the collapsed state of a known sidebar group."""
        if group not in ("Workspace", "Network tests", "Local tools", "Preferences") or not isinstance(collapsed, bool):
            raise ValueError("Invalid sidebar category preference.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO preferences VALUES(?,?)", ("sidebar:" + group, int(collapsed)))

    def check(self, path, body):
        """Verify notice acceptance and build a minimal audit target for an active request.

        Rejects invalid actions, then adds a UTC audit row with the validated scope.
        """
        state = self.state()
        if not state["accepted"]:
            raise PermissionError("Accept the authorized use notice to run diagnostics.")
        if path == "/app-rates":
            if body.get("confirmed") is not True:
                raise ValueError("Confirm that you want to sample local TCP counters.")
            name = "App bandwidth"
            target = {"interface":"local TCP"}
        elif path == "/health":
            from python_core.health import TARGETS
            name = "Network health"
            target = {"gateway": normalize_host(body["gateway"]) if body.get("gateway") else "", "tcp443": TARGETS, "public_ip_check": body.get("watch_ip") is True}
        elif path == "/origin":
            name = "IP location"
            target = {"host":"www.speedtest.net"}
        elif path == "/beacon":
            from diagnostics import MAP_CITIES
            if body.get("city") not in MAP_CITIES:
                raise ValueError("Unknown beacon")
            name = "Regional latency"
            target = {"city":body["city"]}
        elif path == "/nearby-server":
            name = "Find nearby speed server"
            target = {"directory": "www.speedtest.net", "max_candidates": 5}
        elif path == "/region-ping":
            from diagnostics import REGIONAL_PROBES
            region = body.get("region")
            if region not in REGIONAL_PROBES:
                raise ValueError("Unknown probe region.")
            name = "Regional HTTPS latency"
            target = {"region": region}
        elif path == "/trace":
            name = "Traceroute"
            target = {"host": normalize_host(body["host"])}
        else:
            name = body.get("name")
            if path != "/sample" or not isinstance(name, str) or name not in SAMPLE_FIELDS:
                raise ValueError("Unknown diagnostic name.")
            options = body["options"]
            target = {field: options[field] for field in SAMPLE_FIELDS[name]}
            if name == "Speed" and options.get("upload_url"):
                target["upload_url"] = options["upload_url"]
            for field in ("website", "speed_url", "upload_url"):
                if field in target:
                    target[field] = public_url(target[field])
        with closing(sqlite3.connect(self.path)) as db, db:
            # Explicit columns keep existing audit databases readable.
            db.execute("INSERT INTO audit(time,tool,target) VALUES(?,?,?)",
                       (now(), name, json.dumps(target, sort_keys=True)))
            db.execute("DELETE FROM audit WHERE rowid <= (SELECT max(rowid) - 10000 FROM audit)")
