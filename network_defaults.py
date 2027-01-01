"""Build one-click targets from local adapter settings, without network probes."""

from dataclasses import dataclass
import ipaddress
import logging
import subprocess

from diagnostics import Options, get_network_interfaces


SERVICE_HOST = "speed.cloudflare.com"
WEB_URL = f"https://{SERVICE_HOST}/"
SPEED_BYTES = 8 * 1024 * 1024
SPEED_URL = f"https://{SERVICE_HOST}/__down?bytes={SPEED_BYTES}"


@dataclass
class NetworkProfile:
    """Report the selected adapter and resolved defaults for a new diagnostic session."""
    adapter: str
    local_ip: str
    gateway: str
    resolvers: tuple[str, ...]
    options: Options
    detection_failed: bool = False
    adapter_id: str = ""
    link_type: str = ""
    link_mbps: float = None


def usable_ips(values, *, allow_loopback=False):
    """Normalize and deduplicate usable IP addresses while preserving input order.

    Discards malformed, unspecified and multicast values. Loopback is opt-in.
    """
    addresses = []
    for value in values:
        try:
            ip = ipaddress.ip_address(value)
        except ValueError:
            continue
        if ip.is_unspecified or ip.is_multicast or (ip.is_loopback and not allow_loopback):
            continue
        addresses.append(str(ip))
    return tuple(dict.fromkeys(addresses))


def detect_network():
    """Read the OS adapter configuration and construct a NetworkProfile.

    Returns a fallback profile flagged detection_failed when inspection fails.
    """
    try:
        interfaces = get_network_interfaces(timeout=6, prefer_default_route=True)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        logging.getLogger("network_diagnostics").warning("Network detection failed (%s)", type(exc).__name__)
        return profile_from_interfaces([], detection_failed=True)
    return profile_from_interfaces(interfaces)


def profile_from_interfaces(interfaces, *, detection_failed=False):
    """Select a connected, preferably routed adapter and derive suggested test targets.

    Accepts existing adapter rows so this logic can be tested without querying Windows.
    """
    connected = [adapter for adapter in interfaces
                 if adapter["status"] == "Connected" and usable_ips(adapter["addresses"])]
    # A routed adapter is preferred over connected virtual adapters with no gateway.
    adapter = next((item for item in connected if item.get("default_route")), None)
    if adapter is None:
        adapter = next((item for item in connected if usable_ips(item.get("gateways", ()))),
                       connected[0] if connected else None)
    if adapter:
        addresses = usable_ips(adapter["addresses"])
        local_ip = next((ip for ip in addresses if not ipaddress.ip_address(ip).is_link_local), addresses[0])
        gateway = next(iter(usable_ips(adapter.get("gateways", ()))), "")
        resolvers = usable_ips(adapter.get("dns_servers", ()), allow_loopback=True)[:2]
    else:
        local_ip, gateway, resolvers = "", "", ()
    return NetworkProfile(
        adapter=adapter["name"] if adapter else "",
        adapter_id=adapter.get("adapter_id", "") if adapter else "",
        link_type=adapter.get("link_type", "") if adapter else "",
        link_mbps=adapter.get("link_mbps") if adapter else None,
        local_ip=local_ip,
        gateway=gateway,
        resolvers=resolvers,
        options=Options(
            dns=SERVICE_HOST, dns_servers=resolvers, ping=gateway or SERVICE_HOST,
            tcp_host=SERVICE_HOST, tcp_port=443, website=WEB_URL, speed_url=SPEED_URL, upload_url=f"https://{SERVICE_HOST}/__up", timeout=15,
        ),
        detection_failed=detection_failed,
    )
