import ipaddress
import os
from pathlib import Path
import re
import subprocess
import socket
import sys
import shutil
import json


def engineering_check(data):
    """Dispatch auxiliary engineering actions by name and return diagnostic text or JSON.

    These compatibility workflows are outside the shipped React navigation.
    """
    from diagnostics import normalize_host
    action = data["action"]
    if action in ("Channel survey","AP allowlist"):
        from adapters.windows.radio import parse_bssids
        raw = windows_tool("netsh.exe", ["wlan","show","networks","mode=bssid"])
        rows = parse_bssids(raw)
        if action == "AP allowlist":
            approved = {s.strip().lower() for s in data.get("allowlist","").split(",") if s.strip()}
            for row in rows:
                row["finding"] = ("Hidden SSID" if not row["ssid"] else
                                  "Review unexpected BSSID" if row["ssid"] == data.get("ssid")
                                  and row["bssid"].lower() not in approved else "Observed")
        return json.dumps(rows) if rows else (raw.strip() or "No wireless access points reported by Windows.")
    if action == "Parallel download":
        from concurrent.futures import ThreadPoolExecutor
        from diagnostics import measure_speed, parse_url
        import time
        url = data["url"]
        parse_url(url)
        started = time.monotonic()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: measure_speed(url, 10), range(2)))
        duration = time.monotonic() - started
        size = sum(r.details.get("download_bytes", 0) for r in results)
        return json.dumps({"streams": [{"status": r.status, "message": r.message, **r.details} for r in results],
                           "total_bytes": size, "seconds": round(duration, 2),
                           "aggregate_mbps_including_setup": round(size*8/duration/1e6, 2)}, indent=2)
    if action == "IP ownership":
        from urllib.request import urlopen
        address = str(ipaddress.ip_address(data["host"]))
        sources = {"Registration": "https://rdap.org/ip/" + address,
                   "Routing": "https://stat.ripe.net/data/network-info/data.json?resource=" + address}
        result = {}
        for name, url in sources.items():
            try:
                with urlopen(url, timeout=6) as response:
                    result[name] = json.loads(response.read(1_000_000))
            except (ValueError, OSError) as exc:
                result[name] = str(exc)
        return json.dumps(result, indent=2)
    if action == "Latency under load":
        from concurrent.futures import ThreadPoolExecutor
        from diagnostics import ping_host
        exe = shutil.which("iperf3")
        if not exe:
            raise ValueError("Install iperf3 and start an authorized iPerf3 peer for this check.")
        host = normalize_host(data["host"])
        port = int(data["port"])
        if not 1 <= port <= 65535:
            raise ValueError("Invalid peer port.")
        baseline = ping_host(host, 8)
        with ThreadPoolExecutor(max_workers=1) as pool:
            load = pool.submit(subprocess.run, [exe, "-c", host, "-p", str(port), "--bidir", "-b", "10M", "-t", "5", "-J"],
                               capture_output=True, text=True, timeout=18)
            loaded = ping_host(host, 8)
            process = load.result()
        return json.dumps({"baseline": baseline.details, "during_bidirectional_test": loaded.details,
                           "iperf": json.loads(process.stdout) if process.stdout else process.stderr}, indent=2)
    if action == "UDP echo":
        host = normalize_host(data["host"])
        port, size, dscp = (int(data[key]) for key in ("port", "size", "dscp"))
        if not (1 <= port <= 65535 and 1 <= size <= 1400 and 0 <= dscp <= 63):
            raise ValueError("Use port 1–65535, payload 1–1400 bytes and DSCP 0–63.")
        import time
        family, kind, proto, _, addr = socket.getaddrinfo(host, port, type=socket.SOCK_DGRAM)[0]
        with socket.socket(family, kind, proto) as conn:
            conn.settimeout(3)
            if family == socket.AF_INET:
                conn.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, dscp << 2)
            else:
                conn.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_TCLASS, dscp << 2)
            conn.connect(addr)
            payload = os.urandom(size)
            started = time.monotonic()
            conn.send(payload)
            reply = conn.recv(65535)
            if reply != payload:
                return "Received a datagram that did not match the echo payload."
            return f"Echo verified in {(time.monotonic()-started)*1000:.2f} ms ({size} payload bytes)."
    if action == "Neighbor table":
        return (subprocess.check_output(["ip", "neigh"], text=True, timeout=5)
                if sys.platform == "linux" else windows_tool("arp.exe", ["-a"]))
    if action == "HTTP inspection":
        from diagnostics import test_https_connection, parse_url
        from urllib.parse import urljoin
        url = data["url"]
        parse_url(url)
        chain = []
        visited = set()
        for _ in range(6):
            if url in visited:
                break
            visited.add(url)
            result = test_https_connection(url, 6)
            chain.append({"url": url, "message": result.message, **result.details})
            code = result.details.get("http_status")
            location = next((v for k,v in result.details.get("headers", []) if k.lower()=="location"), None)
            if code not in (301,302,303,307,308) or not location:
                break
            url = urljoin(url, location)
            parse_url(url)
        return json.dumps(chain, indent=2)
    if action == "Switch advertisement":
        if data.get("interface","").strip():
            tshark = shutil.which("tshark")
            if not tshark:
                raise ValueError("Install Wireshark/tshark with an authorized Npcap installation for live switch advertisements.")
            return subprocess.check_output([tshark,"-n","-i", data["interface"].strip(),"-a","duration:5",
                                            "-c","12","-f","ether proto 0x88cc or ether dst 01:00:0c:cc:cc:cc",
                                            "-Y","lldp or cdp","-T","json","-j","lldp cdp"],
                                            text=True,timeout=12) or "No switch advertisements observed."
        exe = shutil.which("lldpcli")
        if not exe:
            raise ValueError("This check requires a local lldpd service and lldpcli on PATH.")
        return subprocess.check_output([exe, "-f", "json", "show", "neighbors", "details"], text=True, timeout=6)
    if action == "Wake-on-LAN":
        return wake(data["mac"], data["destination"])
    if action == "DNS records":
        from python_core.dns_records import records
        return json.dumps(records(data))
    if action != "iPerf3":
        raise ValueError("Choose a supported check.")
    exe = shutil.which("iperf3")
    if not exe:
        raise ValueError("Install iperf3 on this machine and add it to PATH to use this check.")
    port = int(data["port"])
    if not 1 <= port <= 65535:
        raise ValueError("Invalid port.")
    if data["mode"] == "Server":
        args = ["-s", "-1", "-B", str(ipaddress.ip_address(data["host"]))]
    else:
        args = ["-c", normalize_host(data["host"]), "-t", "5", "-b", "10M"]
        if data.get("transport") == "UDP":
            args.extend(["-u", "-b", "1M"])
    completed = subprocess.run([exe, *args, "-p", str(port), "-J"], capture_output=True,
                               text=True, timeout=35)
    if completed.returncode:
        raise ValueError((completed.stderr or completed.stdout or 'iPerf3 failed. Check the peer address and port.')[:800])
    return completed.stdout or completed.stderr


