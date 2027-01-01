"""Single-target connectivity checks for the Windows diagnostic utility."""

import contextlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import http.client
import ipaddress
import json
import logging
from logging.handlers import RotatingFileHandler
import math
import os
from pathlib import Path
import queue
import re
import secrets
import statistics
import socket
import ssl
import struct
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit


LOGGER = logging.getLogger("network_diagnostics")
PING_COUNT = 4
DOWNLOAD_LIMIT = 16 * 1024 * 1024
PASS, FAIL, INCONCLUSIVE = "PASS", "FAIL", "INCONCLUSIVE"


@dataclass
class Result:
    """One diagnostic outcome with a display message and check-specific details.

    Status is PASS, FAIL or INCONCLUSIVE. The target is a label suitable for reporting.
    """
    test: str
    target: str
    status: str
    message: str
    details: dict = field(default_factory=dict)


@dataclass
class Report:
    """Group diagnostic results with UTC start and end timestamps."""
    started_at: str
    timeout_seconds: float
    results: list[Result]


@dataclass
class Options:
    """Select checks by supplying targets and configure their shared timeout.

    An empty target skips that check. interfaces selects the local adapter inventory.
    """
    interfaces: bool = True
    dns: str = ""
    dns_servers: tuple[str, ...] = ()
    ping: str = ""
    tcp_host: str = ""
    tcp_port: int | None = None
    website: str = ""
    speed_url: str = ""
    timeout: float = 15
    upload_url: str = ""
    parallel_download: bool = False

    def validate(self):
        """Validate requested targets, ports, resolver addresses, and timeout.

        Raises ValueError for unsupported values before a diagnostic runs.
        """
        if not math.isfinite(self.timeout) or not 2 <= self.timeout <= 60:
            raise ValueError("Timeout must be between 2 and 60 seconds.")
        for host in (self.dns, self.ping, self.tcp_host):
            if host:
                normalize_host(host)
        if self.dns:
            dns_question(self.dns, 1)
        if self.dns_servers and not self.dns:
            raise ValueError("Enter a domain to compare DNS servers.")
        if len(self.dns_servers) > 8:
            raise ValueError("Enter up to eight DNS server IP addresses.")
        for address in self.dns_servers:
            ipaddress.ip_address(address)
        if self.tcp_host or self.tcp_port is not None:
            if not self.tcp_host or self.tcp_port is None or not 1 <= self.tcp_port <= 65535:
                raise ValueError("Enter a TCP host and a port from 1 to 65535.")
        for url in (self.website, self.speed_url, self.upload_url):
            if url:
                parse_url(url)
        if not any((self.interfaces, self.dns, self.ping, self.tcp_host, self.website, self.speed_url)):
            raise ValueError("Select at least one check.")


def setup_logging(log_file=None):
    """Configure the rotating diagnostics logger and return its resolved log path.

    Uses the chosen path or the user's local NetworkDiagnostic directory.
    """
    base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    path = Path(log_file) if log_file else base / "NetworkDiagnostic" / "diagnostics.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=512_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    for previous in LOGGER.handlers[:]:
        LOGGER.removeHandler(previous)
        previous.close()
    LOGGER.addHandler(handler)
    LOGGER.setLevel(logging.INFO)
    LOGGER.propagate = False
    return path.resolve()


def normalize_host(host):
    """Return a validated IP literal or IDNA hostname for one target.

    Raises ValueError for input that cannot be passed to a resolver or diagnostic.
    """
    if not isinstance(host, str) or not host or host != host.strip():
        raise ValueError("Enter a valid hostname or IP address.")
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        pass
    try:
        ascii_host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError(f"Invalid hostname: {host}") from exc
    labels = ascii_host.rstrip(".").split(".")
    if (len(ascii_host.rstrip(".")) > 253 or ascii_host.endswith("..")
            or any(not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
                   for label in labels)):
        raise ValueError(f"Invalid hostname: {host}")
    return ascii_host


def parse_url(url):
    """Return scheme, normalized host, port and request path for an HTTP(S) URL.

    Defaults a missing scheme to HTTPS and rejects credentials, whitespace and invalid ports.
    The returned request path includes the query string when present.
    """
    if not isinstance(url, str) or len(url) > 8192 or any(character.isspace() or ord(character) < 32 for character in url) or "\\" in url:
        raise ValueError("Enter a valid HTTP or HTTPS URL with no spaces.")
    parsed = urlsplit(url if "://" in url else f"https://{url}")
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Enter a valid HTTP or HTTPS URL.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Use a URL without embedded credentials.")
    host = normalize_host(parsed.hostname)
    port = parsed.port
    if port == 0:
        raise ValueError("URL port must be from 1 to 65535.")
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    if not path.isascii():
        raise ValueError("Percent-encode non-ASCII characters in the URL path or query.")
    return parsed.scheme, host, port or (443 if parsed.scheme == "https" else 80), path


def endpoint(host, port):
    """Format a host and port for display, surrounding IPv6 literals with brackets."""
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


def public_url(url):
    """Return the normalized URL origin, omitting path and query from audit labels."""
    scheme, host, port, _ = parse_url(url)
    return f"{scheme}://{endpoint(host, port)}"


def remaining(deadline):
    """Return seconds until a monotonic deadline or raise TimeoutError if it elapsed."""
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("The check reached its time limit.")
    return seconds


def windows_preferred_interfaces():
    """Return Windows interface indexes ordered by route preference for external destinations.

    Uses routing lookups through Windows IP Helper without sending test packets.
    """
    import ctypes as c
    api = c.windll.iphlpapi.GetBestInterfaceEx
    api.argtypes = [c.c_void_p, c.POINTER(c.c_uint32)]
    api.restype = c.c_uint32
    ranks = []
    for family, address in ((socket.AF_INET, "1.1.1.1"), (socket.AF_INET6, "2606:4700:4700::1111")):
        packed = socket.inet_pton(family, address)
        sockaddr = (struct.pack("<H", family) + bytes(2) + packed + bytes(8) if family == socket.AF_INET
                    else struct.pack("<H", family) + bytes(6) + packed + bytes(4))
        buffer = c.create_string_buffer(sockaddr)
        index = c.c_uint32()
        if api(buffer, c.byref(index)) == 0 and index.value not in ranks:
            ranks.append(index.value)
    return ranks


