"""Find published nearby HTTPS benchmark servers and time their latency resource."""
import http.client
import math
import json
import re
import statistics
import time
from urllib.parse import urlencode
from xml.etree import ElementTree

from diagnostics import DiagnosticHTTPConnection, remaining


def fetch(host, port, path, limit, budget):
    """Fetch a bounded HTTPS directory response and return its bytes.

    Requires HTTP 200 and rejects bodies beyond limit.
    """
    deadline = time.monotonic() + budget
    conn = DiagnosticHTTPConnection("https", host, port, deadline)
    try:
        conn.request("GET", path, headers={"User-Agent": "SignalDiagnostics/1", "Cache-Control": "no-cache"})
        if conn.sock:
            conn.sock.settimeout(remaining(deadline))
        with conn.getresponse() as response:
            if response.status != 200:
                raise ValueError(f"{host} returned HTTP {response.status}")
            data = bytearray()
            while not response.isclosed():
                if conn.sock:
                    conn.sock.settimeout(remaining(deadline))
                remaining(deadline)
                chunk = response.read1(min(16384, limit + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > limit:
                    raise ValueError("Benchmark discovery response exceeds size limit.")
            return bytes(data)
    finally:
        conn.close()


def select_server():
    """Find candidate benchmark servers near the detected location and time their HTTPS endpoints.

    Returns the fastest eligible result with download and upload URLs or raises if none respond.
    """
    client = ElementTree.fromstring(fetch("www.speedtest.net", 443, "/speedtest-config.php", 262144, 5)).find("client")
    if client is None:
        raise ValueError("Network location unavailable. Select custom endpoints or retry.")
    query = urlencode({"engine": "js", "https_functional": "true", "limit": 5,
                       "lat": float(client.attrib["lat"]), "lon": float(client.attrib["lon"])})
    servers = json.loads(fetch("www.speedtest.net", 443, "/api/js/servers?" + query, 131072, 5))
    choices = []
    def distance(entry):
        """Estimate candidate distance from the user's public-IP location for test ordering."""
        try:
            lat, lon = (math.radians(float(client.attrib[k])) for k in ("lat", "lon"))
            other, east = (math.radians(float(entry[k])) for k in ("lat", "lon"))
            return math.sin((other-lat)/2)**2 + math.cos(lat)*math.cos(other)*math.sin((east-lon)/2)**2
        except (TypeError, ValueError, KeyError):
            return math.inf

    for server in sorted(servers[:5], key=distance):
        match = re.fullmatch(r"([a-z0-9.-]+\.hosts\.ooklaserver\.net):(443|8080|5060)", str(server.get("host", "")), re.I)
        if not match:
            continue
        host, port = match.groups()
        conn = DiagnosticHTTPConnection("https", host, int(port), time.monotonic() + 2.5)
        try:
            times = []
            for index in range(3):
                if conn.sock is None:
                    conn.connect()
                conn.sock.settimeout(remaining(conn.deadline))
                start = time.monotonic()
                conn.request("GET", "/speedtest/latency.txt", headers={"User-Agent": "SignalDiagnostics/1", "Cache-Control": "no-cache"})
                with conn.getresponse() as response:
                    if response.status != 200 or response.read(64).strip() != b"test=test":
                        break
                if index:
                    times.append((time.monotonic()-start)*1000)
            if len(times)==2:
                base = f"https://{host}:{port}/speedtest/"
                choices.append(dict(server=server["sponsor"], city=server["name"], country=server["country"],
                                    isp=client.get("isp"), latency_ms=round(statistics.mean(times),2),
                                    speed_url=base+"random4000x4000.jpg",upload_url=base+"upload.php"))
        except (OSError, http.client.HTTPException, ValueError):
            continue
        finally:
            conn.close()
    if not choices:
        raise ValueError("Nearby benchmark servers did not respond. Retry or use custom endpoints.")
    return min(choices,key=lambda row:row["latency_ms"])