def wifi_snapshot():
    """Read current wireless association information using netsh on Windows or iw on Linux."""
    if sys.platform != "linux":
        return windows_tool("netsh.exe", ["wlan", "show", "interfaces"])
    def iw(*args):
        """Run iw with a short timeout and return its standard output for the wireless snapshot."""
        return subprocess.run(["iw", *args], capture_output=True, text=True, timeout=6, check=True).stdout
    devices = re.findall(r"^\s*Interface\s+(\S+)", iw("dev"), re.MULTILINE)
    sections = []
    for device in devices:
        sections.append(device + "\n" + iw("dev", device, "link"))
        try:
            sections.append(iw("dev", device, "survey", "dump"))
        except subprocess.CalledProcessError:
            sections.append("Channel survey counters unavailable on this adapter.")
    return "\n".join(sections) or "No nl80211 wireless interfaces found."


def wake(mac, destination):
    """Send one Wake-on-LAN magic packet for a validated MAC address to an IPv4 destination."""
    if not re.fullmatch(r"(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}", mac):
        raise ValueError("Enter a six-byte MAC address.")
    address = str(ipaddress.IPv4Address(destination))
    packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "").replace("-", "")) * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        sender.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sender.sendto(packet, (address, 9))
    return "Magic packet sent to " + address


def windows_tool(name, args, timeout=10):
    """Run the named Windows system utility with a timeout and return its decoded output."""
    if os.name != 'nt':
        raise ValueError(f'This check uses {name} and requires Windows.')
    executable = Path(os.environ["SystemRoot"]) / "System32" / name
    return subprocess.run([str(executable), *args], capture_output=True, text=True,
                          errors="replace", encoding="oem", timeout=timeout, check=True,
                          creationflags=subprocess.CREATE_NO_WINDOW).stdout


def connections():
    """Return Windows TCP socket ownership and direction rows through the IP Helper adapter."""
    from tcp_inventory import windows_connections
    return windows_connections()


def subnet(value):
    """Calculate IPv4 or IPv6 network, mask, host bounds and count from a CIDR value."""
    network = ipaddress.ip_network(value, strict=False)
    first = next(network.hosts(),network.network_address)
    last = network.broadcast_address
    if network.version == 4 and network.prefixlen < 31:
        last -= 1
    return {"Network": str(network), "First address": str(network.network_address),
            "First usable":str(first),"Last usable":str(last),"Usable count":str(int(last)-int(first)+1),
            "VLAN reference":"Assignable VLAN IDs 1–4094; confirm device-specific reservations.",
            "Last address": str(network.broadcast_address), "Netmask": str(network.netmask),
            "Wildcard": str(network.hostmask), "Address count": str(network.num_addresses),
            "Prefix length": network.prefixlen}


def trace(host):
    """Run a bounded Windows traceroute and return parsed hops alongside the raw output."""
    from diagnostics import normalize_host
    output = windows_tool("tracert.exe", ["-d", "-h", "24", "-w", "350", normalize_host(host)], 45)
    hops = []
    for line in output.splitlines():
        match = re.match(r"\s*(\d+)\s+(.+)", line)
        if not match:
            continue
        times = [0.5 if value.startswith("<") else float(value) for value in
                 re.findall(r"(<1|\d+)\s*ms", match[2])]
        hops.append({"hop": int(match[1]), "address": match[2].split()[-1] if times else "—",
                     "samples_ms": times, "unanswered": 3-len(times),
                     "mean_ms": round(sum(times)/len(times), 2) if times else None,
                     "jitter_ms": round(sum(abs(a-b) for a,b in zip(times,times[1:]))/(len(times)-1),2)
                     if len(times)>1 else None})
    return {"hops": hops, "output": output}