def get_network_interfaces(timeout=15, prefer_default_route=False):
    """Read adapter addresses, link state and related settings from the OS.

    Windows uses PowerShell. When requested, route preference orders its adapters.
    The non-Windows development path uses psutil when installed.
    """
    if os.name == "nt":
        script = """
        $ErrorActionPreference = 'Stop'
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        $items = @([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
          ForEach-Object {
            $properties = $_.GetIPProperties()
            [pscustomobject]@{
              name = $_.Name
              adapter_id = $_.Id
              link_type = $_.NetworkInterfaceType.ToString()
              link_mbps = $(try { if ($_.Speed -gt 0 -and $_.Speed -lt 100000000000000) { $_.Speed / 1000000 } } catch { $null })
              status = $_.OperationalStatus.ToString()
              default_route = $false
              addresses = @($properties.UnicastAddresses |
                ForEach-Object { $_.Address.ToString() })
              gateways = @($properties.GatewayAddresses |
                ForEach-Object { $_.Address.ToString() })
              dns_servers = @($properties.DnsAddresses |
                ForEach-Object { $_.ToString() })
              indexes = @(if ($_.Supports([Net.NetworkInformation.NetworkInterfaceComponent]::IPv4)) {
                $properties.GetIPv4Properties().Index
              }
              if ($_.Supports([Net.NetworkInformation.NetworkInterfaceComponent]::IPv6)) {
                $properties.GetIPv6Properties().Index
              })
            }
          })
        """
        script += "\nConvertTo-Json -InputObject $items -Compress -Depth 4"
        powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / (
            "System32/WindowsPowerShell/v1.0/powershell.exe"
        )
        process = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, check=True, encoding="utf-8", errors="replace",
            timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        adapters = json.loads(process.stdout)
        for adapter in adapters:
            adapter["status"] = {"Up": "Connected", "Down": "Disconnected"}.get(
                adapter["status"], adapter["status"]
            )
        if prefer_default_route:
            preferred = windows_preferred_interfaces()
            order = {index: rank for rank, index in enumerate(preferred)}
            for adapter in adapters:
                adapter["default_route"] = any(index in order for index in adapter["indexes"])
            adapters.sort(key=lambda adapter: min((order.get(index, len(order)) for index in adapter["indexes"]),
                                                  default=len(order)))
        return adapters
    try:
        import psutil
    except ImportError as exc:
        raise RuntimeError("Adapter details on this platform require psutil.") from exc
    stats = psutil.net_if_stats()
    return [
        {"name": name,
         "status": ("Connected" if stats[name].isup else "Disconnected") if name in stats else "Unknown",
         "addresses": [entry.address for entry in addresses if entry.family in (socket.AF_INET, socket.AF_INET6)]}
        for name, addresses in psutil.net_if_addrs().items()
    ]


def get_local_addresses(interfaces=None):
    """Return deduplicated addresses from supplied rows or a fresh adapter inventory."""
    if interfaces is None:
        interfaces = get_network_interfaces()
    return list(dict.fromkeys(address for adapter in interfaces for address in adapter["addresses"]))


def inspect_interfaces(timeout):
    """Build the Interfaces result from adapter names, states and local addresses."""
    adapters = [{key: adapter[key] for key in ("name", "status", "addresses")}
                for adapter in get_network_interfaces(timeout)]
    return Result("Interfaces", "This computer", PASS if adapters else INCONCLUSIVE,
                  f"{len(adapters)} network adapter(s) found.",
                  {"adapters": adapters, "local_addresses": get_local_addresses(adapters)})


def dns_question(domain, record_type):
    """Encode one domain and numeric record type as an IN-class DNS question."""
    host = normalize_host(domain)
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("Enter a domain name for the DNS check.")
    name = b"".join(bytes([len(label)]) + label.encode("ascii") for label in host.rstrip(".").split("."))
    return name + b"\0" + struct.pack("!HH", record_type, 1)


def dns_name(packet, start):
    """Decode a wire-format DNS name and return its bytes and next input offset.

    Resolves compression pointers and rejects invalid offsets, loops and truncated names.
    """
    labels = []
    offset = start
    end = None
    seen = set()
    while True:
        if offset >= len(packet) or offset in seen:
            raise ValueError("Invalid DNS name.")
        seen.add(offset)
        length = packet[offset]
        if length & 0xC0 == 0xC0:
            if offset + 1 >= len(packet):
                raise ValueError("Incomplete DNS pointer.")
            end = offset + 2 if end is None else end
            offset = ((length & 0x3F) << 8) | packet[offset + 1]
        elif length == 0:
            return b".".join(labels).lower(), (offset + 1 if end is None else end)
        elif length <= 63 and offset + 1 + length <= len(packet):
            labels.append(packet[offset + 1:offset + 1 + length])
            offset += 1 + length
        else:
            raise ValueError("Invalid DNS label.")


def dns_header(packet, query):
    """Validate the DNS reply and return flags, answer count, query owner bytes and answer offset."""
    identifier, flags, questions, answers, _, _ = struct.unpack_from("!HHHHHH", packet)
    if packet[:2] != query[:2] or not flags & 0x8000 or flags & 0x7800 or questions != 1:
        raise ValueError("Response did not match the DNS query.")
    owner, offset = dns_name(packet, 12)
    query_owner, query_offset = dns_name(query, 12)
    if owner != query_owner or packet[offset:offset + 4] != query[query_offset:query_offset + 4]:
        raise ValueError("Response did not match the DNS question.")
    return flags, answers, owner, offset + 4


def dns_answers(packet, query, record_type):
    """Parse matching address answers and return an outcome label with the addresses."""
    flags, count, queried_owner, offset = dns_header(packet, query)
    response_code = flags & 0xF
    if response_code:
        return {1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}.get(
            response_code, f"RCODE {response_code}"
        ), []
    if flags & 0x0200:
        raise ValueError("Incomplete DNS response.")
    aliases, addresses = {}, {}
    for _ in range(count):
        owner, offset = dns_name(packet, offset)
        kind, record_class, _, length = struct.unpack_from("!HHIH", packet, offset)
        offset += 10
        end = offset + length
        if end > len(packet):
            raise ValueError("Incomplete DNS record.")
        if record_class == 1:
            if kind == 5:
                alias, alias_end = dns_name(packet, offset)
                if alias_end != end:
                    raise ValueError("Invalid DNS alias.")
                aliases[owner] = alias
            if kind == record_type and length == (4 if kind == 1 else 16):
                addresses.setdefault(owner, []).append(str(ipaddress.ip_address(packet[offset:end])))
        offset = end
    owner = queried_owner
    followed = set()
    while owner in aliases and owner not in followed:
        followed.add(owner)
        owner = aliases[owner]
    matching = list(dict.fromkeys(addresses.get(owner, [])))
    return ("ANSWER" if matching else "NO DATA"), matching


def receive_exact(connection, size, deadline):
    """Read exactly size bytes from a TCP socket before a monotonic deadline.

    Raises OSError when the peer closes early or TimeoutError when the budget expires.
    """
    buffer = bytearray()
    while len(buffer) < size:
        connection.settimeout(remaining(deadline))
        chunk = connection.recv(size - len(buffer))
        if not chunk:
            raise OSError("DNS server closed the TCP connection.")
        buffer.extend(chunk)
    return bytes(buffer)


def query_resolver(domain, address, record_type, timeout):
    """Time one A or AAAA question sent to an explicit resolver IP on port 53.

    Falls back to TCP after a truncated UDP reply. Returns timing, addresses, transport and outcome.
    """
    start = time.monotonic()
    deadline = start + timeout
    query = struct.pack("!HHHHHH", secrets.randbits(16), 0x0100, 1, 0, 0, 0)
    query += dns_question(domain, record_type)
    family = socket.AF_INET6 if ipaddress.ip_address(address).version == 6 else socket.AF_INET
    transport = "UDP"
    row = {"type": "A" if record_type == 1 else "AAAA", "addresses": []}
    try:
        with socket.socket(family, socket.SOCK_DGRAM) as connection:
            connection.settimeout(remaining(deadline))
            connection.connect((address, 53))
            connection.send(query)
            packet = connection.recv(65535)
        flags, _, _, _ = dns_header(packet, query)
        if flags & 0x0200:
            transport = "TCP fallback"
            with socket.socket(family, socket.SOCK_STREAM) as connection:
                connection.settimeout(remaining(deadline))
                connection.connect((address, 53))
                connection.settimeout(remaining(deadline))
                connection.sendall(struct.pack("!H", len(query)) + query)
                size = struct.unpack("!H", receive_exact(connection, 2, deadline))[0]
                packet = receive_exact(connection, size, deadline)
        row["outcome"], row["addresses"] = dns_answers(packet, query, record_type)
    except TimeoutError:
        row["outcome"] = "TIMEOUT"
    except (OSError, ValueError, struct.error) as exc:
        row.update(outcome="ERROR", error=str(exc))
    row["transport"] = transport
    row["elapsed_ms"] = round((time.monotonic() - start) * 1000, 2)
    return row


def resolve_dns(domain, dns_servers=(), timeout=15):
    """Compare the system lookup with A and AAAA queries to the supplied resolver IPs.

    Collects worker results within the shared timeout and ranks usable resolver answers.
    Returns a DNS Result with separate system and comparison rows.
    """
    domain = normalize_host(domain)
    results = queue.Queue()

    def system_lookup():
        """Resolve the captured domain via the OS and enqueue its outcome and elapsed milliseconds."""
        start = time.monotonic()
        row = {"resolver": "System", "addresses": []}
        try:
            records = socket.getaddrinfo(domain, None, type=socket.SOCK_STREAM)
            row["addresses"] = list(dict.fromkeys(item[4][0] for item in records))
            row["outcome"] = "ANSWER" if row["addresses"] else "NO DATA"
        except socket.gaierror as exc:
            missing = {socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME)}
            row.update(outcome="NO DATA" if exc.errno in missing else "ERROR", error=str(exc))
        except OSError as exc:
            row.update(outcome="ERROR", error=str(exc))
        row["elapsed_ms"] = round((time.monotonic() - start) * 1000, 2)
        results.put(("System", row))

    def compare(address):
        """Query one resolver for both address families and enqueue the mean successful latency."""
        queries = [query_resolver(domain, address, kind, timeout * 0.4) for kind in (1, 28)]
        useful = [query["elapsed_ms"] for query in queries if query["outcome"] == "ANSWER"]
        results.put((address, {"resolver": address, "queries": queries,
                               "mean_answer_ms": round(sum(useful) / len(useful), 2) if useful else None}))

    deadline = time.monotonic() + timeout * 0.92
    servers = list(dict.fromkeys(str(ipaddress.ip_address(address)) for address in dns_servers))
    threading.Thread(target=system_lookup, daemon=True).start()
    for address in servers:
        threading.Thread(target=compare, args=(address,), daemon=True).start()
    collected = {}
    for _ in range(1 + len(servers)):
        try:
            key, row = results.get(timeout=remaining(deadline))
        except (queue.Empty, TimeoutError):
            break
        collected[key] = row

    system = collected.get("System", {"resolver": "System", "addresses": [], "outcome": "TIMEOUT"})
    comparisons = [collected.get(address, {"resolver": address, "queries": [],
                                            "mean_answer_ms": None, "outcome": "TIMEOUT"})
                   for address in servers]
    ranked = sorted((row for row in comparisons if row["mean_answer_ms"] is not None),
                    key=lambda row: (row["mean_answer_ms"], row["resolver"]))
    for rank, row in enumerate(ranked, 1):
        row["rank"] = rank
    for row in comparisons:
        for query in row["queries"]:
            LOGGER.info("DNS %s %s %s %s ms", row["resolver"], query["type"],
                        query["outcome"], query["elapsed_ms"])
    outcome = system["outcome"]
    status = {"ANSWER": PASS, "NO DATA": FAIL}.get(outcome, INCONCLUSIVE)
    message = {
        "ANSWER": "The system resolver returned addresses.",
        "NO DATA": "The system resolver returned no addresses.",
        "TIMEOUT": "The system resolver did not finish within the time limit.",
        "ERROR": "The system resolver could not complete the lookup.",
    }[outcome]
    if status != PASS and ranked:
        message += " At least one comparison resolver returned an address."
    return Result("DNS", domain, status, message, {"system": system, "comparisons": comparisons})


def jitter(samples):
    """Return the mean absolute difference between successive round trips in milliseconds.

    Returns None when fewer than two timings are available.
    """
    differences = [abs(second - first) for first, second in zip(samples, samples[1:])]
    return round(sum(differences) / len(differences), 2) if differences else None


def ping_host(host, timeout=15, count=PING_COUNT):
    """Send a bounded ICMP echo sequence and parse packet counts and RTTs.

    Uses the platform ping command. A missing valid timed reply is inconclusive.
    """
    host = normalize_host(host)
    if os.name == "nt":
        ping = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/ping.exe"
        wait_ms = max(200, min(2000, int((timeout - 0.6) * 1000 / count)))
        command = [str(ping), "-n", str(count), "-w", str(wait_ms), host]
        flags = subprocess.CREATE_NO_WINDOW
        # Ping schedules approximately one send per second even on a fast connection.
        budget = max(0.1, timeout - 0.25)
    else:
        command = ["ping", "-n", "-c", str(count), host]
        flags, budget = 0, max(0.1, timeout - 0.25)
    timed_out = False
    try:
        process = subprocess.run(command, capture_output=True, timeout=budget, creationflags=flags)
        raw = process.stdout + process.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        raw = (exc.stdout or b"") + (exc.stderr or b"")
    output = raw.decode("oem" if os.name == "nt" else "utf-8", errors="replace").strip()
    samples = []
    for line in output.splitlines():
        matches = re.findall(r"([=<])\s*(\d+(?:[.,]\d+)?)\s*ms\b", line, re.IGNORECASE)
        if len(matches) == 1:
            comparison, value = matches[0]
            samples.append(0.5 if comparison == "<" and value == "1" else float(value.replace(",", ".")))
    if os.name == "nt":
        packet_counts = re.search(r"=\s*(\d+)\s*,[^\r\n=]+=\s*(\d+)\s*,[^\r\n=]+=\s*\d+\s*\(\d+%",
                                  output)
    else:
        packet_counts = re.search(r"(\d+) packets transmitted,\s*(\d+) (?:packets )?received", output)
    sent, received = map(int, packet_counts.groups()) if packet_counts else (None, None)
    got_replies = bool(samples)
    status = PASS if got_replies else INCONCLUSIVE
    if timed_out:
        message = "Ping reached the time limit."
    elif got_replies:
        message = f"{len(samples)} of {count} ICMP echo replies received."
    else:
        message = "No ICMP echo replies were measured."
    return Result("Ping", host, status, message, {
        "probes_requested": count,
        "packets_sent": sent,
        "packets_received": received,
        "replies_with_timing": len(samples),
        "round_trip_ms": samples,
        "average_ms": round(sum(samples) / len(samples), 2) if samples else None,
        "jitter_ms": jitter(samples),
        "raw_output": output,
    })


def connect_to(host, port, deadline, timings=None):
    """Open and return a TCP socket before the supplied monotonic deadline.

    Divides the remaining time across candidate addresses and closes failed sockets.
    The caller owns the returned socket. Optional timings receive successful connect durations.
    """
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    last_error = None
    for index, (family, kind, protocol, _, address) in enumerate(addresses):
        connection = socket.socket(family, kind, protocol)
        try:
            connection.settimeout(remaining(deadline) / (len(addresses) - index))
            started = time.monotonic()
            connection.connect(address)
            if timings is not None:
                timings.append(round((time.monotonic()-started)*1000, 2))
            connection.settimeout(remaining(deadline))
            return connection
        except OSError as exc:
            last_error = exc
            connection.close()
    raise last_error or OSError("No address was available for the supplied host.")


def test_tcp_connection(host, port, timeout=15):
    """Time one TCP connection, close it, and return a Result.

    host is a name or IP literal, port is a TCP port number, and timeout is
    in seconds. On success, details holds the peer IP and elapsed_ms.
    A timeout is inconclusive. Other socket failures produce a failed result.
    """
    host = normalize_host(host)
    target = endpoint(host, port)
    started = time.monotonic()
    try:
        with connect_to(host, port, started + timeout * 0.94) as connection:
            return Result("TCP", target, PASS, "TCP connection opened.", {
                "peer": connection.getpeername()[0],
                "elapsed_ms": round((time.monotonic() - started) * 1000, 2),
            })
    except TimeoutError:
        return Result("TCP", target, INCONCLUSIVE, "The TCP connection timed out.")
    except OSError as exc:
        return Result("TCP", target, FAIL, str(exc))


class DiagnosticHTTPConnection(http.client.HTTPConnection):
    """HTTP connection that applies a monotonic deadline and records verified TLS metadata."""
    def __init__(self, scheme, host, port, deadline):
        """Initialize the HTTP client with the remaining deadline and scheme-specific default port."""
        super().__init__(host, port, timeout=remaining(deadline))
        self.deadline = deadline
        self.secure = scheme == "https"
        self.tls = {}
        self.default_port = 443 if self.secure else 80

    def connect(self):
        """Open the TCP connection and wrap it with verified TLS for HTTPS.

        Records peer certificate details, cipher, protocol and TLS handshake timing.
        """
        self.sock = connect_to(self.host, self.port, self.deadline, getattr(self, "tcp_times", None))
        if self.secure:
            # Load platform roots without enabling the SSLKEYLOGFILE environment hook.
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.load_default_certs()
            self.sock.settimeout(remaining(self.deadline))
            started = time.monotonic()
            self.sock = context.wrap_socket(self.sock, server_hostname=self.host.rstrip("."))
            cert = self.sock.getpeercert()
            self.tls = {"subject":cert.get("subject"),"issuer":cert.get("issuer"),"subject_alt_names":cert.get("subjectAltName"),"protocol": self.sock.version(), "cipher": self.sock.cipher()[0],
                        "handshake_ms": round((time.monotonic() - started) * 1000, 2),
                        "certificate_expires": self.sock.getpeercert().get("notAfter"),
                        "certificate_verified": True}
            self.sock.settimeout(remaining(self.deadline))


BEACONS = {row[0] for row in json.loads((Path(__file__).parent / "web/beacons.json").read_text()).values()}


def beacon_latency(code):
    """Measure up to three UDP echoes from a catalog GameLift beacon.

    The beacon code must be allowlisted. Only exact echoed tokens contribute timings.
    """
    import statistics
    if code not in BEACONS:
        raise ValueError("Unknown beacon")
    separator = "-" if "." in code else "."
    host = f"gamelift-ping{separator}{code}.api.aws"
    times = []
    error = None
    try:
        family, _, _, _, address = socket.getaddrinfo(host, 7770, type=socket.SOCK_DGRAM)[0]
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.connect(address)
            sock.settimeout(1)
            for _ in range(3):
                token = secrets.token_bytes(16)
                start = time.monotonic()
                sock.send(token)
                try:
                    if sock.recv(300) == token:
                        times.append(round((time.monotonic()-start)*1000, 2))
                except TimeoutError:
                    pass
    except OSError as exc:
        error = str(exc)
    return {"host":host, "median":statistics.median(times) if times else None,
            "count":len(times), "samples_ms":times, "jitter_ms":jitter(times),
            "error":error or (None if times else "No UDP reply")}


REGIONAL_PROBES = {
    row[0]: row[3] for row in json.loads(
        (Path(__file__).parent / "web/https-regions.json").read_text()
    ).values()
}


def regional_latency(region, tcp_times=None):
    """Collect timed HTTPS HEAD replies for one catalog region after a warmup request.

    If tcp_times is supplied, append TCP connect timings for the same probe.
    """
    if region not in REGIONAL_PROBES:
        raise ValueError("Unknown probe region.")
    host = REGIONAL_PROBES[region]
    deadline = time.monotonic() + (4 if tcp_times is not None else 10)
    times = []
    error = None
    with contextlib.closing(DiagnosticHTTPConnection("https", host, 443, deadline)) as conn:
        conn.tcp_times = tcp_times
        for index in range(4):
            try:
                if conn.sock is None:
                    conn.connect()
                conn.sock.settimeout(remaining(deadline))
                start = time.monotonic()
                conn.request("HEAD", "/")
                with conn.getresponse() as response:
                    response.read(64)
                    if response.status >= 500 or response.status == 429:
                        raise OSError(f"Probe returned HTTP {response.status}")
                if index:
                    times.append(round((time.monotonic()-start)*1000, 2))
            except (OSError, http.client.HTTPException) as exc:
                error = str(exc)
                break
    ordered = sorted(times)
    count = len(times)
    median = (ordered[count//2] + ordered[(count-1)//2])/2 if count else None
    return {"host": host, "median": median, "count": count, "error": error,
            "samples_ms": times, "jitter_ms": jitter(times)}


def _catalog(filename):
    """Load a JSON endpoint catalog from the bundled web assets."""
    return json.loads((Path(__file__).parent / "web" / filename).read_text())


UDP_CITIES = _catalog("beacons.json")
ICMP_CITIES = _catalog("icmp-regions.json")
WEB_CITIES = {}
for label, entry in _catalog("https-regions.json").items():
    WEB_CITIES.setdefault(label.removesuffix(" (GCP)"), []).append(entry)
MAP_CITIES = set(UDP_CITIES) | set(ICMP_CITIES) | set(WEB_CITIES)


def _map_web(entry):
    """Turn one catalog web endpoint into separate HTTPS and TCP result rows."""
    code, _, _, host, provider = entry
    tcp = []
    web = regional_latency(code, tcp)
    return [dict(web, protocol="HTTPS", provider=provider),
            dict(protocol="TCP", provider=provider, host=host, count=len(tcp),
                 median=tcp[0] if tcp else None, samples_ms=tcp,
                 error=None if tcp else "No TCP connection")]


def _map_icmp(city):
    """Adapt a catalog Epic ICMP result into a regional row with median and jitter."""
    host = f"ping-{ICMP_CITIES[city]}.ds.on.epicgames.com"
    result = ping_host(host, timeout=4, count=3)
    samples = result.details["round_trip_ms"]
    return [dict(protocol="ICMP", provider="Epic", host=host, samples_ms=samples,
                 count=len(samples), median=statistics.median(samples) if samples else None,
                 jitter_ms=jitter(samples), error=None if samples else result.message)]


def map_latency(city):
    """Run the available catalog probes for one city and retain results by method.

    Chooses UDP, ICMP, TCP then HTTPS for the primary measurement when each is available.
    """
    if city not in MAP_CITIES:
        raise ValueError("Unknown map location")
    checks = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = []
        if city in UDP_CITIES:
            jobs.append(("UDP", pool.submit(beacon_latency, UDP_CITIES[city][0])))
        if city in ICMP_CITIES:
            jobs.append(("ICMP", pool.submit(_map_icmp, city)))
        for entry in WEB_CITIES.get(city, []):
            jobs.append(("HTTPS", pool.submit(_map_web, entry)))
        for protocol, job in jobs:
            try:
                value = job.result()
                if protocol == "UDP":
                    checks.append(dict(value, protocol="UDP", provider="GameLift"))
                else:
                    checks.extend(value)
            except (OSError, ValueError, http.client.HTTPException) as exc:
                checks.append(dict(protocol=protocol, count=0, error=str(exc)))
    # Prefer game traffic, then echo, then transport, then application timing.
    # Never average unlike timings or select a provider just for its fastest sample.
    primary = next((c for proto in ("UDP", "ICMP", "TCP", "HTTPS")
                    for c in checks if c["protocol"] == proto and c.get("median") is not None), None)
    return {"checks": checks, "median": primary["median"] if primary else None,
            "protocol": primary["protocol"] if primary else None,
            "count": primary["count"] if primary else 0,
            "error": None if primary else "No measured reply"}


def test_https_connection(url, timeout=15):
    """Check one HTTP or HTTPS target and return response status, timing and TLS details.

    Uses HEAD with a bounded GET fallback when HEAD is unsupported. Does not follow redirects.
    """
    scheme, host, port, path = parse_url(url)
    target = public_url(url)
    started = time.monotonic()
    deadline = started + timeout * 0.94
    try:
        for method in ("HEAD", "GET"):
            with contextlib.closing(DiagnosticHTTPConnection(scheme, host, port, deadline)) as connection:
                connection.request(method, path)
                with connection.getresponse() as response:
                    code = response.status
                    if method == "HEAD" and code in (405, 501):
                        continue
                    details = {"http_status": code, "method": method,
                               "tls": connection.tls,
                               "headers": [(k, "[redacted]" if k.lower() in (
                                   "set-cookie", "set-cookie2", "cookie", "authorization",
                                   "proxy-authorization", "authentication-info", "proxy-authentication-info",
                                   "location", "content-location", "refresh", "link",
                               ) else v[:2048]) for k, v in response.getheaders()],
                               "elapsed_ms": round((time.monotonic() - started) * 1000, 2)}
                    if 200 <= code < 300:
                        return Result("Web", target, PASS, f"Website responded with HTTP {code}.", details)
                    if 300 <= code < 400:
                        return Result("Web", target, INCONCLUSIVE,
                                      f"Website responded with HTTP {code}. Redirects are left unfollowed.", details)
                    return Result("Web", target, FAIL, f"Website responded with HTTP {code}.", details)
    except TimeoutError:
        return Result("Web", target, INCONCLUSIVE, "The web request timed out.")
    except (OSError, http.client.HTTPException, UnicodeError) as exc:
        return Result("Web", target, FAIL, str(exc))


def measure_download(url, timeout, byte_limit, *, timing=None):
    """Read a bounded HTTP response and estimate Mbps from received payload and elapsed time.

    Can append start, end and byte count to timing for aggregate calculations.
    """
    scheme, host, port, path = parse_url(url)
    target = public_url(url)
    started = time.monotonic()
    samples = []
    probe_window = min(3, timeout * 0.25)
    for attempt in range(PING_COUNT if timing is None else 0):
        probe_started = time.monotonic()
        probe_deadline = started + probe_window * (attempt + 1) / PING_COUNT
        try:
            with connect_to(host, port, probe_deadline):
                samples.append(round((time.monotonic() - probe_started) * 1000, 2))
        except OSError as exc:
            LOGGER.info("Speed TCP sample %d for %s: %s", attempt + 1, target, exc)
    deadline = started + timeout * 0.94
    details = {"tcp_setup_ms": samples, "tcp_jitter_ms": jitter(samples),
               "download_limit_bytes": byte_limit}
    received = 0
    transfer_started = None
    last_byte = None
    window_ended = False
    status, message = PASS, "Download throughput measured."
    try:
        with contextlib.closing(DiagnosticHTTPConnection(scheme, host, port, deadline)) as connection:
            headers = {"Accept-Encoding": "identity", "User-Agent": "SignalDiagnostics/1"}
            if byte_limit < DOWNLOAD_LIMIT:
                headers["Range"] = f"bytes=0-{byte_limit-1}"
            connection.request("GET", path, headers=headers)
            if connection.sock:
                connection.sock.settimeout(remaining(deadline))
            # Retain a reference to set deadlines even if HTTP closes its connection.
            transport = connection.sock
            if transport:
                details["server_ip"] = transport.getpeername()[0]
            with connection.getresponse() as response:
                ray = response.getheader("CF-Ray", "")
                edge = re.fullmatch(r"[0-9a-fA-F]+-([A-Z]{3})", ray)
                if edge:
                    details["edge_location"] = edge.group(1)
                details["http_status"] = response.status
                if 300 <= response.status < 400:
                    return Result("Speed", target, INCONCLUSIVE,
                                  f"Download URL responded with HTTP {response.status}. Redirects are left unfollowed.",
                                  details)
                if not 200 <= response.status < 300:
                    return Result("Speed", target, FAIL, f"Download URL responded with HTTP {response.status}.",
                                  details)
                transfer_started = time.monotonic()
                while received < byte_limit and not response.isclosed():
                    budget = remaining(deadline)
                    if transport:
                        transport.settimeout(budget)
                    chunk = response.read1(min(65_536, byte_limit - received))
                    if not chunk:
                        if response.length:
                            raise http.client.IncompleteRead(b"", response.length)
                        break
                    received += len(chunk)
                    last_byte = time.monotonic()
    except TimeoutError:
        window_ended = True
        status, message = INCONCLUSIVE, "Download reached the time limit."
    except (OSError, http.client.HTTPException, UnicodeError) as exc:
        status, message = FAIL, str(exc)
    details["download_bytes"] = received
    if received:
        if timing is not None and (status == PASS or window_ended):
            timing.extend((transfer_started, time.monotonic() if window_ended else last_byte, received))
        elapsed = (time.monotonic() if window_ended else last_byte) - transfer_started
        details["download_seconds"] = round(elapsed, 4)
        if elapsed >= 0.08 and received >= 256 * 1024 and (status == PASS or window_ended):
            if window_ended:
                status, message = PASS, "Download throughput measured over the timed window."
            details["download_mbps"] = round(received * 8 / elapsed / 1_000_000, 2)
        elif status == PASS:
            status, message = INCONCLUSIVE, "Download was too short to report a reliable sustained rate."
        if received < 256 * 1024 and status == PASS:
            status, message = INCONCLUSIVE, "The download was smaller than 256 KiB. Throughput is only an estimate."
    elif status == PASS:
        status, message = INCONCLUSIVE, "The download returned an empty body."
    return Result("Speed", target, status, message, details)


def measure_parallel_download(url, timeout, byte_limit, windows_out=None):
    """Split the byte budget across four download streams and measure aggregate Mbps.

    Uses the shared transfer window. Optionally copies individual active intervals to windows_out.
    """
    stream_count = 4
    timings = [[] for _ in range(stream_count)]
    with ThreadPoolExecutor(max_workers=stream_count) as workers:
        tasks = [workers.submit(measure_download, url, timeout, byte_limit // stream_count, timing=entry)
                 for entry in timings]
        results = [task.result() for task in tasks]
    result = max(results, key=lambda row: row.details.get("download_bytes", 0))
    windows = [entry for entry in timings if entry]
    if windows_out is not None:
        windows_out.extend((a,b) for a,b,_ in windows)
    result.details.pop("download_mbps", None)
    result.details.update(download_limit_bytes=byte_limit, download_connections=len(windows),
                          download_connections_requested=stream_count)
    if len(windows) < 2:
        result.status = INCONCLUSIVE
        result.message = "Fewer than two parallel download connections delivered data."
        return result
    seconds = max(end for _, end, _ in windows) - min(start for start, _, _ in windows)
    received = sum(count for _, _, count in windows)
    result.details.update(download_bytes=received, download_seconds=round(seconds, 4))
    if seconds < 0.08 or received < 256 * 1024:
        result.status = INCONCLUSIVE
        result.message = "Parallel download was too short to measure reliably."
    else:
        result.details["download_mbps"] = round(received * 8 / seconds / 1e6, 2)
        result.status = PASS
        result.message = "Parallel download throughput measured."
    return result


def measure_speed(url, timeout=15, byte_limit=DOWNLOAD_LIMIT, upload_url="", parallel_download=False, *, windows=None):
    """Measure download and optionally bracket a measured upload with reference POSTs.

    Returns direction-specific results alongside the Speed status. Variable upload response timing can prevent a reliable estimate.
    """
    deadline = time.monotonic() + timeout * 0.96
    download = measure_parallel_download if parallel_download else measure_download
    kwargs = {"windows_out": windows["download"]} if windows is not None and parallel_download else {}
    result = download(url, timeout * 0.55 if upload_url else timeout, byte_limit, **kwargs)
    if not upload_url:
        return result
    details = result.details
    details["download_status"] = result.status
    details["upload_target"] = public_url(upload_url)
    scheme, host, port, path = parse_url(upload_url)
    try:
        # A small first POST sizes the measured transfer for slower uplinks.
        size = 65536
        for attempt in range(3):
            payload = os.urandom(size)
            with contextlib.closing(DiagnosticHTTPConnection(scheme, host, port, deadline)) as conn:
                conn.connect()
                conn.sock.settimeout(remaining(deadline))
                start = time.monotonic()
                conn.request("POST", path, body=payload, headers={"Content-Type": "application/octet-stream", "User-Agent": "SignalDiagnostics/1"})
                if conn.sock:
                    conn.sock.settimeout(remaining(deadline))
                with conn.getresponse() as response:
                    if not 200 <= response.status < 300:
                        raise OSError(f"Upload endpoint returned HTTP {response.status}.")
                    seconds = time.monotonic() - start
                    if windows is not None and attempt == 1:
                        windows["upload"].append((start,start+seconds))
            if attempt == 0:
                calibration_size, calibration_seconds = size, seconds
                size = min(4 * 1024**2, max(262144, int(size / max(seconds, 0.001) *
                           min(1.0, remaining(deadline) * 0.45))))
            elif attempt == 1:
                measured_size, measured_seconds = size, seconds
                size = calibration_size
        # Bracket the payload with equal-size reference requests. Variation in
        # response latency otherwise looks like a change in upload bandwidth.
        reference = (calibration_seconds + seconds) / 2
        interval = measured_seconds - reference
        variation = abs(calibration_seconds - seconds)
        details.update(upload_bytes=measured_size, upload_seconds=round(measured_seconds, 4),
                       upload_calibration_bytes=calibration_size,
                       upload_reference_seconds=[round(calibration_seconds, 4), round(seconds, 4)])
        if interval < max(0.1, variation * 4, measured_seconds * 0.2):
            raise OSError("Upload timing varied too much to report a reliable rate. Retry the sample.")
        details["upload_mbps"] = round((measured_size - calibration_size) * 8 / interval / 1e6, 2)
        details["upload_status"] = PASS
        result.message += " Upload throughput measured."
    except (OSError, http.client.HTTPException, UnicodeError) as exc:
        details["upload_status"] = INCONCLUSIVE
        details["upload_error"] = str(exc)
        result.status = INCONCLUSIVE
        result.message += " Upload measurement incomplete."
    return result


def run_diagnostics(options, on_result=None, *, quick=False):
    """Validate Options, execute selected checks, and return a timestamped Report.

    options is an Options instance. The optional on_result callback receives
    a Result as each selected check completes. quick uses a smaller sample
    budget where supported. Each check reports its own outcome and details.
    The returned Report preserves check order for CLI and export consumers.
    """
    options.validate()
    started_at = datetime.now(timezone.utc).isoformat()
    timeout = options.timeout
    jobs = []
    if options.interfaces:
        jobs.append(("Interfaces", "This computer", inspect_interfaces, (timeout * 0.94,)))
    if options.dns:
        jobs.append(("DNS", options.dns, resolve_dns, (options.dns, options.dns_servers, timeout)))
    if options.ping:
        jobs.append(("Ping", options.ping, ping_host, (options.ping, timeout, 1 if quick else PING_COUNT)))
    if options.tcp_host:
        jobs.append(("TCP", endpoint(options.tcp_host, options.tcp_port), test_tcp_connection,
                     (options.tcp_host, options.tcp_port, timeout)))
    if options.website:
        jobs.append(("Web", public_url(options.website), test_https_connection, (options.website, timeout)))
    if options.speed_url:
        jobs.append(("Speed", public_url(options.speed_url), measure_speed, (options.speed_url, timeout, 8 * 1024**2 if quick else DOWNLOAD_LIMIT, options.upload_url, options.parallel_download)))

    def execute(name, target, check, args, result_queue):
        """Call one check and enqueue a Result even when the check fails."""
        try:
            result = check(*args)
        except (TimeoutError, subprocess.TimeoutExpired):
            result = Result(name, target, INCONCLUSIVE, "The check reached its time limit.")
        except Exception as exc:
            LOGGER.warning("%s failed for %s (%s)", name, target, type(exc).__name__)
            result = Result(name, target, FAIL, str(exc))
        result_queue.put(result)

    output = []
    for name, target, check, args in jobs:
        LOGGER.info("Starting %s for %s", name, target)
        result_queue = queue.Queue(maxsize=1)
        threading.Thread(target=execute, args=(name, target, check, args, result_queue), daemon=True).start()
        try:
            result = result_queue.get(timeout=timeout)
        except queue.Empty:
            result = Result(name, target, INCONCLUSIVE, "The check reached its time limit.")
        LOGGER.log(logging.INFO if result.status == PASS else logging.WARNING,
                   "%s %s %s", name, target, result.status)
        output.append(result)
        if on_result:
            on_result(result)
    return Report(started_at, timeout, output)


def format_result(result):
    """Render one outcome and relevant details as a human-readable terminal report section."""
    lines = [f"{result.test.upper()}  [{result.status}]", result.target, result.message]
    details = result.details
    if result.test == "Interfaces":
        for adapter in details.get("adapters", []):
            lines.append(f"  {adapter['name']}  |  {adapter['status']}")
            lines.extend(f"    {address}" for address in adapter["addresses"])
    elif result.test == "DNS" and "system" in details:
        system = details["system"]
        elapsed = f" in {system['elapsed_ms']} ms" if "elapsed_ms" in system else ""
        lines.append(f"  System  |  {system['outcome']}{elapsed}")
        lines.extend(f"    {address}" for address in system["addresses"])
        if system.get("error"):
            lines.append(f"    {system['error']}")
        comparisons = details["comparisons"]
        if comparisons:
            lines.append("  Resolver ranking by mean response time for successful A and AAAA answers")
        for row in sorted(comparisons, key=lambda item: item.get("rank", math.inf)):
            label = f"#{row['rank']}  {row['mean_answer_ms']} ms" if "rank" in row else "Unranked"
            lines.append(f"  {row['resolver']}  |  {label}")
            if row.get("outcome"):
                lines.append(f"    {row['outcome']}")
            for query in row["queries"]:
                suffix = "  " + ", ".join(query["addresses"]) if query["addresses"] else ""
                lines.append(f"    {query['type']}  {query['outcome']}  {query['elapsed_ms']} ms  "
                             f"({query['transport']}){suffix}")
                if query.get("error"):
                    lines.append(f"      {query['error']}")
    elif result.test == "Ping" and "probes_requested" in details:
        lines.append(f"  Probes requested: {details['probes_requested']}  |  "
                     f"Replies with timing: {details['replies_with_timing']}")
        if details["packets_sent"] is not None:
            lines.append(f"  Packets sent: {details['packets_sent']}  |  Received: {details['packets_received']}")
        if details["round_trip_ms"]:
            lines.append("  Round trips (ms): " + ", ".join(map(str, details["round_trip_ms"])))
            lines.append(f"  Average: {details['average_ms']} ms  |  Jitter: {format_ms(details['jitter_ms'])}")
        if details["raw_output"]:
            lines.extend(f"  {line}" for line in details["raw_output"].splitlines())
    elif result.test == "Speed" and "tcp_setup_ms" in details:
        if "download_mbps" in details:
            lines.append(f"  Download: {details['download_mbps']} Mbps  |  "
                         f"{details['download_bytes']:,} bytes over {details['download_seconds']} s")
        if details["tcp_setup_ms"]:
            lines.append("  TCP setup (ms): " + ", ".join(map(str, details["tcp_setup_ms"])))
        lines.append(f"  TCP setup jitter: {format_ms(details['tcp_jitter_ms'])}")
    else:
        if "elapsed_ms" in details:
            lines.append(f"  Elapsed: {details['elapsed_ms']} ms")
        if "peer" in details:
            lines.append(f"  Remote IP: {details['peer']}")
    return "\n".join(lines)


def format_ms(value):
    """Render a timing in milliseconds or mark the measurement as unavailable."""
    return "Unavailable" if value is None else f"{value} ms"


def summarize(report):
    """Count the report's results by diagnostic status."""
    return {status: sum(result.status == status for result in report.results)
            for status in (PASS, FAIL, INCONCLUSIVE)}


def format_summary(report):
    """Render counts for successful, failed and inconclusive checks."""
    counts = summarize(report)
    lines = ["DIAGNOSTIC SUMMARY",
             f"{counts[PASS]} successful   {counts[FAIL]} failed   {counts[INCONCLUSIVE]} inconclusive"]
    lines.extend(f"  {result.test}: {result.status}" for result in report.results)
    return "\n".join(lines)


def format_results(report):
    """Render the complete terminal report with details and an outcome summary."""
    sections = ["NETWORK DIAGNOSTIC UTILITY\n" + report.started_at, format_summary(report)]
    sections.extend(format_result(result) for result in report.results)
    return "\n\n".join(sections) + "\n"


def export_report(report, filename):
    """Write the report to a TXT or JSON file and return the output path."""
    path = Path(filename).expanduser()
    suffix = path.suffix.lower()
    if suffix not in (".txt", ".json"):
        raise ValueError("Choose a .txt or .json report file.")
    data = (format_results(report) if suffix == ".txt"
            else json.dumps({**asdict(report), "summary": summarize(report)}, indent=2) + "\n")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
        temporary.replace(path)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
    LOGGER.info("Report exported as %s", suffix)
    return path.resolve()
